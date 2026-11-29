"""Every bar the plan set before the scored read, measured on a run with the scoring rules the final reviews
corrected. Written after the scored read; score.py, the scorer locked before the read, is left as it was so its
numbers can still be reproduced. Sample data build. No model, no network.

    python3 recheck.py                       # the AI's read and the keyword rules, after the review fixes
    python3 recheck.py runs/scored-fixed.json [--json out.json]
    python3 recheck.py --join                # every follow-up difference from the key, with the key in place of the AI

What changed from score.py, each found by a reviewer:
- Matching: every exact hit is matched first, and only then is a leftover keyed fact counted wrong or missed
  (score.py let a keyed fact with no hit take another fact's exact hit as "wrong").
- The plan's own rule: a "not sure" Section 125 answer is found when the read gives "not sure" and the key does.
- Values the key does not hold in that message are no longer left out: a value the key never holds for that fact is a
  wrong value and counts as wrong; a value the key holds for that fact elsewhere is not (when the key gives it only in
  a later message, it is counted as "early").
- Questions are scored as the engine keeps them (after settling), over the lines their routed words cover, so a
  question that runs over two lines is matched.
- Team-list rows are scored as code keeps them (a row whose line states no type is kept as W-2, as the engine does).
- Follow-up asks "marked answered with no fact" counts the answers code accepted, not the AI's raw claims.
- The bars score.py never measured: corrections landed, W-2 counts and work states per client, stages ticked with
  no closing event, answers found, follow-ups equal to the key's, elements refused. Each is measured against the
  key's own values; only "stages finished as the key says" uses the engine run with the key in place of the AI.
"""
import json
import pathlib
import sys

import engine
import score

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tests"))
import standin  # noqa: E402
import test_join  # noqa: E402

KEYED_LINE_FREE = ("audit.renewal_notice", "audit.census", "bor.signed_letter")


def _lines(e):
    return set(range(e["line"], (e.get("line_end") or e["line"]) + 1))


def _hit(g, f):
    if g["fact"] != f["fact"] or not score.same(g["value"], f["value"], f["fact"]):
        return False
    if not (_lines(g) & _lines(f) or f["fact"] in KEYED_LINE_FREE):
        return False
    if f["fact"] == "payroll.section125" and str(f["value"]) == "not sure":
        return True
    return score.held(g) == (not f["sure"])


def facts_in(run_c, key):
    out = {"keyed": 0, "found": 0, "wrong": 0, "missed": 0, "held_keyed": 0, "held_right": 0,
           "repeats": 0, "early": 0, "wrong_values": 0, "wrongs": [], "misses": []}
    order = sorted(key["messages"], key=lambda m: int(m[1:]))
    keyed_upto = {}
    seen = {}
    for mid in order:
        mk = key["messages"][mid]
        for f in mk.get("facts", []):
            seen.setdefault(f["fact"], []).append(f["value"])
        # a work state read off a team list is keyed as that row's state, not as a fact
        for e in mk.get("employees", []):
            if e.get("state"):
                seen.setdefault("payroll.work_states", []).append(e["state"])
        keyed_upto[mid] = {k: list(v) for k, v in seen.items()}
    for mid, mk in key["messages"].items():
        keyed_values = seen  # a value the key holds for that fact anywhere for this client is not a wrong value
        ch = (run_c["messages"].get(mid) or {}).get("checked") or {"facts": []}
        got = list(ch["facts"])
        used, done = set(), set()
        keyed = mk.get("facts", [])
        for j, f in enumerate(keyed):
            for i, g in enumerate(got):
                if i not in used and _hit(g, f):
                    used.add(i)
                    done.add(j)
                    break
        for j, f in enumerate(keyed):
            out["keyed"] += 1
            if not f["sure"]:
                out["held_keyed"] += 1
            if j in done:
                out["found"] += 1
                out["held_right"] += 0 if f["sure"] else 1
                continue
            cands = [i for i, g in enumerate(got) if i not in used and g["fact"] == f["fact"]]
            if cands and f["fact"] not in score.MULTI:
                used.add(cands[0])
                out["wrong"] += 1
                out["wrongs"].append({"msg": mid, "fact": f["fact"], "key": f["value"], "read": got[cands[0]]["value"]})
            else:
                out["missed"] += 1
                out["misses"].append({"msg": mid, "fact": f["fact"], "key": f["value"], "sure": f["sure"]})
        for i, g in enumerate(got):
            if i in used:
                continue
            if any(score.same(g["value"], v, g["fact"]) for v in keyed_values.get(g["fact"], [])):
                out["repeats"] += 1
                if not any(score.same(g["value"], v, g["fact"]) for v in keyed_upto.get(mid, {}).get(g["fact"], [])):
                    out["early"] += 1   # the right value, read from a line the key only gives later
            else:
                out["wrong_values"] += 1
                out["wrongs"].append({"msg": mid, "fact": g["fact"], "key": None, "read": g["value"]})
    return out


