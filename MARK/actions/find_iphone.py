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
    return (
        "Do NOT open a new tab if iCloud Find My is already open. "
        "Use browser_control on the active Chrome tab (or go_to https://www.icloud.com/find once) "
        "and click 'Play Sound' to ring the iPhone."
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
