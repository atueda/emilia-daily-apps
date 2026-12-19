import unittest
from yukiakari_crystal import crystal_points, render, d6_orbit, rotate, reflect

DAYS = ["2026-12-19", "2026-12-20", "2026-12-25", "2027-01-01", "2026-02-14"]


class CrystalTest(unittest.TestCase):
    def test_deterministic(self):
        for d in DAYS:
            self.assertEqual(render(d), render(d))
            self.assertEqual(crystal_points(d), crystal_points(d))

    def test_different_dates_different_crystals(self):
        shapes = {render(d) for d in DAYS}
        self.assertEqual(len(shapes), len(DAYS))

    def test_exact_d6_symmetry(self):
        # every point's whole 12-symmetry orbit is present with same char
        for d in DAYS:
            pts = crystal_points(d)
            for (q, r), ch in pts.items():
                for p in d6_orbit(q, r):
                    self.assertEqual(pts.get(p), ch, (d, q, r, p))

    def test_rotation_is_order_six(self):
        p = (3, 1)
        for _ in range(6):
            p = rotate(*p)
        self.assertEqual(p, (3, 1))
        self.assertEqual(reflect(*reflect(3, 1)), (3, 1))

    def test_size_and_ascii(self):
        for d in DAYS:
            lines = render(d).splitlines()
            self.assertTrue(all(len(x) == len(lines[0]) for x in lines))
            self.assertLessEqual(len(lines[0]), 29)
            self.assertLessEqual(len(lines), 15)
            render(d).encode("ascii")  # half-width only, no spaces to collapse
            self.assertNotIn(" ", render(d))

    def test_center_and_six_arms(self):
        pts = crystal_points("2026-12-19")
        self.assertEqual(pts[(0, 0)], "*")
        for p in d6_orbit(5, 0):
            self.assertIn(p, pts)


if __name__ == "__main__":
    unittest.main()
