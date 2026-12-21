"""
RackReady AI - data center cost and design model for high-density AI racks.
Built for Nebius x NVIDIA Global AI Hackathon.

Run:  streamlit run app.py
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import zipfile

import streamlit as st

# Force-reload local modules so a hot redeploy never mixes old and new code.
import importlib as _il
import platforms as _pl, design as _ds, buildcx as _cx, engine as _engine, report as _rep, llm as _llm, ui_common as _uic, ui_views as _uiv
import guide as _gd, codes as _cd, costlines as _cl, procurement as _pr
import delivery as _dv, dsx_pod as _dx, align as _al, risk_mc as _mc, evm as _evm, schedule_export as _sx, sources_named as _sn, new_tech as _nt
for _m in (_pl, _ds, _dx, _dv, _gd, _cd, _cx, _cl, _nt, _engine, _al, _mc, _evm, _sx, _sn, _pr, _rep, _llm, _uic, _uiv):
    _il.reload(_m)

import buildcx as CX
import delivery as DV
import dsx_pod as DX
import engine as E
import guide as G
import platforms as PL
import report as R
import ui_views as V
import align as A
from design import COOLING_TYPES, D2C, D2C_AUTO_KW, HYBRID
from llm import (DEFAULT_BASE_URL, DEFAULT_MODEL, SAMPLE_LABEL, SUGGESTED_MODELS, LLMError,
                 fallback_narrative, owner_endpoint, resolve_api_key, safe_endpoint, sample_matches,
                 sample_narrative, stream_narrative)
from ui_common import esc_md, install_plain_widgets, plain
install_plain_widgets()

st.set_page_config(page_title="RackReady AI", page_icon="⚡", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 1.4rem; padding-bottom: 2rem; max-width: 1400px;}
div[data-testid="stMetric"] {background: #161B22; border: 1px solid #262C36; border-radius: 10px; padding: 10px 14px;}
div[data-testid="stMetricValue"] {font-size: 1.9rem; font-weight: 700;}
div[data-testid="stMetricLabel"] p {font-size: 0.85rem; color: #9AA4B2;}
.rr-h {font-size: 1.35rem; font-weight: 700; color: #F0F3F6; margin: 0.2rem 0 0.1rem 0;}
.rr-hs {color: #9AA4B2; font-size: 0.92rem; margin-bottom: 0.6rem;}
.rr-crit {border-left: 4px solid #E5484D; background: #1d1416; padding: 10px 14px; border-radius: 6px;
  margin: 0.6rem 0 0.8rem 0; font-size: 1.0rem; color: #E6E8EB;}
.rr-crit b {color: #FF8A8E; text-transform: uppercase; font-size: 0.78rem; letter-spacing: 0.04em;}
.rr-ok {border-left-color: #76B900; background: #141a10;} .rr-ok b {color: #9BD43A;}
.rr-info {border-left-color: #5B8DEF; background: #121722;} .rr-info b {color: #8FB2F5;}
div[data-testid="stExpander"] summary p {font-weight: 600;}
.rr-sub {color: #9AA4B2; margin-top: -0.6rem; font-size: 1.0rem;}
.rr-dev {display:inline-block; background:#2a2312; color:#E3B341; border:1px solid #5a4614;
  border-radius: 999px; padding: 2px 10px; font-size: 0.8rem; margin: -0.4rem 0 0.9rem 0;}
.rr-start {color: #C9D1D9; font-size: 0.92rem; margin: 0.35rem 0 0.5rem 0;}
.rr-badge {display:inline-block; background:#1f2a12; color:#76B900; border:1px solid #3d5a14;
  border-radius: 999px; padding: 2px 10px; font-size: 0.8rem; margin: 0 6px 4px 0;}
@media (max-width: 640px) {
  div[data-testid="stMetricValue"] {font-size: 1.15rem;}
  .block-container {padding-left: 0.6rem; padding-right: 0.6rem;}
}
</style>
""", unsafe_allow_html=True)


def esc_stream(gen):
    for chunk in gen:
        yield esc_md(chunk)


def get_secrets():
    try:
        _ = st.secrets.get("NEBIUS_API_KEY")
        return st.secrets
    except Exception:
        return None



