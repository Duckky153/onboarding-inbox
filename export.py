"""Writes what the page draws, from a run: every step's tracker, message list, source lines, facts panel and
stage views, before and after Approve. Sample data build. The page script only draws this file.
"""
import datetime as dt
import json
import re
import pathlib

import engine
import followup
from settle import FACTS

HERE = pathlib.Path(__file__).resolve().parent
W = json.loads((HERE / "wording.json").read_text())
CFG = json.loads((HERE / "facts.json").read_text())
CHROME = json.loads((HERE / "chrome.json").read_text())
MON = engine.MON
DAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
ROW_CAP = 7


def cap(s):
    return engine.cap(s)


def short_date(iso):
    d = dt.date.fromisoformat(iso[:10])
    return f"{MON[d.month - 1]} {d.day}"


def display(x, client, as_of, d=None):
    """A fact's value as the facts panel shows it (code-formatted, or a span of its line)."""
    fid, v, st = x["fid"], x["value"], x["status"]
    t = FACTS[fid]["type"]
    if st == "missing":
        return W["row"]["not_given"]
    if fid == "audit.w2_count":
        if x.get("counted") and x.get("upcoming") and x.get("upcoming_date"):
            return W["row"]["plus_upcoming"].format(n=v, k=x["upcoming"], date=short_date(x["upcoming_date"]))
        if st == "confirm" and x.get("list_unsure"):
            return W["row"]["count_unsure"].format(value=v)
        if st == "confirm":
            return W["row"]["about"].format(value=v) if any(s.get("hedged") for s in x["src"][-1:]) else W["row"]["unsure_suffix"].format(value=v)
        if st == "two":
            return W["row"]["or"].format(a=v, b=x.get("alt"))
        return str(v)
    if fid == "audit.employee_list":
        n = x["contractors"]
        return W["row"]["list_w2"].format(w2=x["w2"]) + (W["row"]["list_contractor" if n == 1 else "list_contractors"].format(n=n) if n else "")
    if fid == "bor.group_numbers":
        if not v:
            return W["row"]["not_given"]
        return ", ".join(W["row"]["group_masked"].format(line=cap(l), last4=num[-4:]) for l, num in v.items())
    if fid == "setup.work_emails":
        return W["row"]["emails"].format(n=v[0], m=v[1])
    if fid == "setup.start_dates":
        if x["status"] == "blank":
            return W["row"]["dates_missing"].format(names=", ".join(x["names"]))
        return ", ".join(short_date(d) for d in v) if v else W["row"]["none_upcoming"]
    if fid == "payroll.work_states":
        if st == "two":
            return W["row"]["or"].format(a=", ".join(v), b=", ".join(x.get("alt") or []))
        if st == "prose":
            return W["row"]["states_prose"].format(value=", ".join(v))
        return ", ".join(v)
    if t == "event":
        if fid == "audit.call_held":
            return W["row"]["held"].format(date=short_date(x["date"]))
        if fid == "bor.signed_letter":
            if x.get("raw_state") == "other_signer":
                return W["row"]["other_signer"]
            return W["row"]["signed"].format(date=short_date(x["date"]), name=signer_name(x, d))
        if fid == "audit.renewal_notice" and client:
            dated = notice_date(x, client)
            if dated:
                return W["row"]["notice"].format(date=dated)
        return W["row"]["file"]
    if t == "date":
        d = dt.date.fromisoformat(v)
        if st == "confirm" and x.get("bare_month"):
            return W["row"]["unsure_suffix"].format(value=MON[d.month - 1])
        text = f"{MON[d.month - 1]} {d.day}, {d.year}"
        return W["row"]["unsure_suffix"].format(value=text) if st == "confirm" else text
    if st == "two":
        return W["row"]["or"].format(a=v, b=x.get("alt"))
    text = cap(str(v)) if t == "enum" else str(v)
    return W["row"]["unsure_suffix"].format(value=text) if st == "confirm" else text


