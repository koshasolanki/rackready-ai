"""NVIDIA DSX POD option: sizing, full cost/schedule/checks output, tags, and no change when it is off."""
from copy import deepcopy

import pytest

import dsx_pod as DX
import engine as E
import report as R

BASE = "100 MW AI campus"


def _run(**kw):
    i = deepcopy(E.PRESETS[BASE])
    i.update(delivery_method=DX.DSX, platform=DX.DEFAULT_PLATFORM, **kw)
    return E.run_model(i)


def _stick(**kw):
    i = deepcopy(E.PRESETS[BASE])
    i.update(**kw)
    return E.run_model(i)


def test_off_by_default_and_presets_unchanged():
    assert E.DEFAULT_INPUTS["delivery_method"] != DX.DSX
    for name, p in E.PRESETS.items():
        r = E.run_model(deepcopy(p))
        if r["mode"] == "greenfield":
            assert r["design"]["dsx"] == {"active": False}
        assert not any(k.startswith("dsx_") for k in R.all_tables(r))


def test_dsx_inputs_inert_when_off():
    a = _stick(platform=DX.DEFAULT_PLATFORM)
    b = _stick(platform=DX.DEFAULT_PLATFORM, dsx_pods=99, dsx_heat=DX.HEAT_TOWER, dsx_integration_per_pod=5e6,
               dsx_price_per_pod=1e9, dsx_lead_weeks=10, dsx_conversion=DX.CONV_SST)
    for k in ("capex", "capex_all", "it_hw", "npv", "racks", "it_mw"):
        assert a["design"][k] == b["design"][k], k
    assert a["cx"]["schedule"]["sc"] == b["cx"]["schedule"]["sc"]


def test_sizing_whole_pods():
    r = _run()
    z = r["design"]["dsx"]["sizing"]
    assert z["racks_per_pod"] == 7 and z["pods"] == 63          # 100 MW / (7 x 227 kW) rounded up
    assert r["design"]["racks"] == 441 and abs(r["design"]["it_mw"] - 63 * 7 * 0.227) < 1e-9
    assert z["gpus"] == 63 * 504
    r2 = _run(dsx_pods=10, dsx_mw_per_pod=2.0)
    assert r2["design"]["dsx"]["sizing"]["pods"] == 10 and abs(r2["design"]["it_mw"] - 20.0) < 1e-9


def test_full_output_like_other_platforms():
    r = _run()
    d = r["design"]
    for k in ("capex", "capex_all", "npv", "payback", "opex", "cost_lines", "schedule", "core_shell", "power_arch"):
        assert k in d
    assert d["cost_lines"]["rows"] and d["capex"] > 0
    assert any(p["track"] == "DSX POD" for p in r["cx"]["schedule"]["phases"])
    assert any(x["category"].startswith("POD") for x in r["cx"]["risks"])
    t = R.all_tables(r)
    for k in ("dsx_pod_summary", "dsx_pod_cost_buildup", "dsx_pod_clock", "dsx_pod_site_checks",
              "dsx_pod_facts_vs_estimates", "divisions", "opex", "returns_3yr_contract", "gantt"):
        assert k in t and len(t[k]) > 0, k
    md = R.markdown_report(r)
    assert "## NVIDIA DSX POD" in md and "Facts vs estimates" in md
    assert R.pdf_report(r)[:4] == b"%PDF"
    assert R.excel_bytes(r)[:2] == b"PK"


def test_cost_changes_land_in_divisions():
    r, s = _run(), _stick(platform=DX.DEFAULT_PLATFORM, it_mw=63 * 7 * 0.227)
    ch = {n: (c, a) for n, c, a in r["design"]["cost"]["changes"] if n.startswith("DSX POD")}
    assert len(ch) == 10
    moved = [a for n, (c, a) in ch.items() if a < 0]
    assert len(moved) == 5                                      # shell, row power, manifolds, rack-room air, cabling
    integ = ch["DSX POD: POD factory integration: the scope above, built in the factory"]
    assert integ[0] == "13" and abs(integ[1] + sum(moved)) < 1  # cost-neutral assumption: no double count, no free lunch
    rpc = ch["DSX POD: 800 VDC conversion, net of the backup batteries (UPS) and low-voltage gear it replaces"]
    assert rpc[0] == "26" and abs(rpc[1] - 300_000 * r["design"]["it_mw"]) < 1
    shell = ch["DSX POD: building shell not needed for the rack room"][1]
    assert shell < 0
    net = sum(a for _c, a in ch.values())
    reg = r["design"]["cost"]["region_factor"]
    assert abs((r["design"]["cost"]["facility"] - s["design"]["cost"]["facility"]) - net * reg) < 1.0


