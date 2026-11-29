"""What the AI reader is shown for one message, and code's checks on everything it returns. Sample data build.

The reader picks lines and values; code decides whether each pick is real: the quote must be word for word in
its line, the value must parse and sit inside that quote. Anything that fails is dropped and counted.
"""
import datetime as dt
import re
import json
import pathlib

import parse

HERE = pathlib.Path(__file__).resolve().parent
FACTS = {f["id"]: f for f in json.loads((HERE / "facts.json").read_text())["facts"]}
READ_FACTS = [f for f in FACTS.values() if not f.get("never_in_sample") and f["type"] not in ("derived", "rows", "states")
              or f["id"] == "payroll.work_states"]
MAX_LINES, MAX_CHARS = 250, 12000
FACT_KEYS = {"fact", "value", "line", "line_end", "quote", "sure", "kind"}
ROW_KEYS = {"line", "name", "state", "type", "start_date", "email"}
Q_KEYS = {"line", "quote", "kind"}
REQ_KEYS = {"request", "status", "line", "quote"}


class Broken(ValueError):
    pass


NOT_A_NO = re.compile(r"\bno\s+(idea|clue)\b|\bnot\s+sure\b", re.I)


def render_message(msg):
    """The message as the reader sees it: header lines, then numbered body lines."""
    head = [f"MESSAGE {msg['id']}", f"From: {msg['from_name']}", f"Date: {msg['date'].replace('T', ' ')}",
            f"Kind: {msg['channel'].replace('_', ' ')}", f"Subject: {msg['subject']}"]
    if msg.get("attachments"):
        head.append("Attachments: " + ", ".join(msg["attachments"]))
    body = [f"L{i:02d}| {line}" for i, line in enumerate(msg["lines"], 1)]
    text = "\n".join(head + body)
    if len(msg["lines"]) > MAX_LINES or len(text) > MAX_CHARS:
        raise Broken(f"{msg['id']} is over the reader's limits")
    return text


def render_context(record_view, open_requests):
    on = ["ON RECORD"] + [f"- {r['fact']} = {r['value']}{' (to confirm)' if r.get('confirm') else ''} (from {r['from']})"
                          for r in record_view] if record_view else ["ON RECORD", "- nothing yet"]
    req = ["OPEN REQUESTS"] + [f"- {r['id']}: {r['label']}{' (confirm: ' + str(r['value']) + ')' if r.get('value') else ''}"
                               for r in open_requests] if open_requests else ["OPEN REQUESTS", "- none"]
    return "\n".join(on + [""] + req)


def validate_shape(reply, msg_id):
    if not isinstance(reply, dict) or set(reply) != {"message_id", "facts", "employees", "questions", "requests"}:
        raise Broken("top-level keys")
    if reply["message_id"] != msg_id:
        raise Broken("message_id")
    for key, allowed, required in (("facts", FACT_KEYS, {"fact", "value", "line", "quote", "sure", "kind"}),
                                   ("employees", ROW_KEYS, {"line", "name"}),
                                   ("questions", Q_KEYS, Q_KEYS), ("requests", REQ_KEYS, REQ_KEYS)):
        if not isinstance(reply[key], list):
            raise Broken(key)
        for el in reply[key]:
            if not isinstance(el, dict) or set(el) - allowed or required - set(el):
                raise Broken(f"{key} element keys")
            if not isinstance(el["line"], int) or isinstance(el["line"], bool):
                raise Broken(f"{key} line")
            if "line_end" in el and el["line_end"] is not None and (not isinstance(el["line_end"], int) or isinstance(el["line_end"], bool)):
                raise Broken(f"{key} line_end")
            if el.get("line_end") is None:
                el.pop("line_end", None)
    for f in reply["facts"]:
        if f["kind"] not in ("new", "same", "correction") or not isinstance(f["sure"], bool):
            raise Broken("fact kind or sure")
    for q in reply["questions"]:
        if q["kind"] not in ("advice", "setup", "unsure"):
            raise Broken("question kind")
    for r in reply["requests"]:
        if r["status"] not in ("answered", "promised"):
            raise Broken("request status")


def _lines(msg, line, line_end=None):
    n = len(msg["lines"])
    end = line_end if line_end is not None else line
    if not (1 <= line <= n) or not (line <= end <= min(line + 2, n)):
        return None
    return " ".join(msg["lines"][line - 1:end])


