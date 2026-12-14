import platform
import subprocess
from core.holo_hud import show_holo_panel

_SYSTEM = platform.system()


def _launch_app(cmd: list[str]) -> None:
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def _open_url(url: str) -> None:
    if _SYSTEM == "Darwin":
        _launch_app(["open", url])
    elif _SYSTEM == "Linux":
        _launch_app(["xdg-open", url])
    else:
        _launch_app(["cmd", "/c", "start", "", url])


def workflows(mode: str) -> str:
    m = (mode or "").strip().lower()

    if m in ("coding", "code", "dev", "work"):
        if _SYSTEM == "Windows":
            _launch_app(["cmd", "/c", "start", "", "code"])
            _launch_app(["cmd", "/c", "start", "", "wt"])
        elif _SYSTEM == "Darwin":
            _launch_app(["open", "-a", "Visual Studio Code"])
            _launch_app(["open", "-a", "Terminal"])
        else:
            _launch_app(["code"])
        _open_url("https://github.com")
        show_holo_panel(
            title="CODING MODE ACTIVATED",
            subtitle="Developer workspace initialized",
            items=[
                {"title": "VS Code", "detail": "Launched code editor"},
                {"title": "Terminal", "detail": "Launched command shell"},
                {"title": "GitHub", "detail": "Opened repository hub"},
            ],
            tag="JARVIS // WORKFLOW ENGINE",
        )
        return "Coding Mode activated: launched VS Code, Terminal, and GitHub."

    if m in ("movie", "cinema", "chill", "netflix"):
        _open_url("https://www.netflix.com")
        show_holo_panel(
            title="MOVIE MODE ACTIVATED",
            subtitle="Entertainment protocol engaged",
            items=[
                {"title": "Netflix", "detail": "Opened streaming portal"},
                {"title": "Tip", "detail": "Say 'open Netflix on TV' to cast to your Sony Google TV"},
            ],
            tag="JARVIS // WORKFLOW ENGINE",
        )
        return "Movie Mode activated: opened Netflix."

    if m in ("study", "focus", "reading"):
        _open_url("https://pomofocus.io")
        show_holo_panel(
            title="FOCUS / STUDY MODE ACTIVATED",
            subtitle="Distraction-free session started",
            items=[
                {"title": "Pomodoro Timer", "detail": "25-minute deep focus session"},
                {"title": "Smart Notes", "detail": "Say 'note this down' anytime to save key points"},
            ],
            tag="JARVIS // WORKFLOW ENGINE",
        )
        return "Focus Mode activated: launched Pomodoro timer."

    return f"Unknown mode '{mode}'. Supported modes: coding, movie, study."


def run(parameters: dict, player=None, **kwargs) -> str:
    return workflows(mode=parameters.get("mode", "coding"))


TOOL = {
    "handler": run,
    "name": "workflows",
    "description": (
        "Activate multi-step JARVIS modes with one command: "
        "'coding' (VS Code + Terminal + GitHub), 'movie' (Netflix), or 'study' (Focus Pomodoro Timer)."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "mode": {
                "type": "string",
                "description": "Mode to activate: coding, movie, or study",
            },
        },
        "required": ["mode"],
    },
}
