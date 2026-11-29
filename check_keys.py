"""Checks an answer key against its client's messages, independently of the engine. Sample data only.

    python3 check_keys.py sample/practice/P01.json tests/keys/practice/P01.json

It imports nothing from the engine: its date reading and place table are its own, written before the
engine's parser, so a form the engine cannot read is never filtered out here. It checks that every keyed
span is copied exactly from its line, that every value is well formed and fits facts.json, and that every
request a reply answers is open at that point. Prints every problem; exits 1 if there is any.
"""
import datetime as dt
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
FACTS = {f["id"]: f for f in json.loads((HERE / "facts.json").read_text())["facts"]}
GROUPS = {f["ask_group"] for f in FACTS.values() if f.get("ask_group")}
STATES = {"AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
          "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
          "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
          "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts",
          "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
          "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico",
          "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
          "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
          "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
          "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming"}
CITIES = {"san francisco": "CA", "sf": "CA", "bay area": "CA", "oakland": "CA", "berkeley": "CA", "san jose": "CA",
          "palo alto": "CA", "los angeles": "CA", "la": "CA", "san diego": "CA", "sacramento": "CA", "fresno": "CA",
          "santa monica": "CA", "pasadena": "CA", "irvine": "CA", "mountain view": "CA", "sunnyvale": "CA",
          "portland": "OR", "eugene": "OR", "bend": "OR", "seattle": "WA", "tacoma": "WA", "spokane": "WA",
          "phoenix": "AZ", "tucson": "AZ", "tempe": "AZ", "scottsdale": "AZ", "denver": "CO", "boulder": "CO",
          "las vegas": "NV", "reno": "NV", "salt lake city": "UT", "slc": "UT", "chicago": "IL", "boston": "MA",
          "atlanta": "GA", "raleigh": "NC", "durham": "NC", "charlotte": "NC", "minneapolis": "MN",
          "richmond": "VA", "arlington": "VA", "miami": "FL", "austin": "TX", "dallas": "TX", "houston": "TX",
          "nyc": "NY", "brooklyn": "NY", "manhattan": "NY", "philadelphia": "PA", "pittsburgh": "PA",
          "detroit": "MI", "madison": "WI", "honolulu": "HI", "boise": "ID", "albuquerque": "NM", "nashville": "TN"}


def place_to_state(text):
    t = text.strip().lower().strip(".,")
    if t.upper() in STATES:
        return t.upper()
    for code, name in STATES.items():
        if name.lower() in t:
            return code
    for city, code in sorted(CITIES.items(), key=lambda kv: -len(kv[0])):
        if re.search(r"(?<![a-z])" + re.escape(city) + r"(?![a-z])", t):
            return code
    m = re.search(r"\b([A-Z]{2})\b", text)
    if m and m.group(1) in STATES:
        return m.group(1)
    return None


def iso(s):
    try:
        return dt.date.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def span_lines(msg, line, line_end=None):
    lines = msg["lines"]
    if not isinstance(line, int) or not 1 <= line <= len(lines):
        return None
    end = line_end or line
    if not isinstance(end, int) or not line <= end <= min(line + 2, len(lines)):
        return None
    return " ".join(lines[line - 1:end])


