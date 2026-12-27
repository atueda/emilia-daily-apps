#!/usr/bin/env python3
"""再開点の札 (ResumePoint)
長い作業を止める時に、済み(done)／未確認(unconfirmed)／繰り返してはいけない(must_not_rerun)を
分けて残した断点JSONを検査する判定器。
- must_not_rerun には note(理由) が必須。理由なしの禁止は次に開く人が判断できない。
            state = "過ぎている" if r["overdue"] else f"あと{r['days_until_review']}日"
            print(f"見直し期限 {r['review_by']} ({state})")
- 再開の順序は unconfirmed だけ。done と must_not_rerun は再開対象に入れない。
入力: {"task":"...","stopped_on":"2026-12-27","review_by":"2026-12-30",
       "items":[{"name":"a","status":"done"}, ...]}
"""
import argparse, json, sys
from datetime import date
STATUSES = ("done", "unconfirmed", "must_not_rerun")
def _d(s, field):
    try: return date.fromisoformat(s)
    except Exception: raise ValueError(f"{field} must be YYYY-MM-DD")
def check(data, as_of):
    if not isinstance(data, dict): raise ValueError("input must be a JSON object")
    if not data.get("task"): raise ValueError("needs task")
    if not data.get("stopped_on"): raise ValueError("needs stopped_on")
    if not data.get("review_by"): raise ValueError("needs review_by")
    stopped = _d(data["stopped_on"], "stopped_on"); review = _d(data["review_by"], "review_by")
    asof = _d(as_of, "as_of")
    if review < stopped: raise ValueError("review_by is before stopped_on")
    items = data.get("items")
    if not isinstance(items, list): raise ValueError("items must be an array")
    seen=set(); counts={s:0 for s in STATUSES}; resume=[]
    for i,it in enumerate(items):
        if not isinstance(it, dict) or not it.get("name"): raise ValueError(f"#{i}: needs name")
        if it["name"] in seen: raise ValueError(f"#{i}: duplicate name {it['name']}")
        seen.add(it["name"])
        st = it.get("status")
        if st not in STATUSES: raise ValueError(f"#{i}: status must be one of {STATUSES}")
        counts[st]+=1
        if st=="must_not_rerun" and not it.get("note"): raise ValueError(f"#{i}: must_not_rerun needs note")
        if st=="unconfirmed": resume.append(it["name"])
    return {"task": data["task"], "total": len(items), "counts": counts,
            "resume_from": resume, "stopped_on": data["stopped_on"],
            "review_by": data["review_by"], "overdue": asof > review,
            "days_until_review": (review-asof).days}
def main():
    p=argparse.ArgumentParser(description="断点JSONの三区分を検査する")
    p.add_argument("file", nargs="?"); p.add_argument("--as-of", required=True)
    p.add_argument("--text", action="store_true"); p.add_argument("--strict", action="store_true", help="未確認あり/期限過ぎで終了コード2")
    a=p.parse_args()
    raw=open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read()
    try: r=check(json.loads(raw), a.as_of)
    except (ValueError, json.JSONDecodeError) as e: print(f"error: {e}", file=sys.stderr); return 1
    if a.text:
        if not r["total"]: print("項目なし (0件は正常ではなく未測定)")
        else:
            c=r["counts"]; print(f"課題 {r['task']}: 全{r['total']}件 / 済み{c['done']}件 / 未確認{c['unconfirmed']}件 / 繰り返してはいけない{c['must_not_rerun']}件")
            print(f"再開は未確認から: {', '.join(r['resume_from']) if r['resume_from'] else 'なし'}")
            state = "過ぎている" if r["overdue"] else "あと" + str(r["days_until_review"]) + "日"
            print(f"見直し期限 {r['review_by']} ({state})")
    else: print(json.dumps(r, ensure_ascii=False, indent=2))
    return 2 if a.strict and (r["counts"]["unconfirmed"] or r["overdue"]) else 0
if __name__=="__main__": sys.exit(main())
