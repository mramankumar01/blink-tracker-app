# Blink Tracker — Setup Guide

## What It Does
- Uses your webcam + AI (MediaPipe Face Mesh) to detect eye blinks in real-time
- Counts blinks per minute and per hour
- Logs timestamped data to a local CSV file every 60 seconds
- Shows a live overlay with stats (can be hidden to run in background)

---

## Step 1: Install Python Dependencies

```bash
pip install opencv-python mediapipe numpy
```

Or use the requirements file:
```bash
pip install -r requirements.txt
```

---

## Step 2: Run the App

```bash
python blink_tracker.py
```

On first run, the app will automatically download the MediaPipe face model (~1.7 MB). This only happens once.

---

## Controls (while the window is focused)

| Key | Action |
|-----|--------|
| `Q` or `Esc` | Quit and show session summary |
| `H` | Hide/show the video window (runs silently in background) |
| `L` | Force an immediate log to CSV |
| `I` | Open the eye health info page in your browser |

---

## CSV Log

Every 60 seconds the app appends a row to **`blink_log.csv`** in the same folder as the app. You can open it directly in Excel or Google Sheets.

| Timestamp | Date | Time | Blinks/Min | Blinks/Hr | Total Blinks | Session (min) |
|-----------|------|------|------------|-----------|--------------|----------------|
| 2026-03-05T14:32:00 | 2026-03-05 | 14:32:00 | 18 | 210 | 847 | 47.2 |

---

## Configuration (edit top of blink_tracker.py)

```python
EAR_THRESHOLD        = 0.22  # Sensitivity — raise to 0.25 if too many false blinks
EAR_CONSEC_FRAMES    = 2     # Frames eye must be closed to count as a blink
LOG_INTERVAL_SECONDS = 60    # How often to write a row to the CSV
CAMERA_INDEX         = 0     # Try 1 or 2 if the wrong camera is selected
```

### Calibration Tips
- If too many false blinks: raise `EAR_THRESHOLD` to 0.25
- If missing blinks: lower `EAR_THRESHOLD` to 0.20
- Normal blink rate is 15–20 per minute; below 10/min is associated with screen fatigue

---

## Running in Background (no window)

Press `H` after starting to hide the camera window. The app continues tracking
and logging to CSV silently. Press `Q` in the terminal to stop.

For a fully headless run, edit the script and set `show_window = False` at startup.

---

## Packaging as a Windows .exe

You can build a standalone `BlinkTracker.exe` that runs on any Windows machine without Python installed. A `build_windows.bat` script is included to handle everything automatically.

### Prerequisites
- Python and your virtual environment must be set up (Steps 1 above)
- All dependencies must be installed
- `face_landmarker.task` should already be present (run the app once first)

### Steps

**1. Open Git Bash and activate your virtual environment:**
```bash
cd "your/project/folder"
env/Scripts/activate
```

**2. Set the MediaPipe path (required by the build script):**
```bash
MP_PATH=$(python -c "import mediapipe, os; print(os.path.dirname(mediapipe.__file__))")
```

**3. Run the build command:**
```bash
pyinstaller \
    --onedir \
    --noconsole \
    --name "BlinkTracker" \
    --add-data "face_landmarker.task;." \
    --add-data "info.html;." \
    --add-data "$MP_PATH;mediapipe" \
    --hidden-import "mediapipe" \
    --hidden-import "mediapipe.tasks" \
    --hidden-import "mediapipe.tasks.python" \
    --hidden-import "mediapipe.tasks.python.vision" \
    --hidden-import "mediapipe.tasks.python.core" \
    --hidden-import "mediapipe.python" \
    --hidden-import "mediapipe.python._framework_bindings" \
    --collect-all "mediapipe" \
    --collect-binaries "mediapipe" \
    --collect-data "mediapipe" \
    blink_tracker.py
```

Build takes **3–5 minutes**. When complete, your app is in the `dist/BlinkTracker/` folder.

**4. Test it:**

Navigate to `dist/BlinkTracker/` and double-click `BlinkTracker.exe`. Test it from this folder — not from inside your project — to confirm it runs without Python.

**5. Share it:**

Zip the entire `dist/BlinkTracker/` folder and share it. The recipient just extracts and double-clicks `BlinkTracker.exe` — no Python, no setup required.

> **Note:** The `--onedir` flag is used instead of `--onefile` intentionally. `--onefile` packs everything into a single `.exe` but re-extracts it on every launch, causing a ~30 second startup delay. `--onedir` starts in 2–3 seconds.

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| Camera not found | Change `CAMERA_INDEX = 1` or `2` |
| Too many false blinks | Increase `EAR_THRESHOLD` to 0.25 |
| Missing real blinks | Decrease `EAR_THRESHOLD` to 0.20 |
| Face not detected | Ensure good lighting, face the camera straight-on |
| `mediapipe` install fails | Try `pip install mediapipe --pre` |
| Model download fails | Manually download `face_landmarker.task` from [MediaPipe Models](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task) and place it next to `blink_tracker.py` |
| `.exe` crashes on launch | Run build with `--console` instead of `--noconsole` to see the error message |
| `.exe` slow to start | Make sure you used `--onedir` not `--onefile` |
