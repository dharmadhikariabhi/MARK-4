"""
Advanced Robust Security Guard Plugin for JARVIS Mark LIV
Fixes owner false-alarm recognition and accurately reports captured intruder history.
"""

import cv2
import threading
import time
import os
import platform
import subprocess
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QApplication

# Base paths
BASE_DIR = Path(__file__).resolve().parent.parent
CAPTURES_DIR = BASE_DIR / "security_captures"
CAPTURES_DIR.mkdir(parents=True, exist_ok=True)
OWNER_PHOTO_PATH = BASE_DIR / "owner.jpg"

# Global State
_monitor_thread = None
_stop_event = threading.Event()
_is_monitoring = False
_last_alert_time = 0.0
_captured_records = []
_owner_encoding = None

# Face Recognition
try:
    import face_recognition
    FACE_REC_AVAILABLE = True
except ImportError:
    FACE_REC_AVAILABLE = False


def _load_owner_profile():
    global _owner_encoding
    if not FACE_REC_AVAILABLE:
        return False
    if OWNER_PHOTO_PATH.exists():
        try:
            owner_image = face_recognition.load_image_file(str(OWNER_PHOTO_PATH))
            encodings = face_recognition.face_encodings(owner_image)
            if encodings:
                _owner_encoding = encodings[0]
                return True
        except Exception as e:
            print(f"[Security] Error loading owner photo: {e}")
    return False


def _play_alarm_buzzer():
    """Plays siren alarm."""
    def _buzzer_worker():
        try:
            if platform.system() == "Windows":
                import winsound
                for _ in range(3):
                    winsound.Beep(2600, 160)
                    winsound.Beep(1600, 160)
                    winsound.Beep(2600, 160)
                    time.sleep(0.06)
        except Exception:
            pass
    threading.Thread(target=_buzzer_worker, daemon=True).start()


def _open_image_viewer(file_path: str):
    try:
        sys_os = platform.system()
        if sys_os == "Windows":
            os.startfile(file_path)
        elif sys_os == "Darwin":
            subprocess.Popen(["open", file_path])
        else:
            subprocess.Popen(["xdg-open", file_path])
    except Exception as e:
        print(f"[Security] Failed to open image: {e}")


# ── Full-Screen High-Impact Red Warning Display ─────────────────────────────
class WarningOverlay(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(25)

        self.icon_label = QLabel("⚠️")
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setFont(QFont("Segoe UI Emoji", 120))
        layout.addWidget(self.icon_label)

        self.title_label = QLabel("⚠️  WARNING! RESTRICTED ACCESS  ⚠️")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setFont(QFont("Courier New", 32, QFont.Weight.Bold))
        self.title_label.setStyleSheet("color: #ff0033; letter-spacing: 4px;")
        layout.addWidget(self.title_label)

        self.sub_label = QLabel("UNAUTHORIZED PERSON DETECTED\nPHOTO CAPTURED & SAVED")
        self.sub_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sub_label.setFont(QFont("Courier New", 20, QFont.Weight.Bold))
        self.sub_label.setStyleSheet("color: #ffffff; letter-spacing: 2px;")
        layout.addWidget(self.sub_label)

        self.flash_state = False
        self.flash_timer = QTimer(self)
        self.flash_timer.timeout.connect(self._flash)
        self.dismiss_timer = QTimer(self)
        self.dismiss_timer.setSingleShot(True)
        self.dismiss_timer.timeout.connect(self._close)

    def trigger(self):
        self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self.flash_state = False
        self.flash_timer.start(200)
        self.dismiss_timer.start(8000)

    def _flash(self):
        self.flash_state = not self.flash_state
        if self.flash_state:
            self.setStyleSheet("background-color: #4a0007; border: 18px solid #ff0022;")
            self.title_label.setStyleSheet("color: #ffff00; letter-spacing: 4px;")
        else:
            self.setStyleSheet("background-color: #120002; border: 18px solid #880011;")
            self.title_label.setStyleSheet("color: #ff0022; letter-spacing: 4px;")

    def _close(self):
        self.flash_timer.stop()
        self.hide()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Space, Qt.Key.Key_Return):
            self._close()


class _Bridge(QObject):
    show_warning_sig = pyqtSignal()

_bridge = _Bridge()
_warning_window = None


def _init_warning_window():
    global _warning_window
    if _warning_window is None and QApplication.instance():
        _warning_window = WarningOverlay()
        _bridge.show_warning_sig.connect(_warning_window.trigger)


