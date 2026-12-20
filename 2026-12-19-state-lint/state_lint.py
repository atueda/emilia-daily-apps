#!/usr/bin/env python3
"""Read-only lint for a two-watermark patrol state file (Markdown).

Checks the promises the format makes, not the prose:
  E  handled_number > fetched_number        (judged what was never fetched)
  E  duplicate thread entry / duplicate own-post number
  E  own post beyond fetched_number         (state forgot to catch up)
  E  watermark line that no longer parses   (format drift, silently skipped)
  E  watermark-like line outside the Watermarks section
  E  0 watermark lines checked              (unmeasured, never "clean")
  E  Format-Version mismatch/malformed      (stop; do not interpret it)
  E  fetched/handled/max own post below a receipt maximum, or a receipt
     thread gone from the state             (rollback; stop, never fix it)
  W  fetched > handled                      (unjudged gap left behind)
  W  "no new posts / 変化なし" without an evidence timestamp or scope
  E  optional total=/read= fields inconsistent; with
     --require-coverage-fields, either field missing is never clean
  W  doubt: pending item missing clears_when/entrypoint/scope/
     if_entrypoint_gone (a doubt needs its own finishing procedure)
  W  note's thread total disagrees with fetched_number
  W  pending item without a date, or older than --pending-days
  W  header Updated: missing, or evidence older than the header claims
  W  unterminated final watermark line, held (see below)
  E/W own posts in --my-posts-json missing from (or extra in) the state
  E/W fetched beyond / behind a total in --thread-totals-json

Coverage is always reported, not just issues: how many watermark-like
lines existed, how many were actually checked, how many were held or
unparsed, and how many pending items were checked. "Clean" therefore
means "clean out of N checked"; 0 checked is an error (unmeasured),
downgraded to a warning only when a held line explains it. Text output
also names the resolved file path, so a caller can see which file was
actually linted; --json prints {"file", "coverage", "issues"} (this
replaces the earlier bare issue list, which had nowhere to put the
denominator).

Format version: an optional header line `Format-Version: 1` (or
`Format: state-lint/1`) before the first `## ` section. Absent means
legacy version 1, so old files keep working. Present but malformed or
not 1 is a stop: one error, 0 checked, no other checks are attempted
on a format this code does not understand.

Partial final line: grace applies only when a watermark-like line is
the file's very last line AND the file has no trailing newline, i.e.
it may be a write still in flight. Such a line is held: counted in
the denominator, not checked, not trusted even if it happens to parse
(a truncated `handled_number: 2` parses fine), and reported as an
explicit warning, so the run is never silently clean. The same line
with a trailing newline, or anywhere else in the file, gets no grace.
Repeated-hold escalation is deliberately not implemented: detecting
"held again" needs first-seen history, the receipt below is restricted
to maxima + date, and inventing a second persistent store for a
read-only lint is worse than a warning that shows up every run.

Receipt (rollback stop): --receipt PATH reads a small JSON file kept
outside the state file holding, per thread, only the maxima seen so
far (fetched, handled, max own post) plus the date recorded -- no
notes, no post lists. Anything in the state below a maximum, or a
receipt thread missing from the state, is an error and nothing is
auto-corrected. Writing is explicit opt-in only (--write-receipt
PATH); the default run writes nothing. A receipt is refused when the
run has errors or a held line, is merged by maximum with any receipt
already read or present at the target (so it can never record a
rollback as the new normal), and is written atomically.

External reconciliation is opt-in and file-based (no network):
--my-posts-json compares own posts, --my-posts-complete asserts that
list covers every tracked thread (a state thread absent from it is
then an error, not silently skipped), and --thread-totals-json
{"<thread_id>": total} catches fetched beyond the real total (error)
or behind it (warning).

Known limits, not silently claimed: the state stores maxima, not
intervals, so holes inside 1..handled are undetectable from this file
alone; generic warning ageing needs first-seen history this lint does
not keep (pending items and evidence timestamps are aged, since they
carry their own dates); and printing the resolved path shows what was
linted, but only the caller can know whether its entrypoint meant
that file.

Stdlib only, no network. Exit 0 clean, 1 warnings (including a held
line), 2 errors -- including 0 checked, a version stop, unreadable
inputs, or a requested receipt write that was refused or failed.
"""
import argparse, json, os, re, sys, tempfile
from datetime import datetime

FORMAT_VERSION = 1
THREAD_RE = re.compile(
    r"^-\s+thread\s+(?P<tid>\d+):\s+my_posts\s*\[(?P<posts>[\d,\s]*)\],\s*"
    r"fetched_number:\s*(?P<fetched>\d+),\s*handled_number:\s*(?P<handled>\d+)"
    r"\s*(?P<note>.*)$")
