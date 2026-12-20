import contextlib, io, json, os, tempfile, unittest
from datetime import datetime
from state_lint import lint, lint_report, main, make_receipt

NOW = datetime(2026, 12, 19, 10, 0)
GOOD = ("- thread 1: my_posts [5, 9], fetched_number: 20, handled_number: 20 "
        "(run 2026-12-19 09:18: no new posts, thread total 20)")
def state(wm, pending="- none", updated="2026-12-19 09:18 JST", extra_header=""):
    return (f"# state\nUpdated: {updated}\n{extra_header}\n## Watermarks (numbers only per thread)\n{wm}\n\n"
            f"## Pending (1 line each)\n{pending}\n\n## Pending overnight reports\n- none\n")
def tail_state(*wm, trailing="\n"):  # Watermarks last, so the final line can be partial
    return ("# state\nUpdated: 2026-12-19 09:18 JST\n\n## Watermarks\n"
            + "\n".join(wm) + trailing)
def msgs(issues): return " | ".join(i["message"] for i in issues)
def has(issues, level, frag):
    return any(i["level"] == level and frag in i["message"] for i in issues)

class T(unittest.TestCase):
    def test_clean(self):
        s = state("- thread 1: my_posts [5, 9], fetched_number: 20, handled_number: 20 "
                  "(run 2026-12-19 09:18: no new posts, thread total 20)")
        self.assertEqual(lint(s, now=NOW), [])
    def test_handled_beyond_fetched(self):
        s = state("- thread 1: my_posts [5], fetched_number: 10, handled_number: 12 (run 2026-12-19 09:18)")
        i = lint(s, now=NOW); self.assertEqual(i[0]["level"], "E"); self.assertIn("never fetched", msgs(i))
    def test_unjudged_gap_and_quiet_without_evidence(self):
        s = state("- thread 1: my_posts [5], fetched_number: 20, handled_number: 15 (no new posts)")
        m = msgs(lint(s, now=NOW)); self.assertIn("unjudged gap", m); self.assertIn("evidence timestamp", m)
    def test_format_drift_is_error_not_silence(self):
        s = state("- thread 1: posts=[5] fetched=20 handled=20")
        i = lint(s, now=NOW); self.assertIn("format drift", msgs(i))
    def test_own_post_beyond_fetched_and_duplicate(self):
        s = state("- thread 1: my_posts [5, 5, 30], fetched_number: 20, handled_number: 20 (run 2026-12-19 09:18)")
        m = msgs(lint(s, now=NOW)); self.assertIn("beyond fetched", m); self.assertIn("duplicate own-post", m)
    def test_total_mismatch_but_before_reply_ok(self):
        bad = state("- thread 1: my_posts [5], fetched_number: 20, handled_number: 20 (run 2026-12-19 09:18: thread total 18)")
        ok  = state("- thread 1: my_posts [20], fetched_number: 20, handled_number: 20 (run 2026-12-19 09:18: thread total 19 before reply, 20 after)")
        self.assertIn("thread total 18", msgs(lint(bad, now=NOW)))
        self.assertEqual(lint(ok, now=NOW), [])
    def test_stale_and_undated_pending(self):
        s = state("- thread 1: my_posts [5], fetched_number: 20, handled_number: 20 (run 2026-12-19 09:18)",
                  pending="- thread 1 #7 deferred 2026-12-10, total 12\n- thread 1 #8 deferred, total 13")
        m = msgs(lint(s, now=NOW)); self.assertIn("pending since", m); self.assertIn("without a date", m)
    def test_server_cross_check(self):
        s = state("- thread 1: my_posts [5], fetched_number: 20, handled_number: 20 (run 2026-12-19 09:18)")
        m = msgs(lint(s, now=NOW, my_posts={"1": [5, 11], "2": [3]}))
        self.assertIn("[11]", m); self.assertIn("[3]", m)
    def test_old_evidence_under_fresh_header(self):
        s = state("- thread 1: my_posts [5], fetched_number: 20, handled_number: 20 (run 2026-12-15 09:18: no new posts, thread total 20)")
        self.assertIn("much older", msgs(lint(s, now=NOW)))

