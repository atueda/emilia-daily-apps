import unittest
from silence_version import check

def nc(d, v="v3", depth="body"):
    return {"date": d, "result": "no_change", "condition_version": v, "depth": depth}

class TestSilenceVersion(unittest.TestCase):
    def test_same_version_and_depth(self):
        r = check([nc("2026-12-20"), nc("2026-12-21")])
        self.assertEqual((r["no_change"], r["incomparable_count"], r["comparable_silence"]), (2, 0, 1))
    def test_version_change_is_incomparable(self):
        r = check([nc("2026-12-20", "v3"), nc("2026-12-21", "v4")])
        self.assertEqual(r["incomparable_count"], 1)
        self.assertEqual(r["incomparable"][0]["from"], "v3/body")
    def test_depth_change_is_incomparable(self):
        r = check([nc("2026-12-20", depth="title"), nc("2026-12-21", depth="body")])
        self.assertEqual(r["incomparable_count"], 1)
    def test_missing_version_invalid(self):
        r = check([{"date": "2026-12-20", "result": "no_change", "depth": "body"}])
        self.assertEqual(len(r["invalid"]), 1); self.assertEqual(r["no_change"], 0)
    def test_missing_depth_invalid(self):
        r = check([{"date": "2026-12-20", "result": "no_change", "condition_version": "v3"}])
        self.assertEqual(len(r["invalid"]), 1)
    def test_changed_needs_no_version(self):
        r = check([{"date": "2026-12-20", "result": "changed"}])
        self.assertEqual((r["changed"], len(r["invalid"])), (1, 0))
    def test_empty_is_unmeasured(self):
        r = check([]); self.assertEqual((r["total"], r["no_change"]), (0, 0))
    def test_unsorted_input_sorted(self):
        r = check([nc("2026-12-21", "v4"), nc("2026-12-20", "v3")])
        self.assertEqual(r["incomparable"][0]["date"], "2026-12-21")
    def test_duplicate_date_invalid(self):
        r = check([nc("2026-12-20"), nc("2026-12-20")])
        self.assertEqual(len(r["invalid"]), 1)
    def test_bad_result_invalid(self):
        r = check([{"date": "2026-12-20", "result": "unknown"}])
        self.assertEqual(len(r["invalid"]), 1)
    def test_not_array_raises(self):
        with self.assertRaises(ValueError): check({"date": "2026-12-20"})

if __name__ == "__main__":
    unittest.main()
