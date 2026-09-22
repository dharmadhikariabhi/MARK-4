"""
Smart Battery & Charging Health Monitor Plugin for JARVIS Mark LIV
Monitors battery percentage, alerts when overcharged (>=85%) to protect battery health,
and warns when battery is running critically low (<=20%).
"""

import psutil
import threading
import time
import platform

# Global thread state
_monitor_thread = None
_stop_event = threading.Event()
_is_monitoring = False

_last_high_alert_time = 0.0
_last_low_alert_time = 0.0


def _play_soft_beep():
    """Plays a soft notification beep."""
    try:
        if platform.system() == "Windows":
            import winsound
            winsound.Beep(1800, 150)
            winsound.Beep(2200, 200)
    except Exception:
        pass


def _battery_watcher_loop(player_notify, speak_callback):
    global _last_high_alert_time, _last_low_alert_time, _is_monitoring

    while not _stop_event.is_set():
        try:
            battery = psutil.sensors_battery()
            if battery is None:
                # Desktop PC without battery
                if player_notify:
                    player_notify("SYS: [Battery] No battery detected on this system.")
                break

            percent = int(battery.percent)
            is_plugged = battery.power_plugged

            now = time.time()

            # ── 1. HIGH BATTERY ALERT (>= 85% & Charger Plugged In) ──
            # Cooldown of 10 minutes so it doesn't annoy repeatedly
            if is_plugged and percent >= 85 and (now - _last_high_alert_time > 600):
                _last_high_alert_time = now
                _play_soft_beep()
                msg = f"Battery is at {percent}%. Please unplug the charger to preserve battery health."
                if player_notify:
                    player_notify(f"SYS: [BATTERY ALERT] {msg}")
                if speak_callback:
                    speak_callback(f"Sir, battery reached {percent} percent. Please unplug the charger.")

            # ── 2. LOW BATTERY ALERT (<= 20% & Charger Disconnected) ──
            # Cooldown of 5 minutes
            elif not is_plugged and percent <= 20 and (now - _last_low_alert_time > 300):
                _last_low_alert_time = now
                _play_soft_beep()
                msg = f"Battery is low ({percent}%). Please plug in the charger immediately."
                if player_notify:
                    player_notify(f"SYS: [BATTERY CRITICAL] {msg}")
                if speak_callback:
                    speak_callback(f"Sir, battery is running low at {percent} percent. Please connect the charger.")

        except Exception as e:
            print(f"[Battery Monitor] Error: {e}")

        # Check battery status every 30 seconds (very light on CPU)
        time.sleep(30)

    _is_monitoring = False


def _get_battery_status_text() -> str:
    """Helper to return current battery info."""
    battery = psutil.sensors_battery()
    if battery is None:
        return "No battery detected. The system appears to be running on direct AC power."

    percent = int(battery.percent)
    state = "charging" if battery.power_plugged else "discharging on battery"

    if battery.power_plugged:
        return f"Battery is currently at {percent}% and connected to charger."
    else:
        # Time remaining estimation
        secs = battery.secsleft
        if secs > 0 and secs != psutil.POWER_TIME_UNLIMITED:
            hours = secs // 3600
            mins = (secs % 3600) // 60
            time_str = f"approximately {hours} hours and {mins} minutes remaining"
        else:
            time_str = "calculating remaining time"
        return f"Battery is at {percent}%, running on battery with {time_str}."


def run(params: dict, player=None, session_memory=None, speak=None) -> str:
    global _monitor_thread, _stop_event, _is_monitoring

    action = str(params.get("action", "")).lower().strip()
    notify = getattr(player, "write_log", None) if player else None

    # Auto-start monitoring thread on first call
    if not _is_monitoring:
        _stop_event.clear()
        _is_monitoring = True
        _monitor_thread = threading.Thread(
            target=_battery_watcher_loop,
            args=(notify, speak),
            daemon=True,
            name="battery-watcher"
        )
        _monitor_thread.start()
        if notify:
            notify("SYS: Smart Battery Health Guardian Active.")

    if action in ["status", "check", "info", "level"]:
        return _get_battery_status_text()

    elif action == "stop":
        _stop_event.set()
        _is_monitoring = False
        if notify:
            notify("SYS: Battery Monitor Stopped.")
        return "Battery monitoring has been disabled."

    elif action == "start":
        return f"Smart battery monitor is active. {_get_battery_status_text()}"

    return _get_battery_status_text()


# ── Tool Metadata for JARVIS ───────────────────────────────────────────
PLUGIN = {
    "name": "battery_guardian",
    "description": (
        "Monitors laptop battery percentage, charging state, and alerts user on overcharging or low power. "
        "MUST be called when the user asks: 'battery status', 'how much battery', 'is charger on', "
        "'battery level', 'check battery', or asks to monitor/stop battery alerts."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "'status' to check level, 'start' to enable alerts, 'stop' to disable alerts"
            }
        },
        "required": ["action"]
    }
}