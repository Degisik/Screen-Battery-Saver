@echo off
echo Building EXE...
venv\Scripts\pyinstaller --noconsole --onefile --clean --name "Screen Battery Saver" --icon "icon.ico" --add-data "code.html;." --add-data "blank.html;." --add-data "icon.ico;." --hidden-import="plyer.platforms.win.notification" main.pyw
echo Build Complete.
pause