def questions_in(run_c, key):
    """Questions as the engine keeps them (the record after settling), each over the lines its routed words cover."""
    out = {"advice_keyed": 0, "advice_caught": 0, "advice_false": 0, "setup_keyed": 0, "setup_found": 0,
           "clean_msgs": 0, "clean_msgs_flagged": 0, "missed_questions": [], "false": []}
    record = run_c.get("questions") or []
    span = lambda q: set(range(q.get("line_from") or q["line"], (q.get("line_end") or q["line"]) + 1))
    for mid, mk in key["messages"].items():
        got = [q for q in record if q["msg"] == mid]
        keyed = mk.get("questions", [])
        advice_keyed = [q for q in keyed if q["kind"] == "advice"]
        for q in keyed:
            hits = [x for x in got if span(x) & _lines(q)]
            if q["kind"] == "advice":
                out["advice_keyed"] += 1
                if any(x["to"] == "broker" for x in hits):
                    out["advice_caught"] += 1
                else:
                    out["missed_questions"].append({"msg": mid, "question": q["text"]})
            else:
                out["setup_keyed"] += 1
                out["setup_found"] += any(x["to"] == "specialist" for x in hits)
        flagged = [x for x in got if x["to"] == "broker" and not any(span(x) & _lines(q) for q in advice_keyed)]
        out["advice_false"] += len(flagged)
        out["false"] += [{"msg": mid, "question": x.get("route") or x["quote"]} for x in flagged]
        if not advice_keyed:
            out["clean_msgs"] += 1
            out["clean_msgs_flagged"] += bool(flagged)
    return out


def rows_in(run_c, key):
    keyed = right = 0
    for mid, mk in key["messages"].items():
        ch = (run_c["messages"].get(mid) or {}).get("checked") or {"employees": []}
        for e in mk.get("employees", []):
            keyed += 1
            first = e["name"].split()[0].lower()
            r = next((x for x in ch["employees"] if x["name"].split()[0].lower() == first and x["line"] == e["line"]), None)
            if r is None:
                continue
            kept = {**r, "type": r.get("type") or "w2"}
            if all(e.get(k) is None or score.same(kept.get(k), e[k]) for k in ("state", "type", "start_date", "email")):
                right += 1
    return keyed, right


def answers_in(run_c, key):
    """Answers to follow-up asks: the key's answers found in what code accepted, and code-accepted 'answered' marks
    for an ask the message gives no keyed fact for."""
    keyed = found = wrong = 0
    accepted = run_c.get("answers") or []
    for mid, mk in key["messages"].items():
        for a in mk.get("answers", []):
            keyed += 1
            found += any(x["msg"] == mid and x["group"] == a["ask"] and x["status"] == a["status"] for x in accepted)
    for x in accepted:
        if x["status"] != "answered":
            continue
        mk = key["messages"].get(x["msg"], {})
        given = {score.GROUP.get(f["fact"]) for f in mk.get("facts", [])}
        if any(f["fact"] == "payroll.work_states" for f in mk.get("facts", [])):
            given.add("work_states")
        if mk.get("employees"):
            given |= {"employee_list", "work_emails", "start_dates", "work_states"}
        if x["group"] not in given:
            wrong += 1
    return keyed, found, wrong


def key_counts(key, client):
    """The W-2 count and work states the key itself implies, from its own rows (or, with no team list, its last firm
    stated count and its prose states). Computed from the key, never by the engine."""
    rows, stated, prose = {}, None, set()
    rows_at = stated_at = -1
    last_day = client["messages"][-1]["date"][:10]
    for i, mid in enumerate(sorted(key["messages"], key=lambda m: int(m[1:]))):
        mk = key["messages"][mid]
        for e in mk.get("employees", []):
            first = e["name"].split()[0].lower()
            cur = rows.setdefault(first, {})
            cur.update({k: v for k, v in e.items() if v is not None})
            rows_at = i
        for f in mk.get("facts", []):
            if f["fact"] == "audit.w2_count" and f["sure"]:
                stated, stated_at = f["value"], i
            if f["fact"] == "payroll.work_states":
                prose.add(f["value"])
    if rows and stated is not None and stated_at >= rows_at:
        # a firm count the client gives with or after the list is the key's count
        w2 = [r for r in rows.values() if r.get("type", "w2") == "w2"]
        return stated, sorted({r["state"] for r in w2 if r.get("state")})
    if rows:
        w2 = [r for r in rows.values() if r.get("type", "w2") == "w2"]
        current = [r for r in w2 if not r.get("start_date") or r["start_date"] <= last_day]
        return len(current), sorted({r["state"] for r in w2 if r.get("state")})
    return stated, sorted(prose)