# ----------------------------------------------------------------- self-selecting inputs
# Six basics drive everything else. align.derive() picks every other input so the choices always fit together;
# a short note says what was auto-set and why, and every pick can still be changed under "Change the picks".
D = E.DEFAULT_INPUTS
PLATFORMS = list(PL.PLATFORMS) + [PL.CUSTOM]
PCT, ZERO, RAW = "pct", "zero", "raw"
# widget key -> (engine input, how the widget shows it)
DERIVED = {
    "w_platform": ("platform", RAW), "w_cool": ("cooling", RAW), "w_power_arch": ("power_arch", RAW),
    "w_voltage": ("voltage", RAW), "w_tcs": ("tcs_dT", RAW), "w_fuel": ("fuel_hours", RAW),
    "w_batt": ("battery_min", RAW), "w_horizon": ("horizon", RAW), "w_future_kw": ("future_kw", ZERO),
    "w_future_year": ("future_year", ZERO), "w_future_prob": ("future_probability", PCT),
    "w_spare": ("spare_utility_pct", PCT), "w_mtp": ("months_to_power", RAW), "w_dm": ("design_months", RAW),
    "w_cm": ("construction_months", ZERO), "w_phases": ("phases", ZERO), "w_stagger": ("phase_stagger_months", RAW),
    "w_scale": ("scale_adjust", RAW), "w_ot": ("overtime_hours", RAW), "w_weather": ("weather_factor", PCT),
    "w_cong": ("congestion_factor", PCT), "w_gp": ("gpu_price", ZERO), "w_util": ("utilization", PCT),
    "w_pc": ("power_cost", ZERO), "w_pstress": ("power_stress_2027", RAW), "w_pchg": ("price_change", PCT), "w_years": ("years", RAW),
    "w_inc_it": ("include_it", RAW), "w_oh": ("overhead_pct", PCT), "w_cont": ("contingency", PCT),
    "w_owner": ("owner_pct", PCT), "w_land": ("land_per_acre", ZERO), "w_esc": ("escalation", PCT),
    "w_dsx_feed": ("dsx_feed", RAW), "w_dsx_conv": ("dsx_conversion", RAW), "w_dsx_heat": ("dsx_heat", RAW),
    "w_dsx_rpp": ("dsx_racks_per_pod", RAW), "w_dsx_n": ("dsx_pods", ZERO), "w_dsx_days": ("pod_days", RAW),
    "w_dsx_int": ("dsx_integration_per_pod", ZERO), "w_dsx_pp": ("dsx_price_per_pod", ZERO),
    "w_dsx_pmw": ("dsx_price_per_mw", ZERO), "w_dsx_lead": ("dsx_lead_weeks", ZERO),
    "w_dsx_defaults": ("dsx_assume_defaults", RAW), "w_pod_n": ("pod_count", RAW), "w_pod_basis": ("pod_basis", RAW),
    "w_pod_size": ("pod_size", RAW), "w_pod_days": ("pod_days", RAW), "w_pod_capex": ("pod_capex", ZERO),
}
FLOATS = {"w_voltage", "w_tcs", "w_fuel", "w_batt", "w_future_kw", "w_stagger", "w_gp", "w_pc", "w_land",
          "w_dsx_days", "w_dsx_int", "w_dsx_pp", "w_dsx_pmw", "w_dsx_lead", "w_pod_size", "w_pod_days", "w_pod_capex",
          "w_owner", "w_esc", "w_pchg", "w_oh"}


def _to_widget(key, v):
    kind = DERIVED[key][1]
    if kind == PCT:
        x = round(float(v or 0) * 100, 1)
        return x if key in FLOATS else int(round(x))
    if kind == ZERO:
        v = v or 0
    if key in FLOATS:
        return float(v)
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and key not in ("w_voltage",) else v


def _from_widget(key, v):
    field, kind = DERIVED[key]
    if kind == PCT:
        return float(v) / 100.0
    if kind == ZERO:
        return v or None
    return v


def _basics():
    ss = st.session_state
    return {"size_by": ss.get("w_size_by", "IT MW"), "it_mw": float(ss.get("w_mw", 100.0)),
            "racks": int(ss.get("w_racks", 200)), "platform": ss.get("w_platform", PL.DEFAULT_PLATFORM),
            "custom_kw": float(ss.get("w_custom_kw", 135.0)), "region": ss.get("w_region", D["region"]),
            "resilience": ss.get("w_res", D["resilience"]), "delivery_method": ss.get("w_delivery", DV.STICK)}


def _apply(reset_all=False):
    """Re-derive the picks from the basics. Fields whose derived value changed are reset (with a note);
    fields the change does not affect keep any override you made."""
    ss = st.session_state
    preset = E.PRESETS.get(ss.get("w_preset")) if ss.get("_preset_active") else None
    d = A.derive(_basics(), preset)
    old = ss.get("_derived") or {}
    new = d["values"]
    changed = []
    for key, (field, _k) in DERIVED.items():
        if field not in new:
            continue
        if reset_all or key not in ss or old.get(field) != new.get(field):
            if not reset_all and (key not in ss or ss[key] != _to_widget(key, new[field])):
                changed.append(field)
            ss[key] = _to_widget(key, new[field])
    ss["_derived"] = new
    ss["_derived_rows"] = d["rows"]
    ss["_locks"] = d["locks"]
    note = [] if reset_all else A.changes({f: old.get(f) for f in changed}, {f: new[f] for f in changed})
    if note and any(f.startswith(("dsx_", "pod_")) for f in changed):
        note += [f"{r['Item']}: {r['Value']}" for r in d["rows"] if r["Item"] in ("PODs", "Pods")]
    ss["_auto_note"] = note


def _load_preset(name: str):
    i = E.merged(E.PRESETS[name])
    ss = st.session_state
    ss["w_type"] = i["project_type"]
    ss["w_name"] = i["project_name"]
    ss["w_size_by"] = i["size_by"]
    ss["w_mw"] = float(i["it_mw"])
    ss["w_racks"] = int(i["racks"])
    ss["w_platform"] = i["platform"]
    ss["w_region"] = i["region"]
    ss["w_res"] = i["resilience"]
    ss["w_delivery"] = i.get("delivery_method") or DV.STICK
    ss["w_wait"] = "Type the months below"
    ss["_preset_active"] = True
    _apply(reset_all=True)


