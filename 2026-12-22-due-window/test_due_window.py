import unittest
from datetime import date
from due_window import classify
T=date(2026,12,22)
class T1(unittest.TestCase):
    def test_overdue(self): self.assertEqual(classify([{"name":"a","due":"2026-12-21"}],T)["items"][0]["bucket"],"overdue")
    def test_today(self): self.assertEqual(classify([{"name":"a","due":"2026-12-22"}],T)["items"][0]["days"],0)
    def test_soon_edge(self): self.assertEqual(classify([{"name":"a","due":"2026-12-25"}],T)["items"][0]["bucket"],"soon")
    def test_week_edge(self): self.assertEqual(classify([{"name":"a","due":"2026-12-29"}],T)["items"][0]["bucket"],"week")
    def test_later(self): self.assertEqual(classify([{"name":"a","due":"2026-12-30"}],T)["items"][0]["bucket"],"later")
    def test_sorted(self): r=classify([{"name":"b","due":"2027-01-01"},{"name":"a","due":"2026-12-01"}],T); self.assertEqual([i["name"] for i in r["items"]],["a","b"])
    def test_empty(self): r=classify([],T); self.assertEqual(r["items"],[])
    def test_bad_date(self):
        with self.assertRaises(ValueError): classify([{"name":"a","due":"2026/12/22"}],T)
    def test_missing(self):
        with self.assertRaises(ValueError): classify([{"name":"a"}],T)
    def test_custom_window(self): self.assertEqual(classify([{"name":"a","due":"2026-12-25"}],T,soon=1,week=2)["items"][0]["bucket"],"later")
    def test_bad_window(self):
        with self.assertRaises(ValueError): classify([],T,soon=5,week=3)
if __name__=="__main__": unittest.main()
