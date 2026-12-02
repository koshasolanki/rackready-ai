"""Double-count audit: every total equals the sum of its parts exactly once, and totals agree across tabs."""
import pytest

import costlines as CL
import dsx_pod as DX
import engine as E
import platforms as PL
import report as R

PRESETS = list(E.PRESETS)


def _run(name=PRESETS[0], **kw):
    i = dict(E.PRESETS[name])
    i.update(kw)
    return E.run_model(i)


@pytest.mark.parametrize("name", PRESETS)
def test_cost_lines_sum_once(name):
    r = _run(name)
    cl = R.cost_lines(r)
    assert abs(sum(x["amount"] for x in cl["rows"] if x["included"]) - cl["total"]) < 1
    assert abs(sum(x["amount"] for x in cl["rows"]) - cl["total_all"]) < 1
    keys = [x["key"] for x in cl["rows"]]
    assert len(keys) == len(set(keys)) == len(CL.KEYS)          # each line appears once


def test_facility_carve_adds_back_exactly():
    r = _run()
    c, cl = r["design"]["cost"], r["design"]["cost_lines"]
    cv = cl["carve"]
    carved = sum(cv[k] for k in ("site", "fiber", "security", "commissioning", "design", "racks", "substation",
                                 "contingency", "core"))
    assert abs(carved - c["facility"]) < 1


def test_contingency_escalation_owner_applied_once():
    r = _run()
    d, c = r["design"], r["design"]["cost"]
    hard_before = c["base"] / PL.GC_AND_CONTINGENCY_DIVISOR
    emb = hard_before * PL.BASE_CONTINGENCY
    assert abs((emb + c["contingency_adj"]) - hard_before * c["contingency_pct"]) < 1   # 15% once, not 4% + 15%
    cl = d["cost_lines"]
    cont_line = next(x["amount"] for x in cl["rows"] if x["key"] == "contingency")
    esc = (c["facility"] + c["owner"]) * E._esc(r["inputs"], r["cx"]["schedule"]["mid_point_months"])
    assert abs(cont_line - (cl["carve"]["contingency"] + esc)) < 1
    assert abs(c["owner"] - c["facility"] * r["inputs"]["owner_pct"]) < 1


@pytest.mark.parametrize("ticked", [False, True])
def test_it_hardware_counted_once_in_the_return(ticked):
    inc = dict(CL.DEFAULT_INCLUDE)
    inc.update({"gpu": ticked, "fabric": ticked})
    r = _run(include=inc)
    d, cl = r["design"], r["design"]["cost_lines"]
    it = d["it_hw"] + PL.PLATFORMS[r["inputs"]["platform"]]["fabric_per_mw"] * d["it_mw"]
    assert abs(d["it_total"] - it) < 1                       # GPU + network once, ticked or not
    assert abs(d["total_invest"] - (cl["non_it_total"] + it)) < 1
    assert abs(d["cash_flows"][0] + d["total_invest"]) < 1


def test_energy_matches_pue_and_revenue_matches_utilization():
    r = _run()
    d, v = r["design"], r["design"]["design"]["v"]
    energy = sum(a for k, a in d["opex_items"].items() if "energy" in k.lower())
    assert abs(energy - v["fac_mwh"] * 1000 * d["power_cost"]) < 1        # IT + cooling + other = facility x PUE
    assert abs(v["fac_mwh"] - v["it_mwh"] * v["pue"]) < 1e-6
    assert abs(v["it_mwh"] - d["it_mw"] * r["inputs"]["utilization"] * 8760) < 1e-6
    assert abs(d["revenue"] - d["gpus"] * d["gpu_price"] * r["inputs"]["utilization"] * 8760) < 1


def test_no_gpu_revenue_without_gpu_cost():
    r = _run(include_it=False)
    d = r["design"]
    assert d["it_total"] == 0 and d["basis"] == "lease"
    assert abs(d["revenue"] - d["it_mw"] * 1000 * E.lease_rate(r["inputs"]["region"])[0] * 12) < 1
    assert not any("energy" in k.lower() for k in d["opex_items"])          # tenant pays the electricity


def test_rate_held_for_each_three_year_contract():
    flows, revs = E._revenue_flows(100, 10, 0, 0, 6, -0.10, 0.7, 5)
    assert revs[:3] == [10, 10, 10] and abs(revs[3] - 10 * 0.9 ** 3) < 1e-9


