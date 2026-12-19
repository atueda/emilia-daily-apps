import unittest
from datetime import datetime
from state_lint import lint

NOW = datetime(2026, 12, 19, 10, 0)
def state(wm, pending="- none", updated="2026-12-19 09:18 JST"):
    return (f"# state\nUpdated: {updated}\n\n## Watermarks (numbers only per thread)\n{wm}\n\n"
            f"## Pending (1 line each)\n{pending}\n\n## Pending overnight reports\n- none\n")
def msgs(issues): return " | ".join(i["message"] for i in issues)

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

if __name__ == "__main__":
    unittest.main(verbosity=2)
