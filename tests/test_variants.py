import unittest
from medsql.training.variants import ExperimentConfig,overlong,returns,normalize,weights,prepare,mixed_exact

class VariantsTests(unittest.TestCase):
    def test_returns(self):
        self.assertEqual(returns(3,[1,2],[0,0],.5),[1.5,2.])
        self.assertEqual(normalize([1,1],1e-6),[0,0])
        self.assertAlmostEqual(sum(normalize([1,2,5],1e-6)),0)
    def test_weights(self):
        rows=[{"adv":[1]},{"adv":[1,1,1]}]
        base=dict(groups_per_batch=2,attempts_per_batch=2,max_completion=4,overlong_buffer=1)
        self.assertEqual(weights(rows,ExperimentConfig(**base)),[.5,.5])
        self.assertEqual(weights(rows,ExperimentConfig(**base,algorithm="dr-grpo")),[.125,.375])
        self.assertEqual(weights(rows,ExperimentConfig(**base,algorithm="reinforce-plus-plus")),[.25,.75])
    def test_dapo(self):
        self.assertEqual(overlong(6,10,4,1),0)
        self.assertEqual(overlong(8,10,4,1),-.5)
        self.assertEqual(overlong(10,10,4,1),-1)
        with self.assertRaises(ValueError): ExperimentConfig(algorithm="dapo-bounded")
        cfg=ExperimentConfig(algorithm="dapo-bounded",beta=0,shaped=False)
        group={"scores":[{"valid":True,"reward":3,"exact":True},{"valid":True,"reward":0,"exact":False}],"candidates":[{"tokens":[1],"sampled_logps":[-1.]},{"tokens":[2],"sampled_logps":[-1.]}],"refs":[[-1.],[-1.]],"prefix":[0],"task_id":"x"}
        self.assertTrue(mixed_exact(group))
        self.assertAlmostEqual(prepare([group],cfg)[0]["adv"][0],1,places=5)
        group["scores"][1]["valid"]=False
        with self.assertRaises(RuntimeError): prepare([group],cfg)
