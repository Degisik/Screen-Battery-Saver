@echo off
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
)
call venv\Scripts\activate.bat
echo Installing dependencies...
pip install customtkinter pywin32 pystray pillow screen_brightness_control plyer pywebview
echo Starting Application...
start "" pythonw main.pyw
exit
