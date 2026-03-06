@echo off
echo ============================================
echo   BlinkTracker - Windows Build Script (v2)
echo ============================================
echo.

:: Check Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Make sure Python is installed and in PATH.
    pause
    exit /b 1
)

:: Install / upgrade PyInstaller
echo [1/5] Installing PyInstaller...
pip install --upgrade pyinstaller
if errorlevel 1 (
    echo ERROR: Failed to install PyInstaller.
    pause
    exit /b 1
)

:: Download model if not present
if not exist "face_landmarker.task" (
    echo [2/5] Downloading face landmarker model...
    python -c "import urllib.request; urllib.request.urlretrieve('https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task', 'face_landmarker.task'); print('Model downloaded.')"
) else (
    echo [2/5] face_landmarker.task already present. Skipping.
)

:: Find mediapipe install path so we can bundle its internal data files
echo [3/5] Locating MediaPipe package...
for /f "delims=" %%i in ('python -c "import mediapipe, os; print(os.path.dirname(mediapipe.__file__))"') do set MP_PATH=%%i
echo     Found: %MP_PATH%

:: Clean any previous build artifacts
if exist "build" rmdir /s /q build
if exist "dist"  rmdir /s /q dist

:: Build the executable
echo [4/5] Building BlinkTracker.exe...
echo     This may take 3-5 minutes...

pyinstaller ^
    --onefile ^
    --noconsole ^
    --name "BlinkTracker" ^
    --add-data "face_landmarker.task;." ^
    --add-data "%MP_PATH%;mediapipe" ^
    --hidden-import "mediapipe" ^
    --hidden-import "mediapipe.tasks" ^
    --hidden-import "mediapipe.tasks.python" ^
    --hidden-import "mediapipe.tasks.python.vision" ^
    --hidden-import "mediapipe.tasks.python.core" ^
    --hidden-import "mediapipe.python" ^
    --hidden-import "mediapipe.python._framework_bindings" ^
    --hidden-import "mediapipe.framework.formats" ^
    --hidden-import "gspread" ^
    --hidden-import "google.oauth2" ^
    --hidden-import "google.oauth2.service_account" ^
    --hidden-import "google.auth" ^
    --hidden-import "google.auth.transport.requests" ^
    --collect-all "mediapipe" ^
    --collect-binaries "mediapipe" ^
    --collect-data "mediapipe" ^
    blink_tracker.py

if errorlevel 1 (
    echo.
    echo ERROR: Build failed. Common fixes:
    echo   1. Make sure you are running this from your virtual env
    echo   2. Run: pip install mediapipe opencv-python numpy gspread google-auth
    echo   3. Try: pip install pyinstaller==6.3.0
    pause
    exit /b 1
)

:: Package output
echo [5/5] Packaging release folder...
if not exist "release" mkdir release
copy "dist\BlinkTracker.exe" "release\BlinkTracker.exe"

if exist "credentials.json" (
    copy "credentials.json" "release\credentials.json"
    echo     credentials.json copied.
) else (
    echo     NOTE: credentials.json not found - user must supply their own.
)

(
echo BlinkTracker - Eye Blink Counter
echo =================================
echo.
echo SETUP:
echo   1. Place your Google service account credentials.json in this folder
echo   2. Double-click BlinkTracker.exe to launch
echo   3. On first run it may take a moment to start the camera
echo.
echo CONTROLS:
echo   Q / Esc  - Quit
echo   H        - Hide/show camera window
echo   L        - Force log to CSV + Google Sheets now
echo.
echo OUTPUT:
echo   blink_log.csv is saved next to BlinkTracker.exe
echo   Google Sheets: "Blink Tracker Log" in your Drive
) > "release\README.txt"

echo.
echo ============================================
echo   BUILD COMPLETE!
echo   Output: release\BlinkTracker.exe
echo   Size will be ~300-500 MB (MediaPipe is large)
echo ============================================
echo.
pause
