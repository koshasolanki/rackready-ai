"""Round 7: the 13 judgement calls from the expert review, each fixed with a source or a labelled input."""
import os
import sys
from copy import deepcopy

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import climate as CLM  # noqa: E402
import delivery as DV  # noqa: E402
import design as DS  # noqa: E402
import dsx_pod as DX  # noqa: E402
import engine as E  # noqa: E402
import finance as FN  # noqa: E402
import platforms as PL  # noqa: E402
import report as R  # noqa: E402
import risk_mc as MC  # noqa: E402

APP = os.path.join(ROOT, "app.py")
P100, P10, P1G = "100 MW AI campus", "10 MW edge AI hall", "1 GW AI campus (phased)"


def _res(name=P100, **kw):
    i = deepcopy(E.PRESETS[name])
    i.update(kw)
    return E.run_model(i)


# 1 ---------------------------------------------------------------- one GPU rate basis
def test_one_contract_basis_per_gpu_package():
    for n, p in PL.PLATFORMS.items():
        assert p["gpu_hr_label"] and p["gpu_hr_source"], n
        assert p["gpu_hr_ondemand"] > p["gpu_hr"], n            # on-demand is above 3-year contract
    assert PL.PLATFORMS["GB200 NVL72"]["gpu_hr"] == pytest.approx(5.885 * 3.425 / 3.70, abs=0.01)
    kyber = PL.PLATFORMS["Kyber NVL144 (Vera Rubin Ultra)"]
    assert kyber["gpus"] == 144 and "per GPU package" in kyber["gpu_hr_source"]


def test_on_demand_toggle_and_override():
    base = _res()["design"]
    od = _res(gpu_rate_basis=E.GPU_BASIS_ONDEMAND)["design"]
    assert base["gpu_price"] == 5.90 and od["gpu_price"] == 16.58
    assert od["npv"] > base["npv"]
    assert _res(gpu_rate_basis=E.GPU_BASIS_ONDEMAND, gpu_price=3.0)["design"]["gpu_price"] == 3.0


# 2 ---------------------------------------------------------------- Vera Rubin / Kyber prices and rates
def test_capex_parity_rates_are_consistent():
    g = PL.PLATFORMS["GB300 NVL72"]
    per_dollar = g["gpu_hr"] / (g["it_per_rack"] / g["gpus"])
    for n in ("Vera Rubin NVL72", "Kyber NVL144 (Vera Rubin Ultra)", "ASIC rack (estimated)"):
        p = PL.PLATFORMS[n]
        assert p["gpu_hr_label"] == "Estimate (capex parity)"
        assert p["gpu_hr"] == pytest.approx(per_dollar * p["it_per_rack"] / p["gpus"], abs=0.01), n
    assert PL.PLATFORMS["Kyber NVL144 (Vera Rubin Ultra)"]["it_per_rack"] == 41_600_000
    assert 7.8e6 <= PL.PLATFORMS["Vera Rubin NVL72"]["it_per_rack"] <= 9.1e6


# 3 ---------------------------------------------------------------- finance
def test_irr_and_npv_helpers():
    flows = {0: -100.0, 12: 110.0}
    assert FN.irr(flows) == pytest.approx(0.10, abs=1e-6)
    assert FN.npv_m(0.10, flows) == pytest.approx(0.0, abs=1e-6)
    assert FN.irr({0: 100.0, 12: 50.0}) is None


def test_construction_draws_tax_and_comparable_outputs():
    d = _res()["design"]
    f = d["finance"]
    pre = [m for m, v in f["after_tax"].items() if v < 0 and m <= f["rfs_months"]]
    assert min(pre) == 0.0 and max(pre) == pytest.approx(f["rfs_months"])       # draws from construction start
    capital = sum(v for m, v in f["after_tax"].items() if m <= f["rfs_months"] + 1e-6)
    assert capital == pytest.approx(-d["total_invest"], rel=1e-6)
    assert all(t >= 0 for t in f["taxes"]) and sum(f["taxes"]) > 0
    rows = {x["key"]: x for x in d["cost_lines"]["rows"] if x["included"]}
    non_it = d["total_invest"] - d["it_total"] - rows["land"]["amount"]          # land is not depreciated
    assert f["depreciation"][0] == pytest.approx(non_it / 39 + d["it_total"] / 5, rel=1e-6)
    assert d["npv_after_tax"] < d["npv"]            # tax and waiting for power both lower the value
    assert 0 < d["irr_after_tax"] < d["irr_pre_tax"]
    assert d["payback_from_ntp"] > d["payback"]
    # the earlier outputs are unchanged in meaning (pre-tax, investment at ready for IT)
    assert d["cash_flows"][0] == pytest.approx(-d["total_invest"])
    assert _res(tax_rate=0.0)["design"]["irr_after_tax"] == pytest.approx(d["irr_pre_tax"], abs=1e-6)


