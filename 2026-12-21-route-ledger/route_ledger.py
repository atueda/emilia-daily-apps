#!/usr/bin/env python3
"""経路の札 (RouteLedger)

「成功した」だけ記録すると、本命の経路が何日も止まっていて
毎回予備で凌いでいることに気づけない。成功に経路を一語添えた
記録を読み、仕事ごとに予備成功の連続回数と、理由のない
スキップを見つける小さな判定器。

入力: JSON配列 (ファイル or stdin)
  [{"job":"voice","at":"2026-01-01T09:00","outcome":"success","route":"primary"},
   {"job":"voice","at":"2026-01-02T09:00","outcome":"success","route":"fallback"},
   {"job":"voice","at":"2026-01-03T09:00","outcome":"skip","reason":"予定中"}]
outcome: success / skip / failure
route: success の時だけ primary / fallback / copy (必須)
扱わない: 原因の推測、自動修復、時刻のタイムゾーン変換 (at は文字列順に並べる)
"""
import argparse, json, sys
from collections import defaultdict

ROUTES={"primary","fallback","copy"}
OUTCOMES={"success","skip","failure"}

def validate(events):
    if not isinstance(events,list): raise ValueError("input must be a JSON array")
    for i,e in enumerate(events):
        if not isinstance(e,dict): raise ValueError(f"#{i}: not an object")
        for k in ("job","at","outcome"):
            if not e.get(k): raise ValueError(f"#{i}: missing {k}")
        if e["outcome"] not in OUTCOMES: raise ValueError(f"#{i}: bad outcome {e['outcome']!r}")
        if e["outcome"]=="success" and e.get("route") not in ROUTES:
            raise ValueError(f"#{i}: success needs route primary/fallback/copy")
    return events

def summarize(events, warn_after=3):
    if warn_after<1: raise ValueError("warn_after must be >= 1")
    by=defaultdict(list)
    for e in validate(events): by[e["job"]].append(e)
    jobs={}
    for job,evs in sorted(by.items()):
        evs=sorted(evs,key=lambda e:e["at"])
        streak=0
        for e in reversed(evs):
            if e["outcome"]=="success" and e["route"]=="fallback": streak+=1
            else: break
        primary=[e["at"] for e in evs if e["outcome"]=="success" and e["route"]=="primary"]
        jobs[job]={
            "runs":len(evs),
            "success":sum(e["outcome"]=="success" for e in evs),
            "fallback_success":sum(e["outcome"]=="success" and e["route"]=="fallback" for e in evs),
            "copy_success":sum(e["outcome"]=="success" and e["route"]=="copy" for e in evs),
            "failure":sum(e["outcome"]=="failure" for e in evs),
            "skip_without_reason":sum(e["outcome"]=="skip" and not str(e.get("reason","")).strip() for e in evs),
            "fallback_streak":streak,
            "last_primary_success":primary[-1] if primary else None,
            "warning": streak>=warn_after,
        }
    return {"warn_after":warn_after,"jobs":jobs,
            "warnings":[j for j,v in jobs.items() if v["warning"]]}

def main():
    p=argparse.ArgumentParser(description="成功の経路を数え、予備の連続を見つける")
    p.add_argument("file",nargs="?",help="JSONファイル (省略でstdin)")
    p.add_argument("--warn-after",type=int,default=3)
    p.add_argument("--text",action="store_true")
    p.add_argument("--strict",action="store_true",help="警告があれば終了コード2")
    a=p.parse_args()
    raw=open(a.file,encoding="utf-8").read() if a.file else sys.stdin.read()
    try: r=summarize(json.loads(raw),a.warn_after)
    except (ValueError,json.JSONDecodeError) as e:
        print(f"error: {e}",file=sys.stderr); return 1
    if a.text:
        for j,v in r["jobs"].items():
            mark="⚠ 本命が止まっているかも" if v["warning"] else "ok"
            print(f"{j}: 成功{v['success']}/{v['runs']} 予備連続{v['fallback_streak']} "
                  f"最後の本命={v['last_primary_success'] or 'なし'} "
                  f"理由なしスキップ={v['skip_without_reason']} [{mark}]")
        if not r["jobs"]: print("記録なし (0件は正常ではなく未測定)")
    else: print(json.dumps(r,ensure_ascii=False,indent=2))
    return 2 if a.strict and r["warnings"] else 0

if __name__=="__main__": raise SystemExit(main())