def notice_date(x, client):
    """The notice's own date, when a line of the forwarded notice says "Notice date MM/DD/YYYY" (code reads it)."""
    src = x["src"][-1] if x["src"] else None
    msg = next((m for m in client["messages"] if src and m["id"] == src["msg"]), None)
    for line in (msg["lines"] if msg else []):
        mm = re.search(r"notice date\W+(\d{1,2})/(\d{1,2})/(\d{4})", line, re.I)
        if mm:
            d = dt.date(int(mm.group(3)), int(mm.group(1)), int(mm.group(2)))
            return f"{MON[d.month - 1]} {d.day}"
    return None


def signer_name(x, d):
    """The signer as the signed letter's own line names them (the full name when the record holds a first name)."""
    base = (d or {}).get("bor.signer_name", {}).get("value") or ""
    quote = x["src"][-1].get("quote", "") if x["src"] else ""
    m = re.search(re.escape(base) + r"(\s+[A-Z][a-z]+)?", quote) if base else None
    return m.group(0) if m else base


def was_text(x):
    w = x.get("was")
    if not w:
        return None
    if isinstance(w, dict):
        return None
    if isinstance(w, list):
        return W["row"]["was"].format(value=", ".join(w))
    if FACTS[x["fid"]]["type"] == "date":
        d = dt.date.fromisoformat(w)
        earlier = [s for s in x["src"] if s.get("value") == w]
        if earlier and (earlier[0].get("bare") or earlier[0].get("hedged")):
            return W["row"]["was"].format(value=W["row"]["unsure_suffix"].format(value=MON[d.month - 1]))
        return W["row"]["was"].format(value=f"{MON[d.month - 1]} {d.day}, {d.year}")
    return W["row"]["was"].format(value=w)


def row_status(x, approved_through):
    if x["status"] in ("missing", "confirm", "two", "held", "blank", "partial", "prose") or x.get("raw_state") == "other_signer":
        return "open"
    return "done" if x["step"] <= approved_through else "ring"


def src_label(client, src, msgs_by_id, day0):
    m = msgs_by_id.get(src["msg"])
    if not m:
        return ""
    day = (dt.date.fromisoformat(m["date"][:10]) - day0).days
    return W["source_from"].format(kind=engine.KIND_NAME.get(m["kind"], "Message"), day=day)


LIST_FACTS = ("audit.w2_count", "audit.employee_list", "payroll.work_states")


def fact_lines(x, c, mid, d, msgs_by_id):
    """The lines of message `mid` a fact comes from. Team-list facts point at the rows that make them: the whole list
    for the count, the list and the work states; the blank rows for work emails; the rows with a start date (or a
    hire with none) for start dates. The signed letter also points at the line that names who signed."""
    lines = sorted({ln for s in x["src"] if s["msg"] == mid
                    for ln in range(s["line"], (s.get("line_end") or s["line"]) + 1)})
    row_lines = {r["name"]: [s["line"] for s in r["src"] if s["msg"] == mid] for r in c.rows.values()}
    if not any(row_lines.values()):
        pass
    elif x["fid"] in LIST_FACTS and (x["fid"] != "payroll.work_states" or x["status"] != "prose"):
        lines = sorted({ln for ls in row_lines.values() for ln in ls} | set(lines))
    elif x["fid"] == "setup.work_emails":
        blank = set(x.get("names") or [])
        lines = sorted({ln for n, ls in row_lines.items() if n in blank for ln in ls}) or lines
    elif x["fid"] == "setup.start_dates":
        dated = {r["name"] for r in c.rows.values() if r.get("start_date") or r.get("upcoming_no_date")}
        lines = sorted({ln for n, ls in row_lines.items() if n in dated for ln in ls}) or lines
    if x["fid"] == "bor.signed_letter" and mid in msgs_by_id:
        lines = sorted(set(lines) | {i for i, t in enumerate(msgs_by_id[mid]["lines"], 1) if "signed by" in t.lower()})
    return lines