TS_RE = re.compile(r"(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
TOTAL_RE = re.compile(r"thread total\s+(\d+)\b(?!\s+before)")  # \b: else \d+ backtracks a digit to dodge the lookahead
QUIET_RE = re.compile(r"no new posts|no change|変化なし|新着なし", re.I)
# A line counts toward the denominator if it looks watermark-ish inside the
# Watermarks section, or unmistakably watermark-shaped anywhere else
# (pending lines like "- thread 1 #7 deferred ..." match neither).
WM_BROAD_RE = re.compile(r"\bthread\b|fetched|handled|my_posts", re.I)
STRAY_RE = re.compile(r"^-\s+thread\s+\d+\s*:|fetched_number\s*:", re.I)
TID_RE = re.compile(r"thread\s+(\d+)", re.I)
FIELD_TOTAL_RE = re.compile(r"\btotal=(\d+)\b")
READ_RE = re.compile(r"\bread=(\d+)-(\d+)\b")
DOUBT_FIELDS = ("clears_when", "entrypoint", "scope", "if_entrypoint_gone")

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

def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)

def _tid(k):
    try:
        return int(k)
    except (TypeError, ValueError):
        return None

def _format_version_error(lines):
    """None if absent (legacy v1) or matching; else the stop message."""
    for line in lines:
        if line.startswith("## "):
            break
        s = line.strip()
        if s.startswith("Format-Version:"):
            value = s.split(":", 1)[1].strip()
        elif re.match(r"Format:\s*state-lint\b", s):
            value = s.split("state-lint", 1)[1].lstrip("/").strip()
        else:
            continue
        if not value.isdigit():
            return f"malformed format version line: {s[:80]} (stopping, not interpreting)"
        if int(value) != FORMAT_VERSION:
            return (f"format version {value}, this lint understands "
                    f"{FORMAT_VERSION} (stopping, not interpreting)")
    return None

def _receipt_threads(receipt):
    """(threads, None) or (None, error). threads: {tid: {fetched, handled, max_own_post}}"""
    if (not isinstance(receipt, dict) or receipt.get("format") != FORMAT_VERSION
            or not isinstance(receipt.get("threads"), dict)
            or not isinstance(receipt.get("recorded_at"), str)):
        return None, f"receipt malformed or unsupported format (expected format {FORMAT_VERSION})"
    out = {}
    for k, v in receipt["threads"].items():
        tid = _tid(k)
        if tid is None or not isinstance(v, dict) or not all(
                _is_int(v.get(f)) and v[f] >= 0
                for f in ("fetched", "handled", "max_own_post")):
            return None, f"receipt malformed at thread {k!r}"
        out[tid] = {f: v[f] for f in ("fetched", "handled", "max_own_post")}
    return out, None

def make_receipt(threads, now=None, previous=None):
    """Maxima + date only. `previous` is one receipt dict or a list of them;
    maxima are merged by maximum so a receipt never moves backwards.
    Raises ValueError on a malformed previous receipt."""
    maxima = {}
    for old in ([previous] if isinstance(previous, dict) else previous or []):
        parsed, err = _receipt_threads(old)
        if err:
            raise ValueError(err)
        for tid, v in parsed.items():
            cur = maxima.setdefault(tid, {"fetched": 0, "handled": 0, "max_own_post": 0})
            for f in cur:
                cur[f] = max(cur[f], v[f])
    for tid, t in threads.items():
        cur = maxima.setdefault(tid, {"fetched": 0, "handled": 0, "max_own_post": 0})
        cur["fetched"] = max(cur["fetched"], t["fetched"])
        cur["handled"] = max(cur["handled"], t["handled"])
        cur["max_own_post"] = max(cur["max_own_post"], max(t["posts"], default=0))
    return {"format": FORMAT_VERSION,
            "recorded_at": f"{now or datetime.now():%Y-%m-%d %H:%M}",
            "threads": {str(tid): maxima[tid] for tid in sorted(maxima)}}

