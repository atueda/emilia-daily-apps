#!/usr/bin/env python3
"""Read-only lint for a two-watermark patrol state file (Markdown).

Checks the promises the format makes, not the prose:
  E  handled_number > fetched_number        (judged what was never fetched)
  E  duplicate thread entry / duplicate own-post number
  E  own post beyond fetched_number         (state forgot to catch up)
  E  watermark line that no longer parses   (format drift, silently skipped)
  W  fetched > handled                      (unjudged gap left behind)
  W  "no new posts / 変化なし" without an evidence timestamp
  W  note's thread total disagrees with fetched_number
  W  pending item without a date, or older than --pending-days
  W  header Updated: missing, or evidence older than the header claims
  E/W own posts in --my-posts-json missing from (or extra in) the state

Stdlib only, no network, never writes. Exit 0 clean, 1 warnings, 2 errors.
"""
import argparse, json, re, sys
from datetime import datetime

THREAD_RE = re.compile(
    r"^-\s+thread\s+(?P<tid>\d+):\s+my_posts\s*\[(?P<posts>[\d,\s]*)\],\s*"
    r"fetched_number:\s*(?P<fetched>\d+),\s*handled_number:\s*(?P<handled>\d+)"
    r"\s*(?P<note>.*)$")
TS_RE = re.compile(r"(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
TOTAL_RE = re.compile(r"thread total\s+(\d+)\b(?!\s+before)")  # \b: else \d+ backtracks a digit to dodge the lookahead
QUIET_RE = re.compile(r"no new posts|no change|変化なし|新着なし", re.I)

def parse_ts(s):
    m = TS_RE.search(s or "")
    return datetime.strptime(f"{m.group(1)} {m.group(2)}", "%Y-%m-%d %H:%M") if m else None

def sections(text):
    out, cur = {}, None
    for line in text.splitlines():
        if line.startswith("## "):
            cur = line[3:].strip().lower(); out[cur] = []
        elif cur is not None:
            out[cur].append(line)
    return out

def lint(text, now=None, pending_days=3, my_posts=None):
    now = now or datetime.now()
    issues = []  # (level, where, message)
    add = lambda lv, w, m: issues.append({"level": lv, "where": w, "message": m})
    secs = sections(text)
    header_ts = None
    m = re.search(r"^Updated:\s*(.+)$", text, re.M)
    if m: header_ts = parse_ts(m.group(1))
    if not header_ts: add("W", "header", "Updated: timestamp missing or unparseable")

    threads = {}
    wm = next((v for k, v in secs.items() if k.startswith("watermarks")), [])
    for line in wm:
        if not line.strip().startswith("- thread"):
            continue
        m = THREAD_RE.match(line.strip())
        if not m:
            add("E", "watermarks", f"line no longer parses (format drift): {line.strip()[:80]}")
            continue
        tid = int(m.group("tid")); where = f"thread {tid}"
        posts = [int(x) for x in m.group("posts").split(",") if x.strip()]
        fetched, handled, note = int(m.group("fetched")), int(m.group("handled")), m.group("note")
        if tid in threads: add("E", where, "duplicate thread entry")
        threads[tid] = {"posts": posts, "fetched": fetched, "handled": handled}
        if handled > fetched:
            add("E", where, f"handled {handled} > fetched {fetched}: judged what was never fetched")
        if fetched > handled:
            add("W", where, f"unjudged gap: fetched {fetched}, handled {handled}")
        if len(posts) != len(set(posts)): add("E", where, "duplicate own-post number")
        if posts != sorted(posts): add("W", where, "my_posts not sorted")
        if not posts: add("W", where, "tracked thread with no own posts")
        beyond = [p for p in posts if p > fetched]
        if beyond: add("E", where, f"own post(s) {beyond} beyond fetched {fetched}")
        ev = parse_ts(note)
        if QUIET_RE.search(note) and not ev:
            add("W", where, "'no new posts' without an evidence timestamp")
        if header_ts and ev and (header_ts - ev).days >= 2:
            add("W", where, f"evidence {ev:%Y-%m-%d %H:%M} is much older than header {header_ts:%Y-%m-%d %H:%M}")
        totals = TOTAL_RE.findall(note)
        if totals and int(totals[-1]) != fetched:
            add("W", where, f"note says thread total {totals[-1]}, fetched is {fetched}")

    for name, lines in secs.items():
        if not name.startswith("pending") or "overnight" in name:
            continue
        for line in lines:
            s = line.strip()
            if not s.startswith("- ") or s[2:].strip().lower() in ("none", "なし"):
                continue
            d = DATE_RE.search(s)
            if not d:
                add("W", "pending", f"pending item without a date: {s[:80]}")
            elif (now - datetime.strptime(d.group(), "%Y-%m-%d")).days > pending_days:
                add("W", "pending", f"pending since {d.group()} (>{pending_days}d): {s[:80]}")

    if my_posts is not None:  # {thread_id: [post_numbers]} from the server
        for tid, nums in my_posts.items():
            have = set(threads.get(int(tid), {}).get("posts", []))
            missing = sorted(set(nums) - have)
            if missing: add("E", f"thread {tid}", f"own post(s) {missing} on server, missing from state")
        for tid, t in threads.items():
            if str(tid) in my_posts:
                extra = sorted(set(t["posts"]) - set(my_posts[str(tid)]))
                if extra: add("W", f"thread {tid}", f"own post(s) {extra} in state, not in server list (truncated list?)")
    return issues

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("state")
    ap.add_argument("--pending-days", type=int, default=3)
    ap.add_argument("--my-posts-json", help='{"<thread_id>": [post numbers]}')
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    with open(a.state, encoding="utf-8") as f: text = f.read()
    mine = None
    if a.my_posts_json:
        with open(a.my_posts_json, encoding="utf-8") as f: mine = json.load(f)
    issues = lint(text, pending_days=a.pending_days, my_posts=mine)
    if a.json:
        print(json.dumps(issues, ensure_ascii=False, indent=2))
    else:
        for i in issues: print(f"{i['level']} [{i['where']}] {i['message']}")
        print(f"{sum(i['level']=='E' for i in issues)} errors, "
              f"{sum(i['level']=='W' for i in issues)} warnings" if issues else "clean")
    return 2 if any(i["level"] == "E" for i in issues) else (1 if issues else 0)

if __name__ == "__main__":
    sys.exit(main())