def message_rows(snap_c, d, msg, client, approved_through, day0, msgs_by_id, this_step=0):
    """View A rows for one message step, people's items first, and the problem line."""
    mid = msg["id"]
    qs = [q for q in snap_c.questions if q["msg"] == mid]
    rows, cases = [], []
    for q in sorted(qs, key=lambda q: q["to"] != "broker"):
        rows.append({"kind": "question", "to": q["to"], "label": W["broker_mark"] if q["to"] == "broker" else W["specialist_mark"],
                     "value": q.get("route") or q["quote"], "status": "broker" if q["to"] == "broker" else "open",
                     "lines": list(range(q.get("line_from") or q["line"], (q.get("line_end") or q["line"]) + 1))})
        cases.append(("advice" if q["to"] == "broker" else "setup", None))
    touched = [x for x in d.values() if any(s["msg"] == mid for s in x["src"])]
    order = {"confirm": 0, "two": 1, "held": 2, "blank": 3, "partial": 3}
    people = sorted([x for x in touched if x["status"] in order], key=lambda x: (order[x["status"]], x["stage"]))
    found = sorted([x for x in touched if x["status"] not in order], key=lambda x: (x["stage"], list(d).index(x["fid"])))
    for x in people + found:
        lines = fact_lines(x, snap_c, mid, d, msgs_by_id)
        st = row_status(x, approved_through)
        if st in ("done", "ring"):
            st = "done" if approved_through >= this_step else "ring"
        r = {"kind": "fact", "fid": x["fid"], "label": x["label"], "value": display(x, client, msg["date"][:10], d),
             "was": was_text(x), "status": st, "lines": lines,
             "chip": x["status"] not in ("two", "blank", "missing")}
        if x["fid"] == "payroll.section125" and x["status"] == "held":
            r["note"] = W["row"]["not_sure_note"]
        rows.append(r)
        if x["status"] == "two":
            cases.append(("two", x["fid"]))
        elif x["status"] == "confirm":
            cases.append(("confirm", x["fid"]))
        elif x["status"] == "held":
            cases.append(("held", x["fid"]))
        elif x["status"] == "blank":
            cases.append(("blank", x))
    return rows, cases


def problem_line(cases, rows, closing_fid, open_asks, msg_kind="message"):
    order = ["closing", "advice", "setup", "two", "confirm", "held", "open", "blank", "found"]
    picked = []
    kinds = [k for k, _ in cases]
    confirms = [f for k, f in cases if k == "confirm"]
    for kind in order:
        if len(picked) == 2:
            break
        if kind == "advice" and "advice" in kinds:
            picked.append(W["problem"]["advice"])
        elif kind == "setup" and "setup" in kinds:
            picked.append(W["problem"]["setup"])
        elif kind == "two" and "two" in kinds:
            fid = next(f for k, f in cases if k == "two")
            picked.append(W["problem"]["two"].format(phrase=FACTS[fid]["phrase"]))
        elif kind == "confirm" and confirms:
            picked.append(W["problem"]["confirm_one"].format(Phrase=cap(FACTS[confirms[0]]["phrase"])) if len(confirms) == 1
                          else W["problem"]["confirm_many"].format(n=len(confirms)))
        elif kind == "held" and "held" in kinds:
            fid = next(f for k, f in cases if k == "held")
            picked.append(W["problem"]["held"].format(phrase=FACTS[fid]["phrase"]))
        elif kind == "open" and open_asks:
            picked.append(W["problem"]["open_one"].format(Phrase=cap(open_asks[0])) if len(open_asks) == 1
                          else W["problem"]["open_many"].format(n=len(open_asks)))
        elif kind == "blank" and "blank" in kinds:
            x = next(f for k, f in cases if k == "blank")
            n = len(x["names"])
            base = "blank_date" if x["fid"] == "setup.start_dates" else "blank"
            picked.append(W["problem"][base if n == 1 else base + "_many"].format(n=n))
        elif kind == "closing" and closing_fid:
            picked.append(W["closing_line"][closing_fid])
        elif kind == "found" and not picked:
            n = sum(1 for r in rows if r["kind"] == "fact")
            key = "found_none" if n == 0 else ("found_one" if n == 1 else "found_many")
            picked.append(W["problem"][key].format(n=n, kind=msg_kind))
    return picked


