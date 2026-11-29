"""The engine: one client's messages in, the record, the stages, the follow-ups and every step's view out.
Sample data build. The AI reader is passed in; everything here is code.

    run(client, reader) -> run dict (steps, follow-ups, final record, what was refused)
"""
import copy
import datetime as dt
import json
import pathlib

import followup
import read
from settle import Client, FACTS

HERE = pathlib.Path(__file__).resolve().parent
CFG = json.loads((HERE / "facts.json").read_text())
W = json.loads((HERE / "wording.json").read_text())
STAGES = CFG["stages"]
STAGE_FACTS = {
    1: ["audit.w2_count", "audit.employee_list", "audit.carrier", "audit.renewal_date", "audit.renewal_notice", "audit.census"],
    2: ["bor.legal_name", "bor.group_numbers", "bor.current_broker", "bor.signer_name", "bor.signer_title"],
    3: ["setup.work_emails", "setup.start_dates", "setup.waiting_period"],
    4: ["payroll.tool", "payroll.admin_name", "payroll.admin_email", "payroll.schedule", "payroll.section125", "payroll.work_states"],
}
CLOSING = {s["n"]: s["closing"] for s in STAGES}
KIND_NAME = W["kinds"]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def fmt_date(iso, year=True):
    d = dt.date.fromisoformat(iso)
    return f"{MON[d.month - 1]} {d.day}, {d.year}" if year else f"{MON[d.month - 1]} {d.day}"


def cap(s):
    return s[:1].upper() + s[1:] if s else s