def check_fact(f, msg, ref):
    """Returns (normalized value, None) or (None, reason)."""
    spec = FACTS.get(f["fact"])
    if not spec or spec.get("never_in_sample") or spec["type"] in ("derived", "rows"):
        return None, "unknown fact"
    text = _lines(msg, f["line"], f.get("line_end"))
    if text is None:
        return None, "no such line"
    if not parse.quote_in_line(f["quote"], text):
        return None, "quote not word for word in its line"
    q, v, t = parse.fold(f["quote"]), f["value"], spec["type"]
    if t == "date":
        d = parse.parse_date_value(v)
        if not d:
            return None, "date does not parse"
        found, bare = parse.dates_in(q, ref)
        if d not in found:
            return None, "date not in the quote"
        if spec.get("first_of_month") and d.day != 1:
            return None, "renewal date not the first of a month"
        if not ref < d <= ref + dt.timedelta(days=31 * spec.get("within_months", 13)):
            return None, "renewal date out of range"
        return {"value": d.isoformat(), "bare_month": bare}, None
    if t == "count":
        try:
            n = int(v)
        except (TypeError, ValueError):
            return None, "count does not parse"
        if not spec["min"] <= n <= spec["max"] or n not in parse.numbers_in(q):
            return None, "count out of range or not in the quote"
        return {"value": n, "hedged": hedged(q)}, None
    if t == "event":
        if v not in spec["values"]:
            return None, "event value not allowed"
        if spec.get("only_from") == "call_notes" and msg["kind"] != "call_notes":
            return None, "audit call only from call notes"
        if not any(s in q.lower() for s in spec.get("synonyms", [])):
            return None, "event word not in the quote"
        return {"value": v}, None
    if t == "enum":
        if v in spec["values"]:
            if not parse.choice_in(f["fact"], v, q):
                return None, "choice not in the quote"
            if v == "no" and NOT_A_NO.search(q):
                return None, "a 'no idea' is not a no"
            return {"value": v}, None
        if f["fact"] == "setup.waiting_period" and isinstance(v, str) and v and v.lower() in q.lower():
            return {"value": v}, None
        return None, "choice not allowed"
    if t == "group":
        g = parse.group_in(v, q)
        if not g:
            return None, "group line or number not in the quote"
        return {"value": f"{g[0]}:{g[1]}"}, None
    if t == "states":
        code = str(v).upper()
        if code not in parse.STATES or code not in parse.states_in(q):
            return None, "state not in the quote"
        return {"value": code}, None
    if t == "email":
        if v not in parse.emails_in(q):
            return None, "email not in the quote"
        return {"value": v}, None
    if t in ("text", "name"):
        if not isinstance(v, str) or not v.strip() or len(v) > spec.get("max_len", 120):
            return None, "text empty or too long"
        if v.strip().lower() not in q.lower():
            return None, "text not in the quote"
        return {"value": v.strip()}, None
    return None, "unknown type"


def word_in(word, low):
    return re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", low) is not None


def hedged(q):
    """A count said loosely: "~14", "about 14", "14ish", "14-ish", or asked as a question."""
    low = q.lower()
    return ("~" in low or "?" in low or bool(re.search(r"\d\s*-?ish(?![a-z])", low))
            or any(word_in(w, low) for w in ("about", "around", "roughly", "approximately", "give or take")))


def type_word_in(word, low):
    """A type word on a row. The short ones ("pt", "ft") count only as a field of their own, so "Lisbon PT" is a place."""
    if word in ("pt", "ft"):
        return any(f.strip() == word for f in re.split(r",|\t|\||;|\s-\s|\s{2,}", low))
    return word_in(word, low)


TYPE_WORDS = {"w2": ["w2", "w-2", "employee", "ft", "full time", "full-time", "part time", "part-time", "pt"],
              "contractor": ["contractor", "1099", "contract", "freelance", "freelancer"]}


def check_row(r, msg, ref):
    """A row is kept when its name is on its line. A field that is not on the line (a state, a start date, an email)
    is dropped from the row and counted as refused; the person stays on the list, so the count stays right."""
    text = _lines(msg, r["line"])
    if text is None:
        return None, "no such line", []
    if not r.get("name") or r["name"].split()[0].lower() not in text.lower():
        return None, "name not in its line", []
    out = {"line": r["line"], "name": r["name"].strip()}
    dropped = []
    if r.get("state"):
        code = str(r["state"]).upper()
        if code in parse.states_in(text):
            out["state"] = code
        else:
            dropped.append("state")
    if r.get("type"):
        low = text.lower()
        if r["type"] == "unclear":
            out["type"] = "unclear"
        elif r["type"] in TYPE_WORDS and any(type_word_in(w, low) for w in TYPE_WORDS[r["type"]]):
            out["type"] = r["type"]
        else:
            out["type"] = "unclear"
    if r.get("start_date"):
        d = parse.parse_date_value(r["start_date"])
        found, _ = parse.dates_in(text, ref)
        if d and d in found:
            out["start_date"] = d.isoformat()
        else:
            dropped.append("start date")
    if r.get("email"):
        if r["email"] in parse.emails_in(text):
            out["email"] = r["email"]
        else:
            dropped.append("email")
    if dropped:
        out["unread"] = dropped
    return out, None, dropped


SENTENCE_END = re.compile(r"[.!?](?=\s|$)")


