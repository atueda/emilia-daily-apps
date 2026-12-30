#!/usr/bin/env python3
"""三つの欄の札 (ThreeFields)
仕事を渡すとき指示を長くする代わりに、報告の必須欄を3つだけに固定する検査器。
必須欄は looked_at(実際に見たもの) / untouched(触っていないもの) / unverified(まだ未確認のもの)。
空欄は「やっていない」として数える。さらに evidence(実物を開かないと書けない値:
分母・読み戻し値・版の印のどれか) が1つ要る。evidence は数字を含む文字列でなければならない。
入力: {"reports":[{"id":"r1","looked_at":"...","untouched":"...","unverified":"...","evidence":"12件中3件"}]}
"""
import argparse, json, re, sys
FIELDS = ("looked_at", "untouched", "unverified")
TOKEN = re.compile(r"\d")

def check_report(r):
    if not isinstance(r, dict) or not r.get("id"):
        raise ValueError("each report needs id")
    missing = [f for f in FIELDS if not isinstance(r.get(f), str) or not r.get(f).strip()]
    ev = r.get("evidence")
    has_evidence = isinstance(ev, str) and bool(ev.strip()) and bool(TOKEN.search(ev))
    if missing:
        verdict = "incomplete"
    elif not has_evidence:
        verdict = "no_evidence"
    else:
        verdict = "ok"
    return {"id": r["id"], "missing_fields": missing, "has_evidence": has_evidence, "verdict": verdict}

def check(data):
    if not isinstance(data, dict):
        raise ValueError("input must be a JSON object")
    reports = data.get("reports")
    if not isinstance(reports, list):
        raise ValueError("reports must be an array")
    seen = set()
    results = []
    for r in reports:
        res = check_report(r)
        if res["id"] in seen:
            raise ValueError(f"duplicate id {res['id']}")
        seen.add(res["id"])
        results.append(res)
    ok = sum(1 for x in results if x["verdict"] == "ok")
    incomplete = sum(1 for x in results if x["verdict"] == "incomplete")
    no_evidence = sum(1 for x in results if x["verdict"] == "no_evidence")
    return {"total": len(results), "ok": ok, "incomplete": incomplete,
            "no_evidence": no_evidence, "all_ok": ok == len(results) and len(results) > 0,
            "reports": results}

def main():
    p = argparse.ArgumentParser(description="報告の必須3欄と証拠の印を検査する")
    p.add_argument("file", nargs="?")
    p.add_argument("--text", action="store_true")
    p.add_argument("--strict", action="store_true", help="okでない報告があれば終了コード2")
    a = p.parse_args()
    raw = open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read()
    try:
        r = check(json.loads(raw))
    except (ValueError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if a.text:
        if r["total"] == 0:
            print("報告なし (0件は合格ではなく未提出)")
        else:
            print(f"全{r['total']}件 / 揃った{r['ok']} / 欄が空{r['incomplete']} / 証拠なし{r['no_evidence']}")
    else:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    return 2 if a.strict and not r["all_ok"] else 0

if __name__ == "__main__":
    sys.exit(main())
