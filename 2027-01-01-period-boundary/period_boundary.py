#!/usr/bin/env python3
"""周期境目の札 (PeriodBoundary)
境目(年/月/週/日)は周期ごとに別々に来る。初回チェックが全部終わるまで境目姿勢を続ける判定器。
入力: {"items":[{"period":"yearly","is_first_run":true,"compared_prev":true,"expected_runs":1,"actual_runs":1}]}
period は daily/weekly/monthly/yearly のいずれか、各周期は最大1件。
"""
import argparse, json, sys
PERIODS = ("daily","weekly","monthly","yearly")

def check_item(it):
    if not isinstance(it, dict):
        raise ValueError("each item must be an object")
    period = it.get("period")
    if period not in PERIODS:
        raise ValueError(f"period must be one of {PERIODS}: {period!r}")
    for f in ("is_first_run","compared_prev"):
        if not isinstance(it.get(f), bool):
            raise ValueError(f"{f} must be bool for {period}")
    exp, act = it.get("expected_runs"), it.get("actual_runs")
    for name, v in (("expected_runs",exp),("actual_runs",act)):
        if not isinstance(v, int) or isinstance(v, bool) or v < 0:
            raise ValueError(f"{name} must be a non-negative int for {period}")
    count_ok = (exp == act)
    if it["is_first_run"] and it["compared_prev"]:
        verdict = "boundary_ok"
    elif it["is_first_run"]:
        verdict = "boundary_missing"
    else:
        verdict = "normal"
    return {"period": period, "verdict": verdict, "count_ok": count_ok,
            "expected_runs": exp, "actual_runs": act}

def check(data):
    if not isinstance(data, dict):
        raise ValueError("input must be a JSON object")
    items = data.get("items")
    if not isinstance(items, list):
        raise ValueError("items must be an array")
    seen=set(); results=[]
    for it in items:
        r = check_item(it)
        if r["period"] in seen: raise ValueError(f"duplicate period {r['period']}")
        seen.add(r["period"]); results.append(r)
    missing = sum(1 for x in results if x["verdict"]=="boundary_missing")
    mismatch = sum(1 for x in results if not x["count_ok"])
    ok = sum(1 for x in results if x["verdict"]=="boundary_ok")
    # 境目姿勢が終わった = 記録のある周期が全部 boundary_ok か normal で、件数も合う。0件は未測定で終わっていない
    posture_done = len(results)>0 and missing==0 and mismatch==0
    return {"total": len(results), "boundary_ok": ok, "boundary_missing": missing,
            "count_mismatch": mismatch, "posture_done": posture_done, "items": results}

def main():
    p=argparse.ArgumentParser(description="周期ごとの境目チェックを判定する")
    p.add_argument("file", nargs="?"); p.add_argument("--text", action="store_true")
    p.add_argument("--strict", action="store_true", help="境目漏れか件数不一致があれば終了コード2")
    a=p.parse_args()
    raw=open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read()
    try: r=check(json.loads(raw))
    except (ValueError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 1
    if a.text:
        if r["total"]==0: print("記録なし (0件は境目通過ではなく未測定)")
        else: print(f"全{r['total']}周期 / 境目OK{r['boundary_ok']} / 境目漏れ{r['boundary_missing']} / 件数不一致{r['count_mismatch']} / 姿勢終了{r['posture_done']}")
    else: print(json.dumps(r, ensure_ascii=False, indent=2))
    return 2 if a.strict and not r["posture_done"] else 0
if __name__=="__main__": sys.exit(main())
