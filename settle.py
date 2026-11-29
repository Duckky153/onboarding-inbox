"""How code settles what the AI reader found into one client's record (rules S1 to S16). Sample data build.

Code decides: a fact is filled only when its line and value passed the checks; an unsure fact is held to
confirm; two different firm answers are both kept and nothing is picked; a plain correction replaces the
earlier value and keeps both lines; a client decision answered "not sure" is held for the specialist.
"""
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
FACTS = {f["id"]: f for f in json.loads((HERE / "facts.json").read_text())["facts"]}
DECISIONS = {fid for fid, f in FACTS.items() if f.get("decision")}
CORRECTION_WORDS = re.compile(r"\b(moved|relocat\w*|now (in|based|lives|living)|actually|correction|instead|changed|"
                              r"switched|update[ds]?|no longer|not .{1,20}, (it's|its)|transferred)\b", re.I)
UPCOMING_WORDS = re.compile(r"\b(start(s|ing)?|start date|joining|joins|incoming|new hire|tbd|offer)\b", re.I)


def norm(s):
    return re.sub(r"[^a-z0-9 ]", "", str(s).lower()).strip()


def same_value(fid, a, b):
    if a == b:
        return True
    if FACTS.get(fid, {}).get("type") in ("text", "name") or fid.startswith("bor.group_numbers"):
        na, nb = norm(a), norm(b)
        return bool(na and nb) and (na.startswith(nb) or nb.startswith(na))
    return False


SEP = re.compile(r",|\t|\||;|:\s|\s-\s|\s/\s|\s{2,}")
HEADER_FIRST = {"name", "full name", "employee", "employee name", "person", "who"}
GREETING = {"hi", "hello", "hey", "thanks", "thank", "dear", "best", "cheers", "team", "list"}


def _fields(line):
    body = re.sub(r"^\s*([-*\u2022]|\d+[.)])\s*", "", line).strip().strip("|").strip()
    return body, [x.strip() for x in SEP.split(body) if x.strip()]


def _name_like(field, first=None):
    """A field that is a person's name: one to four capitalized words, no digits (and holding `first`, if given)."""
    words = field.split()
    if not 1 <= len(words) <= 4 or any(ch.isdigit() for ch in field) or "@" in field:
        return False
    if not all(w[:1].isupper() for w in words):
        return False
    return first is None or first in [w.lower().strip(".,") for w in words]


PROSE = re.compile(r"\b(is|are|was|were|who|works?|lives?|runs?|our|my|will|has|have|just|also)\b", re.I)


def list_shaped(line, name):
    """A team-list row: the person's name as a field of its own, beside at least one more field, and no field that
    reads as a sentence ("Anika, our designer, is in Phoenix." is prose, not a row)."""
    body, fields = _fields(line)
    if len(fields) < 2 or body.startswith(">"):
        return False
    first = name.split()[0].lower()
    if not any(_name_like(f, first) for f in fields):
        return False
    return not any(PROSE.search(f) for f in fields if not _name_like(f, first))


def _row_like(line):
    body, fields = _fields(line)
    if len(fields) < 2 or body.startswith(">") or fields[0].lower() in HEADER_FIRST:
        return False
    if fields[0].split()[0].lower().strip("!,.") in GREETING:
        return False
    return any(_name_like(f) for f in fields)


def list_block(lines, shaped):
    """The list's rows as they sit in the message: from the first returned row to the last, carried on over any
    row-like lines just before or after. Used to see whether the AI returned a row for every line (S8)."""
    if not shaped:
        return []
    lo, hi = shaped[0], shaped[-1]
    while lo > 1 and _row_like(lines[lo - 2]):
        lo -= 1
    while hi < len(lines) and _row_like(lines[hi]):
        hi += 1
    return [n for n in range(lo, hi + 1) if n in shaped or _row_like(lines[n - 1])]


SIGNED_BY = re.compile(r"(?i:\bsigned\s+by)\s+((?:[A-Z][\w'\-]*\.?)(?:\s+[A-Z][\w'\-]*\.?){0,3})")
NAMED_SIGNING = re.compile(r"((?:[A-Z][\w'\-]*)(?:\s+[A-Z][\w'\-]*){0,2})\s+(?:has\s+|just\s+)?signed\b")


def same_person(named, signer):
    """A name in the message is the signer on record: the whole name when both have two or more words, otherwise the
    first name."""
    a, b = str(named).split(), str(signer).split()
    if not a or not b:
        return False
    if len(a) >= 2 and len(b) >= 2:
        return a[0].lower() == b[0].lower() and a[-1].lower() == b[-1].lower()
    return a[0].lower() == b[0].lower()


