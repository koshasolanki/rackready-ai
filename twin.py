"""
RackReady AI - 3D campus view (digital twin, phase 1).

Draws the campus from the deterministic engine's own outputs for the current inputs. Nothing here sizes or
prices anything: every count comes from the design calculations (racks, rows, transformers, switchgear,
generators, battery backup modules, coolant distribution units) or the DSX POD sizing (PODs x 7 racks), and
every area comes from the same numbers the land calculation uses:

  - building footprint      = gross building area (single storey)            design step gross_sf
  - data hall (white space)  = racks x white space per rack                   design step white_sf
  - generator yard          = generators x yard allowance per generator      design.py yard_sf_per_gen
  - electrical yard          = utility MVA x yard allowance per MVA            design.py yard_sf_per_mva
  - heat-rejection yard      = MW of heat x yard allowance per MW              design.py yard_sf_per_mw_reject
  - site                    = land area                                      design step land_acres
  - rack footprint          = platform width x depth                         platforms.py rack_w_m, rack_d_m
  - DSX POD footprint       = ISO 40 ft container (estimate, not published)   dsx_pod.POD_L_M, POD_W_M

Positions, spacing between items, equipment glyph sizes and all heights are schematic: the view is labelled
"Schematic layout, not to scale" and the elements without a modeled count or footprint say "In development".
Pure functions: scene(res) returns plain data (tested); figures(res) turns it into Plotly figures.
"""
from __future__ import annotations

import math

import delivery as DV
import design as DS
import dsx_pod as DX
import engine as E

M2_PER_SF = 0.09290304
M2_PER_ACRE = 4046.8564224
GAP_M = 15.0                     # schematic: clearance drawn between building and yards
SCHEMATIC = "Schematic layout, not to scale"
NOTE = ("Drawn from this estimate's own numbers. Counts match the design calculations; areas follow the model's "
        "building, data hall, yard and land figures. Positions, spacing and heights are illustrative.")

# Colours (dark theme): one hue per system so the legend reads at a glance
C = {"site": "#3A3F47", "building": "#8A8F98", "hall": "#4C6A92", "rack": "#76B900", "cdu": "#3BA7E0",
     "subs": "#C99A3B", "ups": "#E57A44", "plant": "#5FB3B3", "main_tx": "#F2A900", "swgr": "#D9C27A",
     "gens": "#C9545D", "yard_e": "#6B5B2E", "yard_g": "#5A3A3D", "yard_h": "#2E5A6B", "cooler": "#7FD1E8",
     "pod": "#B8C4D6", "pad": "#55595F", "conv": "#B07CC6"}


def _v(res):
    return res["design"]["design"]["v"]


def _grid(n, x0, y0, w, d, fill=0.7, cell_aspect=None):
    """n equal glyphs in a grid filling the rectangle (x0, y0, w, d); glyph = fill share of each cell."""
    if n <= 0 or w <= 0 or d <= 0:
        return []
    cols = max(1, round(math.sqrt(n * w / d)))
    rows = math.ceil(n / cols)
    cw, cd = w / cols, d / rows
    gw, gd = cw * fill, cd * fill
    out = []
    for k in range(n):
        i, j = k % cols, k // cols
        out.append((x0 + i * cw + (cw - gw) / 2, y0 + j * cd + (cd - gd) / 2, gw, gd))
    return out


def _el(key, label, count, boxes, color, hover, basis, opacity=1.0, flat=False):
    return {"key": key, "label": label, "count": count, "boxes": boxes, "color": color, "hover": hover,
            "basis": basis, "opacity": opacity, "flat": flat}


