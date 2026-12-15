import platform
import subprocess
from core.holo_hud import show_holo_panel

_SYSTEM = platform.system()


def _open_url(url: str) -> None:
    if _SYSTEM == "Darwin":
        subprocess.Popen(["open", url])
    elif _SYSTEM == "Linux":
        subprocess.Popen(["xdg-open", url])
    else:
        subprocess.Popen(["cmd", "/c", "start", "", url], shell=False)


def find_iphone() -> str:
    url = "https://www.icloud.com/find"
    _open_url(url)
    show_holo_panel(
        title="FIND MY IPHONE",
        subtitle="Opened Apple iCloud Find My",
        items=[
            {"title": "Play Sound", "detail": "Select your iPhone in iCloud Find My and click 'Play Sound' to ring it."},
        ],
        tag="JARVIS // DEVICE LOCATOR",
    )
    return "Opened iCloud Find My so you can ring and locate your iPhone."


def run(parameters: dict, player=None, **kwargs) -> str:
    return find_iphone()


TOOL = {
    "handler": run,
    "name": "find_iphone",
    "description": (
        "Help locate or ring a misplaced iPhone. Ask the user for confirmation before ringing/opening iCloud Find My."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {},
        "required": [],
    },
}
