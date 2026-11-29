"""Plans the sample clients before any message is written. Sample data only.

    python3 sample/plan_slots.py --seed 20261125 --set practice --out sample/slots/practice

Each client gets a slot sheet: its team band and size, states, payroll tool, lines of coverage,
Day 0 and renewal date, which messages arrive and in what order, and which deliberate cases it
carries. A writer turns one sheet into one client's messages and key. The scored set is planned
with its own seed by the data helper, outside this folder, until the lock.
"""
import argparse
import datetime as dt
import json
import pathlib
import random

BANDS = {"1 to 4": (2, 4), "5 to 10": (5, 10), "11 to 25": (11, 25), "26 or more": (26, 50)}
PLAN = {
    # counts for the slot-planned clients of each set (practice scaled from 22 to 10)
    "practice": {"bands": {"1 to 4": 2, "5 to 10": 3, "11 to 25": 3, "26 or more": 2},
                 "notice": 8, "team_list": 9, "call_notes": 7, "audit_held": 5, "replies_clients": 8, "replies": 11,
                 "chat_q": 4, "signed": 4, "wrong_signer": 0, "missing": 15, "unsure": 4, "two_answers": 4,
                 "corrected": 4, "advice": 6, "setup_q": 6, "partial": 4, "elsewhere": 3, "dental_vision": 5,
                 "s125_not_sure": 1, "clean": 2, "forwarded_kickoff": 2,
                 "decoys": {"notice_date": 3, "broker_contact": 2, "quoted_old": 2, "hypothetical": 2,
                            "odd_number": 0, "call_booked": 2}},
    "scored": {"bands": {"1 to 4": 4, "5 to 10": 7, "11 to 25": 7, "26 or more": 4},
               "notice": 18, "team_list": 19, "call_notes": 16, "audit_held": 12, "replies_clients": 18, "replies": 24,
               "chat_q": 9, "signed": 8, "wrong_signer": 1, "missing": 32, "unsure": 8, "two_answers": 8,
               "corrected": 8, "advice": 14, "setup_q": 14, "partial": 8, "elsewhere": 6, "dental_vision": 10,
               "s125_not_sure": 3, "clean": 4, "forwarded_kickoff": 5,
               "decoys": {"notice_date": 6, "broker_contact": 5, "quoted_old": 5, "hypothetical": 4,
                          "odd_number": 4, "call_booked": 4}},
}
PAYROLL = ["Gusto", "Rippling", "Deel", "ADP"]
OUT_STATES = ["WA", "OR", "AZ", "CO", "NV", "IL", "MA", "GA", "NC", "UT", "MN", "VA"]
MISSABLE = ["audit.census", "setup.waiting_period", "payroll.section125", "payroll.admin_email", "payroll.schedule",
            "bor.signer_title", "bor.current_broker", "setup.work_emails", "setup.start_dates", "bor.legal_name"]
UNSURE_OK = ["audit.w2_count", "audit.renewal_date", "audit.carrier", "setup.waiting_period", "bor.legal_name"]
TWO_OK = ["audit.w2_count", "payroll.admin_name", "payroll.schedule", "bor.signer_name", "audit.carrier", "payroll.work_states"]
CORRECT_OK = ["audit.w2_count", "payroll.work_states", "payroll.schedule", "bor.signer_name", "payroll.admin_name",
              "audit.renewal_date"]
FORMATS = ["3/1/27", "03/01/2027", "March 1st", "1 Mar 2027", "2027-03-01", "Mar 1", "first of March", "next Friday",
           "the 1st"]
HOLIDAY = dt.date(2026, 11, 26)


def weekday_between(rng, start, end):
    while True:
        d = start + dt.timedelta(days=rng.randrange((end - start).days + 1))
        if d.weekday() < 5 and d != HOLIDAY:
            return d


def first_of_month_after(d, lo, hi, rng):
    options = []
    y, m = d.year, d.month
    for _ in range(8):
        m += 1
        if m > 12:
            y, m = y + 1, 1
        cand = dt.date(y, m, 1)
        if lo <= (cand - d).days <= hi:
            options.append(cand)
    return rng.choice(options)


def spread(rng, ids, n, eligible=None, per_client_max=99, counts=None):
    """Give n cases to clients chosen at random among `eligible`, at most per_client_max each."""
    eligible = list(eligible if eligible is not None else ids)
    counts = counts if counts is not None else {}
    out = []
    tries = 0
    while len(out) < n and tries < 10000:
        tries += 1
        c = rng.choice(eligible)
        if counts.get(c, 0) >= per_client_max:
            continue
        counts[c] = counts.get(c, 0) + 1
        out.append(c)
    return out


