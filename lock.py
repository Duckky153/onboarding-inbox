"""The lock: fingerprints every file that decides a fact, a follow-up, a number or a printed sentence, before the one
scored read. Sample data build.

    python3 lock.py seal        # writes lock.json (run once, right before the scored read, then commit)
    python3 lock.py verify      # fails if any locked file changed since the seal
    python3 lock.py add-scored  # adds the scored messages' and keys' fingerprints (when they are brought in)
    python3 lock.py add-read    # fingerprints the locked runs and the saved AI answers
    python3 lock.py record <file> "<why>"   # a change after the scored read: logged with both fingerprints
"""
import hashlib
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
LOCKED = ["engine.py", "settle.py", "read.py", "parse.py", "followup.py", "export.py", "onboard.py", "lock.py",
          "read_set.py", "model_cli.py", "score.py", "summaries.py", "baseline.py", "check_keys.py", "facts.json",
          "wording.json", "sentences.json", "checks.json", "settings.json", "prompts/instructions-v2.txt",
          "tests/LABELING.md", "tests/standin.py", "sample/demo/D01.json", "tests/keys/demo/D01.json"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seal():
    lock = {"note": "Fingerprints taken before the scored read. A test fails if any of these files changes.",
            "files": {p: sha(HERE / p) for p in LOCKED}}
    try:
        lock["commit_before"] = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=HERE, capture_output=True,
                                               text=True).stdout.strip()
    except OSError:
        pass
    (HERE / "lock.json").write_text(json.dumps(lock, indent=1) + "\n")
    print(f"lock.json: {len(lock['files'])} files sealed")


def add_scored():
    lock = json.loads((HERE / "lock.json").read_text())
    lock["scored"] = {str(p.relative_to(HERE)): sha(p) for p in sorted((HERE / "sample" / "scored").glob("*.json"))
                      + sorted((HERE / "tests" / "keys" / "scored").glob("*.json"))}
    (HERE / "lock.json").write_text(json.dumps(lock, indent=1) + "\n")
    print(f"lock.json: {len(lock['scored'])} scored files added")


def add_read():
    """Fingerprints the locked code's runs and the saved AI answers, so a change to the read's own output shows.
    Taken after the final reviews; the locked code reproduces these runs from these answers."""
    lock = json.loads((HERE / "lock.json").read_text())
    files = [HERE / "runs" / f for f in ("scored.json", "repeat.json", "rules-scored.json", "demo.json")]
    files += sorted((HERE / "answers" / "scored").rglob("*.json")) + sorted((HERE / "answers" / "repeat").rglob("*.json"))
    lock["read"] = {str(f.relative_to(HERE)): sha(f) for f in files}
    (HERE / "lock.json").write_text(json.dumps(lock, indent=1) + "\n")
    print(f"lock.json: {len(lock['read'])} files of the read fingerprinted")


def record(f, why):
    lock = json.loads((HERE / "lock.json").read_text())
    log = lock.setdefault("changed_after_read", [])
    prev = next((e["new"] for e in reversed(log) if e["file"] == f), lock["files"].get(f))
    log.append({"file": f, "old": prev, "new": sha(HERE / f), "why": why})
    (HERE / "lock.json").write_text(json.dumps(lock, indent=1) + "\n")
    print(f"lock.json: change to {f} recorded")


def verify():
    """Every locked file is as sealed, or as last recorded in the after-read change log."""
    p = HERE / "lock.json"
    if not p.exists():
        return []
    lock = json.loads(p.read_text())
    latest = {}
    for e in lock.get("changed_after_read", []):
        latest[e["file"]] = e["new"]
    # every sealed file, every scored file, and every file logged after the read (new files included)
    expected = {**lock["files"], **lock.get("scored", {}), **lock.get("read", {}), **latest}
    bad = [f for f, h in expected.items() if not (HERE / f).exists() or sha(HERE / f) != latest.get(f, h)]
    return bad


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "verify"
    if cmd == "seal":
        seal()
    elif cmd == "add-scored":
        add_scored()
    elif cmd == "add-read":
        add_read()
    elif cmd == "record":
        record(argv[2], argv[3])
    else:
        bad = verify()
        lock = json.loads((HERE / "lock.json").read_text()) if (HERE / "lock.json").exists() else {}
        changed = sorted({e["file"] for e in lock.get("changed_after_read", [])})
        if bad:
            print("lock: CHANGED with no record: " + ", ".join(bad))
        elif changed:
            print(f"lock: every locked file is as sealed, except {len(changed)} changed after the read, each logged "
                  f"in lock.json: " + ", ".join(changed))
        else:
            print("lock: every locked file is as sealed")
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
