@echo off
cd /d "%~dp0"
set OUT=%LOCALAPPDATA%\busuko_build

where py >nul 2>nul
if %errorlevel%==0 (set PY=py) else (set PY=python)

%PY% -m pip install pyinstaller pygame-ce pydub numpy pypresence pillow mutagen
if errorlevel 1 goto fail

set EXTRA=
if exist "Default songs" set EXTRA=%EXTRA% --add-data "Default songs;Default songs"
if exist "music images" set EXTRA=%EXTRA% --add-data "music images;music images"

%PY% -m PyInstaller --onefile --windowed --noconfirm --workpath "%OUT%\work" --distpath "%OUT%\dist" --name "busuko shell 18" --icon "AppIconShells.ico" --add-data "AppIconShells.ico;." --add-data "musiclogo.png;." %EXTRA% busuko_shell_18.py
if errorlevel 1 goto fail

copy /y "background*.png" "%OUT%\dist\" >nul 2>nul
echo built %OUT%\dist\busuko shell 18.exe
explorer "%OUT%\dist"
pause
exit /b 0

:fail
echo build failed
pause
exit /b 1
