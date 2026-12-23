import unittest
from resolution_check import check
class T(unittest.TestCase):
    def one(self, a, b, r): return check([{"name":"x","a":a,"b":b,"resolution":r}])["items"][0]
    def test_inside(self): self.assertEqual(self.one(86.4,86.6,0.5)["verdict"],"not_separable")
    def test_exact_boundary(self): self.assertEqual(self.one(10.0,10.5,0.5)["verdict"],"not_separable")
    def test_outside(self): self.assertEqual(self.one(86.4,87.9,0.5)["verdict"],"separable")
    def test_same(self): self.assertEqual(self.one(10.0,10.0,0.5)["verdict"],"same")
    def test_negative_direction(self): self.assertEqual(self.one(87.9,86.4,0.5)["diff"],1.5)
    def test_empty(self):
        r=check([]); self.assertEqual(r["items"],[]); self.assertEqual(r["counts"],{})
    def test_zero_resolution(self):
        with self.assertRaises(ValueError): self.one(1,2,0)
    def test_negative_resolution(self):
        with self.assertRaises(ValueError): self.one(1,2,-1)
    def test_missing_field(self):
        with self.assertRaises(ValueError): check([{"name":"x","a":1}])
    def test_not_list(self):
        with self.assertRaises(ValueError): check({"a":1})
    def test_counts(self):
        r=check([{"name":"a","a":0,"b":0,"resolution":1},{"name":"b","a":0,"b":5,"resolution":1}])
        self.assertEqual(r["counts"],{"same":1,"separable":1})
if __name__=="__main__": unittest.main()
