"""Review fixes (Dec 2026): sample narrative, phased delivery, Monte Carlo, earned value, schedule export,
GPU rate and sensitivity, utility wait option, named-source flag, fit-out flag, Excel export."""
import io
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import date

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from streamlit.testing.v1 import AppTest  # noqa: E402

import buildcx as CX  # noqa: E402
import engine as E  # noqa: E402
import evm as EV  # noqa: E402
import llm  # noqa: E402
import platforms as PL  # noqa: E402
import report as R  # noqa: E402
import risk_mc as MC  # noqa: E402
import schedule_export as SX  # noqa: E402
import sources_named as SN  # noqa: E402

APP = os.path.join(ROOT, "app.py")


@pytest.fixture(autouse=True)
def _no_key(monkeypatch):
    monkeypatch.delenv("NEBIUS_API_KEY", raising=False)


@pytest.fixture(scope="module")
def base():
    return E.run_model()


@pytest.fixture(scope="module")
def gw():
    return E.run_model({"it_mw": 1000.0, "project_name": "AI campus - 1 GW"})


# ------------------------------------------------------------------ 1. sample narrative
def test_sample_narrative_matches_default_preset(base):
    text = llm.sample_narrative()
    assert text.startswith("## Executive summary") and "Generated live" not in text
    h = R.headline(base)
    assert R.money(h["total"]).replace("B", " billion") in text          # $2.40 billion
    assert f"{h['racks']:,} racks" in text                                # 741 racks
    assert h["rfs_text"].replace("–", "-").replace("about ", "") in text.replace("–", "-")
    assert llm.sample_matches(E.summary_for_llm(base))
    assert not llm.sample_matches(E.summary_for_llm(E.run_model({"it_mw": 50.0})))
    assert "not generated live" in llm.SAMPLE_LABEL and "Nemotron" not in llm.SAMPLE_LABEL


def test_app_shows_labelled_sample_without_key():
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    caps = [c.value for c in at.caption]
    assert any(c.startswith("Sample narrative, saved earlier (not generated live)") for c in caps)
    assert not any(c.startswith("AI narrative ·") for c in caps)


# ------------------------------------------------------------------ 2. phased delivery
def test_auto_phases():
    assert CX.phase_count(100) == 1 and CX.phase_count(250) == 1 and CX.phase_count(251) == 2
    assert CX.phase_count(1000) == 4 and CX.phase_count(1000, 2) == 2


def test_one_gw_is_four_phases_with_staggered_ready_for_it(gw, base):
    P = gw["cx"]["schedule"]["phased"]
    assert P["count"] == 4 and P["phase_mw"] == pytest.approx(250)
    rows = P["phases"]
    for a, b in zip(rows, rows[1:]):
        assert b["rfi"] - a["rfi"] == pytest.approx(6.0) and b["rfi_low"] <= b["rfi"] <= b["rfi_high"] + 1e-9
    S = gw["cx"]["schedule"]
    assert S["build_months"] < 40                     # each phase is sized at 250 MW, not capped at 40
    assert P["campus_range_text"].endswith("months from start")
    assert any(p["track"] == "Later phases" for p in S["phases"])
    assert len(R.phase_table(gw)) == 4
    # 100 MW stays a single phase with unchanged results
    assert base["cx"]["schedule"]["phased"]["count"] == 1
    assert base["cx"]["schedule"]["range_text"] == "about 59–62 months from start"   # 54-month N. Virginia utility wait


def test_phase_input_and_stagger():
    r = E.run_model({"it_mw": 1000.0, "phases": 2, "phase_stagger_months": 12})
    P = r["cx"]["schedule"]["phased"]
    assert P["count"] == 2 and P["phases"][1]["rfi"] - P["phases"][0]["rfi"] == pytest.approx(12)
    pl = E.summary_for_llm(r)["schedule"]
    assert pl["delivery_phases"] == 2 and len(pl["ready_for_it_by_phase"]) == 2


# ------------------------------------------------------------------ 3. Monte Carlo
def test_monte_carlo_is_deterministic_and_ordered(base):
    a, b = MC.simulate(base), MC.simulate(base)
    assert a["cost_p50"] == b["cost_p50"] and a["rfi_p80"] == b["rfi_p80"]
    assert a["cost_p10"] <= a["cost_p50"] <= a["cost_p80"] <= a["cost_p90"]
    assert a["rfi_p50"] <= a["rfi_p80"] and a["rfi_p50"] >= base["cx"]["schedule"]["sc_low"]
    assert all(0 < r["Probability"] <= 1 for r in MC.risk_rows(base))
    assert all("probability" not in r for r in base["cx"]["risks"])       # the register itself stays qualitative


