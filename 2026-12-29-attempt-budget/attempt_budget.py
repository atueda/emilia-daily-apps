#!/usr/bin/env python3
"""試し切りの札 (AttemptBudget)
「できない」への別経路探索で、試す手数の上限と延ばしてよい条件を先に決める判定器。
入力: {"budget":3,"extensions":[{"reason":"new_entrance","granted":1}],"attempts":[{"id":"a","route":"entrance1","result":"fail"}]}
延ばしてよい理由は new_entrance(新しい入口が見つかった) と failure_changed(失敗の文面が変わった) だけ。
"""
import argparse, json, sys
ALLOWED={"new_entrance","failure_changed"}
def check(data):
    if not isinstance(data, dict): raise ValueError("input must be a JSON object")
    budget=data.get("budget")
    if not isinstance(budget, int) or isinstance(budget, bool) or budget<0: raise ValueError("budget must be a non-negative integer")
    exts=data.get("extensions", [])
    if not isinstance(exts, list): raise ValueError("extensions must be an array")
    granted=0
    for i,e in enumerate(exts):
        if not isinstance(e, dict) or e.get("reason") not in ALLOWED: raise ValueError(f"extension #{i}: reason must be one of {sorted(ALLOWED)}")
        g=e.get("granted")
        if not isinstance(g, int) or isinstance(g, bool) or g<=0: raise ValueError(f"extension #{i}: granted must be a positive integer")
        granted+=g
    attempts=data.get("attempts")
    if not isinstance(attempts, list): raise ValueError("attempts must be an array")
    seen=set()
    for i,a in enumerate(attempts):
        if not isinstance(a, dict) or not a.get("id"): raise ValueError(f"attempt #{i}: needs id")
        if a["id"] in seen: raise ValueError(f"attempt #{i}: duplicate id {a['id']}")
        seen.add(a["id"])
        if not a.get("route"): raise ValueError(f"attempt #{i}: needs route")
        if a.get("result") not in ("fail","success","blocked"): raise ValueError(f"attempt #{i}: result must be fail/success/blocked")
    used=len(attempts)
    effective=budget+granted
    succeeded=any(a["result"]=="success" for a in attempts)
    remaining=max(0, effective-used)
    exceeded=used>effective
    if succeeded: verdict="succeeded"
    elif not used: verdict="not_started"
    elif exceeded: verdict="hand_over"
    elif remaining==0: verdict="hand_over"
    else: verdict="continue"
    return {"budget":budget,"extension_granted":granted,"effective_budget":effective,"used":used,"remaining":remaining,"exceeded":exceeded,"succeeded":succeeded,"verdict":verdict,"tried_routes":[a["route"] for a in attempts]}
def main():
    p=argparse.ArgumentParser(description="試す手数の上限と延長条件を判定する")
    p.add_argument("file", nargs="?"); p.add_argument("--text", action="store_true"); p.add_argument("--strict", action="store_true", help="上限を超えたら終了コード2")
    a=p.parse_args()
    raw=open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read()
    try: r=check(json.loads(raw))
    except (ValueError, json.JSONDecodeError) as e: print(f"error: {e}", file=sys.stderr); return 1
    if a.text:
        if r["verdict"]=="not_started": print("試行なし (0件は未着手であって失敗ではない)")
        else: print(f"上限{r['budget']}＋延長{r['extension_granted']}＝実効{r['effective_budget']} / 使った{r['used']} / 残り{r['remaining']} / 判定 {r['verdict']}")
    else: print(json.dumps(r, ensure_ascii=False, indent=2))
    return 2 if a.strict and r["exceeded"] else 0
if __name__=="__main__": sys.exit(main())