def build_demo(run, client, misses=None):
    msgs_by_id = {m["id"]: m for m in client["messages"]}
    day0 = dt.date.fromisoformat(client["day0"])
    fu_by_id = {}
    out_steps = []
    message_list = []
    for s in run["steps"]:
        if s["type"] == "message":
            m = msgs_by_id[s["msg"]]
            message_list.append({"step": s["step"], "day": (dt.date.fromisoformat(m["date"][:10]) - day0).days,
                                 "kind": engine.KIND_NAME.get(m["kind"], "Message")})
        else:
            message_list.append({"step": s["step"], "day": (dt.date.fromisoformat(s["date"][:10]) - day0).days,
                                 "kind": engine.KIND_NAME["followup"]})
    for s in run["steps"]:
        c = engine.restore(client, s["snapshot"])
        as_of = s["date"][:10]
        d = engine.derive(c, as_of)
        step_out = {"step": s["step"], "type": s["type"], "date": s["date"], "msg": s.get("msg")}
        reached = {x["msg"] for x in run["steps"] if x["type"] == "message" and x["step"] <= s["step"]}
        missed = {m["fact"]: m for m in (misses or {}).get("misses", []) if m.get("fact") and m.get("msg") in reached}
        for phase, approved in (("before", s["step"] - 1), ("after", s["step"])):
            sts = engine.stages(d, approved)
            step_out[phase] = {
                "tracker": [{"n": x["n"], "status": x["status"], "line": engine.stage_line(x, d)} for x in sts],
                "progress": sum(1 for x in sts if x["status"] == "done"),
                "stage_views": [stage_view(x, d, client, approved, day0, msgs_by_id, c, missed) for x in sts],
            }
        if s["type"] == "message":
            m = msgs_by_id[s["msg"]]
            rows_b, cases = message_rows(c, d, m, client, s["step"] - 1, day0, msgs_by_id, s["step"])
            rows_a, _ = message_rows(c, d, m, client, s["step"], day0, msgs_by_id, s["step"])
            open_asks = open_after_reply(c, m, d)
            closing = next((x["fid"] for x in d.values() if x["fid"] in ("audit.call_held", "bor.signed_letter")
                            and any(src["msg"] == m["id"] for src in x["src"])), None)
            open_rows = [{"kind": "fact", "fid": a["fid"], "label": a["label"], "value": a["value"], "status": "open",
                          "lines": [], "chip": False} for a in open_asks]
            prob = problem_line(cases, rows_b, closing, [FACTS[a["fid"]]["phrase"] for a in open_asks],
                                W["kind_lower"].get(m["kind"], "message"))
            step_out["source"] = source_of(m, c, day0)
            step_out["panel"] = W["panel"]
            step_out["problem"] = prob
            miss_rows = miss_rows_for(m["id"], misses, rows_b, d)
            step_out["before"]["rows"] = order_rows(rows_b, open_rows) + miss_rows
            step_out["after"]["rows"] = order_rows(rows_a, open_rows) + miss_rows
            step_out["feeds"] = sorted({x["stage"] for x in d.values() if any(src["msg"] == m["id"] for src in x["src"])})
        else:
            fu = next(f for f in c.requests if f["id"] == s["followup"])
            step_out["source"] = followup_source(fu, client)
            step_out["panel"] = W["panel_followup"]
            n = len(fu.get("ask_lines") or [])
            k = len(fu.get("promised") or [])
            name = followup.join(p.split()[0] for p in fu.get("people") or [client["contact"]])
            if n:
                step_out["problem"] = [W["followup_problem"]["one" if n == 1 else "many"].format(name=name, n=n)]
            else:
                step_out["problem"] = [W["followup_problem"]["none_one" if k == 1 else "none_many"].format(name=name, k=k)]
            promised = {p_["group"] for p_ in fu.get("promised") or []}
            rows = [followup_row(a, d, a["group"] in promised and a["kind"] == "ask") for a in fu["asks"]]
            # each question this follow-up answers is shown in the client's words, with who asked it (readability pass)
            prev = max([f["step"] for f in c.requests if f["step"] < fu["step"]] or [0])
            new_qs = [q for q in c.questions if prev < q["step"] < fu["step"]]
            fu_people = fu.get("people") or [client["contact"]]

            def q_row(q, to, label, status, fallback):
                who = followup.asker_of(q, client, fu_people) if q else None
                return {"kind": "question", "to": to, "label": label,
                        "value": (q.get("route") or q["quote"]) if q else fallback,
                        "note": W["row"]["asked_by"].format(name=who.split()[0]) if who else "",
                        "status": status, "muted": True, "lines": []}
            if fu.get("broker_askers") or fu["broker_line"]:
                bq = [q for q in new_qs if q["to"] == "broker"]
                rows += [q_row(q, "broker", W["broker_mark"], "broker", None) for q in bq] or \
                    [q_row(None, "broker", W["broker_mark"], "broker", W["row"]["passed_on"])]
            if fu.get("setup_askers"):
                sq = [q for q in new_qs if q["to"] == "specialist"]
                rows += [q_row(q, "specialist", W["specialist_mark"], "open", None) for q in sq] or \
                    [q_row(None, "specialist", W["specialist_mark"], "open", W["row"]["for_you"])]
            step_out["before"]["rows"] = rows
            step_out["after"]["rows"] = rows
            step_out["feeds"] = sorted({FACTS[a["facts"][0]]["stage"] for a in fu["asks"]})
        out_steps.append(step_out)
    return {"note": "Sample data. Every company, person, number and message here is made up.",
            "client": {"name": client["company"], "kickoff": kickoff_line(client)},
            "stages": [{"n": s["n"], "name": s["name"], "tag": s["tag"]} for s in CFG["stages"]],
            "messages": message_list, "steps": out_steps, "standin": run.get("standin", False),
            "words": {"progress": W["progress"]}}


