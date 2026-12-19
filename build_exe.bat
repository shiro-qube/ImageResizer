@echo off
setlocal

cd /d "%~dp0"

echo ==================================================
echo  ImageResizer.exe Build Script
echo ==================================================
echo.

set "PY_CMD="
python --version >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=python"
) else (
    py -3 --version >nul 2>&1
    if not errorlevel 1 (
        set "PY_CMD=py -3"
    )
)

if "%PY_CMD%"=="" (
    echo [ERROR] Python 3.8 or later was not found in PATH.
    pause
    exit /b 1
)

echo Using Python command: %PY_CMD%
echo.

echo [1/4] Creating temporary build environment...
if exist ".build_venv" rmdir /s /q ".build_venv"
%PY_CMD% -m venv .build_venv
if errorlevel 1 (
    echo [ERROR] Failed to create virtual environment.
    pause
    exit /b 1
)

set "VENV_PY=.build_venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo [ERROR] Virtual environment python.exe was not found.
    pause
    exit /b 1
)

echo [2/4] Installing Pillow and PyInstaller...
"%VENV_PY%" -m pip install --upgrade pip
"%VENV_PY%" -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
    echo [ERROR] Failed to install required packages.
    rmdir /s /q ".build_venv"
    pause
    exit /b 1
)

echo [3/4] Building ImageResizer.exe...
if exist "ImageResizer.exe" del /f /q "ImageResizer.exe"
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"
if exist "ImageResizer.spec" del /f /q "ImageResizer.spec"

"%VENV_PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --name "ImageResizer" --add-data "static;static" app.py
if errorlevel 1 (
    echo [ERROR] PyInstaller build failed. See log above for details.
    rmdir /s /q ".build_venv"
    pause
    exit /b 1
)

if not exist "dist\ImageResizer.exe" (
    echo [ERROR] dist\ImageResizer.exe was not generated.
    rmdir /s /q ".build_venv"
    pause
    exit /b 1
)

echo [4/4] Moving executable and cleaning up temporary files...
move /y "dist\ImageResizer.exe" "ImageResizer.exe" >nul
if exist ".build_venv" rmdir /s /q ".build_venv"
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"
if exist "ImageResizer.spec" del /f /q "ImageResizer.spec"

echo.
echo ==================================================
echo  Build Complete! ImageResizer.exe is ready.
echo ==================================================
pause