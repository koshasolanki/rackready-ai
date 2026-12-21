"""Self-selection: derive every non-basic input from the six basics so the choices always fit together.

Basics (the only inputs a visitor has to touch): preset, size (IT MW or racks), GPU platform, location, redundancy
tier and delivery method. `derive()` is pure and deterministic: given the basics (and an optional preset) it returns
the compatible value of every other input, a read-only "what we picked and why" table with a Sourced / Estimate /
Assumption tag per row, and the options that are locked because they would be invalid. `conflicts()` flags
combinations that are still possible through the optional overrides but do not fit. Only figures already in the repo
(platforms.py, dsx_pod.py, delivery.py, engine.py and their documented sources) are used; nothing is invented.
"""
from __future__ import annotations

import math

import delivery as DV
import dsx_pod as DX
import engine as E
import platforms as PL
from design import AIR, D2C, D2C_AUTO_KW, HYBRID, MAX_KW

SOURCED, ESTIMATE, ASSUMPTION = "Sourced", "Estimate", "Assumption"
BASICS = ("size_by", "it_mw", "racks", "platform", "custom_kw", "region", "resilience", "delivery_method")
POD_MODULE_RACKS = DX.RACKS_PER_POD     # reference module for generic pods (NVIDIA DSX POD's 7 racks)

# Readable names for the auto-set note
LABELS = {
    "platform": "GPU platform", "cooling": "Cooling", "power_arch": "Power architecture",
    "dsx_feed": "Power to the POD", "dsx_conversion": "800 VDC conversion", "dsx_heat": "Heat rejection",
    "dsx_racks_per_pod": "Racks per POD", "dsx_pods": "Number of PODs", "pod_basis": "Pod size by",
    "pod_size": "Racks per pod", "pod_count": "Number of pods", "pod_days": "Delivery to running (days)",
    "months_to_power": "Months to utility power", "phases": "Delivery phases", "horizon": "Future-proof horizon",
    "design_months": "Design months", "scale_adjust": "Small-site cost adjustment",
}


def _row(group, item, value, tag, why):
    return {"Group": group, "Item": item, "Value": value, "Tag": tag, "Why": why}


def _platform(name: str, custom_kw: float | None) -> dict:
    if name == PL.CUSTOM:
        return PL.custom_platform(float(custom_kw or 135.0))
    return PL.PLATFORMS[name]


