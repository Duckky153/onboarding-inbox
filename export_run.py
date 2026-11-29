"""Writes the page's data from the saved scored read, with no model call. Sample data build.

    python3 onboard.py export

The demo client is replayed through the engine from its saved AI answers (answers/scored/D01/); a missing answer
stops the export rather than calling a model. The page shows what the current code makes of the AI's saved answers,
with the facts the AI missed marked from recheck.py. The results sheet comes from summaries.py.
"""
import json
import pathlib

import engine
import export
import onboard
import read_set
import summaries

HERE = pathlib.Path(__file__).resolve().parent


def main():
    client = json.loads((HERE / "sample" / "demo" / "D01.json").read_text())
    run = engine.run(client, read_set.replay_reader("scored", "D01", HERE / "runs" / "demo.json"))
    run["standin"] = False
    res = summaries.build()
    misses = res["misses"] if res else None
    onboard.write_demo(export.build_demo(run, client, misses))
    if res:
        (HERE / "site" / "data" / "scores.json").write_text(json.dumps(res["sheet"], indent=1, ensure_ascii=False) + "\n")
        (HERE / "runs" / "demo-misses.json").write_text(json.dumps(misses, indent=1) + "\n")
    print("site/data/demo.json and scores.json written from the saved read")


if __name__ == "__main__":
    main()
