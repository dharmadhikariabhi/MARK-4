import platform
import socket
from core.holo_hud import show_holo_panel

try:
    import psutil
    _PSUTIL = True
except ImportError:
    _PSUTIL = False


def diagnostics_hud() -> str:
    if not _PSUTIL:
        return "psutil is not installed. Run: pip install psutil"

    cpu = psutil.cpu_percent(interval=0.4)
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    batt = psutil.sensors_battery()
    batt_str = f"{batt.percent:.0f}% ({'Charging' if batt.power_plugged else 'On Battery'})" if batt else "AC Power / N/A"

    try:
        ip = socket.gethostbyname(socket.gethostname())
    except Exception:
        ip = "127.0.0.1"

    procs = []
    for p in psutil.process_iter(["name", "cpu_percent", "memory_percent"]):
        try:
            info = p.info
            if info["name"]:
                procs.append(info)
        except Exception:
            pass
    top_procs = sorted(procs, key=lambda x: x.get("memory_percent") or 0, reverse=True)[:3]
    top_str = ", ".join(f"{p['name']} ({p.get('memory_percent', 0):.1f}%)" for p in top_procs)

    items = [
        {"title": f"CPU LOAD: {cpu:.1f}%", "detail": f"OS: {platform.system()} {platform.release()}"},
        {"title": f"MEMORY: {ram.percent:.1f}% USED", "detail": f"{ram.used // (1024**3)} GB / {ram.total // (1024**3)} GB"},
        {"title": f"STORAGE: {disk.percent:.1f}% USED", "detail": f"{disk.free // (1024**3)} GB Free"},
        {"title": f"POWER: {batt_str}", "detail": f"Local IP: {ip}"},
        {"title": "TOP PROCESSES", "detail": top_str or "N/A"},
    ]

    show_holo_panel(
        title="JARVIS // SYSTEM DIAGNOSTICS",
        subtitle="Live Hardware & Telemetry Scan",
        items=items,
        tag="MARK-IV // CORE TELEMETRY",
    )
    return (
        f"System Diagnostics displayed on Holo-HUD: "
        f"CPU {cpu:.1f}%, RAM {ram.percent:.1f}%, Disk {disk.percent:.1f}%, Power {batt_str}."
    )


def run(parameters: dict, player=None, **kwargs) -> str:
    return diagnostics_hud()


TOOL = {
    "handler": run,
    "name": "diagnostics_hud",
    "description": (
        "Run a full live system diagnostics scan (CPU, RAM, Disk, Battery, IP, Top Processes) "
        "and display it on the animated JARVIS Holo-HUD."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {},
        "required": [],
    },
}
