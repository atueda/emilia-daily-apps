#!/usr/bin/env python3
"""WaveLab Mini: synthesize, mix, filter and analyse small sounds locally.

Pipeline: tracks (sine/square/triangle/noise) -> time-window placement ->
mix -> attack/release envelope -> one-pole low-pass -> master gain ->
analysis (peak/RMS/DC/zero-crossings/clipping/dominant frequency via DFT)
-> 16-bit PCM WAV + JSON report + SVG waveform/spectrum.
Standard library only. No network, no microphone, no recording.
"""
import json, math, random, struct, sys, wave
from pathlib import Path

WAVEFORMS = ("sine", "square", "triangle", "noise")


def synth_track(track, sample_rate, total):
    kind = track.get("type")
    if kind not in WAVEFORMS:
        raise ValueError(f"unknown type: {kind!r}")
    freq = float(track.get("freq", 440.0))
    amp = float(track.get("amp", 0.5))
    if not (0.0 <= amp <= 1.0):
        raise ValueError("amp must be 0..1")
    start = float(track.get("start", 0.0))
    dur = float(track.get("duration", total / sample_rate))
    rng = random.Random(int(track.get("seed", 1)))
    out = [0.0] * total
    i0 = int(round(start * sample_rate))
    n = int(round(dur * sample_rate))
    for k in range(n):
        i = i0 + k
        if i < 0 or i >= total:
            continue
        t = k / sample_rate
        phase = (freq * t) % 1.0
        if kind == "sine":
            v = math.sin(2 * math.pi * freq * t)
        elif kind == "square":
            v = 1.0 if phase < 0.5 else -1.0
        elif kind == "triangle":
            v = 1 - 4 * abs(round(phase - 0.25) - (phase - 0.25))
        else:
            v = rng.uniform(-1.0, 1.0)
        out[i] += amp * v
    return out


def apply_envelope(samples, sample_rate, attack, release):
    n = len(samples)
    a = int(round(attack * sample_rate))
    r = int(round(release * sample_rate))
    out = list(samples)
    for i in range(n):
        g = 1.0
        if a > 0 and i < a:
            g = min(g, i / a)
        if r > 0 and i >= n - r:
            g = min(g, (n - 1 - i) / r)
        out[i] *= g
    return out


def lowpass(samples, alpha):
    """One-pole low-pass: y[i] = y[i-1] + alpha*(x[i]-y[i-1]). alpha=1 is bypass."""
    if not (0.0 < alpha <= 1.0):
        raise ValueError("filter_alpha must be (0,1]")
    out, y = [], 0.0
    for x in samples:
        y = y + alpha * (x - y)
        out.append(y)
    return out


def analyse(samples, sample_rate):
    n = len(samples)
    if n == 0:
        return {"samples": 0, "measured": False}
    peak = max(abs(x) for x in samples)
    rms = math.sqrt(sum(x * x for x in samples) / n)
    dc = sum(samples) / n
    clipped = sum(1 for x in samples if abs(x) >= 1.0)
    zc = sum(1 for i in range(1, n) if (samples[i - 1] < 0) != (samples[i] < 0))
    return {"samples": n, "measured": True, "peak": round(peak, 6),
            "rms": round(rms, 6), "dc": round(dc, 6),
            "clipped_samples": clipped,
            "zero_crossings": zc,
            "duration_sec": round(n / sample_rate, 4)}


def spectrum(samples, sample_rate, max_freq=2000, step=10):
    """Naive DFT magnitudes on a Hann-windowed, mean-removed signal."""
    n = len(samples)
    if n == 0:
        return []
    mean = sum(samples) / n
    win = [ (samples[i] - mean) * (0.5 - 0.5 * math.cos(2 * math.pi * i / max(1, n - 1)))
            for i in range(n) ]
    out = []
    f = step
    while f <= max_freq:
        re = sum(win[i] * math.cos(2 * math.pi * f * i / sample_rate) for i in range(n))
        im = -sum(win[i] * math.sin(2 * math.pi * f * i / sample_rate) for i in range(n))
        out.append((f, round(math.hypot(re, im) / n, 6)))
        f += step
    return out