def _robust_security_loop(player_notify, speak_callback):
    global _last_alert_time, _is_monitoring, _captured_records, _owner_encoding

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        if player_notify:
            player_notify("ERR: Security Guard — Webcam inaccessible.")
        _is_monitoring = False
        return

    for _ in range(5):
        cap.read()
        time.sleep(0.05)

    has_owner = _load_owner_profile()
    if player_notify:
        if has_owner:
            player_notify("SYS: Owner face profile loaded successfully.")
        else:
            player_notify("SYS: [CRITICAL] 'owner.jpg' missing in root folder!")

    avg_background = None

    while not _stop_event.is_set():
        ret, frame = cap.read()
        if not ret or frame is None:
            break

        # Motion detection
        frame_small = cv2.resize(frame, (480, 360))
        gray = cv2.cvtColor(frame_small, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (21, 21), 0)

        if avg_background is None:
            avg_background = gray.astype("float")
            continue

        cv2.accumulateWeighted(gray, avg_background, 0.5)
        frame_delta = cv2.absdiff(gray, cv2.convertScaleAbs(avg_background))
        thresh = cv2.threshold(frame_delta, 25, 255, cv2.THRESH_BINARY)[1]
        thresh = cv2.dilate(thresh, None, iterations=2)
        contours, _ = cv2.findContours(thresh.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        motion_detected = any(cv2.contourArea(c) > 2800 for c in contours)

        now = time.time()
        if motion_detected and (now - _last_alert_time > 8):
            is_owner = False
            
            # Robust Face Check with 0.58 tolerance
            if FACE_REC_AVAILABLE and _owner_encoding is not None:
                rgb_small = cv2.cvtColor(cv2.resize(frame, (0, 0), fx=0.4, fy=0.4), cv2.COLOR_BGR2RGB)
                face_locations = face_recognition.face_locations(rgb_small)
                if face_locations:
                    encodings = face_recognition.face_encodings(rgb_small, face_locations)
                    for enc in encodings:
                        # 0.58 tolerance correctly recognizes owner even with slight angle/lighting changes
                        matches = face_recognition.compare_faces([_owner_encoding], enc, tolerance=0.58)
                        if True in matches:
                            is_owner = True
                            break

            # ── OWNER DETECTED ──
            if is_owner:
                _last_alert_time = now
                if player_notify:
                    player_notify("SYS: Owner identity verified. Welcome back, Sir!")
                if speak_callback:
                    speak_callback("Welcome back, Sir. Identity verified. Disarming security.")
                _stop_event.set()
                break

            # ── INTRUDER DETECTED ──
            else:
                _last_alert_time = now
                dt_now = datetime.now()
                time_label = dt_now.strftime("%I:%M:%S %p")
                file_stamp = dt_now.strftime("%Y%m%d_%H%M%S")

                photo_name = f"intruder_{file_stamp}.jpg"
                photo_path = str(CAPTURES_DIR / photo_name)
                cv2.imwrite(photo_path, frame)

                _captured_records.append({
                    "time": time_label,
                    "file_path": photo_path,
                    "file_name": photo_name
                })

                _bridge.show_warning_sig.emit()
                _play_alarm_buzzer()

                if player_notify:
                    player_notify(f"SYS: [ALERT] Intruder snapshot saved: {photo_name}")
                if speak_callback:
                    speak_callback("Warning! Access Denied! Your face has been recorded.")

        time.sleep(0.08)

    cap.release()
    _is_monitoring = False


def run(params: dict, player=None, session_memory=None, speak=None) -> str:
    global _monitor_thread, _stop_event, _is_monitoring, _captured_records

    _init_warning_window()
    action = str(params.get("action", "")).lower().strip()
    notify = getattr(player, "write_log", None) if player else None
    show_content = getattr(player, "show_content", None) if player else None

    if action in ["start", "watch", "arm"]:
        if _is_monitoring:
            return "Security guard is already actively guarding."

        _stop_event.clear()
        _is_monitoring = True
        # Do NOT wipe _captured_records here so previous session logs are not lost!
        _monitor_thread = threading.Thread(
            target=_robust_security_loop,
            args=(notify, speak),
            daemon=True,
            name="robust-security-guard"
        )
        _monitor_thread.start()
        if notify:
            notify("SYS: Security Guard Active — Monitoring with 0.58 face tolerance.")
        return "I am now guarding your computer. I will verify your face and disarm automatically, or sound the alarm for intruders."

    elif action in ["stop", "disarm"]:
        if not _is_monitoring:
            return f"Security guard is already stopped. {_format_history(show_content)}"
        _stop_event.set()
        _is_monitoring = False
        if notify:
            notify("SYS: Security Guard Disarmed.")
        return f"Security guard disarmed. {_format_history(show_content)}"

    elif action in ["check", "history", "show_photos", "who_came"]:
        return _format_history(show_content)

    return _format_history(show_content)


def _format_history(show_content_fn=None) -> str:
    global _captured_records, _is_monitoring
    status_str = "ACTIVE" if _is_monitoring else "INACTIVE"

    if not _captured_records:
        return (
            f"Security Status is {status_str}. Absolutely no intruders or unauthorized "
            f"movements were detected while you were away. No photos were taken."
        )

    # If there ARE intruder records:
    summary_lines = [f"=== SECURITY INTRUSION LOG ({len(_captured_records)} Events) ==="]
    for idx, rec in enumerate(_captured_records, 1):
        summary_lines.append(f"{idx}. Time: {rec['time']} | File: {rec['file_name']}")

    summary_text = "\n".join(summary_lines)
    if show_content_fn:
        show_content_fn("INTRUDER LOG", summary_text)

    # Open the latest intruder photo automatically
    latest_photo = _captured_records[-1]["file_path"]
    _open_image_viewer(latest_photo)

    recent_times = ", ".join([r["time"] for r in _captured_records[-3:]])
    return (
        f"ATTENTION: Yes, someone was detected near your laptop! The security alarm was triggered "
        f"and {len(_captured_records)} photo(s) were captured at: {recent_times}. "
        f"I have opened the captured photo on your screen."
    )


PLUGIN = {
    "name": "security_guard",
    "description": (
        "Controls laptop security guard and intruder checks. "
        "MUST be called when the user says: 'keep watch', 'guard laptop', 'did anyone come', "
        "'check who came', 'show intruder photos', 'who was here', 'kon aala hota ka', or 'stop watch'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "'start' to guard, 'stop' to disarm, 'check' to query if anyone came"
            }
        },
        "required": ["action"]
    }
}