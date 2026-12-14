import json
from datetime import datetime
from pathlib import Path
from core.holo_hud import show_holo_panel

_NOTES_PATH = Path(__file__).resolve().parent.parent / "data" / "notes.json"


def _load_notes() -> list[dict]:
    if _NOTES_PATH.exists():
        try:
            data = json.loads(_NOTES_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return []


def _save_notes(notes: list[dict]) -> None:
    _NOTES_PATH.parent.mkdir(parents=True, exist_ok=True)
    _NOTES_PATH.write_text(json.dumps(notes, indent=2, ensure_ascii=False), encoding="utf-8")


def smart_notes(action: str, content: str = "", query: str = "", date: str = "") -> str:
    action = (action or "").strip().lower()
    notes = _load_notes()
    today = datetime.now().strftime("%Y-%m-%d")

    if action == "add":
        text = (content or "").strip()
        if not text:
            return "Please tell me what to note down."
        entry = {
            "id": len(notes) + 1,
            "date": today,
            "time": datetime.now().strftime("%I:%M %p"),
            "content": text,
        }
        notes.append(entry)
        _save_notes(notes)
        return f"Noted ({entry['date']} {entry['time']}): {text}"

    if action == "list":
        target_date = (date or "").strip() or today
        matched = [n for n in notes if n.get("date") == target_date]
        if not matched and not date:
            # If nothing today, return the latest 5 notes overall
            matched = notes[-5:]
            if not matched:
                return "You have no saved notes yet."
            lines = [f"- [{n['date']} {n['time']}] {n['content']}" for n in matched]
            return "No notes for today. Here are your most recent notes:\n" + "\n".join(lines)
        if not matched:
            return f"No notes found for {target_date}."
        lines = [f"- [{n['time']}] {n['content']}" for n in matched]
        show_holo_panel(
            title=f"SMART NOTES ({target_date})",
            subtitle=f"{len(matched)} note(s) recorded",
            items=[{"title": n["content"], "detail": f"{n['date']} • {n['time']}"} for n in matched],
            tag="JARVIS // MEMORY ARCHIVE",
        )
        return f"Notes for {target_date}:\n" + "\n".join(lines)

    if action == "search":
        q = (query or content or "").strip().lower()
        if not q:
            return "Please provide a keyword to search in your notes."
        matched = [n for n in notes if q in n.get("content", "").lower()]
        if not matched:
            return f"No notes found matching '{q}'."
        lines = [f"- [{n['date']} {n['time']}] {n['content']}" for n in matched[-10:]]
        return f"Found {len(matched)} matching note(s):\n" + "\n".join(lines)

    if action == "delete_last":
        if not notes:
            return "No notes to delete."
        removed = notes.pop()
        _save_notes(notes)
        return f"Deleted last note: {removed['content']}"

    return f"Unknown notes action '{action}'. Use add, list, search, or delete_last."


def run(parameters: dict, player=None, **kwargs) -> str:
    return smart_notes(
        action=parameters.get("action", "list"),
        content=parameters.get("content", ""),
        query=parameters.get("query", ""),
        date=parameters.get("date", ""),
    )


TOOL = {
    "handler": run,
    "name": "smart_notes",
    "description": (
        "Save and recall personal notes with date and time. "
        "Use action='add' when the user says to note something down, "
        "action='list' when they ask what was noted (today or a specific date), "
        "action='search' to find notes by keyword, or action='delete_last' to remove the last note."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "string",
                "description": "Action: add, list, search, or delete_last",
            },
            "content": {
                "type": "string",
                "description": "The note text to save (for action='add').",
            },
            "query": {
                "type": "string",
                "description": "Keyword to search for (for action='search').",
            },
            "date": {
                "type": "string",
                "description": "Optional date in YYYY-MM-DD format (for action='list').",
            },
        },
        "required": ["action"],
    },
}
