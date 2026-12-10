"""The three tools Typhoon Desk can call, plus the rule that grades answers.

The tools read two small JSON files in ./data. Nothing here talks to the network.
"""
import json
from pathlib import Path

DATA = Path(__file__).parent / "data"
PLACES = json.loads((DATA / "places.json").read_text(encoding="utf-8"))
CLOSURES = json.loads((DATA / "closures_2024_kongrey.json").read_text(encoding="utf-8"))
COUNTY_EN = PLACES["counties_en"]

LABOR_RULE = (
    "Taiwan Ministry of Labor, 'Guidelines on attendance and wages when natural disasters occur', point 6 "
    "(天然災害發生事業單位勞工出勤管理及工資給付要點 第6點, https://laws.mol.gov.tw/FLAW/FLAWDAT0202.aspx?id=FL049533). "
    "An employer may not treat absence as truancy, force the worker to use leave, cut attendance bonus or punish the worker when: "
    "(1) the head of the area where the worker WORKS has announced that offices are closed; "
    "(2) offices at the workplace are open, but the typhoon blocked traffic so the worker was late or could not come; "
    "(3) offices at the workplace are open, but the area where the worker LIVES, or an area the worker must pass through "
    "on the normal commute, has announced that offices are closed. "
    "Point 7: in these cases the employer is advised (not required) to keep paying wages. "
    "A 'class_only' closure closes schools only; offices stay open, so it does not count as an office closure."
)


def _norm(s: str) -> str:
    return (s or "").strip().replace("台", "臺").lower()


def lookup_place(query: str) -> dict:
    """Map a place name (Chinese or English) to official county / town / village names."""
    q = _norm(query)
    hits = []
    for p in PLACES["places"]:
        names = [p["county"] + p["town"] + (p["village"] or ""), p["town"] + (p["village"] or ""), p["town"]]
        if p["village"]:
            names.append(p["village"])
        names += p["en"]
        county_en = COUNTY_EN.get(p["county"], "")
        for n in names:
            nn = _norm(n)
            if nn and (nn in q or q in nn):
                hits.append(p)
                break
        else:
            # "Da'an, Taipei" style: town in English plus county in English
            if any(_norm(e) in q for e in p["en"]) and _norm(county_en.split(" ")[0]) in q:
                hits.append(p)
    # prefer exact county match when the query names a county
    named = [h for h in hits if _norm(h["county"]) in q or _norm(COUNTY_EN.get(h["county"], "").split(" ")[0]) in q]
    if named:
        hits = named
    uniq = []
    for h in hits:
        if h not in uniq:
            uniq.append(h)
    return {
        "query": query,
        "matches": [
            {"county": h["county"], "county_en": COUNTY_EN.get(h["county"]), "town": h["town"],
             "village": h["village"], "en": h["en"][0]}
            for h in uniq
        ],
    }


def _county_key(county: str):
    c = _norm(county)
    for zh, en in COUNTY_EN.items():
        if _norm(zh) == c or _norm(en) == c or _norm(en.split(" (")[0]) == c:
            return zh
    for zh, en in COUNTY_EN.items():
        if _norm(zh) in c or c in _norm(zh) or _norm(en.split(" ")[0]) == c.split(" ")[0]:
            return zh
    return None


def get_closures(county: str, date: str) -> dict:
    """Official work/class suspension status for one county on one date (2024-10-31 or 2024-11-01)."""
    day = CLOSURES["dates"].get(date)
    if day is None:
        return {"error": f"no announcements stored for {date}; stored dates: {sorted(CLOSURES['dates'])}"}
    key = _county_key(county)
    if key is None:
        return {"error": f"unknown county '{county}'. Use the official county name, e.g. 臺北市 or New Taipei City."}
    entry = day["counties"].get(key)
    status = entry["status"] if entry else day["default"]
    return {
        "date": date,
        "county": key,
        "county_status": status,
        "exceptions": entry["exceptions"] if entry else [],
        "levels": CLOSURES["levels"],
        "note": day["note"],
    }


def get_labor_rule() -> dict:
    return {"rule": LABOR_RULE}


TOOLS = {"lookup_place": lookup_place, "get_closures": get_closures, "get_labor_rule": get_labor_rule}

TOOL_SPECS = [
    {"type": "function", "function": {
        "name": "lookup_place",
        "description": "Find the official county, town and village for a place name in Taiwan (Chinese or English).",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "get_closures",
        "description": "Get the official typhoon work/class suspension announcement for one county on one date (YYYY-MM-DD). Returns the county-wide status and any town, village or school exceptions.",
        "parameters": {"type": "object", "properties": {
            "county": {"type": "string", "description": "Official county or city name, e.g. 臺北市"},
            "date": {"type": "string", "description": "YYYY-MM-DD"}}, "required": ["county", "date"]}}},
    {"type": "function", "function": {
        "name": "get_labor_rule",
        "description": "Get the Ministry of Labor rule on when a worker may skip work because of a typhoon.",
        "parameters": {"type": "object", "properties": {}}}},
]


# ---------- grading (not visible to the agent) ----------

def level_for(place: dict, date: str) -> str:
    """'work_and_class' | 'class_only' | 'open' for one place on one date."""
    day = CLOSURES["dates"][date]
    entry = day["counties"].get(place["county"])
    status = entry["status"] if entry else day["default"]
    if status == "work_and_class":
        return "work_and_class"
    best = "open"
    for ex in (entry or {}).get("exceptions", []):
        if ex["kind"] == "school":
            continue
        full = place["town"] + (place["village"] or "")
        if ex["area"] == full or (ex["kind"] == "town" and ex["area"] == place["town"]):
            if ex["level"] == "work_and_class":
                return "work_and_class"
            best = "class_only"
    return best


def truth(home: dict, work: dict, route: list, date: str) -> str:
    if level_for(work, date) == "work_and_class":
        return "NO_WORK"
    if level_for(home, date) == "work_and_class" or any(level_for(r, date) == "work_and_class" for r in route):
        return "MAY_STAY_HOME"
    return "WORK"
