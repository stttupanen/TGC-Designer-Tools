@echo off
rem Builds dist\TGC-Designer-Tools.exe using the Python that is already on your PATH
rem (the same one you use to run "python tgc_gui.py").  Run this from the project folder.

if not exist tgc_gui.py (
    echo Run this from the TGC-Designer-Tools project folder, next to tgc_gui.py.
    pause
    exit /b 1
)

echo Using:
python --version
if errorlevel 1 (
    echo Python was not found on PATH.
    pause
    exit /b 1
)

echo.
echo Installing PyInstaller...
python -m pip install --upgrade pyinstaller
if errorlevel 1 goto failed

echo.
echo Building the exe, this takes a few minutes...
python -m PyInstaller --clean --noupx --onefile --noconfirm ^
    --version-file file-version.txt ^
    --name TGC-Designer-Tools ^
    --collect-data pyproj ^
    --collect-all laspy ^
    --collect-all lazrs ^
    --collect-all skimage ^
    tgc_gui.py
if errorlevel 1 goto failed

echo.
echo Done: %cd%\dist\TGC-Designer-Tools.exe
pause
exit /b 0

:failed
echo.
echo Build failed, see the messages above.
pause
exit /b 1