def test_tower_vs_dry():
    dry, tow = _run(), _run(dsx_heat=DX.HEAT_TOWER)
    assert tow["design"]["design"]["v"]["wue"] > 1.0 > dry["design"]["design"]["v"]["wue"]
    assert tow["design"]["cost"]["facility"] < dry["design"]["cost"]["facility"]
    # operating cost is now the published per-MW model (Epoch AI), which does not split water by cooling type


def test_sst_and_override_and_ac_feed():
    a = _run(dsx_conversion=DX.CONV_SST)
    assert DX.DC_NET[DX.CONV_SST] == 100_000             # rack storage comes inside each Vera Rubin rack
    b = _run(dc_cost_per_mw=123_000)
    row = [x for x in b["design"]["dsx"]["cost_rows"] if x["Division"] == "26" and not x.get("Moved")][0]
    assert row["Tag"] == "Input" and abs(row["Amount"] - 123_000 * b["design"]["it_mw"]) < 1
    c = _run(dsx_feed=DX.FEED_AC)
    assert not any("800 VDC conversion, net" in n for n, _c, _a in c["design"]["cost"]["changes"])
    assert a["design"]["power_arch"]["arch"] == E.DV.DC_HALL and a["design"]["power_arch"]["extra_cost"] is None


def test_it_line_integration_required_and_overrides():
    d = _run()["design"]["dsx"]                       # default: labelled assumptions, results right away
    assert d["it"]["assumed"] and d["it"]["complete"] and d["schedule"]["lead_assumed"]
    r = _run(dsx_assume_defaults=False)
    x = r["design"]["dsx"]
    assert x["status"] == "Incomplete" and not x["it"]["complete"]
    assert r["design"]["it_hw"] == 441 * E.PL.PLATFORMS[DX.DEFAULT_PLATFORM]["it_per_rack"]
    r2 = _run(dsx_integration_per_pod=2_000_000, dsx_lead_weeks=26)
    assert r2["design"]["it_hw"] == r["design"]["it_hw"]          # IT line is the racks; integration is facility scope
    q = {n: a for n, _c, a in r2["design"]["cost"]["changes"]}
    assert q["DSX POD: POD factory integration (your quote)"] == 63 * 2_000_000
    r3 = _run(dsx_price_per_pod=70_000_000)
    assert r3["design"]["it_hw"] == 63 * 70_000_000
    assert not any("factory integration" in n for n, _c, a in r3["design"]["cost"]["changes"] if a)


def test_pod_clock_waits_for_site():
    r = _run()
    S, base = r["design"]["dsx"]["schedule"], r["cx"]["schedule"]
    assert S["site_month"] >= base["energization"]
    assert abs(S["first_token_month"] - (S["site_month"] + 14 / 30.44)) < 1e-9
    late = _run(dsx_lead_weeks=400)["design"]["dsx"]["schedule"]
    assert late["start_month"] == late["arrival_month"] > late["site_month"]
    early = _run(dsx_lead_weeks=4)
    ck = {c["#"]: c for c in early["design"]["dsx"]["checks"]}
    assert ck[8]["Result"] == "Warn"
    assert any(x["category"] == "PODs idle on site" for x in early["cx"]["risks"])
    conv = _run(dsx_conv_lead_weeks=400)["design"]["dsx"]["schedule"]
    assert conv["site_month"] > r["cx"]["schedule"]["energization"]


def test_ten_checks_pass_fail_enter():
    r = _run()
    ck = r["design"]["dsx"]["checks"]
    assert [c["#"] for c in ck] == list(range(1, 11))
    assert {c["When"] for c in ck} <= {"Must be right now", "Can add later"}
    by = {c["#"]: c for c in ck}
    assert by[2]["Result"] == "Site requirement" and by[5]["Result"] == "Site requirement"
    r2 = _run(dsx_soil_kpa=10.0, dsx_design_drybulb_c=40.0, dsx_approach_k=8.0, dsx_yard_m2=1e6,
              dsx_crane_t=500, dsx_route_t=40)
    by = {c["#"]: c for c in r2["design"]["dsx"]["checks"]}
    assert by[2]["Result"] == "Fail" and by[5]["Result"] == "Fail" and by[4]["Result"] == "Pass"
    assert by[6]["Result"] == "Pass" and r2["design"]["dsx"]["status"] == "Fail"
    r3 = _run(dsx_soil_kpa=150.0, dsx_design_drybulb_c=35.0, dsx_approach_k=8.0)
    by = {c["#"]: c for c in r3["design"]["dsx"]["checks"]}
    assert by[2]["Result"] == "Pass" and by[5]["Result"] == "Pass"


