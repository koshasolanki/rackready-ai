"""OpenUSD export of the 3D campus view (same scene as twin.py, same counts, same labels).

Text OpenUSD (.usda), Z up, metres. Each equipment type is one group prim named after its key; every box in it is a
cube. The schematic and In development labels travel inside the file as prim names (the label text is in the
prim's display name) and as custom data, so they survive when the file is opened in another tool.
"""
from __future__ import annotations

import re

import guide as G
import twin as TW

try:                                    # usd-core is optional: the app still runs without it
    from pxr import Gf, Sdf, Usd, UsdGeom, Vt
    AVAILABLE = True
except Exception:                       # pragma: no cover - depends on the install
    AVAILABLE = False

FILE_NAME = "rackready-campus.usda"
DEV = "In development"


def _name(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_]", "_", s)
    return s if re.match(r"[A-Za-z_]", s) else "_" + s


ANNOUNCED = "Per announced reference"


def status(e: dict) -> str:
    """In development / Per announced reference / From the model, read from the element's label, basis and detail."""
    txt = " ".join((e["label"], e["basis"], e["hover"])).lower()
    if DEV.lower() in (e["label"] + " " + e["basis"]).lower():
        return DEV
    if ANNOUNCED.lower() in txt:
        return ANNOUNCED
    return "From the model"


def build(res: dict) -> str | None:
    """The scene as OpenUSD text, or None when there is nothing to draw or usd-core is missing."""
    if not AVAILABLE:
        return None
    sc = TW.scene(res)
    if not sc["active"]:
        return None
    stage = Usd.Stage.CreateInMemory("rackready-campus.usda")
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    root = UsdGeom.Xform.Define(stage, "/Campus")
    stage.SetDefaultPrim(root.GetPrim())
    stage.GetRootLayer().documentation = f"RackReady AI campus. {sc['label']}. {sc['note']} {G.LEGAL_NOTICE}"
    in_dev = [e["label"] for e in sc["elements"] if status(e) == DEV]
    rp = root.GetPrim()
    rp.SetDisplayName(f"Campus: {sc['label']}")
    rp.SetCustomDataByKey("rackready:schematic", sc["label"])
    rp.SetCustomDataByKey("rackready:note", sc["note"])
    rp.SetCustomDataByKey("rackready:platform", sc["platform"])
    rp.SetCustomDataByKey("rackready:method", str(sc["method"]))
    rp.SetCustomDataByKey("rackready:in_development", Vt.StringArray(in_dev))
    rp.SetCustomDataByKey("rackready:counts", {k: int(v) for k, v in sorted(sc["counts"].items()) if v is not None})
    if sc.get("dsx"):
        # the DSX POD scope table (what NVIDIA puts inside the POD vs what the site provides) travels with the file
        rp.SetCustomDataByKey("rackready:dsx_scope", Vt.StringArray(
            [f"{name} | {where} | {basis}" for name, where, basis in TW.DX.SCOPE]))
    for e in sc["elements"]:
        g = UsdGeom.Xform.Define(stage, f"/Campus/{_name(e['key'])}")
        gp = g.GetPrim()
        gp.SetDisplayName(e["label"])
        gp.SetCustomDataByKey("rackready:label", e["label"])
        gp.SetCustomDataByKey("rackready:count", int(e["count"]))
        gp.SetCustomDataByKey("rackready:basis", e["basis"])
        gp.SetCustomDataByKey("rackready:status", status(e))
        gp.SetCustomDataByKey("rackready:detail", re.sub(r"<[^>]+>", "", e["hover"]))
        hz, z0 = TW.H.get(e["key"], 2.0), TW.Z0.get(e["key"], 0.0)
        h = e["color"].lstrip("#")
        rgb = Gf.Vec3f(*[int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
        for n, (x, y, w, d) in enumerate(e["boxes"]):
            c = UsdGeom.Cube.Define(stage, f"/Campus/{_name(e['key'])}/b{n:05d}")
            c.GetSizeAttr().Set(1.0)
            c.AddTranslateOp().Set(Gf.Vec3d(round(x + w / 2, 4), round(y + d / 2, 4), round(z0 + hz / 2, 4)))
            c.AddScaleOp().Set(Gf.Vec3f(round(w, 4), round(d, 4), round(hz, 4)))
            c.GetDisplayColorAttr().Set(Vt.Vec3fArray([rgb]))
            if e["opacity"] < 1.0:
                c.GetDisplayOpacityAttr().Set(Vt.FloatArray([e["opacity"]]))
    return stage.GetRootLayer().ExportToString()


def counts(usda: str) -> dict:
    """Read the file back: boxes and the stated count per equipment group (for tests and checks)."""
    stage = Usd.Stage.Open(Sdf.Layer.CreateAnonymous(".usda"))
    stage.GetRootLayer().ImportFromString(usda)
    out = {}
    for p in stage.GetPrimAtPath("/Campus").GetChildren():
        out[p.GetName()] = {"boxes": len(p.GetChildren()), "count": p.GetCustomDataByKey("rackready:count"),
                            "status": p.GetCustomDataByKey("rackready:status"), "label": p.GetDisplayName()}
    return out
