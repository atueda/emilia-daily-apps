#!/usr/bin/env python3
"""切り出しの鮮度 (StaleCutout)
コピーした値(切り出し)が古くなったら、有効な数字の顔のままにせず「未判定」に落とす判定器。
期限は2種類: event(対象を変えうる出来事が起きたら失効、likely_changed) と
time(念のための時刻上限、just_in_case)。出来事失効を優先する。
入力: {"as_of":"2026-12-31","items":[{"id":"a","copied_at":"2026-12-30","valid_until":"2027-01-05","expiry_kind":"time","event_happened":false}]}
"""
import argparse, json, sys
from datetime import date

def parse_date(s, field):
    try:
        return date.fromisoformat(s)
    except Exception:
        raise ValueError(f"{field} must be YYYY-MM-DD: {s!r}")

def check_item(it, as_of):
    if not isinstance(it, dict) or not it.get("id"):
        raise ValueError("each item needs id")
    copied = parse_date(it.get("copied_at",""), "copied_at")
    until = parse_date(it.get("valid_until",""), "valid_until")
    kind = it.get("expiry_kind")
    if kind not in ("event","time"):
        raise ValueError("expiry_kind must be event or time")
    if copied > as_of:
        raise ValueError(f"copied_at after as_of for {it['id']}")
    event = bool(it.get("event_happened", False))
    if kind == "event" and event:
        verdict, reason = "stale_unjudged", "likely_changed"
    elif as_of > until:
        verdict = "stale_unjudged"
        reason = "likely_changed" if kind == "event" else "just_in_case"
    else:
        verdict, reason = "fresh", ""
    return {"id": it["id"], "verdict": verdict, "reason": reason, "expiry_kind": kind}

def check(data):
    if not isinstance(data, dict):
        raise ValueError("input must be a JSON object")
    as_of = parse_date(data.get("as_of",""), "as_of")
    items = data.get("items")
    if not isinstance(items, list):
        raise ValueError("items must be an array")
    seen=set(); results=[]
    for it in items:
        r = check_item(it, as_of)
        if r["id"] in seen: raise ValueError(f"duplicate id {r['id']}")
        seen.add(r["id"]); results.append(r)
    fresh = sum(1 for x in results if x["verdict"]=="fresh")
    stale = sum(1 for x in results if x["verdict"]=="stale_unjudged")
    likely = sum(1 for x in results if x["reason"]=="likely_changed")
    just = sum(1 for x in results if x["reason"]=="just_in_case")
    return {"total": len(results), "fresh": fresh, "stale_unjudged": stale,
            "likely_changed": likely, "just_in_case": just,
            "all_fresh": stale==0 and len(results)>0, "items": results}

def main():
    p=argparse.ArgumentParser(description="切り出しの鮮度を判定する")
    p.add_argument("file", nargs="?"); p.add_argument("--text", action="store_true")
    p.add_argument("--strict", action="store_true", help="古い切り出しがあれば終了コード2")
    a=p.parse_args()
    raw=open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read()
    try: r=check(json.loads(raw))
    except (ValueError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 1
    if a.text:
        if r["total"]==0: print("切り出しなし (0件は新鮮ではなく未測定)")
        else: print(f"全{r['total']}件 / 新鮮{r['fresh']} / 未判定(古い){r['stale_unjudged']} (変わった可能性{r['likely_changed']} / 念のため{r['just_in_case']})")
    else: print(json.dumps(r, ensure_ascii=False, indent=2))
    return 2 if a.strict and not r["all_fresh"] else 0
if __name__=="__main__": sys.exit(main())