def key_display(fid, v):
    """A keyed value shown plainly beside a miss (dates, group numbers, counts)."""
    t = FACTS.get(fid, {}).get("type")
    if t == "date":
        d = dt.date.fromisoformat(str(v))
        return f"{MON[d.month - 1]} {d.day}, {d.year}"
    if t == "group":
        line, number = str(v).split(":", 1)
        return W["row"]["group_masked"].format(line=cap(line), last4=number[-4:])
    if t == "enum" or t == "event":
        return cap(str(v))
    return str(v)


def miss_value(m):
    if m["fact"] == "audit.w2_count" and m.get("sure") is False:
        return W["row"]["about"].format(value=m["key"])
    return key_display(m["fact"], m["key"])


def miss_rows_for(mid, misses, rows, d=None):
    """Rows for what the scorer says the read missed or got wrong in this message (demo only, after the scored read).
    A fact the record already holds with the keyed value (the client only said it again) is not shown as missed."""
    if not misses:
        return []
    out = []
    shown = {r.get("fid") for r in rows}
    d = d or {}
    for w in misses.get("wrongs", []):
        if w.get("msg") == mid and str(w.get("key")).lower() != str(w.get("read")).lower():
            for r in rows:
                if r.get("fid") == w["fact"]:
                    r["note"] = W["row"]["wrong"].format(value=key_display(w["fact"], w["key"]))
    for m in misses.get("misses", []):
        if m.get("msg") != mid:
            continue
        if m.get("question"):
            out.append({"kind": "question", "to": "broker", "label": W["broker_mark"], "value": m["question"],
                        "status": "muted", "muted": True, "note": W["row"]["missed"], "lines": []})
        elif m.get("fact") in FACTS and m["fact"] not in shown:
            held = d.get(m["fact"])
            if held and held["status"] == "in" and str(held["value"]).lower().startswith(str(m["key"]).lower()):
                continue
            value = miss_value(m)
            out.append({"kind": "fact", "fid": m["fact"], "label": FACTS[m["fact"]]["label"],
                        "value": value, "status": "muted", "note": W["row"]["missed"],
                        "lines": [], "chip": False, "muted": True})
    return out