# 4 ---------------------------------------------------------------- climate
def test_ashrae_records_and_modes():
    assert set(CLM.ASHRAE) == set(E.REGIONS)
    assert CLM.ASHRAE["US - Phoenix"]["db04"] == 43.6 and CLM.ASHRAE["US - Phoenix"]["wmo"] == "722780"
    assert CLM.TOTAL_APPROACH_K == 9.0 and CLM.SUPPLY_C - CLM.TOTAL_APPROACH_K == 36.0
    assert CLM.heat_rejection("Ireland - Dublin")["mode"] == CLM.MODE_DRY
    assert CLM.heat_rejection("US - Phoenix")["mode"] == CLM.MODE_ADIABATIC
    assert CLM.heat_rejection("US - Northern Virginia", CLM.BASIS_04)["mode"] == CLM.MODE_DRY
    hot = CLM.heat_rejection("US - Phoenix", approach_k=25.0)
    assert hot["mode"] == CLM.MODE_TRIM and hot["cool_add"] > 0


def test_hours_method_tracks_ashrae_exceedance():
    for r, s in CLM.ASHRAE.items():
        h04 = CLM.hours_above(r, s["db04"])[0]
        h2 = CLM.hours_above(r, s["db2"])[0]
        assert 35 / 12 <= h04 <= 35 * 3 and 175 / 3 <= h2 <= 175 * 3, r


def test_climate_drives_wue_and_design():
    phx = _res(region="US - Phoenix")["design"]["design"]
    dub = _res(region="Ireland - Dublin")["design"]["design"]
    assert phx["climate"]["mode"] == CLM.MODE_ADIABATIC and dub["climate"]["mode"] == CLM.MODE_DRY
    assert phx["v"]["wue"] > 0.01 > dub["v"]["wue"] >= 0.0
    tower = _res(delivery_method=DX.DSX, dsx_heat=DX.HEAT_TOWER)["design"]["design"]
    assert tower["v"]["wue"] > 1.0 and tower["climate"] is None


def test_dsx_check5_defaults_from_ashrae():
    ck = {c["#"]: c for c in _res(delivery_method=DX.DSX)["design"]["dsx"]["checks"]}
    assert ck[5]["Result"] == "Pass" and "39.7 C" in ck[5]["Value"] and "adiabatic" in ck[5]["Basis"]


# 5 ---------------------------------------------------------------- Monte Carlo calibration
def test_mc_calibrated_and_gap_explained():
    r = _res()
    m = MC.simulate(r)
    lo, hi = MC.CAL_RANGE
    assert lo <= m["late_share"] <= hi
    assert m["p50_gap"] == pytest.approx(m["p50_gap_base"] + m["p50_gap_risks"])
    assert any("P50 vs the deterministic date" in s for s in m["steps"])
    assert abs(MC.calibrate(r) - MC.CALIBRATION) < 0.05


# 6 ---------------------------------------------------------------- small-site grid wait
def test_grid_wait_scales_with_load():
    assert E.region_wait("US - Northern Virginia", 100)[0] == 54
    assert E.region_wait("US - Northern Virginia", 10)[0] == round(22 * 1.75)
    assert E.region_wait("Ireland - Dublin", 3)[0] == 13
    assert E.region_wait("US - Phoenix", 0.5)[0] == round(6.5 * 1.75)
    assert E.merged({"it_mw": 10.0, "region": "Ireland - Dublin"})["months_to_power"] == 22
    assert E.merged({"it_mw": 10.0, "months_to_power": 40})["months_to_power"] == 40


# 7 ---------------------------------------------------------------- one cooler-yard basis
def test_one_cooler_yard_basis():
    assert DX.DRY_COOLER_M2_PER_MW == DS.DEFAULTS["yard_m2_per_mw_reject"] == pytest.approx(1000 / 57)
    assert DS.DEFAULTS["yard_sf_per_mw_reject"] == pytest.approx(1000 / 57 * 10.7639)


# 8 ---------------------------------------------------------------- $/MW reconciliation
@pytest.mark.parametrize("name", [P10, P100, P1G])
def test_reconciliation_bridge_adds_up(name):
    r = _res(name)
    rec = r["reconciliation"]
    bridge = [x for x in rec if x["Item"].startswith("Bridge: ") and not x["Item"].startswith("Bridge: =")]
    assert sum(x["$/MW"] for x in bridge) == pytest.approx(rec[0]["$/MW"], rel=1e-9)
    esc = next(x for x in bridge if "Escalation" in x["Item"])
    assert esc["$/MW"] > 0


def test_escalation_mid_point_for_phases():
    s = _res(P1G)["design"]["schedule"]
    n, st_ = s["phased"]["count"], s["phased"]["stagger"]
    assert s["mid_point_months"] == pytest.approx(s["ntp"] + s["build_months"] / 2 + (n - 1) * st_ / 2)