def signed_by(msg, signer):
    """S10: the signer on record signed. The name right after "signed by" decides it. With no such phrase, a person
    named as signing ("Marco signed the letter") decides it. Only when nobody is named does the sender count, when the
    sender is the signer ("Signed it this morning.")."""
    text = "\n".join(msg["lines"])
    named = SIGNED_BY.findall(text)
    if named:
        return any(same_person(n, signer) for n in named)
    others = [n for n in NAMED_SIGNING.findall(text) if n.split()[0].lower() not in ("i", "we", "all", "it", "letter")]
    if others:
        return any(same_person(n, signer) for n in others)
    return same_person(msg.get("from_name", ""), signer) and re.search(r"\bsign", text, re.I) is not None


class Client:
    def __init__(self, client):
        self.data = client
        self.facts = {}        # fact key -> entry
        self.rows = {}         # name -> row entry
        self.pending_rows = []  # single-row updates naming nobody on the list
        self.list_states = None  # states from the list as first received
        self.list_step = None
        self.list_msg = None
        self.list_short = 0     # list lines the AI returned no row for (S8: the count waits to be confirmed)
        self.questions = []
        self.requests = []     # follow-ups the engine wrote, each with its asks
        self.answers = []      # reader's answered or promised marks that code accepted
        self.notread = []
        self.refused = []
        self.events = []       # (step, message id) for every message settled

    # facts --------------------------------------------------------------
    def _src(self, msg, el, step):
        return {"msg": msg["id"], "line": el["line"], "line_end": el.get("line_end"), "quote": el.get("quote", ""),
                "value": el["value"], "step": step, "bare": bool(el.get("bare_month")), "hedged": bool(el.get("hedged")),
                "kind": el.get("kind", "new")}

    def put(self, key, value, state, msg, el, step, person, kind="new"):
        """Merge one checked value into the record, by S1 to S5, S14 and S15."""
        fid = key.split(":")[0]
        cur = self.facts.get(key)
        src = self._src(msg, el, step)
        if cur is None:
            self.facts[key] = {"key": key, "fid": fid, "value": value, "state": state, "alt": None, "was": None,
                               "src": [src], "by": person, "step": step}
            return
        cur["src"].append(src)
        if cur["state"] == "two":
            if state == "in" and (kind == "correction" or same_value(fid, cur["value"], value)
                                  or same_value(fid, cur["alt"], value)):
                other = cur["alt"] if same_value(fid, cur["value"], value) else cur["value"]
                cur.update(value=value, state="in", alt=None, was=other, by=person, step=step)
            return
        if same_value(fid, cur["value"], value):
            if len(str(value)) > len(str(cur["value"])):
                # a fuller form ("Nikhil" then "Nikhil Sato") changes what is shown, so it waits for approval again
                cur.update(value=value, step=step)
            if cur["state"] in ("confirm", "other_signer") and state == "in":
                cur.update(state="in", step=step, by=person)
            return
        decision_ok = fid not in DECISIONS or person == cur["by"]
        if cur["state"] == "confirm" and state == "in":
            cur.update(was=cur["value"], value=value, state="in", by=person, step=step)
        elif cur["state"] == "held" and state == "in" and person == cur["by"]:
            cur.update(was=cur["value"], value=value, state="in", by=person, step=step)
        elif kind == "correction" and decision_ok and state in ("in", "confirm", "held"):
            cur.update(was=cur["value"], value=value, state=state, by=person, step=step)
        else:
            cur.update(alt=value, state="two", step=step)

    # rows ---------------------------------------------------------------
    def _find_row(self, name):
        if name in self.rows:
            return name
        first = name.split()[0].lower()
        hits = [n for n in self.rows if n.split()[0].lower() == first]
        return hits[0] if len(hits) == 1 else None

    def put_rows(self, msg, rows, step):
        # A team list is told by its shape: two or more rows, each on its own line with the name and at least one
        # more field set apart (a comma, tab, bar, semicolon, colon, spaced hyphen or a run of spaces). Names in passing ("Anika is in
        # Phoenix, / Rhys is in Seattle") are row updates, not a list, however many lines they take.
        shaped = sorted({r["line"] for r in rows if list_shaped(msg["lines"][r["line"] - 1], r["name"])})
        is_list = len(shaped) >= 2
        stated = self.facts.get("audit.w2_count")
        if is_list and stated and isinstance(stated["value"], int) and len(shaped) * 2 < stated["value"]:
            # two or three rows against a stated count of fourteen is not the team list; the list is still owed
            is_list = False
        if is_list and not stated and len(shaped) < 3 and not any(r.get("type") or r.get("email") for r in rows):
            # two lines of names with no count stated, no type and no email ("Anika - design - Phoenix") are names in
            # passing, not the team list
            is_list = False
        for r in rows:
            line_text = msg["lines"][r["line"] - 1]
            key = self._find_row(r["name"])
            if key is None:
                if not is_list and self.rows:
                    self.pending_rows.append({**r, "msg": msg["id"], "step": step})
                    continue
                if not is_list:
                    self.pending_rows.append({**r, "msg": msg["id"], "step": step})
                    continue
                row = {"name": r["name"], "state": r.get("state"), "type": r.get("type", "w2"),
                       "start_date": r.get("start_date"), "email": r.get("email"),
                       "upcoming_no_date": bool(UPCOMING_WORDS.search(line_text)) and not r.get("start_date"),
                       "src": [{"msg": msg["id"], "line": r["line"], "step": step}], "was": {}, "two": {}, "step": step}
                self.rows[r["name"]] = row
                continue
            row = self.rows[key]
            row["src"].append({"msg": msg["id"], "line": r["line"], "step": step})
            for field in ("state", "type", "start_date", "email"):
                new = r.get(field)
                if new is None or new == row.get(field):
                    continue
                if row.get(field) is None:
                    row[field] = new
                elif CORRECTION_WORDS.search(line_text):
                    row["was"][field] = row[field]
                    row[field] = new
                else:
                    row["two"][field] = (row[field], new)
                row["step"] = step
            if r.get("start_date"):
                row["upcoming_no_date"] = False
        if is_list and self.list_states is None:
            returned = {r["line"] for r in rows}
            self.list_short = sum(1 for n in list_block(msg["lines"], shaped) if n not in returned)
            self.list_msg = msg["id"]
            self.list_step = step
            self.list_states = {row["state"] for row in self.rows.values() if row.get("type") == "w2" and row.get("state")}
            for p in list(self.pending_rows):
                key = self._find_row(p["name"])
                if key and p.get("state") and p["state"] != self.rows[key].get("state"):
                    pass  # an earlier prose mention that differs is left to the work-states comparison
                if key:
                    self.pending_rows.remove(p)

    # one message --------------------------------------------------------
    def settle(self, msg, checked, step):
        """Apply one checked reply. `checked` is read.check_reply's output, or None for a broken message."""
        self.events.append((step, msg["id"]))
        if checked is None:
            self.notread.append({"msg": msg["id"], "step": step})
            return
        self.refused += [{**r, "msg": msg["id"]} for r in checked["refused"]]
        person = msg["from_name"]
        seen = {}
        for f in checked["facts"]:
            if f["fact"] == "bor.group_numbers":
                k = f["fact"] + ":" + str(f["value"]).split(":")[0]
            elif f["fact"] == "payroll.work_states":
                k = f["fact"] + ":" + str(f["value"])
            else:
                k = f["fact"]
            seen.setdefault(k, []).append(f)
        for key, els in seen.items():
            values = {str(e["value"]) for e in els}
            if len(values) > 1 and not any(e["kind"] == "correction" for e in els):
                a, b = els[0], next(e for e in els if str(e["value"]) != str(els[0]["value"]))
                self._put_one(key, a, msg, step, person)
                self.facts[key].update(alt=b["value"], state="two")
                self.facts[key]["src"].append(self._src(msg, b, step))
                continue
            for e in els:
                self._put_one(key, e, msg, step, person)
        self.put_rows(msg, checked["employees"], step)
        for q in checked["questions"]:
            entry = {**q, "msg": msg["id"], "step": step, "to": "broker" if q["kind"] in ("advice", "unsure") else "specialist"}
            words = norm(entry.get("route") or entry["quote"])
            same = next((x for x in self.questions if x["msg"] == msg["id"] and words and
                         (words in norm(x.get("route") or x["quote"]) or norm(x.get("route") or x["quote"]) in words)), None)
            if same is not None:
                # the same question returned twice (once over two lines, once on one): its words hold the other's.
                # Two different questions, even on one line, are both kept.
                if same["to"] == "specialist" and entry["to"] == "broker":
                    self.questions[self.questions.index(same)] = entry
                continue
            self.questions.append(entry)
        filled = {e["fact"] for e in checked["facts"]} | ({"employees"} if checked["employees"] else set())
        for r in checked["requests"]:
            ask = next((a for f in self.requests for a in f["asks"] if a["id"] == r["request"]), None)
            if ask is None:
                continue
            ok = r["status"] == "promised" or bool(set(ask["facts"]) & filled) or (
                ask["group"] in ("work_emails", "start_dates", "employee_list") and "employees" in filled)
            if ok:
                self.answers.append({**r, "msg": msg["id"], "step": step, "group": ask["group"]})

    def _put_one(self, key, e, msg, step, person):
        fid = e["fact"]
        value = e["value"]
        if fid == "audit.w2_count":
            state = "confirm" if (not e["sure"] or e.get("hedged")) else "in"
        elif fid == "audit.renewal_date":
            state = "confirm" if (not e["sure"] or e.get("bare_month")) else "in"
        elif fid == "payroll.section125" and value == "not sure":
            state = "held"
        else:
            state = "in" if e["sure"] else "confirm"
        if fid == "bor.signed_letter":
            signer = self.facts.get("bor.signer_name")
            if not signer or not signed_by(msg, signer["value"]):
                state = "other_signer"
        self.put(key, value, state, msg, e, step, person, e.get("kind", "new"))
