#!/usr/bin/env python3
"""分解能の札 (ResolutionCheck)
測り直せない測定について、先に宣言した分解能(言い切れない幅)と2値の差を比べる。
差が幅以内なら「この物差しでは分けられない」、幅を超えたら「分けられる」、差0は「同じ」。
入力: [{"name":"朝の重さ","a":86.4,"b":86.6,"resolution":0.5}, ...]
resolution は 0 より大きい数。負の幅・欠けた欄はエラー。0件は未測定として表示する。
"""
import argparse, json, sys

def check(items):
    if not isinstance(items, list):
        raise ValueError("input must be a JSON array")
    out = []
    for i, it in enumerate(items):
        if not isinstance(it, dict) or not it.get("name"):
            raise ValueError(f"#{i}: needs name")
        for k in ("a", "b", "resolution"):
            if k not in it or not isinstance(it[k], (int, float)) or isinstance(it[k], bool):
                raise ValueError(f"#{i}: {k} must be a number")
        if it["resolution"] <= 0:
            raise ValueError(f"#{i}: resolution must be > 0")
        diff = round(abs(it["a"] - it["b"]), 10)
        verdict = "same" if diff == 0 else "not_separable" if diff <= it["resolution"] else "separable"
        out.append({"name": it["name"], "a": it["a"], "b": it["b"], "diff": diff,
                    "resolution": it["resolution"], "verdict": verdict})
    counts = {}
    for o in out: counts[o["verdict"]] = counts.get(o["verdict"], 0) + 1
    return {"items": out, "counts": counts,
            "not_separable": [o["name"] for o in out if o["verdict"] == "not_separable"]}

LABELS = {"same": "同じ", "not_separable": "分けられない", "separable": "分けられる"}

def main():
    p = argparse.ArgumentParser(description="差と分解能を比べる")
    p.add_argument("file", nargs="?")
    p.add_argument("--text", action="store_true")
    p.add_argument("--strict", action="store_true", help="分けられる差があれば終了コード2")
    a = p.parse_args()
    raw = open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read()
    try:
        r = check(json.loads(raw))
    except (ValueError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 1
    if a.text:
        if not r["items"]: print("記録なし (0件は正常ではなく未測定)")
        for o in r["items"]:
            print(f"{o['name']}: 差 {o['diff']} / 幅 {o['resolution']} [{LABELS[o['verdict']]}]")
    else:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    return 2 if a.strict and any(o["verdict"] == "separable" for o in r["items"]) else 0

if __name__ == "__main__": sys.exit(main())
