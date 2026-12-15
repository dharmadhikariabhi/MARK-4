import json
import platform
import subprocess
import sys
from pathlib import Path

_SYSTEM = platform.system()
_ICLOUD_CFG = Path(__file__).resolve().parent.parent / "config" / "icloud_config.json"


def _open_url(url: str) -> None:
    if _SYSTEM == "Darwin":
        subprocess.Popen(["open", url])
    elif _SYSTEM == "Linux":
        subprocess.Popen(["xdg-open", url])
    else:
        subprocess.Popen(["cmd", "/c", "start", "", url], shell=False)


def find_iphone() -> str:
    if _ICLOUD_CFG.exists():
        try:
            cfg = json.loads(_ICLOUD_CFG.read_text(encoding="utf-8"))
            apple_id = cfg.get("apple_id", "").strip()
            password = cfg.get("password", "").strip()
            if apple_id and password:
                try:
                    from pyicloud import PyiCloudService
                except ImportError:
                    subprocess.run([sys.executable, "-m", "pip", "install", "pyicloud"], capture_output=True)
                    from pyicloud import PyiCloudService

                api = PyiCloudService(apple_id, password)
                if api.requires_2fa:
                    return (
                        "iCloud requires 2FA verification once. "
                        "Opening iCloud Find My in browser as fallback."
                    )
                api.iphone.play_sound()
                return "Ringing your iPhone now via iCloud!"
        except Exception as e:
            _open_url("https://www.icloud.com/find")
            return f"Could not ring directly ({e}). Opened iCloud Find My in browser."

    _ICLOUD_CFG.parent.mkdir(parents=True, exist_ok=True)
    if not _ICLOUD_CFG.exists():
        _ICLOUD_CFG.write_text(
            json.dumps({"apple_id": "", "password": ""}, indent=2),
            encoding="utf-8",
        )
    _open_url("https://www.icloud.com/find")
    return (
        "Opened iCloud Find My. To ring your iPhone directly by voice next time, "
        f"add your Apple ID & password in {_ICLOUD_CFG}."
    )


def run(parameters: dict, player=None, **kwargs) -> str:
    return find_iphone()


TOOL = {
    "handler": run,
    "name": "find_iphone",
    "description": (
        "Ring a misplaced iPhone directly via iCloud (pyicloud) or open Apple iCloud Find My. "
        "Ask the user for confirmation before ringing."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {},
        "required": [],
    },
}
