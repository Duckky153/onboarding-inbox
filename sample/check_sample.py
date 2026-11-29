"""Checks one sample client and its key before it is accepted. Sample data only.

    python3 sample/check_sample.py sample/practice/P01.json tests/keys/practice/P01.json [--slots sample/slots/practice/P01.json] [--demo]

Runs the key check (check_keys.py), then checks the messages: the file shape, dates and times, lengths,
the writing rules' never list, the wording checks every public file must pass, names already used in
earlier builds or on the private list (when the private folder is present), and states that must never
appear. With --slots it also checks the planted missing facts are nowhere in the key. Prints every problem;
exits 1 if there is any.
"""
import datetime as dt
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import check_keys  # noqa: E402
import publish_scan  # noqa: E402

KINDS = {"kickoff", "notice_forward", "team_list", "call_notes", "reply", "question", "signed_letter", "other"}
CHANNELS = {"email", "chat", "call_notes", "esign"}
ROLES = {"client", "specialist", "service"}
FIELDS = {"id", "kind", "channel", "from_name", "from_email", "role", "to", "cc", "date", "subject", "attachments", "lines"}
TOP = {"client", "set", "note", "company", "domain", "day0", "contact", "specialist", "messages"}
HOLIDAYS = {dt.date(2026, 11, 26), dt.date(2026, 12, 25), dt.date(2027, 1, 1)}
NEVER = [r"\$", r"%", r"\bsavings?\b", r"\bdiscount\b", r"\brates?\b", r"\bpremiums?\b", r"\bprices?\b",
         r"\bpregnan", r"\bdiagnos", r"\bsurgery\b", r"\bmedication\b", r"\bprescription\b", r"\billness\b",
         r"\bdisabilit", r"\bSSN\b", r"social security", r"date of birth", r"\bDOB\b", r"\bsubject to (cal-)?cobra\b",
         r"\blarge employer\b", r"\bALE\b", r"\bNew York\b", r"\bTexas\b", r"\bNYC\b", r"\bBrooklyn\b",
         r"\bManhattan\b", r"\bAustin\b", r"\bDallas\b", r"\bHouston\b", r"\b\d{3}-\d{2}-\d{4}\b",
         r"\b(Gold|Silver|Bronze|Platinum) (PPO|HMO|EPO|HDHP)\b", r"\b(go|goes|went|going) live\b", r"\blive\b",
         r"\bour (clients|customers)\b", r"^Sent\b", r"\bSent\.?$"]
TEAM = re.compile(r"\bthe team\b", re.I)
TEAM_BAD = re.compile(r"\b(missing|manual|needs|behind)\b", re.I)
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def load_private():
    p = ROOT / "local" / "private-words.json"
    e = ROOT / "local" / "earlier-names.json"
    return (json.loads(p.read_text()) if p.exists() else None,
            set(json.loads(e.read_text())["words"]) if e.exists() else None)


def people(client, key):
    names = {client["contact"], client["specialist"]}
    for m in client["messages"]:
        names.add(m["from_name"])
        names.update(m.get("cc", []))
    for mk in key.get("messages", {}).values():
        for e in mk.get("employees", []):
            names.add(e["name"])
    return {n for n in names if n and n not in ("Signing service",)}