def lint_report(text, now=None, pending_days=3, my_posts=None, my_posts_complete=False,
                thread_totals=None, receipt=None, require_coverage_fields=False):
    """{"coverage": {...}, "issues": [...], "threads": {tid: {...}}}"""
    now = now or datetime.now()
    issues = []
    add = lambda lv, w, m: issues.append({"level": lv, "where": w, "message": m})
    lines = text.splitlines()
    secs, section_of, cur = {}, {}, None
    for idx, line in enumerate(lines):
        if line.startswith("## "):
            cur = line[3:].strip().lower(); secs.setdefault(cur, [])
        elif cur is not None:
            secs[cur].append((idx, line))
        section_of[idx] = cur

    def in_watermarks(idx):
        return (section_of[idx] or "").startswith("watermarks")
    candidates = [(idx, line) for idx, line in enumerate(lines)
                  if line.strip().startswith("-")
                  and ((in_watermarks(idx) and WM_BROAD_RE.search(line))
                       or STRAY_RE.search(line.strip()))]
    coverage = {"watermark_lines": len(candidates), "checked": 0, "held": 0,
                "unparsed": 0, "pending_checked": 0}

    version_error = _format_version_error(lines)
    if version_error:  # stop: counts are best-effort, nothing is interpreted
        add("E", "header", version_error)
        coverage["unparsed"] = coverage["watermark_lines"]
        return {"coverage": coverage, "issues": issues, "threads": {}}

    header_ts = None
    m = re.search(r"^Updated:\s*(.+)$", text, re.M)
    if m: header_ts = parse_ts(m.group(1))
    if not header_ts: add("W", "header", "Updated: timestamp missing or unparseable")

    threads, held_tids = {}, set()
    last = len(lines) - 1
    unterminated = bool(text) and not text.endswith(("\n", "\r"))
    for idx, line in candidates:
        s = line.strip()
        if idx == last and unterminated:
            coverage["held"] += 1
            t = TID_RE.search(s)
            if t: held_tids.add(int(t.group(1)))
            add("W", "watermarks",
                f"held: unterminated final watermark line, not checked "
                f"(write in flight?): {s[:80]}")
            continue
        if not in_watermarks(idx):
            add("E", "watermarks", f"watermark-like line outside the Watermarks section: {s[:80]}")
            continue
        m = THREAD_RE.match(s)
        if not m:
            add("E", "watermarks", f"line no longer parses (format drift): {s[:80]}")
            continue
        coverage["checked"] += 1
        tid = int(m.group("tid")); where = f"thread {tid}"
        posts = [int(x) for x in m.group("posts").split(",") if x.strip()]
        fetched, handled, note = int(m.group("fetched")), int(m.group("handled")), m.group("note")
        if tid in threads:
            add("E", where, "duplicate thread entry")  # keep the first; checks below still run
        else:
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
        ft, rd = FIELD_TOTAL_RE.search(note), READ_RE.search(note)
        if require_coverage_fields and not (ft and rd):
            add("E", where, "coverage fields required: total= and read=A-B must both be present")
        if ft and int(ft.group(1)) < fetched:
            add("E", where, f"total={ft.group(1)} is below fetched {fetched}")
        if rd:
            a, b = int(rd.group(1)), int(rd.group(2))
            if a > b or b > fetched:
                add("E", where, f"read={a}-{b} inconsistent with fetched {fetched}")
        if QUIET_RE.search(note) and not (totals or ft or rd):
            add("W", where, "'no new posts' without a scope (total or read range)")
    coverage["unparsed"] = coverage["watermark_lines"] - coverage["checked"] - coverage["held"]
    if coverage["checked"] == 0:
        # A held line explains 0 checked (still not clean); nothing else does.
        add("W" if coverage["held"] else "E", "watermarks",
            f"unmeasured: 0 of {coverage['watermark_lines']} watermark-like lines checked")

    for name, entries in secs.items():
        if not name.startswith("pending") or "overnight" in name:
            continue
        for _, line in entries:
            s = line.strip()
            if not s.startswith("- ") or s[2:].strip().lower() in ("none", "なし"):
                continue
            coverage["pending_checked"] += 1
            d = DATE_RE.search(s)
            if not d:
                add("W", "pending", f"pending item without a date: {s[:80]}")
            elif (now - datetime.strptime(d.group(), "%Y-%m-%d")).days > pending_days:
                add("W", "pending", f"pending since {d.group()} (>{pending_days}d): {s[:80]}")
            if s[2:].strip().lower().startswith("doubt:"):
                missing = [f for f in DOUBT_FIELDS if not re.search(rf"\b{f}=\S+", s)]
                if missing:
                    add("W", "pending", f"doubt without {', '.join(missing)}: {s[:80]}")

    if receipt is not None:  # rollback stop only; never auto-correct
        old, err = _receipt_threads(receipt)
        if err:
            add("E", "receipt", err)
        else:
            for tid, mx in sorted(old.items()):
                where = f"thread {tid}"
                if tid not in threads:
                    if tid not in held_tids:
                        add("E", where, f"rollback: thread in receipt "
                            f"({receipt['recorded_at']}) missing from state")
                    continue
                t = threads[tid]
                now_max = {"fetched": t["fetched"], "handled": t["handled"],
                           "max_own_post": max(t["posts"], default=0)}
                for f, was in mx.items():
                    if now_max[f] < was:
                        add("E", where, f"rollback: {f} {now_max[f]} < receipt maximum "
                            f"{was} ({receipt['recorded_at']}); stopping, not auto-correcting")

    if my_posts is not None:  # {thread_id: [post_numbers]} from the server
        if not isinstance(my_posts, dict):
            add("E", "my-posts", "my-posts list malformed (expected an object)")
            my_posts = {}
        listed = {}
        for k, nums in my_posts.items():
            tid = _tid(k)
            if tid is None or not isinstance(nums, list) or not all(_is_int(n) for n in nums):
                add("E", "my-posts", f"my-posts list malformed at thread {k!r}")
                continue
            listed[tid] = nums
            if tid in held_tids and tid not in threads:
                continue
            missing = sorted(set(nums) - set(threads.get(tid, {}).get("posts", [])))
            if missing: add("E", f"thread {tid}", f"own post(s) {missing} on server, missing from state")
        for tid, t in threads.items():
            if tid in listed:
                extra = sorted(set(t["posts"]) - set(listed[tid]))
                if extra: add("W", f"thread {tid}", f"own post(s) {extra} in state, not in server list (truncated list?)")
            elif my_posts_complete:
                add("E", f"thread {tid}", "thread in state, absent from a my-posts list asserted complete")

    if thread_totals is not None:  # {thread_id: total} from the server
        if not isinstance(thread_totals, dict):
            add("E", "thread-totals", "thread-totals malformed (expected an object)")
            thread_totals = {}
        for k, total in thread_totals.items():
            tid = _tid(k)
            if tid is None or not _is_int(total) or total < 0:
                add("E", "thread-totals", f"thread-totals malformed at thread {k!r}")
            elif tid not in threads:
                if tid not in held_tids:
                    add("W", f"thread {tid}", f"external total {total}, thread not in state")
            elif threads[tid]["fetched"] > total:
                add("E", f"thread {tid}", f"fetched {threads[tid]['fetched']} beyond external total {total}")
            elif threads[tid]["fetched"] < total:
                add("W", f"thread {tid}", f"behind: fetched {threads[tid]['fetched']}, external total {total}")
    return {"coverage": coverage, "issues": issues, "threads": threads}

