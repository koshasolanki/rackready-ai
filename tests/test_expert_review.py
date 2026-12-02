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


# ------------------------------------------------------------------ finance: NPV basis
def test_npv_today_below_npv_at_ready_for_it():
    d = E.run_model({})["design"]
    assert d["npv_today"] < d["npv"]
    assert d["rfi_months"] == pytest.approx(E.run_model({})["cx"]["schedule"]["sc"])
    assert "from ready for IT" in d["npv_basis"] and "pre-tax" in d["npv_basis"]
    p = E.summary_for_llm(E.run_model({}))
    assert p["npv_usd_discounted_to_today"] == round(d["npv_today"])


def test_npv_today_equals_npv_when_ready_at_month_zero():
    eco = {"cash_flows": [-100.0, 30.0, 30.0, 30.0, 30.0], "it_total": 40.0, "total_invest": 100.0}
    assert E.npv_from_today(eco, 0, 0)["npv_today"] == pytest.approx(E._npv(E.OPEX["discount_rate"], eco["cash_flows"]))


# ------------------------------------------------------------------ cost: escalation vs the power wait
def test_escalation_if_back_scheduled_shown_not_added():
    r = E.run_model({})
    S = r["cx"]["schedule"]
    assert S["wait_months"] > 0 and S["escalation_if_back_scheduled"] > 0
    assert any("escalation adds about" in ph["note"] for ph in S["phases"] if ph["kind"] == "wait")
    # the total is unchanged by the note
    assert r["design"]["escalation"] == pytest.approx((r["design"]["cost"]["facility"] + r["design"]["cost"]["owner"])
                                                       * E._esc(r["inputs"], S["mid_point_months"]))


def test_no_back_schedule_note_without_wait():
    S = E.run_model({"it_mw": 5.0, "months_to_power": 6})["cx"]["schedule"]
    if S["wait_months"] == 0:
        assert S["escalation_if_back_scheduled"] == 0
