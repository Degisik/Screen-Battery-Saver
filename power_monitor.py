import ctypes
from ctypes import wintypes

class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ('ACLineStatus', wintypes.BYTE),
        ('BatteryFlag', wintypes.BYTE),
        ('BatteryLifePercent', wintypes.BYTE),
        ('SystemStatusFlag', wintypes.BYTE),
        ('BatteryLifeTime', wintypes.DWORD),
        ('BatteryFullLifeTime', wintypes.DWORD),
    ]

class PowerMonitor:
    def __init__(self):
        pass

    def get_power_status(self):
        """
        Returns:
            dict: {'ac_connected': bool, 'battery_percent': int}
        """
        # Define function prototype
        GetSystemPowerStatus = ctypes.windll.kernel32.GetSystemPowerStatus
        GetSystemPowerStatus.argtypes = [ctypes.POINTER(SYSTEM_POWER_STATUS)]
        GetSystemPowerStatus.restype = wintypes.BOOL

        status = SYSTEM_POWER_STATUS()
        if GetSystemPowerStatus(ctypes.byref(status)):
            return {
                # ACLineStatus: 0=Offline, 1=Online, 255=Unknown
                'ac_connected': status.ACLineStatus != 0,
                'battery_percent': status.BatteryLifePercent
            }
        else:
            return None
