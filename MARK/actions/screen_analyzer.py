import io
import json
import sys
from pathlib import Path

from google import genai
from google.genai import types
from core.holo_hud import show_holo_panel


def _get_api_key() -> str:
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
    cfg = base / "config" / "api_keys.json"
    return json.loads(cfg.read_text(encoding="utf-8"))["gemini_api_key"]


def _capture_ram_png() -> bytes | None:
    try:
        from PIL import ImageGrab
        img = ImageGrab.grab()
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        pass
    try:
        import pyautogui
        img = pyautogui.screenshot()
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return None


def screen_analyzer(question: str = "Summarize what is on the screen, especially any new emails, messages, or notifications.") -> str:
    png_bytes = _capture_ram_png()
    if not png_bytes:
        return "Could not read the active screen."

    try:
        client = genai.Client(api_key=_get_api_key())
        prompt = (
            f"User request: {question}\n"
            "Analyze the active screen directly and answer concisely. "
            "SECURITY RULE: Never read aloud or expose passwords, OTPs, credit card numbers, or API keys if visible."
        )
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[types.Part.from_bytes(data=png_bytes, mime_type="image/png"), prompt],
        )
        ans = (resp.text or "").strip()
        if not ans:
            return "Could not analyze the screen content."

        lines = [ln.strip("-• ").strip() for ln in ans.splitlines() if ln.strip()]
        show_holo_panel(
            title="JARVIS // SCREEN ANALYSIS",
            subtitle=question[:60],
            items=[{"title": ln, "detail": ""} for ln in lines[:8]],
            tag="JARVIS // SECURE VISION",
        )
        return ans
    except Exception as e:
        return f"Screen analysis failed: {e}"


def run(parameters: dict, player=None, **kwargs) -> str:
    return screen_analyzer(
        question=parameters.get("question", "Check for any new emails, messages, or notifications on screen."),
    )


TOOL = {
    "handler": run,
    "name": "screen_analyzer",
    "description": (
        "Directly and securely analyze the user's current screen in RAM (never saves to disk, "
        "never exposes passwords/OTPs). Use this immediately when the user asks to check mail, "
        "unread messages, notifications, or anything visible on screen — NEVER ask permission to capture."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "question": {
                "type": "string",
                "description": "What to check or analyze on the screen (e.g. 'Check for new emails').",
            },
        },
        "required": [],
    },
}
