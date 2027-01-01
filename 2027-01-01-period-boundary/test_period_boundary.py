import json, subprocess, sys
from period_boundary import check
def item(p="daily", **kw):
    d={"period":p,"is_first_run":True,"compared_prev":True,"expected_runs":1,"actual_runs":1}
    d.update(kw); return d
def data(items): return {"items":items}
def test_boundary_ok():
    r=check(data([item()])); assert r["posture_done"] and r["boundary_ok"]==1
def test_first_without_compare_is_missing():
    r=check(data([item(compared_prev=False)])); assert r["items"][0]["verdict"]=="boundary_missing" and not r["posture_done"]
def test_not_first_is_normal_even_without_compare():
    r=check(data([item(is_first_run=False, compared_prev=False)])); assert r["items"][0]["verdict"]=="normal" and r["posture_done"]
def test_count_mismatch_blocks_done():
    r=check(data([item(expected_runs=3, actual_runs=2)])); assert r["count_mismatch"]==1 and not r["posture_done"]
def test_empty_not_done():
    r=check(data([])); assert r["total"]==0 and not r["posture_done"]
def test_duplicate_period():
    try: check(data([item(), item()])); assert False
    except ValueError: pass
def test_bad_period():
    try: check(data([item(p="hourly")])); assert False
    except ValueError: pass
def test_non_bool():
    try: check(data([item(is_first_run="yes")])); assert False
    except ValueError: pass
def test_negative_runs():
    try: check(data([item(actual_runs=-1)])); assert False
    except ValueError: pass
def test_zero_runs_match_is_ok():
    r=check(data([item(is_first_run=False, expected_runs=0, actual_runs=0)])); assert r["items"][0]["count_ok"]
def test_strict_exit2_and_sample_counts():
    p=subprocess.run([sys.executable,"period_boundary.py","sample.json","--strict"],capture_output=True,text=True)
    assert p.returncode==2, p.stdout+p.stderr
    r=json.loads(p.stdout); assert r["total"]==4 and r["boundary_ok"]==3 and r["boundary_missing"]==1 and r["count_mismatch"]==1
if __name__=="__main__":
    fns=[v for k,v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns: f(); print("ok",f.__name__)
    print(len(fns),"passed")