def _hall_layout(racks, per_row, rack_w, rack_d, aisle, area, max_depth):
    """Rows of `per_row` racks; columns of rows so the hall (area = model white space) fits the building depth.
    Rack footprints are true size; spacing between rows stretches so the hall area equals the model's."""
    n_rows = math.ceil(racks / per_row)
    row_len, pitch = per_row * rack_w, rack_d + aisle
    best = None
    for c in range(1, n_rows + 1):
        r = math.ceil(n_rows / c)
        w0, d0 = c * row_len, r * pitch
        s = max(1.0, math.sqrt(area / (w0 * d0)))
        w, d = w0 * s, d0 * s
        best = (c, r, s, w, d)
        if d <= max_depth:
            break
    c, r, s, w, d = best
    boxes, row_of = [], []
    col_w, row_p = w / c, d / r
    for k in range(racks):
        row, pos = divmod(k, per_row)
        col, rr = divmod(row, r)
        x = col * col_w + (col_w - row_len) / 2 + pos * rack_w
        y = rr * row_p + (row_p - rack_d) / 2
        boxes.append((x, y, rack_w, rack_d))
        row_of.append(row)
    return {"rows": n_rows, "w": w, "d": d, "boxes": boxes, "cols": c}


def scene(res: dict) -> dict:
    """Plain-data scene: elements with counts and footprints (metres), plus the close-up of the racks."""
    if res.get("mode") != "greenfield":
        return {"active": False, "why": "The 3D campus view is for a new (greenfield) campus."}
    d = res["design"]
    v, p = _v(res), d["platform"]
    P = {**DS.DEFAULTS, **(d["design"].get("params") or {})}
    x = d.get("dsx") or {}
    dsx = bool(x.get("active"))
    method = res["inputs"].get("delivery_method") or DV.STICK
    is_liquid = bool(v.get("cdus"))
    racks = int(x["sizing"]["racks"]) if dsx else int(d["racks"])
    per_row = int(P["racks_per_row"])
    rack_w, rack_d = float(p["rack_w_m"]), float(p["rack_d_m"])
    gross = float(v["gross_sf"]) * M2_PER_SF
    white = float(v["white_sf"]) * M2_PER_SF
    els, close = [], []

    # ---------------------------------------------------------------- building
    bldg = gross - white if dsx else gross       # the DSX POD replaces the white-space shell (dsx_pod.cost_changes)
    Wb = math.sqrt(bldg * 1.6)
    Db = bldg / Wb
    els.append(_el("building", "Building (power rooms, cooling plant, offices)" if dsx else
                   "Building (data hall plus power, cooling and support space)", 1, [(0, 0, Wb, Db)], C["building"],
                   f"{bldg / M2_PER_SF:,.0f} sq ft single storey" + (" (data hall moved into the PODs)" if dsx else ""),
                   "Model: gross building area" + (" less the data hall" if dsx else ""), opacity=0.07))

    # ---------------------------------------------------------------- racks: data hall or DSX POD field
    if not dsx:
        hall = _hall_layout(racks, per_row, rack_w, rack_d, float(P["aisle_m"]), white, Db)
        hx, hy = 0.0, (Db - hall["d"]) / 2 if hall["d"] < Db else 0.0
        els.append(_el("hall", "Data hall (white space)", 1, [(hx, hy, hall["w"], hall["d"])], C["hall"],
                       f"{v['white_sf']:,.0f} sq ft for {racks:,} racks; split into separate halls is in development",
                       "Model: white space per rack", opacity=0.35, flat=True))
        rack_boxes = [(hx + bx, hy + by, w, dd) for bx, by, w, dd in hall["boxes"]]
        rows = hall["rows"]
        els.append(_el("racks", f"{p['name']} racks", racks, rack_boxes, C["rack"],
                       f"{racks:,} racks in {rows:,} rows of up to {per_row}; {d['kw']:,.0f} kW each, "
                       f"liquid cooled to the chip" if is_liquid else f"{racks:,} racks in {rows:,} rows",
                       "Model count; rack footprint from the platform table"))
        if is_liquid:
            n = int(v["cdus"])
            strip = (hx + hall["w"] + 2, hy, 3, hall["d"])
            els.append(_el("cdus", "Coolant distribution units", n, _grid(n, *strip, fill=0.6), C["cdu"],
                           f"{n:,} units, {p['cdu_mw']:.1f} MW each, beside the racks (size drawn is illustrative)",
                           "Model count; placement schematic"))
        close = {"title": f"Inside the data hall: {racks:,} racks in {rows:,} rows",
                 "racks": rack_boxes, "frame": (hx, hy, hall["w"], hall["d"]), "rows": rows}
        field_x1 = 0.0
    else:
        n, rpp = int(x["sizing"]["pods"]), int(x["sizing"]["racks_per_pod"])
        L, W, ov = DX.POD_L_M, DX.POD_W_M, DX.PAD_OVERHANG_M
        gx, gy = 4.0, 8.0                        # schematic spacing between PODs (not published)
        cols = max(1, round(math.sqrt(n * (W + gx) / (L + gy) * 1.6)))
        rows_p = math.ceil(n / cols)
        fw, fd = cols * (L + gx), rows_p * (W + gy)
        fx0, fy0 = -GAP_M - fw, (Db - fd) / 2
        pods, pads, prack = [], [], []
        for k in range(n):
            i, j = k % cols, k // cols
            px, py = fx0 + i * (L + gx), fy0 + j * (W + gy)
            pads.append((px - ov, py - ov, L + 2 * ov, W + 2 * ov))
            pods.append((px, py, L, W))
            span = rpp * rack_w
            for r in range(rpp):
                prack.append((px + (L - span) / 2 + r * rack_w, py + (W - rack_d) / 2, rack_w, rack_d))
        els.append(_el("pads", "POD pads", n, pads, C["pad"], f"{n:,} concrete pads, one per POD",
                       "Estimate: footprint plus overhang", flat=True))
        els.append(_el("pods", "NVIDIA DSX PODs (factory-built)", n, pods, C["pod"],
                       f"{n:,} PODs x {rpp} racks; footprint drawn as a 40 ft shipping container (not published)",
                       "Model count; footprint estimate", opacity=0.25))
        els.append(_el("racks", f"{p['name']} racks inside the PODs", n * rpp, prack, C["rack"],
                       f"{n * rpp:,} racks ({n:,} PODs x {rpp}); {d['kw']:,.0f} kW each, 100% liquid-cooled, piped at the factory",
                       "Model count; rack footprint from the platform table"))
        nc = int(v.get("cdus") or 0)
        if nc:
            els.append(_el("cdus", "Coolant distribution units (site equipment)", nc,
                           _grid(nc, fx0, fy0 - 10, fw, 5, fill=0.6), C["cdu"],
                           f"{nc:,} units, {p['cdu_mw']:.1f} MW each; kept as site equipment per announced reference (NVIDIA does not "
                           "say whether the POD carries them)",
                           "Model count; placement schematic"))
        close = {"title": f"DSX POD field: {n:,} PODs x {rpp} racks = {n * rpp:,} racks",
                 "racks": prack, "pods": pods, "pads": pads, "frame": (fx0 - ov, fy0 - ov, fw, fd)}
        field_x1 = fx0 - ov

    # ---------------------------------------------------------------- inside the building: power and cooling rooms
    sx0 = (els[1]["boxes"][0][2] + 8) if not dsx else 4.0     # support space starts east of the hall (+ CDU strip)
    sw = max(Wb - sx0 - 4, 10.0)
    third = (Db - 16) / 3
    n_sub = int(v.get("unit_subs_it", 0)) + int(v.get("unit_subs_mech", 0))
    els.append(_el("subs", "Medium-to-low voltage transformers", n_sub, _grid(n_sub, sx0, 4, sw, third, 0.55),
                   C["subs"], f"{n_sub:,} units, {P['unit_sub_kva']:,} kVA each "
                   f"({int(v.get('unit_subs_it', 0))} for the racks, {int(v.get('unit_subs_mech', 0))} for cooling and "
                   "the building)", "Model count; size and placement schematic"))
    feed_dc = dsx and (res["inputs"].get("dsx_feed") or DX.FEED_DC) == DX.FEED_DC
    if not feed_dc:
        nu = int(v["ups_modules"])
        els.append(_el("ups", "Battery backup modules", nu, _grid(nu, sx0, 8 + third, sw, third, 0.55), C["ups"],
                       f"{nu:,} modules, {P['ups_module_mw']:,.0f} MW each, {v['battery_kwh']:,.0f} kWh of batteries",
                       "Model count; size and placement schematic"))
    plant_note = ("Extra mechanical cooling for the hottest periods, only where the local climate needs it, plus "
                  "cooling for the power rooms and offices (the racks are 100% liquid-cooled inside the PODs); count "
                  "and size are in development") if dsx else (
                  f"Chillers for the {v['air_kw'] / 3.517:,.0f} tons of heat left in the air; chiller count and size "
                  "are in development") if is_liquid else (
                  f"Chillers for {v['cool_tons']:,.0f} tons of cooling; chiller count and size are in development")
    els.append(_el("plant", "Cooling plant (In development)", 1, [(sx0, 12 + 2 * third, sw, third)], C["plant"],
                   plant_note, "In development", opacity=0.6))

    # ---------------------------------------------------------------- yards east of the building
    ex = Wb + GAP_M
    onsite = bool(v.get("main_tx"))
    a_e = (v["service_mva"] * P["yard_sf_per_mva"] if onsite else 0) * M2_PER_SF
    a_g = v["gens"] * P["yard_sf_per_gen"] * M2_PER_SF
    a_h = v["reject_kw"] / 1000 * P["yard_sf_per_mw_reject"] * M2_PER_SF
    if onsite:
        we = a_e / Db
        els.append(_el("yard_e", "Electrical yard (substation)", 1, [(ex, 0, we, Db)], C["yard_e"],
                       f"{a_e / M2_PER_SF:,.0f} sq ft for a {v['service_mva']:,.0f} MVA utility service",
                       "Model: yard allowance per MVA", opacity=0.5, flat=True))
        nt = int(v["main_tx"])
        top = _grid(nt, ex, Db * 0.55, we, Db * 0.4, 0.5)
        bot = _grid(nt, ex, Db * 0.1, we, Db * 0.3, 0.5)
        els.append(_el("main_tx", "Main transformers (high to medium voltage)", nt, top, C["main_tx"],
                       f"{nt} units, {P['main_tx_mva']:,.0f} MVA each, spares included; "
                       f"about {E.TRANSFORMER_WEEKS} weeks to get (planning midpoint)",
                       "Model count; size and placement schematic"))
        els.append(_el("swgr", "Medium-voltage switchgear", nt, bot, C["swgr"],
                       f"{nt} lineups, one per main transformer, {v['mv_bus_a']:,.0f} A bus",
                       "Model count; size and placement schematic"))
        if feed_dc:
            conv = res["inputs"].get("dsx_conversion") or DX.CONV_RPC
            els.append(_el("conv", "800-volt DC conversion (footprint in development)", 1,
                           [(ex + we * 0.1, Db * 0.42, we * 0.8, Db * 0.1)], C["conv"],
                           f"{conv}; the PODs take 800-volt DC input (NVIDIA); replaces the battery backup modules; no public "
                           "footprint yet",
                           "In development", opacity=0.8))
        ex += we + GAP_M
    elif feed_dc:
        els.append(_el("conv", "800-volt DC conversion (footprint in development)", 1, [(ex, Db * 0.4, 20, Db * 0.2)],
                       C["conv"], "The PODs take 800-volt DC input (NVIDIA); replaces the battery backup modules; no public footprint yet",
                       "In development", opacity=0.8))
        ex += 20 + GAP_M
    wg = a_g / Db
    els.append(_el("yard_g", "Generator yard", 1, [(ex, 0, wg, Db)], C["yard_g"],
                   f"{a_g / M2_PER_SF:,.0f} sq ft; {v['fuel_gal']:,.0f} gallons of fuel for "
                   f"{res['inputs'].get('fuel_hours', 48):.0f} hours", "Model: yard allowance per generator",
                   opacity=0.5, flat=True))
    ng = int(v["gens"])
    els.append(_el("gens", "Standby generators", ng, _grid(ng, ex, 0, wg, Db, 0.6), C["gens"],
                   f"{ng:,} generators, {P['gen_mw']:,.0f} MW each ({int(v.get('gens_run', ng))} running plus spares)",
                   "Model count; size and placement schematic"))
    tower = (dsx and DX.heat(res["inputs"]) == DX.HEAT_TOWER) or not is_liquid
    hname = "Cooling towers (open loop, uses water)" if tower else "Dry coolers (closed loop, in the yard)"
    hy0 = -GAP_M - a_h / Wb
    els.append(_el("yard_h", f"Heat-rejection yard: {hname.split(' (')[0].lower()}", 1, [(0, hy0, Wb, a_h / Wb)],
                   C["yard_h"], f"{a_h / M2_PER_SF:,.0f} sq ft for {v['reject_kw'] / 1000:,.1f} MW of heat on the "
                   "hottest day", "Model: yard allowance per MW of heat", opacity=0.5, flat=True))
    els.append(_el("coolers", hname, 1, [(2, hy0 + 2, Wb - 4, a_h / Wb - 4)], C["cooler"],
                   "Number of units is in development (no modeled count)" +
                   ("" if tower else "; warm-water loop, extra mechanical cooling only where the climate needs it in the "
                                       "hottest periods"),
                   "In development", opacity=0.55))

    # ---------------------------------------------------------------- site boundary (model land area)
    xs = [b[0] for e in els for b in e["boxes"]] + [b[0] + b[2] for e in els for b in e["boxes"]]
    ys = [b[1] for e in els for b in e["boxes"]] + [b[1] + b[3] for e in els for b in e["boxes"]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    site = float(v["land_acres"]) * M2_PER_ACRE
    w, h = x1 - x0 + 20, y1 - y0 + 20
    k = max(1.0, math.sqrt(site / (w * h)))
    W2, H2 = w * k, h * k
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    els.insert(0, _el("site", "Site boundary", 1, [(cx - W2 / 2, cy - H2 / 2, W2, H2)], C["site"],
                      f"{v['land_acres']:,.1f} acres including roads, setbacks and stormwater",
                      "Model: land area", opacity=0.6, flat=True))

    counts = {e["key"]: e["count"] for e in els}
    counts["rows"] = close.get("rows")
    return {"active": True, "dsx": dsx, "method": method, "platform": p["name"], "elements": els,
            "close": close, "counts": counts, "building_sf": bldg / M2_PER_SF, "label": SCHEMATIC, "note": NOTE,
            "phases_note": (f"Built in phases; drawn as the finished campus." if v["it_kw"] / 1000 > 250 else ""),
            "pods_note": ("Factory-integrated pods have no set size here, so the racks are drawn in a hall "
                          "(In development)." if method == DV.PODS else "")}


# ------------------------------------------------------------------ Plotly
H = {"site": 0.05, "hall": 0.1, "pads": 0.3, "yard_e": 0.08, "yard_g": 0.08, "yard_h": 0.08, "building": 9.0,
     "racks": 2.3, "pods": 2.9, "cdus": 2.0, "subs": 2.5, "ups": 2.0, "plant": 5.0, "main_tx": 5.0, "swgr": 3.0,
     "gens": 3.5, "coolers": 2.5, "conv": 3.0}                                   # illustrative heights (metres)
Z0 = {"racks": 0.1, "cdus": 0.1, "pods": 0.3}


def _mesh(boxes, z0, hz):
    xs, ys, zs, I, J, K = [], [], [], [], [], []
    faces = [(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5),
             (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    for n, (x, y, w, d) in enumerate(boxes):
        b = 8 * n
        for zz in (z0, z0 + hz):
            xs += [x, x + w, x + w, x]
            ys += [y, y, y + d, y + d]
            zs += [zz] * 4
        for f in faces:
            I.append(b + f[0]); J.append(b + f[1]); K.append(b + f[2])
    return xs, ys, zs, I, J, K


def _traces(els, go, plain):
    out = []
    for e in els:
        if not e["boxes"]:
            continue
        xs, ys, zs, I, J, K = _mesh(e["boxes"], Z0.get(e["key"], 0.0), H.get(e["key"], 2.0))
        name = plain(f"{e['label']} ({e['count']:,})" if e["count"] > 1 else e["label"])
        hover = plain(f"<b>{e['label']}</b><br>{e['hover']}<br><i>{e['basis']}</i>")
        out.append(go.Mesh3d(x=xs, y=ys, z=zs, i=I, j=J, k=K, color=e["color"], opacity=e["opacity"],
                             flatshading=True, name=name, showlegend=not e["flat"] and e["key"] != "building", hovertemplate=hover + "<extra></extra>",
                             lighting=dict(ambient=0.6, diffuse=0.8, specular=0.1)))
    return out


def _layout(fig, height, eye, aspect):
    ax = dict(visible=False, showbackground=False)
    fig.update_layout(template="plotly_dark", height=height, paper_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=0, r=0, t=0, b=70), hoverlabel=dict(align="left"),
                      legend=dict(orientation="h", x=0.0, y=0.0, yanchor="top", bgcolor="rgba(0,0,0,0)", font=dict(size=12),
                                  itemclick="toggle"),
                      scene=dict(xaxis=ax, yaxis=ax, zaxis=ax, aspectmode="manual", aspectratio=aspect,
                                 camera=dict(eye=eye, up=dict(x=0, y=0, z=1), center=dict(x=0, y=0, z=-0.12))))
    return fig


def figures(res: dict):
    """(campus figure, close-up figure, scene) for the current inputs."""
    import plotly.graph_objects as go   # noqa: PLC0415
    from ui_common import plain         # noqa: PLC0415
    sc = scene(res)
    if not sc["active"]:
        return None, None, sc
    els = sc["elements"]
    campus = go.Figure(_traces(els, go, plain))
    site = els[0]["boxes"][0]
    # heights exaggerated x3 so the equipment reads at campus scale (heights are illustrative anyway)
    _layout(campus, 640, dict(x=-0.45, y=-0.66, z=0.42),
            dict(x=1, y=site[3] / site[2], z=3 * 12 / site[2]))

    c = sc["close"]
    keys = ("pads", "pods", "racks", "cdus") if sc["dsx"] else ("hall", "racks", "cdus")
    near = [e for e in els if e["key"] in keys]
    zoom = go.Figure(_traces(near, go, plain))
    xs = [b[0] for e in near for b in e["boxes"]] + [b[0] + b[2] for e in near for b in e["boxes"]]
    ys = [b[1] for e in near for b in e["boxes"]] + [b[1] + b[3] for e in near for b in e["boxes"]]
    fw, fd = max(max(xs) - min(xs), 1.0), max(max(ys) - min(ys), 1.0)
    m = max(fw, fd)
    _layout(zoom, 560, dict(x=-0.5, y=-0.62, z=0.42), dict(x=fw / m, y=fd / m, z=max(2 * 3 / m, 0.04)))
    zoom.update_layout(showlegend=False)
    return campus, zoom, sc


def table(sc: dict) -> list[dict]:
    """What is drawn, how many, and where its size comes from (for the expander under the view)."""
    return [{"What": e["label"], "How many": f"{e['count']:,}" if e["count"] > 1 or e["key"] in ("main_tx", "swgr") else "",
             "Size and count come from": e["basis"]} for e in sc.get("elements", [])]
