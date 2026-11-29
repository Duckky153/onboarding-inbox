"""Prints every number the README states, and writes the page's "How it was tested" sheet (site/data/scores.json)
and the page client's misses (runs/demo-misses.json), from the saved runs. Sample data build. No model call.

    python3 summaries.py            # print the README's results paragraphs and tables
    python3 summaries.py --write    # also write site/data/scores.json and runs/demo-misses.json

Two measurements of the same AI answers:
- "as locked": the one scored read (runs/scored.json), scored by score.py, the scorer locked before the read;
- "after the review fixes": the same saved answers run through the code as fixed after the final reviews
  (runs/scored-fixed.json, made by ./replay.sh with no model call), scored by recheck.py.
Every sentence comes from sentences.json.
"""
import json
import pathlib
import sys

import recheck
import score

HERE = pathlib.Path(__file__).resolve().parent
T = json.loads((HERE / "sentences.json").read_text())
RUNS = HERE / "runs"


def load(name):
    p = RUNS / f"{name}.json"
    return json.loads(p.read_text()) if p.exists() else None


def locked(run, which="scored", only=None):
    parts = []
    for cid, c in run["clients"].items():
        if only is not None and cid not in only:
            continue
        kf = HERE / "tests" / "keys" / which / f"{cid}.json"
        if kf.exists():
            parts.append(score.score_client(c, json.loads(kf.read_text())))
    return score.total(parts)


def n(x):
    return f"{x:,}"


def of(a, b):
    return f"{n(a)} of {n(b)}"


def corrected_rows(X, rep, ov):
    """Every planned target under the corrected scoring, for one run (recheck.py's measures)."""
    return [
        (of(X["found"], X["keyed"]), X["found"] * 10 >= 9 * X["keyed"]),
        (of(X["wrong_total"], X["filled"]), X["wrong_total"] * 50 <= X["filled"]),
        (of(X["held_right"], X["held_keyed"]), X["held_right"] * 4 >= 3 * X["held_keyed"]),
        (of(X["landed"], X["corrections"]), X["landed"] == X["corrections"]),
        (of(X["rows_right"], X["rows_keyed"]), X["rows_right"] * 50 >= 49 * X["rows_keyed"]),
        (of(X["counts_right"], X["clients"]), X["counts_right"] == X["clients"]),
        (n(X["ticks_unkeyed"]), X["ticks_unkeyed"] == 0),
        (of(X["advice_caught"], X["advice_keyed"]), X["advice_caught"] == X["advice_keyed"]),
        (T["false_after"].format(n=X["advice_false"], k=X["clean_msgs_flagged"], m=X["clean_msgs"]),
         X["clean_msgs_flagged"] * 10 <= X["clean_msgs"]),
        (of(X["setup_found"], X["setup_keyed"]), X["setup_found"] * 5 >= 4 * X["setup_keyed"]),
        (n(X["ticked_wrong"]), X["ticked_wrong"] == 0),
        (of(X["answers_found"], X["answers_keyed"]), X["answers_found"] * 10 >= 9 * X["answers_keyed"]),
        (of(X["refused"], X["elements"]), X["refused"] * 20 <= X["elements"]),
        (of(X["notread"], X["messages"]), X["notread"] == 0),
        (of(rep["facts_differ"], rep["facts"]), rep["facts_differ"] * 20 <= rep["facts"]),
        (T["repeat_after"].format(n=ov["differ"]), ov["differ"] == 0),
        (of(X["points_equal"], X["points_keyed"]), None),
    ]


