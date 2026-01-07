import win32api
import win32con
import pywintypes

class DisplayManager:
    def __init__(self):
        self.device_name = win32api.EnumDisplayDevices(None, 0).DeviceName

    def get_supported_modes(self):
        """Returns a list of unique (width, height, frequency) tuples."""
        modes = []
        i = 0
        while True:
            try:
                devmode = win32api.EnumDisplaySettings(self.device_name, i)
                mode = (devmode.PelsWidth, devmode.PelsHeight, devmode.DisplayFrequency)
                if mode not in modes:
                    modes.append(mode)
                i += 1
            except pywintypes.error:
                break
        
        # Sort by width (desc), then height (desc), then freq (desc)
        modes.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
        return modes

    def get_current_mode(self):
        """Returns current (width, height, frequency)."""
        devmode = win32api.EnumDisplaySettings(self.device_name, win32con.ENUM_CURRENT_SETTINGS)
        return (devmode.PelsWidth, devmode.PelsHeight, devmode.DisplayFrequency)

    def set_mode(self, width, height, frequency):
        """Sets the display mode effectively."""
        # Find the exact mode in enum settings to ensure we get the right params (active signal)
        target_mode = None
        i = 0
        while True:
            try:
                mode = win32api.EnumDisplaySettings(self.device_name, i)
                if (mode.PelsWidth == width and 
                    mode.PelsHeight == height and 
                    mode.DisplayFrequency == frequency):
                    target_mode = mode
                    break
                i += 1
            except pywintypes.error:
                break
        
        if not target_mode:
            # Fallback if exact match not found (shouldn't happen if we select from list)
            devmode = win32api.EnumDisplaySettings(self.device_name, win32con.ENUM_CURRENT_SETTINGS)
            devmode.PelsWidth = width
            devmode.PelsHeight = height
            devmode.DisplayFrequency = frequency
            devmode.Fields = win32con.DM_PELSWIDTH | win32con.DM_PELSHEIGHT | win32con.DM_DISPLAYFREQUENCY
        else:
            devmode = target_mode
            # Do NOT restrict Fields. Use the full mode definition found (Timings, etc.)
            # devmode.Fields = win32con.DM_PELSWIDTH | win32con.DM_PELSHEIGHT | win32con.DM_DISPLAYFREQUENCY

        try:
            # CDS_UPDATEREGISTRY for persistent change, CDS_GLOBAL to apply to all
            result = win32api.ChangeDisplaySettings(devmode, win32con.CDS_UPDATEREGISTRY | win32con.CDS_GLOBAL)
            if result == win32con.DISP_CHANGE_SUCCESSFUL:
                return True, "Success"
            elif result == win32con.DISP_CHANGE_RESTART:
                return False, "Restart required"
            elif result == win32con.DISP_CHANGE_BADMODE:
                return False, "Mode not supported"
            else:
                return False, "Failed to change settings"
        except Exception as e:
            return False, str(e)