def derive(basics: dict, preset: dict | None = None) -> dict:
    """Compatible values for every derived input, plus the reasons. `preset` values win over the generic rules
    for the fields a preset sets (they are applied consistently every time the preset is chosen)."""
    b = {**E.DEFAULT_INPUTS, **(preset or {}), **{k: v for k, v in basics.items() if v is not None}}
    pre = preset or {}
    vals: dict = {}
    rows: list = []
    locks: dict = {}

    delivery = b.get("delivery_method") or DV.STICK
    dsx = delivery == DX.DSX
    pods = delivery == DV.PODS

    # ---------------------------------------------------------------- platform (DSX POD locks it)
    plat = b.get("platform") or PL.DEFAULT_PLATFORM
    if dsx and plat != DX.DEFAULT_PLATFORM:
        plat = DX.DEFAULT_PLATFORM
    if dsx:
        locks["platform"] = (f"DSX POD containers hold seven {DX.DEFAULT_PLATFORM} racks (NVIDIA, Dec 2026), so the "
                             "platform is fixed while DSX POD is selected.")
    vals["platform"] = plat
    p = _platform(plat, b.get("custom_kw"))
    kw = float(p["kw"])
    p_tag = SOURCED if p.get("status") == "shipping" else ESTIMATE
    rows.append(_row("Rack", "Rack power", f"{kw:,.0f} kW/rack (peak {p['kw_peak']:,.0f} kW)", p_tag,
                     p.get("spec_note") or "Interpolated between published platforms."))

    # ---------------------------------------------------------------- size
    if b.get("size_by") == "Racks":
        racks = int(b.get("racks") or 1)
        it_mw = racks * kw / 1000.0
    else:
        it_mw = float(b.get("it_mw") or 1.0)
        racks = math.ceil(it_mw * 1000 / kw - 1e-9)
    rows.append(_row("Rack", "Rack count", f"{racks:,} racks for {it_mw:,.1f} MW IT", ASSUMPTION,
                     "IT MW / kW per rack, rounded up to whole racks" + (" (DSX: rounded up to whole PODs)" if dsx else "")))

    # ---------------------------------------------------------------- cooling
    if kw > D2C_AUTO_KW:
        vals["cooling"] = D2C
        locks["cooling"] = (f"{kw:,.0f} kW/rack is above {D2C_AUTO_KW:.0f} kW/rack: air (about "
                            f"{MAX_KW[AIR]:.0f} kW) and rear-door (about {MAX_KW[HYBRID]:.0f} kW) cannot remove the heat.")
        if dsx and plat == DX.DEFAULT_PLATFORM:
            rows.append(_row("Cooling", "Cooling", "Liquid cooling built into the POD: racks 100% liquid-cooled", SOURCED,
                             "Vera Rubin racks are 100% liquid-cooled (NVIDIA). The POD's internal loop is piped and "
                             "pressure-tested at the factory; the site brings warm facility water, coolant distribution "
                             "units and closed-loop dry coolers, with extra mechanical cooling only where the climate "
                             "needs it in the hottest periods."))
        else:
            rows.append(_row("Cooling", "Cooling", f"Direct-to-chip liquid, about {p['liquid']:.0%} of heat to liquid",
                             p_tag, "Above 45 kW/rack every design uses direct-to-chip liquid (air tops out near 30 kW, "
                                    "rear-door near 45 kW); liquid share from the platform spec."))
    else:
        vals["cooling"] = pre.get("cooling") or HYBRID
        rows.append(_row("Cooling", "Cooling", vals["cooling"], ASSUMPTION,
                         "At or below 45 kW/rack: rear-door heat exchangers (hybrid) unless the preset says otherwise; "
                         "you can choose air or D2C in the overrides."))
    if dsx:
        vals["dsx_heat"] = DX.HEAT_DRY
        rows.append(_row("Cooling", "Heat rejection", DX.HEAT_DRY, SOURCED,
                         f"Warm-water facility supply: NVIDIA's Vera Rubin racks take coolant up to {DX.COOLANT_C:.0f} C, so closed-loop dry coolers can cut "
                         "cooling water to near zero. Where the local climate needs it, extra mechanical cooling covers "
                         "the hottest periods. "
                         "Check the site's design dry-bulb in the site checks."))

    # ---------------------------------------------------------------- power architecture
    if dsx:
        vals["power_arch"] = DV.DC_HALL
        vals["dsx_feed"] = DX.FEED_DC
        vals["dsx_conversion"] = DX.CONV_RPC
        rows.append(_row("Power", "Power architecture", "800 VDC to each POD (hall-level DC)", SOURCED,
                         "NVIDIA's DSX POD takes 800 VDC power input (NVIDIA 800 VDC architecture)."))
        rows.append(_row("Power", "800 VDC conversion", f"{DX.CONV_RPC}, net ${DX.DC_NET[DX.CONV_RPC] / 1e3:,.0f}k/MW",
                         ESTIMATE, "Rectifier center $900k/MW delivered (midpoint of $600-1,200/kW, market report "
                                   "Oct 2026) minus the UPS it replaces; proven AC gear upstream."))
    elif kw >= DV.NATIVE_DC_KW:
        vals["power_arch"] = DV.DC_HALL
        rows.append(_row("Power", "Power architecture", DV.DC_HALL, SOURCED,
                         f"{kw:,.0f} kW racks are native 800 VDC class: {DV.ARCH_SOURCE}"))
    else:
        vals["power_arch"] = DV.AC
        rows.append(_row("Power", "Power architecture", DV.AC, ASSUMPTION,
                         "Proven and widely available up to Vera Rubin-class racks; 800 VDC is optional below "
                         f"{DV.NATIVE_DC_KW:,.0f} kW/rack (change it in the overrides)."))
    vals["voltage"] = 415.0
    vals["dc_cost_per_mw"] = None
    rows.append(_row("Power", "Distribution voltage", "415 V", ASSUMPTION, "Common for large US/EU AI halls; 480 V in overrides."))

    # ---------------------------------------------------------------- delivery
    if dsx:
        n = max(1, math.ceil(racks / DX.RACKS_PER_POD - 1e-9)) if b.get("size_by") == "Racks" else \
            max(1, math.ceil(it_mw / (DX.RACKS_PER_POD * kw / 1000.0) - 1e-9))
        vals.update({"dsx_racks_per_pod": DX.RACKS_PER_POD, "dsx_pods": 0, "dsx_mw_per_pod": None,
                     "pod_days": DX.INSTALL_DAYS, "dsx_integration_per_pod": None, "dsx_price_per_pod": None,
                     "dsx_price_per_mw": None, "dsx_lead_weeks": None, "dsx_assume_defaults": True})
        rows += [
            _row("Delivery", "PODs", f"{n:,} PODs x {DX.RACKS_PER_POD} racks = {n * DX.RACKS_PER_POD:,} racks, "
                 f"{n * DX.RACKS_PER_POD * kw / 1000:,.1f} MW", SOURCED,
                 "Seven Vera Rubin NVL72 racks per POD (NVIDIA, Dec 2026); your size rounded up to whole PODs."),
            _row("Delivery", "Delivery to running", f"{DX.INSTALL_DAYS:.0f} days per POD", SOURCED,
                 "NVIDIA: \"as little as 14 days\" on a prepared site (vendor best case)."),
            _row("Delivery", "POD integration price", "Assumed equal to the site work the POD replaces",
                 ASSUMPTION, "No public price. Default: factory integration costs the same as the site scope the POD "
                             "replaces (shell, row power, manifolds, cabling), so nothing is counted "
                             "twice. No public pricing yet."),
            _row("Delivery", "POD lead time", "Assumed to arrive when the site is ready", ASSUMPTION,
                 "No public lead time. Default: ordered to arrive at site-ready, so it does not set the date."),
            _row("Delivery", "Freight, crane, pads", f"{DX.FREIGHT_MILES:,.0f} mi at ${DX.FREIGHT_PER_MILE:.0f}/mi; "
                 f"crane ${DX.CRANE_PER_POD:,.0f}/POD; pad ${DX.PAD_PER_CY:,.0f}/cy", ESTIMATE,
                 "Heavy-haul $5-15/mile (carrier guide, 2026); 500 t crane day (rate survey, Nov 2026); equipment-pad "
                 "cost guide (2026). Distance is assumed."),
            _row("Delivery", "Site ready", "Assumed ready when utility power is energized", ASSUMPTION,
                 "The POD clock starts on a prepared site; confirm the five site-ready items before shipping."),
        ]
    elif pods:
        n = max(1, math.ceil(racks / POD_MODULE_RACKS - 1e-9))
        vals.update({"pod_basis": "Racks per pod", "pod_size": float(POD_MODULE_RACKS), "pod_count": n,
                     "pod_days": DV.POD_DAYS_DEFAULT, "pod_capex": None})
        rows += [
            _row("Delivery", "Pods", f"{n:,} pods x {POD_MODULE_RACKS} racks", ASSUMPTION,
                 f"No generic pod size is published; NVIDIA's DSX POD module ({POD_MODULE_RACKS} racks) is used as "
                 "the reference. Enter your pod maker's size in the overrides."),
            _row("Delivery", "Delivery to running", f"{DV.POD_DAYS_DEFAULT:.0f} days", SOURCED, DV.POD_DAYS_NOTE),
            _row("Delivery", "Pod price", "Not included", ASSUMPTION, "No public price: shown as excluded until you enter "
                                                                      "the vendor's price per pod."),
        ]
    else:
        rows.append(_row("Delivery", "Delivery", DV.STICK, ASSUMPTION, "Hall built on site; choose pods or DSX POD in Basics."))

    # ---------------------------------------------------------------- location
    gw, gk, gb = E.region_wait(b.get("region"))
    reg = E.REGIONS[b["region"]]
    vals["months_to_power"] = int(pre.get("months_to_power") or gw)
    rows.append(_row("Location", "Months to utility power", f"{vals['months_to_power']} months",
                     {"published": SOURCED, "estimate": ESTIMATE}.get(gk, ASSUMPTION),
                     ("Set by the preset. " if pre.get("months_to_power") else "") + gb))
    rows.append(_row("Location", "Cost factor, land, power price",
                     f"x{reg['factor']:.2f}; ${reg['land'] / 1e6:,.2f}M/acre; ${reg['power']:.3f}/kWh", ESTIMATE,
                     "Ratios of public $/W cost indices; land from real-estate reports (US) or indicative; power from "
                     "government statistics (US) or indicative (see Assumptions & sources)."))

    # ---------------------------------------------------------------- size-driven schedule and cost
    vals["scale_adjust"] = True
    if it_mw < E.SCALE["large_mw"]:
        rows.append(_row("Cost", "Small-site cost adjustment", f"+{E.SCALE['medium_factor'] - 1:.0%} per MW", SOURCED,
                         E.SCALE["source"]))
    vals["phases"] = None
    vals["construction_months"] = pre.get("construction_months")
    vals["design_months"] = int(pre.get("design_months") or E.DEFAULT_INPUTS["design_months"])
    nph = max(1, math.ceil(it_mw / 250.0 - 1e-9))
    rows.append(_row("Schedule", "Phases and build time",
                     f"{nph} phase{'s' if nph > 1 else ''}; build {12 + 12 * math.sqrt(max(min(it_mw, 250), .1) / 100):.0f} "
                     f"months per phase (auto); design {vals['design_months']} months", ASSUMPTION,
                     "One phase per 250 MW; build 12 + 12 x sqrt(MW/100) months, 12-40 (planning rule)."))
    vals.update({"overtime_hours": 40, "weather_factor": 0.05, "congestion_factor": 0.0, "phase_stagger_months": 6.0})
    rows.append(_row("Schedule", "Work week, weather, congestion", "40 h; +5% exterior; none", ASSUMPTION,
                     "Standard week; generic weather allowance."))

    # ---------------------------------------------------------------- resilience-driven engineering
    vals.update({"fuel_hours": 48.0, "battery_min": 5.0, "tcs_dT": 10.0})
    rows.append(_row("Engineering", "Fuel and UPS ride-through", "48 h diesel; 5 min battery", ASSUMPTION,
                     f"Typical {b['resilience']} planning values; set yours in the overrides."))
    rows.append(_row("Engineering", "Liquid loop temperature rise", "10 K", ASSUMPTION, "Typical rack-loop design rise."))

    # ---------------------------------------------------------------- horizon
    vals["horizon"] = pre.get("horizon") or "10 years"
    vals.update({"future_kw": None, "future_year": None, "future_probability": 0.70, "spare_utility_pct": 0.0})
    hk = E.HORIZONS.get(vals["horizon"])
    rows.append(_row("Future", "Future-proof horizon", f"{vals['horizon']}" + (f", {hk:,.0f} kW/rack target" if hk else ""),
                     SOURCED if vals["horizon"] == "5 years" else ESTIMATE if hk else ASSUMPTION,
                     "5 years = Vera Rubin NVL72 class (up to 227 kW, NVIDIA); 10 years = Kyber class (about 600 kW, "
                     "announced; estimate); probability 70% (assumption)."))

    # ---------------------------------------------------------------- financial
    vals.update({"gpu_price": None, "utilization": 0.80, "price_change": -0.08, "years": 10, "overhead_pct": E.OVERHEAD_PCT,
                 "contingency": E.CONTINGENCY_DEFAULT, "owner_pct": 0.0, "escalation": 0.06, "power_cost": None, "power_stress_2027": False,
                 "land_per_acre": None, "include_it": True})
    est = "ESTIMATE" in (p.get("rate_note") or "")
    rows.append(_row("Money", "GPU rental rate", f"${p['gpu_hr']:.2f}/GPU-hr", ESTIMATE if est or plat == PL.CUSTOM else SOURCED,
                     p.get("rate_note") or "Interpolated between published platforms."))
    rows.append(_row("Money", "Contingency", f"{E.CONTINGENCY_DEFAULT:.0%}", ASSUMPTION, E.CONTINGENCY_NOTE))
    rows.append(_row("Money", "Escalation", "6% per year", SOURCED,
                     "Low end of the 2026 cost index (North America +13% in 2026, global 6%)."))
    # Sources: Epoch AI (14 May 2026); CoreWeave 2025 results (see docs/VERIFICATION.md)
    rows.append(_row("Money", "Operating costs and overhead", f"Published figures per MW of IT; {E.OVERHEAD_PCT:.1%} of revenue",
                     SOURCED, "Published operating-cost figures per MW of IT (14 May 2026); published 2025 results of a "
                     "public GPU cloud (sales, general and administrative over revenue)."))
    rows.append(_row("Money", "Returns basis", "Every GPU under a 3-year contract at the published price", SOURCED,
                     "Payback and value over 10 years (share of hours sold, later prices, refresh, discount rate) are "
                     "under research and not shown."))
    return {"values": vals, "rows": rows, "locks": locks, "kw": kw, "racks": racks, "it_mw": it_mw}


