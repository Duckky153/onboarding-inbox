"""Faults found by the final reviews, after the scored read, each as a case that must now come out right.
Made-up messages and a hand-written reader in the shape the AI returns. No model call, no key."""
import datetime as dt
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import engine  # noqa: E402
import read  # noqa: E402
from test_engine import client, fact, msg, reply  # noqa: E402


def run(messages, replies, contact="Ana Ruiz"):
    by = {r["message_id"]: r for r in replies}
    c = client(messages)
    c["contact"] = contact
    return engine.run(c, lambda m, rv, op: by.get(m["id"], reply(m["id"])))


def row(line, name, state=None, type_="w2", email=None):
    r = {"line": line, "name": name, "type": type_}
    if state:
        r["state"] = state
    if email:
        r["email"] = email
    return r


class SignedLetter(unittest.TestCase):
    def notice(self, lines):
        first = msg(["Ana Ruiz will sign. Title: CEO."], who="Ana Ruiz")
        signed = msg(lines, mid="M2", kind="signed_letter", role="service", who="Signing service", date="2026-10-08T09:00")
        return run([first, signed], [
            reply("M1", [fact("bor.signer_name", "Ana Ruiz", 1, "Ana Ruiz will sign."), fact("bor.signer_title", "CEO", 1, "Title: CEO.")]),
            reply("M2", [fact("bor.signed_letter", "received", 1, "All parties have signed.")])])

    def test_someone_else_signed_while_the_signer_is_copied(self):
        r = self.notice(["All parties have signed.", "Signed by Marco Diaz on Oct 8, 2026.", "A copy was sent to Ana Ruiz."])
        self.assertEqual(r["record"].facts["bor.signed_letter"]["state"], "other_signer")

    def test_the_signer_signed_on_another_line(self):
        r = self.notice(["All parties have signed.", "Signed by Ana Ruiz on Oct 8, 2026."])
        self.assertEqual(r["record"].facts["bor.signed_letter"]["state"], "in")

    def test_a_short_name_inside_another_word_is_not_the_signer(self):
        first = msg(["Al will sign. Title: CEO."], who="Ana Ruiz")
        signed = msg(["All parties have signed.", "Signed by Walter Kim."], mid="M2", kind="signed_letter", role="service",
                     who="Signing service", date="2026-10-08T09:00")
        r = run([first, signed], [
            reply("M1", [fact("bor.signer_name", "Al", 1, "Al will sign."), fact("bor.signer_title", "CEO", 1, "Title: CEO.")]),
            reply("M2", [fact("bor.signed_letter", "received", 1, "All parties have signed.")])])
        self.assertEqual(r["record"].facts["bor.signed_letter"]["state"], "other_signer")


class TeamList(unittest.TestCase):
    def test_names_in_passing_on_three_lines_are_not_a_list(self):
        m = msg(["~14 of us, mostly in SF.", "Anika is in Phoenix,", "Rhys is in Seattle,", "and Mia is in Austin."])
        r = run([m], [reply("M1", [fact("audit.w2_count", 14, 1, "~14 of us", sure=False)],
                            rows=[row(2, "Anika", "AZ"), row(3, "Rhys", "WA"), row(4, "Mia", "TX")])])
        x = r["final"]["audit.w2_count"]
        self.assertEqual((x["status"], x["value"]), ("confirm", 14))
        self.assertEqual(r["final"]["audit.employee_list"]["status"], "missing")
        self.assertIn("employee_list", [a["group"] for a in r["record"].requests[0]["asks"]])

    def test_a_list_by_shape_with_columns_or_commas(self):
        for lines in (["Name   City   Type", "Ana Ruiz   Oakland   W-2", "Ben Ode   Berkeley   W-2"],
                      ["ana@x.example, Ana Ruiz, W-2, Oakland", "ben@x.example, Ben Ode, W-2, Berkeley"]):
            m = msg(lines, kind="team_list")
            r = run([m], [reply("M1", rows=[row(2 if len(lines) == 3 else 1, "Ana Ruiz", "CA"),
                                            row(3 if len(lines) == 3 else 2, "Ben Ode", "CA")])])
            self.assertEqual(r["final"]["audit.employee_list"]["status"], "in", lines)
            self.assertEqual(r["final"]["audit.w2_count"]["value"], 2)

    def test_a_city_off_the_place_table_keeps_the_person(self):
        m = msg(["Team:", "Ana Ruiz | SF | W-2 | ana@x.example", "Ben Ode | Oakland | W-2 | ben@x.example",
                 "Mia Chen | Roseville | W-2 | mia@x.example"], kind="team_list")
        r = run([m], [reply("M1", rows=[row(2, "Ana Ruiz", "CA", email="ana@x.example"),
                                        row(3, "Ben Ode", "CA", email="ben@x.example"),
                                        row(4, "Mia Chen", "CA", email="mia@x.example")])])
        self.assertEqual(r["final"]["audit.w2_count"]["value"], 3)
        self.assertTrue(any(x["what"] == "row state" for x in r["steps"][0]["checked"]["refused"]))

    def test_a_list_line_with_no_row_leaves_the_count_to_confirm(self):
        m = msg(["Team:", "Ana Ruiz, SF, W-2", "Ben Ode, Oakland, W-2", "Mia Chen, Berkeley, W-2"], kind="team_list")
        r = run([m], [reply("M1", rows=[row(2, "Ana Ruiz", "CA"), row(3, "Ben Ode", "CA")])])
        self.assertEqual(r["final"]["audit.w2_count"]["status"], "confirm")

    def test_an_unclear_row_does_not_ask_for_the_list_again(self):
        m = msg(["Team:", "Ana Ruiz, SF, W-2", "Ben Ode, SF, W-2", "Mia Chen, Oakland, mia@x.example"], kind="team_list")
        r = run([m], [reply("M1", rows=[row(2, "Ana Ruiz", "CA"), row(3, "Ben Ode", "CA"), row(4, "Mia Chen", "CA", type_="unclear")])])
        groups = [a["group"] for a in r["record"].requests[-1]["asks"]]
        self.assertNotIn("employee_list", groups)
        self.assertEqual(r["final"]["audit.w2_count"]["status"], "confirm")


