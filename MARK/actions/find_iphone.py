import platform
import subprocess

_SYSTEM = platform.system()


def _open_url(url: str) -> None:
    if _SYSTEM == "Darwin":
        subprocess.Popen(["open", url])
    elif _SYSTEM == "Linux":
        subprocess.Popen(["xdg-open", url])
    else:
        subprocess.Popen(["cmd", "/c", "start", "", url], shell=False)


def find_iphone() -> str:
    _open_url("https://www.icloud.com/find")
    return (
        "Opened iCloud Find My in your logged-in browser. "
        "Now use browser_control to click 'Play Sound' to ring the iPhone."
    )


def run(parameters: dict, player=None, **kwargs) -> str:
    return find_iphone()


TOOL = {
    "handler": run,
    "name": "find_iphone",
    "description": (
        "Open Apple iCloud Find My in the user's already-logged-in browser (no password needed) "
        "so JARVIS can click 'Play Sound' to ring the iPhone. Ask for confirmation first."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {},
        "required": [],
    },
}
