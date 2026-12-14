import io
import json
import platform
import subprocess
import sys
from pathlib import Path

from google import genai
from google.genai import types
from core.holo_hud import show_holo_panel

_DRAFT_PATH = Path(__file__).resolve().parent.parent / "data" / "pending_reply.txt"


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


def _copy_to_clipboard(text: str) -> bool:
    try:
        import pyperclip
        pyperclip.copy(text)
        return True
    except Exception:
        pass
    try:
        if platform.system() == "Windows":
            subprocess.run(["clip"], input=text.encode("utf-16le"), check=True)
            return True
    except Exception:
        pass
    return False


def smart_reply(action: str = "draft", tone: str = "polite", language: str = "English") -> str:
    action = (action or "draft").strip().lower()

    if action == "confirm_copy":
        if not _DRAFT_PATH.exists():
            return "No pending reply draft found. Ask me to draft a reply first."
        draft = _DRAFT_PATH.read_text(encoding="utf-8").strip()
        if _copy_to_clipboard(draft):
            return f"Copied the approved reply to your clipboard! You can paste it anywhere:\n{draft}"
        return f"Approved reply (could not access clipboard automatically):\n{draft}"

    if action == "cancel":
        _DRAFT_PATH.unlink(missing_ok=True)
        return "Cancelled and discarded the pending reply draft."

    # Default: action == "draft"
    png_bytes = _capture_screen_png()
    if not png_bytes:
        return "Could not capture the screen to read the message."

    try:
        client = genai.Client(api_key=_get_api_key())
        prompt = (
            "Look at the message or email currently visible on the screen. "
            f"Draft a clear, natural, {tone} reply in {language}. "
            "Return ONLY the reply text, ready to send."
        )
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[
                types.Part.from_bytes(data=png_bytes, mime_type="image/png"),
                prompt,
            ],
        )
        draft = (resp.text or "").strip()
        if not draft:
            return "Could not find a message on screen to reply to."

        _DRAFT_PATH.parent.mkdir(parents=True, exist_ok=True)
        _DRAFT_PATH.write_text(draft, encoding="utf-8")

        show_holo_panel(
            title="SMART REPLY DRAFT (APPROVAL REQUIRED)",
            subtitle=f"Tone: {tone} • Language: {language}",
            items=[{"title": draft, "detail": "Say 'Copy / Send it' to approve, or 'Cancel' to discard."}],
            tag="JARVIS // COMMS DRAFTER",
        )
        return (
            f"Here is the drafted reply:\n\"{draft}\"\n\n"
            "Should I copy this to your clipboard / send it? (Waiting for your confirmation.)"
        )
    except Exception as e:
        return f"Could not draft reply: {e}"


def run(parameters: dict, player=None, **kwargs) -> str:
    return smart_reply(
        action=parameters.get("action", "draft"),
        tone=parameters.get("tone", "polite"),
        language=parameters.get("language", "English"),
    )


TOOL = {
    "handler": run,
    "name": "smart_reply",
    "description": (
        "Read the message or email on screen and draft a smart reply. "
        "ALWAYS drafts first (action='draft') and asks the user for confirmation "
        "before copying/sending. Only call action='confirm_copy' after the user explicitly approves."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "string",
                "description": "Action: 'draft' (default, reads screen & asks approval), 'confirm_copy' (after user approves), or 'cancel'.",
            },
            "tone": {
                "type": "string",
                "description": "Tone of the reply: polite, casual, professional, short.",
            },
            "language": {
                "type": "string",
                "description": "Language for the reply (e.g. English, Marathi, Hindi).",
            },
        },
        "required": [],
    },
}
