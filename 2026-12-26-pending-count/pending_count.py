#!/usr/bin/env python3
"""未分類のまま数える (PendingCount)
分類できない出来事を分母の外に置かず、まず全部数える判定器。
- 未分類でも total に入れる。分類は後から付いても、未分類だった記録は消さない。
- 未分類の滞在は「気づいた日」ではなく「起きた日」から数える。
- 名乗り(self_reported)は件数を減らさない。打ち切り(forced_closed)は合否にせず別枠で数える。
入力: [{"id":"a1","occurred":"2026-12-20","category":null}, ...]
  category が文字列なら分類済みで classified_on(YYYY-MM-DD)が必須。
  category が null なら未分類。self_reported / forced_closed は真偽値(省略可)。
"""
import argparse, json, sys
from datetime import date

def _d(s, i, field):
    try:
        return date.fromisoformat(s)
    except Exception:
        raise ValueError(f"#{i}: {field} must be YYYY-MM-DD")

def check(items, as_of):
    if not isinstance(items, list):
        raise ValueError("input must be a JSON array")
    if not isinstance(as_of, str):
        raise ValueError("as_of must be YYYY-MM-DD")
    asof = _d(as_of, "-", "as_of")
    seen = set(); categories = {}; pending = []; stays = []
    self_reported = 0; forced_closed = 0
    for i, it in enumerate(items):
        if not isinstance(it, dict) or not it.get("id"):
            raise ValueError(f"#{i}: needs id")
        if it["id"] in seen:
            raise ValueError(f"#{i}: duplicate id {it['id']}")
        seen.add(it["id"])
        if not it.get("occurred"):
            raise ValueError(f"#{i}: needs occurred")
        occ = _d(it["occurred"], i, "occurred")
        if occ > asof:
            raise ValueError(f"#{i}: occurred is after as_of")
        for f in ("self_reported", "forced_closed"):
            if f in it and not isinstance(it[f], bool):
                raise ValueError(f"#{i}: {f} must be boolean")
        if it.get("self_reported"): self_reported += 1
        if it.get("forced_closed"): forced_closed += 1
        cat = it.get("category")
        if cat is None:
            if "classified_on" in it:
                raise ValueError(f"#{i}: classified_on without category")
            pending.append({"id": it["id"], "occurred": it["occurred"],
                            "pending_days": (asof - occ).days})
        elif isinstance(cat, str) and cat:
            if not it.get("classified_on"):
                raise ValueError(f"#{i}: classified needs classified_on")
            con = _d(it["classified_on"], i, "classified_on")
            if con < occ:
                raise ValueError(f"#{i}: classified_on before occurred")
            if con > asof:
                raise ValueError(f"#{i}: classified_on is after as_of")
            categories[cat] = categories.get(cat, 0) + 1
            stays.append({"id": it["id"], "category": cat,
                          "stay_days": (con - occ).days})
        else:
            raise ValueError(f"#{i}: category must be null or non-empty string")
    pending.sort(key=lambda p: (-p["pending_days"], p["id"]))
    return {"total": len(items), "classified": len(stays),
            "unclassified": len(pending), "categories": categories,
            "pending": pending, "classified_stays": stays,
            "max_pending_days": max((p["pending_days"] for p in pending), default=0),
            "self_reported": self_reported, "forced_closed": forced_closed}

def main():
    p = argparse.ArgumentParser(description="未分類でも分母に入れて数える")
    p.add_argument("file", nargs="?")
    p.add_argument("--as-of", required=True, help="基準日 YYYY-MM-DD")
    p.add_argument("--text", action="store_true")
    p.add_argument("--strict", action="store_true", help="未分類があれば終了コード2")
    a = p.parse_args()
    raw = open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read()
    try:
        r = check(json.loads(raw), a.as_of)
    except (ValueError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 1
    if a.text:
        if not r["total"]:
            print("記録なし (0件は正常ではなく未測定)")
        else:
            print(f"全{r['total']}件 / 分類済み{r['classified']}件 / 未分類{r['unclassified']}件")
            for k, v in sorted(r["categories"].items()):
                print(f"分類 {k}: {v}件")
            for p_ in r["pending"]:
                print(f"未分類: {p_['id']} 起きた日 {p_['occurred']} 滞在{p_['pending_days']}日")
            for s in r["classified_stays"]:
                print(f"分類済み: {s['id']} {s['category']} 未分類だった期間{s['stay_days']}日")
            print(f"名乗り{r['self_reported']}件(件数は減らさない) / 打ち切り{r['forced_closed']}件(合否にしない)")
            if not r["unclassified"]: print("未分類なし")
    else:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    return 2 if a.strict and r["unclassified"] else 0

if __name__ == "__main__":
    sys.exit(main())
