def show_holo_panel(
    title: str,
    subtitle: str,
    items: list[dict],
    tag: str = "JARVIS // HOLO-DISPLAY",
    action_label: str = "",
    action_url: str = "",
) -> None:
    """Print structured HUD output directly to JARVIS console/dashboard log (no popup window)."""
    print(f"\n[{tag}] {title} — {subtitle}")
    for item in items[:8]:
        t = item.get("title", "")
        d = item.get("detail", "")
        print(f"  • {t}" + (f" ({d})" if d else ""))
