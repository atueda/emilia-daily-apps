import sys; sys.path.insert(0, ".")
from resume_point import check
def base(items, review="2026-12-30"):
    return {"task":"t","stopped_on":"2026-12-27","review_by":review,"items":items}
def test_counts_and_resume():
    r=check(base([{"name":"a","status":"done"},{"name":"b","status":"unconfirmed"},{"name":"c","status":"must_not_rerun","note":"done once"}]), "2026-12-27")
    assert r["total"]==3 and r["counts"]=={"done":1,"unconfirmed":1,"must_not_rerun":1} and r["resume_from"]==["b"]
def test_empty_is_zero():
    r=check(base([]), "2026-12-27"); assert r["total"]==0
def test_duplicate():
    try:
        check(base([{"name":"a","status":"done"},{"name":"a","status":"done"}]), "2026-12-27"); assert False
    except ValueError: pass
def test_bad_status():
    try:
        check(base([{"name":"a","status":"todo"}]), "2026-12-27"); assert False
    except ValueError: pass
def test_must_not_rerun_needs_note():
    try:
        check(base([{"name":"a","status":"must_not_rerun"}]), "2026-12-27"); assert False
    except ValueError: pass
def test_review_before_stopped():
    try:
        check(base([], review="2026-12-26"), "2026-12-27"); assert False
    except ValueError: pass
def test_overdue():
    r=check(base([{"name":"a","status":"done"}]), "2026-12-31"); assert r["overdue"] is True and r["days_until_review"]==-1
def test_not_overdue_boundary():
    r=check(base([{"name":"a","status":"done"}]), "2026-12-30"); assert r["overdue"] is False and r["days_until_review"]==0
def test_missing_review():
    d=base([]); del d["review_by"]
    try:
        check(d, "2026-12-27"); assert False
    except ValueError: pass
def test_resume_order_preserved():
    r=check(base([{"name":"x","status":"unconfirmed"},{"name":"y","status":"done"},{"name":"z","status":"unconfirmed"}]), "2026-12-27")
    assert r["resume_from"]==["x","z"]
def test_missing_name():
    try:
        check(base([{"status":"done"}]), "2026-12-27"); assert False
    except ValueError: pass
