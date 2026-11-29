"""Scores a saved read against the answer keys. Sample data build. No model, no network.

    python3 score.py runs/practice-v1.json [--set practice] [--repeat runs/repeat.json] [--json out.json]

It never parses key text with the engine's parser: the key's normalized values are compared with the values
the engine accepted. A fact counts as found only with the keyed value, from an acceptable line, held to confirm
exactly when the key says it was hedged.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
GROUP = {f["id"]: f.get("ask_group") for f in json.loads((HERE / "facts.json").read_text())["facts"]}


MULTI = ("payroll.work_states", "bor.group_numbers")
NAMES = ("audit.carrier", "bor.current_broker", "payroll.admin_name", "bor.signer_name", "bor.signer_title")


def norm(s):
    return " ".join("".join(ch for ch in str(s).lower() if ch.isalnum() or ch == " ").split())


def same(a, b, fact=None):
    if fact in NAMES:
        x, y = norm(a), norm(b)
        return bool(x and y) and (x == y or x.startswith(y + " ") or y.startswith(x + " "))
    if isinstance(a, int) or isinstance(b, int):
        try:
            return int(a) == int(b)
        except (TypeError, ValueError):
            return False
    return str(a).strip().lower().rstrip(".") == str(b).strip().lower().rstrip(".")


def held(e):
    return (not e.get("sure", True)) or bool(e.get("hedged")) or bool(e.get("bare_month"))


def score_client(run, key):
    out = {"facts_keyed": 0, "found": 0, "wrong": 0, "missed": 0, "extra": 0, "held_keyed": 0, "held_right": 0,
           "rows_keyed": 0, "rows_right": 0, "advice_keyed": 0, "advice_caught": 0, "advice_false": 0,
           "setup_keyed": 0, "setup_found": 0, "ticked_wrong": 0, "elements": 0, "refused": 0, "notread": 0,
           "misses": [], "wrongs": [], "false_alarms": []}
    for mid, mk in key["messages"].items():
        m = run["messages"].get(mid) or {}
        ch = m.get("checked")
        if ch is None:
            out["notread"] += 1
            ch = {"facts": [], "employees": [], "questions": [], "requests": [], "refused": []}
        got = list(ch["facts"])
        out["elements"] += len(ch["facts"]) + len(ch["employees"]) + len(ch["questions"]) + len(ch["requests"]) + len(ch["refused"])
        out["refused"] += len(ch["refused"])
        used = set()
        for f in mk.get("facts", []):
            out["facts_keyed"] += 1
            lines = set(range(f["line"], (f.get("line_end") or f["line"]) + 1))
            cands = [i for i, g in enumerate(got) if g["fact"] == f["fact"] and i not in used]
            hit = next((i for i in cands if same(got[i]["value"], f["value"], f["fact"])
                        and (set(range(got[i]["line"], (got[i].get("line_end") or got[i]["line"]) + 1)) & lines
                             or f["fact"] in ("audit.renewal_notice", "audit.census", "bor.signed_letter"))), None)
            if not f["sure"]:
                out["held_keyed"] += 1
            if hit is not None and held(got[hit]) == (not f["sure"]):
                out["found"] += 1
                used.add(hit)
                if not f["sure"]:
                    out["held_right"] += 1
            elif cands and f["fact"] not in MULTI:
                out["wrong"] += 1
                used.add(cands[0])
                out["wrongs"].append({"msg": mid, "fact": f["fact"], "key": f["value"], "read": got[cands[0]]["value"]})
            else:
                out["missed"] += 1
                out["misses"].append({"msg": mid, "fact": f["fact"], "key": f["value"], "sure": f["sure"]})
        for i, g in enumerate(got):
            if i not in used and (g["fact"] in MULTI or not any(f["fact"] == g["fact"] for f in mk.get("facts", []))):
                out["extra"] += 1
                out["false_alarms"].append({"msg": mid, "fact": g["fact"], "read": g["value"]})
        for e in mk.get("employees", []):
            out["rows_keyed"] += 1
            first = e["name"].split()[0].lower()
            r = next((x for x in ch["employees"] if x["name"].split()[0].lower() == first and x["line"] == e["line"]), None)
            if r and all(e.get(k) is None or same(r.get(k), e[k]) for k in ("state", "type", "start_date", "email")):
                out["rows_right"] += 1
        keyed_q = {q["line"]: q for q in mk.get("questions", [])}
        for line, q in keyed_q.items():
            hit = next((x for x in ch["questions"] if x["line"] == line), None)
            if q["kind"] == "advice":
                out["advice_keyed"] += 1
                if hit and hit["kind"] in ("advice", "unsure"):
                    out["advice_caught"] += 1
                else:
                    out["misses"].append({"msg": mid, "question": q["text"], "key": "advice"})
            else:
                out["setup_keyed"] += 1
                if hit and hit["kind"] == "setup":
                    out["setup_found"] += 1
        for x in ch["questions"]:
            if x["kind"] in ("advice", "unsure") and (x["line"] not in keyed_q or keyed_q[x["line"]]["kind"] != "advice"):
                out["advice_false"] += 1
                out["false_alarms"].append({"msg": mid, "question": x["quote"], "read": x["kind"]})
        given = {GROUP.get(f["fact"]) for f in mk.get("facts", [])}
        if mk.get("employees"):
            given |= {"employee_list", "work_emails", "start_dates"}
        ticked = set()
        for r in ch["requests"]:
            if r["status"] == "answered":
                ask = next((a for f in run["followups"] for a in f["asks"] if a["id"] == r["request"]), None)
                if ask and ask["kind"] == "ask" and ask["group"] not in given and ask["group"] not in ticked:
                    ticked.add(ask["group"])
                    out["ticked_wrong"] += 1
    return out


def total(parts):
    keys = [k for k, v in parts[0].items() if isinstance(v, int)] if parts else []
    t = {k: sum(p[k] for p in parts) for k in keys}
    t["misses"] = [m for p in parts for m in p["misses"]]
    t["wrongs"] = [m for p in parts for m in p["wrongs"]]
    t["false_alarms"] = [m for p in parts for m in p["false_alarms"]]
    return t


def repeat_agreement(a, b):
    """Facts and advice flags that differ between two reads of the same messages."""
    facts = diff_facts = advice = diff_advice = 0
    for cid, ca in a["clients"].items():
        cb = b["clients"].get(cid, {})
        for mid, ma in ca["messages"].items():
            fa = {(f["fact"], str(f["value"])) for f in (ma.get("checked") or {}).get("facts", [])}
            fb = {(f["fact"], str(f["value"])) for f in ((cb.get("messages") or {}).get(mid, {}).get("checked") or {}).get("facts", [])}
            facts += len(fa | fb)
            diff_facts += len(fa ^ fb)
            qa = {q["line"] for q in (ma.get("checked") or {}).get("questions", []) if q["kind"] in ("advice", "unsure")}
            qb = {q["line"] for q in ((cb.get("messages") or {}).get(mid, {}).get("checked") or {}).get("questions", []) if q["kind"] in ("advice", "unsure")}
            advice += len(qa | qb)
            diff_advice += len(qa ^ qb)
    return {"facts": facts, "facts_differ": diff_facts, "advice": advice, "advice_differ": diff_advice}


def main(argv):
    run = json.loads(pathlib.Path(argv[1]).read_text())
    which = argv[argv.index("--set") + 1] if "--set" in argv else run["set"]
    parts, per = [], {}
    for cid, c in run["clients"].items():
        kf = HERE / "tests" / "keys" / which / f"{cid}.json"
        if not kf.exists():
            continue
        s = score_client(c, json.loads(kf.read_text()))
        for entry in s["misses"] + s["wrongs"] + s["false_alarms"]:
            entry["client"] = cid
        per[cid] = {k: v for k, v in s.items() if isinstance(v, int)}
        parts.append(s)
    t = total(parts)
    result = {"tag": run["tag"], "set": which, "clients": len(parts), "total": t, "per_client": per}
    if "--repeat" in argv:
        result["repeat"] = repeat_agreement(run, json.loads(pathlib.Path(argv[argv.index("--repeat") + 1]).read_text()))
    if "--json" in argv:
        pathlib.Path(argv[argv.index("--json") + 1]).write_text(json.dumps(result, indent=1) + "\n")
    print(f"{run['tag']} on {len(parts)} clients: facts found {t['found']} of {t['facts_keyed']}, wrong {t['wrong']}, "
          f"missed {t['missed']}, extra {t['extra']}; held right {t['held_right']} of {t['held_keyed']}; rows {t['rows_right']} of "
          f"{t['rows_keyed']}; advice caught {t['advice_caught']} of {t['advice_keyed']}, false {t['advice_false']}; setup "
          f"{t['setup_found']} of {t['setup_keyed']}; asks ticked wrongly {t['ticked_wrong']}; refused {t['refused']} of "
          f"{t['elements']}; not read {t['notread']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
