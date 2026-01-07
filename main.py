import customtkinter as ctk
import threading
import time
import json
import os
import sys
from PIL import Image, ImageDraw
import pystray
from display_utils import DisplayManager
from power_monitor import PowerMonitor

# Configuration
CONFIG_FILE = "config.json"
APP_NAME = "Screen Battery Saver"  # Renamed Application

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("500x550")
        self.resizable(False, False)
        
        # Set Window Icon
        if os.path.exists("icon.ico"):
            try:
                self.iconbitmap("icon.ico")
            except Exception as e:
                print(f"Failed to set icon: {e}")

        self.display_manager = DisplayManager()
        self.power_monitor = PowerMonitor()
        self.available_modes = self.display_manager.get_supported_modes()
        
        # Determine formatted mode strings
        self.mode_strings = [f"{w}x{h} - {hz}Hz" for w, h, hz in self.available_modes]
        
        self.monitoring = True
        self.tray_icon = None
        self.last_ac_state = None  # Track state to detect changes

        self.load_config()
        self.create_widgets()
        
        # Start monitoring in a separate thread/loop
        self.monitor_thread = threading.Thread(target=self.monitor_loop, daemon=True)
        self.monitor_thread.start()
        
        # Protocol for closing window
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

    def create_widgets(self):
        # Title
        self.lbl_title = ctk.CTkLabel(self, text=APP_NAME, font=("Roboto", 24, "bold"))
        self.lbl_title.pack(pady=20)
        
        # Status Frame
        self.frame_status = ctk.CTkFrame(self)
        self.frame_status.pack(pady=10, padx=20, fill="x")
        self.lbl_status = ctk.CTkLabel(self.frame_status, text="Status: Initializing...", font=("Roboto", 14))
        self.lbl_status.pack(pady=10)

        # AC Settings
        self.frame_ac = ctk.CTkFrame(self)
        self.frame_ac.pack(pady=10, padx=20, fill="x")
        
        ctk.CTkLabel(self.frame_ac, text="When Plugged In (AC):", font=("Roboto", 14, "bold")).pack(anchor="w", padx=10, pady=(10,0))
        self.combo_ac = ctk.CTkComboBox(self.frame_ac, values=self.mode_strings, width=300)
        self.combo_ac.pack(pady=10)
        if self.config.get("ac_mode") in self.mode_strings:
            self.combo_ac.set(self.config.get("ac_mode"))
        else:
            self.combo_ac.set(self.get_current_mode_str())

        # Battery Settings
        self.frame_bat = ctk.CTkFrame(self)
        self.frame_bat.pack(pady=10, padx=20, fill="x")
        
        ctk.CTkLabel(self.frame_bat, text="When on Battery:", font=("Roboto", 14, "bold")).pack(anchor="w", padx=10, pady=(10,0))
        self.combo_bat = ctk.CTkComboBox(self.frame_bat, values=self.mode_strings, width=300)
        self.combo_bat.pack(pady=10)
        if self.config.get("bat_mode") in self.mode_strings:
            self.combo_bat.set(self.config.get("bat_mode"))
        else:
            self.combo_bat.set(self.get_current_mode_str())

        # Settings Frame (Minimize behavior)
        self.frame_settings = ctk.CTkFrame(self)
        self.frame_settings.pack(pady=10, padx=20, fill="x")
        
        self.switch_minimize = ctk.CTkSwitch(self.frame_settings, text="Minimize to Tray on Close")
        self.switch_minimize.pack(pady=10)
        if self.config.get("minimize_to_tray", True):
            self.switch_minimize.select()
        else:
            self.switch_minimize.deselect()

        # Save Button
        self.btn_save = ctk.CTkButton(self, text="Save Settings", command=self.save_config)
        self.btn_save.pack(pady=20)

    def get_current_mode_str(self):
        w, h, hz = self.display_manager.get_current_mode()
        return f"{w}x{h} - {hz}Hz"

    def parse_mode_str(self, mode_str):
        try:
            res, hz = mode_str.split(" - ")
            w, h = res.split("x")
            return int(w), int(h), int(hz.replace("Hz", ""))
        except:
            return None

    def save_config(self):
        self.config["ac_mode"] = self.combo_ac.get()
        self.config["bat_mode"] = self.combo_bat.get()
        self.config["minimize_to_tray"] = bool(self.switch_minimize.get())
        try:
            with open(CONFIG_FILE, "w") as f:
                json.dump(self.config, f)
            print("Config saved.")
        except Exception as e:
            print(f"Error saving config: {e}")

    def load_config(self):
        self.config = {"ac_mode": "", "bat_mode": "", "minimize_to_tray": True}
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    loaded = json.load(f)
                    self.config.update(loaded)
            except:
                pass

    def apply_mode(self, mode_str):
        target = self.parse_mode_str(mode_str)
        if target:
            w, h, hz = target
            success, msg = self.display_manager.set_mode(w, h, hz)
            print(f"Applying {mode_str}: {msg}")
            return success
        return False

    def monitor_loop(self):
        """Runs in background thread. Polls power status."""
        while self.monitoring:
            status = self.power_monitor.get_power_status()
            if status:
                is_ac = status['ac_connected']
                
                # Check for state change
                # We check `self.last_ac_state is None` to ensure we apply settings on app launch too
                if self.last_ac_state is None or is_ac != self.last_ac_state:
                    self.last_ac_state = is_ac
                    # Call handler on Main Thread to access UI safely
                    self.after(0, lambda ac=is_ac: self.handle_power_change(ac))
            
            time.sleep(2)

    def handle_power_change(self, is_ac):
        """Runs on Main Thread. Updates UI and applies display settings."""
        ac_str = "Plugged In" if is_ac else "Battery"
        print(f"Power state detected: {ac_str}")
        self.lbl_status.configure(text=f"Power: {ac_str} | Current: {self.get_current_mode_str()}")

        # Safely access UI elements
        target_mode_str = self.combo_ac.get() if is_ac else self.combo_bat.get()
        
        # Only apply if we have a valid target
        if target_mode_str:
            self.apply_mode(target_mode_str)

    def on_closing(self):
        """Handle window close event."""
        if self.switch_minimize.get():
            self.minimize_to_tray()
        else:
            self.do_quit()

    def create_tray_icon(self):
        if os.path.exists("icon.ico"):
            try:
                image = Image.open("icon.ico")
            except:
                image = self.create_default_icon()
        else:
            image = self.create_default_icon()
        
        menu = pystray.Menu(
            pystray.MenuItem("Open", self.show_window),
            pystray.MenuItem("Exit", self.quit_app_from_tray)
        )
        self.tray_icon = pystray.Icon("ScreenBatterySaver", image, APP_NAME, menu)
        self.tray_icon.run()

    def create_default_icon(self):
        width = 64
        height = 64
        image = Image.new('RGB', (width, height), (33, 150, 243))
        dc = ImageDraw.Draw(image)
        dc.rectangle((16, 16, 48, 48), fill=(255, 255, 255))
        return image

    def minimize_to_tray(self):
        self.withdraw()
        if not self.tray_icon:
            # Run tray in a separate thread because pystray.run() blocks
            threading.Thread(target=self.create_tray_icon, daemon=True).start()

    def show_window(self, icon, item):
        self.tray_icon.stop()
        self.tray_icon = None
        # Schedule window restoration on main thread
        self.after(0, self.deiconify)

    def quit_app_from_tray(self, icon, item):
        self.monitoring = False
        self.tray_icon.stop()
        # Schedule exit on main thread
        self.after(0, self.do_quit)

    def do_quit(self):
        self.monitoring = False
        self.destroy()
        sys.exit()

if __name__ == "__main__":
    app = App()
    app.mainloop()
