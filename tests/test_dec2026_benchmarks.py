"""1 Dec 2026 benchmark update: regional power waits, size factor, reconciliation, GPU rates, codes, sources."""
import math
import os
import sys

import pytest
from streamlit.testing.v1 import AppTest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import buildcx as CX  # noqa: E402
import guide as G  # noqa: E402
import codes as CD  # noqa: E402
import costlines as CL  # noqa: E402
import engine as E  # noqa: E402
import platforms as PL  # noqa: E402
import report as R  # noqa: E402

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")


# ------------------------------------------------------------------ regional months to utility power
def test_every_region_has_a_wait_entry_with_kind_and_basis():
    assert set(E.GRID_WAIT) == set(E.REGION_NAMES)
    for r, (months, kind, basis) in E.GRID_WAIT.items():
        assert kind in ("published", "estimate", "none") and months > 0 and basis, r
        if kind == "none":
            assert months == E.GRID_WAIT_PLACEHOLDER == 54 and "no sourced" in basis, r
        else:
            # Dec 2026 (Kosha): named sources and links removed from the app; each sourced figure keeps its dated basis.
            assert "20" in basis and "http" not in basis, r


def test_sourced_regions():
    assert E.region_wait("US - Northern Virginia")[:2] == (54, "published")
    assert E.region_wait("US - Dallas / Texas")[:2] == (36, "published")       # mid-point of 2-4 years
    assert E.region_wait("US - Phoenix")[:2] == (42, "estimate")
    assert E.region_wait("Singapore")[:2] == (48, "published")
    assert E.region_wait("India - Mumbai")[:2] == (24, "published")
    for r in ("US - New York / New Jersey", "Ireland - Dublin", "Nordics - Stockholm / Oslo"):
        assert E.region_wait(r)[:2] == (54, "none")


def test_region_default_applies_unless_the_caller_sets_months():
    assert E.run_model()["inputs"]["months_to_power"] == 54
    assert E.run_model({"region": "US - Dallas / Texas"})["inputs"]["months_to_power"] == 36
    assert E.run_model({"region": "US - Phoenix"})["inputs"]["months_to_power"] == 42
    assert E.run_model({"region": "US - Dallas / Texas", "months_to_power": 20})["inputs"]["months_to_power"] == 20
    # the edge preset now follows its location (Dallas, 36 months)
    assert E.run_model(E.PRESETS["10 MW edge AI hall"])["inputs"]["months_to_power"] == 36


def test_wait_warnings():
    w = lambda inp: " ".join(E.run_model(inp)["warnings"])           # noqa: E731
    assert "below the published grid-connection wait" in w({"months_to_power": 36})
    assert "below the published grid-connection wait" not in w({})
    assert "below the published grid-connection wait" in w({"region": "US - Dallas / Texas", "months_to_power": 18})
    assert "below the published grid-connection wait" not in w({"region": "US - Dallas / Texas"})
    assert "modelled estimate" in w({"region": "US - Phoenix"})
    assert "no sourced figure" in w({"region": "US - New York / New Jersey"})
    assert "no sourced figure" not in w({"region": "US - New York / New Jersey", "months_to_power": 60})
    assert "no sourced time-to-power" in w({"region": "Ireland - Dublin"})
    assert "paused until 2028" in w({"region": "Ireland - Dublin"})


def test_region_change_updates_months_in_the_app():
    at = AppTest.from_file(APP, default_timeout=180).run()
    assert not at.exception and at.number_input(key="w_mtp").value == 54
    at.selectbox(key="w_region").set_value("US - Dallas / Texas").run()
    assert not at.exception and at.number_input(key="w_mtp").value == 36
    at.selectbox(key="w_region").set_value("Singapore").run()
    assert at.number_input(key="w_mtp").value == 48
    at.selectbox(key="w_region").set_value("India - Mumbai").run()
    assert at.number_input(key="w_mtp").value == 24
    at.selectbox(key="w_region").set_value("US - New York / New Jersey").run()
    assert at.number_input(key="w_mtp").value == 54
    assert any("No sourced figure" in c.value for c in at.caption)


# ------------------------------------------------------------------ size factor and reconciliation
@pytest.mark.parametrize("mw,f", [(1.0, 8.5 / 7.5), (4.9, 8.5 / 7.5), (10.0, 8.5 / 7.5), (19.9, 8.5 / 7.5),
                                  (20.0, 1.0), (100.0, 1.0), (1000.0, 1.0)])