def test_every_default_tagged():
    tags = {t for _a, _b, t, _d in DX.FACTS}
    assert tags <= {"Sourced", "Estimate", "Claim", "Input", "Assumption"}
    assert all(d for *_x, d in DX.FACTS)
    for row in _run()["design"]["dsx"]["cost_rows"]:
        assert row["Tag"] in {"Sourced", "Estimate", "Input", "Included in POD", "Assumption"} and row["Method"]


@pytest.mark.parametrize("kw", [dict(), dict(dsx_heat=DX.HEAT_TOWER, dsx_feed=DX.FEED_AC, size_by="Racks", racks=50)])
def test_no_company_names_in_dsx_outputs(kw):
    import re
    from tests.test_buildcx import NAMES, _strip_procurement
    r = _run(**kw)
    text = _strip_procurement(R.markdown_report(r)) + "\n".join(df.to_csv(index=False) for df in R.dsx_tables(r).values())
    assert NAMES.search(text) is None
    assert not re.search(r"\b20[2-3]\d-\d\d-\d\d\b", re.sub(r"Generated 20\d\d-\d\d-\d\d", "", text))


# Totals with DSX off, pinned after stacking on PR #2 (benchmark update: diesel $5.47, 13% size factor below 20 MW)
# Dec 2, 2026: default contingency 15% (was 8%: 2367916484.34 / 215066978.66)
# Dec 2, 2026: Vera Rubin NVL72 default in every preset (GB300/H200 were 2504234546.38 / 227536173.91)
# Dec 2: Vera Rubin facility rate on the sourced basis ($19.16M/MW; was 2806822469.4 and 279766935.66)
# Dec 2 sourcing pass: owner costs, utility upgrade allowance, critical spares Under research (were 2494487494.8 / 248117217.69)
# Dec 21, 2026: diesel updated $5.47 -> $5.02/gal (EIA $5.015/gal, week of Dec 14, 2026)
PINNED = {"100 MW AI campus": 2402224088.46, "10 MW edge AI hall": 238755930.33}


@pytest.mark.parametrize("name", list(PINNED))
def test_stick_built_totals_pinned(name):
    r = E.run_model(deepcopy(E.PRESETS[name]))
    assert round(r["design"]["capex"], 2) == PINNED[name]


def test_app_dsx_mode_renders():
    import os
    from streamlit.testing.v1 import AppTest
    app = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")
    at = AppTest.from_file(app, default_timeout=120).run()
    at.sidebar.selectbox(key="w_delivery").set_value(DX.DSX).run()
    assert not at.exception, [e.message for e in at.exception]
    assert at.sidebar.selectbox(key="w_platform").value == DX.DEFAULT_PLATFORM
    at.sidebar.selectbox(key="w_dsx_heat").set_value(DX.HEAT_TOWER).run()
    at.checkbox(key="w_dsx_have_quote").check().run()
    at.number_input(key="w_dsx_int").set_value(2_000_000.0).run()
    assert not at.exception, [e.message for e in at.exception]
    body = " ".join(m.value for m in at.markdown)
    for s in ("NVIDIA DSX POD", "Ten site checks", "What the POD includes", "POD clock", "facts vs estimates"):
        assert s in body, s


# ---- NVIDIA DSX POD reference wording (checked against NVIDIA pages, Dec 2026) ----
def _facts():
    return {a: (b, t, d) for a, b, t, d in DX.FACTS}


def test_cooling_wording_matches_nvidia_reference():
    f = _facts()
    assert DX.COOLANT_C == 45.0
    assert f["Coolant into the racks"][0].startswith("up to 45 C")           # a maximum, not "supply about 45"
    h = f["Heat rejection"]
    assert "dry coolers" in h[0].lower() and "hottest periods" in h[0] and "No share of the year" in h[2]
    assert "site equipment, not part of the POD" in h[2]
    # scope line unchanged: dry coolers are site equipment, nothing moved or counted twice
    row = next(x for x in DX.SCOPE if x[0].startswith("Facility water and heat rejection"))
    assert row == ("Facility water and heat rejection (dry coolers in the yard, not on the POD)", "Site provides", "Sourced")


