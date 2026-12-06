"""3D campus view: every count drawn matches the engine; sizes come from the model; nothing invented."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import delivery as DV  # noqa: E402
import dsx_pod as DX  # noqa: E402
import engine as E  # noqa: E402
import twin as TW  # noqa: E402

CASES = [None, {"it_mw": 10.0}, {"it_mw": 1000.0}, {"platform": "GB300 NVL72"}, {"resilience": "2N"},
         {"size_by": "Racks", "racks": 333}, {"platform": "H100 HGX", "it_mw": 20.0}]


def _el(sc, key):
    return next((e for e in sc["elements"] if e["key"] == key), None)


@pytest.mark.parametrize("inp", CASES)
def test_counts_match_engine(inp):
    res = E.run_model(inp)
    v, sc = res["design"]["design"]["v"], TW.scene(res)
    assert sc["active"]
    for e in sc["elements"]:
        assert len(e["boxes"]) == e["count"], e["key"]            # one glyph drawn per counted item
    assert _el(sc, "racks")["count"] == res["design"]["racks"]
    assert sc["counts"]["rows"] == math.ceil(res["design"]["racks"] / 10)
    assert _el(sc, "gens")["count"] == v["gens"]
    assert _el(sc, "ups")["count"] == v["ups_modules"]
    assert _el(sc, "subs")["count"] == v["unit_subs_it"] + v["unit_subs_mech"]
    if v.get("cdus"):
        assert _el(sc, "cdus")["count"] == v["cdus"]
        assert "Dry coolers" in _el(sc, "coolers")["label"]
    else:
        assert _el(sc, "cdus") is None and "Cooling towers" in _el(sc, "coolers")["label"]
    if v.get("main_tx"):
        assert _el(sc, "main_tx")["count"] == v["main_tx"] == _el(sc, "swgr")["count"]
    else:
        assert _el(sc, "main_tx") is None


def test_default_preset_is_441_vera_rubin_racks():
    sc = TW.scene(E.run_model(E.PRESETS[E.DEFAULT_PRESET]))
    assert sc["platform"] == "Vera Rubin NVL72" and not sc["dsx"]
    assert sc["counts"]["racks"] == 441 and sc["counts"]["rows"] == 45
    assert sc["label"] == "Schematic layout, not to scale"


@pytest.mark.parametrize("inp", [None, {"it_mw": 1000.0}])
def test_areas_follow_the_model(inp):
    res = E.run_model(inp)
    v, sc = res["design"]["design"]["v"], TW.scene(res)
    p = res["design"]["design"]["params"]
    area = lambda k: sum(b[2] * b[3] for b in _el(sc, k)["boxes"])  # noqa: E731
    assert area("building") == pytest.approx(v["gross_sf"] * TW.M2_PER_SF, rel=1e-6)
    assert area("hall") == pytest.approx(v["white_sf"] * TW.M2_PER_SF, rel=1e-6)
    assert area("yard_g") == pytest.approx(v["gens"] * p["yard_sf_per_gen"] * TW.M2_PER_SF, rel=1e-6)
    assert area("yard_h") == pytest.approx(v["reject_kw"] / 1000 * p["yard_sf_per_mw_reject"] * TW.M2_PER_SF,
                                           rel=1e-6)
    assert area("site") >= v["land_acres"] * TW.M2_PER_ACRE * (1 - 1e-6)
    # rack glyphs are the published rack footprint, never stretched
    pl = res["design"]["platform"]
    assert all(b[2] == pl["rack_w_m"] and b[3] == pl["rack_d_m"] for b in _el(sc, "racks")["boxes"])
    # racks sit inside the data hall
    hx, hy, hw, hd = _el(sc, "hall")["boxes"][0]
    assert all(hx - 1e-6 <= b[0] and b[0] + b[2] <= hx + hw + 1e-6 and hy - 1e-6 <= b[1]
               and b[1] + b[3] <= hy + hd + 1e-6 for b in _el(sc, "racks")["boxes"])


@pytest.mark.parametrize("extra", [{}, {"it_mw": 10.0}, {"dsx_feed": DX.FEED_AC}, {"dsx_heat": DX.HEAT_TOWER}])
def test_dsx_pod_layout(extra):
    res = E.run_model({"delivery_method": DX.DSX, **extra})
    x, v, sc = res["design"]["dsx"], res["design"]["design"]["v"], TW.scene(res)
    assert sc["dsx"]
    n, rpp = x["sizing"]["pods"], x["sizing"]["racks_per_pod"]
    assert rpp == DX.RACKS_PER_POD == 7
    assert _el(sc, "pods")["count"] == _el(sc, "pads")["count"] == n
    assert _el(sc, "racks")["count"] == n * rpp == x["sizing"]["racks"]
    assert _el(sc, "hall") is None                                   # the POD replaces the data hall
    # building drawn without the white space (the POD replaces that shell, as in the DSX cost build-up)
    b = _el(sc, "building")["boxes"][0]
    assert b[2] * b[3] == pytest.approx((v["gross_sf"] - v["white_sf"]) * TW.M2_PER_SF, rel=1e-6)
    # every POD holds exactly seven racks, inside its footprint
    pods = _el(sc, "pods")["boxes"]
    racks = _el(sc, "racks")["boxes"]
    for k, (px, py, L, W) in enumerate(pods):
        mine = racks[k * rpp:(k + 1) * rpp]
        assert len(mine) == rpp
        assert all(px <= r[0] and r[0] + r[2] <= px + L and py <= r[1] and r[1] + r[3] <= py + W for r in mine)
    assert pods[0][2:] == (DX.POD_L_M, DX.POD_W_M)
    # 800 VDC feed: conversion replaces the battery backup modules (as the DSX cost credit does); AC feed keeps them
    if extra.get("dsx_feed") == DX.FEED_AC:
        assert _el(sc, "ups")["count"] == v["ups_modules"] and _el(sc, "conv") is None
    else:
        assert _el(sc, "ups") is None and "in development" in _el(sc, "conv")["label"].lower()
    # heat rejection stays in the yard (site equipment), never on the POD
    hy = _el(sc, "yard_h")["boxes"][0]
    assert all(p[1] >= hy[1] + hy[3] for p in pods)
    if extra.get("dsx_heat") == DX.HEAT_TOWER:
        assert "Cooling towers" in _el(sc, "coolers")["label"]


def test_unknowns_are_marked_in_development():
    for inp in (None, {"delivery_method": DX.DSX}):
        sc = TW.scene(E.run_model(inp))
        for k in ("plant", "coolers"):
            assert _el(sc, k)["basis"] == "In development"
        assert "in development" in _el(sc, "coolers")["hover"].lower()


def test_generic_pods_note():
    sc = TW.scene(E.run_model({"delivery_method": DV.PODS}))
    assert "In development" in sc["pods_note"] and not sc["dsx"]


def test_plain_words_and_figures_build():
    for inp in (None, {"delivery_method": DX.DSX}, {"it_mw": 1000.0}):
        campus, zoom, sc = TW.figures(E.run_model(inp))
        text = " ".join([t.name or "" for t in campus.data] + [t.hovertemplate or "" for t in campus.data])
        for word in ("CDU", "UPS", "MV/LV", " HV", "P50", "P80", "D2C"):
            assert word not in text, word
        assert len(zoom.data) >= 2
        for row in TW.table(sc):
            assert row["Size and count come from"]


def test_deterministic():
    a, b = TW.scene(E.run_model(None)), TW.scene(E.run_model(None))
    assert a == b
