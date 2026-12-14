import threading
import time
from core.holo_hud import show_holo_panel

_TIMER_THREAD: threading.Thread | None = None
_CANCEL_EVENT = threading.Event()


def _timer_worker(minutes: float, label: str) -> None:
    total_sec = int(minutes * 60)
    if _CANCEL_EVENT.wait(timeout=total_sec):
        return
    show_holo_panel(
        title="TIMER COMPLETE!",
        subtitle=f"{label} ({minutes:g} min) finished.",
        items=[{"title": "TIME IS UP", "detail": "Take a short break or start your next session."}],
        tag="JARVIS // FOCUS TIMER",
    )


def focus_timer(action: str = "start", minutes: float = 25, label: str = "Focus Session") -> str:
    global _TIMER_THREAD
    act = (action or "start").strip().lower()

    if act == "stop":
        _CANCEL_EVENT.set()
        return "Focus timer cancelled."

    _CANCEL_EVENT.set()
    time.sleep(0.05)
    _CANCEL_EVENT.clear()

    _TIMER_THREAD = threading.Thread(target=_timer_worker, args=(minutes, label), daemon=True)
    _TIMER_THREAD.start()

    show_holo_panel(
        title=f"TIMER STARTED: {minutes:g} MIN",
        subtitle=label,
        items=[{"title": "COUNTDOWN ACTIVE", "detail": f"JARVIS will alert you in {minutes:g} minutes."}],
        tag="JARVIS // FOCUS TIMER",
    )
    return f"Started {minutes:g}-minute timer for '{label}'."


def run(parameters: dict, player=None, **kwargs) -> str:
    return focus_timer(
        action=parameters.get("action", "start"),
        minutes=float(parameters.get("minutes", 25)),
        label=parameters.get("label", "Focus Session"),
    )


TOOL = {
    "handler": run,
    "name": "focus_timer",
    "description": "Start or stop a Pomodoro / Focus countdown timer (e.g. 25 minutes) with a JARVIS Holo-HUD alert when done.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "string", "description": "'start' or 'stop'"},
            "minutes": {"type": "number", "description": "Duration in minutes (default 25)."},
            "label": {"type": "string", "description": "Label for the timer (e.g. Study, Coding, Break)."},
        },
        "required": [],
    },
}