def changes(old: dict | None, new: dict) -> list[str]:
    """Plain lines for the 'auto-set because' note."""
    if not old:
        return []
    def _v(k, v):
        if k in ("dsx_pods", "pod_count") and v == 0:
            return "worked out from the size"
        if isinstance(v, float) and v.is_integer():
            return f"{v:.0f}"
        return v
    out = []
    for k, label in LABELS.items():
        if k in new and old.get(k) != new.get(k) and new.get(k) is not None:
            out.append(f"{label}: {_v(k, old[k])} -> {_v(k, new[k])}" if old.get(k) is not None
                       else f"{label}: {_v(k, new[k])}")
    return out


def conflicts(i: dict) -> list[str]:
    """Combinations the optional overrides allow but that do not fit. Empty when everything is aligned."""
    out = []
    m = E.merged(i)
    p = _platform(m["platform"], m.get("custom_kw"))
    kw = float(p["kw"])
    dsx = m.get("delivery_method") == DX.DSX
    if dsx and m["platform"] != DX.DEFAULT_PLATFORM:
        out.append(f"DSX POD is designed for {DX.DEFAULT_PLATFORM}; {m['platform']} in a POD is not a NVIDIA design.")
    if kw > D2C_AUTO_KW and m.get("cooling") not in (None, D2C):
        out.append(f"{m['cooling']} cannot cool {kw:,.0f} kW/rack; direct-to-chip liquid is used.")
    if kw >= DV.NATIVE_DC_KW and m.get("power_arch") == DV.AC and not dsx:
        out.append(f"{kw:,.0f} kW racks are designed for 800 VDC; AC distribution means very high currents.")
    if dsx and m.get("dsx_feed") == DX.FEED_AC:
        out.append("AC feed to a DSX POD: NVIDIA's design is 800 VDC; the POD maker must confirm AC input.")
    if dsx and m.get("dsx_heat") == DX.HEAT_TOWER:
        out.append("Cooling towers evaporate water; NVIDIA's design, with coolant up to 45 C, lets closed-loop dry coolers cut cooling water to near zero.")
    if m.get("delivery_method") == DV.PODS:
        n, size = int(m.get("pod_count") or 0), float(m.get("pod_size") or 0)
        if n <= 0 or size <= 0:
            out.append("Pods selected but the pod count or size is zero.")
    gw, gk, _ = E.region_wait(m["region"])
    if gk == "published" and float(m.get("months_to_power") or 0) < gw:
        out.append(f"Months to utility power is below the published wait for this location ({gw} months).")
    return out


def aligned_inputs(basics: dict, preset: dict | None = None, overrides: dict | None = None) -> dict:
    """Full engine inputs: basics + derived values + any explicit overrides."""
    d = derive(basics, preset)
    out = {**E.DEFAULT_INPUTS, **(preset or {}), **basics, **d["values"]}
    out["project_type"] = E.GREENFIELD
    out.update(overrides or {})
    if out.get("delivery_method") == DX.DSX:      # locked: never price a DSX POD with another platform
        out["platform"] = DX.DEFAULT_PLATFORM
    return out
