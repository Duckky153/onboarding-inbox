"""The publish scan, run by the tests on exactly the files publish.sh makes public, so a private word or a banned
phrase fails here before publish time. Needs the private list (local/private-words.json) and publish.sh, which stay
in the build folder; in the public copy this test has nothing to run and is skipped."""
import json
import pathlib
import re
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import publish_scan  # noqa: E402

RENAMED = {"public/pages.yml": ".github/workflows/pages.yml", "public/gitignore": ".gitignore"}


def public_files():
    text = (ROOT / "publish.sh").read_text()
    names = lambda var: re.search(var + r'="([^"]*)"', text, re.S).group(1).split()
    out = {}
    for f in names("TOP"):
        out[f] = ROOT / f
    for d in names("DIRS") + ["site"]:
        for p in (ROOT / d).rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store" and p.name != "film.js":
                out[str(p.relative_to(ROOT))] = p
    for f in names("SHOTS"):
        out["screenshots/" + f] = ROOT / "screenshots" / f
    for src, dst in RENAMED.items():
        out[dst] = ROOT / src
    return out


class PublishScan(unittest.TestCase):
    def test_public_files_pass_the_scan(self):
        private = ROOT / "local" / "private-words.json"
        if not private.exists() or not (ROOT / "publish.sh").exists():
            self.skipTest("the private list and publish.sh stay in the build folder")
        cfg = json.loads(private.read_text())
        checks = json.loads((ROOT / "checks.json").read_text())
        bad = []
        for rel, path in sorted(public_files().items()):
            if path.suffix in publish_scan.SKIP_SUFFIXES:
                continue
            bad += publish_scan.scan_text(rel, path.read_text(errors="ignore"), cfg, checks)
        self.assertEqual(bad, [], "\n" + "\n".join(bad))


if __name__ == "__main__":
    unittest.main()