class Asks(unittest.TestCase):
    def test_title_asked_when_the_name_has_two_answers(self):
        a = msg(["Ana will sign the letter."], who="Ana Ruiz")
        b = msg(["Ben will sign the letter."], mid="M2", who="Ben Ode", date="2026-10-06T09:00")
        r = run([a, b], [reply("M1", [fact("bor.signer_name", "Ana", 1, "Ana will sign")]),
                         reply("M2", [fact("bor.signer_name", "Ben", 1, "Ben will sign")])])
        kinds = [(x["group"], x["kind"]) for x in r["record"].requests[-1]["asks"] if x["group"] == "signer"]
        self.assertEqual(kinds, [("signer", "two"), ("signer", "ask")])

    def test_unsure_title_and_payroll_email_are_asked_again(self):
        m = msg(["Ana Ruiz signs, I think her title is COO?", "Payroll is Jo Park, maybe jo@zentrova.example?"])
        r = run([m], [reply("M1", [fact("bor.signer_name", "Ana Ruiz", 1, "Ana Ruiz signs"),
                                   fact("bor.signer_title", "COO", 1, "her title is COO?", sure=False),
                                   fact("payroll.admin_name", "Jo Park", 2, "Payroll is Jo Park"),
                                   fact("payroll.admin_email", "jo@zentrova.example", 2, "jo@zentrova.example?", sure=False)])])
        groups = [x["group"] for x in r["record"].requests[-1]["asks"]]
        self.assertIn("signer", groups)
        self.assertIn("admin_email", groups)

    def test_a_promised_item_is_not_chased_as_new(self):
        lst = msg(["Team:", "Ana Ruiz, SF, W-2, ana@zentrova.example", "Ben Ode, SF, W-2, "], kind="team_list", who="Ana Ruiz")
        ans = msg(["Ben's email isn't set up yet, I'll send it when it is."], mid="M2", kind="reply", who="Ana Ruiz",
                  date="2026-10-06T09:00")
        by = {"M1": reply("M1", rows=[row(2, "Ana Ruiz", "CA", email="ana@zentrova.example"), row(3, "Ben Ode", "CA")])}

        def reader(m, rv, op):
            if m["id"] == "M2":
                ask = next(o for o in op if o["fact"] == "setup.work_emails")
                return reply("M2", requests=[{"request": ask["id"], "status": "promised", "line": 1,
                                              "quote": "I'll send it when it is."}])
            return by[m["id"]]
        c = client([lst, ans])
        c["contact"] = "Ana Ruiz"
        r = engine.run(c, reader)
        text = " ".join(r["record"].requests[-1]["text"])
        self.assertIn("I'll watch for Ben Ode's work email once it's set up.", text)


