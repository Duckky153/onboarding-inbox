"""The answer key standing in for the AI reader, for the join proof and the page before the real read.

    reader = standin.reader_for(key)    # use as engine.run(client, reader)

It turns the key's labels into exactly the reply shape the AI reader returns, so the engine, the checks and
the follow-ups can be proven on the key before any model call. Only the tests and the stand-in run use it.
"""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
FACTS = {f["id"]: f for f in json.loads((HERE.parent / "facts.json").read_text())["facts"]}


def to_reply_value(f):
    v = f["value"]
    if f["fact"] == "bor.group_numbers":
        line, number = str(v).split(":", 1)
        return f"{line} {number}"
    return v


def reader_for(key):
    def reader(msg, record_view, open_requests):
        mk = key["messages"].get(msg["id"], {})
        facts = []
        for f in mk.get("facts", []):
            el = {"fact": f["fact"], "value": to_reply_value(f), "line": f["line"], "quote": f["text"],
                  "sure": f["sure"], "kind": f["kind"]}
            if f.get("line_end"):
                el["line_end"] = f["line_end"]
            facts.append(el)
        rows = []
        for e in mk.get("employees", []):
            row = {"line": e["line"], "name": e["name"]}
            for k in ("state", "type", "start_date", "email"):
                if e.get(k) is not None:
                    row[k] = e[k]
            rows.append(row)
        questions = [{"line": q["line"], "quote": q["text"], "kind": q["kind"]} for q in mk.get("questions", [])]
        requests = []
        by_group = {}
        for r in open_requests:
            group = "employee_list" if r["label"] == "Team list" else FACTS[r["fact"]].get("ask_group")
            by_group.setdefault(group, []).append(r["id"])
        for a in mk.get("answers", []):
            ids = by_group.get(a["ask"], [])
            if ids:
                requests.append({"request": ids[0], "status": a["status"], "line": a["line"],
                                 "quote": msg["lines"][a["line"] - 1]})
        return {"message_id": msg["id"], "facts": facts, "employees": rows, "questions": questions, "requests": requests}
    return reader


def export_standin():
    """Writes site/data/demo.json from the demo client with the key standing in (the page before the AI read)."""
    import sys
    sys.path.insert(0, str(HERE.parent))
    import engine
    import export
    import onboard
    client = json.loads((HERE.parent / "sample" / "demo" / "D01.json").read_text())
    key = json.loads((HERE / "keys" / "demo" / "D01.json").read_text())
    run = engine.run(client, reader_for(key))
    run["standin"] = True
    onboard.write_demo(export.build_demo(run, client))
    print("site/data/demo.json written with the key standing in")


if __name__ == "__main__":
    export_standin()
