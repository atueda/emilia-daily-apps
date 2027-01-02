#!/usr/bin/env python3
"""SeenOnce: absence before start vs after end, split by a handshake (seen at least once)."""
import json, sys

def classify(item):
    if not isinstance(item, dict):
        raise ValueError("item must be an object")
    name = item.get("name")
    if not isinstance(name, str) or not name:
        raise ValueError("name must be a non-empty string")
    for k in ("seen_ever", "present_now"):
        if not isinstance(item.get(k), bool):
            raise ValueError(f"{k} must be bool")
    claim = item.get("claim", "")
    if claim not in ("", "ended", "present"):
        raise ValueError("claim must be '', 'ended' or 'present'")
    seen, present = item["seen_ever"], item["present_now"]
    if present:
        state = "present"
    elif seen:
        state = "ended_candidate"
    else:
        state = "not_started"
    if claim == "ended":
        verdict = "claim_ok" if state == "ended_candidate" else "claim_rejected"
    elif claim == "present":
        verdict = "claim_ok" if state == "present" else "claim_rejected"
    else:
        verdict = "no_claim"
    return {"name": name, "state": state, "claim": claim or None, "verdict": verdict}

def evaluate(data):
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("input must be an object with items list")
    items = [classify(i) for i in data["items"]]
    counts = {"present": 0, "ended_candidate": 0, "not_started": 0, "claim_rejected": 0}
    for it in items:
        counts[it["state"]] += 1
        if it["verdict"] == "claim_rejected":
            counts["claim_rejected"] += 1
    measured = len(items) > 0
    return {"total": len(items), **counts, "measured": measured,
            "all_claims_ok": measured and counts["claim_rejected"] == 0, "items": items}

def main(argv):
    strict = "--strict" in argv
    text = "--text" in argv
    args = [a for a in argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print("usage: seen_once.py <input.json> [--text] [--strict]", file=sys.stderr); return 2
    with open(args[0], encoding="utf-8") as f:
        result = evaluate(json.load(f))
    if text:
        print(f"total={result['total']} present={result['present']} ended_candidate={result['ended_candidate']} not_started={result['not_started']} claim_rejected={result['claim_rejected']} measured={result['measured']}")
        for it in result["items"]:
            print(f"{it['name']}: {it['state']} claim={it['claim']} verdict={it['verdict']}")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    if strict and not result["all_claims_ok"]:
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
