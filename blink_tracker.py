"""
Blink Tracker - Background Eye Blink Counter
Counts blinks per minute/hour and logs to CSV (local file)

Compatible with mediapipe >= 0.10 (new Tasks API)
"""

import csv
import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision
import numpy as np
import urllib.request
import time
import datetime
import sys
import os
from collections import deque
import webbrowser
import tempfile
import shutil

# ─── Configuration ────────────────────────────────────────────────────────────

EAR_THRESHOLD        = 0.22   # Eye Aspect Ratio below this = eye closed
EAR_CONSEC_FRAMES    = 2      # Consecutive frames needed to count a blink
LOG_INTERVAL_SECONDS = 60     # Log to CSV every N seconds
CAMERA_INDEX         = 0      # Webcam index (0 = default)

# ─── Path resolution (works as .py script AND as PyInstaller .exe) ────────────

def _base_dir():
    """Where bundled data files live (model file)."""
    if getattr(sys, "frozen", False):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))

def _app_dir():
    """Folder next to the .exe (or script) — where user files are written."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

CSV_LOG_PATH = os.path.join(_app_dir(), "blink_log.csv")
MODEL_PATH   = os.path.join(_base_dir(), "face_landmarker.task")
MODEL_URL    = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"

# ─── Eye landmark indices (MediaPipe 478-point mesh) ─────────────────────────

LEFT_EYE  = [362, 385, 387, 263, 373, 380]
RIGHT_EYE = [33,  160, 158, 133, 153, 144]

# ─── Model download ──────────────────────────────────────────────────────────

def ensure_model():
    if not os.path.exists(MODEL_PATH):
        print(f"Downloading face landmarker model (~1.7 MB)...")
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
        print("✓ Model downloaded.")


# ─── Info Page ────────────────────────────────────────────────────────────────

def open_info_page():
    """Open the blink health info page in the default browser."""
    # Look for info.html next to the .exe / script first
    local_path = os.path.join(_app_dir(), "info.html")
    bundled_path = os.path.join(_base_dir(), "info.html")

    if os.path.exists(local_path):
        webbrowser.open(f"file:///{local_path.replace(chr(92), '/')}")
    elif os.path.exists(bundled_path):
        # Copy bundled file to a temp location so browser can open it
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".html")
        shutil.copy(bundled_path, tmp.name)
        webbrowser.open(f"file:///{tmp.name.replace(chr(92), '/')}")
    else:
        print("⚠  info.html not found.")

# ─── EAR Calculation ─────────────────────────────────────────────────────────

def eye_aspect_ratio(landmarks, eye_indices, image_w, image_h):
    pts = np.array([
        (landmarks[i].x * image_w, landmarks[i].y * image_h)
        for i in eye_indices
    ])
    v1 = np.linalg.norm(pts[1] - pts[5])
    v2 = np.linalg.norm(pts[2] - pts[4])
    h  = np.linalg.norm(pts[0] - pts[3])
    return (v1 + v2) / (2.0 * h + 1e-6)

# ─── CSV Logger ───────────────────────────────────────────────────────────────

class CSVLogger:
    HEADERS = ["Timestamp", "Date", "Time",
                "Blinks This Minute", "Blinks This Hour",
                "Total Blinks", "Session Duration (min)"]

    def __init__(self, path):
        self.path = path
        if not os.path.exists(path):
            with open(path, "w", newline="") as f:
                csv.writer(f).writerow(self.HEADERS)
            print(f"✓ CSV log created: {os.path.abspath(path)}")
        else:
            print(f"✓ CSV log: appending to {os.path.abspath(path)}")

    def log(self, blinks_minute, blinks_hour, total_blinks, session_minutes):
        try:
            now = datetime.datetime.now()
            with open(self.path, "a", newline="") as f:
                csv.writer(f).writerow([
                    now.isoformat(),
                    now.strftime("%Y-%m-%d"),
                    now.strftime("%H:%M:%S"),
                    blinks_minute,
                    blinks_hour,
                    total_blinks,
                    round(session_minutes, 1)
                ])
        except Exception as e:
            print(f"⚠  CSV log error: {e}")

# ─── Blink Tracker Core ───────────────────────────────────────────────────────

class BlinkTracker:
    def __init__(self):
        self.total_blinks        = 0
        self.blink_timestamps    = deque()
        self.ear_counter         = 0
        self.session_start       = time.time()
        self.last_log_time       = time.time()
        self._minute_start       = time.time()
        self._last_minute_blinks = 0
        self.minute_history      = deque(maxlen=60)
        self.csv_logger          = CSVLogger(CSV_LOG_PATH)

    def update(self, ear):
        now = time.time()

        if ear < EAR_THRESHOLD:
            self.ear_counter += 1
        else:
            if self.ear_counter >= EAR_CONSEC_FRAMES:
                self.total_blinks += 1
                self.blink_timestamps.append(now)
                self._last_minute_blinks += 1
            self.ear_counter = 0

        # Drop timestamps older than 1 hour
        cutoff = now - 3600
        while self.blink_timestamps and self.blink_timestamps[0] < cutoff:
            self.blink_timestamps.popleft()

        # Periodic CSV log
        if now - self.last_log_time >= LOG_INTERVAL_SECONDS:
            self._do_log()
            self.last_log_time = now

        # Minute bucket
        if now - self._minute_start >= 60:
            self.minute_history.append(self._last_minute_blinks)
            self._last_minute_blinks = 0
            self._minute_start = now

    def _do_log(self):
        mins = (time.time() - self.session_start) / 60
        self.csv_logger.log(
            self.blinks_per_minute, self.blinks_per_hour,
            self.total_blinks, mins
        )
        print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] "
              f"Logged → {self.blinks_per_minute}/min | "
              f"{self.blinks_per_hour}/hr | Total: {self.total_blinks}  [CSV ✓]")

    @property
    def blinks_per_minute(self):
        cutoff = time.time() - 60
        return sum(1 for t in self.blink_timestamps if t >= cutoff)

    @property
    def blinks_per_hour(self):
        return len(self.blink_timestamps)

    @property
    def session_duration_str(self):
        elapsed = int(time.time() - self.session_start)
        h, r = divmod(elapsed, 3600)
        m, s = divmod(r, 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

# ─── Display Overlay ──────────────────────────────────────────────────────────

def draw_overlay(frame, tracker, ear):
    h, w = frame.shape[:2]
    overlay = frame.copy()
    cv2.rectangle(overlay, (10, 10), (340, 180), (15, 15, 15), -1)
    cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)

    def txt(text, y, color=(220, 220, 220), scale=0.6, thick=1):
        cv2.putText(frame, text, (20, y), cv2.FONT_HERSHEY_SIMPLEX,
                    scale, color, thick, cv2.LINE_AA)

    txt("BLINK TRACKER", 35, (100, 220, 255), 0.65, 2)
    txt(f"Blinks/min :  {tracker.blinks_per_minute:>4}", 65,  (180, 255, 180))
    txt(f"Blinks/hr  :  {tracker.blinks_per_hour:>4}",  90,  (180, 220, 255))
    txt(f"Total      :  {tracker.total_blinks:>4}",     115,  (255, 220, 150))
    txt(f"Session    :  {tracker.session_duration_str}", 140, (200, 200, 200))
    txt(f"EAR        :  {ear:.3f}",                     165,  (150, 150, 150), 0.5)

    now = time.time()
    if any(t > now - 0.3 for t in tracker.blink_timestamps):
        cv2.rectangle(frame, (0, 0), (w, h), (0, 255, 150), 3)
        cv2.putText(frame, "BLINK!", (w//2 - 60, h//2),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 150), 3, cv2.LINE_AA)

    cv2.putText(frame, "CSV ON", (w - 100, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 200, 100), 1, cv2.LINE_AA)
    # Info button hint bottom-right
    cv2.putText(frame, "I = info", (w - 100, 45),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (100, 220, 255), 1, cv2.LINE_AA)
    return frame

# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    print("=" * 50)
    print("  BLINK TRACKER - Starting up")
    print("=" * 50)

    ensure_model()

    base_opts  = mp_python.BaseOptions(model_asset_path=MODEL_PATH)
    face_opts  = mp_vision.FaceLandmarkerOptions(
        base_options=base_opts,
        output_face_blendshapes=False,
        output_facial_transformation_matrixes=False,
        num_faces=1,
        min_face_detection_confidence=0.5,
        min_face_presence_confidence=0.5,
        min_tracking_confidence=0.5,
        running_mode=mp_vision.RunningMode.VIDEO
    )
    landmarker = mp_vision.FaceLandmarker.create_from_options(face_opts)

    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        print("❌ Cannot open camera. Try changing CAMERA_INDEX.")
        sys.exit(1)

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    tracker = BlinkTracker()
    show_window = True

    print("\nControls:")
    print("  Q / Esc  — Quit")
    print("  H        — Hide/show window")
    print(f"  L        — Force log to CSV now")
    print(f"\n  Log file: {CSV_LOG_PATH}\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            time.sleep(0.05)
            continue

        frame = cv2.flip(frame, 1)
        ih, iw = frame.shape[:2]

        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image  = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        timestamp_ms = int(time.time() * 1000)
        results = landmarker.detect_for_video(mp_image, timestamp_ms)

        ear = 0.3
        if results.face_landmarks:
            lms = results.face_landmarks[0]
            left_ear  = eye_aspect_ratio(lms, LEFT_EYE,  iw, ih)
            right_ear = eye_aspect_ratio(lms, RIGHT_EYE, iw, ih)
            ear = (left_ear + right_ear) / 2.0

        tracker.update(ear)

        if show_window:
            display = draw_overlay(frame, tracker, ear)
            cv2.imshow("Blink Tracker  (Q=quit  H=hide  L=log)", display)

        key = cv2.waitKey(1) & 0xFF
        if key in (ord('q'), 27):
            break
        elif key == ord('h'):
            show_window = not show_window
            if not show_window:
                cv2.destroyAllWindows()
                print("Window hidden — tracking in background. Press Ctrl+C to stop.")
        elif key == ord('l'):
            tracker._do_log()
        elif key == ord('i'):
            open_info_page()
            print("Opening eye health info page...")

    cap.release()
    cv2.destroyAllWindows()
    landmarker.close()

    print("\n" + "=" * 50)
    print("  SESSION SUMMARY")
    print("=" * 50)
    print(f"  Duration     : {tracker.session_duration_str}")
    print(f"  Total Blinks : {tracker.total_blinks}")
    elapsed_min = (time.time() - tracker.session_start) / 60
    print(f"  Avg/minute   : {tracker.total_blinks / max(1, elapsed_min):.1f}")
    print(f"  Log saved to : {CSV_LOG_PATH}")
    print("=" * 50)
    tracker._do_log()
    print("Goodbye!")

if __name__ == "__main__":
    main()