def ngrams(text, n=5):
    w = re.findall(r"[a-z0-9']+", text.lower())
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def check(client, key, slots=None, demo=False):
    bad = list(check_keys.check(client, key))
    if set(client) != TOP:
        bad.append(f"top-level fields must be exactly {sorted(TOP)}")
    if not client.get("note", "").startswith("Sample data"):
        bad.append("note must start with 'Sample data'")
    if not client.get("domain", "").endswith(".example"):
        bad.append("domain must end in .example")
    day0 = check_keys.iso(client.get("day0"))
    lo, hi = (dt.date(2026, 11, 16), dt.date(2026, 11, 19)) if demo else (dt.date(2026, 9, 8), dt.date(2026, 11, 24))
    prev = None
    ids = set()
    for m in client["messages"]:
        mid = m.get("id")
        if set(m) != FIELDS:
            bad.append(f"{mid}: fields must be exactly {sorted(FIELDS)}")
            continue
        if mid in ids:
            bad.append(f"{mid}: duplicate id")
        ids.add(mid)
        if m["kind"] not in KINDS or m["channel"] not in CHANNELS or m["role"] not in ROLES:
            bad.append(f"{mid}: kind, channel or role not allowed")
        if m["kind"] == "call_notes" and (m["role"] != "specialist" or m["channel"] != "call_notes"):
            bad.append(f"{mid}: call notes are the specialist's, channel call_notes")
        if m["role"] == "service" and m["kind"] != "signed_letter":
            bad.append(f"{mid}: only a signed letter comes from the signing service")
        if m["role"] == "client" and not m["from_email"].endswith("@" + client["domain"]):
            bad.append(f"{mid}: a client message comes from the client's domain")
        try:
            t = dt.datetime.fromisoformat(m["date"])
        except ValueError:
            bad.append(f"{mid}: date is not YYYY-MM-DDTHH:MM")
            continue
        if not lo <= t.date() <= hi or t.weekday() >= 5 or t.date() in HOLIDAYS:
            bad.append(f"{mid}: date {m['date']} must be a weekday from {lo} to {hi}, not a holiday")
        if day0 and t.date() < day0:
            bad.append(f"{mid}: dated before day0")
        if prev and t <= prev:
            bad.append(f"{mid}: not after the message before it")
        prev = t
        max_lines, width, row = (16, 62, 62) if demo else (40, 90, 110)
        if m["kind"] == "team_list":
            max_lines = 22 if demo else 60
        if len(m["lines"]) > max_lines:
            bad.append(f"{mid}: {len(m['lines'])} lines, at most {max_lines}")
        for i, line in enumerate(m["lines"], 1):
            limit = row if m["kind"] == "team_list" else width
            if len(line) > limit:
                bad.append(f"{mid} line {i}: {len(line)} characters, at most {limit}")
        text = "\n".join([m["subject"]] + m["lines"])
        for pat in NEVER:
            for line in text.split("\n"):
                if re.search(pat, line, re.I if not pat.startswith("^Sent") and "Sent" not in pat else 0):
                    bad.append(f"{mid}: never-list match {pat!r}: {line[:60]}")
        for sentence in re.split(r"(?<=[.!?])\s+|\n", text):
            if TEAM.search(sentence) and TEAM_BAD.search(sentence):
                bad.append(f"{mid}: 'the team' with missing, manual, needs or behind: {sentence[:60]}")
        for d in ("\u2014", "\u2013"):
            if d in text:
                bad.append(f"{mid}: a long dash")
        for w in ("colour", "organise", "enrol ", "enrolment", "behaviour", "licence", "labelled", "analyse", "favour", "centre"):
            if w in text.lower():
                bad.append(f"{mid}: British spelling {w.strip()}")
        for wd in WEEKDAYS:
            for mm in re.finditer(wd[:3] + r"[a-z]*,? (" + "|".join(k.capitalize() for k in MONTHS) + r")[a-z]* (\d{1,2})", text):
                month, day = MONTHS[mm.group(1).lower()], int(mm.group(2))
                for year in (2026, 2027):
                    try:
                        d = dt.date(year, month, day)
                    except ValueError:
                        continue
                    if abs((d - t.date()).days) < 200 and WEEKDAYS[d.weekday()] != wd:
                        bad.append(f"{mid}: {mm.group(0)!r} is a {WEEKDAYS[d.weekday()]}")
    private, earlier = load_private()
    raw = json.dumps(client) + json.dumps(key)
    if private:
        bad += [f"private list: {b.split(': ', 1)[1]}" for b in publish_scan.scan_text("sample/x.json", raw, private)]
    else:
        print("note: private folder absent, private-list and earlier-name checks skipped")
    if earlier:
        for n in people(client, key):
            for part in re.findall(r"[A-Z][a-z]{2,}", n):
                if part in earlier and part not in ("Signing",):
                    bad.append(f"name {n!r}: {part} is used in an earlier build")
    for mk in key.get("messages", {}).values():
        for e in mk.get("employees", []):
            if e.get("state") in ("NY", "TX"):
                bad.append(f"employee {e['name']}: NY and TX are never used")
        for f in mk.get("facts", []):
            if f.get("fact") == "payroll.work_states" and f.get("value") in ("NY", "TX"):
                bad.append("work state NY or TX")
    rules = (ROOT / "tests" / "LABELING.md").read_text()
    pairs = ROOT / "local" / "lookalike-pairs.md"
    banned = ngrams(rules) | (ngrams(pairs.read_text()) if pairs.exists() else set())
    for m in client["messages"]:
        hit = ngrams("\n".join(m["lines"])) & banned
        if hit:
            bad.append(f"{m['id']}: five-word run copied from the rules: {sorted(hit)[0]!r}")
    if slots:
        missing = {c["fact"] for c in slots.get("cases", []) if c["case"] == "missing"}
        for mid, mk in key.get("messages", {}).items():
            for f in mk.get("facts", []):
                if f.get("fact") in missing:
                    bad.append(f"{mid}: {f['fact']} is planted as missing but keyed as given")
    return bad


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    slots = None
    if "--slots" in argv:
        slots = json.loads(pathlib.Path(argv[argv.index("--slots") + 1]).read_text())
        args = [a for a in args if a != argv[argv.index("--slots") + 1]]
    client = json.loads(pathlib.Path(args[0]).read_text())
    key = json.loads(pathlib.Path(args[1]).read_text())
    bad = check(client, key, slots, "--demo" in argv)
    for b in bad:
        print("SAMPLE:", b)
    print(f"{client.get('client')}: {'accepted' if not bad else str(len(bad)) + ' problems'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
