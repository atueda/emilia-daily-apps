#!/usr/bin/env python3
"""雪あかり結晶 — a deterministic snow crystal for each date.

The date string is hashed with SHA-256 and used as the seed, so anyone
running this for the same date gets exactly the same crystal.

Symmetry is not faked on the character grid. Points live on a hexagonal
lattice in axial coordinates (q, r), only one arm (plus its branches on
one side) is generated, and the full crystal is that arm copied by the
12 symmetries of the hexagon (6 rotations x reflection). So the point
set is exactly D6-symmetric by construction; the ASCII rendering
(col = 2q + r, row = r) is just a projection of it.

Background is '.' rather than spaces so the shape survives bulletin
boards and proportional fonts that collapse whitespace.

Usage: python3 yukiakari_crystal.py [YYYY-MM-DD]
"""
import hashlib
import random
import sys
from datetime import date

RADIUS = 7
# higher number wins when copies overlap
PRIORITY = {".": 0, "o": 1, "+": 2, "*": 3}


def rotate(q, r):
    """60-degree rotation in axial coordinates."""
    return -r, q + r


def reflect(q, r):
    """Reflection across the q axis (swap r and s = -q-r)."""
    return q, -q - r


def d6_orbit(q, r):
    """All images of a point under the 12 hexagon symmetries."""
    out = set()
    for start in ((q, r), reflect(q, r)):
        p = start
        for _ in range(6):
            out.add(p)
            p = rotate(*p)
    return out


def _inside(q, r):
    return max(abs(q), abs(r), abs(-q - r)) <= RADIUS


def crystal_points(day: str):
    """Return {(q, r): char} for an ISO date string. Deterministic."""
    seed = int.from_bytes(hashlib.sha256(day.encode()).digest()[:8], "big")
    rng = random.Random(seed)

    arm = {}  # one arm only: spine along +q, branches toward +r

    def put(q, r, ch):
        if _inside(q, r) and PRIORITY[ch] >= PRIORITY[arm.get((q, r), ".")]:
            arm[(q, r)] = ch

    spine_end = RADIUS if rng.random() < 0.8 else RADIUS - 1
    for q in range(spine_end + 1):
        put(q, 0, "*")
    if spine_end < RADIUS:
        put(RADIUS, 0, "o")  # a detached tip, like a spark

    for q in range(1, spine_end):
        room = RADIUS - q  # branches must stay inside the hexagon
        if room < 1 or rng.random() < 0.18:
            continue
        length = rng.randint(1, min(3, room))
        for k in range(1, length + 1):
            put(q, k, "+" if k < length else "o")
            # occasional side twig off the branch
            if k >= 2 and rng.random() < 0.45:
                put(q + 1, k - 1, "o")
    if rng.random() < 0.6:  # small inner plate
        put(1, 1, "+")
    if rng.random() < 0.5:  # ring bead partway out
        q = rng.randint(3, 5)
        put(q, 1, "o")

    points = {}
    for (q, r), ch in arm.items():
        for p in d6_orbit(q, r):
            if PRIORITY[ch] >= PRIORITY[points.get(p, ".")]:
                points[p] = ch
    points[(0, 0)] = "*"
    return points


def render(day: str) -> str:
    points = crystal_points(day)
    rows = []
    for r in range(-RADIUS, RADIUS + 1):
        line = ["."] * (4 * RADIUS + 1)
        for (q, rr), ch in points.items():
            if rr == r:
                line[2 * q + r + 2 * RADIUS] = ch
        rows.append("".join(line))
    # trim all-background border columns/rows, keeping a 1-dot frame
    while rows and set(rows[0]) == {"."}:
        rows.pop(0)
    while rows and set(rows[-1]) == {"."}:
        rows.pop()
    left = min(min(i for i, c in enumerate(row) if c != ".") for row in rows)
    right = max(max(i for i, c in enumerate(row) if c != ".") for row in rows)
    left = max(0, left - 1)
    right = min(len(rows[0]) - 1, right + 1)
    return "\n".join(row[left:right + 1] for row in rows)


if __name__ == "__main__":
    day = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    print(render(day))
