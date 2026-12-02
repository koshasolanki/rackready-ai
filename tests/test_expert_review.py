"""Round 6 (independent expert review): verified fixes."""
from copy import deepcopy

import pandas as pd
import pytest

import engine as E
import evm as EV
import risk_mc as MC

P100 = "100 MW AI campus"


def _res(**kw):
    i = deepcopy(E.PRESETS[P100])
    i.update(kw)
    return E.run_model(i)


def test_overhead_follows_each_years_revenue():
    r = _res()
    d = r["design"]
    oh = d["overhead_pct"]
    assert 0 < oh < 1
    revs = d["revenues"]
    # year 2 cash flow = revenue x (1 - overhead) - fixed opex (no refresh in year 2)
    assert d["cash_flows"][2] == pytest.approx(revs[1] * (1 - oh) - d["opex_fixed"], rel=1e-9)
    # year-1 opex shown in the app still includes year-1 overhead
    assert d["opex"] == pytest.approx(d["opex_fixed"] + d["revenue"] * oh, rel=1e-9)


def test_overhead_has_no_effect_when_prices_are_flat():
    a = _res(price_change=0.0)["design"]
    assert a["cash_flows"][1] == pytest.approx(a["cash_flows"][2], rel=1e-9)


def test_bridging_risks_only_with_bridging_power():
    r = _res()
    names = {x["Risk"] for x in MC.risk_rows(r)}
    assert not names & MC.BRIDGING_RISKS
    reg = {x["category"] for x in r["cx"]["risks"] if x["active"]}
    assert MC.BRIDGING_RISKS <= reg          # still shown in the risk register
    inc = dict(r["design"]["cost_lines"]["include"])
    r2 = _res(include={**inc, "onsite": True})
    assert MC.BRIDGING_RISKS <= {x["Risk"] for x in MC.risk_rows(r2)}
    assert MC.simulate(r2)["rfi_p50"] >= MC.simulate(r)["rfi_p50"]


@pytest.mark.parametrize("kw,msg", [({"it_mw": 0}, "above 0"), ({"it_mw": -5}, "above 0"),
                                    ({"size_by": "Racks", "racks": 0}, "at least 1"),
                                    ({"contingency": -0.1}, "contingency"), ({"utilization": 1.5}, "utilization"),
                                    ({"years": 0}, "Analysis period")])
def test_invalid_inputs_raise_plain_errors(kw, msg):
    with pytest.raises(ValueError, match=msg):
        _res(**kw)


def test_negative_actual_cost_is_ignored():
    df = pd.DataFrame([{"Work package": "A", "Budget ($)": 100.0, "Planned start (month)": 0.0,
                        "Planned finish (month)": 10.0, "% complete": 50.0, "Actual cost ($)": -40.0}])
    t = EV.compute(df, 5.0)["totals"]
    assert t["AC"] == 0.0 and t["CPI"] is None


def test_app_dsx_complete_inputs_every_tab():
    import os
    from streamlit.testing.v1 import AppTest
    import dsx_pod as DX
    app = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")
    at = AppTest.from_file(app, default_timeout=180).run()
    at.sidebar.selectbox(key="w_delivery").set_value(DX.DSX).run()
    at.checkbox(key="w_dsx_have_quote").check().run()        # quote fields are optional and hidden by default
    at.number_input(key="w_dsx_int").set_value(2_000_000.0).run()
    at.number_input(key="w_dsx_lead").set_value(40.0).run()
    assert not at.exception, [e.message for e in at.exception]
    assert any(m.label.startswith("First token") for m in at.metric)
    assert not any("almost there" in x.value for x in at.info)