# derived facts ------------------------------------------------------------------------------------------
def derive(c, as_of):
    """Every client fact and closing event as the record stands: status, the value to show, its lines."""
    out = {}
    f = c.facts

    def entry(fid, status, value=None, was=None, src=None, step=0, **extra):
        out[fid] = {"fid": fid, "label": FACTS[fid]["label"], "stage": FACTS[fid]["stage"], "status": status,
                    "value": value, "was": was, "src": src or [], "step": step, **extra}

    def plain(fid):
        e = f.get(fid)
        if not e:
            return entry(fid, "missing")
        status = {"in": "in", "confirm": "confirm", "two": "two", "held": "held", "other_signer": "two"}[e["state"]]
        mdate = next((m["date"][:10] for m in c.data["messages"] if m["id"] == e["src"][-1]["msg"]), None)
        entry(fid, status, e["value"], e["was"], e["src"], e["step"], alt=e.get("alt"), raw_state=e["state"],
              date=mdate, bare_month=any(s.get("bare") for s in e["src"][-1:]))

    rows = [r for r in c.rows.values()]
    list_on = c.list_msg is not None
    # S8: a row whose type is unclear, or list lines the AI returned no row for, leave the count to confirm
    list_unsure = list_on and (any(r.get("type") == "unclear" for r in rows) or getattr(c, "list_short", 0) > 0)
    w2 = [r for r in rows if r.get("type") == "w2"]
    current = [r for r in w2 if (not r.get("start_date") and not r.get("upcoming_no_date"))
               or (r.get("start_date") and r["start_date"] <= as_of)]
    upcoming = [r for r in w2 if r not in current]
    row_src = sorted({(s["msg"], s["line"]) for r in rows for s in r["src"]})
    row_step = max([r["step"] for r in rows], default=0)
    list_srcs = [{"msg": m, "line": l} for m, l in row_src]

    # W-2 count (S8)
    stated = f.get("audit.w2_count")
    if list_on and list_unsure:
        entry("audit.w2_count", "confirm", len(current), src=(stated["src"] if stated else []) + list_srcs[:1],
              step=max(stated["step"] if stated else 0, row_step), counted=True, list_unsure=True)
    elif list_on:
        n = len(current)
        if stated and stated["state"] in ("in", "confirm") and stated["value"] != n and stated["state"] == "in":
            entry("audit.w2_count", "two", stated["value"], src=stated["src"] + list_srcs[:1], step=max(stated["step"], row_step),
                  alt=n, counted=True)
        else:
            was = None
            if stated and stated["state"] == "confirm":
                was = {"count_hedged": stated["value"]}
            entry("audit.w2_count", "in", n, was, (stated["src"] if stated else []) + list_srcs[:1],
                  max(stated["step"] if stated else 0, row_step), counted=True, upcoming=len(upcoming),
                  upcoming_date=min([r["start_date"] for r in upcoming if r.get("start_date")], default=None))
    else:
        plain("audit.w2_count")
    entry("audit.employee_list", "in" if list_on else "missing", len(rows) if list_on else None, src=list_srcs[:1],
          step=row_step, w2=len(w2), contractors=sum(1 for r in rows if r.get("type") == "contractor"))
    for fid in ("audit.carrier", "audit.renewal_date", "audit.renewal_notice", "audit.census", "audit.call_held",
                "bor.legal_name", "bor.current_broker", "bor.signer_name", "bor.signer_title", "bor.signed_letter",
                "setup.waiting_period", "payroll.tool", "payroll.admin_name", "payroll.admin_email", "payroll.schedule",
                "payroll.section125"):
        plain(fid)
    # group numbers (S15)
    lines = {k.split(":")[1]: e for k, e in f.items() if k.startswith("bor.group_numbers:")}
    needed = ["medical"] + [ln for ln in ("dental", "vision") if ln in lines]
    missing_lines = [ln for ln in needed if ln not in lines or lines[ln]["state"] != "in"]
    two_lines = [ln for ln in needed if ln in lines and lines[ln]["state"] == "two"]
    gsrc = [s for e in lines.values() for s in e["src"]]
    entry("bor.group_numbers", "two" if two_lines else ("in" if not missing_lines else ("missing" if not lines else "partial")),
          {ln: lines[ln]["value"].split(":")[1] for ln in lines}, src=gsrc,
          step=max([e["step"] for e in lines.values()], default=0), missing_lines=[l for l in missing_lines if l not in two_lines],
          lines=[ln for ln in ("medical", "dental", "vision") if ln in lines])
    # work emails and start dates (from the list)
    if list_on:
        blank = [r["name"] for r in w2 if not r.get("email")]
        entry("setup.work_emails", "in" if not blank else "blank", (len(w2) - len(blank), len(w2)), src=list_srcs[:1],
              step=row_step, names=blank)
        nodate = [r["name"] for r in w2 if r.get("upcoming_no_date")]
        entry("setup.start_dates", "in" if not nodate else "blank",
              sorted({r["start_date"] for r in upcoming}) or None, src=list_srcs[:1], step=row_step, names=nodate)
    else:
        entry("setup.work_emails", "missing")
        entry("setup.start_dates", "missing")
    # work states (S9)
    prose = {k.split(":")[1]: e for k, e in f.items() if k.startswith("payroll.work_states:")}
    if list_on:
        cnt = {}
        for r in w2:
            if r.get("state"):
                cnt[r["state"]] = cnt.get(r["state"], 0) + 1
        states = sorted(cnt, key=lambda s: (-cnt[s], s))
        was_states = sorted({r["was"]["state"] for r in w2 if r["was"].get("state")})
        stated_set = {k for k, e in prose.items() if c.list_step is None or e["src"][0]["step"] < c.list_step}
        # S9 as planned: a list whose states differ from the states named before it is two answers, unless a later
        # message corrects it (a work state given as a correction after the list, or a row the client says moved)
        corrected = c.list_step is not None and (
            any(s.get("kind") == "correction" and s["step"] > c.list_step for e in prose.values() for s in e["src"])
            or any(r["was"].get("state") for r in w2))
        conflict = (bool(stated_set) and c.list_states is not None and stated_set != c.list_states and not corrected)
        moved = [s for s in was_states if s not in states]
        st_src = list_srcs[:1] + [{"msg": s["msg"], "line": s["line"]} for r in w2 if r["was"].get("state") for s in r["src"][-1:]]
        entry("payroll.work_states", "two" if conflict else "in", states, moved or None, st_src,
              max(row_step, max([e["step"] for e in prose.values()], default=0)),
              alt=sorted(stated_set) if conflict else None,
              counts={s: sum(1 for r in w2 if r.get("state") == s) for s in states})
    elif prose:
        entry("payroll.work_states", "prose", sorted(prose, key=lambda k: (prose[k]["src"][0]["step"], prose[k]["src"][0]["line"], k != "CA")),
              src=[s for e in prose.values() for s in e["src"]],
              step=max(e["step"] for e in prose.values()))
    else:
        entry("payroll.work_states", "missing")
    for fid in ("setup.carriers_confirm", "payroll.connected"):
        entry(fid, "missing")
    return out


