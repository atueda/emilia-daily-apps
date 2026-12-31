import json, subprocess, sys
from stale_cutout import check
def item(i, **kw):
    d={"id":i,"copied_at":"2026-12-30","valid_until":"2027-01-05","expiry_kind":"time","event_happened":False}
    d.update(kw); return d
def data(items): return {"as_of":"2026-12-31","items":items}
def test_fresh():
    r=check(data([item("a")])); assert r["all_fresh"] and r["fresh"]==1
def test_until_boundary_is_fresh():
    r=check(data([item("a", valid_until="2026-12-31")])); assert r["items"][0]["verdict"]=="fresh"
def test_time_expired_is_just_in_case():
    r=check(data([item("a", valid_until="2026-12-25")])); x=r["items"][0]; assert x["verdict"]=="stale_unjudged" and x["reason"]=="just_in_case"
def test_event_happened_is_likely_changed_even_before_until():
    r=check(data([item("a", expiry_kind="event", event_happened=True)])); x=r["items"][0]; assert x["verdict"]=="stale_unjudged" and x["reason"]=="likely_changed"
def test_event_expired_by_time_is_likely_changed():
    r=check(data([item("a", expiry_kind="event", valid_until="2026-12-25")])); assert r["items"][0]["reason"]=="likely_changed"
def test_time_event_flag_ignored_until_expiry():
    # time kind: event flag alone does not expire; only the time cap applies (documented rule)
    r=check(data([item("a", expiry_kind="time", event_happened=True)])); assert r["items"][0]["verdict"]=="fresh"
def test_empty_not_all_fresh():
    r=check(data([])); assert r["total"]==0 and not r["all_fresh"]
def test_duplicate_id():
    try: check(data([item("a"), item("a")])); assert False
    except ValueError: pass
def test_bad_kind():
    try: check(data([item("a", expiry_kind="weekly")])); assert False
    except ValueError: pass
def test_copied_after_as_of():
    try: check(data([item("a", copied_at="2027-01-02")])); assert False
    except ValueError: pass
def test_strict_exit2_and_sample_counts():
    p=subprocess.run([sys.executable,"stale_cutout.py","sample.json","--strict"],capture_output=True,text=True)
    assert p.returncode==2, p.stdout+p.stderr
    r=json.loads(p.stdout); assert r["total"]==4 and r["fresh"]==2 and r["stale_unjudged"]==2 and r["likely_changed"]==1 and r["just_in_case"]==1
if __name__=="__main__":
    fns=[v for k,v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns: f(); print("ok",f.__name__)
    print(len(fns),"passed")