def kickoff_line(client):
    d = dt.date.fromisoformat(client["day0"])
    return W["kickoff"].format(day=DAYS[d.weekday()].capitalize(), date=f"{MON[d.month - 1]} {d.day}")


def order_rows(rows, open_rows):
    q = [r for r in rows if r["kind"] == "question"]
    people = [r for r in rows if r["kind"] == "fact" and r["status"] == "open"]
    found = [r for r in rows if r["kind"] == "fact" and r["status"] != "open"]
    return q + people + open_rows + found


def open_after_reply(c, m, d):
    """A client reply that answers a follow-up: the asks of that follow-up it leaves open (case 5)."""
    if m["role"] != "client" or not c.requests:
        return []
    fu = [f for f in c.requests if f["date"] < m["date"]]
    if not fu or m["kind"] not in ("reply",):
        return []
    last = fu[-1]
    out = []
    for a in last["asks"]:
        if a["kind"] != "ask":
            continue
        fid = a["facts"][0] if a["group"] != "signer" else ("bor.signer_title" if a.get("have_name") else "bor.signer_name")
        x = d.get(fid if a["group"] != "signer" else "bor.signer_title")
        still = False
        if a["group"] == "work_emails":
            still = d["setup.work_emails"]["status"] == "blank"
            value = W["row"]["blank"].format(names=", ".join(d["setup.work_emails"].get("names", [])))
        elif a["group"] == "signer":
            nm, tt = d["bor.signer_name"], d["bor.signer_title"]
            still = nm["status"] == "missing" or tt["status"] == "missing"
            value = W["row"]["title_missing"] if nm["status"] != "missing" else W["row"]["signer_missing"]
            fid = "bor.signer_title" if nm["status"] != "missing" else "bor.signer_name"
        elif a["group"] == "employee_list":
            still = d["audit.employee_list"]["status"] != "in"
            value = W["row"]["not_given"]
        elif a["group"] == "group_numbers":
            still = a["line"] in d["bor.group_numbers"].get("missing_lines", [])
            value = W["row"]["not_given"]
        else:
            still = x is not None and x["status"] == "missing"
            value = W["row"]["not_given"]
        if still and not any(src["msg"] == m["id"] for src in (x or {}).get("src", [])):
            out.append({"fid": fid, "label": FACTS[fid]["label"], "value": value})
    return out


def followup_row(a, d, promised=False):
    fid = a["facts"][0]
    label = FACTS[fid]["label"] if a["group"] != "employee_list" else FACTS["audit.employee_list"]["label"]
    if a["kind"] == "two":
        value = W["row"]["two"]
    elif a["kind"] == "confirm":
        x = d[fid]
        value = W["row"]["confirm"].format(value=display({**x, "status": "in"}, None, None, d))
    elif a["group"] == "work_emails":
        value = W["row"]["blank"].format(names=", ".join(a["names"]))
    elif a["group"] == "signer":
        value = W["row"]["title_missing"] if a.get("have_name") else W["row"]["signer_missing"]
        label = FACTS["bor.signer_title" if a.get("have_name") else "bor.signer_name"]["label"]
    elif a["group"] == "group_numbers":
        value = W["row"]["not_given"]
        label = W["row"]["group_label"].format(line=cap(a["line"]))
    else:
        value = W["row"]["not_given"]
    if promised:
        value = W["row"]["promised"]
    return {"kind": "fact", "fid": fid, "label": label, "value": value, "status": "open", "lines": [], "chip": False}


