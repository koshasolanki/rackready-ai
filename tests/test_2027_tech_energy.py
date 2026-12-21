"""Tests for 2027 new technologies table, 2027 energy & grid reality, optional +1.5c/kWh stress test,
2027 code notes, and Dec 21 QA/QC fixes."""
import io
import os
import re
import sys

import openpyxl
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import codes as CD  # noqa: E402
import engine as E  # noqa: E402
import new_tech as NT  # noqa: E402
import report as R  # noqa: E402

FORBIDDEN_BRANDS = re.compile(
    r"\b(Bloom|GE\s+Vernova|Siemens|Kairos|Lazard|NREL|EIA|Dominion|AEP|PJM|ERCOT|NERC|"
    r"Cushman|Wakefield|JLL|CBRE|Wood\s+Mackenzie|Epoch\s+AI|CoreWeave|Nebius|AWS|Azure)\b",
    re.I,
)
URL_RE = re.compile(r"https?://")


def test_new_tech_table_structure_and_no_brands():
    df = NT.new_tech_table(100.0)
    assert len(df) == 9
    assert not df.isna().any().any()
    assert "Ballpark at 100 MW (not in total)" in df.columns

    # Verified EIA AEO2026 rates present; unverified items labelled cleanly
    by_name = {item["technology"]: item for item in NT.NEW_TECH}
    assert by_name["Solid-oxide fuel cells (with 800-volt DC option)"]["usd_per_kw"] == 8287.0
    assert by_name["Heavy-frame natural gas turbines (bring-your-own-power)"]["usd_per_kw"] == 1086.0
    assert by_name["Aeroderivative gas turbines (faster bridge power)"]["usd_per_kw"] == 2275.0
    assert by_name["Utility-scale battery energy storage (4-hour lithium-ion)"]["usd_per_kw"] == 1521.0
    assert by_name["Small modular nuclear reactors"]["usd_per_kw"] == 9831.0
    for unverified in (
        "800-volt DC power architecture & solid-state transformers",
        "Two-phase liquid & immersion cooling",
        "NVIDIA DSX POD (factory-built modular block)",
        "NVIDIA Kyber NVL144 (600 kW rack)",
    ):
        assert by_name[unverified]["usd_per_kw"] is None
        assert by_name[unverified]["published_price"] in ("In development", "Under research")

    # Zero forbidden brand names or external URLs across all user-facing strings
    blob = "\n".join([
        df.to_string(),
        NT.NEW_TECH_NOTE,
        NT.ENERGY_2027_TITLE,
        NT.ENERGY_2027_SUMMARY,
        *NT.ENERGY_2027_BULLETS,
    ])
    assert FORBIDDEN_BRANDS.search(blob) is None, f"Found forbidden brand in new_tech: {FORBIDDEN_BRANDS.search(blob)}"
    assert URL_RE.search(blob) is None, "External URL found in new_tech user-facing text"


def test_default_baseline_unchanged_and_no_double_counting():
    res = E.run_model({})
    h = R.headline(res)
    assert res["inputs"]["power_stress_2027"] is False
    assert abs(h["total"] / 1e6 - 2402.22) < 0.5
    assert abs(h["per_mw"] / 1e6 - 24.02) < 0.05
    assert round(res["cx"]["schedule"]["sc"]) == 60
    assert round(res["design"]["contract"]["recovered_3yr"] * 100) == 75


def test_power_stress_2027_toggle():
    base = E.run_model({})
    stressed = E.run_model({"power_stress_2027": True})
    assert abs(base["design"]["power_cost"] - 0.085) < 1e-6
    assert abs(stressed["design"]["power_cost"] - 0.100) < 1e-6
    # Capex & schedule untouched; energy spend rises and 3-yr recovery drops
    assert stressed["design"]["capex"] == base["design"]["capex"]
    assert stressed["cx"]["schedule"]["sc"] == base["cx"]["schedule"]["sc"]
    assert stressed["design"]["contract"]["energy"] > base["design"]["contract"]["energy"]
    assert stressed["design"]["contract"]["recovered_3yr"] < base["design"]["contract"]["recovered_3yr"]


def test_2027_codes_and_qa_fixes():
    assert E.SOURCES_CHECKED == "21 December 2026"
    by_code = {c: (e, w) for c, _t, e, _p, w, _g in CD.CODES}
    assert "Group F-1" in by_code["IBC"][1]
    assert "Group F-1" in by_code["IFC"][1]
    assert "AI Addendum" in by_code["TIA-942"][0] and "mid-2027" in by_code["TIA-942"][1]

    res = E.run_model({})
    mc = R.monte_carlo_tables(res)
    assert "risk_likely_cautious" in mc and "risk_p50_p80" not in mc
    assert list(mc["risk_likely_cautious"].columns) == ["Result", "Estimate", "Likely", "Cautious"]

    wb = openpyxl.load_workbook(io.BytesIO(R.excel_bytes(res, extra=mc)))
    assert "Risk likely cautious" in wb.sheetnames
    assert "New technologies" in wb.sheetnames
    for name in wb.sheetnames:
        assert "P50" not in name and "P80" not in name, f"Jargon in sheet name: {name}"
        ws = wb[name]
        for row in ws.iter_rows(values_only=True):
            for val in row:
                if isinstance(val, str):
                    assert "P50" not in val and "P80" not in val, f"Jargon in {name}: {val}"

    md = R.markdown_report(res)
    assert "## New technologies: pricing and notes" in md
    assert "2027 energy and grid reality" in md
    assert "21 December 2026" in md
