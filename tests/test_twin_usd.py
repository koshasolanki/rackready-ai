"""OpenUSD export: the file builds, its counts match the engine and the 3D view, labels travel, and it is deterministic."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
pytest.importorskip("pxr", reason="usd-core not installed")
import dsx_pod as DX  # noqa: E402
import engine as E  # noqa: E402
import twin as TW  # noqa: E402
import twin_usd as TU  # noqa: E402
from pxr import Usd, Sdf, UsdGeom  # noqa: E402

CASES = [None, {"it_mw": 10.0}, {"platform": "GB300 NVL72"}, {"size_by": "Racks", "racks": 333},
         {"delivery_method": DX.DSX}, {"delivery_method": DX.DSX, "dsx_feed": DX.FEED_AC}]


def _open(text):
    st = Usd.Stage.Open(Sdf.Layer.CreateAnonymous(".usda"))
    st.GetRootLayer().ImportFromString(text)
    return st


@pytest.mark.parametrize("inp", CASES)
def test_builds_and_counts_match_engine_and_view(inp):
    res = E.run_model(inp)
    text = TU.build(res)
    assert text and text.startswith("#usda 1.0")
    st, sc = _open(text), TW.scene(res)
    assert UsdGeom.GetStageUpAxis(st) == "Z"
    got = TU.counts(text)
    assert set(got) == {e["key"] for e in sc["elements"]}
    for e in sc["elements"]:
        assert got[e["key"]]["boxes"] == e["count"] == got[e["key"]]["count"], e["key"]
    d = res["design"]
    v = d["design"]["v"]
    assert got["racks"]["boxes"] == d["racks"]
    assert got["gens"]["boxes"] == v["gens"]
    assert got["ups"]["boxes"] == v["ups_modules"] if "ups" in got else True
    if "cdus" in got:
        assert got["cdus"]["boxes"] == v["cdus"]
    if v.get("main_tx"):
        assert got["main_tx"]["boxes"] == v["main_tx"]
    if "pods" in got:
        assert got["pods"]["boxes"] == sc["counts"]["pods"]


def test_labels_travel_in_the_file():
    res = E.run_model(None)
    text = TU.build(res)
    st = _open(text)
    root = st.GetDefaultPrim()
    assert TW.SCHEMATIC in root.GetDisplayName() and root.GetCustomDataByKey("rackready:schematic") == TW.SCHEMATIC
    assert TW.SCHEMATIC in text
    got = TU.counts(text)
    assert got["plant"]["status"] == "In development" and "In development" in got["plant"]["label"]
    assert got["racks"]["status"] == "From the model"
    listed = list(root.GetCustomDataByKey("rackready:in_development"))
    assert any("Cooling plant" in s for s in listed)


def test_dsx_labels_in_development():
    text = TU.build(E.run_model({"delivery_method": DX.DSX}))
    got = TU.counts(text)
    assert got["conv"]["status"] == "In development"
    assert got["pods"]["status"] in ("From the model", "In development")


def test_deterministic():
    for inp in (None, {"delivery_method": DX.DSX}):
        assert TU.build(E.run_model(inp)) == TU.build(E.run_model(inp))


def test_no_boxes_outside_the_site():
    res = E.run_model(None)
    st = _open(TU.build(res))
    site = st.GetPrimAtPath("/Campus/site/b00000")
    tr, sc = site.GetAttribute("xformOp:translate").Get(), site.GetAttribute("xformOp:scale").Get()
    for p in st.Traverse():
        if p.GetTypeName() == "Cube" and p != site:
            t = p.GetAttribute("xformOp:translate").Get()
            assert abs(t[0] - tr[0]) <= sc[0] / 2 + 1 and abs(t[1] - tr[1]) <= sc[1] / 2 + 1


def test_download_button_in_the_app():
    from streamlit.testing.v1 import AppTest
    app = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")
    at = AppTest.from_file(app, default_timeout=120).run()
    assert not at.exception
    assert "twin_usd" in repr(at.main) and "Download 3D model (OpenUSD)" in repr(at.main)


def test_dsx_file_follows_the_scope_table():
    text = TU.build(E.run_model({"delivery_method": DX.DSX}))
    st, got = _open(text), TU.counts(text)
    scope = list(st.GetDefaultPrim().GetCustomDataByKey("rackready:dsx_scope"))
    assert len(scope) == len(DX.SCOPE) and all(s.count(" | ") >= 2 for s in scope)
    assert got["cdus"]["status"] == "Per announced reference"
    assert got["conv"]["status"] == "In development"
    assert "ups" not in got                       # NVIDIA DSX: no UPS for the GPU racks on 800 VDC
    assert "part air" not in text.lower() and "air-cooled" not in text.lower()
    assert "100% liquid-cooled" in text
    stick = TU.build(E.run_model(None))
    assert "rackready:dsx_scope" not in stick
