"""The publish scan: refuses a public file that holds a private word, a dash, or wording the build's rules forbid.

    python3 tests/publish_scan.py <folder> <private list>

Run by publish.sh on the public copy before any push, and by the tests on the build's public files.
The private list itself is never published.
"""
import json
import pathlib
import re
import sys

SKIP_SUFFIXES = {".png", ".jpg", ".woff2", ".woff", ".ttf", ".ico", ".pdf"}
DASH_OK = ("Day 0\u20132", "Day 2\u20133")


def boundary(word, cs):
    return re.compile(r"(?<![A-Za-z0-9])" + re.escape(word) + r"(?![A-Za-z0-9])", 0 if cs else re.I)


def allowed_for(rel, allow):
    out = []
    for key, words in allow.items():
        if rel == key or (key.endswith("/") and rel.startswith(key)) or rel.endswith("/" + key):
            out += words
    return out


def scan_text(rel, text, cfg, checks=None):
    """Every problem in one public file, as strings."""
    bad = []
    ok = allowed_for(rel, cfg.get("allow", {}))
    is_code = rel.endswith(".py") or rel.startswith("tests/")
    code_ok = set(cfg.get("code_ok", [])) if is_code else set()
    low = text.lower()
    for w in cfg.get("words", []):
        if w.lower() in low and w not in ok and w not in code_ok:
            bad.append(f"{rel}: {w}")
    for w in cfg.get("code_ok", []):
        if not is_code and w.lower() in low and w not in ok:
            bad.append(f"{rel}: {w}")
    for w in cfg.get("whole", []):
        if boundary(w, False).search(text) and w not in ok:
            bad.append(f"{rel}: {w} (whole word)")
    for w in cfg.get("whole_cs", []):
        if boundary(w, True).search(text) and w not in ok:
            bad.append(f"{rel}: {w} (whole word)")
    for w, cap in cfg.get("max_count", {}).get(rel, {}).items():
        n = len(boundary(w, False).findall(text))
        if n > cap:
            bad.append(f"{rel}: {w} appears {n} times (at most {cap})")
    pat = cfg.get("phone_pattern")
    if pat:
        for m in re.finditer(pat, text):
            if not m.group(0).replace(".", "-").replace(" ", "-").startswith(cfg.get("phone_ok_prefix", "555-01")):
                bad.append(f"{rel}: a phone number outside 555-0100 to 555-0199")
                break
    stripped = text
    for keep in DASH_OK:
        stripped = stripped.replace(keep, "")
    if "\u2014" in stripped or "\u2013" in stripped:
        bad.append(f"{rel}: a long dash")
    if checks:
        bad += general_checks(rel, text, checks, cfg.get("prose_fail", []))
    return bad


def general_checks(rel, text, checks, extra=()):
    """The general wording checks, on prose and visible files (never on the font license or style sheets)."""
    bad = []
    prose = rel.endswith(".md") or rel.startswith("site/") or rel in checks.get("visible_files", [])
    if not prose or rel.endswith((".css", "OFL.txt")):
        return bad
    for w in list(checks.get("hard_fail", [])) + list(extra):
        if boundary(w, False).search(text):
            bad.append(f"{rel}: {w} (wording)")
    for w in checks.get("hard_fail_cs", []):
        if boundary(w, True).search(text):
            bad.append(f"{rel}: {w} (wording)")
    for w in checks.get("british", []):
        if boundary(w, False).search(text):
            bad.append(f"{rel}: {w} (British spelling)")
    for m in re.finditer(r"(?<![A-Za-z])live(?![A-Za-z])", text, re.I):
        around = text[max(0, m.start() - 30):m.end()]
        if "plans live" not in around:
            bad.append(f"{rel}: live (wording)")
            break
    if rel.endswith(".md") or rel.startswith("site/"):
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            s = sentence.lower()
            if re.search(r"\b(reviewer|reader|checker)s?\b", s) and not re.search(r"\bai\b", s):
                bad.append(f"{rel}: reviewer, reader or checker without AI: {sentence[:60]}")
            if re.search(r"\b(spine|your team|the team(?! list)|specialists)\b", s) and re.search(
                    r"\b(lacks|missing|gap|doesn't have|manual|behind|slow|needs)\b", s):
                bad.append(f"{rel}: a 'missing' frame near the team: {sentence[:60]}")
            if re.search(r"\b(spine's|your|our) (clients|customers)\b", s):
                bad.append(f"{rel}: clients or customers after a possessive: {sentence[:60]}")
    return bad


def scan_folder(root, cfg, checks=None):
    root = pathlib.Path(root)
    bad = []
    for f in sorted(root.rglob("*")):
        if not f.is_file() or ".git" in f.parts or f.suffix in SKIP_SUFFIXES:
            continue
        bad += scan_text(str(f.relative_to(root)), f.read_text(errors="ignore"), cfg, checks)
    return bad


def main(argv):
    root, private = argv[1], argv[2]
    cfg = json.loads(pathlib.Path(private).read_text())
    checks_path = pathlib.Path(root) / "checks.json"
    checks = json.loads(checks_path.read_text()) if checks_path.exists() else None
    bad = scan_folder(root, cfg, checks)
    if bad:
        print("Refusing: private words or banned wording in the public files:", *bad[:200], sep="\n  ")
        return 1
    print("publish scan: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