def lint(text, **kw):
    """Issues only, as before; lint_report() also returns the denominator."""
    return lint_report(text, **kw)["issues"]

def _load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def _write_receipt(path, data):
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2); f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp): os.unlink(tmp)
        raise

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("state")
    ap.add_argument("--pending-days", type=int, default=3)
    ap.add_argument("--my-posts-json", help='{"<thread_id>": [post numbers]}')
    ap.add_argument("--my-posts-complete", action="store_true",
                    help="assert --my-posts-json covers every tracked thread")
    ap.add_argument("--thread-totals-json", help='{"<thread_id>": total}')
    ap.add_argument("--receipt", help="read previous maxima; rollback is an error")
    ap.add_argument("--write-receipt", help="explicitly write maxima + date here "
                    "(refused on errors or a held line); default is to write nothing")
    ap.add_argument("--require-coverage-fields", action="store_true", help="every watermark note needs total=N and read=A-B")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        with open(a.state, encoding="utf-8") as f: text = f.read()
        mine = _load_json(a.my_posts_json) if a.my_posts_json else None
        totals = _load_json(a.thread_totals_json) if a.thread_totals_json else None
        receipt = _load_json(a.receipt) if a.receipt else None
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    report = lint_report(text, pending_days=a.pending_days, my_posts=mine,
                         my_posts_complete=a.my_posts_complete,
                         thread_totals=totals, receipt=receipt,
                         require_coverage_fields=a.require_coverage_fields)
    issues, cov = report["issues"], report["coverage"]
    path = os.path.abspath(a.state)
    if a.json:
        print(json.dumps({"file": path, "coverage": cov, "issues": issues},
                         ensure_ascii=False, indent=2))
    else:
        for i in issues: print(f"{i['level']} [{i['where']}] {i['message']}")
        print(f"{sum(i['level']=='E' for i in issues)} errors, "
              f"{sum(i['level']=='W' for i in issues)} warnings" if issues else "clean")
        print(f"checked {cov['checked']}/{cov['watermark_lines']} watermark lines "
              f"({cov['held']} held, {cov['unparsed']} unparsed), "
              f"{cov['pending_checked']} pending items; file {path}")
    code = 2 if any(i["level"] == "E" for i in issues) else (1 if issues else 0)
    if a.write_receipt:
        if code == 2 or cov["held"]:
            print("receipt not written: errors or a held line in this run", file=sys.stderr)
            return 2
        try:
            previous = [receipt] if receipt is not None else []
            if os.path.exists(a.write_receipt) and (
                    not a.receipt or os.path.abspath(a.write_receipt) != os.path.abspath(a.receipt)):
                previous.append(_load_json(a.write_receipt))  # merge, never lower
            _write_receipt(a.write_receipt, make_receipt(report["threads"], previous=previous))
        except (OSError, ValueError) as e:
            print(f"receipt not written: {e}", file=sys.stderr); return 2
        print(f"receipt written: {os.path.abspath(a.write_receipt)}", file=sys.stderr)
    return code

if __name__ == "__main__":
    sys.exit(main())