def bars(L, LA, A, rep_l, ov_l, rep_a, ov_a):
    """(measure, bar, as first scored, met, corrected scoring on the locked read, met, corrected scoring on the fixed
    code, met) for every target the plan set. L is score.py on the locked read; LA and A are recheck.py on the locked
    read and on the fixed replay."""
    nm = T["not_measured"]
    l_filled = L["found"] + L["wrong"] + L["extra"]
    names = [
        ("Facts found, tied to their line", "at least 9 in 10"),
        ("Facts wrong", "at most 1 in 50 of the facts returned"),
        ("Facts given loosely, held to confirm", "at least 3 in 4"),
        ("Corrections that ended as the key's value", "every one"),
        ("Team-list rows right, every field", "at least 49 in 50"),
        ("W-2 count and work states as the key has them, per client", "every client"),
        ("Stages marked finished though the thing that finishes them never happened", "0"),
        ("Plan questions marked for the broker", "every one"),
        ("Other questions marked for the broker by mistake", "in at most 1 in 10 messages with no plan question"),
        ("Setup questions kept with the specialist", "at least 4 in 5"),
        ("Replies counted as answering an ask with no fact for it", "0"),
        ("Answers to follow-up asks found", "at least 9 in 10"),
        ("Parts of answers refused by the line check", "at most 1 in 20"),
        ("Messages not read after one retry", "0"),
        ("Facts that came out different on a second read", "at most 1 in 20"),
        ("Plan questions handled differently on a second read", "0"),
        ("Follow-ups that asked exactly what the key says", "reported, no bar"),
    ]
    first = [
        (of(L["found"], L["facts_keyed"]), L["found"] * 10 >= 9 * L["facts_keyed"]),
        (T["wrong_locked"].format(n=L["wrong"]), L["wrong"] * 50 <= l_filled),
        (of(L["held_right"], L["held_keyed"]), L["held_right"] * 4 >= 3 * L["held_keyed"]),
        (nm, None),
        (of(L["rows_right"], L["rows_keyed"]), L["rows_right"] * 50 >= 49 * L["rows_keyed"]),
        (nm, None),
        (nm, None),
        (of(L["advice_caught"], L["advice_keyed"]), L["advice_caught"] == L["advice_keyed"]),
        (T["false_locked"].format(n=L["advice_false"]), None),
        (of(L["setup_found"], L["setup_keyed"]), L["setup_found"] * 5 >= 4 * L["setup_keyed"]),
        (T["ticked_locked"].format(n=L["ticked_wrong"]), L["ticked_wrong"] == 0),
        (nm, None),
        (of(L["refused"], L["elements"]), L["refused"] * 20 <= L["elements"]),
        (of(L["notread"], LA["messages"]), L["notread"] == 0),
        (of(rep_l["facts_differ"], rep_l["facts"]), rep_l["facts_differ"] * 20 <= rep_l["facts"]),
        (T["repeat_locked"].format(n=rep_l["advice_differ"]), rep_l["advice_differ"] == 0),
        (nm, None),
    ]
    mid = corrected_rows(LA, rep_l, ov_l)
    last = corrected_rows(A, rep_a, ov_a)
    return [(nm_[0], nm_[1], f[0], f[1], m[0], m[1], z[0], z[1]) for nm_, f, m, z in zip(names, first, mid, last)]