class Wording(unittest.TestCase):
    def test_stage_line_before_approve_says_what_happened(self):
        notes = msg(["- Walked them through the cost audit."], kind="call_notes", role="specialist", who="Lucy")
        r = run([notes], [reply("M1", [fact("audit.call_held", "held", 1, "Walked them through the cost audit.")])])
        st = engine.stages(r["final"], 0)
        self.assertNotIn("is next", engine.stage_line(st[0], r["final"]))

    def test_two_line_plan_question_goes_whole(self):
        m = msg(["I think medical renews Feb 1, 2027. Can you check whether", "we should add vision while we're doing this?"])
        out = read.check_reply(reply("M1", questions=[{"line": 1, "quote": "Can you check whether", "kind": "advice"}]), m, [])
        q = out["questions"][0]
        self.assertEqual(q["route"], "Can you check whether we should add vision while we're doing this?")
        self.assertEqual(q["line_end"], 2)

    def test_no_idea_is_not_a_no(self):
        m = msg(["Section 125 doc? No idea if we have one."])
        val, why = read.check_fact(fact("payroll.section125", "no", 1, "No idea if we have one."), m, dt.date(2026, 10, 5))
        self.assertIsNone(val)

    def test_type_and_hedge_words_need_whole_words(self):
        self.assertFalse(read.hedged("British team of 12"))
        self.assertTrue(read.hedged("12ish of us"))
        self.assertFalse(read.word_in("pt", "lisbon, portugal"))



class SecondRound(unittest.TestCase):
    """Cases the second round of final reviews proved."""

    def signed(self, lines, signer="Ana Ruiz", sender="Signing service"):
        import settle
        return settle.signed_by({"lines": lines, "from_name": sender}, signer)

    def test_someone_else_signed_in_the_same_phrase(self):
        self.assertFalse(self.signed(["Signed by Marco Diaz and copied to Ana Ruiz."]))
        self.assertFalse(self.signed(["Signed by Marco Diaz on behalf of Ana Ruiz"]))
        self.assertFalse(self.signed(["Signed by Ana Lopez on Oct 8, 2026."]))
        self.assertFalse(self.signed(["Marco signed the BOR letter this morning."], sender="Ana Ruiz"))

    def test_the_signer_signed(self):
        self.assertTrue(self.signed(["All parties have signed.", "Signed by Ana Ruiz on Oct 8, 2026."]))
        self.assertTrue(self.signed(["Signed it this morning."], sender="Ana Ruiz"))
        self.assertTrue(self.signed(["Signed by Nikhil Sato on Nov 19, 2026."], signer="Nikhil"))

    def test_names_with_commas_in_prose_are_not_a_list(self):
        m = msg(["~14 of us, mostly in SF.", "Anika, our designer, is in Phoenix.", "Rhys, who runs eng, is in Seattle."])
        r = run([m], [reply("M1", [fact("audit.w2_count", 14, 1, "~14 of us", sure=False)],
                            rows=[row(2, "Anika", "AZ"), row(3, "Rhys", "WA")])])
        self.assertEqual(r["final"]["audit.employee_list"]["status"], "missing")
        self.assertEqual(r["final"]["audit.w2_count"]["value"], 14)

    def test_two_rows_against_a_stated_fourteen_are_not_the_list(self):
        m = msg(["~14 of us.", "Anika - design - Phoenix", "Rhys - eng - Seattle"])
        r = run([m], [reply("M1", [fact("audit.w2_count", 14, 1, "~14 of us", sure=False)],
                            rows=[row(2, "Anika", "AZ"), row(3, "Rhys", "WA")])])
        self.assertEqual(r["final"]["audit.employee_list"]["status"], "missing")

    def test_a_promise_covers_only_the_names_it_mentions(self):
        lst = msg(["Team:", "Ana Ruiz, SF, W-2, ana@zentrova.example", "Ben Ode, SF, W-2, ", "Mia Chen, SF, W-2, "],
                  kind="team_list", who="Ana Ruiz")
        ans = msg(["Ben's email isn't set up yet, I'll send it when it is."], mid="M2", kind="reply", who="Ana Ruiz",
                  date="2026-10-06T09:00")
        rows = [row(2, "Ana Ruiz", "CA", email="ana@zentrova.example"), row(3, "Ben Ode", "CA"), row(4, "Mia Chen", "CA")]

        def reader(m, rv, op):
            if m["id"] == "M2":
                ask = next(o for o in op if o["fact"] == "setup.work_emails")
                return reply("M2", requests=[{"request": ask["id"], "status": "promised", "line": 1,
                                              "quote": "I'll send it when it is."}])
            return reply("M1", rows=rows)
        c = client([lst, ans])
        c["contact"] = "Ana Ruiz"
        text = " ".join(engine.run(c, reader)["record"].requests[-1]["text"])
        self.assertIn("I'll watch for Ben Ode's work email once it's set up.", text)
        self.assertIn("Could you send Mia Chen's work email once it's set up?", text)

    def test_a_plan_question_one_line_off_still_reaches_the_broker_whole(self):
        m = msg(["Separate question. Her partner freelances.", "Can she be added to our medical plan?"])
        out = read.check_reply(reply("M1", questions=[{"line": 1, "quote": "Can she be added to our medical plan?",
                                                       "kind": "advice"}]), m, [])
        self.assertEqual(out["questions"][0]["route"], "Can she be added to our medical plan?")
        self.assertEqual(out["questions"][0]["line"], 2)

    def test_a_plan_question_goes_from_the_start_of_its_sentence(self):
        m = msg(["Can we move the plans before renewal? Also, should we", "switch to a plan with a smaller deductible?"])
        q = read.whole_question(m, 2, "switch to a plan with a smaller deductible?")
        self.assertEqual(q["route"], "Also, should we switch to a plan with a smaller deductible?")

    def test_a_statement_is_not_carried_into_the_next_question(self):
        m = msg(["We want to look at richer plans this year.", "When do you need the census by?"])
        self.assertEqual(read.whole_question(m, 1, "We want to look at richer plans this year.")["route"],
                         "We want to look at richer plans this year.")

    def test_the_asker_is_found_by_whole_name(self):
        import followup
        c = client([msg(["Asked (via Anastasia): should we add dental?"], kind="call_notes", role="specialist", who="Lucy")])
        self.assertIsNone(followup.asker_of({"msg": "M1", "line": 1}, c, ["Ana Ruiz"]))


