import threading
import time

_RUNNING = False
_THREAD: threading.Thread | None = None


def _surveillance_loop() -> None:
    global _RUNNING
    try:
        import cv2
        import numpy as np
        from PIL import ImageGrab
    except ImportError as e:
        print(f"[Surveillance] Missing dependency: {e}")
        _RUNNING = False
        return

    hog = cv2.HOGDescriptor()
    hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())

    win_name = "JARVIS // LIVE SURVEILLANCE"
    cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(win_name, 960, 540)

    # Exclude the surveillance window itself from screen capture on Windows (prevents mirror loop)
    try:
        import ctypes
        hwnd = ctypes.windll.user32.FindWindowW(None, win_name)
        if hwnd:
            ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, 0x00000011)  # WDA_EXCLUDEFROMCAPTURE
    except Exception:
        pass

    while _RUNNING:
        try:
            pil_img = ImageGrab.grab()
            frame = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
            h, w = frame.shape[:2]
            scale = 960.0 / w if w > 960 else 1.0
            if scale != 1.0:
                frame = cv2.resize(frame, (int(w * scale), int(h * scale)))

            boxes, weights = hog.detectMultiScale(
                frame,
                winStride=(8, 8),
                padding=(8, 8),
                scale=1.05,
            )

            count = len(boxes)
            for idx, (x, y, bw, bh) in enumerate(boxes, start=1):
                cv2.rectangle(frame, (x, y), (x + bw, y + bh), (255, 229, 0), 2)
                cv2.putText(
                    frame,
                    f"PERSON #{idx}",
                    (x, max(20, y - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (0, 255, 180),
                    2,
                )

            # Top JARVIS HUD bar
            cv2.rectangle(frame, (0, 0), (frame.shape[1], 44), (15, 25, 35), -1)
            cv2.putText(
                frame,
                f"JARVIS // SURVEILLANCE MODE   |   TARGETS DETECTED: {count}   |   PRESS 'Q' TO EXIT",
                (16, 28),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                (255, 229, 0),
                2,
            )

            cv2.imshow(win_name, frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
        except Exception as e:
            print(f"[Surveillance] Frame error: {e}")
            time.sleep(0.2)

    _RUNNING = False
    cv2.destroyAllWindows()


def surveillance_hud(action: str = "start") -> str:
    global _RUNNING, _THREAD
    act = (action or "start").strip().lower()

    if act == "stop":
        _RUNNING = False
        return "Surveillance HUD stopped."

    if _RUNNING and _THREAD and _THREAD.is_alive():
        return "Surveillance HUD is already running."

    _RUNNING = True
    _THREAD = threading.Thread(target=_surveillance_loop, daemon=True)
    _THREAD.start()
    return (
        "Started JARVIS Live Surveillance HUD! "
        "It is tracking people on your screen with bounding boxes and live count. "
        "Press 'Q' in the window or say 'stop surveillance' to close."
    )


def run(parameters: dict, player=None, **kwargs) -> str:
    return surveillance_hud(action=parameters.get("action", "start"))


TOOL = {
    "handler": run,
    "name": "surveillance_hud",
    "description": (
        "Start or stop JARVIS Live Surveillance HUD on the active screen/camera app. "
        "Detects and tracks all people with bounding boxes and displays the live person count."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "string",
                "description": "Action: 'start' or 'stop'",
            },
        },
        "required": [],
    },
}