UTILITY_WAITS = {"Type the months below": None, "18 months (power already at or near the site)": 18,
                 "36 months (typical new large load)": 36, "48 months (primary market, grid waits above 4 years)": 48,
                 "54 months (Northern Virginia, best case in late 2026)": 54}


def _on_basic():
    _apply()


def _on_wait():
    m = UTILITY_WAITS.get(st.session_state.get("w_wait"))
    if m:
        st.session_state["w_mtp"] = m


def _on_preset():
    name = st.session_state.get("w_preset")
    if name in E.PRESETS:
        _load_preset(name)


if "w_type" not in st.session_state:
    st.session_state["w_preset"] = E.DEFAULT_PRESET
    _load_preset(E.DEFAULT_PRESET)


def cooling_widget(container, label, kw, key, help_):
    """Cooling selector: locked to D2C above 45 kW/rack, user choice at or below."""
    if kw > D2C_AUTO_KW:
        container.selectbox(label, [D2C], index=0, disabled=True, key=key + "_locked",
                            help=f"{E.D2C_NOTE}: air and rear-door cooling cannot remove this much heat.")
        container.caption(f"🔒 {E.D2C_NOTE}")
        return D2C
    if st.session_state.get(key) not in COOLING_TYPES:
        st.session_state[key] = HYBRID
    return container.selectbox(label, COOLING_TYPES, key=key, help=help_ + f" Above {D2C_AUTO_KW:.0f} kW/rack "
                               "the model switches to direct-to-chip liquid automatically.")


def _w(key):
    return _from_widget(key, st.session_state[key])


TAG_ICON = {A.SOURCED: "🟢 Sourced", A.ESTIMATE: "🟡 Estimate", A.ASSUMPTION: "⚪ Assumption"}

