"""The lock holds: once lock.json exists, no locked file may change."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import lock  # noqa: E402


class Lock(unittest.TestCase):
    def test_locked_files_unchanged(self):
        self.assertEqual(lock.verify(), [])

    def test_score_never_uses_the_engine_parser(self):
        src = (pathlib.Path(lock.HERE) / "score.py").read_text()
        for mod in ("parse", "settle", "engine", "read"):
            self.assertNotIn("import " + mod, src)


if __name__ == "__main__":
    unittest.main()