# stages -----------------------------------------------------------------------------------------------
def stages(d, approved_through):
    out = []
    for s in STAGES:
        n = s["n"]
        facts = [d[fid] for fid in STAGE_FACTS[n]]
        closing = d[CLOSING[n]]
        n_in = sum(1 for x in facts if x["status"] == "in")
        arrived = any(x["status"] != "missing" for x in facts) or closing["status"] != "missing"
        all_in = n_in == len(facts)
        approved = all(x["step"] <= approved_through for x in facts) and closing["step"] <= approved_through
        done = all_in and closing["status"] == "in" and approved
        status = "done" if done else ("open" if arrived else "not_started")
        ready = all_in and closing["status"] == "in" and not approved
        owed = [x for x in facts if x["status"] in ("missing", "confirm", "blank", "partial")
                or (x["status"] == "prose")]
        held = [x for x in facts if x["status"] == "held"]
        two = [x for x in facts if x["status"] == "two"]
        out.append({"n": n, "name": s["name"], "tag": s["tag"], "status": status, "n_in": n_in, "m": len(facts),
                    "owed": [x["fid"] for x in owed], "held": [x["fid"] for x in held], "two": [x["fid"] for x in two],
                    "closing": closing["status"], "closing_step": closing["step"], "ready": ready})
    return out


def stage_line(st, d):
    m, n = st["m"], st["n_in"]
    phrase = lambda fid: FACTS[fid]["phrase"]
    if st["status"] == "done":
        e = d[CLOSING[st["n"]]]
        date = fmt_date(e["date"], False) if e.get("date") else ""
        return W["stage_line"][f"done_{st['n']}"].format(n=n, m=m, date=date)
    if st["status"] == "not_started":
        return W["stage_line"]["nothing"].format(m=m)
    if st.get("ready"):
        return W["stage_line"][f"ready_{st['n']}"].format(n=n, m=m)
    if st["owed"]:
        if st["owed"] == ["setup.work_emails"] and len(d["setup.work_emails"].get("names") or []) == 1:
            return W["stage_line"]["client_one_email"].format(n=n, m=m)
        if len(st["owed"]) == 1:
            return W["stage_line"]["client_one"].format(n=n, m=m, phrase=phrase(st["owed"][0]))
        return W["stage_line"]["client_many"].format(n=n, m=m, k=len(st["owed"]))
    if st.get("two"):
        return W["stage_line"]["two"].format(n=n, m=m, phrase=phrase(st["two"][0]))
    if st["held"]:
        return W["stage_line"]["held"].format(n=n, m=m, phrase=phrase(st["held"][0]))
    return W["stage_line"][f"next_{st['n']}"].format(n=n, m=m)


