import math
import unittest
from medsql.training.advantage import advantages,group_statistics
from medsql.training.grpo_config import GRPOConfig

class GRPOTests(unittest.TestCase):
    def test_advantage(self):
        a,m,s=advantages([0,0,3,3])
        self.assertEqual(m,1.5); self.assertEqual(s,1.5)
        self.assertAlmostEqual(sum(a),0); self.assertAlmostEqual(a[2],1,places=5)
        self.assertEqual(advantages([3,3,3])[0],[0,0,0])
        with self.assertRaises(ValueError): advantages([0,float("nan")])
    def test_group_invalid(self):
        with self.assertRaises(RuntimeError): group_statistics([{"valid":True,"reward":3,"exact":True},{"valid":False,"reward":None,"exact":False}],1e-6)
        s=group_statistics([{"valid":True,"reward":.1,"exact":False},{"valid":True,"reward":.2,"exact":False}],1e-6)
        self.assertTrue(s["proxy_only_variance"]); self.assertFalse(s["mixed_exact"])
    def test_config(self):
        for kwargs in ({"group_size":1},{"updates_per_group":0},{"temperature":0},{"beta":float("nan")},{"gradient_checkpointing":True}):
            with self.assertRaises(ValueError): GRPOConfig(**kwargs)