# ----------------------------------------------------------------- sidebar
inputs: dict = {}
with st.sidebar:
    st.markdown("### ⚡ RackReady AI")
    st.caption(G.START_HERE)
    st.markdown("**Basics**")
    st.selectbox("Start from a preset", [n for n, p in E.PRESETS.items() if p.get("project_type") != E.FITOUT],
                 key="w_preset", on_change=_on_preset,
                 help="Loads a typical project. Every other choice is then set to match.")
    inputs["project_type"] = E.GREENFIELD
    gf = True
    inputs["size_by"] = st.radio("Size by", ["IT MW", "Racks"], key="w_size_by", horizontal=True, on_change=_on_basic,
                                 help="IT MW = critical IT load (GPU racks), not utility MW.")
    if inputs["size_by"] == "IT MW":
        inputs["it_mw"] = float(st.number_input("IT load (MW)", 0.5, 2000.0, step=5.0, key="w_mw", on_change=_on_basic,
                                                help="Critical IT load of the GPU racks in MW."))
    else:
        inputs["racks"] = int(st.number_input("Number of racks", 1, 50000, step=10, key="w_racks", on_change=_on_basic,
                                              help="GPU rack positions."))
    locks = st.session_state.get("_locks") or {}
    inputs["platform"] = st.selectbox(
        "GPU platform", PLATFORMS, key="w_platform", on_change=_on_basic, disabled="platform" in locks,
        format_func=lambda n: n if n == PL.CUSTOM else f"{n} · {PL.PLATFORMS[n]['kw']:,.0f} kW/rack"
        + ("" if PL.PLATFORMS[n]["status"] == "shipping" else f" ({PL.PLATFORMS[n]['status']})"),
        help="Sets rack power, weight, GPUs per rack, cooling, power architecture and the cost basis.")
    if "platform" in locks:
        st.caption("🔒 " + locks["platform"])
    if inputs["platform"] == PL.CUSTOM:
        inputs["custom_kw"] = float(st.number_input("Custom density (kW/rack)", 5.0, 1500.0, 135.0, step=5.0,
                                                    key="w_custom_kw", on_change=_on_basic,
                                                    help="Average operating power per rack."))
        kw_now = inputs["custom_kw"]
    else:
        kw_now = PL.PLATFORMS[inputs["platform"]]["kw"]
    inputs["region"] = st.selectbox("Location", E.REGION_NAMES, key="w_region", on_change=_on_basic,
                                    help="Sets the cost factor, land and power price and months to utility power.")
    inputs["resilience"] = st.selectbox("Redundancy (tier)", list(E.RESILIENCE), key="w_res", on_change=_on_basic,
                                        format_func=lambda k: E.RESILIENCE[k],
                                        help="Generators, UPS and power paths. " + CX.GLOSSARY["N, N+1, 2N"] +
                                             " Tier wording is indicative, not a certification.")
    inputs["delivery_method"] = st.selectbox(
        "Delivery method", DV.DELIVERY_METHODS, key="w_delivery", on_change=_on_basic,
        format_func=lambda m: f"{m.split(' (')[0]} (in development, no public pricing yet)" if m == DX.DSX else m,
        help="Stick-built (default): built on site. Pods: prefabricated modules. NVIDIA DSX POD: seven Vera Rubin racks "
             "per factory-built container; in development because there is no public pricing yet, so its cost and "
             "payback show In development.")
    note = st.session_state.get("_auto_note") or []
    if note:
        st.info("**Auto-set because you changed a basic:**\n" + "\n".join(f"- {esc_md(x)}" for x in note))

    with st.expander("✅ What we picked for you, and why", expanded=False):
        st.caption("Read-only. 🟢 Sourced = published figure · 🟡 Estimate = derived from published figures · "
                   "⚪ Assumption = planning choice. Change any of them under Change the picks.")
        group = None
        for r in st.session_state.get("_derived_rows") or []:
            if r["Group"] != group:
                group = r["Group"]
                st.markdown(f"**{group}**")
            st.markdown(esc_md(f"- {r['Item']}: {r['Value']} · {TAG_ICON.get(r['Tag'], r['Tag'])}"))
            why = r["Why"] if len(r["Why"]) <= 320 else r["Why"][:317] + "..."
            st.caption(esc_md(why))

    with st.expander("✏️ Change the picks (optional)", expanded=False):
        st.caption("Everything here is already set to match your basics. Change a value only if you have a better one; "
                   "a basic you change later re-sets only the picks it affects.")
        inputs["project_name"] = st.text_input("Project name", key="w_name", help="Shown on reports.")
        # ---- design
        st.markdown("**Design**")
        inputs["cooling"] = cooling_widget(st, "Cooling", kw_now, "w_cool",
                                           "At or below 45 kW/rack choose air or rear-door (hybrid).")
        inputs["power_arch"] = st.selectbox(
            "Power architecture", DV.ARCHITECTURES, key="w_power_arch", disabled=inputs["delivery_method"] == DX.DSX,
            help="AC to the racks, 800 VDC at the rack, or 800 VDC across the hall. Kyber-class 600 kW racks and "
                 "DSX PODs are designed for 800 VDC.")
        if inputs["power_arch"] != DV.AC and inputs["delivery_method"] != DX.DSX:
            dcr = float(st.number_input("800 VDC extra cost ($/MW IT, optional; 0 = excluded)", 0.0, 1e8, 0.0,
                                        step=1e4, key="w_dc_rate", help="Your own unit rate. No cost adder is assumed."))
            inputs["dc_cost_per_mw"] = dcr or None
        c1, c2 = st.columns(2)
        inputs["voltage"] = float(c1.selectbox("Distribution voltage (V)", [415.0, 480.0], key="w_voltage",
                                               help="Low-voltage three-phase distribution to the racks."))
        inputs["tcs_dT"] = float(c2.number_input("Liquid loop rise (K)", 5.0, 20.0, step=1.0, key="w_tcs",
                                                 help="Supply-to-return rise in the rack liquid loop."))
        c1, c2 = st.columns(2)
        inputs["fuel_hours"] = float(c1.number_input("Fuel storage (hours)", 4.0, 168.0, step=4.0, key="w_fuel",
                                                     help="On-site diesel at full load."))
        inputs["battery_min"] = float(c2.number_input("Battery backup (minutes)", 1.0, 30.0, step=1.0, key="w_batt",
                                                      help="Ride-through until generators take the load."))
        # ---- delivery
        if inputs["delivery_method"] == DV.PODS:
            st.markdown("**Pods**")
            c1, c2 = st.columns(2)
            inputs["pod_count"] = int(c1.number_input("Number of pods", 0, 10000, step=1, key="w_pod_n"))
            inputs["pod_basis"] = c2.selectbox("Pod size by", ["IT MW per pod", "Racks per pod"], key="w_pod_basis")
            inputs["pod_size"] = float(st.number_input(inputs["pod_basis"], 0.0, 5000.0, step=1.0, key="w_pod_size",
                                                       help="Default: 7 racks (NVIDIA DSX POD module, used as a "
                                                            "reference). Use your pod maker's figure."))
            inputs["pod_days"] = float(st.number_input("Pod delivery to first token (days)", 1.0, 730.0, step=1.0,
                                                       key="w_pod_days", help=DV.POD_DAYS_NOTE))
            pc_ = float(st.number_input("Price per pod ($, optional; 0 = excluded)", 0.0, 1e10, step=1e6,
                                        key="w_pod_capex", help="Vendor price. Left at 0 the pod cost is excluded."))
            inputs["pod_capex"] = pc_ or None
        if inputs["delivery_method"] == DX.DSX:
            st.markdown("**DSX POD (in development, no public pricing yet)**")
            inputs["dsx_assume_defaults"] = True
            have_q = st.checkbox("I have a DSX POD quote (optional)", key="w_dsx_have_quote", value=False)
            inputs.update({"dsx_integration_per_pod": None, "dsx_lead_weeks": None, "dsx_price_per_pod": None,
                           "dsx_price_per_mw": None})
            if have_q:
                c1, c2 = st.columns(2)
                v_ = float(c1.number_input("Integration per POD ($, 0 = default)", 0.0, 1e10, step=1e5, key="w_dsx_int",
                                           help="Container, in-POD power and piping, factory test."))
                inputs["dsx_integration_per_pod"] = v_ or None
                v_ = float(c2.number_input("POD lead time (weeks, 0 = default)", 0.0, 400.0, step=2.0, key="w_dsx_lead",
                                           help="From order at notice to proceed."))
                inputs["dsx_lead_weeks"] = v_ or None
                c1, c2 = st.columns(2)
                v_ = float(c1.number_input("All-in price per POD ($, optional)", 0.0, 1e11, step=1e6, key="w_dsx_pp",
                                           help="Replaces racks + integration."))
                inputs["dsx_price_per_pod"] = v_ or None
                v_ = float(c2.number_input("All-in price per MW ($, optional)", 0.0, 1e10, step=1e5, key="w_dsx_pmw"))
                inputs["dsx_price_per_mw"] = v_ or None
            c1, c2 = st.columns(2)
            inputs["dsx_pods"] = int(c1.number_input("Number of PODs (0 = from size)", 0, 100000, step=1,
                                                     key="w_dsx_n", help="0 rounds the size up to whole PODs."))
            inputs["dsx_racks_per_pod"] = int(c2.number_input("Racks per POD", 1, 64, step=1, key="w_dsx_rpp",
                                                              help="Sourced: 7 (NVIDIA, Dec 2026)."))
            mwp = float(st.number_input("MW per POD (optional; 0 = racks x rack kW)", 0.0, 50.0, 0.0, step=0.1,
                                        key="w_dsx_mwp"))
            inputs["dsx_mw_per_pod"] = mwp or None
            inputs["dsx_feed"] = st.selectbox("Power to the POD", DX.FEEDS, key="w_dsx_feed")
            if inputs["dsx_feed"] == DX.FEED_DC:
                inputs["dsx_conversion"] = st.selectbox("800 VDC conversion", DX.CONVERSIONS, key="w_dsx_conv")
                dcr = float(st.number_input("800 VDC net cost override ($/MW IT; 0 = estimate)", 0.0, 1e8, 0.0,
                                            step=1e4, key="w_dsx_dcr",
                                            help="Estimate: rectifier center +$300k/MW, solid-state transformer "
                                                 "+$300k/MW net of the UPS and LV gear they replace."))
                inputs["dc_cost_per_mw"] = dcr or None
                clw = float(st.number_input("800 VDC conversion lead time (weeks, optional)", 0.0, 400.0, 0.0,
                                            step=4.0, key="w_dsx_clw"))
                inputs["dsx_conv_lead_weeks"] = clw or None
            inputs["dsx_heat"] = st.selectbox("Heat rejection", DX.HEATS, key="w_dsx_heat",
                                              help="Dry coolers: closed loop, little water. Towers: cheaper, but "
                                                   "evaporate water.")
            inputs["pod_days"] = float(st.number_input("Delivery to running per POD (days)", 1.0, 365.0, step=1.0,
                                                       key="w_dsx_days",
                                                       help="Claim: NVIDIA 'as little as 14 days' on a prepared site."))
            st.caption("Logistics (estimates; change to your quotes)")
            c1, c2 = st.columns(2)
            inputs["dsx_freight_miles"] = float(c1.number_input("Freight distance (miles)", 0.0, 10000.0,
                                                                DX.FREIGHT_MILES, step=50.0, key="w_dsx_mi"))
            inputs["dsx_freight_per_mile"] = float(c2.number_input("Heavy haul $/mile", 0.0, 100.0,
                                                                   DX.FREIGHT_PER_MILE, step=1.0, key="w_dsx_pm"))
            c1, c2 = st.columns(2)
            inputs["dsx_crane_per_pod"] = float(c1.number_input("Crane $ per POD", 0.0, 1e6, DX.CRANE_PER_POD,
                                                                step=500.0, key="w_dsx_crane"))
            inputs["dsx_pad_per_cy"] = float(c2.number_input("Pad concrete $/cy", 0.0, 10000.0, DX.PAD_PER_CY,
                                                             step=50.0, key="w_dsx_cy"))
            inputs["dsx_pods_per_day"] = float(st.number_input("PODs set per day", 0.1, 20.0, DX.PODS_PER_DAY,
                                                               step=0.5, key="w_dsx_ppd"))
        # ---- schedule
        st.markdown("**Schedule**")
        st.selectbox("Utility wait (quick pick)", list(UTILITY_WAITS), key="w_wait", on_change=_on_wait,
                     help="Quick settings for months to utility power.")
        inputs["months_to_power"] = int(st.number_input("Months to utility power", 6, 120, key="w_mtp",
                                                        help="Months from start until the utility can energize the site "
                                                             "(use the utility's committed timing)."))
        _gw, _gk, _gb = E.region_wait(inputs["region"])
        st.caption(("Published figure for this location: " if _gk == "published" else
                    "Modelled estimate (not a utility date): " if _gk == "estimate" else
                    "No sourced figure for this location, placeholder kept: ") + f"{_gw} months. {_gb}")
        c1, c2 = st.columns(2)
        inputs["design_months"] = int(c1.number_input("Design months", 2, 36, key="w_dm", help="Design and permits."))
        cm = int(c2.number_input("Build months (0 = auto)", 0, 60, key="w_cm",
                                 help="Notice to proceed to energization start, per phase. 0 = 12 + 12 x sqrt(MW/100), "
                                      "12-40 months."))
        inputs["construction_months"] = cm or None
        c1, c2 = st.columns(2)
        ph = int(c1.number_input("Delivery phases (0 = auto)", 0, 20, key="w_phases",
                                 help="0 = one phase per 250 MW (a 1 GW campus is 4 x 250 MW)."))
        inputs["phases"] = ph or None
        inputs["phase_stagger_months"] = float(c2.number_input("Months between phases", 1.0, 36.0, step=1.0,
                                                               key="w_stagger"))
        c1, c2 = st.columns(2)
        inputs["overtime_hours"] = int(c1.selectbox("Work week (hours)", [40, 50, 60, 70], key="w_ot",
                                                    help="Overtime shortens field work but loses productivity. "
                                                         "Commissioning does not compress."))
        inputs["weather_factor"] = _from_widget("w_weather", c2.slider("Weather allowance", 0, 30, key="w_weather",
                                                                         format="%d%%",
                                                                         help="Extra time on exterior work."))
        inputs["congestion_factor"] = _from_widget("w_cong", st.slider("Congestion / stacking of trades", 0, 30,
                                                                         key="w_cong", format="%d%%"))
        inputs["scale_adjust"] = st.checkbox("Cost adjustment for sites under 20 MW", key="w_scale",
                                             help="Sites of 5-19.9 MW cost about 13% more per MW (industry survey of "
                                                  "2017-19 projects).")
        # ---- money
        st.markdown("**Money**")
        gp = float(st.number_input("GPU rental $/GPU-hr (0 = platform default)", 0.0, 60.0, step=0.25, key="w_gp",
                                   help="Default: median 3-year reserved price on one public tracker, or a "
                                        "labelled estimate (see What we picked)."))
        inputs["gpu_price"] = gp or None
        inputs["utilization"] = _from_widget("w_util", st.slider("Utilization", 30, 100, key="w_util",
                                                                          format="%d%%",
                                                                          help="Share of hours the GPUs are sold."))
        pc = float(st.number_input("Power price $/kWh (0 = location default)", 0.0, 0.5, step=0.005, key="w_pc",
                                   format="%.3f"))
        inputs["power_cost"] = pc or None
        inputs["power_stress_2027"] = st.checkbox(
            "Add 2027 capacity & tariff stress test (+1.5¢/kWh)", key="w_pstress",
            help="Optional stress test: adds $0.015/kWh on top of the base power price to test 2027 grid "
                 "capacity-auction caps (~1.4¢/kWh in constrained East Coast grids) and large-load utility tariffs.")
        inputs["price_change"] = _from_widget("w_pchg", st.slider("GPU rental price change per year", -25.0, 5.0,
                                                                    step=1.0, key="w_pchg", format="%.0f%%"))
        inputs["years"] = int(st.slider("Analysis period (years)", 3, 20, key="w_years"))
        inputs["include_it"] = st.checkbox("Include GPU / IT hardware in ROI", key="w_inc_it")
        inputs["overhead_pct"] = _from_widget("w_oh", st.slider("Cloud operations overhead (% of revenue)", 0.0, 40.0,
                                                                  step=0.5, key="w_oh", format="%.1f%%",
                                                                  # Source: CoreWeave 2025 results
                                                                  help="Default 15.5%: sales, marketing and "
                                                                       "administration as a share of revenue at a "
                                                                       "public GPU cloud (2025 results)."))
        inputs["contingency"] = _from_widget("w_cont", st.slider(
            "Contingency", 0, 25, key="w_cont", format="%d%%",
            help="Default 15%: the cost-engineering profession's risk guide gives 20%, 15% and 10% as simple example "
                 "contingencies for early, feasibility and budget-stage estimates."))
        inputs["owner_pct"] = _from_widget("w_owner", st.slider("Owner costs", 0.0, 10.0, step=0.5, key="w_owner",
                                                                  format="%.1f%%",
                                                                  help="No published rate, so it is Under research and not counted by default (0%). "
                                                                       "Enter your own figure to add it."))
        land = float(st.number_input("Land $/acre (0 = location default)", 0.0, 50e6, step=50_000.0, key="w_land"))
        inputs["land_per_acre"] = land or None
        inputs["escalation"] = _from_widget("w_esc", st.slider("Escalation per year", 0.0, 12.0, step=0.5, key="w_esc",
                                                                 format="%.1f%%",
                                                                 help="Construction cost inflation to the mid-point."))
        # ---- future
        st.markdown("**Future**")
        inputs["horizon"] = st.selectbox("Future-proof horizon", list(E.HORIZONS), key="w_horizon",
                                         format_func=lambda h: h if h == "Today only" else
                                         f"{h} · {E.HORIZONS[h]:,.0f} kW/rack",
                                         help="Planning window and the rack density to be ready for.")
        c1, c2 = st.columns(2)
        fk = float(c1.number_input("Target kW/rack (0 = horizon default)", 0.0, 2000.0, step=10.0, key="w_future_kw"))
        inputs["future_kw"] = fk or None
        fy = int(c2.number_input("Year target racks arrive (0 = default)", 0, 20, key="w_future_year"))
        inputs["future_year"] = fy or None
        inputs["future_probability"] = _from_widget("w_future_prob", st.slider(
            "Probability the target is deployed", 10, 100, step=5, key="w_future_prob", format="%d%%"))
        inputs["spare_utility_pct"] = _from_widget("w_spare", st.slider("Spare utility capacity", 0, 100, step=5,
                                                                          key="w_spare", format="%d%%"))
        bad = A.conflicts(inputs)
        if bad:
            st.warning("These picks do not fit together:\n" + "\n".join(f"- {esc_md(x)}" for x in bad))

