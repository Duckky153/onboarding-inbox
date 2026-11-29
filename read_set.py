"""The AI read of a set of sample clients, and the saved run that the scorer and the page use. Sample data build.

    python3 onboard.py read practice --tag practice-v1
    python3 onboard.py read practice --tag smoke --limit 3

Every reply is saved under answers/<tag>/ with the fingerprint of everything that went into it; a saved
answer is reused only for exactly the same request, so re-running never calls the model again.
"""
import hashlib
import json
import pathlib
import re
import sys

import engine
import model_cli
import read

HERE = pathlib.Path(__file__).resolve().parent
S = model_cli.S
FACTS = json.loads((HERE / "facts.json").read_text())
SCHEMA = {
    "message_id": "the MESSAGE id",
    "facts": [{"fact": "an id from FACTS", "value": "the value", "line": 3, "line_end": 4,
               "quote": "copied character for character from that line", "sure": True, "kind": "new | same | correction"}],
    "employees": [{"line": 1, "name": "as written", "state": "optional two-letter code", "type": "optional w2 | contractor",
                   "start_date": "optional YYYY-MM-DD", "email": "optional, as written"}],
    "questions": [{"line": 1, "quote": "copied from that line", "kind": "advice | setup | unsure"}],
    "requests": [{"request": "an OPEN REQUESTS id", "status": "answered | promised", "line": 1, "quote": "copied from that line"}],
}
RETRY = "Your last answer was not valid JSON in the SCHEMA shape. Return only that JSON."


def catalog():
    rows = []
    for f in FACTS["facts"]:
        if f.get("never_in_sample") or f["type"] in ("derived", "rows"):
            continue
        what = {"count": "whole number", "date": "date YYYY-MM-DD", "event": "one of " + ", ".join(f.get("values", [])),
                "enum": "one of " + ", ".join(f.get("values", [])) + (" (or the rule as written)" if f["id"] == "setup.waiting_period" else ""),
                "group": "line word and number, e.g. dental 40118826", "states": "two-letter state code, one fact per state named",
                "email": "an email address as written", "text": "text as written", "name": "a person's name as written"}[f["type"]]
        rows.append(f"- {f['id']}: {f['label']} ({what})")
    return "\n".join(rows)


def system_prompt():
    return (HERE / S["instructions"]).read_text().strip() + "\n\nFACTS\n" + catalog() + "\n\nSCHEMA (line_end only when a fact spans two or three lines; employee fields other than line and name only when the row states them)\n" + json.dumps(SCHEMA, indent=1)


