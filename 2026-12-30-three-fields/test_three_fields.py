import json, subprocess, sys
from three_fields import check

def rep(i, **kw):
    d = {"id": i, "looked_at": "a", "untouched": "b", "unverified": "c", "evidence": "3件"}
    d.update(kw)
    return d

def test_ok():
    r = check({"reports": [rep("r1")]})
    assert r["all_ok"] and r["ok"] == 1

def test_empty_field_is_incomplete():
    r = check({"reports": [rep("r1", untouched="  ")]})
    x = r["reports"][0]
    assert x["verdict"] == "incomplete" and x["missing_fields"] == ["untouched"]

def test_missing_field_is_incomplete():
    d = rep("r1"); del d["unverified"]
    r = check({"reports": [d]})
    assert r["reports"][0]["missing_fields"] == ["unverified"]

def test_evidence_without_number():
    r = check({"reports": [rep("r1", evidence="合計を確認した")]})
    assert r["reports"][0]["verdict"] == "no_evidence" and not r["all_ok"]

def test_evidence_version_counts():
    r = check({"reports": [rep("r1", evidence="版 v2")]})
    assert r["reports"][0]["verdict"] == "ok"

def test_empty_reports_not_all_ok():
    r = check({"reports": []})
    assert r["total"] == 0 and not r["all_ok"]

def test_duplicate_id():
    try:
        check({"reports": [rep("r1"), rep("r1")]}); assert False
    except ValueError:
        pass

def test_reports_must_be_array():
    try:
        check({"reports": {}}); assert False
    except ValueError:
        pass

def test_strict_exit2():
    p = subprocess.run([sys.executable, "three_fields.py", "sample.json", "--strict"], capture_output=True, text=True)
    assert p.returncode == 2, p.stdout + p.stderr
    r = json.loads(p.stdout)
    assert r["total"] == 3 and r["ok"] == 1 and r["incomplete"] == 1 and r["no_evidence"] == 1

if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f(); print("ok", f.__name__)
    print(len(fns), "passed")
