"""Tests of the engine's rules, each with a case that passes and one that breaks. No model call, no key."""
import datetime as dt
import json
import pathlib
import re
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import engine  # noqa: E402
import parse  # noqa: E402
import read  # noqa: E402

CHECKS = json.loads((ROOT / "checks.json").read_text())
FACTS = json.loads((ROOT / "facts.json").read_text())


def msg(lines, mid="M1", kind="kickoff", role="client", date="2026-10-05T09:00", who="Ilse Varga"):
    return {"id": mid, "kind": kind, "channel": "call_notes" if kind == "call_notes" else "email", "from_name": who,
            "from_email": "x@zentrova.example", "role": role, "to": "you", "cc": [], "date": date, "subject": "s",
            "attachments": [], "lines": lines}


def client(messages):
    return {"client": "T01", "set": "practice", "note": "Sample data.", "company": "Zentrova", "domain": "zentrova.example",
            "day0": "2026-10-05", "contact": "Ilse Varga", "specialist": "Lucy", "messages": messages}


def reply(mid, facts=(), rows=(), questions=(), requests=()):
    return {"message_id": mid, "facts": list(facts), "employees": list(rows), "questions": list(questions), "requests": list(requests)}


def fact(fid, value, line, quote, sure=True, kind="new"):
    return {"fact": fid, "value": value, "line": line, "quote": quote, "sure": sure, "kind": kind}


def run_with(messages, replies):
    by = {r["message_id"]: r for r in replies}
    return engine.run(client(messages), lambda m, rv, op: by.get(m["id"], reply(m["id"])))


class Quotes(unittest.TestCase):
    def test_word_for_word(self):
        self.assertTrue(parse.quote_in_line("Renews in Jan", "We're on X. Renews in Jan, I think."))
        self.assertFalse(parse.quote_in_line("renews in jan", "We're on X. Renews in Jan, I think."))
        self.assertTrue(parse.quote_in_line("SF", "everyone is in SF"))

    def test_value_must_be_in_quote(self):
        m = msg(["We are about 12 people."])
        out = read.check_reply(reply("M1", [fact("audit.w2_count", 14, 1, "about 12 people")]), m, [])
        self.assertEqual(out["facts"], [])
        self.assertEqual(out["refused"][0]["why"], "count out of range or not in the quote")

    def test_shape_broken(self):
        with self.assertRaises(read.Broken):
            read.check_reply({"message_id": "M1", "facts": []}, msg(["x"]), [])


class Dates(unittest.TestCase):
    ref = dt.date(2026, 11, 16)

    def check(self, text, want, bare=False):
        found, b = parse.dates_in(text, self.ref)
        self.assertIn(dt.date.fromisoformat(want), found, text)
        self.assertEqual(b, bare, text)

    def test_formats(self):
        for text in ("3/1/27", "03/01/2027", "March 1st", "1 Mar 2027", "2027-03-01", "Mar 1", "first of March"):
            self.check(text, "2027-03-01")

    def test_bare_month(self):
        self.check("Renews in Jan, I think.", "2027-01-01", bare=True)

    def test_relative(self):
        self.check("starting next Friday", "2026-11-20")
        self.check("we renew the 1st", "2026-12-01")


class Settling(unittest.TestCase):
    def test_unsure_then_firm_replaces(self):
        r = run_with([msg(["Renews in Jan, I think."]), msg(["Renewal effective 02/01/2027"], "M2", date="2026-10-05T12:00")],
                     [reply("M1", [fact("audit.renewal_date", "2027-01-01", 1, "Renews in Jan", sure=False)]),
                      reply("M2", [fact("audit.renewal_date", "2027-02-01", 1, "02/01/2027")])])
        x = r["final"]["audit.renewal_date"]
        self.assertEqual((x["status"], x["value"], x["was"]), ("in", "2027-02-01", "2027-01-01"))

    def test_two_firm_answers_pick_neither(self):
        r = run_with([msg(["Payroll is Ana."]), msg(["Payroll is Bo."], "M2", date="2026-10-06T09:00", who="Bo Dahl")],
                     [reply("M1", [fact("payroll.admin_name", "Ana", 1, "Ana")]),
                      reply("M2", [fact("payroll.admin_name", "Bo", 1, "Bo")])])
        x = r["final"]["payroll.admin_name"]
        self.assertEqual(x["status"], "two")

    def test_correction_replaces(self):
        r = run_with([msg(["Payroll is Ana."]), msg(["Actually payroll is Bo now."], "M2", date="2026-10-06T09:00")],
                     [reply("M1", [fact("payroll.admin_name", "Ana", 1, "Ana")]),
                      reply("M2", [fact("payroll.admin_name", "Bo", 1, "Bo", kind="correction")])])
        self.assertEqual(r["final"]["payroll.admin_name"]["value"], "Bo")

    def test_not_sure_is_held_and_never_asked(self):
        r = run_with([msg(["Section 125? not sure we have one"])],
                     [reply("M1", [fact("payroll.section125", "not sure", 1, "not sure")])])
        self.assertEqual(r["final"]["payroll.section125"]["status"], "held")
        asks = [a["group"] for f in r["record"].requests for a in f["asks"]]
        self.assertNotIn("section125", asks)

    def test_count_from_list(self):
        lines = ["list:", "Ana Ruiz, CA, W-2, ana@zentrova.example", "Bo Dahl, CA, W-2, bo@zentrova.example",
                 "Cy Moss, OR, contractor, cy@zentrova.example"]
        rows = [{"line": 2, "name": "Ana Ruiz", "state": "CA", "type": "w2", "email": "ana@zentrova.example"},
                {"line": 3, "name": "Bo Dahl", "state": "CA", "type": "w2", "email": "bo@zentrova.example"},
                {"line": 4, "name": "Cy Moss", "state": "OR", "type": "contractor", "email": "cy@zentrova.example"}]
        r = run_with([msg(lines, kind="team_list")], [reply("M1", rows=rows)])
        self.assertEqual(r["final"]["audit.w2_count"]["value"], 2)
        self.assertEqual(r["final"]["payroll.work_states"]["value"], ["CA"])


