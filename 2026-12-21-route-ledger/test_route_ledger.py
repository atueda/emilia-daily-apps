import unittest
from route_ledger import summarize
def ev(at,o="success",r="primary",job="voice",**kw):
    d={"job":job,"at":at,"outcome":o,**kw}
    if o=="success": d["route"]=r
    return d
class T(unittest.TestCase):
    def test_fallback_streak_warns_at_3(self):
        r=summarize([ev("1"),ev("2",r="fallback"),ev("3",r="fallback"),ev("4",r="fallback")])
        self.assertEqual(r["jobs"]["voice"]["fallback_streak"],3); self.assertEqual(r["warnings"],["voice"])
    def test_two_is_not_warning(self):
        r=summarize([ev("1",r="fallback"),ev("2",r="fallback")]); self.assertFalse(r["jobs"]["voice"]["warning"])
    def test_primary_breaks_streak(self):
        r=summarize([ev("1",r="fallback"),ev("2",r="fallback"),ev("3")])
        self.assertEqual(r["jobs"]["voice"]["fallback_streak"],0)
    def test_skip_breaks_tail_streak(self):
        # 末尾がスキップなら「いま予備で凌いでいる」とは言わない
        r=summarize([ev("1",r="fallback"),ev("2",r="fallback"),ev("3",r="fallback"),ev("4",o="skip",reason="予定中")])
        self.assertEqual(r["jobs"]["voice"]["fallback_streak"],0)
    def test_copy_is_not_fallback(self):
        r=summarize([ev("1",r="copy"),ev("2",r="copy"),ev("3",r="copy")])
        self.assertEqual(r["jobs"]["voice"]["copy_success"],3); self.assertEqual(r["warnings"],[])
    def test_last_primary(self):
        r=summarize([ev("2026-01-01"),ev("2026-01-02",r="fallback")])
        self.assertEqual(r["jobs"]["voice"]["last_primary_success"],"2026-01-01")
    def test_no_primary_is_none(self):
        self.assertIsNone(summarize([ev("1",r="fallback")])["jobs"]["voice"]["last_primary_success"])
    def test_skip_without_reason(self):
        r=summarize([ev("1",o="skip"),ev("2",o="skip",reason=" "),ev("3",o="skip",reason="休日")])
        self.assertEqual(r["jobs"]["voice"]["skip_without_reason"],2)
    def test_sorted_by_at_not_input_order(self):
        r=summarize([ev("3",r="fallback"),ev("1"),ev("2",r="fallback")])
        self.assertEqual(r["jobs"]["voice"]["fallback_streak"],2)
    def test_jobs_separate(self):
        r=summarize([ev("1",r="fallback"),ev("1",job="mail")]); self.assertEqual(set(r["jobs"]),{"voice","mail"})
    def test_success_without_route_rejected(self):
        with self.assertRaises(ValueError): summarize([{"job":"v","at":"1","outcome":"success"}])
    def test_bad_outcome_and_empty(self):
        with self.assertRaises(ValueError): summarize([ev("1",o="maybe")])
        self.assertEqual(summarize([])["jobs"],{})
    def test_warn_after_1(self):
        self.assertTrue(summarize([ev("1",r="fallback")],warn_after=1)["jobs"]["voice"]["warning"])
if __name__=="__main__": unittest.main()