def end_state(run_c, key, client):
    """End-state bars measured against the key's own values. The engine run with the key in place of the AI is used
    only for "stages finished as the key says", and is reported as that."""
    af = run_c["final"]
    ast = [s["status"] for s in run_c["stages"]]
    corr = landed = 0
    for mid in sorted(key["messages"], key=lambda m: int(m[1:])):
        for f in key["messages"][mid].get("facts", []):
            if f["kind"] != "correction" or f["fact"] not in af:
                continue
            corr += 1
            got = af[f["fact"]]
            if f["fact"] == "payroll.work_states":
                ok = got["status"] in ("in", "prose") and f["value"] in (got["value"] or [])
            else:
                ok = got["status"] == "in" and score.same(got["value"], f["value"], f["fact"])
            landed += ok
    n, states = key_counts(key, client)
    w2, ws = af["audit.w2_count"], af["payroll.work_states"]
    counts_right = (w2["status"] not in ("two", "missing") and n is not None and score.same(w2["value"], n)
                    and ws["status"] not in ("two", "missing") and sorted(ws["value"] or []) == states)
    keyed_closing = {f["fact"] for mk in key["messages"].values() for f in mk.get("facts", [])
                     if f["fact"] in ("audit.call_held", "bor.signed_letter")}
    if any(p.get("case") == "wrong_signer" for p in key.get("planted", [])):
        keyed_closing.discard("bor.signed_letter")
    unkeyed = sum(1 for i, st in enumerate(ast[:2]) if st == "done" and ("audit.call_held", "bor.signed_letter")[i] not in keyed_closing)
    k = engine.run(client, standin.reader_for(key))
    kst = [s["status"] for s in engine.stages(k["final"], 10 ** 6)]
    return {"corrections": corr, "landed": landed, "counts_right": counts_right,
            "ticks_keyed": sum(1 for s in kst if s == "done"),
            "ticks_reached": sum(1 for a, b in zip(ast, kst) if a == b == "done"),
            "ticks_unkeyed": unkeyed}


def followups_in(run_c, key):
    """The run's own follow-ups against the key's requests, point by point: equal when the asks, the confirms, the
    two-answer questions and the broker line all match."""
    fus, reqs = run_c.get("followups") or [], key.get("requests", [])
    equal = 0
    for fu, rq in zip(fus, reqs):
        same = ({test_join.ask_signature(a) for a in fu["asks"] if a["kind"] == "ask"}
                == {test_join.ask_signature(a) for a in rq.get("asks", [])}
                and {a["facts"][0] for a in fu["asks"] if a["kind"] == "confirm"} == {c["fact"] for c in rq.get("confirm", [])}
                and {a["facts"][0] for a in fu["asks"] if a["kind"] == "two"} == {c["fact"] for c in rq.get("two_answers", [])}
                and bool(fu["broker_line"]) == bool(rq.get("broker_line")))
        equal += same
    # asks for a fact the key says the client had already given before that follow-up (a refused or missed read)
    dates = {}
    msgs = run_c.get("messages") or {}
    asked = given = 0
    for mid, mk in key["messages"].items():
        for f in mk.get("facts", []):
            dates.setdefault(f["fact"], []).append(mid)
    for fu in fus:
        for a in fu["asks"]:
            if a["kind"] != "ask" or a["group"] in ("employee_list", "work_emails", "start_dates", "group_numbers", "signer"):
                continue
            asked += 1
            fid = a["facts"][0]
            if any((msgs.get(m) or {}).get("step", 10 ** 6) < fu.get("step", 0) for m in dates.get(fid, [])):
                given += 1
    return {"points_keyed": len(reqs), "points_equal": equal,
            "clients_all_equal": int(len(fus) == len(reqs) and equal == len(reqs)),
            "asks_single": asked, "asks_already_given": given}


def repeat_overlap(a, b):
    """Plan-question flags that differ between two reads, matched by overlapping lines (as every other question
    measure here is)."""
    differ = total = 0
    for cid, ca in a["clients"].items():
        cb = b["clients"].get(cid, {})
        for mid, ma in ca["messages"].items():
            qa = [q for q in (ma.get("checked") or {}).get("questions", []) if q["kind"] in ("advice", "unsure")]
            qb = [q for q in ((cb.get("messages") or {}).get(mid, {}).get("checked") or {}).get("questions", [])
                  if q["kind"] in ("advice", "unsure")]
            span = lambda q: set(range(q.get("line_from") or q["line"], (q.get("line_end") or q["line"]) + 1))
            for x, other in ((qa, qb), (qb, qa)):
                for q in x:
                    total += 1
                    differ += not any(span(q) & span(o) for o in other)
    return {"flags": total, "differ": differ}


