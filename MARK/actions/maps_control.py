import json
import os
import platform
import subprocess
import urllib.request
import webbrowser
from pathlib import Path
from urllib.parse import quote_plus

_SYSTEM = platform.system()


def _get_approx_location() -> str:
    try:
        with urllib.request.urlopen("https://ipinfo.io/json", timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            city = data.get("city", "").strip()
            region = data.get("region", "").strip()
            if city and region:
                return f"{city}, {region}"
            return city or region
    except Exception:
        return ""


def _open_url(url: str) -> None:
    if _SYSTEM == "Darwin":
        subprocess.Popen(["open", url])
    elif _SYSTEM == "Linux":
        subprocess.Popen(["xdg-open", url])
    else:
        subprocess.Popen(["cmd", "/c", "start", "", url], shell=False)


_HOLO_PATH = Path(__file__).resolve().parent.parent / "data" / "holo_map.html"
_LAST_NEARBY_PATH = Path(__file__).resolve().parent.parent / "data" / "last_nearby.json"
_LOC_PATH = Path(__file__).resolve().parent.parent / "config" / "location.json"


def _get_approx_location() -> str:
    if _LOC_PATH.exists():
        try:
            saved = json.loads(_LOC_PATH.read_text(encoding="utf-8")).get("location", "").strip()
            if saved:
                return saved
        except Exception:
            pass
    return ""


def _fetch_nearby_places(search_q: str, limit: int = 5) -> list[dict]:
    try:
        api_url = (
            f"https://nominatim.openstreetmap.org/search"
            f"?q={quote_plus(search_q)}&format=json&limit={limit}"
        )
        req = urllib.request.Request(
            api_url,
            headers={"User-Agent": "MARK4-Jarvis-Assistant/1.0"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            results = []
            for item in data:
                name = item.get("display_name", "").strip()
                lat = item.get("lat", "")
                lon = item.get("lon", "")
                if name:
                    short_name = name.split(",")[0].strip()
                    addr = ", ".join(name.split(",")[1:3]).strip()
                    results.append({
                        "name": short_name,
                        "addr": addr or name,
                        "url": f"https://www.google.com/maps/search/?api=1&query={lat},{lon}",
                    })
            return results
    except Exception:
        return []


def _show_holo_hud(title: str, subtitle: str, maps_url: str, places: list[dict] | None = None) -> None:
    _HOLO_PATH.parent.mkdir(parents=True, exist_ok=True)
    cards_html = ""
    if places:
        for i, p in enumerate(places):
            delay = f"{i * 0.15:.2f}s"
            cards_html += (
                f'<a class="card" style="animation-delay:{delay}" href="{p["url"]}" target="_blank">'
                f'<div class="cname">{p["name"]}</div>'
                f'<div class="caddr">{p["addr"]}</div>'
                f'</a>'
            )
    else:
        cards_html = '<div class="card"><div class="cname">SCAN COMPLETE</div><div class="caddr">Click below to view live results on Google Maps</div></div>'
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>JARVIS // HOLO-MAP</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: radial-gradient(circle at center, #061826 0%, #02080f 75%);
    color: #00e5ff;
    font-family: 'Segoe UI', Consolas, monospace;
    height: 100vh;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    overflow: hidden;
  }}
  .hud {{
    position: relative;
    width: 380px;
    height: 380px;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .ring {{
    position: absolute;
    border-radius: 50%;
    border: 1px solid rgba(0, 229, 255, 0.35);
    box-shadow: 0 0 18px rgba(0, 229, 255, 0.15);
  }}
  .r1 {{ width: 360px; height: 360px; border-style: dashed; animation: spin 18s linear infinite; }}
  .r2 {{ width: 270px; height: 270px; border-color: rgba(0, 229, 255, 0.55); animation: spin-rev 12s linear infinite; }}
  .r3 {{ width: 170px; height: 170px; }}
  .r4 {{ width: 70px; height: 70px; background: rgba(0, 229, 255, 0.08); }}
  .sweep {{
    position: absolute;
    width: 360px;
    height: 360px;
    border-radius: 50%;
    background: conic-gradient(from 0deg, rgba(0,229,255,0.45) 0deg, rgba(0,229,255,0) 55deg);
    animation: spin 2.8s linear infinite;
  }}
  .blip {{
    position: absolute;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: #00ffcc;
    box-shadow: 0 0 12px #00ffcc;
    animation: pulse 1.4s ease-in-out infinite;
  }}
  .b1 {{ top: 75px; left: 230px; }}
  .b2 {{ top: 240px; left: 105px; animation-delay: 0.5s; }}
  .b3 {{ top: 145px; left: 285px; animation-delay: 0.9s; }}
  .info {{
    margin-top: 28px;
    text-align: center;
    max-width: 520px;
    padding: 0 20px;
  }}
  .tag {{ font-size: 11px; letter-spacing: 3px; color: #7beeff; opacity: 0.8; }}
  h1 {{ font-size: 22px; margin: 8px 0; text-shadow: 0 0 12px rgba(0,229,255,0.6); }}
  p {{ font-size: 14px; color: #b5f4ff; margin-bottom: 18px; }}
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
    transition: 0.2s;
  }}
  .btn:hover {{ background: #00e5ff; color: #02080f; }}
  .cards {{
    display: flex;
    flex-direction: column;
    gap: 10px;
    width: 100%;
    max-width: 480px;
    margin: 14px auto 18px;
  }}
  .card {{
    display: block;
    text-align: left;
    text-decoration: none;
    padding: 12px 16px;
    border-left: 3px solid #00e5ff;
    background: rgba(0, 229, 255, 0.08);
    box-shadow: 0 0 12px rgba(0, 229, 255, 0.15);
    opacity: 0;
    transform: translateX(-20px);
    animation: slideIn 0.45s ease forwards;
  }}
  .card:hover {{ background: rgba(0, 229, 255, 0.2); }}
  .cname {{ font-size: 15px; font-weight: 600; color: #00ffcc; }}
  .caddr {{ font-size: 12px; color: #9be7f5; margin-top: 3px; }}
  @keyframes slideIn {{ to {{ opacity: 1; transform: translateX(0); }} }}
  @keyframes spin {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
  @keyframes spin-rev {{ from {{ transform: rotate(360deg); }} to {{ transform: rotate(0deg); }} }}
  @keyframes pulse {{ 0%,100% {{ transform: scale(1); opacity: 1; }} 50% {{ transform: scale(1.7); opacity: 0.4; }} }}
</style>
</head>
<body>
  <div class="hud">
    <div class="ring r1"></div>
    <div class="ring r2"></div>
    <div class="ring r3"></div>
    <div class="ring r4"></div>
    <div class="sweep"></div>
    <div class="blip b1"></div>
    <div class="blip b2"></div>
    <div class="blip b3"></div>
  </div>
  <div class="info">
    <div class="tag">JARVIS // TACTICAL GEO-SCAN</div>
    <h1>{title}</h1>
    <p>{subtitle}</p>
    <div class="cards">{cards_html}</div>
    <a class="btn" href="{maps_url}" target="_blank">OPEN IN GOOGLE MAPS</a>
  </div>
</body>
</html>"""
    _HOLO_PATH.write_text(html, encoding="utf-8")
    webbrowser.open(_HOLO_PATH.as_uri())
    if _SYSTEM == "Darwin":
        subprocess.Popen(["open", url])
    elif _SYSTEM == "Linux":
        subprocess.Popen(["xdg-open", url])
    else:
        subprocess.Popen(["cmd", "/c", "start", "", url], shell=False)


def maps_control(
    action: str,
    query: str = "",
    origin: str = "",
    destination: str = "",
    mode: str = "driving",
) -> str:
    action = (action or "search").strip().lower()
    mode = (mode or "driving").strip().lower()
    if mode not in ("driving", "walking", "transit", "bicycling"):
        mode = "driving"

    if action == "set_location":
        loc = (query or origin or destination).strip()
        if not loc:
            return "Please tell me your city or area name."
        _LOC_PATH.parent.mkdir(parents=True, exist_ok=True)
        _LOC_PATH.write_text(json.dumps({"location": loc}, indent=2), encoding="utf-8")
        return f"Saved your location as: {loc}. All nearby searches and routes will use this."

    if action == "search":
        if not query:
            return "Please tell me which place or address to search on Maps."
        url = f"https://www.google.com/maps/search/?api=1&query={quote_plus(query)}"
        _open_url(url)
        return f"Opened Google Maps for: {query}"

    if action == "directions":
        dest = (destination or query).strip()
        if not dest:
            return "Please provide a destination for directions."
        params = f"destination={quote_plus(dest)}&travelmode={mode}"
        if origin.strip():
            params = f"origin={quote_plus(origin.strip())}&" + params
        url = f"https://www.google.com/maps/dir/?api=1&{params}"
        _open_url(url)
        from_txt = f" from {origin}" if origin.strip() else ""
        return f"Opened {mode} directions{from_txt} to {dest} on Google Maps."

    if action == "nearby":
        place_type = (query or "restaurants").strip()
        loc = _get_approx_location()
        search_q = f"{place_type} in {loc}" if loc else f"{place_type} near me"
        url = f"https://www.google.com/maps/search/?api=1&query={quote_plus(search_q)}"
        places = _fetch_nearby_places(search_q, limit=5)
        if places:
            _LAST_NEARBY_PATH.parent.mkdir(parents=True, exist_ok=True)
            _LAST_NEARBY_PATH.write_text(json.dumps(places, indent=2), encoding="utf-8")
        _show_holo_hud(f"SCANNING: {place_type.upper()}", f"Target Sector: {loc or 'Local Area'}", url, places)
        if places:
            names = ", ".join(p["name"] for p in places)
            return f"Displayed nearby {place_type} on JARVIS HUD: {names}"
        return f"Launched JARVIS Holo-Map scan for {search_q}."

    if action == "nearest_route":
        places = []
        if _LAST_NEARBY_PATH.exists():
            try:
                places = json.loads(_LAST_NEARBY_PATH.read_text(encoding="utf-8"))
            except Exception:
                places = []
        if not places and query:
            loc = _get_approx_location()
            search_q = f"{query} in {loc}" if loc else f"{query} near me"
            places = _fetch_nearby_places(search_q, limit=3)
        if not places:
            return "No recent nearby places found. Ask me to find nearby places first."
        best = places[0]
        dest = best.get("addr") or best.get("name")
        loc = _get_approx_location()
        params = f"destination={quote_plus(dest)}&travelmode={mode}"
        if loc:
            params = f"origin={quote_plus(loc)}&" + params
        url = f"https://www.google.com/maps/dir/?api=1&{params}"
        _open_url(url)
        return f"Opened {mode} route to the nearest {best['name']} ({dest}) on Google Maps."

    if action == "traffic":
        area = query.strip()
        if area:
            url = f"https://www.google.com/maps/search/{quote_plus(area)}/data=!5m1!1e1"
        else:
            url = "https://www.google.com/maps/@?api=1&map_action=map&layer=traffic"
        _open_url(url)
        return f"Opened live traffic view{f' for {area}' if area else ''} on Google Maps."

    return f"Unknown maps action '{action}'. Use search, directions, nearby, or traffic."


def run(parameters: dict, player=None, **kwargs) -> str:
    return maps_control(
        action=parameters.get("action", "search"),
        query=parameters.get("query", ""),
        origin=parameters.get("origin", ""),
        destination=parameters.get("destination", ""),
        mode=parameters.get("mode", "driving"),
    )


TOOL = {
    "handler": run,
    "name": "maps_control",
    "description": (
        "ALWAYS use this tool (instead of web_search) when the user asks for nearby places "
        "(ATM, hospital, petrol pump, restaurants), maps, directions, or live traffic. "
        "NEVER ask the user for their location — this tool automatically detects their city/location. "
        "Displays nearby places on an animated JARVIS Holo-HUD."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "string",
                "description": "Action: search, directions, nearby, or traffic",
            },
            "query": {
                "type": "string",
                "description": "Place name, address, or nearby category (e.g. 'Pune Station', 'petrol pump').",
            },
            "origin": {
                "type": "string",
                "description": "Starting location for directions (optional; defaults to current location).",
            },
            "destination": {
                "type": "string",
                "description": "Destination for directions.",
            },
            "mode": {
                "type": "string",
                "description": "Travel mode for directions: driving, walking, transit, or bicycling.",
            },
        },
        "required": ["action"],
    },
}
