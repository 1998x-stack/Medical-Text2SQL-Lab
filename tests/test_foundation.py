import tempfile
import unittest
from pathlib import Path
from medsql.config import GenerationConfig
from medsql.provenance import digest, write_json

class FoundationTests(unittest.TestCase):
    def test_config(self):
        for n in (0, 100001, True, 20.5):
            with self.assertRaises(ValueError):
                GenerationConfig(patients=n)

    def test_rng(self):
        cfg = GenerationConfig()
        self.assertEqual(cfg.stream("reg").random(), cfg.stream("reg").random())
        self.assertNotEqual(cfg.stream("reg").random(), cfg.stream("rx").random())

    def test_canonical_hash(self):
        self.assertEqual(digest({"b": 2, "a": 1}), digest({"a": 1, "b": 2}))

    def test_atomic_config(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "config.json"
            cfg = GenerationConfig()
            write_json(path, cfg.as_dict())
            self.assertEqual(GenerationConfig.load(path), cfg)