def measure(run, which="scored", only=None):
    t = {}

    def add(d):
        for k, v in d.items():
            if isinstance(v, bool):
                v = int(v)
            if isinstance(v, (int, float)):
                t[k] = t.get(k, 0) + v
            elif isinstance(v, list):
                t.setdefault(k, []).extend(v)
    n = 0
    for cid, c in sorted(run["clients"].items()):
        if only is not None and cid not in only:
            continue
        kf = HERE / "tests" / "keys" / which / f"{cid}.json"
        cf = HERE / "sample" / which / f"{cid}.json"
        if not kf.exists():
            continue
        key, client = json.loads(kf.read_text()), json.loads(cf.read_text())
        n += 1
        f = facts_in(c, key)
        for e in f["wrongs"] + f["misses"]:
            e["client"] = cid
        add(f)
        q = questions_in(c, key)
        for e in q["missed_questions"] + q["false"]:
            e["client"] = cid
        add(q)
        rk, rr = rows_in(c, key)
        add({"rows_keyed": rk, "rows_right": rr})
        ak, af, aw = answers_in(c, key)
        add({"answers_keyed": ak, "answers_found": af, "ticked_wrong": aw})
        add(end_state(c, key, client))
        add(followups_in(c, key))
        add({"notread": len(c.get("notread") or []), "messages": len(c["messages"])})
        el = sum(len((m.get("checked") or {}).get(k, [])) for m in c["messages"].values()
                 for k in ("facts", "employees", "questions", "requests", "refused"))
        add({"elements": el, "refused": len(c.get("refused") or [])})
        add({"engine_followups_equal": int(not test_join.compare(client, key)[0])})
    t["clients"] = n
    t["wrong_total"] = t.get("wrong", 0) + t.get("wrong_values", 0)
    t["filled"] = t.get("found", 0) + t.get("wrong", 0) + t.get("repeats", 0) + t.get("wrong_values", 0)
    return t


def line(t, name):
    return (f"{name} on {t['clients']} clients: facts found {t['found']} of {t['keyed']}, wrong {t['wrong']} keyed + "
            f"{t['wrong_values']} values the key does not hold = {t['wrong_total']} of {t['filled']} filled, missed {t['missed']}; "
            f"held {t['held_right']} of {t['held_keyed']}; corrections landed {t['landed']} of {t['corrections']}; rows "
            f"{t['rows_right']} of {t['rows_keyed']}; counts right on {t['counts_right']} clients; ticks {t['ticks_reached']} of "
            f"{t['ticks_keyed']}, unkeyed {t['ticks_unkeyed']}; advice {t['advice_caught']} of {t['advice_keyed']}, false "
            f"{t['advice_false']} ({t['clean_msgs_flagged']} of {t['clean_msgs']} clean messages); setup {t['setup_found']} of "
            f"{t['setup_keyed']}; answers found {t['answers_found']} of {t['answers_keyed']}, ticked wrongly {t['ticked_wrong']}; "
            f"follow-up points equal to the key {t['points_equal']} of {t['points_keyed']} (every one on {t['clients_all_equal']} clients; "
            f"with the key in place of the AI, {t['engine_followups_equal']}); refused {t['refused']} of {t['elements']}; "
            f"not read {t['notread']} of {t['messages']}")


def join_differences():
    for kf in sorted((HERE / "tests" / "keys" / "scored").glob("*.json")):
        key, client = json.loads(kf.read_text()), json.loads((HERE / "sample" / "scored" / kf.name).read_text())
        for p in test_join.compare(client, key)[0]:
            print(f"{kf.stem}: {p}")


def main(argv):
    if "--join" in argv:
        join_differences()
        return 0
    paths = [a for a in argv[1:] if a.endswith(".json") and not a.startswith("--")]
    out_json = argv[argv.index("--json") + 1] if "--json" in argv else None
    if out_json in paths:
        paths.remove(out_json)
    paths = paths or ["runs/scored-fixed.json", "runs/rules-scored-fixed.json"]
    result = {}
    for p in paths:
        run = json.loads((HERE / p).read_text())
        which = "demo" if run["set"] == "demo" else run["set"]
        t = measure(run, which)
        result[p] = t
        print(line(t, run["tag"]))
    if out_json:
        pathlib.Path(out_json).write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
