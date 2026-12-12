"""Only the display-name provider is stubbed; scientific generation uses real NumPy/Pandas.

These fixtures are not used by the CLI or a claimed full-stack generation benchmark.
"""

import random
import sys
from types import SimpleNamespace

import pytest

from data_generation import config as config_module
from data_generation.config import Config


class StubNames:
    def __init__(self, locale: str) -> None:
        self.random = random.Random()

    def seed_instance(self, seed: int) -> None:
        self.random.seed(seed)

    def name(self) -> str:
        return f"Test person {self.random.randrange(10**9)}"

    def company(self) -> str:
        return f"Test company {self.random.randrange(10**9)}"

    def bs(self) -> str:
        return "Test department"


@pytest.fixture
def names_stub(monkeypatch: pytest.MonkeyPatch) -> None:
    original = config_module.version
    monkeypatch.setitem(sys.modules, "faker", SimpleNamespace(Faker=StubNames))
    monkeypatch.setattr(
        config_module, "version", lambda name: "names-stub" if name == "Faker" else original(name)
    )


@pytest.fixture
def small_config() -> Config:
    return Config(transactions=128, vendors=8, employees=12, departments=2, anomaly_rate=0)
