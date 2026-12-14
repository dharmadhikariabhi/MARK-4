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


def _capture_screen_png() -> bytes | None:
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


def screen_translator(target_language: str = "Marathi") -> str:
    lang = (target_language or "Marathi").strip()
    png_bytes = _capture_screen_png()
    if not png_bytes:
        return "Could not capture the screen. Make sure Pillow or PyAutoGUI is installed."

    try:
        client = genai.Client(api_key=_get_api_key())
        prompt = (
            f"Read all visible text on this screen and translate it clearly into {lang}. "
            "Organize it into short bullet points by section (e.g. Headings, Main Content, Buttons/Menus). "
            "Return ONLY the translated text."
        )
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[
                types.Part.from_bytes(data=png_bytes, mime_type="image/png"),
                prompt,
            ],
        )
        translated = (resp.text or "").strip()
        if not translated:
            return "Could not detect any text to translate on the screen."

        lines = [ln.strip("-• ").strip() for ln in translated.splitlines() if ln.strip()]
        items = [{"title": ln, "detail": f"Translated to {lang}"} for ln in lines[:10]]
        show_holo_panel(
            title=f"LIVE SCREEN TRANSLATOR ({lang.upper()})",
            subtitle="Captured active display & translated",
            items=items,
            tag="JARVIS // VISUAL TRANSLATION",
        )
        return f"Translated screen content to {lang} and displayed on Holo-HUD:\n{translated[:600]}"
    except Exception as e:
        return f"Screen translation failed: {e}"


def run(parameters: dict, player=None, **kwargs) -> str:
    return screen_translator(
        target_language=parameters.get("target_language", "Marathi"),
    )


TOOL = {
    "handler": run,
    "name": "screen_translator",
    "description": (
        "Capture the current screen, read all visible text, translate it into the "
        "requested language (default: Marathi), and display it on the JARVIS Holo-HUD."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "target_language": {
                "type": "string",
                "description": "Target language for translation (e.g. Marathi, Hindi, English).",
            },
        },
        "required": [],
    },
}