def test_pod_facts_are_sourced_or_labelled():
    f = _facts()
    assert DX.RACKS_PER_POD == 7 and f["Racks per POD"][1] == "Sourced" and "1 Dec 2026" in f["Racks per POD"][2]
    assert f["POD mass"][1] == "Claim" and "Per announced reference" in f["POD mass"][2]
    assert f["First PODs"][0] == "announced for early 2027" and "not a fixed date" in f["First PODs"][2]
    assert "Q1" not in " ".join(str(x) for row in DX.FACTS for x in row)     # NVIDIA says "early 2027", not Q1


def test_reference_update_changes_no_cost_and_auto_text_matches():
    r = _run()
    assert r["design"]["racks"] == 441 and r["design"]["dsx"]["sizing"]["pods"] == 63
    import align
    d = align.derive({"delivery_method": DX.DSX})
    why = " ".join(str(x) for x in d["rows"])
    assert "take coolant up to 45 C" in why and "hottest periods" in why and "supplies 45 C" not in why
    assert "Dec 2026" in " ".join(d["locks"].values())


# ---- DSX POD scope review (Dec 2026): included vs site, no double count, stick-built untouched ----
import json
import os

import report as R


def test_stick_built_results_unchanged_by_dsx_scope_review():
    """Every preset x platform, stick-built: totals, every cost line, IT, racks, ready month and warning count match
    main before this change (13f4ea5)."""
    from tests.make_stick_baseline import snapshot
    path = os.path.join(os.path.dirname(__file__), "data", "stick_built_baseline_13f4ea5.json")
    base = json.load(open(path))
    now = snapshot()
    assert set(now) == set(base)
    for k in base:
        assert now[k] == base[k], k


def test_scope_table_covers_every_item_and_marks_unknowns():
    items = " | ".join(a.lower() for a, _b, _c in DX.SCOPE)
    for word in ("racks", "cabling", "network switches", "liquid loop", "coolant distribution units", "manifolds",
                 "power shelves", "power distribution", "busway", "800-volt", "energy storage", "battery", "controls",
                 "fire", "pads and foundations", "dry coolers", "hottest periods", "backup power"):
        assert word in items, word
    sc = {a: (b, c) for a, b, c in DX.SCOPE}
    assert sc["Fire detection and suppression inside the POD"][0] == "In development"
    assert "Per announced reference" in sc["Coolant distribution units"][1]
    assert sc["Facility water and heat rejection (dry coolers in the yard, not on the POD)"][0] == "Site provides"
    assert all(b in {"Included in POD", "Site provides", "In development", "Not needed", "Site option, not in the cost",
                  "Not in the build total"}
               for _a, b, _c in DX.SCOPE)


def test_no_double_count_scope_moved_once_and_site_keeps_its_items():
    r = _run()
    rows = r["design"]["dsx"]["cost_rows"]
    moved = [x for x in rows if x.get("Moved")]
    assert {x["Tag"] for x in moved} == {"Included in POD"}
    names = " ".join(x["Component"] for x in rows)
    for site_item in ("coolant distribution", "fire", "dry cooler"):           # never removed from the site
        assert not any(site_item in x["Component"] for x in moved), site_item
    integ = [x for x in rows if x["Component"].startswith("POD factory integration")][0]
    assert abs(integ["Amount"] + sum(x["Amount"] for x in moved)) < 1         # moved once, priced once
    assert "air handling for the rack room" in names
    # the manifolds carve follows only the manifold credit (the rack-room air credit is not a manifold)
    cl = {x["key"]: x["amount"] for x in r["design"]["cost_lines"]["rows"]}
    assert cl["racks"] > 0


def test_racks_are_never_described_as_part_air_cooled_in_a_pod():
    r = _run()
    assert r["design"]["platform"]["liquid"] == 1.0
    assert E.run_model(deepcopy(E.PRESETS[BASE]))["design"]["platform"]["liquid"] == 0.95   # stick-built untouched
    import align
    rows = align.derive({"delivery_method": DX.DSX})["rows"]
    cool = [x for x in rows if x["Item"] == "Cooling"][0]
    assert "100% liquid-cooled" in cool["Value"] and "%" not in cool["Value"].replace("100%", "")
    text = R.markdown_report(r)
    assert "95% of heat" not in text and "part air" not in text.lower()


