#!/usr/bin/env python3
"""期日の窓 (DueWindow)
期限一覧(JSON)を、基準日から見て 過ぎた/今日/もうすぐ(既定3日)/今週(既定7日)/まだ先 に仕分ける。
入力: [{"name":"申告書","due":"2026-01-10"}, ...] dueは YYYY-MM-DD のみ(時刻・TZ変換は扱わない)
"""
import argparse, json, sys
from datetime import date

def parse_date(s):
    try:
        y,m,d = str(s).split("-"); return date(int(y),int(m),int(d))
    except Exception: raise ValueError(f"bad date {s!r} (want YYYY-MM-DD)")

def classify(items, today, soon=3, week=7):
    if soon<0 or week<soon: raise ValueError("need 0 <= soon <= week")
    if not isinstance(items,list): raise ValueError("input must be a JSON array")
    out=[]
    for i,it in enumerate(items):
        if not isinstance(it,dict) or not it.get("name") or not it.get("due"):
            raise ValueError(f"#{i}: needs name and due")
        days=(parse_date(it["due"])-today).days
        bucket="overdue" if days<0 else "today" if days==0 else "soon" if days<=soon else "week" if days<=week else "later"
        out.append({"name":it["name"],"due":it["due"],"days":days,"bucket":bucket})
    out.sort(key=lambda x:(x["days"],x["name"]))
    counts={}
    for o in out: counts[o["bucket"]]=counts.get(o["bucket"],0)+1
    return {"today":today.isoformat(),"soon_days":soon,"week_days":week,"items":out,"counts":counts,
            "overdue":[o["name"] for o in out if o["bucket"]=="overdue"]}

LABELS={"overdue":"過ぎた","today":"今日","soon":"もうすぐ","week":"今週","later":"まだ先"}
def main():
    p=argparse.ArgumentParser(description="期限を基準日から仕分ける")
    p.add_argument("file",nargs="?"); p.add_argument("--today",help="基準日 YYYY-MM-DD (省略時は今日)")
    p.add_argument("--soon",type=int,default=3); p.add_argument("--week",type=int,default=7)
    p.add_argument("--text",action="store_true"); p.add_argument("--strict",action="store_true",help="過ぎたものがあれば終了コード2")
    a=p.parse_args()
    raw=open(a.file,encoding="utf-8").read() if a.file else sys.stdin.read()
    try:
        today=parse_date(a.today) if a.today else date.today()
        r=classify(json.loads(raw),today,a.soon,a.week)
    except (ValueError,json.JSONDecodeError) as e:
        print(f"error: {e}",file=sys.stderr); return 1
    if a.text:
        if not r["items"]: print("記録なし (0件は正常ではなく未測定)")
        for o in r["items"]:
            d=o["days"]; when=f"{-d}日過ぎ" if d<0 else "今日" if d==0 else f"あと{d}日"
            print(f"{o['name']}: {o['due']} [{LABELS[o['bucket']]}] {when}")
    else: print(json.dumps(r,ensure_ascii=False,indent=2))
    return 2 if a.strict and r["overdue"] else 0
if __name__=="__main__": sys.exit(main())