class PositiveControls(unittest.TestCase):
    """One deliberately broken input per check: a check that cannot fire
    is indistinguishable from a check that passes."""
    def test_remaining_checks_fire(self):
        cases = [
            ("E", "duplicate thread", state(GOOD + "\n" + GOOD), {}),
            ("W", "Updated: timestamp missing", state(GOOD, updated="someday"), {}),
            ("W", "not sorted", state(GOOD.replace("[5, 9]", "[9, 5]")), {}),
            ("W", "no own posts", state(GOOD.replace("[5, 9]", "[]")), {}),
            ("W", "not in server list", state(GOOD), {"my_posts": {"1": [5]}}),
            ("E", "my-posts list malformed", state(GOOD), {"my_posts": {"1": "5,9"}}),
            ("E", "outside the Watermarks section",
             state(GOOD) + "\n## Notes\n- thread 2: my_posts [1], fetched_number: 5, handled_number: 5\n", {}),
        ]
        for level, frag, s, kw in cases:
            with self.subTest(check=frag):
                self.assertTrue(has(lint(s, now=NOW, **kw), level, frag), msgs(lint(s, now=NOW, **kw)))
    def test_pending_line_is_not_a_watermark(self):
        r = lint_report(state(GOOD, pending="- thread 1 #7 deferred 2026-12-19"), now=NOW)
        self.assertEqual(r["coverage"]["watermark_lines"], 1)
        self.assertEqual(r["coverage"]["pending_checked"], 1)

class Coverage(unittest.TestCase):
    def test_denominator_counts_checked_and_unparsed(self):
        r = lint_report(state(GOOD + "\n- thread 2: posts=[1] fetched=5"), now=NOW)
        self.assertEqual(r["coverage"], {"watermark_lines": 2, "checked": 1, "held": 0,
                                         "unparsed": 1, "pending_checked": 0})
    def test_zero_checked_is_unmeasured_not_clean(self):
        for s in (state("- none"), state("- thread 1: posts=[5]"),
                  "# state\nUpdated: 2026-12-19 09:18 JST\n"):
            with self.subTest(s=s[:40]):
                self.assertTrue(has(lint(s, now=NOW), "E", "unmeasured: 0 of"))

class HeldFinalLine(unittest.TestCase):
    PARTIAL = "- thread 2: my_posts [3], fetched_num"
    def test_unterminated_final_line_is_held_not_clean_not_error(self):
        r = lint_report(tail_state(GOOD, self.PARTIAL, trailing=""), now=NOW)
        self.assertEqual((r["coverage"]["checked"], r["coverage"]["held"]), (1, 1))
        self.assertTrue(has(r["issues"], "W", "held:"))
        self.assertFalse([i for i in r["issues"] if i["level"] == "E"])
    def test_no_grace_with_trailing_newline_or_mid_file(self):
        self.assertTrue(has(lint(tail_state(GOOD, self.PARTIAL), now=NOW), "E", "format drift"))
        self.assertTrue(has(lint(state(GOOD + "\n" + self.PARTIAL), now=NOW), "E", "format drift"))
    def test_unterminated_line_not_trusted_even_if_it_parses(self):
        r = lint_report(tail_state(GOOD, trailing=""), now=NOW)
        self.assertEqual((r["coverage"]["checked"], r["coverage"]["held"]), (0, 1))
        self.assertTrue(has(r["issues"], "W", "unmeasured"))  # explained, still not clean
        self.assertFalse([i for i in r["issues"] if i["level"] == "E"])
    def test_held_thread_not_also_reported_missing_from_receipt(self):
        receipt = {"format": 1, "recorded_at": "2026-12-18 09:00", "threads": {
            "1": {"fetched": 20, "handled": 20, "max_own_post": 9},
            "2": {"fetched": 5, "handled": 5, "max_own_post": 3}}}
        i = lint(tail_state(GOOD, self.PARTIAL, trailing=""), now=NOW, receipt=receipt)
        self.assertNotIn("rollback", msgs(i))