class Stages(unittest.TestCase):
    def test_no_tick_without_closing_event(self):
        r = run_with([msg(["x"])], [reply("M1")])
        self.assertTrue(all(s["status"] != "done" for s in engine.stages(r["final"], 99)))

    def test_audit_call_only_from_call_notes(self):
        m = msg(["Walked them through the cost audit."], kind="kickoff")
        out = read.check_reply(reply("M1", [fact("audit.call_held", "held", 1, "cost audit")]), m, [])
        self.assertEqual(out["facts"], [])
        m2 = msg(["- Walked them through the cost audit."], kind="call_notes", role="specialist")
        out2 = read.check_reply(reply("M1", [fact("audit.call_held", "held", 1, "cost audit")]), m2, [])
        self.assertEqual(len(out2["facts"]), 1)


class Followups(unittest.TestCase):
    def test_only_after_a_client_day(self):
        notes = msg(["- quick call"], kind="call_notes", role="specialist", who="Lucy")
        r = run_with([notes], [reply("M1")])
        self.assertEqual(r["record"].requests, [])

    def test_followup_is_fixed_sentences_only(self):
        r = run_with([msg(["Should we add vision?", "We have 3 people."])],
                     [reply("M1", [fact("audit.w2_count", 3, 2, "3 people")],
                            questions=[{"line": 1, "quote": "Should we add vision?", "kind": "advice"}])])
        text = r["record"].requests[0]["text"]
        keys = ("ask", "confirm", "ask_many", "ask_title", "ask_title_unknown", "promised", "promised_many")
        fixed = {f.get(k) for f in FACTS["facts"] for k in keys} | set(FACTS["followup"].values())
        fixed |= {v for f in FACTS["facts"] for v in f.get("confirm_values", {}).values()}
        pattern = [re.compile("^" + re.escape(s).replace(r"\{", "{").replace(r"\}", "}").replace("{value}", ".+")
                              .replace("{name}", ".+").replace("{names}", ".+").replace("{line}", ".+").replace("{documents}", ".+")
                              .replace("{phrase}", ".+").replace("{a}", ".+").replace("{b}", ".+") + "$") for s in fixed if s]
        for line in text:
            body = re.sub(r"^\d+\. ", "", line)
            if not body or body in ("Lucy",):
                continue
            self.assertTrue(any(p.match(body) for p in pattern), body)
        self.assertNotIn("vision", " ".join(text).lower())
        self.assertIn(FACTS["followup"]["broker_you"], text)


class Wording(unittest.TestCase):
    def lines(self):
        out = []
        for f in FACTS["facts"]:
            out += [f["label"]] + [f.get(k) for k in ("ask", "confirm", "ask_many", "ask_title", "ask_title_unknown",
                                                      "promised", "promised_many") if f.get(k)]
            out += list(f.get("confirm_values", {}).values())
        out += list(FACTS["followup"].values())

        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k != "note":
                        walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
            elif isinstance(o, str):
                out.append(o)
        walk(json.loads((ROOT / "wording.json").read_text()))
        walk({k: v for k, v in json.loads((ROOT / "chrome.json").read_text()).items() if not k.endswith("url")})
        return out

    def test_public_list_on_every_fixed_line(self):
        bad = []
        for line in self.lines():
            text = line
            for ex in CHECKS["exempt"]:
                text = text.replace(ex, "")
            for group, words in CHECKS["field"].items():
                for w in words:
                    rx = re.escape(w) if not w[0].isalnum() else r"(?<![A-Za-z])" + re.escape(w) + r"(?![A-Za-z])"
                    if re.search(rx, text, re.I):
                        bad.append(f"{w!r} in {line!r}")
        self.assertEqual(bad, [])

    def test_labels_fit(self):
        for f in FACTS["facts"]:
            self.assertLessEqual(len(f["label"]), 16, f["label"])


class Boundaries(unittest.TestCase):
    def test_no_network_in_engine_or_page(self):
        for name in ("engine.py", "settle.py", "read.py", "parse.py", "followup.py", "export.py", "check_keys.py"):
            src = (ROOT / name).read_text()
            for mod in ("smtplib", "requests", "urllib.request", "http.client", "socket"):
                self.assertNotIn("import " + mod, src, name)
        app = (ROOT / "site" / "app.js").read_text()
        self.assertEqual(re.findall(r'fetch\(\s*"(?!data/)', app), [])

    def test_no_browser_storage(self):
        app = (ROOT / "site" / "app.js").read_text()
        for w in ("localStorage", "sessionStorage", "indexedDB", "document.cookie"):
            self.assertNotIn(w, app)

    def test_keys_never_opened_by_deciding_files(self):
        for name in ("engine.py", "settle.py", "read.py", "parse.py", "followup.py", "export.py", "onboard.py"):
            src = (ROOT / name).read_text()
            hits = re.findall(r"tests/|['\"]keys['\"]|/\s*['\"]keys", src)
            self.assertEqual(hits, [], name)

    def test_check_keys_is_independent(self):
        src = (ROOT / "check_keys.py").read_text()
        for mod in ("parse", "settle", "engine", "read"):
            self.assertIsNone(re.search(r"^\s*(import|from) " + mod + r"\b", src, re.M), mod)


if __name__ == "__main__":
    unittest.main()