def build():
    ai_l, ru_l, rep_l_run, demo_l = load("scored"), load("rules-scored"), load("repeat"), load("demo")
    ai_a, ru_a, rep_a_run, demo_a = load("scored-fixed"), load("rules-scored-fixed"), load("repeat-fixed"), load("demo-fixed")
    if not (ai_l and ai_a and ru_a and ru_l):
        return None
    L, RL = locked(ai_l), locked(ru_l)
    LA = recheck.measure(ai_l)
    A, R = recheck.measure(ai_a), recheck.measure(ru_a)
    rep_l = score.repeat_agreement(ai_l, rep_l_run)
    rep_a = score.repeat_agreement(ai_a, rep_a_run)
    ov_l = recheck.repeat_overlap(ai_l, rep_l_run)
    ov_a = recheck.repeat_overlap(ai_a, rep_a_run)
    table = bars(L, LA, A, rep_l, ov_l, rep_a, ov_a)
    graded = [row for row in table if row[7] is not None]
    missed_after = [row[0] for row in graded if row[7] is False]
    missed_mid = [row[0] for row in graded if row[5] is False]
    missed_locked = [row[0] for row in table if row[3] is False]
    measured_locked = sum(1 for row in table if row[3] is not None)

    out = {}
    out["opening"] = T["opening"].format(clients=L.get("clients", len(ai_l["clients"])), found=L["found"], keyed=L["facts_keyed"],
                                         wrong=L["wrong"], rfound=RL["found"], rwrong=RL["wrong"], advice=L["advice_caught"],
                                         advice_keyed=L["advice_keyed"], radvice=RL["advice_caught"])
    other = {cid for cid in ai_l["clients"] if cid.startswith("O")}
    same = set(ai_l["clients"]) - other
    if other:
        sa, oa = locked(ai_l, "scored", same), locked(ai_l, "scored", other)
        sr, orr = locked(ru_l, "scored", same), locked(ru_l, "scored", other)
        below = T["below_bar"] if oa["found"] * 10 < 9 * oa["facts_keyed"] else ""
        out["family"] = T["family"].format(sn=len(same), sa=sa["found"], sb=sa["facts_keyed"], sw=sa["wrong"],
                                           sq=sa["advice_caught"], sqk=sa["advice_keyed"], on=len(other), oa=oa["found"],
                                           ob=oa["facts_keyed"], ow=oa["wrong"], oq=oa["advice_caught"], oqk=oa["advice_keyed"],
                                           below=below, rs=sr["found"], ro=orr["found"])
        rmiss_s = sr["advice_keyed"] - sr["advice_caught"]
        rmiss_o = orr["advice_keyed"] - orr["advice_caught"]
        if rmiss_o and not rmiss_s:
            out["family"] += " " + T["family_rules_q"].format(k=rmiss_o)
    out["after"] = T["after"].format(found=A["found"], keyed=A["keyed"], wrong=A["wrong_total"], filled=A["filled"],
                                     advice=A["advice_caught"], advice_keyed=A["advice_keyed"])
    out["missed"] = T["missed_bars"].format(k=len(missed_after), m=len(graded), kl=len(missed_locked), ml=measured_locked,
                                            km=len(missed_mid))
    out["early"] = T["early"].format(e=A["early"], wrong=A["wrong_total"])
    if demo_a:
        d = recheck.measure(demo_a, "demo")
        shown = sum(1 for m in (res_misses(d) or {}).get("misses", []) if m.get("shown"))
        dl = locked(demo_l, "demo") if demo_l else None
        out["demo"] = T["demo"].format(a=d["found"], b=d["keyed"], c=d["wrong_total"], q=d["advice_caught"], qk=d["advice_keyed"],
                                       missed=d["missed"], shown=shown, la=dl["found"] if dl else d["found"],
                                       lc=dl["wrong"] if dl else d["wrong_total"])
    use = load("usage")
    if use:
        u = use["runs"].get("scored", {})
        out["cost"] = T["cost"].format(calls=u.get("calls", 0), msgs=A["messages"], tokens=n(round(u.get("tokens", 0), -3)),
                                       usd=f"{u.get('list_price_equivalent_usd', 0):.2f}")
    out["join"] = T["join"].format(k=A["engine_followups_equal"], m=A["clients"], pe=A["points_equal"], pk=A["points_keyed"],
                                   rpe=R["points_equal"])

    compare = [
        ("Facts found, tied to their line", of(A["found"], A["keyed"]), of(R["found"], R["keyed"])),
        ("Facts wrong", of(A["wrong_total"], A["filled"]), of(R["wrong_total"], R["filled"])),
        ("Plan questions marked for the broker", of(A["advice_caught"], A["advice_keyed"]), of(R["advice_caught"], R["advice_keyed"])),
        ("Other questions marked for the broker by mistake", n(A["advice_false"]), n(R["advice_false"])),
        ("Team-list rows right", of(A["rows_right"], A["rows_keyed"]), of(R["rows_right"], R["rows_keyed"])),
        ("Corrections that ended as the key's value", of(A["landed"], A["corrections"]), of(R["landed"], R["corrections"])),
        ("Follow-ups that asked exactly what the key says", of(A["points_equal"], A["points_keyed"]), of(R["points_equal"], R["points_keyed"])),
    ]
    out["asks_given"] = T["asks_given"].format(g=A["asks_already_given"], a=A["asks_single"], rg=R["asks_already_given"],
                                               ra=R["asks_single"])
    out["rules_locked"] = T["rules_locked"].format(rows=RL["rows_right"], ai_rows=L["rows_right"], keyed=RL["rows_keyed"])
    q_line = T["sheet_q_fixed"] if A["advice_caught"] > L["advice_caught"] else ""
    sheet = {
        "tables": [
            {"title": T["sheet_facts_title"].format(clients=len(ai_l["clients"])), "head": T["sheet_head"],
             "rows": [[T["sheet_facts_rows"][0], of(L["found"], L["facts_keyed"]), of(RL["found"], RL["facts_keyed"])],
                      [T["sheet_facts_rows"][1], n(L["wrong"]), n(RL["wrong"])],
                      [T["sheet_facts_rows"][2], n(L["missed"]), n(RL["missed"])]],
             "line": T["sheet_rules_line"]},
            {"title": T["sheet_questions_title"], "head": T["sheet_head"],
             "rows": [[T["sheet_questions_rows"][0], of(L["advice_caught"], L["advice_keyed"]), of(RL["advice_caught"], RL["advice_keyed"])],
                      [T["sheet_questions_rows"][1], n(L["advice_false"]), n(RL["advice_false"])]],
             "line": q_line}],
        "note": T["sheet_note"].format(found=A["found"], wrong=A["wrong_total"], filled=A["filled"], advice=A["advice_caught"],
                                       advice_keyed=A["advice_keyed"], k=len(missed_after), m=len(graded))}
    misses = res_misses(recheck.measure(demo_a, "demo")) if demo_a else None
    return {"lines": out, "table": table, "compare": compare, "sheet": sheet, "misses": misses}


