import json
from datetime import datetime
from pathlib import Path
from core.holo_hud import show_holo_panel

_EXP_PATH = Path(__file__).resolve().parent.parent / "data" / "expenses.json"


def _load() -> list[dict]:
    if _EXP_PATH.exists():
        try:
            data = json.loads(_EXP_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return []


def _save(items: list[dict]) -> None:
    _EXP_PATH.parent.mkdir(parents=True, exist_ok=True)
    _EXP_PATH.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")


def expenses(action: str = "add", amount: float = 0, category: str = "General", note: str = "") -> str:
    act = (action or "add").strip().lower()
    data = _load()
    today = datetime.now().strftime("%Y-%m-%d")
    month = datetime.now().strftime("%Y-%m")

    if act == "add":
        if amount <= 0:
            return "Please specify a valid expense amount."
        entry = {
            "date": today,
            "time": datetime.now().strftime("%I:%M %p"),
            "amount": float(amount),
            "category": category or "General",
            "note": note or category or "Expense",
        }
        data.append(entry)
        _save(data)
        return f"Recorded expense: ₹{amount:g} for {entry['note']} ({today})."

    if act in ("summary", "list", "today", "month"):
        filtered = [e for e in data if (e["date"] == today if act == "today" else e["date"].startswith(month))]
        total = sum(e["amount"] for e in filtered)
        label = f"TODAY ({today})" if act == "today" else f"THIS MONTH ({month})"
        items = [
            {"title": f"₹{e['amount']:g} — {e['note']}", "detail": f"{e['date']} • {e['category']}"}
            for e in filtered[-8:]
        ]
        show_holo_panel(
            title=f"EXPENSES {label}: ₹{total:g}",
            subtitle=f"{len(filtered)} transaction(s)",
            items=items or [{"title": "No expenses recorded", "detail": "Say 'add 200 rupees for food'"}],
            tag="JARVIS // FINANCE TRACKER",
        )
        return f"Total expenses for {label}: ₹{total:g} ({len(filtered)} entries)."

    return f"Unknown expenses action '{act}'. Use add, today, or month."


def run(parameters: dict, player=None, **kwargs) -> str:
    return expenses(
        action=parameters.get("action", "add"),
        amount=float(parameters.get("amount", 0)),
        category=parameters.get("category", "General"),
        note=parameters.get("note", ""),
    )


TOOL = {
    "handler": run,
    "name": "expenses",
    "description": "Track daily expenses in ₹ (add an expense, or view today's / this month's summary on JARVIS Holo-HUD).",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "string", "description": "'add', 'today', or 'month'"},
            "amount": {"type": "number", "description": "Amount spent (for 'add')."},
            "category": {"type": "string", "description": "Category (e.g. Food, Travel, Shopping)."},
            "note": {"type": "string", "description": "Short description of the expense."},
        },
        "required": ["action"],
    },
}
