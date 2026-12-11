"""Strict configuration and deterministic independent random streams."""
from dataclasses import dataclass, asdict
import hashlib
import json
import random
from pathlib import Path

@dataclass(frozen=True)
class GenerationConfig:
    patients: int = 200
    seed: int = 2026
    schema_version: str = "v2.1"

    def __post_init__(self):
        if type(self.patients) is not int or not 20 <= self.patients <= 100000:
            raise ValueError("patients must be an integer in [20, 100000]")
        if type(self.seed) is not int:
            raise ValueError("seed must be integer")
        if self.schema_version != "v2.1":
            raise ValueError("unsupported schema version")

    @classmethod
    def load(cls, path):
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))

    def stream(self, name):
        material = f"{self.seed}:{name}".encode()
        return random.Random(int.from_bytes(hashlib.sha256(material).digest(), "big"))

    def as_dict(self):
        return asdict(self)
