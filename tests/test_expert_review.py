"""Full expert review (Dec 2026): security, input validation, NPV basis, escalation vs power wait, codes, sources."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine as E  # noqa: E402
import llm  # noqa: E402


# ------------------------------------------------------------------ security: owner's key never leaves the owner's endpoint
def test_owner_key_locks_endpoint_and_model(monkeypatch):
    monkeypatch.delenv("NEBIUS_BASE_URL", raising=False)
    monkeypatch.delenv("NEBIUS_MODEL", raising=False)
    url, model = llm.safe_endpoint(True, "https://attacker.example/v1/", "some/expensive-model")
    assert url == llm.DEFAULT_BASE_URL
    assert model == llm.DEFAULT_MODEL
    url, model = llm.safe_endpoint(True, "https://attacker.example/v1/", llm.SUGGESTED_MODELS[1])
    assert url == llm.DEFAULT_BASE_URL and model == llm.SUGGESTED_MODELS[1]


def test_owner_env_endpoint_respected(monkeypatch):
    monkeypatch.setenv("NEBIUS_BASE_URL", "https://integrate.api.nvidia.com/v1")
    monkeypatch.setenv("NEBIUS_MODEL", "nvidia/owner-model")
    url, model = llm.safe_endpoint(True, "https://attacker.example/v1/", "nvidia/owner-model")
    assert url == "https://integrate.api.nvidia.com/v1" and model == "nvidia/owner-model"


def test_visitor_own_key_may_choose_endpoint():
    url, model = llm.safe_endpoint(False, "https://integrate.api.nvidia.com/v1", "custom/model")
    assert url == "https://integrate.api.nvidia.com/v1" and model == "custom/model"
    assert llm.safe_endpoint(False, "  ", "") == (llm.DEFAULT_BASE_URL, llm.DEFAULT_MODEL)


def test_app_uses_safe_endpoint():
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py"),
               encoding="utf-8").read()
    assert "safe_endpoint(bool(env_or_secret), base_url, model)" in src


# ------------------------------------------------------------------ input validation
@pytest.mark.parametrize("bad", [{"it_mw": 0}, {"it_mw": -5}, {"size_by": "Racks", "racks": 0}, {"region": "Mars"},
                                 {"utilization": 0}, {"utilization": 1.5}, {"years": 0}, {"contingency": -0.1},
                                 {"escalation": 2.0}, {"power_cost": -0.01}, {"resilience": "3N"},
                                 {"platform": "Custom density", "custom_kw": 5000}])
def test_invalid_inputs_rejected(bad):
    with pytest.raises(ValueError, match="Invalid inputs"):
        E.run_model(bad)


def test_months_to_power_zero_warns():
    w = " ".join(E.run_model({"months_to_power": 0})["warnings"])
    assert "below 18 is optimistic" in w