# asks ------------------------------------------------------------------------------------------------
def asks(d, c):
    """What the client still owes, in facts.json's ask order (LABELING.md, 'Requests')."""
    out = []
    list_on = d["audit.employee_list"]["status"] == "in"

    def add(group, kind, facts, **kw):
        out.append({"group": group, "kind": kind, "facts": facts, **kw})

    for group in CFG["ask_order"]:
        if group == "employee_list":
            if not list_on:
                add(group, "ask", ["audit.employee_list", "payroll.work_states", "setup.work_emails", "setup.start_dates"])
        elif group == "w2_count":
            x = d["audit.w2_count"]
            if x["status"] == "missing" and not list_on:
                add(group, "ask", ["audit.w2_count"])
            elif x["status"] == "confirm":
                add(group, "confirm", ["audit.w2_count"], value=x["value"])
            elif x["status"] == "two":
                add(group, "two", ["audit.w2_count"], a=x["value"], b=x.get("alt"))
        elif group == "group_numbers":
            x = d["bor.group_numbers"]
            for ln in x.get("missing_lines", ["medical"]) if x["status"] != "missing" else ["medical"]:
                add(group, "ask", ["bor.group_numbers"], line=ln)
        elif group == "signer":
            nm, tt = d["bor.signer_name"], d["bor.signer_title"]
            if nm["status"] == "two":
                add(group, "two", ["bor.signer_name"], a=nm["value"], b=nm.get("alt"))
                if tt["status"] in ("missing", "confirm"):
                    # the signer is one ask for name and title together while either is missing (LABELING.md)
                    add(group, "ask", ["bor.signer_name", "bor.signer_title"], have_name=False, title_only=True)
            elif nm["status"] == "missing" or tt["status"] == "missing":
                add(group, "ask", ["bor.signer_name", "bor.signer_title"],
                    have_name=nm["status"] != "missing")
            elif nm["status"] == "confirm":
                add(group, "confirm", ["bor.signer_name"], value=nm["value"])
            elif tt["status"] == "two":
                add(group, "two", ["bor.signer_title"], a=tt["value"], b=tt.get("alt"))
            elif tt["status"] == "confirm":
                # a title given unsure has no confirm line, so it is asked again
                add(group, "ask", ["bor.signer_name", "bor.signer_title"], have_name=True)
        elif group == "work_emails":
            x = d["setup.work_emails"]
            if list_on and x["status"] == "blank":
                add(group, "ask", ["setup.work_emails"], names=x["names"])
        elif group == "start_dates":
            x = d["setup.start_dates"]
            if list_on and x["status"] == "blank":
                add(group, "ask", ["setup.start_dates"], names=x["names"])
        elif group == "admin_email":
            if d["payroll.admin_name"]["status"] in ("in", "confirm") and d["payroll.admin_email"]["status"] in ("missing", "confirm"):
                # a payroll email given unsure has no confirm line, so it is asked again
                add(group, "ask", ["payroll.admin_email"], name=d["payroll.admin_name"]["value"])
            elif d["payroll.admin_email"]["status"] == "two":
                x = d["payroll.admin_email"]
                add(group, "two", ["payroll.admin_email"], a=x["value"], b=x.get("alt"))
        else:
            fid = next(k for k, v in FACTS.items() if v.get("ask_group") == group)
            x = d[fid]
            if fid == "payroll.section125" and x["status"] == "held":
                continue
            if x["status"] == "missing":
                add(group, "ask", [fid])
            elif x["status"] == "confirm":
                if FACTS[fid].get("confirm"):
                    add(group, "confirm", [fid], value=x["value"])
                else:
                    add(group, "ask", [fid])
            elif x["status"] == "two":
                add(group, "two", [fid], a=x["value"], b=x.get("alt"))
    if d["payroll.work_states"]["status"] == "two":
        x = d["payroll.work_states"]
        add("work_states", "two", ["payroll.work_states"], a=", ".join(x["value"]), b=", ".join(x.get("alt") or []))
    return out


# the run ---------------------------------------------------------------------------------------------
def record_view(c, as_of):
    d = derive(c, as_of)
    view = []
    for fid, x in d.items():
        if x["status"] in ("in", "confirm", "two", "held", "prose") and x["src"]:
            v = x["value"]
            if isinstance(v, (list, dict, tuple)):
                v = json.dumps(v)
            view.append({"fact": fid, "value": v, "confirm": x["status"] != "in", "from": x["src"][-1]["msg"]})
    return view


