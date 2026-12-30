#!/usr/bin/env python3
"""漏れの群れ (LeakCluster)
1件の漏れ(登録漏れ・落とし)を見つけたら、同型を横に探す判定器。
同型 = 同じ入口(source) / 同じ閉じ文(wording) / 同じ日(date) のいずれかを共有。
入力: {"items":[{"id":"a","source":"form","wording":"done","date":"2026-12-28","leaked":true}, ...]}
"""
import argparse, json, sys
FIELDS=("source","wording","date")
def check(data):
    if not isinstance(data, dict): raise ValueError("input must be a JSON object")
    items=data.get("items")
    if not isinstance(items, list): raise ValueError("items must be an array")
    seen=set()
    for i,it in enumerate(items):
        if not isinstance(it, dict) or not it.get("id"): raise ValueError(f"#{i}: needs id")
        if it["id"] in seen: raise ValueError(f"#{i}: duplicate id {it['id']}")
        seen.add(it["id"])
        for f in FIELDS:
            if not it.get(f): raise ValueError(f"#{i}: needs {f}")
        if not isinstance(it.get("leaked"), bool): raise ValueError(f"#{i}: leaked must be boolean")
    leaked=[it for it in items if it["leaked"]]
    clusters=[]
    neighbours=set()
    for lk in leaked:
        matched=[]
        for it in items:
            if it["id"]==lk["id"]: continue
            shared=[f for f in FIELDS if it[f]==lk[f]]
            if shared: matched.append({"id":it["id"],"shared":shared,"already_leaked":it["leaked"]})
        for m in matched: neighbours.add(m["id"])
        clusters.append({"leaked_id":lk["id"],"neighbours":matched,"neighbour_count":len(matched)})
    return {"total":len(items),"leaked_count":len(leaked),"clusters":clusters,"unique_neighbours":sorted(neighbours),"unique_neighbour_count":len(neighbours)}
def main():
    p=argparse.ArgumentParser(description="漏れの同型を横に探す")
    p.add_argument("file", nargs="?"); p.add_argument("--text", action="store_true"); p.add_argument("--strict", action="store_true", help="同型の仲間がいたら終了コード2")
    a=p.parse_args()
    raw=open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read()
    try: r=check(json.loads(raw))
    except (ValueError, json.JSONDecodeError) as e: print(f"error: {e}", file=sys.stderr); return 1
    if a.text:
        if not r["total"]: print("項目なし (0件は正常ではなく未測定)")
        else:
            print(f"全{r['total']}件 / 漏れ{r['leaked_count']}件 / 同型の仲間(重複なし){r['unique_neighbour_count']}件")
            for c in r["clusters"]: print(f"漏れ {c['leaked_id']}: 仲間{c['neighbour_count']}件 [{', '.join(m['id'] for m in c['neighbours'])}]")
    else: print(json.dumps(r, ensure_ascii=False, indent=2))
    return 2 if a.strict and r["unique_neighbour_count"] else 0
if __name__=="__main__": sys.exit(main())
