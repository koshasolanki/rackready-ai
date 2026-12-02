"""Round 5 corrections: contingency counted once, 1 GW preset, current rack names and leads, bottleneck callout."""
import os
import pathlib
from copy import deepcopy

import pytest

import dsx_pod as DX
import engine as E
import report as R
import risk_mc as MC

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP = os.path.join(ROOT, "app.py")
P100 = "100 MW AI campus"
P10 = "10 MW edge AI hall"
P1G = "1 GW AI campus (phased)"


def _res(name, **kw):
    i = deepcopy(E.PRESETS[name])
    i.update(kw)
    return E.run_model(i)


def test_monte_carlo_counts_contingency_once():
    r = _res(P100)
    mc = MC.simulate(r)
    cont = r["design"]["cost_lines"]["carve"]["contingency"]
    assert cont > 0 and mc["contingency_in_estimate"] == pytest.approx(cont)
    # the simulated base excludes the planning contingency, so raising it barely moves the simulated cost
    hi = MC.simulate(_res(P100, contingency=0.20))
    det_gap = _res(P100, contingency=0.20)["design"]["cost_lines"]["total"] - r["design"]["cost_lines"]["total"]
    assert det_gap > 0
    assert abs(hi["cost_p50"] - mc["cost_p50"]) < 0.25 * det_gap


def test_deterministic_total_has_one_contingency():
    r = _res(P100)
    a = r["design"]["cost_lines"]["total"]
    b = _res(P100, contingency=0.20)["design"]["cost_lines"]["total"]
    assert b > a  # contingency still moves the deterministic estimate, once


def test_one_gw_preset_is_phased():
    r = _res(P1G)
    h = R.headline(r)
    assert h["phases"] == 4 and abs(h["it_mw"] - 1000) < 1


def test_current_names_and_figures():
    assert "227" in E.HORIZON_TEXT["5 years"] and "about 230" not in E.HORIZON_TEXT["5 years"]
    assert "Vera Rubin NVL72" in E.HORIZON_TEXT["5 years"]
    for p in ROOT.glob("*.py"):
        t = p.read_text()
        assert "62-110" not in t, p.name
        for line in t.splitlines():  # NVIDIA's announced timing may be shown, but only next to the reported slip
            if "2H 2027" in line:
                assert "2028" in line, (p.name, line)


def test_bottleneck_names_transformers_at_162_weeks():
    b = R.bottleneck(_res(P100))
    assert "162" in b["text"] and b["lead_wk"] == 162
    assert b["power_month"] > 0 and b["critical_path"]


@pytest.mark.parametrize("mode", ["default", "10mw", "1gw", "dsx"])
def test_every_tab_renders_without_exceptions(mode):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=180).run()
    if mode == "10mw":
        at.sidebar.selectbox(key="w_preset").set_value(P10).run()
    elif mode == "1gw":
        at.sidebar.selectbox(key="w_preset").set_value(P1G).run()
    elif mode == "dsx":
        at.sidebar.selectbox(key="w_delivery").set_value(DX.DSX).run()
    assert not at.exception, [e.message for e in at.exception]
    assert len(at.tabs) >= 9
    # each tab opens with one callout and a headline; the home answers cost, power date and bottleneck
    labels = [m.label for m in at.metric]
    assert any(l.startswith("Utility power on") for l in labels)
    assert any("Critical path" in m.value for m in at.markdown)
    if mode == "dsx":
        assert any(l.startswith("First token") for l in labels)