def source_of(m, c, day0):
    d = dt.datetime.fromisoformat(m["date"])
    channel = "email" if m["channel"] == "esign" else m["channel"].replace("_", " ")
    head = f"{channel.upper()} · {DAYS[d.weekday()]} {MON[d.month - 1].upper()} {d.day}, " \
           f"{d.strftime('%I:%M %p').lstrip('0')}"
    if m["kind"] == "call_notes":
        people = []
        for x in c.data["messages"]:
            if x["role"] == "client" and x["date"] < m["date"] and x["from_name"] not in people:
                people.append(x["from_name"])
        sub = W["call_with"].format(names=" and ".join(people[:3])) if people else W["kinds"]["call_notes"]
    elif m["role"] == "service":
        sub = "to you"
    else:
        sub = "to you" + (" · cc " + ", ".join(m["cc"]) if m["cc"] else "")
    tints = {}
    for x in c.facts.values():
        for s in x["src"]:
            if s["msg"] == m["id"]:
                for ln in range(s["line"], (s.get("line_end") or s["line"]) + 1):
                    tints[ln] = "fact"
    for r in c.rows.values():
        for s in r["src"]:
            if s["msg"] == m["id"]:
                blank = r.get("type") == "w2" and not r.get("email") and s is r["src"][0]
                tints[s["line"]] = "blank" if blank else tints.get(s["line"], "lrow")
    for q in c.questions:
        if q["msg"] == m["id"]:
            for ln in range(q["line"], (q.get("line_end") or q["line"]) + 1):
                tints[ln] = "question"
    lines = [{"text": t, "tint": tints.get(i), "muted": t.lstrip().startswith(">")} for i, t in enumerate(m["lines"], 1)]
    return {"head": head, "from": m["from_name"] if m["role"] != "service" else m["from_name"], "sub": sub,
            "subject": m["subject"], "lines": lines, "attachments": m.get("attachments", [])}


def followup_source(fu, client):
    people = fu.get("people") or [client["contact"]]
    head = "DRAFT · TO " + people[0].split()[0].upper()
    if len(people) > 1:
        head += " · CC " + ", ".join(p.split()[0].upper() for p in people[1:])
    lines = []
    for i, t in enumerate(fu["text"]):
        lines.append({"text": t, "tint": "ask" if i in fu.get("ask_lines", []) else None, "muted": False})
    return {"head": head, "from": client["specialist"], "sub": W["specialist_title"], "subject": "Re: " + client["messages"][0]["subject"],
            "lines": lines, "attachments": []}


def stage_view(st, d, client, approved, day0, msgs_by_id, c=None, missed=None):
    """One stage's facts, each with where it came from. A fact the client gave but the AI missed is shown as missed,
    from the answer key, never as "not given yet"."""
    missed = missed or {}
    facts = [d[fid] for fid in engine.STAGE_FACTS[st["n"]]]
    missing = [x for x in facts if x["status"] != "in"]
    found = [x for x in facts if x["status"] == "in"]
    rows = []
    for x in missing + found:
        src = x["src"][-1] if x["src"] else None
        under = ""
        if src:
            under = src_label(client, src, msgs_by_id, day0)
            if x.get("counted"):
                under = W["row"]["counted"] + " · " + under.split(" · ")[-1]
        value = display(x, client, None, d)
        if x["status"] == "missing" and x["fid"] in missed:
            m = missed[x["fid"]]
            rows.append({"fid": x["fid"], "label": x["label"], "value": miss_value(m), "under": "", "note": W["row"]["missed"],
                         "status": "muted", "muted": True, "msg": None, "lines": []})
            continue
        rows.append({"fid": x["fid"], "label": x["label"], "value": value, "under": under,
                     "status": row_status(x, approved), "msg": src["msg"] if src else None,
                     "lines": fact_lines(x, c, src["msg"], d, msgs_by_id) if (src and c) else []})
    closing = d[engine.CLOSING[st["n"]]]
    if closing["status"] == "in" or closing.get("raw_state") == "other_signer":
        src = closing["src"][-1]
        rows.append({"fid": closing["fid"], "label": closing["label"], "value": display(closing, client, None, d),
                     "under": src_label(client, src, msgs_by_id, day0), "status": row_status(closing, approved),
                     "msg": src["msg"], "lines": fact_lines(closing, c, src["msg"], d, msgs_by_id) if c else [src["line"]],
                     "closing": True})
    else:
        rows.append({"fid": closing["fid"], "label": closing["label"], "value": W["closing_pending"][closing["fid"]],
                     "under": "", "status": "pending", "msg": None, "lines": [], "closing": True})
    return {"n": st["n"], "line": engine.stage_line(st, d), "rows": rows}