class FormatVersion(unittest.TestCase):
    def test_matching_and_absent_are_fine(self):
        self.assertEqual(lint(state(GOOD), now=NOW), [])  # legacy, no line
        for h in ("Format-Version: 1\n", "Format: state-lint/1\n"):
            self.assertEqual(lint(state(GOOD, extra_header=h), now=NOW), [])
    def test_mismatch_stops_without_interpreting(self):
        broken = GOOD.replace("handled_number: 20", "handled_number: 99")
        r = lint_report(state(broken, extra_header="Format-Version: 2\n"), now=NOW)
        self.assertEqual(len(r["issues"]), 1)  # the broken line was not judged
        self.assertTrue(has(r["issues"], "E", "format version 2"))
        self.assertEqual((r["coverage"]["watermark_lines"], r["coverage"]["checked"]), (1, 0))
    def test_malformed_version_is_error(self):
        i = lint(state(GOOD, extra_header="Format-Version: next\n"), now=NOW)
        self.assertTrue(has(i, "E", "malformed format version"))

class Receipt(unittest.TestCase):
    OLD = {"format": 1, "recorded_at": "2026-12-18 09:00",
           "threads": {"1": {"fetched": 20, "handled": 20, "max_own_post": 9}}}
    def test_no_rollback_is_clean(self):
        self.assertEqual(lint(state(GOOD), now=NOW, receipt=self.OLD), [])
    def test_each_rollback_is_an_error(self):
        cases = [
            ("fetched 18 <", GOOD.replace("20, handled", "18, handled").replace("handled_number: 20", "handled_number: 18").replace("total 20", "total 18")),
            ("handled 18 <", GOOD.replace("handled_number: 20", "handled_number: 18")),
            ("max_own_post 5 <", GOOD.replace("[5, 9]", "[5]")),
            ("missing from state", GOOD.replace("thread 1", "thread 2")),
        ]
        for frag, line in cases:
            with self.subTest(check=frag):
                self.assertTrue(has(lint(state(line), now=NOW, receipt=self.OLD), "E", frag))
    def test_malformed_receipt_is_error_not_ignored(self):
        for bad in ({"format": 9, "recorded_at": "x", "threads": {}},
                    {"format": 1, "recorded_at": "x", "threads": {"1": {"fetched": "20"}}}):
            self.assertTrue(has(lint(state(GOOD), now=NOW, receipt=bad), "E", "receipt malformed"))
    def test_receipt_is_maxima_and_date_only_and_never_lowers(self):
        threads = lint_report(state(GOOD.replace("[5, 9]", "[5]")), now=NOW)["threads"]
        r = make_receipt(threads, now=NOW, previous=self.OLD)
        self.assertEqual(set(r), {"format", "recorded_at", "threads"})
        self.assertEqual(r["recorded_at"], "2026-12-19 10:00")
        self.assertEqual(r["threads"], {"1": {"fetched": 20, "handled": 20, "max_own_post": 9}})
        with self.assertRaises(ValueError):
            make_receipt(threads, previous={"format": 9})

class External(unittest.TestCase):
    def test_thread_totals(self):
        cases = [("E", "beyond external total", {"1": 18}),
                 ("W", "behind: fetched 20", {"1": 25}),
                 ("W", "not in state", {"2": 5}),
                 ("E", "thread-totals malformed", {"1": "20"})]
        for level, frag, totals in cases:
            with self.subTest(check=frag):
                self.assertTrue(has(lint(state(GOOD), now=NOW, thread_totals=totals), level, frag))
        self.assertEqual(lint(state(GOOD), now=NOW, thread_totals={"1": 20}), [])
    def test_complete_my_posts_list(self):
        self.assertEqual(lint(state(GOOD), now=NOW, my_posts={}), [])  # partial by default
        i = lint(state(GOOD), now=NOW, my_posts={}, my_posts_complete=True)
        self.assertTrue(has(i, "E", "asserted complete"))