def open_requests(c):
    """The engine's own follow-up asks the client has not yet answered (M1: never the key's)."""
    answered = {a["request"] for a in c.answers if a["status"] == "answered"}
    out = []
    for fu in c.requests:
        for a in fu["asks"]:
            if a["id"] not in answered and not a.get("closed"):
                label = FACTS[a["facts"][0]]["label"] if a["group"] != "employee_list" else "Team list"
                out.append({"id": a["id"], "fact": a["facts"][0], "label": label,
                            "value": a.get("value") if a["kind"] == "confirm" else None})
    return out


def close_filled(c, d):
    for fu in c.requests:
        for a in fu["asks"]:
            if a.get("closed"):
                continue
            st = [d[f]["status"] for f in a["facts"] if f in d]
            if a["kind"] == "ask" and a["group"] == "employee_list":
                a["closed"] = d["audit.employee_list"]["status"] == "in"
            elif a["kind"] == "ask" and a["group"] == "group_numbers":
                a["closed"] = a.get("line") not in d["bor.group_numbers"].get("missing_lines", [])
            elif a["kind"] in ("ask", "confirm", "two"):
                a["closed"] = bool(st) and st[0] in ("in", "held")


def run(client, reader):
    """Read every message in order, settle it, and write a follow-up at the end of each day the client wrote."""
    c = Client(client)
    msgs = client["messages"]
    steps = []
    raw = {}
    for i, m in enumerate(msgs):
        step = len(steps) + 1
        day = m["date"][:10]
        try:
            reply = reader(m, record_view(c, day), open_requests(c))
            raw[m["id"]] = reply
            checked = read.check_reply(reply, m, open_requests(c)) if reply is not None else None
        except read.Broken as exc:
            raw[m["id"]] = {"broken": str(exc)}
            checked = None
        c.settle(m, checked, step)
        d = derive(c, day)
        close_filled(c, d)
        steps.append({"step": step, "type": "message", "msg": m["id"], "date": m["date"], "kind": m["kind"],
                      "checked": checked, "snapshot": snapshot(c)})
        last_of_day = i == len(msgs) - 1 or msgs[i + 1]["date"][:10] != day
        client_wrote = any(x["role"] == "client" and x["date"][:10] == day for x in msgs)
        if last_of_day and client_wrote:
            todo = asks(d, c)
            if todo:
                fu_n = len(c.requests) + 1
                for j, a in enumerate(todo, 1):
                    a["id"] = f"F{fu_n}.{j}"
                since = [s for s in steps if s["type"] == "message" and
                         (not c.requests or s["step"] > c.requests[-1]["step"])]
                broker_due = sum(1 for q in c.questions if q["to"] == "broker"
                                 and q["step"] > (c.requests[-1]["step"] if c.requests else 0))
                text, ask_idx, people, info = followup.build(client, c, d, todo, since, broker_due, upto=m["date"])
                when = max(dt.datetime.fromisoformat(m["date"]) + dt.timedelta(minutes=10),
                           dt.datetime.fromisoformat(day + "T17:30"))
                fu = {"id": f"F{fu_n}", "step": len(steps) + 1, "date": when.isoformat(timespec="minutes"),
                      "asks": todo, "broker_line": broker_due, "text": text, "ask_lines": ask_idx, "people": people, **info}
                c.requests.append(fu)
                steps.append({"step": fu["step"], "type": "followup", "followup": fu["id"], "date": fu["date"],
                              "kind": "followup", "snapshot": snapshot(c)})
    return {"client": client["client"], "steps": steps, "raw": raw, "record": c, "final": derive(c, msgs[-1]["date"][:10])}


def snapshot(c):
    return copy.deepcopy({"facts": c.facts, "rows": c.rows, "questions": c.questions, "requests": c.requests,
                          "answers": c.answers, "notread": c.notread, "list_states": c.list_states,
                          "pending_rows": c.pending_rows, "list_step": c.list_step, "list_msg": c.list_msg,
                          "list_short": c.list_short})


def restore(client, snap):
    c = Client(client)
    for k, v in snap.items():
        setattr(c, k, copy.deepcopy(v))
    return c