def test_bridge_adds_up_total_and_per_megawatt():
    r = _run()
    b = R.dsx_bridge(r)
    assert b.attrs["check"] < 1.0 and b.attrs["check_per_mw"] < 0.01
    s = _stick(platform=DX.DEFAULT_PLATFORM)
    assert abs(b["Amount"].iloc[0] - s["design"]["capex"]) < 1e-6
    assert abs(b["Amount"].iloc[-1] - r["design"]["capex"]) < 1e-6
    assert abs(b["Amount"].iloc[-2]) < 0.001 * r["design"]["capex"]             # the unexplained rest stays tiny
    assert set(b["Type"].iloc[2:-2]) <= {"Removed (inside the POD)", "Added"}
    md = R.markdown_report(r)
    assert "From stick-built to DSX POD, step by step" in md


def test_eight_hundred_volt_and_ups_basis():
    f = {a: (b, t, d) for a, b, t, d in DX.FACTS}
    assert f["POD power input"][1] == "Sourced" and "standard input 800 VDC" in f["POD power input"][2]
    assert "Not provided for primary GPU compute loads" in f["Backup power (UPS) for the GPU racks"][2]
    assert f["Coolant distribution units"][1] == "Claim"


def test_app_and_pdf_agree_for_dsx():
    r = _run()
    dev = R.in_development(r)
    pdf = R.pdf_report(r)
    assert dev["cost"] is True                                               # no public POD price: both say so
    assert b"in development" in pdf.lower()


def test_twin_dsx_elements_follow_scope_table():
    import twin as TW
    sc = TW.scene(_run())
    text = " ".join(str(e) for e in sc["elements"])
    assert "100% liquid-cooled" in text and "liquid cooled to the chip" not in text
    assert "per announced reference" in text                                 # coolant units kept on site, labelled
    assert "800-volt DC input (NVIDIA)" in text
    assert "Dry coolers (closed loop, in the yard)" in text


def test_auto_note_never_shows_zero_pods_next_to_real_count():
    import align as A
    lines = A.changes({"dsx_pods": None, "pod_days": 30.0}, {"dsx_pods": 0, "pod_days": 14.0})
    assert "Number of PODs: worked out from the size" in lines
    assert "Delivery to running (days): 30 -> 14" in lines
    assert not any(l.endswith(": 0") for l in lines)


def test_plain_wording_drops_division_ranges_cleanly():
    from ui_common import plain
    assert plain("Structure, shell & fit-out (Div 02-14) is the largest") == "Structure, shell & fit-out is the largest"
    assert plain("Fire, security & controls (Div 21, 25, 28)") == "Fire, security & controls"
    assert "trade group-" not in plain("see Div 02-14")


def test_dsx_on_800v_never_counts_ups_for_the_gpu_racks():
    """NVIDIA DSX facilities design: UPS 'Not provided for primary GPU compute loads'. The 800 VDC conversion
    line already nets the UPS out, so a higher tier must not add UPS modules back, and the wording says so."""
    for tier in ("N+1", "2N"):
        r = _run(resilience=tier)
        assert DX.no_rack_ups(r["inputs"])
        assert not any("UPS modules" in a for a, _, _ in r["design"]["cost"]["changes"]), tier
        line = R.key_design_line(r)
        assert "UPS modules" not in line and "no UPS for the GPU racks" in line
    ac = _run(dsx_feed=DX.FEED_AC, resilience="2N")
    assert not DX.no_rack_ups(ac["inputs"])
    assert "UPS modules" in R.key_design_line(ac)
    s = _stick(platform=DX.DEFAULT_PLATFORM, resilience="2N")
    assert any("UPS modules" in a for a, _, _ in s["design"]["cost"]["changes"])
    assert "UPS modules" in R.key_design_line(s)


def test_narrative_payload_has_no_cost_figures_when_cost_is_in_development():
    import json
    r = _run()
    assert R.in_development(r)["cost"]
    pl = E.summary_for_llm(r)
    assert pl["total_capex_usd"].startswith("In development")
    assert pl["facility_usd_per_mw_it"].startswith("In development")
    assert all("usd" not in c for c in pl["cost_lines"])
    assert isinstance(pl["design_calculations"]["ups_modules"], str)
    txt = json.dumps(pl, default=str)
    assert f"{round(r['design']['cost_lines']['total'])}" not in txt
    import llm
    llm._fingerprint(pl)  # does not crash on the text value
    s = E.summary_for_llm(_stick(platform=DX.DEFAULT_PLATFORM))
    assert isinstance(s["total_capex_usd"], int) and isinstance(s["design_calculations"]["ups_modules"], int)