# AI narrative: server-side only. The owner's key (env var or st.secrets) goes only to the owner's endpoint and an
# allowed model; there are no key, URL or model fields in the public app.
use_ai = True
secrets = get_secrets()
env_or_secret = resolve_api_key(None, secrets)
api_key = env_or_secret
base_url, model = owner_endpoint()
base_url, model = safe_endpoint(bool(env_or_secret), base_url, model)
regen = False

# ----------------------------------------------------------------- engine
V.init_include_state()
inputs["include"] = V.include_from_state()
st.markdown("# ⚡ RackReady AI")
st.markdown('<div class="rr-sub">Cost, power date and return for an AI data center, worked out from the rack: '
            'today\'s 227 kW Vera Rubin racks to tomorrow\'s 600 kW Kyber racks.</div>', unsafe_allow_html=True)
try:
    with st.spinner("Calculating design, costs and schedule..."):
        res = E.run_model(inputs)
        payload = E.summary_for_llm(res)
except Exception as e:  # clear error, never a stack trace
    st.error(f"Could not compute this case: {type(e).__name__}: {e}. Check the inputs (size above zero, "
             "density within 5-1,500 kW/rack) or reload a preset.")
    st.stop()

h = R.headline(res)
badges = [h["platform"], f"{h['racks']:,} racks x {h['kw']:,.0f} kW", f"{h['it_mw']:,.0f} MW of IT load",
          inputs["region"].replace("US - ", ""), E.RESILIENCE[inputs["resilience"]].split(" (")[0]]