def plan(seed, which):
    rng = random.Random(seed)
    p = PLAN[which]
    prefix = "P" if which == "practice" else "S"
    clients = []
    for band, k in p["bands"].items():
        for _ in range(k):
            clients.append({"band": band})
    rng.shuffle(clients)
    ids = []
    for i, c in enumerate(clients, 1):
        cid = f"{prefix}{i:02d}"
        ids.append(cid)
        lo, hi = BANDS[c["band"]]
        w2 = rng.randint(lo, hi)
        n_out = 0 if w2 < 5 else rng.choice([0, 1, 1, 2])
        out_states = rng.sample(OUT_STATES, n_out)
        day0 = weekday_between(rng, dt.date(2026, 9, 8), dt.date(2026, 11, 6))
        c.update({
            "client": cid, "set": which, "w2_current": w2, "upcoming_hires": rng.choice([0, 0, 1, 2]) if w2 >= 5 else 0,
            "contractors": rng.choice([0, 0, 1, 2]), "states": ["CA"] + out_states,
            "payroll_tool": rng.choice(PAYROLL), "lines": ["medical"], "day0": day0.isoformat(),
            "renewal_date": first_of_month_after(day0, 60, 180, rng).isoformat(),
            "messages": ["kickoff"], "cases": [], "decoys": [], "date_formats": rng.sample(FORMATS, 3),
            "audit_call": "none", "signed_letter": False, "clean": False,
        })
    by = {c["client"]: c for c in clients}

    def give(key, cid, **kw):
        by[cid]["cases"].append({"case": key, **kw})

    clean = rng.sample(ids, p["clean"])
    for cid in clean:
        by[cid]["clean"] = True
    busy = [c for c in ids if c not in clean]

    for cid in rng.sample(ids, p["notice"]):
        by[cid]["messages"].append("notice_forward")
    for cid in clean:
        if "notice_forward" not in by[cid]["messages"]:
            by[cid]["messages"].append("notice_forward")
    for cid in rng.sample(ids, p["team_list"]):
        by[cid]["messages"].append("team_list")
    for cid in clean:
        if "team_list" not in by[cid]["messages"]:
            by[cid]["messages"].append("team_list")
    with_notes = rng.sample(ids, p["call_notes"])
    held = rng.sample(with_notes, p["audit_held"])
    for cid in with_notes:
        by[cid]["messages"].append("call_notes")
        by[cid]["audit_call"] = "held" if cid in held else "booked"
    reply_clients = rng.sample(busy, min(p["replies_clients"], len(busy)))
    extra = p["replies"] - len(reply_clients)
    for cid in reply_clients:
        by[cid]["messages"].append("reply")
    for cid in rng.sample(reply_clients, max(0, extra)):
        by[cid]["messages"].append("reply")
    for cid in spread(rng, ids, p["chat_q"], busy, 1):
        by[cid]["messages"].append("question")
    signers = [c for c in held if "reply" in by[c]["messages"] or by[c]["clean"]]
    signers = rng.sample(signers, min(p["signed"], len(signers)))
    for cid in signers:
        by[cid]["messages"].append("signed_letter")
        by[cid]["signed_letter"] = True
    if p["wrong_signer"] and signers:
        give("wrong_signer", rng.choice(signers))
    for cid in spread(rng, ids, p["dental_vision"], [c for c in ids if "notice_forward" in by[c]["messages"]], 1):
        by[cid]["lines"] += rng.choice([["dental"], ["dental", "vision"], ["vision"]])
    for cid in rng.sample(busy, min(p["forwarded_kickoff"], len(busy))):
        give("forwarded_kickoff", cid)

    counts = {}
    for cid in spread(rng, ids, p["missing"], busy, 3, counts):
        options = [f for f in MISSABLE if f not in [x.get("fact") for x in by[cid]["cases"]]]
        if by[cid]["upcoming_hires"] == 0 and "setup.start_dates" in options:
            options.remove("setup.start_dates")
        give("missing", cid, fact=rng.choice(options))
    for key, n, pool in (("unsure", p["unsure"], UNSURE_OK), ("two_answers", p["two_answers"], TWO_OK),
                         ("corrected", p["corrected"], CORRECT_OK)):
        placed = 0
        while placed < n:
            cid = rng.choice(busy)
            used = {x.get("fact") for x in by[cid]["cases"]}
            free = [f for f in pool if f not in used]
            if not free or sum(1 for x in by[cid]["cases"] if x["case"] == key) >= 2:
                continue
            give(key, cid, fact=rng.choice(free))
            placed += 1
    for key, n in (("advice", p["advice"]), ("setup_question", p["setup_q"])):
        for cid in spread(rng, ids, n, busy, 2):
            give(key, cid)
    for cid in spread(rng, ids, p["partial"], [c for c in reply_clients], 1):
        give("partial_reply", cid)
    for cid in spread(rng, ids, p["elsewhere"], [c for c in busy if len(by[c]["messages"]) >= 3], 1):
        give("fact_elsewhere", cid)
    s125 = [c for c in busy if "reply" in by[c]["messages"]]
    for cid in rng.sample(s125, min(p["s125_not_sure"], len(s125))):
        give("s125_not_sure", cid)
    for kind, n in p["decoys"].items():
        if n == 0:
            continue
        if kind in ("notice_date", "broker_contact", "odd_number"):
            pool = [c for c in ids if "notice_forward" in by[c]["messages"]]
        elif kind == "call_booked":
            pool = [c for c in ids if by[c]["audit_call"] == "booked"]
        elif kind == "quoted_old":
            pool = [c for c in busy if "reply" in by[c]["messages"] or "notice_forward" in by[c]["messages"]]
        else:
            pool = busy
        for cid in spread(rng, ids, min(n, len(pool)), pool, 1):
            by[cid]["decoys"].append(kind)

    order = ["kickoff", "notice_forward", "team_list", "question", "reply", "call_notes", "reply", "signed_letter"]
    for c in clients:
        msgs = c["messages"]
        c["messages"] = sorted(msgs, key=lambda m: order.index(m) if m != "reply" else 4)
        c["writer"] = "claude"
    return clients


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--set", choices=["practice", "scored"], required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for c in plan(a.seed, a.set):
        (out / f"{c['client']}.json").write_text(json.dumps(c, indent=1) + "\n")
    print(f"{a.set}: wrote {len(list(out.glob('*.json')))} slot sheets to {out}")


if __name__ == "__main__":
    main()
