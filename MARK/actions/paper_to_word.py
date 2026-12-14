import json
import mimetypes
import subprocess
import sys
from pathlib import Path

from google import genai
from google.genai import types
from actions.file_controller import _get_desktop, _get_downloads, _get_documents
from core.holo_hud import show_holo_panel


def _get_api_key() -> str:
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
    cfg = base / "config" / "api_keys.json"
    return json.loads(cfg.read_text(encoding="utf-8"))["gemini_api_key"]


def _find_file(filename: str) -> Path | None:
    p = Path(filename)
    if p.exists():
        return p
    for folder in (_get_desktop(), _get_downloads(), _get_documents(), Path.home()):
        if not folder.exists():
            continue
        direct = folder / filename
        if direct.exists():
            return direct
        for match in folder.rglob(f"*{filename}*"):
            if match.is_file() and match.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".pdf"):
                return match
    return None


def _ensure_docx():
    try:
        import docx
        return docx
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "python-docx"], capture_output=True)
        import docx
        return docx


def paper_to_word(filename: str, output_name: str = "") -> str:
    if not filename:
        return "Please tell me the name or path of the handwritten paper image/PDF."

    src = _find_file(filename.strip())
    if not src:
        return f"Could not find '{filename}' on Desktop, Downloads, or Documents."

    mime, _ = mimetypes.guess_type(str(src))
    mime = mime or "image/jpeg"
    data = src.read_bytes()

    try:
        client = genai.Client(api_key=_get_api_key())
        prompt = (
            "You are an expert academic typist. Carefully read this handwritten question paper / notes. "
            "Transcribe EVERYTHING accurately into clean, printed exam-paper format: "
            "headings, instructions, marks, numbered questions, sub-questions (a, b, c), MCQs, "
            "and represent any tables or diagrams clearly in structured text. "
            "Use '# ' for main title, '## ' for section headings, and normal lines for questions."
        )
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[types.Part.from_bytes(data=data, mime_type=mime), prompt],
        )
        text = (resp.text or "").strip()
        if not text:
            return "Could not read any text from that paper."

        docx = _ensure_docx()
        doc = docx.Document()
        for line in text.splitlines():
            s = line.strip()
            if not s:
                continue
            if s.startswith("# "):
                doc.add_heading(s[2:].strip(), level=1)
            elif s.startswith("## "):
                doc.add_heading(s[3:].strip(), level=2)
            else:
                doc.add_paragraph(s)

        out_stem = (output_name or f"{src.stem}_printed").replace(".docx", "")
        out_path = _get_desktop() / f"{out_stem}.docx"
        doc.save(str(out_path))

        show_holo_panel(
            title="HANDWRITTEN PAPER → WORD (.DOCX)",
            subtitle=f"Saved to Desktop: {out_path.name}",
            items=[{"title": out_path.name, "detail": str(out_path)}],
            tag="JARVIS // DOCUMENT DIGITIZER",
        )
        return f"Converted '{src.name}' into printed Word document and saved to Desktop: {out_path}"
    except Exception as e:
        return f"Failed to convert paper to Word: {e}"


def run(parameters: dict, player=None, **kwargs) -> str:
    return paper_to_word(
        filename=parameters.get("filename", ""),
        output_name=parameters.get("output_name", ""),
    )


TOOL = {
    "handler": run,
    "name": "paper_to_word",
    "description": (
        "Convert a handwritten question paper or notes image/PDF on the PC into a clean, "
        "printed Word (.docx) document and save it to the user's Desktop."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "filename": {"type": "string", "description": "File name or path of the handwritten paper image/PDF."},
            "output_name": {"type": "string", "description": "Optional output Word file name (without .docx)."},
        },
        "required": ["filename"],
    },
}