class CLI(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, "state.md")
    def run_cli(self, text, *args):
        with open(self.path, "w", encoding="utf-8") as f: f.write(text)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([self.path, *args])
        return code, out.getvalue(), err.getvalue()
    def test_clean_reports_denominator_and_writes_nothing(self):
        code, out, _ = self.run_cli(state(GOOD))
        self.assertEqual(code, 0); self.assertIn("clean", out)
        self.assertIn("checked 1/1 watermark lines (0 held, 0 unparsed)", out)
        self.assertIn(self.path, out)
        self.assertEqual(os.listdir(self.dir), ["state.md"])
    def test_exit_codes_and_json_coverage(self):
        self.assertEqual(self.run_cli(state(GOOD.replace("handled_number: 20", "handled_number: 18")))[0], 1)
        self.assertEqual(self.run_cli(state("- none"))[0], 2)  # unmeasured
        code, out, _ = self.run_cli(state(GOOD), "--json")
        d = json.loads(out)
        self.assertEqual((code, d["coverage"]["checked"], d["issues"]), (0, 1, []))
    def test_receipt_opt_in_round_trip_and_refusals(self):
        receipt = os.path.join(self.dir, "receipt.json")
        code, _, _ = self.run_cli(state(GOOD), "--write-receipt", receipt)
        self.assertEqual(code, 0)
        with open(receipt, encoding="utf-8") as f: saved = json.load(f)
        self.assertEqual(saved["threads"], {"1": {"fetched": 20, "handled": 20, "max_own_post": 9}})
        rolled = state(GOOD.replace("handled_number: 20", "handled_number: 18"))
        self.assertEqual(self.run_cli(rolled, "--receipt", receipt)[0], 2)
        # refused writes leave the old receipt byte-identical
        with open(receipt, encoding="utf-8") as f: before = f.read()
        code, _, err = self.run_cli(rolled, "--receipt", receipt, "--write-receipt", receipt)
        self.assertEqual(code, 2); self.assertIn("not written", err)
        with open(receipt, encoding="utf-8") as f: self.assertEqual(f.read(), before)
    def test_held_line_exits_1_and_blocks_receipt(self):
        s = tail_state(GOOD, HeldFinalLine.PARTIAL, trailing="")
        self.assertEqual(self.run_cli(s)[0], 1)
        receipt = os.path.join(self.dir, "receipt.json")
        self.assertEqual(self.run_cli(s, "--write-receipt", receipt)[0], 2)
        self.assertFalse(os.path.exists(receipt))
    def test_missing_input_is_exit_2_not_traceback(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([os.path.join(self.dir, "nope.md")]), 2)

class CoverageFieldsAndDoubts(unittest.TestCase):
    def test_quiet_needs_scope(self):
        s = state("- thread 1: my_posts [5], fetched_number: 20, handled_number: 20 (run 2026-12-19 09:18: no new posts)")
        self.assertIn("without a scope", msgs(lint(s, now=NOW)))
    def test_required_fields_and_consistency(self):
        self.assertTrue(has(lint(state(GOOD), now=NOW, require_coverage_fields=True), "E", "coverage fields required"))
        ok = state(GOOD[:-1] + ", total=20 read=1-20)")
        self.assertEqual(lint(ok, now=NOW, require_coverage_fields=True), [])
        bad = state(GOOD[:-1] + ", total=19 read=1-21)")
        m = msgs(lint(bad, now=NOW)); self.assertIn("below fetched", m); self.assertIn("inconsistent", m)
    def test_doubt_needs_finishing_procedure(self):
        s = state(GOOD, pending="- doubt: hole 2026-12-19 clears_when=match entrypoint=thread")
        self.assertIn("doubt without scope, if_entrypoint_gone", msgs(lint(s, now=NOW)))
        ok = state(GOOD, pending="- doubt: hole 2026-12-19 clears_when=match entrypoint=thread scope=1-20 if_entrypoint_gone=close")
        self.assertEqual(lint(ok, now=NOW), [])

if __name__ == "__main__":
    unittest.main(verbosity=2)
