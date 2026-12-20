import unittest
from datetime import datetime, time
from quiet_window import decide, in_quiet, parse_hm
S, E = time(22,0), time(7,0)
def at(s): return datetime.fromisoformat(s)
class T(unittest.TestCase):
    def test_daytime_sends(self): self.assertEqual(decide(at("2026-12-20T15:30"),S,E)["decision"],"send")
    def test_start_inclusive(self): self.assertTrue(in_quiet(time(22,0),S,E))
    def test_end_exclusive(self): self.assertFalse(in_quiet(time(7,0),S,E))
    def test_just_before_start(self): self.assertFalse(in_quiet(time(21,59),S,E))
    def test_evening_hold_to_tomorrow(self):
        d=decide(at("2026-12-20T22:10"),S,E); self.assertEqual((d["decision"],d["deliver_at"]),("hold","2026-12-21T07:00"))
    def test_early_morning_hold_to_today(self):
        d=decide(at("2026-12-21T03:00"),S,E); self.assertEqual(d["deliver_at"],"2026-12-21T07:00")
    def test_skip_never_delays(self):
        d=decide(at("2026-12-20T23:00"),S,E,policy="skip"); self.assertEqual((d["decision"],d["deliver_at"]),("skip",None))
    def test_exempt_breaks_quiet_but_says_so(self):
        d=decide(at("2026-12-20T23:00"),S,E,exempt=True); self.assertEqual((d["decision"],d["quiet"]),("send",True))
    def test_equal_start_end_is_no_quiet(self):
        self.assertEqual(decide(at("2026-12-20T23:00"),time(22,0),time(22,0))["decision"],"send")
    def test_non_wrapping_window(self):
        d=decide(at("2026-12-20T13:30"),time(13,0),time(14,0)); self.assertEqual(d["deliver_at"],"2026-12-20T14:00")
        self.assertEqual(decide(at("2026-12-20T15:00"),time(13,0),time(14,0))["decision"],"send")
    def test_year_boundary(self):
        self.assertEqual(decide(at("2026-12-31T23:30"),S,E)["deliver_at"],"2027-01-01T07:00")
    def test_bad_inputs(self):
        with self.assertRaises(ValueError): parse_hm("25:99")
        with self.assertRaises(ValueError): decide(at("2026-12-20T23:00"),S,E,policy="shout")
if __name__=="__main__": unittest.main()
