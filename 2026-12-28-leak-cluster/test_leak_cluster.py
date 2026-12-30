import sys; sys.path.insert(0, ".")
from leak_cluster import check
def it(i,s="form",w="done",d="2026-12-28",l=False): return {"id":i,"source":s,"wording":w,"date":d,"leaked":l}
def test_cluster_all_fields():
    r=check({"items":[it("a",l=True),it("b",s="form",w="x",d="2026-12-27"),it("c",s="mail",w="done",d="2026-12-26"),it("d",s="mail",w="later",d="2026-12-28"),it("e",s="phone",w="later",d="2026-12-25")]})
    assert r["total"]==5 and r["leaked_count"]==1 and r["unique_neighbour_count"]==3 and r["unique_neighbours"]==["b","c","d"]
def test_no_leak_no_cluster():
    r=check({"items":[it("a"),it("b")]}); assert r["leaked_count"]==0 and r["clusters"]==[] and r["unique_neighbour_count"]==0
def test_empty():
    r=check({"items":[]}); assert r["total"]==0
def test_duplicate():
    try: check({"items":[it("a"),it("a")]}); assert False
    except ValueError: pass
def test_missing_field():
    x=it("a"); del x["source"]
    try: check({"items":[x]}); assert False
    except ValueError: pass
def test_leaked_must_bool():
    x=it("a"); x["leaked"]="yes"
    try: check({"items":[x]}); assert False
    except ValueError: pass
def test_leaked_not_own_neighbour():
    r=check({"items":[it("a",l=True)]}); assert r["clusters"][0]["neighbour_count"]==0
def test_two_leaks_unique_union():
    r=check({"items":[it("a",l=True),it("b",l=True,s="form"),it("c",s="form",w="z",d="2026-12-20")]})
    assert r["leaked_count"]==2 and "c" in r["unique_neighbours"] and r["unique_neighbours"].count("c")==1
def test_shared_labels():
    r=check({"items":[it("a",l=True),it("b")]})
    assert r["clusters"][0]["neighbours"][0]["shared"]==["source","wording","date"]
def test_leaked_neighbour_flagged():
    r=check({"items":[it("a",l=True),it("b",l=True)]})
    assert r["clusters"][0]["neighbours"][0]["already_leaked"] is True
def test_missing_id():
    x=it("a"); del x["id"]
    try: check({"items":[x]}); assert False
    except ValueError: pass
