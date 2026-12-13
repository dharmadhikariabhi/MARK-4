import platform
import subprocess
from pathlib import Path

_SYSTEM = platform.system()
_HOLO_PATH = Path(__file__).resolve().parent.parent / "data" / "holo_panel.html"


def _open_url(url: str) -> None:
    if _SYSTEM == "Darwin":
        subprocess.Popen(["open", url])
    elif _SYSTEM == "Linux":
        subprocess.Popen(["xdg-open", url])
    else:
        subprocess.Popen(["cmd", "/c", "start", "", url], shell=False)


def show_holo_panel(
    title: str,
    subtitle: str,
    items: list[dict],
    tag: str = "JARVIS // HOLO-DISPLAY",
    action_label: str = "",
    action_url: str = "",
) -> None:
    """Render an animated Iron-Man / JARVIS holographic panel in the browser."""
    _HOLO_PATH.parent.mkdir(parents=True, exist_ok=True)
    cards_html = ""
    for i, item in enumerate(items[:8]):
        delay = f"{i * 0.12:.2f}s"
        heading = item.get("title", "")
        detail = item.get("detail", "")
        href = item.get("url", "")
        if href:
            cards_html += (
                f'<a class="card" style="animation-delay:{delay}" href="{href}" target="_blank">'
                f'<div class="cname">{heading}</div>'
                f'<div class="caddr">{detail}</div>'
                f'</a>'
            )
        else:
            cards_html += (
                f'<div class="card" style="animation-delay:{delay}">'
                f'<div class="cname">{heading}</div>'
                f'<div class="caddr">{detail}</div>'
                f'</div>'
            )

    btn_html = (
        f'<a class="btn" href="{action_url}" target="_blank">{action_label or "OPEN"}</a>'
        if action_url else ""
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>{tag}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: radial-gradient(circle at center, #061826 0%, #02080f 80%);
    color: #00e5ff;
    font-family: 'Segoe UI', Consolas, monospace;
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 28px 16px;
  }}
  .tag {{ font-size: 11px; letter-spacing: 3px; color: #7beeff; opacity: 0.85; }}
  h1 {{ font-size: 24px; margin: 8px 0 4px; text-shadow: 0 0 14px rgba(0,229,255,0.65); text-align: center; }}
  p {{ font-size: 13px; color: #b5f4ff; margin-bottom: 18px; text-align: center; }}
  .cards {{
    display: flex;
    flex-direction: column;
    gap: 10px;
    width: 100%;
    max-width: 520px;
    margin-bottom: 20px;
  }}
  .card {{
    display: block;
    text-decoration: none;
    padding: 12px 16px;
    border-left: 3px solid #00e5ff;
    background: rgba(0, 229, 255, 0.08);
    box-shadow: 0 0 12px rgba(0, 229, 255, 0.15);
    opacity: 0;
    transform: translateX(-22px);
    animation: slideIn 0.4s ease forwards;
  }}
  .card:hover {{ background: rgba(0, 229, 255, 0.18); }}
  .cname {{ font-size: 15px; font-weight: 600; color: #00ffcc; }}
  .caddr {{ font-size: 12px; color: #9be7f5; margin-top: 3px; }}
  .btn {{
    display: inline-block;
    padding: 10px 24px;
    border: 1px solid #00e5ff;
    color: #00e5ff;
    text-decoration: none;
    letter-spacing: 2px;
    font-size: 13px;
    background: rgba(0, 229, 255, 0.1);
    box-shadow: 0 0 15px rgba(0, 229, 255, 0.25);
  }}
  .btn:hover {{ background: #00e5ff; color: #02080f; }}
  @keyframes slideIn {{ to {{ opacity: 1; transform: translateX(0); }} }}
</style>
</head>
<body>
  <div class="tag">{tag}</div>
  <h1>{title}</h1>
  <p>{subtitle}</p>
  <div class="cards">{cards_html}</div>
  {btn_html}
</body>
</html>"""
    _HOLO_PATH.write_text(html, encoding="utf-8")
    _open_url(_HOLO_PATH.as_uri())