# 9 ---------------------------------------------------------------- unit substation price
def test_unit_substation_price_sourced_and_input():
    u = PL.UNIT_PRICES["unit_sub_3mva"]
    assert u == pytest.approx((79_051 + 138_775) / 2 + (138_612 + 152_473) / 2)
    a = _res(resilience="2N")["design"]["cost"]["changes"]
    b = _res(resilience="2N", unit_sub_price=500_000)["design"]["cost"]["changes"]
    ta = next(x for x in a if x[0].startswith("MV/LV"))
    tb = next(x for x in b if x[0].startswith("MV/LV"))
    assert tb[2] == pytest.approx(ta[2] * 500_000 / u)


# 10 --------------------------------------------------------------- site checks
def test_clear_height_seismic_acreage_checks():
    rows = {x["Item"]: x for x in _res()["design"]["core_shell"]}
    assert rows["Clear height (data hall)"]["Result"] == "Enter"
    rows = {x["Item"]: x for x in _res(clear_height_m=4.0, seismic_sds=0.6, site_acres=10)["design"]["core_shell"]}
    assert rows["Clear height (data hall)"]["Result"] == "Fail"
    assert rows["Seismic design category (ASCE 7-16 Table 11.6-1)"]["Result"] == "Design for it"
    assert rows["Site area"]["Result"] == "Fail"
    rows = {x["Item"]: x for x in _res(clear_height_m=6.0, seismic_sds=0.1, site_acres=500)["design"]["core_shell"]}
    assert {rows[k]["Result"] for k in ("Clear height (data hall)", "Site area")} == {"Pass"}
    assert DV.seismic_category(0.4, "IV") == "D" and DV.seismic_category(0.4, "II") == "C"


# 11 --------------------------------------------------------------- UPS spares basis
def test_ups_spares_per_block_input():
    v4 = _res()["design"]["design"]["v"]
    v8 = _res(ups_block_modules=8)["design"]["design"]["v"]
    assert v8["ups_modules"] < v4["ups_modules"]
    step = next(s for s in _res()["design"]["design"]["steps"] if s["key"] == "ups_modules")
    assert "paralleled UPS system" in step["note"]


# 12 --------------------------------------------------------------- caching and Python pin
def test_cache_and_python_pin():
    src = open(APP, encoding="utf-8").read()
    assert "@st.cache_data" in src and "_run_cached(inputs)" in src
    assert "@st.cache_data" in open(os.path.join(ROOT, "ui_views.py"), encoding="utf-8").read()
    assert open(os.path.join(ROOT, "runtime.txt")).read().strip() == "python-3.12"
    assert open(os.path.join(ROOT, ".python-version")).read().strip() == "3.12"


# 13 --------------------------------------------------------------- fit-out stays hidden; its risk run works
def test_fitout_hidden_and_risk_run_works():
    assert E.FITOUT_ENABLED is False and E.PROJECT_TYPES == [E.GREENFIELD]
    r = E.run_model(deepcopy(E.PRESETS["Existing-hall fit-out (200 racks, 15 kW -> GB300)"]))
    m = MC.simulate(r)
    assert m["rfi_p50"] > 0 and m["cost_p80"] >= m["cost_p50"] > 0


# app -------------------------------------------------------------- every preset + DSX, new controls
@pytest.mark.parametrize("preset", [n for n, p in E.PRESETS.items() if p.get("project_type") != E.FITOUT])
def test_app_presets_show_irr(preset, monkeypatch):
    monkeypatch.delenv("NEBIUS_API_KEY", raising=False)
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=180).run()
    at.sidebar.selectbox(key="w_preset").set_value(preset).run()
    assert not at.exception, [e.message for e in at.exception]
    body = " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption)
    assert "not a bid" in body
    assert any("IRR" in (mm.value or "") or "IRR" in str(mm.proto.delta) for mm in at.metric) or "IRR" in body


def test_app_dsx_and_new_controls(monkeypatch):
    monkeypatch.delenv("NEBIUS_API_KEY", raising=False)
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=180).run()
    at.sidebar.selectbox(key="w_delivery").set_value(DX.DSX).run()
    assert not at.exception, [e.message for e in at.exception]
    at.sidebar.radio(key="w_gpu_basis").set_value(E.GPU_BASIS_ONDEMAND).run()
    at.sidebar.selectbox(key="w_clim").set_value(CLM.BASIS_04).run()
    at.sidebar.number_input(key="w_clear").set_value(4.0).run()
    at.sidebar.number_input(key="w_sds").set_value(0.6).run()
    at.sidebar.number_input(key="w_upsb").set_value(8).run()
    assert not at.exception, [e.message for e in at.exception]


def test_new_inputs_validated():
    for kw in (dict(tax_rate=1.5), dict(cooler_approach_k=-1), dict(seismic_sds=-0.1), dict(ups_block_modules=0)):
        with pytest.raises(ValueError):
            _res(**kw)
