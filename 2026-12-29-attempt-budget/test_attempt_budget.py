import json, subprocess, sys
from attempt_budget import check
def base(**kw):
    d={"budget":2,"extensions":[],"attempts":[]}; d.update(kw); return d
def att(i,r="fail"): return {"id":i,"route":"e"+i,"result":r}
def test_continue():
    r=check(base(attempts=[att("a")])); assert r["verdict"]=="continue" and r["remaining"]==1
def test_exact_budget_is_hand_over():
    r=check(base(attempts=[att("a"),att("b")])); assert r["verdict"]=="hand_over" and not r["exceeded"]
def test_exceeded():
    r=check(base(attempts=[att("a"),att("b"),att("c")])); assert r["exceeded"] and r["remaining"]==0
def test_extension_new_entrance():
    r=check(base(extensions=[{"reason":"new_entrance","granted":1}],attempts=[att("a"),att("b")])); assert r["effective_budget"]==3 and r["verdict"]=="continue"
def test_extension_bad_reason():
    try: check(base(extensions=[{"reason":"feel_like_it","granted":1}])); assert False
    except ValueError: pass
def test_success_wins():
    r=check(base(attempts=[att("a"),att("b","success")])); assert r["verdict"]=="succeeded"
def test_not_started():
    r=check(base()); assert r["verdict"]=="not_started" and r["used"]==0
def test_duplicate_id():
    try: check(base(attempts=[att("a"),att("a")])); assert False
    except ValueError: pass
def test_bad_result():
    try: check(base(attempts=[{"id":"a","route":"e","result":"maybe"}])); assert False
    except ValueError: pass
def test_budget_bool_rejected():
    try: check(base(budget=True)); assert False
    except ValueError: pass
def test_strict_exit2():
    p=subprocess.run([sys.executable,"attempt_budget.py","sample.json","--strict"],capture_output=True,text=True)
    assert p.returncode==2, p.stdout+p.stderr
    r=json.loads(p.stdout); assert r["exceeded"] and r["effective_budget"]==3 and r["used"]==4
if __name__=="__main__":
    fns=[v for k,v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns: f(); print("ok",f.__name__)
    print(len(fns),"passed")