def res_misses(d):
    """The page client's misses for the page: each miss, and whether the page marks it (a miss that only repeats a
    value the record already holds is not marked; export.py decides, and this mirrors it for the README count)."""
    client = json.loads((HERE / "sample" / "demo" / "D01.json").read_text())
    key = json.loads((HERE / "tests" / "keys" / "demo" / "D01.json").read_text())
    shown_before = {}
    order = sorted(key["messages"], key=lambda m: int(m[1:]))
    for i, mid in enumerate(order):
        for f in key["messages"][mid].get("facts", []):
            shown_before.setdefault(f["fact"], i)
    out = []
    for m in d["misses"]:
        first = shown_before.get(m["fact"], 0)
        repeat = order.index(m["msg"]) > first
        out.append({**m, "shown": not repeat})
    return {"misses": out + [{"msg": q["msg"], "question": q["question"], "shown": True} for q in d["missed_questions"]],
            "wrongs": [w for w in d["wrongs"] if w["key"] is not None]}


def join_lower(items):
    items = [i if i[1:2].isupper() or i[1:2] == "-" else i[:1].lower() + i[1:] for i in items]
    if len(items) <= 1:
        return "".join(items)
    return "; ".join(items[:-1]) + "; and " + items[-1]


def markdown(res):
    lines = list(res["lines"].values())
    t = ["| Measure (30 clients the AI had not seen) | Bar set before the read | As first scored | Corrected scoring, same code | Corrected scoring, code fixed on these clients |",
         "|---|---|---|---|---|"]
    mark = lambda v, m: v + (T["not_met"] if m is False else "")
    for name, bar, a, ma, b, mb, c, mc in res["table"]:
        t.append(f"| {name} | {bar} | {mark(a, ma)} | {mark(b, mb)} | {mark(c, mc)} |")
    c = ["| After the fixes | AI | Keyword rules |", "|---|---|---|"]
    for name, a, b in res["compare"]:
        c.append(f"| {name} | {a} | {b} |")
    return "\n\n".join(lines) + "\n\n" + "\n".join(t) + "\n\n" + "\n".join(c)


def main(argv):
    res = build()
    if res is None:
        print("no scored runs yet")
        return 0
    print(markdown(res))
    if "--write" in argv:
        (HERE / "site" / "data" / "scores.json").write_text(json.dumps(res["sheet"], indent=1, ensure_ascii=False) + "\n")
        if res["misses"]:
            (RUNS / "demo-misses.json").write_text(json.dumps(res["misses"], indent=1) + "\n")
        print("\nsite/data/scores.json and runs/demo-misses.json written")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