def check(client, key):
    bad = []
    msgs = {m["id"]: m for m in client["messages"]}
    order = [m["id"] for m in client["messages"]]
    if set(key) - {"client", "messages", "requests", "planted"}:
        bad.append(f"key has extra fields: {sorted(set(key) - {'client', 'messages', 'requests', 'planted'})}")
    if key.get("client") != client.get("client"):
        bad.append("key client id does not match")
    requests = {r["id"]: r for r in key.get("requests", [])}
    for r in key.get("requests", []):
        if r.get("after") not in msgs:
            bad.append(f"request {r.get('id')}: after {r.get('after')} is not a message")
        for a in r.get("asks", []):
            if a.get("group") not in GROUPS:
                bad.append(f"request {r['id']}: unknown ask group {a.get('group')}")
        for c in r.get("confirm", []) + r.get("two_answers", []):
            if c.get("fact") not in FACTS:
                bad.append(f"request {r['id']}: unknown fact {c.get('fact')}")
    for mid, mk in key.get("messages", {}).items():
        if mid not in msgs:
            bad.append(f"{mid}: not a message")
            continue
        msg = msgs[mid]
        mdate = dt.datetime.fromisoformat(msg["date"]).date()
        for f in mk.get("facts", []):
            where = f"{mid} {f.get('fact')}"
            spec = FACTS.get(f.get("fact"))
            if not spec:
                bad.append(f"{where}: unknown fact")
                continue
            text = span_lines(msg, f.get("line"), f.get("line_end"))
            if text is None:
                bad.append(f"{where}: line {f.get('line')} does not exist")
                continue
            if not f.get("text") or f["text"] not in text:
                bad.append(f"{where}: text {f.get('text')!r} is not copied exactly from line {f.get('line')}")
            if f.get("sure") not in (True, False) or f.get("kind") not in ("new", "same", "correction"):
                bad.append(f"{where}: sure and kind must be set")
            v, t = f.get("value"), spec["type"]
            if t == "date":
                d = iso(v)
                if not d:
                    bad.append(f"{where}: value {v!r} is not YYYY-MM-DD")
                elif spec.get("first_of_month") and d.day != 1:
                    bad.append(f"{where}: a renewal date must be the first of a month")
                elif d <= mdate:
                    bad.append(f"{where}: the renewal date is not after the message date")
            elif t == "count":
                if not isinstance(v, int) or not spec["min"] <= v <= spec["max"]:
                    bad.append(f"{where}: count {v!r} out of range")
            elif t == "event":
                if v not in spec["values"]:
                    bad.append(f"{where}: value must be one of {spec['values']}")
                if f["fact"] == "audit.call_held" and msg["kind"] != "call_notes":
                    bad.append(f"{where}: the audit call is keyed only from call notes")
                if f["fact"] == "audit.renewal_notice" and not iso(f.get("date")):
                    bad.append(f"{where}: the renewal notice needs its own date as YYYY-MM-DD")
            elif t == "enum":
                if v not in spec["values"] and not (f["fact"] == "setup.waiting_period" and isinstance(v, str) and v):
                    bad.append(f"{where}: value {v!r} not in {spec['values']}")
            elif t == "group":
                m = re.fullmatch(r"(medical|dental|vision):([A-Za-z0-9]{6,12})", str(v))
                if not m:
                    bad.append(f"{where}: group value must be line:number")
                elif m.group(1) not in text.lower() or m.group(2) not in text:
                    bad.append(f"{where}: the line word and number must both be in the line")
            elif t == "states":
                if v not in STATES or place_to_state(f.get("text", "")) != v:
                    bad.append(f"{where}: state {v!r} does not match {f.get('text')!r}")
            elif t == "email":
                if not isinstance(v, str) or not v.endswith(".example") or v not in text:
                    bad.append(f"{where}: email must be on .example and in the line")
            elif t in ("text", "name"):
                if not isinstance(v, str) or not v or len(v) > spec.get("max_len", 120):
                    bad.append(f"{where}: text value missing or too long")
                elif v.lower() not in text.lower():
                    bad.append(f"{where}: value {v!r} is not in the line")
        for e in mk.get("employees", []):
            text = span_lines(msg, e.get("line"))
            where = f"{mid} employee {e.get('name')}"
            if text is None:
                bad.append(f"{where}: line does not exist")
                continue
            if not e.get("name") or e["name"].split()[0] not in text:
                bad.append(f"{where}: name not in its line")
            if e.get("state") is not None and e["state"] not in STATES:
                bad.append(f"{where}: state {e['state']!r} is not a state code")
            if e.get("type") is not None and e["type"] not in ("w2", "contractor"):
                bad.append(f"{where}: type must be w2 or contractor")
            if e.get("email") and e["email"] not in text:
                bad.append(f"{where}: email not in its line")
            if e.get("start_date") and not iso(e["start_date"]):
                bad.append(f"{where}: start date not YYYY-MM-DD")
        for q in mk.get("questions", []):
            text = span_lines(msg, q.get("line"))
            if text is None or not q.get("text") or q["text"] not in text:
                bad.append(f"{mid} question line {q.get('line')}: text not copied exactly")
            if q.get("kind") not in ("advice", "setup"):
                bad.append(f"{mid} question line {q.get('line')}: kind must be advice or setup")
        for a in mk.get("answers", []):
            r = requests.get(a.get("request"))
            if not r:
                bad.append(f"{mid}: answers unknown request {a.get('request')}")
            elif order.index(r["after"]) >= order.index(mid):
                bad.append(f"{mid}: answers request {r['id']} before it was sent")
            if a.get("status") not in ("answered", "promised"):
                bad.append(f"{mid}: answer status must be answered or promised")
    return bad


def main(argv):
    client = json.loads(pathlib.Path(argv[1]).read_text())
    key = json.loads(pathlib.Path(argv[2]).read_text())
    bad = check(client, key)
    for b in bad:
        print("KEY:", b)
    print(f"{client.get('client')}: key {'ok' if not bad else str(len(bad)) + ' problems'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