def test_scale_factor(mw, f):
    assert E.scale_factor(mw) == pytest.approx(f)
    assert E.scale_factor(mw, on=False) == 1.0


def test_scale_factor_applied_flagged_and_switchable():
    on, off = E.run_model({"it_mw": 10.0}), E.run_model({"it_mw": 10.0, "scale_adjust": False})
    assert on["design"]["cost"]["base"] == pytest.approx(off["design"]["cost"]["base"] * 8.5 / 7.5)
    assert any("Facility basis raised 13%" in x for x in on["warnings"])
    assert not any("Facility basis raised" in x for x in off["warnings"])
    assert any("Below 5 MW" in x for x in E.run_model({"it_mw": 2.0})["warnings"])
    assert not any("Facility basis raised" in x for x in E.run_model({"it_mw": 100.0})["warnings"])


def test_reconciliation_table():
    rec = E.run_model()["reconciliation"]
    assert rec[1]["$/MW"] == 17.6e6
    assert rec[2]["$/MW"] == pytest.approx(rec[0]["$/MW"] - 17.6e6)
    assert rec[3]["$/MW"] == pytest.approx(17.6e6 * 0.85)
    assert 5e6 < rec[0]["$/MW"] < 60e6


# ------------------------------------------------------------------ re-sourced numbers
def test_gpu_defaults_and_ranges_from_dated_sources():
    gh = {n: PL.platform(n)["gpu_hr"] for n in ("H100 HGX", "H200 HGX", "B200 HGX", "GB200 NVL72", "GB300 NVL72")}
    # one basis (Dec 2, 2026): median 3-year reserved price on one tracker; GB200 is a labelled estimate
    assert gh == {"H100 HGX": 2.24, "H200 HGX": 2.37, "B200 HGX": 3.98, "GB200 NVL72": 4.73, "GB300 NVL72": 5.10}
    assert E.GPU_MARKET == {"H100 HGX": (1.18, 11.06), "H200 HGX": (2.00, 10.60), "B200 HGX": (3.15, 14.24),
                            "GB200 NVL72": (3.63, 27.04), "GB300 NVL72": (4.62, 18.00)}
    for n, (lo, hi) in E.GPU_MARKET.items():          # every default sits inside its own public range
        assert lo <= PL.platform(n)["gpu_hr"] <= hi, n
        assert any(c["check"] == "gpu_price" and c["ok"] and E.GPU_MARKET_DATE in c["source"]
                   for c in E.run_model({"platform": n})["checks"]), n


def test_diesel_and_turbine_notes():
    assert CL.RATES["diesel_per_gal"] == pytest.approx(5.02)
    assert "278 weeks" in CX.TURBINE_NOTE and "137 weeks" in CX.TURBINE_NOTE


def test_kyber_timing_warning():
    w = " ".join(E.run_model({"platform": "Kyber NVL144 (Vera Rubin Ultra)", "it_mw": 50.0})["warnings"])
    assert "2028" in w and "roadmap is intact" in w


def test_codes_editions_and_disclaimer():
    ed = {c: e for c, _t, e, *_ in CD.CODES}
    assert ed["NFPA 70B"] == "2026" and ed["NFPA 70E"] == "2027" and ed["NFPA 855"] == "2026"
    assert "2027" in ed["IECC"] and "mid-Jan 2027" in ed["IECC"]
    assert ed["IBC"].startswith("2027") and ed["IMC"].startswith("2027")
    assert {"NEC Article 645", "800 VDC distribution", "Tier Standard: Topology",
            "ASHRAE TC 9.9 liquid cooling"} <= set(ed)
    assert "1 Dec 2026" in CD.CODES_NOTE and "not engineering or code advice" in CD.CODES_NOTE
    assert "AC arc-flash" in next(w for c, _t, _e, _p, w, _g in CD.CODES if c == "IEEE 1584")


def test_scenario_sweep_is_finite():
    for plat in PL.LADDER:
        for mw in (1.0, 5.0, 19.9, 100.0, 1000.0):
            for reg in E.REGION_NAMES:
                r = E.run_model({"platform": plat, "it_mw": mw, "region": reg})
                h = R.headline(r)
                for k in ("total", "total_all", "per_mw", "rfs"):
                    assert math.isfinite(h[k]) and h[k] > 0, (plat, mw, reg, k)
                md = R.markdown_report(r)
                body = md.replace(G.LEGAL_NOTICE, "")   # Dec 2026: the legal notice itself says "concept-stage"
                assert "concept" not in body.lower() and "nan" not in body.lower().split()