if inputs.get("delivery_method") != DV.STICK:
    badges.append(inputs["delivery_method"].split(" (")[0])
st.markdown("".join(f'<span class="rr-badge">{b}</span>' for b in badges), unsafe_allow_html=True)
V.summary(res)
if res["warnings"]:
    with st.expander(f"⚠️ {len(res['warnings'])} note{'s' if len(res['warnings']) != 1 else ''} on this case",
                     expanded=False):
        st.warning(esc_md("\n".join(f"- {w}" for w in res["warnings"])))

# ----------------------------------------------------------------- narrative (cached per input)
key_fp = hashlib.sha1((api_key or "").encode()).hexdigest()[:8]
key_hash = hashlib.sha1(json.dumps([payload, use_ai, base_url, model, key_fp], sort_keys=True,
                                   default=str).encode()).hexdigest()
cache = st.session_state.setdefault("narratives", {})
if regen:
    cache.pop(key_hash, None)


def render_narrative():
    if key_hash in cache:
        src, text = cache[key_hash]
        st.caption(src)
        st.markdown(esc_md(text))
        return
    text, src = None, None
    if use_ai and api_key:
        try:
            with st.spinner("Asking NVIDIA Nemotron for the narrative..."):
                gen = stream_narrative(payload, api_key, base_url, model)
            text = st.write_stream(esc_stream(gen))
            if isinstance(text, list):
                text = "".join(str(t) for t in text)
            if not text or not str(text).strip():
                raise LLMError("The model returned an empty response.")
            text = str(text).replace("\\$", "$")
            src = "AI narrative · NVIDIA Nemotron"
            st.caption(src)
        except LLMError as e:
            st.warning(f"{e} Showing the built-in rule-based narrative instead.")
            text = None
        except Exception as e:  # never break the demo
            st.warning(f"AI narrative unavailable ({type(e).__name__}). Showing the built-in narrative instead.")
            text = None
    if text is None and use_ai and not api_key and sample_matches(payload) and sample_narrative():
        text, src = sample_narrative(), SAMPLE_LABEL
        st.caption(src)
        st.markdown(esc_md(text))
    if text is None:
        text = fallback_narrative(res)
        src = "Rule-based narrative"
        st.caption(src)
        st.markdown(esc_md(text))
        if not api_key:
            st.caption("Load the “100 MW AI campus” preset to read a saved sample AI narrative.")
    cache[key_hash] = (src, text)


