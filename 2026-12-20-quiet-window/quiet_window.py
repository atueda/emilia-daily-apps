#!/usr/bin/env python3
"""QuietWindow: decide whether a notification sends now, waits, or stays silent.

Pure logic, no storage, no network. Quiet hours are the half-open interval
[start, end): the start minute is quiet, the end minute is not. The interval
may wrap midnight (22:00-07:00). start == end means no quiet hours at all
(not "quiet all day"), so an empty setting can never swallow everything.
"""
import argparse, json, sys
from datetime import datetime, time, timedelta

def parse_hm(s):
    try:
        h, m = s.split(":"); return time(int(h), int(m))
    except Exception:
        raise ValueError(f"bad time {s!r}, want HH:MM")

def in_quiet(t, start, end):
    if start == end: return False
    if start < end: return start <= t < end
    return t >= start or t < end          # wraps midnight

def next_end(now, start, end):
    """First datetime at `end` that is strictly after the quiet moment `now`."""
    cand = datetime.combine(now.date(), end, tzinfo=now.tzinfo)
    if cand <= now: cand += timedelta(days=1)
    return cand

def decide(now, start, end, policy="hold", exempt=False):
    if policy not in ("hold", "skip"):
        raise ValueError("policy must be hold or skip")
    quiet = in_quiet(now.time(), start, end)
    if not quiet:
        return {"decision": "send", "deliver_at": now.isoformat(timespec="minutes"),
                "quiet": False, "reason": "outside quiet hours"}
    if exempt:
        return {"decision": "send", "deliver_at": now.isoformat(timespec="minutes"),
                "quiet": True, "reason": "quiet, but this notice is exempt"}
    if policy == "skip":
        return {"decision": "skip", "deliver_at": None, "quiet": True,
                "reason": "quiet and policy is skip (do not delay)"}
    return {"decision": "hold",
            "deliver_at": next_end(now, start, end).isoformat(timespec="minutes"),
            "quiet": True, "reason": "quiet; hold until quiet hours end"}

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--at", help="ISO datetime, default: now")
    p.add_argument("--start", default="22:00"); p.add_argument("--end", default="07:00")
    p.add_argument("--policy", choices=["hold", "skip"], default="hold")
    p.add_argument("--exempt", action="store_true", help="this notice may break quiet hours")
    a = p.parse_args(argv)
    try:
        now = datetime.fromisoformat(a.at) if a.at else datetime.now().astimezone()
        out = decide(now, parse_hm(a.start), parse_hm(a.end), a.policy, a.exempt)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr); return 2
    print(json.dumps(out, ensure_ascii=False)); return 0

if __name__ == "__main__":
    raise SystemExit(main())
