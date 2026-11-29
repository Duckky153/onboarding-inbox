"""The follow-up to the client, written by code from fixed sentences. Sample data build.

It is given the record, never a message line or a question's words: every sentence comes from facts.json with
its blanks filled from the record (a name from the team list, a line of coverage, a value to confirm).
"""
import datetime as dt
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
CFG = json.loads((HERE / "facts.json").read_text())
FACTS = {f["id"]: f for f in CFG["facts"]}
FU = CFG["followup"]
MON = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
       "November", "December"]
MON3 = [m[:3] for m in MON]


def join(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def render(fid, value, entry=None):
    """A value as a follow-up sentence shows it."""
    t = FACTS[fid]["type"]
    if t == "date":
        d = dt.date.fromisoformat(value)
        if entry and entry.get("bare_month"):
            return f"in {MON[d.month - 1]}"
        return f"on {MON3[d.month - 1]} {d.day}, {d.year}"
    return str(value)


def first_name(full):
    return str(full).split()[0]


def ask_line(a, d):
    fid = a["facts"][0]
    spec = FACTS[fid]
    if a["kind"] == "two":
        if fid == "payroll.work_states":
            return FU["two_states"].format(a=join(str(a["a"]).split(", ")), b=join(str(a["b"]).split(", ")))
        say = spec.get("say", {})
        return FU["two_answers"].format(phrase=spec["phrase"], a=say.get(a["a"], a["a"]), b=say.get(a["b"], a["b"]))
    if a["kind"] == "confirm":
        entry = d.get(fid, {})
        bare = bool(entry.get("bare_month"))
        if a["value"] in spec.get("confirm_values", {}):
            return spec["confirm_values"][a["value"]]
        value = spec.get("say", {}).get(a["value"]) or render(fid, a["value"], {"bare_month": bare})
        return spec["confirm"].format(value=value)
    if a["group"] == "group_numbers":
        return spec["ask"].format(line=a["line"])
    if a["group"] in ("work_emails", "start_dates"):
        names = a["names"]
        return spec["ask"].format(name=names[0]) if len(names) == 1 else spec["ask_many"].format(names=join(names))
    if a["group"] == "admin_email":
        return spec["ask"].format(name=first_name(a["name"]))
    if a["group"] == "signer" and a.get("title_only"):
        return FACTS["bor.signer_name"]["ask_title_unknown"]
    if a["group"] == "signer" and a.get("have_name"):
        return FACTS["bor.signer_name"]["ask_title"].format(name=d["bor.signer_name"]["value"])
    return spec["ask"]


PROMISE_LASTS = 2   # follow-ups a promise covers before the item is asked for again


def split_ask(a, c, client):
    """One ask as (the ask line's input, the promised names or phrase). An item the client said they would send is not
    chased as if it were new: for the next two follow-ups it gets an "I'll watch for" line instead. A promise covers
    only the names its own line mentions (all of them when the ask named one person)."""
    if a["kind"] != "ask":
        return a, None
    now = len(c.requests) + 1
    said = []
    for x in c.answers:
        if x["status"] != "promised" or x["group"] != a["group"]:
            continue
        made_in = sum(1 for f in c.requests if f["step"] < x["step"])
        if now - made_in <= PROMISE_LASTS:
            said.append(x)
    if not said:
        return a, None
    if a["group"] not in ("work_emails", "start_dates"):
        return None, {"group": a["group"], "phrase": FACTS[a["facts"][0]]["phrase"]}
    msgs = {m["id"]: m for m in client["messages"]}
    covered = set()
    for x in said:
        text = msgs[x["msg"]]["lines"][x["line"] - 1]
        hit = {n for n in a["names"] if re.search(r"(?<![A-Za-z])" + re.escape(first_name(n)) + r"(?![A-Za-z])", text)}
        covered |= hit or (set(a["names"]) if len(a["names"]) == 1 else set())
    rest = [n for n in a["names"] if n not in covered]
    kept = [n for n in a["names"] if n in covered]
    if not kept:
        return a, None
    return ({**a, "names": rest} if rest else None), {"group": a["group"], "names": kept}


def promised_text(p):
    spec = FACTS["setup.work_emails" if p["group"] == "work_emails" else "setup.start_dates"]
    names = p["names"]
    return spec["promised"].format(name=names[0]) if len(names) == 1 else spec["promised_many"].format(names=join(names))


def client_people(client, upto):
    """The client's people on the thread so far, the main contact first."""
    names = [client["contact"]]
    for m in client["messages"]:
        if m["date"] > upto:
            break
        if m["role"] == "client" and m["from_name"] not in names:
            names.append(m["from_name"])
    return names


def asker_of(q, client, people):
    """Who asked a question: the sender, or, in the specialist's call notes, the client person the line names."""
    msg = next(m for m in client["messages"] if m["id"] == q["msg"])
    if msg["role"] == "client":
        return msg["from_name"]
    line = msg["lines"][q["line"] - 1]
    return next((p for p in people if re.search(r"(?<![A-Za-z])" + re.escape(p.split()[0]) + r"(?![A-Za-z])", line)), None)


def thanks(client, c, since):
    ids = {s["msg"] for s in since if s["type"] == "message"}
    docs = []
    for fid, word in CFG["documents"].items():
        if fid == "audit.employee_list":
            per_msg = {}
            for r in c.rows.values():
                for src in r["src"]:
                    if src["msg"] in ids:
                        per_msg[src["msg"]] = per_msg.get(src["msg"], 0) + 1
            if any(n >= 2 for n in per_msg.values()):
                docs.append(word)
            continue
        e = c.facts.get(fid)
        if e and any(s["msg"] in ids for s in e["src"]):
            docs.append(word)
    if docs:
        return FU["thanks_docs"].format(documents=join(docs))
    kinds = {m["kind"] for m in client["messages"] if m["id"] in ids}
    if "reply" in kinds and "call_notes" in kinds:
        return FU["thanks_both"]
    if "reply" in kinds:
        return FU["thanks_reply"]
    if "call_notes" in kinds:
        return FU["thanks_call"]
    return FU["thanks_note"]


def build(client, c, d, todo, since, broker_due, upto=None):
    """The follow-up's lines, in order: greeting, thanks, asks (numbered when two or more), what the specialist will
    watch for, the broker line, the line for a setup question, closing. Every sentence is fixed; code fills only names,
    values and lines of coverage."""
    upto = upto or max(s["date"] for s in since)
    people = client_people(client, upto)
    to = people[0]
    lines = [FU["greeting"].format(name=join(first_name(p) for p in people)), "", thanks(client, c, since)]
    asks, phrases, named = [], [], []
    for a in todo:
        ask, promised = split_ask(a, c, client)
        if ask is not None:
            asks.append(ask)
        if promised and "phrase" in promised:
            phrases.append(promised)
        elif promised:
            named.append(promised)
    texts = [ask_line(a, d) for a in asks]
    ask_idx = []
    if len(texts) == 1:
        ask_idx.append(len(lines))
        lines.append(texts[0])
    elif texts:
        prev = c.requests[-1] if c.requests else None
        before = {(x["group"], x["kind"]) for x in prev["asks"]} if prev else set()
        if prev and all((x["group"], x["kind"]) in before for x in asks):
            when = dt.date.fromisoformat(prev["date"][:10])
            lines.append(FU["lead_in_repeat"].format(date=f"{MON3[when.month - 1]} {when.day}"))
        else:
            lines.append(FU["lead_in"])
        for i, t in enumerate(texts, 1):
            ask_idx.append(len(lines))
            lines.append(f"{i}. {t}")
    for p in named:
        lines.append(promised_text(p))
    if phrases:
        lines.append(FU["promised"].format(phrases=join(p["phrase"] for p in phrases)))
    last = c.requests[-1]["step"] if c.requests else 0
    new_qs = [q for q in c.questions if q["step"] > last]
    broker_asker, broker_askers, setup_askers = None, [], []
    if broker_due:
        askers = []
        for q in new_qs:
            if q["to"] == "broker":
                who = asker_of(q, client, people)
                if who not in askers:
                    askers.append(who)
        broker_askers = askers
        many = "_many" if broker_due > 1 else ""
        if askers == [to] and len(people) == 1:
            lines.append(FU["broker" + many + "_you"])
            broker_asker = to
        elif len(askers) == 1 and askers[0]:
            lines.append(FU["broker" + many + "_name"].format(name=first_name(askers[0])))
            broker_asker = askers[0]
        else:
            lines.append(FU["broker" + many])
    setup = [q for q in new_qs if q["to"] == "specialist"]
    if setup:
        who = asker_of(setup[0], client, people)
        setup_askers = [asker_of(q, client, people) for q in setup]
        tail = "" if broker_due else "_only"
        if len(setup) > 1:
            lines.append(FU["setup_many" + tail])
        elif who and who == broker_asker:
            lines.append(FU["setup_you" + tail])
        elif who and (who != to or len(people) > 1):
            lines.append(FU["setup_name" + tail].format(name=first_name(who)))
        else:
            lines.append(FU["setup_you" + tail])
    lines += ["", FU["closing"], client["specialist"]]
    info = {"promised": named + phrases, "broker_askers": broker_askers, "setup_askers": setup_askers}
    return lines, ask_idx, people, info
