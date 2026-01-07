import webview
import threading
import time
import json
import os
import sys
import ctypes
import pystray
import base64
import io
import traceback
from PIL import Image, ImageDraw
import screen_brightness_control as sbc
from display_utils import DisplayManager
from power_monitor import PowerMonitor
from plyer import notification

# Global Exception Handler
def exception_handler(exc_type, exc_value, exc_traceback):
    # Determine base dir for logging
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    
    log_path = os.path.join(base_dir, "error.log")
    
    try:
        with open(log_path, "a") as f:
            f.write(f"\n--- Crash at {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
            traceback.print_exception(exc_type, exc_value, exc_traceback, file=f)
    except:
        pass
    sys.__excepthook__(exc_type, exc_value, exc_traceback)

sys.excepthook = exception_handler

# Determine Base Path for Config/Logs (AppData)
APPDATA = os.getenv('APPDATA')
APP_DATA_DIR = os.path.join(APPDATA, "ScreenBatterySaver")
if not os.path.exists(APP_DATA_DIR):
    try:
        os.makedirs(APP_DATA_DIR)
    except:
        APP_DATA_DIR = "." # Fallback

CONFIG_FILE = os.path.join(APP_DATA_DIR, "config.json")
LOG_FILE = os.path.join(APP_DATA_DIR, "monitor.log")
APP_NAME = "Screen Battery Saver" 

# Default Config
DEFAULT_CONFIG = {
    "lang": "en",
    "startup": True,
    "notify": True,
    "enable_brightness": False,
    "minimize_on_close": True,
    "ac_settings": {"res": "", "hz": 0, "bright": 50},
    "bat_settings": {"res": "", "hz": 0, "bright": 50},
}

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.dirname(os.path.abspath(__file__))

    return os.path.join(base_path, relative_path)

class Api:
    def __init__(self, app_logic):
        self.app = app_logic

    def get_init_data(self):
        modes = self.app.display_manager.get_supported_modes()
        
        # Load Icon Data
        icon_path = resource_path("icon.ico")
        icon_data = None
        if os.path.exists(icon_path):
            try:
                img = Image.open(icon_path)
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                icon_data = base64.b64encode(buf.getvalue()).decode('utf-8')
            except:
                pass

        return {
            "modes": modes,
            "config": self.app.config,
            "icon_data": icon_data
        }

    def save_config(self, config):
        self.app.update_config(config)
        # Apply immediately upon manual save
        is_ac = self.app.last_ac_status if self.app.last_ac_status is not None else True # Default to AC if unknown
        self.app.apply_settings(is_ac, force=True)

class AppLogic:
    def __init__(self):
        self.display_manager = DisplayManager()
        self.power_monitor = PowerMonitor()
        self.load_config()
        self.window = None
        self.tray_icon = None
        self.running = True
        self.last_ac_status = None
        self.is_quitting = False

    def load_config(self):
        self.config = DEFAULT_CONFIG.copy()
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    data = json.load(f)
                    self.config.update(data)
            except:
                pass

    def update_config(self, new_config):
        self.config.update(new_config)
        try:
            with open(CONFIG_FILE, "w") as f:
                json.dump(self.config, f)
        except Exception as e:
            print(f"Error saving config: {e}")

    def apply_brightness(self, level):
        if not self.config.get("enable_brightness", True):
            return
        try:
            sbc.set_brightness(level)
        except:
            pass

    def apply_settings(self, is_ac, force=False):
        settings = self.config["ac_settings"] if is_ac else self.config["bat_settings"]
        
        # 1. Brightness
        self.apply_brightness(settings["bright"])
        
        # 2. Resolution & Hz
        res_str = settings.get("res", "")
        hz = settings.get("hz", 0)
        
        if res_str and hz:
            try:
                w, h = map(int, res_str.split(" x "))
                
                # Check if current mode is already the target mode to prevent freeze/flicker
                current_w, current_h, current_hz = self.display_manager.get_current_mode()
                if (current_w == w and current_h == h and current_hz == hz) and not force:
                    # Already set, skip
                    return

                success, msg = self.display_manager.set_mode(w, h, hz)
                
                should_notify = self.config["notify"] and success
                
                if should_notify:
                   state_name = "Plugged In" if is_ac else "Battery"
                   state_name_tr = "Şarjda" if is_ac else "Pilde"
                   
                   msg_text = f"Switched to {res_str} - {hz}Hz ({state_name})"
                   if self.config.get("lang") == "tr":
                       msg_text = f"{res_str} - {hz}Hz moduna geçildi ({state_name_tr})"
                   
                   notification.notify(
                       title=APP_NAME,
                       message=msg_text,
                       app_icon=resource_path("icon.ico") if os.path.exists(resource_path("icon.ico")) else None,
                       timeout=3
                   )
            except Exception as e:
                with open(LOG_FILE, "a") as f:
                    f.write(f"Apply settings error: {e}\n")

    def monitor_loop(self):
        with open(LOG_FILE, "w") as f:
            f.write(f"Monitor started at {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            
        while self.running:
            try:
                status = self.power_monitor.get_power_status()
                if status:
                    is_ac = status['ac_connected']
                    # Log status periodically or on change
                    if is_ac != self.last_ac_status:
                        with open(LOG_FILE, "a") as f:
                            f.write(f"Power State Changed: {self.last_ac_status} -> {is_ac}\n")
                        
                        self.last_ac_status = is_ac
                        self.apply_settings(is_ac)
                    
            except Exception as e:
                with open(LOG_FILE, "a") as f:
                    f.write(f"Monitor error: {e}\n")
            
            time.sleep(2)

    def on_closing(self):
        # Prevent recursion if already quitting
        if self.is_quitting:
            return True

        # Check minimize_on_close setting
        if self.config.get("minimize_on_close", False):
            if self.window:
                self.window.hide()
            return False # Cancel close event
        else:
            self.quit_app()
            return False # We handle destruction manually in quit_app

    def show_window(self):
        if self.window:
            self.window.show()
            self.window.restore()
            self.window.minimize() # Hack: toggle minimize/restore to force focus sometimes
            self.window.restore()
            
            # Force foreground via ctypes as well
            try:
                hwnd = ctypes.windll.user32.FindWindowW(None, APP_NAME)
                if hwnd:
                    ctypes.windll.user32.ShowWindow(hwnd, 9)
                    ctypes.windll.user32.SetForegroundWindow(hwnd)
            except:
                pass

    def quit_app(self):
        if self.is_quitting:
            return
        self.is_quitting = True
        self.running = False
        
        if self.tray_icon:
            self.tray_icon.stop()
        
        if self.window:
            self.window.destroy()
            
        sys.exit()

def create_tray(app_logic):
    icon_path = resource_path("icon.ico")
    if os.path.exists(icon_path):
        image = Image.open(icon_path)
    else:
        # Fallback
        image = Image.new('RGB', (64, 64), (0, 103, 192))
        dc = ImageDraw.Draw(image)
        dc.rectangle((16, 16, 48, 48), fill=(255, 255, 255))
    
    menu = pystray.Menu(
        pystray.MenuItem("Open", lambda icon, item: app_logic.show_window()),
        pystray.MenuItem("Exit", lambda icon, item: app_logic.quit_app())
    )
    icon = pystray.Icon("ScreenBatterySaver", image, APP_NAME, menu)
    app_logic.tray_icon = icon
    icon.run()

if __name__ == '__main__':
    # Checking for single instance
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Global\\ScreenBatterySaver_Unique_Mutex")
    if ctypes.windll.kernel32.GetLastError() == 183:
        # Already running
        # Try to find the window and restore it
        hwnd = ctypes.windll.user32.FindWindowW(None, APP_NAME)
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 9) # SW_RESTORE = 9
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        sys.exit(0)

    app_logic = AppLogic()
    api = Api(app_logic)
    
    t_monitor = threading.Thread(target=app_logic.monitor_loop, daemon=True)
    t_monitor.start()

    t_tray = threading.Thread(target=create_tray, args=(app_logic,), daemon=True)
    t_tray.start()

    html_path = resource_path("code.html")
    if not os.path.exists(html_path):
        APPDATA = os.getenv('APPDATA')
        APP_DATA_DIR = os.path.join(APPDATA, "ScreenBatterySaver")
        if not os.path.exists(APP_DATA_DIR):
            try:
                os.makedirs(APP_DATA_DIR)
            except:
                APP_DATA_DIR = "." # Fallback
        with open(os.path.join(APP_DATA_DIR, "error.log"), "a") as f:
             f.write(f"HTML NOT FOUND: {html_path}\n")

    # Check for startup flag
    is_startup = "--startup" in sys.argv
    
    window = webview.create_window(
        APP_NAME, 
        url=html_path,
        js_api=api,
        width=900,
        height=720,
        resizable=False,
        hidden=is_startup # Hide if starting up
    )
    
    app_logic.window = window
    window.events.closing += app_logic.on_closing
    webview.start(debug=False)
