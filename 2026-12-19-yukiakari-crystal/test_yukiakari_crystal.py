import datetime
import hashlib
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout

from yukiakari_crystal import (RADIUS, crystal_points, d6_orbit, main,
                               reflect, render, rotate)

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


class GradientTest(unittest.TestCase):
    # Hashes of the renders as they were BEFORE the gradient existed.
    # The default crystal for a date must never change, so these are
    # pinned rather than recomputed from the current code.
    ORIGINAL = {
        "2026-12-19":
            "6c3353362dda03f32963754507e63d27a771f8ad0614aee9333ce9fe37a5e365",
        "2027-01-01":
            "bd5fe7989c36c05a4f64f84ada1611583fd4c14ce3dd9074b83a71c648c74788",
    }

    def test_default_is_the_original_crystal(self):
        for day, digest in self.ORIGINAL.items():
            for text in (render(day), render(day, 0.0)):
                self.assertEqual(
                    hashlib.sha256(text.encode()).hexdigest(), digest, day)

    def test_gradient_is_deterministic(self):
        for d in DAYS:
            for g in (-1, -0.5, 0.5, 1):
                self.assertEqual(render(d, g), render(d, g))
                self.assertEqual(crystal_points(d, g), crystal_points(d, g))

    def test_ends_of_the_gradient_differ(self):
        for d in DAYS:
            self.assertNotEqual(render(d, 1), render(d, -1), d)

    def test_symmetry_size_and_bounds_hold_at_every_gradient(self):
        for d in DAYS:
            for g in (-1, -0.5, 0, 0.5, 1):
                pts = crystal_points(d, g)
                for (q, r), ch in pts.items():
                    self.assertLessEqual(
                        max(abs(q), abs(r), abs(-q - r)), RADIUS)
                    for p in d6_orbit(q, r):
                        self.assertEqual(pts.get(p), ch, (d, g, q, r, p))
                self.assertEqual(pts[(0, 0)], "*")
                text = render(d, g)
                lines = text.splitlines()
                self.assertTrue(all(len(x) == len(lines[0]) for x in lines))
                self.assertLessEqual(len(lines[0]), 29)
                self.assertLessEqual(len(lines), 15)
                text.encode("ascii")  # half-width only
                self.assertNotIn(" ", text)  # background stays '.'
                self.assertIn(".", text)

    def test_gradient_out_of_range_is_rejected(self):
        for g in (-1.01, 1.01, 2, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                crystal_points("2026-12-19", g)
            with self.assertRaises(ValueError):
                render("2026-12-19", g)
        crystal_points("2026-12-19", -1)  # the ends themselves are fine
        crystal_points("2026-12-19", 1)

    def test_growth_really_moves_between_core_and_tips(self):
        # One crystal is far too small and too random to assert on, and
        # the innermost rings saturate, so count off-axis cells over a
        # fixed year of dates: core = distance <= 4, tips = >= 6.
        # (Spine/axis cells are excluded; they are there either way.)
        days = [(datetime.date(2026, 1, 1) + datetime.timedelta(days=i)
                 ).isoformat() for i in range(365)]

        def core_and_tips(gradient):
            core = tips = 0
            for day in days:
                for q, r in crystal_points(day, gradient):
                    if q == 0 or r == 0 or q + r == 0:
                        continue
                    dist = max(abs(q), abs(r), abs(-q - r))
                    core += dist <= 4
                    tips += dist >= 6
            return core, tips

        plate_core, plate_tips = core_and_tips(-1)
        plain_core, plain_tips = core_and_tips(0)
        dend_core, dend_tips = core_and_tips(1)
        # Observed on this fixed year: core 13086 / 11370 / 8088 and
        # tips 9960 / 14508 / 17880. Assert the ordering and a clear
        # margin, not those exact counts, so a small tuning change
        # does not break the test but a reversed sign does.
        self.assertGreater(plate_core, plain_core)
        self.assertGreater(plain_core, dend_core)
        self.assertLess(plate_tips, plain_tips)
        self.assertLess(plain_tips, dend_tips)
        self.assertGreater(plate_core, dend_core * 1.2)
        self.assertGreater(dend_tips, plate_tips * 1.2)

    def test_dendritic_spine_always_reaches_full_radius(self):
        for d in DAYS:
            self.assertEqual(crystal_points(d, 1)[(RADIUS, 0)], "*")

    def test_cli(self):
        out = io.StringIO()
        with redirect_stdout(out):
            main(["2026-12-19"])
        self.assertEqual(out.getvalue().strip(), render("2026-12-19"))
        out = io.StringIO()
        with redirect_stdout(out):
            main(["2026-12-19", "--gradient", "-1"])
        self.assertEqual(out.getvalue().strip(), render("2026-12-19", -1))
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["2026-12-19", "--gradient", "3"])


if __name__ == "__main__":
    unittest.main()
