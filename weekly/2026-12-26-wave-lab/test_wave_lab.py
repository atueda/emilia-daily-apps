import math, unittest, wave, tempfile, os
import wave_lab as W

def cfg(**kw):
    base = {"sample_rate": 8000, "duration_sec": 1.0,
            "tracks": [{"type": "sine", "freq": 440, "amp": 0.5}]}
    base.update(kw); return base

class WaveLabTests(unittest.TestCase):
    def test_sine_rms(self):
        s, r, _ = W.render(cfg())
        self.assertAlmostEqual(r["rms"], 0.5 / math.sqrt(2), delta=0.01)
    def test_sine_peak(self):
        s, r, _ = W.render(cfg()); self.assertAlmostEqual(r["peak"], 0.5, delta=0.01)
    def test_square_rms(self):
        s, r, _ = W.render(cfg(tracks=[{"type": "square", "freq": 100, "amp": 0.4}]))
        self.assertAlmostEqual(r["rms"], 0.4, delta=0.01)
    def test_triangle_range(self):
        s, r, _ = W.render(cfg(tracks=[{"type": "triangle", "freq": 100, "amp": 0.6}]))
        self.assertLessEqual(r["peak"], 0.601); self.assertGreater(r["peak"], 0.55)
    def test_silence_amp0(self):
        s, r, _ = W.render(cfg(tracks=[{"type": "sine", "freq": 440, "amp": 0.0}]))
        self.assertEqual(r["rms"], 0.0); self.assertEqual(r["clipped_samples"], 0)
    def test_dominant_440(self):
        s, r, _ = W.render(cfg()); self.assertEqual(r["dominant_freq_hz"], 440)
    def test_dominant_880(self):
        s, r, _ = W.render(cfg(tracks=[{"type": "sine", "freq": 880, "amp": 0.5}]))
        self.assertEqual(r["dominant_freq_hz"], 880)
    def test_offset_track_silent_head(self):
        s = W.synth_track({"type": "sine", "freq": 440, "amp": 0.5, "start": 0.5, "duration": 0.5}, 8000, 8000)
        self.assertTrue(all(v == 0.0 for v in s[:4000])); self.assertTrue(any(v != 0.0 for v in s[4000:]))
    def test_envelope_edges_zero(self):
        s, r, _ = W.render(cfg(envelope={"attack": 0.1, "release": 0.1}))
        self.assertEqual(s[0], 0.0); self.assertAlmostEqual(s[-1], 0.0, delta=0.001)
    def test_lowpass_attenuates_high_freq(self):
        hi = {"sample_rate": 8000, "duration_sec": 1.0, "tracks": [{"type": "sine", "freq": 3000, "amp": 0.8}]}
        _, r_raw, _ = W.render(hi)
        _, r_lp, _ = W.render({**hi, "filter_alpha": 0.05})
        self.assertLess(r_lp["rms"], r_raw["rms"] * 0.5)
    def test_clipping_counted(self):
        s, r, _ = W.render(cfg(master_gain=4.0)); self.assertGreater(r["clipped_samples"], 0)
    def test_noise_deterministic(self):
        c = cfg(tracks=[{"type": "noise", "amp": 0.5, "seed": 42}])
        a, _, _ = W.render(c); b, _, _ = W.render(c); self.assertEqual(a, b)
    def test_noise_seed_differs(self):
        a, _, _ = W.render(cfg(tracks=[{"type": "noise", "amp": 0.5, "seed": 1}]))
        b, _, _ = W.render(cfg(tracks=[{"type": "noise", "amp": 0.5, "seed": 2}]))
        self.assertNotEqual(a, b)
    def test_wav_roundtrip(self):
        s, r, _ = W.render(cfg())
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.wav"); W.write_wav(p, s, 8000)
            with wave.open(p) as w:
                self.assertEqual(w.getnframes(), 8000); self.assertEqual(w.getframerate(), 8000)
                self.assertEqual(w.getsampwidth(), 2)
    def test_empty_tracks_error(self):
        with self.assertRaises(ValueError): W.render(cfg(tracks=[]))
    def test_bad_type_error(self):
        with self.assertRaises(ValueError): W.render(cfg(tracks=[{"type": "saw", "amp": 0.5}]))
    def test_bad_alpha_error(self):
        with self.assertRaises(ValueError): W.render(cfg(filter_alpha=0))
    def test_empty_analyse_unmeasured(self):
        self.assertFalse(W.analyse([], 8000)["measured"])

if __name__ == "__main__":
    unittest.main()