def test_monte_carlo_no_risks_stays_near_estimate(base):
    m = MC.simulate(base, rows=[])
    S = base["cx"]["schedule"]
    assert S["sc_low"] <= m["rfi_p50"] <= S["sc_high"] and m["delay_p80"] == 0
    assert 0.9 * m["base_cost"] <= m["cost_p50"] <= 1.2 * m["base_cost"]


def test_monte_carlo_more_probability_more_delay(base):
    rows = MC.risk_rows(base)
    hi = [{**r, "Probability": 1.0} for r in rows]
    assert MC.simulate(base, hi)["rfi_p80"] > MC.simulate(base, rows)["rfi_p80"]


# ------------------------------------------------------------------ 4. earned value
def test_evm_formulas():
    import pandas as pd
    df = pd.DataFrame([{"Work package": "A", "Budget ($)": 100.0, "Planned start (month)": 0.0,
                        "Planned finish (month)": 10.0, "% complete": 40.0, "Actual cost ($)": 50.0}])
    T = EV.compute(df, 5.0)["totals"]
    assert T["PV"] == pytest.approx(50) and T["EV"] == pytest.approx(40) and T["AC"] == pytest.approx(50)
    assert T["SPI"] == pytest.approx(0.8) and T["CPI"] == pytest.approx(0.8)
    assert T["EAC"] == pytest.approx(125) and T["VAC"] == pytest.approx(-25)
    assert T["EAC_cpi_spi"] == pytest.approx(50 + 60 / 0.64)


def test_evm_baseline_and_csv_roundtrip(base):
    b = EV.baseline(base)
    # contingency is management reserve, outside the baseline (expert review, Dec 2026)
    assert b["Budget ($)"].sum() + EV.management_reserve(base) == pytest.approx(base["design"]["cost_lines"]["total"],
                                                                               rel=1e-6)
    assert EV.management_reserve(base) > 0
    assert (b["Planned finish (month)"] > b["Planned start (month)"]).all()
    back = EV.read_csv(EV.example_progress(b, 30).to_csv(index=False))
    T = EV.compute(back, 30)["totals"]
    assert T["SPI"] == pytest.approx(0.9, abs=0.01) and T["CPI"] == pytest.approx(1 / 1.08, abs=0.01)
    with pytest.raises(ValueError):
        EV.read_csv("a,b\n1,2\n")


# ------------------------------------------------------------------ 5. schedule export
def test_mspdi_export(gw):
    xml = SX.to_mspdi(gw, date(2027, 1, 4))
    root = ET.fromstring(xml)
    ns = {"p": "http://schemas.microsoft.com/project"}
    tasks = root.findall(".//p:Task", ns)
    names = [t.findtext("p:Name", namespaces=ns) for t in tasks]
    assert any(n.startswith("Notice to proceed") for n in names)
    assert any(n.startswith("Procure: Large power transformers") for n in names)
    assert any(n.startswith("Phase 4") for n in names)
    uids = {t.findtext("p:UID", namespaces=ns) for t in tasks}
    links = root.findall(".//p:PredecessorLink", ns)
    assert links and all(l.findtext("p:PredecessorUID", namespaces=ns) in uids for l in links)


def test_export_logic_reproduces_months(base):
    T = {t["uid"]: t for t in SX.tasks(base)}
    for t in T.values():
        for p in t["preds"]:
            u = T[p["uid"]]
            if p["type"] == "FS":
                assert t["sd"] >= u["fd"] + p["lag"]
            else:
                assert t["sd"] == u["sd"] + p["lag"]


def test_xer_export(base):
    x = SX.to_xer(base, date(2027, 1, 4)).decode()
    assert x.startswith("ERMHDR") and x.rstrip().endswith("%E")
    for t in ("%T\tPROJECT", "%T\tCALENDAR", "%T\tPROJWBS", "%T\tTASK", "%T\tTASKPRED"):
        assert t in x
    # every row has as many fields as its header
    fields = 0
    for line in x.splitlines():
        if line.startswith("%F"):
            fields = len(line.split("\t"))
        elif line.startswith("%R"):
            assert len(line.split("\t")) == fields


