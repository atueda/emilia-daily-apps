#!/usr/bin/env python3
"""版と深さの札 (SilenceVersion)
「変化なし」の記録に、条件の版と見た深さが付いているかを検査する判定器。
入力: [{"date":"2026-12-20","result":"no_change","condition_version":"v3","depth":"body"}, ...]
result は no_change / changed。no_change は condition_version と depth(title/body) が必須。
版か深さが前回の no_change と違う記録は「比べられない静けさ」として分けて数える。
日付の重複・形式違い・必須項目の欠けは、その行を invalid として数える(全体は止めない)。
"""
import argparse, json, sys
from datetime import date

DEPTHS = ("title", "body")

def check(items):
    if not isinstance(items, list):
        raise ValueError("input must be a JSON array")
    seen = set(); valid = []; invalid = []
    for i, it in enumerate(items):
        if not isinstance(it, dict) or not it.get("date"):
            invalid.append({"index": i, "reason": "needs date"}); continue
        try:
            date.fromisoformat(it["date"])
        except Exception:
            invalid.append({"index": i, "reason": "date must be YYYY-MM-DD"}); continue
        if it["date"] in seen:
            invalid.append({"index": i, "reason": f"duplicate date {it['date']}"}); continue
        seen.add(it["date"])
        if it.get("result") not in ("no_change", "changed"):
            invalid.append({"index": i, "reason": "result must be no_change or changed"}); continue
        if it["result"] == "no_change":
            if not it.get("condition_version"):
                invalid.append({"index": i, "reason": "no_change needs condition_version"}); continue
            if it.get("depth") not in DEPTHS:
                invalid.append({"index": i, "reason": "no_change needs depth title or body"}); continue
        valid.append(it)
    valid.sort(key=lambda x: x["date"])
    no_change = [x for x in valid if x["result"] == "no_change"]
    incomparable = []
    prev = None
    for x in no_change:
        if prev and (x["condition_version"] != prev["condition_version"] or x["depth"] != prev["depth"]):
            incomparable.append({"date": x["date"],
                "from": f"{prev['condition_version']}/{prev['depth']}",
                "to": f"{x['condition_version']}/{x['depth']}"})
        prev = x
    return {"total": len(items), "valid": len(valid), "invalid": invalid,
            "no_change": len(no_change), "changed": len(valid) - len(no_change),
            "incomparable": incomparable, "incomparable_count": len(incomparable),
            "comparable_silence": len(no_change) - len(incomparable) - (1 if no_change else 0) if no_change else 0}

def main():
    p = argparse.ArgumentParser(description="変化なし記録の版と深さを検査する")
    p.add_argument("file", nargs="?")
    p.add_argument("--text", action="store_true")
    p.add_argument("--strict", action="store_true", help="invalidか比べられない静けさがあれば終了コード2")
    a = p.parse_args()
    raw = open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read()
    try:
        r = check(json.loads(raw))
    except (ValueError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 1
    if a.text:
        if not r["total"]:
            print("記録なし (0件は変化なしではなく未測定)")
        else:
            print(f"全{r['total']}件 / 有効{r['valid']}件 / 不備{len(r['invalid'])}件")
            print(f"変化なし{r['no_change']}件 / 変化あり{r['changed']}件 / 比べられない静けさ{r['incomparable_count']}件")
            for x in r["incomparable"]:
                print(f"比べられない: {x['date']} {x['from']} -> {x['to']}")
            for x in r["invalid"]:
                print(f"不備: #{x['index']} {x['reason']}")
            if not r["incomparable"] and not r["invalid"]:
                print("版と深さの揃った静けさ")
    else:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    bad = r["invalid"] or r["incomparable"]
    return 2 if a.strict and bad else 0

if __name__ == "__main__":
    sys.exit(main())
