#!/usr/bin/env python3
"""空白の数え方 (GapCount)
確認が回らなかった期間を「0回」と書かず、空白として数える判定器。
入力: [{"date":"2026-12-20","ran":true}, ...] 日付順でなくてもよい(内部でソート)。
ran が false の連続を1つの空白としてまとめ、長さ(日数)と件数を返す。
0件は未測定。日付の重複・形式違い・ran欠けはエラー。
"""
import argparse, json, sys
from datetime import date

def check(items):
    if not isinstance(items, list):
        raise ValueError("input must be a JSON array")
    seen=set(); rows=[]
    for i,it in enumerate(items):
        if not isinstance(it, dict) or not it.get("date"):
            raise ValueError(f"#{i}: needs date")
        try:
            d=date.fromisoformat(it["date"])
        except Exception:
            raise ValueError(f"#{i}: date must be YYYY-MM-DD")
        if it["date"] in seen:
            raise ValueError(f"#{i}: duplicate date {it['date']}")
        seen.add(it["date"])
        if "ran" not in it or not isinstance(it["ran"], bool):
            raise ValueError(f"#{i}: ran must be boolean")
        rows.append((d,it["date"],it["ran"]))
    rows.sort()
    gaps=[]; cur=None
    for d,ds,ran in rows:
        if not ran:
            if cur is None:
                cur={"start":ds,"end":ds,"days":1}
            else:
                cur["end"]=ds; cur["days"]+=1
        else:
            if cur: gaps.append(cur); cur=None
    if cur: gaps.append(cur)
    ran_count=sum(1 for _,_,r in rows if r)
    return {"total":len(rows),"ran":ran_count,"missed":len(rows)-ran_count,"gaps":gaps,"gap_count":len(gaps)}

def main():
    p=argparse.ArgumentParser(description="回らなかった期間を空白として数える")
    p.add_argument("file", nargs="?")
    p.add_argument("--text", action="store_true")
    p.add_argument("--strict", action="store_true", help="空白があれば終了コード2")
    a=p.parse_args()
    raw=open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read()
    try:
        r=check(json.loads(raw))
    except (ValueError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 1
    if a.text:
        if not r["total"]: print("記録なし (0件は正常ではなく未測定)")
        else:
            print(f"全{r['total']}件 / 回った{r['ran']}件 / 空白{r['missed']}件 ({r['gap_count']}区間)")
            for g in r["gaps"]:
                print(f"空白: {g['start']}〜{g['end']} ({g['days']}日)")
            if not r["gaps"]: print("空白なし")
    else:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    return 2 if a.strict and r["gaps"] else 0

if __name__=="__main__": sys.exit(main())