# ------------------------------------------------------------------ 6. GPU rate, sensitivity, utility wait
def test_gb300_rate_is_mid_market():
    lo, hi = E.GPU_CONTRACT_RANGE["GB300 NVL72"]
    assert (lo, hi) == (4.62, 7.15)
    assert lo <= PL.PLATFORMS["GB300 NVL72"]["gpu_hr"] == 5.10 <= hi    # median 3-year price (one basis, Dec 2026)


def test_sensitivity_tornado(base):
    rows = E.sensitivity(base)
    assert [r["swing"] for r in rows] == sorted((r["swing"] for r in rows), reverse=True)
    g = next(r for r in rows if r["driver"] == "GPU rental rate")
    assert g["worse_npv"] < base["design"]["npv"] < g["better_npv"]
    c = next(r for r in rows if r["driver"] == "Construction cost (non-IT)")
    assert c["worse_npv"] < base["design"]["npv"] < c["better_npv"]
    assert E.run_model()["design"]["npv"] == base["design"]["npv"]       # sensitivity does not change the base


def test_utility_wait_48_months_option():
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.selectbox(key="w_wait").set_value("48 months (primary market, grid waits above 4 years)").run()
    assert not at.exception and at.number_input(key="w_mtp").value == 48
    r48 = E.run_model({"months_to_power": 48})
    assert r48["cx"]["schedule"]["sc"] > E.run_model({"months_to_power": 36})["cx"]["schedule"]["sc"]
    at.selectbox(key="w_wait").set_value("54 months (Northern Virginia, best case in late 2026)").run()
    assert not at.exception and at.number_input(key="w_mtp").value == 54


# ------------------------------------------------------------------ 7. named sources (owner decision)
def test_named_sources_off_by_default_and_not_in_outputs(base):
    assert SN.SHOW_NAMED_SOURCES is False
    text = R.markdown_report(base) + llm.fallback_narrative(base)
    for pub, *_ in SN.NAMED_SOURCES:
        if pub != "Compute Market Price":
            assert pub not in text
    at = AppTest.from_file(APP, default_timeout=120).run()
    body = " ".join(m.value for m in at.markdown)
    assert "Cushman" not in body and "Citations" not in body


# ------------------------------------------------------------------ 8. cleanup and Excel
def test_fitout_is_feature_flagged_off():
    assert E.FITOUT_ENABLED is False and E.PROJECT_TYPES == [E.GREENFIELD]
    doc = E.__doc__
    assert "greenfield only" in doc and "FITOUT_ENABLED" in doc and "Two project types" not in doc


def test_excel_export_has_every_table(gw):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(R.excel_bytes(gw)))
    tables = R.all_tables(gw)
    assert wb.sheetnames[0] == "Contents" and len(wb.sheetnames) == len(tables) + 1
    assert all(len(n) <= 31 for n in wb.sheetnames)
    for k in ("phases", "returns_3yr_contract"):
        assert k in tables
    for k in ("roi_sensitivity", "risk_likely_cautious", "cash_flow", "future_paths"):   # Under research: not exported
        assert k not in tables


def test_ci_workflow_runs_pytest():
    paths = [os.path.join(ROOT, ".github", "workflows", "tests.yml"), os.path.join(ROOT, "ci", "tests.yml")]
    found = [p for p in paths if os.path.exists(p)]
    assert found
    wf = open(found[0], encoding="utf-8").read()
    assert "pytest" in wf and "requirements.txt" in wf


def test_new_ui_text_is_plain_and_has_no_dates_or_internal_refs():
    src = " ".join(open(os.path.join(ROOT, f), encoding="utf-8").read() for f in ("ui_views.py", "app.py"))
    for word in ("workbook", "sheet ", "Class 5", "screening"):
        assert word not in src, word
    assert not re.search(r"ready for IT (on|by) \w+ \d{4}", src, re.I)


def test_every_tab_renders_for_one_gw():
    at = AppTest.from_file(APP, default_timeout=180).run()
    at.number_input(key="w_mw").set_value(1000.0).run()
    assert not at.exception, [e.message for e in at.exception]
    labels = [t.label for t in at.tabs]
    assert any("Earned value" in x for x in labels)
    assert any(m.label.startswith("Ready to run, phase 1") for m in at.metric)
    assert not any(m.label == "Cost, cautious" for m in at.metric)   # placeholder probabilities: under research
    assert any("Under research" in x.value and "probabilities" in x.value for x in at.info)
    assert any("Phased delivery: 4 phases" in m.value for m in at.markdown)