def dominant_freq(spec):
    if not spec:
        return None
    return max(spec, key=lambda p: p[1])[0]


def render(config):
    sr = int(config.get("sample_rate", 8000))
    if sr < 1000 or sr > 48000:
        raise ValueError("sample_rate must be 1000..48000")
    dur = float(config.get("duration_sec", 1.0))
    if dur <= 0 or dur > 10:
        raise ValueError("duration_sec must be (0,10]")
    total = int(round(sr * dur))
    tracks = config.get("tracks")
    if not isinstance(tracks, list) or not tracks:
        raise ValueError("tracks must be a non-empty list")
    mix = [0.0] * total
    for tr in tracks:
        s = synth_track(tr, sr, total)
        mix = [a + b for a, b in zip(mix, s)]
    env = config.get("envelope", {})
    mix = apply_envelope(mix, sr, float(env.get("attack", 0.0)), float(env.get("release", 0.0)))
    alpha = float(config.get("filter_alpha", 1.0))
    mix = lowpass(mix, alpha)
    gain = float(config.get("master_gain", 1.0))
    mix = [x * gain for x in mix]
    report = analyse(mix, sr)
    spec = spectrum(mix, sr, int(config.get("spectrum_max_freq", 2000)),
                    int(config.get("spectrum_step", 10)))
    report["dominant_freq_hz"] = dominant_freq(spec)
    report["sample_rate"] = sr
    report["tracks"] = len(tracks)
    report["filter_alpha"] = alpha
    return mix, report, spec


def write_wav(path, samples, sample_rate):
    frames = b"".join(struct.pack("<h", int(max(-1.0, min(1.0, x)) * 32767)) for x in samples)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sample_rate)
        w.writeframes(frames)


def svg_waveform(samples, path, width=720, height=180, buckets=240):
    if not samples:
        raise ValueError("no samples")
    step = max(1, len(samples) // buckets)
    cols = []
    for i in range(0, len(samples), step):
        chunk = samples[i:i + step]
        cols.append((min(chunk), max(chunk)))
    bw = width / len(cols)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="#0f172a"/>',
             f'<line x1="0" y1="{height/2}" x2="{width}" y2="{height/2}" stroke="#475569"/>']
    mid = height / 2
    for j, (lo, hi) in enumerate(cols):
        x = j * bw
        y1 = mid - hi * (mid - 4); y2 = mid - lo * (mid - 4)
        parts.append(f'<line x1="{x:.1f}" y1="{y1:.1f}" x2="{x:.1f}" y2="{max(y2, y1+1):.1f}" stroke="#38bdf8" stroke-width="{max(bw-0.4,0.6):.1f}"/>')
    parts.append("</svg>")
    Path(path).write_text("\n".join(parts), encoding="utf-8")


def svg_spectrum(spec, path, width=720, height=180):
    if not spec:
        raise ValueError("no spectrum")
    peak = max(m for _, m in spec) or 1.0
    bw = width / len(spec)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="#111827"/>']
    for j, (f, m) in enumerate(spec):
        h = (m / peak) * (height - 24)
        parts.append(f'<rect x="{j*bw:.1f}" y="{height-h:.1f}" width="{max(bw-0.4,0.6):.1f}" height="{h:.1f}" fill="#a78bfa"/>')
    parts.append(f'<text x="8" y="16" fill="#e5e7eb" font-size="12">spectrum peak at {dominant_freq(spec)} Hz</text>')
    parts.append("</svg>")
    Path(path).write_text("\n".join(parts), encoding="utf-8")


def main(argv):
    if len(argv) < 2:
        print("usage: wave_lab.py CONFIG.json [--out DIR]", file=sys.stderr); return 2
    cfg = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    outdir = Path("out")
    if "--out" in argv:
        outdir = Path(argv[argv.index("--out") + 1])
    outdir.mkdir(parents=True, exist_ok=True)
    samples, report, spec = render(cfg)
    write_wav(outdir / "sound.wav", samples, report["sample_rate"])
    (outdir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    svg_waveform(samples, outdir / "waveform.svg")
    svg_spectrum(spec, outdir / "spectrum.svg")
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