with st.expander("📝 Narrative: what this means for your project", expanded=False):
    st.caption(esc_md(G.ai_purpose(model)))
    render_narrative()
narrative_src, narrative = cache.get(key_hash, ("", ""))

# ----------------------------------------------------------------- exports
try:
    pdf_bytes = R.pdf_report(res)
    pdf_err = None
except Exception as e:  # pragma: no cover
    pdf_bytes, pdf_err = b"", f"{type(e).__name__}: {e}"
report_md = plain(R.markdown_report(res, narrative, narrative_src))
zbuf = io.BytesIO()
with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as z:
    for name, df in R.all_tables(res).items():
        z.writestr(f"{name}.csv", df.to_csv(index=False))
try:
    xlsx_bytes, xlsx_err = R.excel_bytes(res), None
except Exception as e:  # pragma: no cover
    xlsx_bytes, xlsx_err = b"", f"{type(e).__name__}: {e}"
with st.expander("⬇ Download: one-page PDF, full report, tables (CSV, Excel)", expanded=False):
    d1, d2, d3, d4 = st.columns(4)
    if pdf_bytes:
        d1.download_button("⬇ One-page PDF", pdf_bytes, file_name="rackready_summary.pdf", mime="application/pdf",
                           width="stretch", help="Summary, costs, future-ready paths and key design calculations.")
    else:
        d1.error(f"PDF export failed ({pdf_err}). Use the Markdown report.")
    d2.download_button("⬇ Full report (Markdown)", report_md, file_name="rackready_report.md", mime="text/markdown",
                       width="stretch", help="Everything, including every design calculation step.")
    d3.download_button("⬇ Tables (CSV zip)", zbuf.getvalue(), file_name="rackready_tables.zip", mime="application/zip",
                       width="stretch", help="Every table as a CSV file.")
    if xlsx_bytes:
        d4.download_button("⬇ Tables (Excel)", xlsx_bytes, file_name="rackready_tables.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch",
                           help="Every table in one Excel file, one tab per table, with a contents tab.")
    else:
        d4.error(f"Excel export failed ({xlsx_err}). Use the CSV zip.")

