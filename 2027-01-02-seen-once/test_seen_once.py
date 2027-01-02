import unittest
from seen_once import evaluate, classify
class T(unittest.TestCase):
    def ev(self, items): return evaluate({"items": items})
    def test_present(self): self.assertEqual(classify({"name":"a","seen_ever":False,"present_now":True})["state"],"present")
    def test_ended_candidate(self): self.assertEqual(classify({"name":"a","seen_ever":True,"present_now":False})["state"],"ended_candidate")
    def test_not_started(self): self.assertEqual(classify({"name":"a","seen_ever":False,"present_now":False})["state"],"not_started")
    def test_ended_claim_without_handshake_rejected(self):
        self.assertEqual(classify({"name":"a","seen_ever":False,"present_now":False,"claim":"ended"})["verdict"],"claim_rejected")
    def test_ended_claim_with_handshake_ok(self):
        self.assertEqual(classify({"name":"a","seen_ever":True,"present_now":False,"claim":"ended"})["verdict"],"claim_ok")
    def test_present_claim_when_absent_rejected(self):
        self.assertEqual(classify({"name":"a","seen_ever":True,"present_now":False,"claim":"present"})["verdict"],"claim_rejected")
    def test_no_claim(self): self.assertEqual(classify({"name":"a","seen_ever":True,"present_now":True})["verdict"],"no_claim")
    def test_empty_unmeasured(self):
        r=self.ev([]); self.assertFalse(r["measured"]); self.assertFalse(r["all_claims_ok"])
    def test_bad_bool(self):
        with self.assertRaises(ValueError): classify({"name":"a","seen_ever":1,"present_now":False})
    def test_bad_claim(self):
        with self.assertRaises(ValueError): classify({"name":"a","seen_ever":True,"present_now":False,"claim":"gone"})
    def test_sample_counts(self):
        import json
        r=evaluate(json.load(open("sample.json",encoding="utf-8")))
        self.assertEqual((r["total"],r["present"],r["ended_candidate"],r["not_started"],r["claim_rejected"]),(4,1,1,2,1))
if __name__=="__main__": unittest.main()