def fingerprint(system, user):
    blob = json.dumps({"model": S["model"], "version": S["command_version"], "flags": S["flags"], "system": system,
                       "user": user}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def parse_reply(text):
    t = (text or "").strip()
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", t, re.S)
    if m:
        t = m.group(1)
    return json.loads(t)


def private_words():
    p = HERE / "local" / "private-words.json"
    if not p.exists():
        return ()
    return json.loads(p.read_text()).get("personal", [])


def make_reader(tag, client_id):
    system = system_prompt()
    folder = HERE / "answers" / tag / client_id
    folder.mkdir(parents=True, exist_ok=True)
    pw = private_words()

    def reader(msg, record_view, open_requests):
        user = read.render_context(record_view, open_requests) + "\n\n" + read.render_message(msg)
        fp = fingerprint(system, user)
        saved = folder / f"{msg['id']}-{fp}.json"
        if saved.exists():
            return json.loads(saved.read_text())["reply"]
        attempts = []
        reply = None
        for attempt in (user, user + "\n\n" + RETRY):
            text, entry = model_cli.call(system, attempt, tag, f"{client_id}/{msg['id']}", pw)
            attempts.append(entry)
            try:
                reply = parse_reply(text)
                read.validate_shape(reply, msg["id"])
                break
            except (ValueError, read.Broken, TypeError):
                reply = None
        saved.write_text(json.dumps({"fingerprint": fp, "attempts": len(attempts), "reply": reply}, indent=1) + "\n")
        if reply is None:
            raise read.Broken("not read after one retry")
        return reply
    return reader


def replay_reader(tag, client_id, original=None):
    """The AI's saved answer for each message, by message id, exactly as it was given: no model call. Used to run
    later code over the same answers (a change after the scored read never re-asks the model).

    A saved answer names follow-up asks by their number in the run it was given in (`original`, that run's file).
    Later code can number the asks differently, so each saved ask number is matched to the open ask for the same
    fact; the answer's content is untouched."""
    folder = HERE / "answers" / tag / client_id
    old_ask = {}
    if original and pathlib.Path(original).exists():
        run = json.loads(pathlib.Path(original).read_text())["clients"].get(client_id, {})
        old_ask = {a["id"]: a["facts"][0] for f in run.get("followups", []) for a in f["asks"]}

    def reader(msg, record_view, open_requests):
        files = sorted(folder.glob(f"{msg['id']}-*.json"), key=lambda p: p.stat().st_mtime)
        if not files:
            raise SystemExit(f"no saved answer for {client_id}/{msg['id']} under {tag}")
        reply = json.loads(files[-1].read_text())["reply"]
        if reply is None:
            raise read.Broken("not read after one retry")
        if old_ask and reply.get("requests"):
            reply = json.loads(json.dumps(reply))
            used, kept = set(), []
            for r in reply["requests"]:
                fid = old_ask.get(r.get("request"))
                new = next((o["id"] for o in open_requests if o["fact"] == fid and o["id"] not in used), None)
                if new:
                    r["request"] = new
                    used.add(new)
                    kept.append(r)
                elif fid is None:
                    kept.append(r)
                # an answer to an ask the current code no longer makes is dropped, never moved to another ask
            reply["requests"] = kept
        return reply
    return reader


def run_file(run, client):
    """What the scorer needs from a run, as plain JSON."""
    rec = run["record"]
    return {
        "client": client["client"],
        "messages": {s["msg"]: {"checked": s["checked"], "step": s["step"]} for s in run["steps"] if s["type"] == "message"},
        "followups": [{"id": f["id"], "date": f["date"], "step": f["step"], "asks": f["asks"], "broker_line": f["broker_line"],
                       "text": f["text"]} for f in rec.requests],
        "questions": rec.questions, "answers": rec.answers, "notread": rec.notread, "refused": rec.refused,
        "facts": rec.facts, "rows": rec.rows,
        "final": {k: {"status": v["status"], "value": v["value"]} for k, v in run["final"].items()},
        "stages": [{"n": s["n"], "status": s["status"]} for s in engine.stages(run["final"], 10 ** 6)],
    }


def main(argv):
    which = argv[0]
    tag = argv[argv.index("--tag") + 1] if "--tag" in argv else which
    limit = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else None
    files = sorted((HERE / "sample" / which).glob("*.json"))
    if limit:
        files = files[:1]
    use_rules = "--reader" in argv and argv[argv.index("--reader") + 1] == "baseline"
    replay = argv[argv.index("--replay") + 1] if "--replay" in argv else None
    if use_rules:
        import baseline
    elif not replay:
        model_cli.preflight()
    out = {"tag": tag, "set": which, "model": "keyword rules" if use_rules else S["model"], "clients": {}}
    out_path = HERE / "runs" / (("demo-" + tag if replay else "demo") + ".json" if which == "demo" else f"{tag}.json")
    out_path.parent.mkdir(exist_ok=True)
    for f in files:
        client = json.loads(f.read_text())
        if limit:
            client = {**client, "messages": client["messages"][:limit]}
        original = HERE / "runs" / ("demo.json" if which == "demo" else f"{replay}.json") if replay else None
        reader = baseline.reader if use_rules else (replay_reader(replay, client["client"], original) if replay
                                                    else make_reader(tag, client["client"]))
        run = engine.run(client, reader)
        out["clients"][client["client"]] = run_file(run, client)
        out_path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
        print(f"{client['client']}: read {len(client['messages'])} messages")
    print(f"saved {out_path.relative_to(HERE)}")


if __name__ == "__main__":
    main(sys.argv[1:])