# ----------------------------------------------------------------- tabs
# Flow: what it costs -> what to build in now -> how it is designed -> when it is ready -> what to buy and
# which codes -> how to commission it -> how it pays back -> where the numbers come from.
TABS = [("💰 Costs", V.tab_costs), ("🔮 Future-ready", V.tab_future), ("📐 Design calculations", V.tab_design),
        ("🏙️ 3D campus", V.tab_twin),
        ("🗓️ Schedule & risks", V.tab_schedule), ("📜 Codes & procurement", V.tab_codes),
        ("🏗️ Build & commission", V.tab_build), ("📈 Operations & returns", V.tab_ops),
        ("📊 Earned value", V.tab_evm),
        ("📚 Assumptions & sources", V.tab_assumptions)]
for tab, (_, view) in zip(st.tabs([t for t, _ in TABS]), TABS):
    with tab:
        view(res)

st.divider()
with st.expander("📘 How it works"):
    st.markdown(esc_md("""
- **Design first, then cost.** Standard engineering formulas size the power, cooling, fire, water, network and
  land; a per-MW cost basis for the platform prices the build (redundancy, location, contingency, escalation).
- **Greenfield.** Greenfield is one new campus from scratch. Campuses above 250 MW are delivered in phases
  (for example 4 x 250 MW for 1 GW) with staggered energization and a ready-for-IT range per phase.
- **Risk.** A simulation of the risk register gives likely and cautious cost and ready dates once you enter your
  own probabilities (the starting probabilities have no published source, so results are under research).
- **Liquid above 45 kW/rack.** Air tops out near 30 kW/rack and rear-door coolers near 45 kW; above that every
  design uses direct-to-chip liquid cooling.
- **Future-ready.** For a 5, 10 or 15-year horizon it lists the provisions to build in now for the announced
  next racks. The cost of each path is under research (no published price for those racks yet).
- **One total.** The total is the sum of the ticked cost lines, everywhere: cards, tabs, PDFs, exports, narrative.
- **AI.** Every number comes from the deterministic model; NVIDIA Nemotron writes the
  narrative, with a rule-based fallback when no key is set.
"""))
    st.markdown("**Limitations**")
    for line in G.LIMITATIONS:
        st.markdown(esc_md(f"- {line}"))
    st.markdown("**Glossary**")
    for term, text in G.HOW_IT_WORKS:
        st.markdown(esc_md(f"- **{term}**: {text}"))
    for term, text in CX.GLOSSARY.items():
        if term not in dict(G.HOW_IT_WORKS):
            st.markdown(esc_md(f"- **{term}**: {text}"))
    st.markdown(esc_md("**Where $100 of AI data center capex goes (illustrative):** "
                       + " · ".join(f"{a} ${b:g}" for a, b in G.CAPEX_SPLIT)))
    st.caption(esc_md(G.CAPEX_NOTE))
with st.expander(f"📄 {G.TERMS_TITLE}"):
    st.caption(esc_md(G.TERMS_INTRO))
    for head, text in G.TERMS:
        st.markdown(esc_md(f"**{head}.** {text}"))
st.caption(esc_md(f"{E.DISCLAIMER} {G.LEGAL_NOTICE}"))
# The repo keeps the hackathon credit, "Built for the Nebius x NVIDIA Global AI Hackathon" (tests check it);
# the app footer no longer names the co-host (Dec 2026).
st.caption(esc_md(f"RackReady AI · MIT License · {G.TRADEMARKS}"))
