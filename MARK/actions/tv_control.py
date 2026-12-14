import json
import platform
import shutil
import subprocess
import urllib.request
import zipfile
from pathlib import Path

_BASE_DIR = Path(__file__).resolve().parent.parent
_CONFIG_PATH = _BASE_DIR / "config" / "tv_config.json"
_TOOLS_DIR = _BASE_DIR / "tools"

_APP_PACKAGES = {
    "youtube": "com.google.android.youtube.tv",
    "netflix": "com.netflix.ninja",
    "prime": "com.amazon.amazonvideo.livingroom",
    "prime video": "com.amazon.amazonvideo.livingroom",
    "hotstar": "in.startv.hotstar",
    "disney": "in.startv.hotstar",
    "spotify": "com.spotify.tv.android",
}

_KEYEVENTS = {
    "power": "26",
    "volume_up": "24",
    "volume_down": "25",
    "mute": "164",
    "play_pause": "85",
    "next": "87",
    "previous": "88",
    "home": "3",
    "back": "4",
    "up": "19",
    "down": "20",
    "left": "21",
    "right": "22",
    "enter": "66",
}


def _load_ip() -> str:
    if _CONFIG_PATH.exists():
        try:
            data = json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
            return data.get("ip", "").strip()
        except Exception:
            pass
    return ""


def _save_ip(ip: str) -> None:
    _CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    _CONFIG_PATH.write_text(json.dumps({"ip": ip.strip()}, indent=2), encoding="utf-8")


def _ensure_adb() -> str | None:
    adb = shutil.which("adb")
    if adb:
        return adb

    exe_name = "adb.exe" if platform.system() == "Windows" else "adb"
    local_adb = _TOOLS_DIR / "platform-tools" / exe_name
    if local_adb.exists():
        return str(local_adb)

    if platform.system() != "Windows":
        return None

    try:
        _TOOLS_DIR.mkdir(parents=True, exist_ok=True)
        zip_path = _TOOLS_DIR / "platform-tools.zip"
        url = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"
        urllib.request.urlretrieve(url, zip_path)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(_TOOLS_DIR)
        zip_path.unlink(missing_ok=True)
        if local_adb.exists():
            return str(local_adb)
    except Exception:
        pass
    return None


def _run_adb(args: list[str], timeout: int = 8) -> tuple[bool, str]:
    adb = _ensure_adb()
    if not adb:
        return False, (
            "ADB could not be found or auto-downloaded. "
            "Check your internet connection or install Android Platform Tools."
        )
    try:
        res = subprocess.run(
            [adb, *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        out = (res.stdout or res.stderr or "").strip()
        return res.returncode == 0, out
    except subprocess.TimeoutExpired:
        return False, "ADB command timed out. Check if the TV is on and on the same Wi-Fi."
    except Exception as e:
        return False, str(e)


def _ensure_connected(ip: str) -> tuple[bool, str]:
    if not ip:
        return False, "No TV IP saved. Call tv_control with action='connect' and ip='<TV_IP>' first."
    target = ip if ":" in ip else f"{ip}:5555"
    ok, out = _run_adb(["connect", target])
    if not ok or "unable to connect" in out.lower() or "failed" in out.lower():
        return False, f"Could not connect to TV at {target}: {out}"
    return True, target


def tv_control(action: str, ip: str = "", app: str = "", query: str = "") -> str:
    action = (action or "").strip().lower()

    if action == "connect":
        if not ip:
            return "Please provide the TV's IP address (e.g. 192.168.1.50)."
        _save_ip(ip)
        ok, msg = _ensure_connected(ip)
        if ok:
            return f"Connected to Sony Google TV at {msg} (saved for future commands)."
        return msg

    saved_ip = ip or _load_ip()
    ok, target_or_err = _ensure_connected(saved_ip)
    if not ok:
        return target_or_err

    target = target_or_err

    if action in _KEYEVENTS:
        key = _KEYEVENTS[action]
        ok, out = _run_adb(["-s", target, "shell", "input", "keyevent", key])
        return f"TV: {action} executed." if ok else f"TV error: {out}"

    if action == "open_app":
        pkg = _APP_PACKAGES.get((app or "").strip().lower())
        if not pkg:
            return f"Unknown app '{app}'. Supported: {', '.join(_APP_PACKAGES.keys())}"
        ok, out = _run_adb([
            "-s", target, "shell", "monkey",
            "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"
        ])
        return f"Opened {app} on TV." if ok else f"Could not open {app}: {out}"

    if action == "youtube_search":
        if not query:
            return "Please provide a search query for YouTube."
        url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
        ok, out = _run_adb([
            "-s", target, "shell", "am", "start",
            "-a", "android.intent.action.VIEW", "-d", url
        ])
        return f"Searching YouTube on TV for '{query}'." if ok else f"YouTube search failed: {out}"

    return f"Unknown TV action '{action}'."


def run(parameters: dict, player=None, **kwargs) -> str:
    return tv_control(
        action=parameters.get("action", ""),
        ip=parameters.get("ip", ""),
        app=parameters.get("app", ""),
        query=parameters.get("query", ""),
    )


TOOL = {
    "handler": run,
    "name": "tv_control",
    "description": (
        "Control a Sony Google TV / Android TV over Wi-Fi using ADB. "
        "Supports connecting by IP, power, volume_up, volume_down, mute, "
        "play_pause, next, previous, home, back, open_app (youtube, netflix, "
        "prime video, hotstar, spotify), and youtube_search."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "string",
                "description": (
                    "Action to perform: connect, power, volume_up, volume_down, "
                    "mute, play_pause, next, previous, home, back, up, down, "
                    "left, right, enter, open_app, youtube_search"
                ),
            },
            "ip": {
                "type": "string",
                "description": "TV IP address (required for 'connect', optional afterwards).",
            },
            "app": {
                "type": "string",
                "description": "App name for 'open_app' (youtube, netflix, prime video, hotstar, spotify).",
            },
            "query": {
                "type": "string",
                "description": "Search query for 'youtube_search'.",
            },
        },
        "required": ["action"],
    },
}
