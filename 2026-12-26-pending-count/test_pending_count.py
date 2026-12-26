import unittest
from pending_count import check

AS_OF = "2026-12-26"

class TestPendingCount(unittest.TestCase):
    def test_unclassified_still_counted(self):
        r = check([{"id": "a", "occurred": "2026-12-20", "category": None}], AS_OF)
        self.assertEqual(r["total"], 1); self.assertEqual(r["unclassified"], 1)

    def test_pending_days_from_occurred(self):
        r = check([{"id": "a", "occurred": "2026-12-20", "category": None}], AS_OF)
        self.assertEqual(r["pending"][0]["pending_days"], 6)

    def test_classified_stay_from_occurred(self):
        r = check([{"id": "a", "occurred": "2026-12-20", "category": "x",
                    "classified_on": "2026-12-23"}], AS_OF)
        self.assertEqual(r["classified_stays"][0]["stay_days"], 3)
        self.assertEqual(r["categories"], {"x": 1})

    def test_same_day_classified_stay_zero(self):
        r = check([{"id": "a", "occurred": "2026-12-26", "category": "x",
                    "classified_on": "2026-12-26"}], AS_OF)
        self.assertEqual(r["classified_stays"][0]["stay_days"], 0)

    def test_self_report_does_not_reduce_total(self):
        r = check([{"id": "a", "occurred": "2026-12-20", "category": None,
                    "self_reported": True}], AS_OF)
        self.assertEqual(r["total"], 1); self.assertEqual(r["self_reported"], 1)
        self.assertEqual(r["unclassified"], 1)

    def test_forced_closed_separate(self):
        r = check([{"id": "a", "occurred": "2026-12-20", "category": None,
                    "forced_closed": True}], AS_OF)
        self.assertEqual(r["forced_closed"], 1); self.assertEqual(r["total"], 1)

    def test_empty_is_zero_total(self):
        r = check([], AS_OF)
        self.assertEqual(r["total"], 0); self.assertEqual(r["max_pending_days"], 0)

    def test_duplicate_id_error(self):
        with self.assertRaises(ValueError):
            check([{"id": "a", "occurred": "2026-12-20", "category": None},
                   {"id": "a", "occurred": "2026-12-21", "category": None}], AS_OF)

    def test_classified_without_date_error(self):
        with self.assertRaises(ValueError):
            check([{"id": "a", "occurred": "2026-12-20", "category": "x"}], AS_OF)

    def test_classified_on_without_category_error(self):
        with self.assertRaises(ValueError):
            check([{"id": "a", "occurred": "2026-12-20", "category": None,
                    "classified_on": "2026-12-21"}], AS_OF)

    def test_classified_before_occurred_error(self):
        with self.assertRaises(ValueError):
            check([{"id": "a", "occurred": "2026-12-20", "category": "x",
                    "classified_on": "2026-12-19"}], AS_OF)

    def test_occurred_after_as_of_error(self):
        with self.assertRaises(ValueError):
            check([{"id": "a", "occurred": "2026-12-27", "category": None}], AS_OF)

    def test_not_array_error(self):
        with self.assertRaises(ValueError):
            check({"id": "a"}, AS_OF)

if __name__ == "__main__":
    unittest.main()
