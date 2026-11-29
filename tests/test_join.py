"""The join proof: with the answer key standing in for the AI reader, the engine must produce what the key says.

Every keyed fact is accepted from its keyed line; every follow-up asks for exactly the key's missing items,
confirm items and two-answer items; every advice question reaches the broker word for word and no setup
question does; a stage ticks only where its closing event is keyed; clean clients get no follow-up.
Runs over every client that has a key (demo and practice; scored only after the lock).
"""
import json
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import engine  # noqa: E402
import standin  # noqa: E402

SETS = ["demo", "practice"]  # the scored set's join is a reported result after its one read, not a test


def pairs():
    for s in SETS:
        for kf in sorted((HERE / "keys" / s).glob("*.json")):
            cf = ROOT / "sample" / s / kf.name
            if cf.exists():
                yield s, json.loads(cf.read_text()), json.loads(kf.read_text())


def ask_signature(a):
    if a["group"] == "work_emails" or a["group"] == "start_dates":
        return (a["group"], tuple(sorted(a.get("names", []))))
    if a["group"] == "group_numbers":
        return (a["group"], a.get("line", "medical"))
    return (a["group"],)


def compare(client, key):
    """Every difference between the engine (key standing in) and the key, as strings."""
    problems = []
    run = engine.run(client, standin.reader_for(key))
    for s in run["steps"]:
        if s["type"] == "message" and s["checked"]:
            for r in s["checked"]["refused"]:
                problems.append(f"{s['msg']}: the engine refused a keyed {r['what']} {r.get('fact') or r.get('name') or ''}: {r['why']}")
    fus = run["record"].requests
    reqs = key.get("requests", [])
    if len(fus) != len(reqs):
        problems.append(f"follow-ups: engine wrote {len(fus)}, key has {len(reqs)}")
    for fu, rq in zip(fus, reqs):
        eng_asks = {ask_signature(a) for a in fu["asks"] if a["kind"] == "ask"}
        key_asks = {ask_signature(a) for a in rq.get("asks", [])}
        if eng_asks != key_asks:
            problems.append(f"{fu['id']} vs {rq['id']}: asks differ: engine only {sorted(eng_asks - key_asks)}, key only {sorted(key_asks - eng_asks)}")
        eng_c = {a["facts"][0] for a in fu["asks"] if a["kind"] == "confirm"}
        key_c = {c["fact"] for c in rq.get("confirm", [])}
        if eng_c != key_c:
            problems.append(f"{fu['id']} vs {rq['id']}: confirm differs: engine {sorted(eng_c)}, key {sorted(key_c)}")
        eng_t = {a["facts"][0] for a in fu["asks"] if a["kind"] == "two"}
        key_t = {c["fact"] for c in rq.get("two_answers", [])}
        if eng_t != key_t:
            problems.append(f"{fu['id']} vs {rq['id']}: two answers differ: engine {sorted(eng_t)}, key {sorted(key_t)}")
        if bool(fu["broker_line"]) != bool(rq.get("broker_line")):
            problems.append(f"{fu['id']} vs {rq['id']}: broker line engine {fu['broker_line']}, key {rq.get('broker_line')}")
        msg_ids = [m["id"] for m in client["messages"]]
        before = [x for x in run["steps"] if x["type"] == "message" and x["step"] < fu["step"]]
        if before and before[-1]["msg"] != rq["after"]:
            problems.append(f"{fu['id']}: written after {before[-1]['msg']}, key says after {rq['after']}")
    keyed_q = [(mid, q) for mid, mk in key["messages"].items() for q in mk.get("questions", [])]
    rec_q = run["record"].questions
    for mid, q in keyed_q:
        hit = [x for x in rec_q if x["msg"] == mid and x["line"] == q["line"]]
        if not hit:
            problems.append(f"{mid} line {q['line']}: keyed question not routed")
        elif (q["kind"] == "advice") != (hit[0]["to"] == "broker"):
            problems.append(f"{mid} line {q['line']}: {q['kind']} question routed to {hit[0]['to']}")
        elif q["kind"] == "advice" and hit[0]["quote"] != q["text"]:
            problems.append(f"{mid} line {q['line']}: broker item is not the question word for word")
    final = engine.stages(run["final"], 10 ** 6)
    keyed_closing = {f["fact"] for mk in key["messages"].values() for f in mk.get("facts", [])
                     if f["fact"] in ("audit.call_held", "bor.signed_letter")}
    for st in final:
        closing = engine.CLOSING[st["n"]]
        if st["status"] == "done" and closing not in keyed_closing:
            problems.append(f"stage {st['n']} ticked with no keyed closing event")
    if any(p.get("case") == "wrong_signer" for p in key.get("planted", [])) and final[1]["status"] == "done":
        problems.append("stage 2 ticked on a letter signed by someone else")
    return problems, run


class TestJoin(unittest.TestCase):
    def test_every_keyed_client(self):
        all_problems = []
        n = 0
        for s, client, key in pairs():
            n += 1
            probs, _ = compare(client, key)
            all_problems += [f"{s}/{client['client']}: {p}" for p in probs]
        if n == 0:
            self.skipTest("no keyed clients yet")
        self.assertEqual(all_problems, [], "\n" + "\n".join(all_problems))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        s, cid = sys.argv[1].split("/")
        c = json.loads((ROOT / "sample" / s / f"{cid}.json").read_text())
        k = json.loads((HERE / "keys" / s / f"{cid}.json").read_text())
        probs, run = compare(c, k)
        for fu in run["record"].requests:
            print(f"--- {fu['id']} ({fu['date']})"); print("\n".join(fu["text"]))
        print("\n".join(probs) or "join: no differences")
    else:
        unittest.main()