class Verifiers(unittest.TestCase):
    """Cases the verifiers proved after the second round."""

    def routed(self, lines, questions):
        r = run([msg(lines)], [reply("M1", questions=questions)])
        return [(q["to"], q.get("route") or q["quote"]) for q in r["record"].questions]

    def test_two_plan_questions_on_one_line_both_reach_the_broker(self):
        got = self.routed(["Should we add dental this year? And can my partner join our medical plan?"],
                          [{"line": 1, "quote": "Should we add dental this year?", "kind": "advice"},
                           {"line": 1, "quote": "And can my partner join our medical plan?", "kind": "advice"}])
        self.assertEqual(len(got), 2)

    def test_a_setup_question_beside_a_plan_question_stays_with_the_specialist(self):
        got = self.routed(["Is the HSA plan right for us? When do ID cards arrive?"],
                          [{"line": 1, "quote": "Is the HSA plan right for us?", "kind": "advice"},
                           {"line": 1, "quote": "When do ID cards arrive?", "kind": "setup"}])
        self.assertIn(("specialist", "When do ID cards arrive?"), got)
        self.assertEqual([t for t, _ in got].count("broker"), 1)

    def test_the_same_question_twice_counts_once(self):
        got = self.routed(["Quick one: should we", "add vision?"],
                          [{"line": 1, "quote": "should we", "kind": "unsure"},
                           {"line": 2, "quote": "add vision?", "kind": "advice"}])
        self.assertEqual(len(got), 1)

    def test_two_name_lines_with_no_count_type_or_email_are_not_a_list(self):
        m = msg(["Anika - design - Phoenix", "Rhys - eng - Seattle"])
        r = run([m], [reply("M1", rows=[{"line": 1, "name": "Anika", "state": "AZ"}, {"line": 2, "name": "Rhys", "state": "WA"}])])
        self.assertEqual(r["final"]["audit.employee_list"]["status"], "missing")

    def test_routes_stop_at_the_sentence_and_skip_greetings_and_markers(self):
        self.assertEqual(read.whole_question(msg(["Two things. Our CFO wants to know",
                                                  "if we should switch carriers. Also what's the census deadline?"]),
                                             1, "Our CFO wants to know")["route"],
                         "Our CFO wants to know if we should switch carriers.")
        self.assertEqual(read.whole_question(msg(["Hi Lucy,", "Is the HSA plan right for us?"]), 2,
                                             "Is the HSA plan right for us?")["route"], "Is the HSA plan right for us?")
        self.assertEqual(read.whole_question(msg(["- Liesl asked: can we keep the current carrier?"]), 1,
                                             "can we keep the current carrier?")["route"],
                         "Liesl asked: can we keep the current carrier?")

    def test_pt_in_a_place_name_is_not_a_type(self):
        self.assertFalse(read.type_word_in("pt", "xenia koval, lisbon pt, contractor"))
        self.assertTrue(read.type_word_in("pt", "ana ruiz, sf, pt, ana@x.example"))

if __name__ == "__main__":
    unittest.main()
