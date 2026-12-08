"""Full expert review (Dec 2026): security, input validation, NPV basis, escalation vs power wait, codes, sources."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine as E  # noqa: E402
import llm  # noqa: E402
import platforms as PL  # noqa: E402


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
    p = E.summary_for_llm(E.run_model({}))           # value over 10 years is under research: not sent to the writer
    assert "npv_usd" not in p and "Under research" in p["payback_and_npv"]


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


# ------------------------------------------------------------------ codes, structural and engineering notes
def test_structural_codes_listed():
    import codes as CD
    ed = {c: e for c, _t, e, *_ in CD.CODES}
    assert ed["ASCE/SEI 7"].startswith("7-22") and ed["ACI 318"] == "318-25"
    assert "Apr 2025" in ed["UL 2877"]
    row = next(r for r in CD.CODES if r[0] == "800 VDC distribution")
    assert "UL 2877 or listed" not in row[1]


def test_transformer_notes_match_lead_time_table():
    import buildcx as CX
    import guide as G
    lt = {k: (lo, hi, typ) for k, _n, lo, hi, typ, _s in CX.LEAD_TIMES}
    assert lt["main_tx"] == (128, 210, 162)
    d = E.run_model({})["design"]["design"]
    note = next(s["note"] for s in d["steps"] if s["key"] == "main_tx")
    assert "2.5 years" not in note and "162" in note
    assert not any("about 2.5 years" in " ".join(map(str, row)) for row in G.__dict__.values() if isinstance(row, list))


def test_tia942_edition_consistent():
    d = E.run_model({})["design"]["design"]
    note = next(s["note"] for s in d["steps"] if s["key"] == "entrance_diversity")
    assert "TIA-942-C" in note and "TIA-942-B" not in note


def test_rack_footprint_note_mentions_seismic_and_point_loads():
    d = E.run_model({})["design"]["design"]
    note = next(s["note"] for s in d["steps"] if s["key"] == "rack_psf")
    assert "ASCE/SEI 7-22" in note and "caster" in note


# ------------------------------------------------------------------ data: rental-rate caveats
def test_rate_caveats_shown_unless_user_enters_rate():
    w = " ".join(E.run_model({"platform": "GB200 NVL72"})["warnings"])
    assert "ESTIMATE" in w and "no 3-year GB200 price" in w
    assert not any("3-year GB200" in x for x in E.run_model({"platform": "GB200 NVL72", "gpu_price": 5.0})["warnings"])
    # Dec 2026: Vera Rubin is now priced from two published 3-year pre-order prices, flagged as pre-order
    assert "pre-order" in " ".join(E.run_model({"platform": "Vera Rubin NVL72"})["warnings"])
    assert not any("pre-order" in x for x in E.run_model({"platform": "Vera Rubin NVL72", "gpu_price": 7.0})["warnings"])
    assert not any("rental rate" in x.lower() for x in E.run_model({"platform": "H200 HGX"})["warnings"])  # sourced
    w0 = E.run_model({})["warnings"]                  # default Vera Rubin: only the labelled rate estimate
    assert len(w0) == 1 and "pre-order" in w0[0] and "Vera Rubin" in w0[0]
    assert E.run_model({"platform": "GB300 NVL72"})["warnings"] == []


# ------------------------------------------------------------------ one GPU rate basis, contingency 15% (Dec 2, 2026)
def test_contingency_default_15pct_sourced():
    assert E.DEFAULT_INPUTS["contingency"] == E.CONTINGENCY_DEFAULT == 0.15
    # Dec 2026 (Kosha): named sources removed from the app; the contingency basis stays in comments and docs/VERIFICATION.md.
    assert "cost-engineering risk guidance" in E.CONTINGENCY_NOTE and "AACE" not in E.CONTINGENCY_NOTE
    for name, p in E.PRESETS.items():
        r = E.run_model(p)
        if r["mode"] == "greenfield":
            assert r["design"]["cost"]["contingency_pct"] == 0.15, name
    lo = E.run_model({"contingency": 0.08})["design"]["cost_lines"]["total"]
    hi = E.run_model({})["design"]["cost_lines"]["total"]
    assert hi > lo


def test_gpu_rates_one_basis():
    for n, rate in PL.RATE_3YR_MEDIAN.items():
        assert PL.PLATFORMS[n]["gpu_hr"] == rate and "median 3-year" in PL.PLATFORMS[n]["rate_note"], n
    for n in ("GB200 NVL72", "Kyber NVL144 (Vera Rubin Ultra)", "ASIC rack (estimated)"):
        note = PL.PLATFORMS[n]["rate_note"]
        assert "ESTIMATE" in note and (" x " in note), n
    vr = PL.PLATFORMS["Vera Rubin NVL72"]
    assert vr["gpu_hr"] == PL.VR_RATE == round(sum(PL.VR_RATE_3YR.values()) / 2, 2) and "published 3-year" in vr["rate_note"]
    assert PL.GB200_RATE_EST == round(6.04 * PL.GB200_3YR_FACTOR, 2) == 4.73
    every = [n for n in PL.PLATFORMS if n in PL.RATE_3YR_MEDIAN or "ESTIMATE" in PL.PLATFORMS[n]["rate_note"]
             or n == "Vera Rubin NVL72"]
    assert set(every) == set(PL.PLATFORMS)


def test_gpu_rate_ordering_sensible():
    g = {n: PL.PLATFORMS[n]["gpu_hr"] for n in PL.PLATFORMS}
    # per GPU, newer NVIDIA generations rent for more on the one basis (Kyber is priced per die, so per package x2)
    seq = [g["H100 HGX"], g["H200 HGX"], g["B200 HGX"], g["GB200 NVL72"], g["GB300 NVL72"], g["Vera Rubin NVL72"]]
    assert seq == sorted(seq)
    assert 2 * g["Kyber NVL144 (Vera Rubin Ultra)"] > g["GB300 NVL72"]