def test_dsx_pod_scope_not_double_counted():
    r = _run(delivery_method=DX.DSX)
    rows = r["design"]["dsx"]["cost_rows"]
    moved = sum(x["Amount"] for x in rows if x.get("Moved"))
    integ = sum(x["Amount"] for x in rows if x["Division"] == "13")
    assert moved < 0 and abs(integ + moved) < 1
    applied = {n: a for n, _d, a in r["design"]["cost"]["changes"] if n.startswith("DSX POD")}
    assert abs(sum(applied.values()) - sum(x["Amount"] for x in rows)) < 1     # no change was capped away
    assert r["design"]["it_hw"] == r["design"]["dsx"]["it"]["racks"]          # IT line = racks only


@pytest.mark.parametrize("name", PRESETS)
def test_totals_match_across_tabs(name):
    r = _run(name)
    h, cl = R.headline(r), R.cost_lines(r)
    p = E.summary_for_llm(r)
    assert abs(h["total"] - cl["total"]) < 1
    s = str(p)
    assert R.money(cl["total"]).replace("$", "") in s or round(cl["total"]) in _nums(p)


def _nums(o):
    out = set()
    if isinstance(o, dict):
        for v in o.values():
            out |= _nums(v)
    elif isinstance(o, (list, tuple)):
        for v in o:
            out |= _nums(v)
    elif isinstance(o, (int, float)):
        out.add(round(o))
    return out


def test_platforms_on_the_same_rate_basis():
    """Every shipping rack-scale platform's rate is per GPU package (72 per NVL72 rack) on a 3-year term."""
    vr, gb = PL.PLATFORMS["Vera Rubin NVL72"], PL.PLATFORMS["GB300 NVL72"]
    assert vr["gpus"] == gb["gpus"] == 72
    assert vr["gpu_hr"] == PL.VR_RATE and gb["gpu_hr"] == PL.RATE_3YR_MEDIAN["GB300 NVL72"]
    assert min(PL.VR_RATE_3YR.values()) <= vr["gpu_hr"] <= max(PL.VR_RATE_3YR.values())
    # network counted once: rack price excludes the scale-out network, which sits in the fabric line
    assert abs(vr["it_per_rack"] + vr["fabric_per_mw"] * vr["kw"] / 1000 - 9_050_000) < 1
    rows = []
    for k in ("GB300 NVL72", "Vera Rubin NVL72"):
        d = _run(platform=k)["design"]
        rows.append((k, d["revenue"] / d["it_mw"], d["it_total"] / d["it_mw"], d["payback"]))
        b = d["breakeven"]
        assert b["rate_life_payback"] and b["rate_3yr_payback"] > b["rate_life_payback"] > 0
        hi = _run(platform=k, gpu_price=b["rate_life_payback"] * 1.001)["design"]
        assert hi["payback"] is not None and hi["payback"] <= b["life_years"] + 1e-6


# ---------------------------------------------------------------- benchmark bridge (Dec 2, 2026)
def test_benchmark_bridge_adds_up_exactly():
    import report as R
    for name in ("100 MW AI campus", "10 MW edge AI hall"):
        r = E.run_model(E.PRESETS[name])
        b = R.benchmark_bridge(r)
        assert abs(sum(v for _a, v in b["bernstein"]) - b["total"]) < 1          # start + every step = our number
        cw = b["cw"]
        assert abs(cw[0][1] + cw[1][1] + cw[2][1] - cw[3][1]) < 1                 # benchmark + steps = same scope
        assert abs(cw[3][1] + cw[4][1] - b["total"]) < 1
        assert abs(b["total"] - R.headline(r)["per_mw"]) < 1                     # the headline cost per MW


def test_benchmark_units():
    import report as R
    assert R.BENCH_BERNSTEIN_PER_GW / (1000 * R.BENCH_BERNSTEIN_RACK_SHARE) == pytest.approx(19.23e6, rel=1e-3)
    assert R.benchmark_bridge(E.run_model(E.PRESETS["Existing-hall fit-out (200 racks, 15 kW -> Vera Rubin)"])) is None


def test_vera_rubin_facility_rate_is_the_sourced_basis():
    import platforms as PL
    assert PL.PLATFORMS["Vera Rubin NVL72"]["rate"] == PL.VR_FACILITY_RATE == PL.PLATFORMS["GB300 NVL72"]["rate"]
