import unittest
from gap_count import check
class T(unittest.TestCase):
    def test_no_gap(self):
        r=check([{"date":"2026-12-20","ran":True},{"date":"2026-12-21","ran":True}]); self.assertEqual(r["gaps"],[]); self.assertEqual(r["missed"],0)
    def test_single_gap(self):
        r=check([{"date":"2026-12-21","ran":False}]); self.assertEqual(r["gaps"],[{"start":"2026-12-21","end":"2026-12-21","days":1}])
    def test_consecutive_gap(self):
        r=check([{"date":"2026-12-20","ran":True},{"date":"2026-12-21","ran":False},{"date":"2026-12-22","ran":False},{"date":"2026-12-23","ran":True}]); self.assertEqual(r["gaps"][0]["days"],2); self.assertEqual(r["gap_count"],1)
    def test_two_gaps(self):
        r=check([{"date":"2026-12-20","ran":False},{"date":"2026-12-21","ran":True},{"date":"2026-12-22","ran":False}]); self.assertEqual(r["gap_count"],2)
    def test_gap_at_end(self):
        r=check([{"date":"2026-12-20","ran":True},{"date":"2026-12-21","ran":False}]); self.assertEqual(r["gaps"][0]["end"],"2026-12-21")
    def test_unsorted(self):
        r=check([{"date":"2026-12-22","ran":False},{"date":"2026-12-20","ran":False}]); self.assertEqual(r["gaps"][0]["start"],"2026-12-20")
    def test_empty(self):
        r=check([]); self.assertEqual(r["total"],0); self.assertEqual(r["gaps"],[])
    def test_duplicate(self):
        with self.assertRaises(ValueError): check([{"date":"2026-12-20","ran":True},{"date":"2026-12-20","ran":False}])
    def test_bad_date(self):
        with self.assertRaises(ValueError): check([{"date":"2026/12/20","ran":True}])
    def test_missing_ran(self):
        with self.assertRaises(ValueError): check([{"date":"2026-12-20"}])
    def test_not_list(self):
        with self.assertRaises(ValueError): check({"date":"2026-12-20"})
if __name__=="__main__": unittest.main()
