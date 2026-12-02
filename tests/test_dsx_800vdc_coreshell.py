"""Pods (two clocks + site readiness), 800 VDC power architecture, core-and-shell check,
162-week transformer midpoint, current Vera Rubin / Kyber naming, editable Monte Carlo probabilities."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from streamlit.testing.v1 import AppTest  # noqa: E402

import buildcx as CX  # noqa: E402
import delivery as DV  # noqa: E402
import engine as E  # noqa: E402
import platforms as PL  # noqa: E402
import report as R  # noqa: E402

APP = os.path.join(ROOT, "app.py")
KYBER = "Kyber NVL144 (Vera Rubin Ultra)"
READY = {k: True for k, _ in DV.READINESS}


@pytest.fixture(autouse=True)
def _no_key(monkeypatch):
    monkeypatch.delenv("NEBIUS_API_KEY", raising=False)


GB = {"platform": "GB300 NVL72"}   # engineering checks pinned to GB300 numbers (default is now Vera Rubin)


@pytest.fixture(scope="module")
def base():
    return E.run_model(GB)


# ------------------------------------------------------------------ transformer lead
def test_transformer_planning_midpoint_162(base):
    lt = {k: (lo, hi, t, b) for k, _n, lo, hi, t, b in CX.LEAD_TIMES}
    lo, hi, typ, basis = lt["main_tx"]
    assert (lo, typ) == (128, 162) and hi >= 162 and E.TRANSFORMER_WEEKS == 162
    assert "162" in basis and "128" in basis
    assert hi == 210 and "210" in basis
    r36 = E.run_model({**GB, "months_to_power": 36})
    tx = next(x for x in r36["cx"]["schedule"]["items"] if x["key"] == "main_tx")
    assert tx["lead_typ"] == 162 and tx["rfq"] < 0 and tx["flag"].startswith("Critical")
    assert r36["cx"]["schedule"]["range_text"] == "about 43–62 months from start"
    # default = Northern Virginia, 54 months to utility power (Oct 2026: "54 months at best")
    assert E.DEFAULT_INPUTS["months_to_power"] == 54
    assert base["cx"]["schedule"]["range_text"] == "about 59–62 months from start"


# ------------------------------------------------------------------ naming
def test_current_nvidia_rack_names():
    assert "Vera Rubin NVL72" in PL.LADDER and KYBER in PL.LADDER
    assert "Vera Rubin NVL144" not in PL.PLATFORMS and "Rubin Ultra NVL576 (Kyber)" not in PL.PLATFORMS
    k = PL.PLATFORMS[KYBER]
    assert k["kw"] == 600 and k["status"] == "announced" and "eight MGX racks" in k["spec_note"]
    assert "earlier called NVL144" in PL.PLATFORMS["Vera Rubin NVL72"]["spec_note"]
    assert "Kyber NVL144" in E.HORIZON_TEXT["10 years"] and "NVL576 /" not in E.HORIZON_TEXT["10 years"]


# ------------------------------------------------------------------ power architecture
def test_power_architecture_default_ac_no_warning(base):
    pa = base["design"]["power_arch"]
    assert pa["arch"] == DV.AC and pa["warning"] is None and pa["extra_cost"] is None
    p = PL.PLATFORMS["GB300 NVL72"]
    assert pa["dc_amps"] == pytest.approx(p["kw_peak"] * 1000 / 800)
    assert len(base["warnings"]) == 0                      # first screen unchanged


def test_kyber_on_ac_warns_and_dc_clears_it():
    ac = E.run_model({**GB, "platform": KYBER})
    assert any("native 800 VDC" in w for w in ac["warnings"])
    for arch in (DV.DC_RACK, DV.DC_HALL):
        dc = E.run_model({**GB, "platform": KYBER, "power_arch": arch})
        assert not any("native 800 VDC" in w for w in dc["warnings"])


def test_dc_cost_only_when_entered_and_not_in_total(base):
    dc = E.run_model({**GB, "power_arch": DV.DC_HALL})
    assert dc["design"]["power_arch"]["extra_cost"] is None
    assert dc["design"]["capex"] == pytest.approx(base["design"]["capex"])
    dc2 = E.run_model({**GB, "power_arch": DV.DC_HALL, "dc_cost_per_mw": 50_000})
    assert dc2["design"]["power_arch"]["extra_cost"] == pytest.approx(50_000 * 100)
    assert dc2["design"]["capex"] == pytest.approx(base["design"]["capex"])
    assert E.run_model({**GB, "dc_cost_per_mw": 50_000})["design"]["power_arch"]["extra_cost"] is None   # AC: ignored


# ------------------------------------------------------------------ pods
def test_pods_off_by_default(base):
    assert not base["design"]["pods"]["active"]


def test_pods_fail_until_site_ready():
    r = E.run_model({**GB, "delivery_method": DV.PODS, "pod_count": 10, "pod_size": 10.0})
    pod = r["design"]["pods"]
    assert pod["status"] == "Planned" and len(pod["missing"]) == len(DV.READINESS)   # the schedule has it ready at energization
    assert not any("tick" in w.lower() or "confirm before" in w.lower() for w in r["warnings"])
    ok = E.run_model({**GB, "delivery_method": DV.PODS, "pod_count": 10, "pod_size": 10.0, **READY})["design"]["pods"]
    assert ok["status"] == "Pass" and not ok["missing"]


def test_pods_two_clocks_and_no_invented_size_or_price(base):
    S = base["cx"]["schedule"]
    r = E.run_model({**GB, "delivery_method": DV.PODS, "pod_count": 10, "pod_size": 10.0, **READY})
    pod = r["design"]["pods"]
    assert pod["site_month"] == pytest.approx(S["energization"])
    assert pod["first_token_month"] == pytest.approx(S["energization"] + 14 / DV.DAYS_PER_MONTH)
    assert pod["pod_mw"] == pytest.approx(100) and pod["capex"] is None
    assert r["design"]["capex"] == pytest.approx(base["design"]["capex"])         # pods never change the totals
    empty = E.run_model({**GB, "delivery_method": DV.PODS})["design"]["pods"]
    assert empty["status"] in ("Fail", "Incomplete") and empty["pod_mw"] == 0
    assert any("does not assume a pod size" in n for n in empty["notes"])
    priced = E.run_model({**GB, "delivery_method": DV.PODS, "pod_count": 4, "pod_basis": "Racks per pod",
                          "pod_size": 50, "pod_capex": 2e7, "pod_days": 30, **READY})["design"]["pods"]
    assert priced["capex"] == pytest.approx(8e7) and priced["mw_per_pod"] == pytest.approx(50 * 135 / 1000)
    assert priced["first_token_month"] == pytest.approx(S["energization"] + 30 / DV.DAYS_PER_MONTH)


# ------------------------------------------------------------------ core and shell
def test_core_shell_fails_when_structure_cannot_carry_kyber(base):
    rows = base["design"]["core_shell"]
    floor = next(r for r in rows if r["Item"].startswith("Floor live load") and "Kyber" in r["Item"])
    assert floor["Day one"] == 507 and floor["Target"] == 516 and floor["Result"] == "Fail"
    assert floor["Tag"] == DV.NOW
    assert {r["Tag"] for r in rows if r["Item"].startswith(("Reserved MEP", "Spare busway"))} == {DV.LATER}
    assert {r["Tag"] for r in rows if r["Item"].startswith(("Floor", "Slab", "Clear height"))} == {DV.NOW}
    kyb = E.run_model({**GB, "platform": KYBER})["design"]["core_shell"]
    assert next(r for r in kyb if r["Item"].startswith("Floor live load") and "Kyber" in r["Item"])["Result"] == "Pass"


def test_new_tables_in_excel_export(base):
    t = R.all_tables(base)
    assert "core_and_shell_check" in t and "power_architecture" in t and "delivery_pods" not in t


# ------------------------------------------------------------------ app
def test_app_pods_power_and_core_shell_render():
    at = AppTest.from_file(APP, default_timeout=180).run()
    assert not at.exception
    body = " ".join(m.value for m in at.markdown)
    assert "Core and shell: is the building ready" in body and "Power architecture: AC" in body
    assert at.data_editor(key="mc_rows") is not None                  # risk probabilities are editable
    at.selectbox(key="w_delivery").set_value(DV.PODS).run()
    at.number_input(key="w_pod_n").set_value(10).run()
    at.number_input(key="w_pod_size").set_value(10.0).run()
    assert not at.exception, [e.message for e in at.exception]
    assert not at.error                                   # nothing to tick: the schedule sets site readiness
    assert not any("w_ready" in str(getattr(c, "key", "")) for c in at.checkbox)
    assert any(m.label == "First token" for m in at.metric)


# ------------------------------------------------------------------ fact check, Dec 1, 2026
def test_fact_checked_values():
    vr = PL.PLATFORMS["Vera Rubin NVL72"]
    assert vr["kw"] == 227 and vr["weight_lb"] == 4000 and vr["status"] == "shipping"
    assert "264" not in vr["spec_note"]
    assert "Building the 800 VDC Ecosystem" in DV.ARCH_SOURCE and "2027" not in DV.ARCH_SOURCE
    assert "delivery to running" in DV.POD_DAYS_NOTE
    lt = {k: (lo, hi, t) for k, _n, lo, hi, t, _b in CX.LEAD_TIMES}
    assert lt["lv_swbd"] == (18, 50, 36)
    rows = E.run_model(GB)["design"]["core_shell"]
    vr_floor = next(r for r in rows if r["Item"].startswith("Floor") and "Vera Rubin" in r["Item"])
    assert vr_floor["Target"] == 580 and vr_floor["Result"] == "Fail"
    assert all("estimate" in r["Item"] for r in rows if "Kyber" in r["Item"])


def test_sample_narrative_future_paths_match_model():
    txt = open(os.path.join(ROOT, "docs", "sample_nemotron_narrative.md"), encoding="utf-8").read()
    f = E.run_model()["future"]                         # default preset: Vera Rubin NVL72 (Dec 2, 2026)
    words = lambda m: m.replace("B", " billion").replace("M", " million")      # noqa: E731
    for x in f["paths"]:            # path costs are under research: none may appear in the sample
        assert words(R.money(x["pv_total"])) not in txt, x["path"]
    assert "516 pounds per square foot versus 580" in txt and "under research" in txt