def whole_question(msg, line, quote):
    """A plan question goes to the broker in the client's own words, from the start of its sentence to its question
    mark. Code takes it back to where the sentence starts (on that line, or the line before when that line does not
    end a sentence) and, when the AI's quote stops before the question does, carries it on to the question mark, at
    most two more lines. A quote that already ends a sentence is not carried on. Returns the text and its lines."""
    text = parse.fold(_lines(msg, line) or "")
    start = max(text.lower().find(quote.lower()), 0)
    first = line
    ends = [m.end() for m in SENTENCE_END.finditer(text[:start])]
    words = text[ends[-1]:].lstrip() if ends else text
    if not ends and line > 1:
        prev = parse.fold(msg["lines"][line - 2]).rstrip()
        greeting = prev.endswith(",") and prev.split()[0].lower().strip(",") in ("hi", "hello", "hey", "dear", "thanks")
        if prev and not prev.startswith(">") and prev[-1] not in ".!?:" and not greeting:
            pends = [m.end() for m in SENTENCE_END.finditer(prev)]
            tail = prev[pends[-1]:].strip() if pends else prev.strip()
            if tail:
                words = tail + " " + text.lstrip()
                first = line - 1
    qat = len(words) - len(text[start:])
    end = line
    if not text[start:].rstrip().endswith((".", "!", "?")):
        while "?" not in words[qat:] and end < len(msg["lines"]) and end < line + 2:
            nxt = parse.fold(msg["lines"][end]).strip()
            if not nxt or nxt.startswith(">"):
                break
            words = words.rstrip() + " " + nxt
            end += 1
        if "?" not in words[qat:]:
            words, end = words[:len(words)] if end == line else (text[ends[-1]:].lstrip() if ends else text), line
    if end != line:
        # carried onto the next line: stop at the first sentence end after the quote
        m = SENTENCE_END.search(words, max(qat + len(text[start:].rstrip()) - 1, qat))
        if m:
            words = words[:m.end()]
    elif "?" in words[qat:]:
        words = words[:words.index("?", qat) + 1]
    words = re.sub(r"^\s*([-*\u2022]|\d+[.)])\s+", "", words)
    out = {"route": words.strip()}
    if end != line:
        out["line_end"] = end
    if first != line:
        out["line_from"] = first
    return out


def find_question(msg, line, quote):
    """A quote that is not on its line but is word for word on the line just before or after: that line."""
    for n in (line - 1, line + 1):
        text = _lines(msg, n)
        if text is not None and parse.quote_in_line(quote, text):
            return n
    return None


def check_reply(reply, msg, open_requests):
    """Code's checks on one reply. Returns accepted elements and every refusal with its reason."""
    validate_shape(reply, msg["id"])
    ref = dt.datetime.fromisoformat(msg["date"]).date()
    out = {"facts": [], "employees": [], "questions": [], "requests": [], "refused": []}
    for f in reply["facts"]:
        val, why = check_fact(f, msg, ref)
        if why:
            out["refused"].append({"what": "fact", "fact": f["fact"], "line": f["line"], "why": why})
            continue
        out["facts"].append({**f, **val})
    for r in reply["employees"]:
        row, why, dropped = check_row(r, msg, ref)
        if why:
            out["refused"].append({"what": "row", "name": r.get("name"), "line": r["line"], "why": why})
            continue
        for field in dropped:
            out["refused"].append({"what": "row " + field, "name": r.get("name"), "line": r["line"],
                                   "why": field + " not in its line"})
        out["employees"].append(row)
    for q in reply["questions"]:
        text = _lines(msg, q["line"])
        ok = text is not None and parse.quote_in_line(q["quote"], text)
        if not ok:
            out["refused"].append({"what": "question", "line": q["line"], "why": "quote not word for word in its line"})
            if q["kind"] in ("advice", "unsure"):
                # the safe side: a plan question still reaches the broker. Its words one line off are taken from there;
                # otherwise the flagged line goes, carried on to its question mark.
                near = find_question(msg, q["line"], q["quote"])
                at, quote = (near, parse.fold(q["quote"])) if near else (q["line"], text)
                if quote is not None:
                    entry = {"line": at, "quote": quote, "kind": q["kind"], "whole_line": near is None}
                    entry.update(whole_question(msg, at, quote))
                    out["questions"].append(entry)
            continue
        entry = {"line": q["line"], "quote": parse.fold(q["quote"]), "kind": q["kind"]}
        if q["kind"] in ("advice", "unsure"):
            entry.update(whole_question(msg, q["line"], entry["quote"]))
        out["questions"].append(entry)
    open_ids = {r["id"]: r for r in open_requests}
    for r in reply["requests"]:
        text = _lines(msg, r["line"])
        if r["request"] not in open_ids or text is None or not parse.quote_in_line(r["quote"], text):
            out["refused"].append({"what": "request", "request": r["request"], "why": "unknown request or quote not in its line"})
            continue
        out["requests"].append({"request": r["request"], "status": r["status"], "line": r["line"]})
    return out
