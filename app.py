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
import delivery as _dv, dsx_pod as _dx, risk_mc as _mc, evm as _evm, schedule_export as _sx, sources_named as _sn
import climate as _clm, finance as _fn
for _m in (_clm, _fn, _pl, _ds, _dx, _dv, _gd, _cd, _cx, _cl, _engine, _mc, _evm, _sx, _sn, _pr, _rep, _llm, _uic, _uiv):
    _il.reload(_m)

import buildcx as CX
import delivery as DV
import dsx_pod as DX
import climate as CLM
import engine as E
import guide as G
import platforms as PL
import report as R
import ui_views as V
from design import COOLING_TYPES, D2C, D2C_AUTO_KW, HYBRID
from llm import (DEFAULT_BASE_URL, DEFAULT_MODEL, SAMPLE_LABEL, SUGGESTED_MODELS, LLMError,
                 fallback_narrative, resolve_api_key, sample_matches, sample_narrative, stream_narrative)
from ui_common import esc_md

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



# ----------------------------------------------------------------- presets -> widget state
D = E.DEFAULT_INPUTS
PLATFORMS = list(PL.PLATFORMS) + [PL.CUSTOM]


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
    ss["w_horizon"] = i["horizon"]
    ss["w_cool"] = i["cooling"] or HYBRID
    ss["w_cur_kw"] = float(i["current_kw"])
    ss["w_cur_cool"] = i["current_cooling"]
    ss["w_mtp"] = int(i["months_to_power"])
    ss["w_wait"] = "Type the months below"
    ss["w_dm"] = int(i["design_months"])
    ss["w_cm"] = int(i["construction_months"] or 0)


UTILITY_WAITS = {"Type the months below": None, "18 months (power already at or near the site)": 18,
                 "36 months (typical new large load)": 36, "48 months (primary market, grid waits above 4 years)": 48,
                 "54 months (Northern Virginia, best case in late 2026)": 54}


def _on_region():
    """Location changed: months to utility power follows the region's sourced default (E.GRID_WAIT)."""
    ss = st.session_state
    ss["w_mtp"] = int(E.region_wait(ss.get("w_region"), ss.get("w_mw"))[0])
    ss["w_wait"] = "Type the months below"


def _on_wait():
    m = UTILITY_WAITS.get(st.session_state.get("w_wait"))
    if m:
        st.session_state["w_mtp"] = m


def _on_delivery():
    """DSX POD is built around Vera Rubin NVL72: switch the platform to it (you can change it back)."""
    if st.session_state.get("w_delivery") == DX.DSX:
        st.session_state["w_platform"] = DX.DEFAULT_PLATFORM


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


# ----------------------------------------------------------------- sidebar
inputs: dict = {}
with st.sidebar:
    st.markdown("### ⚡ RackReady AI")
    st.caption("Results update as you type. Basics first; everything else is folded below.")
    st.markdown("**Basics**")
    st.selectbox("Start from a preset", [n for n, p in E.PRESETS.items() if p.get("project_type") != E.FITOUT],
                 key="w_preset", on_change=_on_preset,
                 help="Loads a typical project. You can then change any input.")
    inputs["project_type"] = E.GREENFIELD
    gf = inputs["project_type"] == E.GREENFIELD
    inputs["size_by"] = st.radio("Size by", ["IT MW", "Racks"], key="w_size_by", horizontal=True,
                                 help="IT MW = critical IT load (GPU racks), not utility MW.")
    if inputs["size_by"] == "IT MW":
        inputs["it_mw"] = float(st.number_input("IT load (MW)", 0.5, 2000.0, step=5.0, key="w_mw",
                                                help="Critical IT load of the GPU racks in MW."))
    else:
        inputs["racks"] = int(st.number_input("Number of racks", 1, 50000, step=10, key="w_racks",
                                              help="GPU rack positions."))
    inputs["platform"] = st.selectbox(
        "GPU platform", PLATFORMS, key="w_platform",
        format_func=lambda n: n if n == PL.CUSTOM else f"{n} · {PL.PLATFORMS[n]['kw']:,.0f} kW/rack"
        + ("" if PL.PLATFORMS[n]["status"] == "shipping" else f" ({PL.PLATFORMS[n]['status']})"),
        help="Sets rack power, weight, GPUs per rack, liquid share and the facility cost basis. Roadmap "
             "platforms are labelled announced or estimated.")
    if inputs["platform"] == PL.CUSTOM:
        inputs["custom_kw"] = float(st.number_input("Custom density (kW/rack)", 5.0, 1500.0, 135.0, step=5.0,
                                                    key="w_custom_kw", help="Average operating power per rack."))
        kw_now = inputs["custom_kw"]
    else:
        kw_now = PL.PLATFORMS[inputs["platform"]]["kw"]
    inputs["region"] = st.selectbox("Location", E.REGION_NAMES, key="w_region", on_change=_on_region,
                                    help="Sets the construction cost factor, land price, power price and months to "
                                         "utility power defaults.")
    inputs["resilience"] = st.selectbox("Redundancy (tier)", list(E.RESILIENCE), key="w_res",
                                        format_func=lambda k: E.RESILIENCE[k],
                                        help="Generators, UPS and power paths. " + CX.GLOSSARY["N, N+1, 2N"] +
                                             " Tier wording is indicative, not a certification.")
    inputs["horizon"] = st.selectbox("Future-proof horizon", list(E.HORIZONS), key="w_horizon",
                                     format_func=lambda h: h if h == "Today only" else
                                     f"{h} · {E.HORIZONS[h]:,.0f} kW/rack",
                                     help="Planning window and the rack density to be ready for. The target racks "
                                          "go in earlier, by default in year 3, 5 or 8 after ready for IT (change it "
                                          "in Advanced). Prices retrofit later, provisions now or full build.")

    inputs["delivery_method"] = st.selectbox(
        "Delivery method", DV.DELIVERY_METHODS, key="w_delivery", on_change=_on_delivery,
        help="Stick-built: the hall is built on site. Factory-integrated pods: prefabricated compute pods "
             "(for example NVIDIA DSX POD: seven Vera Rubin racks per container) set on a prepared site. No pod "
             "size or price is assumed.")
    if inputs["delivery_method"] == DV.PODS:
        c1, c2 = st.columns(2)
        inputs["pod_count"] = int(c1.number_input("Number of pods", 0, 10000, 0, step=1, key="w_pod_n"))
        inputs["pod_basis"] = c2.selectbox("Pod size by", ["IT MW per pod", "Racks per pod"], key="w_pod_basis")
        inputs["pod_size"] = float(st.number_input(inputs["pod_basis"], 0.0, 5000.0, 0.0, step=1.0, key="w_pod_size",
                                                   help="From the pod maker. Required: nothing is assumed."))
        inputs["pod_days"] = float(st.number_input("Pod delivery to first token (days)", 1.0, 730.0,
                                                   DV.POD_DAYS_DEFAULT, step=1.0, key="w_pod_days",
                                                   help=DV.POD_DAYS_NOTE))
        pc_ = float(st.number_input("Price per pod ($, optional; 0 = excluded)", 0.0, 1e10, 0.0, step=1e6,
                                    key="w_pod_capex", help="Vendor price. Left at 0 the pod cost is excluded."))
        inputs["pod_capex"] = pc_ or None
        st.caption("Site ready before pods arrive (tick only when confirmed):")
        for k, lab in DV.READINESS:
            inputs[k] = st.checkbox(lab, False, key=f"w_{k}")

    if inputs["delivery_method"] == DX.DSX:
        with st.expander("🧊 DSX POD inputs (2 required: POD price, lead time)", expanded=False):
            st.caption("DSX POD: whole containers of 7 racks set on a prepared site. Tags: Sourced, Estimate, "
                       "Claim, Input (see Assumptions & sources).")
            st.markdown("**Required** (no public figure exists, so nothing is assumed)")
            c1, c2 = st.columns(2)
            v_ = float(c1.number_input("Integration per POD ($)", 0.0, 1e10, 0.0, step=1e5, key="w_dsx_int",
                                       help="Container, in-POD power and piping, factory test. Required; 0 = excluded."))
            inputs["dsx_integration_per_pod"] = v_ or None
            v_ = float(c2.number_input("All-in price per POD ($)", 0.0, 1e11, 0.0, step=1e6, key="w_dsx_pp",
                                       help="Optional: replaces racks + integration."))
            inputs["dsx_price_per_pod"] = v_ or None
            v_ = float(st.number_input("All-in POD price per MW ($, optional)", 0.0, 1e10, 0.0, step=1e5, key="w_dsx_pmw"))
            inputs["dsx_price_per_mw"] = v_ or None
            v_ = float(st.number_input("POD lead time from order (weeks)", 0.0, 400.0, 0.0, step=2.0, key="w_dsx_lead",
                                       help="Required for the POD clock. Ordered at notice to proceed."))
            inputs["dsx_lead_weeks"] = v_ or None
            st.markdown("**Size and options**")
            c1, c2 = st.columns(2)
            inputs["dsx_pods"] = int(c1.number_input("Number of PODs (0 = from size)", 0, 100000, 0, step=1,
                                                     key="w_dsx_n", help="0 rounds the IT MW or racks up to whole PODs."))
            inputs["dsx_racks_per_pod"] = int(c2.number_input("Racks per POD", 1, 64, DX.RACKS_PER_POD, step=1,
                                                              key="w_dsx_rpp", help="Sourced: 7 (NVIDIA, Oct 2026)."))
            mwp = float(st.number_input("MW per POD (optional override; 0 = racks x rack kW)", 0.0, 50.0, 0.0,
                                        step=0.1, key="w_dsx_mwp"))
            inputs["dsx_mw_per_pod"] = mwp or None
            inputs["dsx_feed"] = st.selectbox("Power to the POD", DX.FEEDS, key="w_dsx_feed")
            if inputs["dsx_feed"] == DX.FEED_DC:
                inputs["dsx_conversion"] = st.selectbox("800 VDC conversion", DX.CONVERSIONS, key="w_dsx_conv",
                                                        help="Net cost vs the AC basis is an Estimate; override it "
                                                             "with your own $/MW under Advanced (800 VDC extra cost).")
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
            inputs["pod_days"] = float(st.number_input("Delivery to running per POD (days)", 1.0, 365.0,
                                                       DX.INSTALL_DAYS, step=1.0, key="w_dsx_days",
                                                       help="Claim: NVIDIA 'as little as 14 days' on a prepared site."))
            st.markdown("**Logistics** (Estimates; change to your quotes)")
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
            st.caption("Site check inputs (0 = not entered)")
            for k, lab, hi in (("dsx_soil_kpa", "Allowable soil bearing (kPa)", 2000.0),
                               ("dsx_yard_m2", "Heat-rejection yard available (m2)", 1e7),
                               ("dsx_design_drybulb_c", "Design dry-bulb (C)", 60.0),
                               ("dsx_approach_k", "Dry-cooler approach (K)", 30.0),
                               ("dsx_crane_t", "Crane capacity at radius (t)", 5000.0),
                               ("dsx_route_t", "Route load limit (t)", 5000.0)):
                v_ = float(st.number_input(lab, 0.0, hi, 0.0, key="w_" + k))
                inputs[k] = v_ or None
            st.caption("Site ready before PODs ship (tick only when confirmed):")
            for k, lab in DV.READINESS:
                inputs[k] = st.checkbox(lab, False, key=f"w_dsx_{k}")

    with st.expander("💵 Financial: revenue, contingency, escalation", expanded=False):
        st.markdown("**Revenue and operations**")
        gp = float(st.number_input("GPU rental $/GPU-hr (0 = platform default)", 0.0, 60.0, 0.0, step=0.25,
                                   help="Contract rate for the new GPUs. Defaults sit inside public market ranges."))
        inputs["gpu_price"] = gp or None
        inputs["gpu_rate_basis"] = st.radio(
            "GPU rate basis (when no rate is entered)", [E.GPU_BASIS_CONTRACT, E.GPU_BASIS_ONDEMAND], 0,
            format_func=lambda x: "3-year contract (default)" if x == E.GPU_BASIS_CONTRACT else "On-demand list price",
            horizontal=True, key="w_gpu_basis",
            help="One basis for every platform. Contract: 3-year reserved rates (sourced where a market exists, "
                 "estimated by capex parity otherwise). On-demand: median list prices, optional upside case.")
        inputs["utilization"] = st.slider("Utilization", 0.3, 1.0, D["utilization"], 0.05,
                                          help="Share of hours the GPUs are sold.")
        pc = float(st.number_input("Power price $/kWh (0 = location default)", 0.0, 0.5, 0.0, step=0.005,
                                   format="%.3f", help="All-in electricity price."))
        inputs["power_cost"] = pc or None
        inputs["price_change"] = st.slider("GPU rental price change per year", -0.25, 0.05, D["price_change"], 0.01,
                                           help="Rental prices usually fall as newer GPUs ship (assumption).")
        inputs["years"] = int(st.slider("Analysis period (years)", 3, 20, D["years"],
                                        help="Years of operation in NPV and payback."))
        inputs["include_it"] = st.checkbox("Include GPU / IT hardware in ROI", True,
                                           help="Adds GPU racks and the AI network to the investment.")
        inputs["overhead_pct"] = st.slider("Cloud operations overhead (% of revenue)", 0.0, 0.4, D["overhead_pct"], 0.01,
                                           help="Software, sales, network transit and support (assumption).")
        st.markdown("**Cost**")
        if gf:
            inputs["contingency"] = st.slider("Contingency", 0.0, 0.25, D["contingency"], 0.01,
                                              help="Design and pricing contingency at planning stage.")
            inputs["owner_pct"] = st.slider("Owner costs", 0.0, 0.10, D["owner_pct"], 0.005,
                                            help="Permits, owner's team, builder's risk insurance.")
            land = float(st.number_input("Land $/acre (0 = location default)", 0.0, 50e6, 0.0, step=50_000.0,
                                         help="Powered-land price. Indicative defaults by location."))
            inputs["land_per_acre"] = land or None
        inputs["escalation"] = st.slider("Escalation per year", 0.0, 0.12, D["escalation"], 0.005,
                                         help="Construction cost inflation to the mid-point of construction.")
        inputs["tax_rate"] = st.slider("Income tax rate (after-tax NPV and IRR)", 0.0, 0.40, 0.21, 0.01,
                                       key="w_tax",
                                       help="US federal corporate rate 21% by default; state tax not included. "
                                            "Straight-line depreciation: non-IT 39 years, IT 5 years.")

    with st.expander("⚙️ Advanced: engineering, schedule, horizon", expanded=False):
        inputs["project_name"] = st.text_input("Project name", key="w_name", help="Shown on reports.")
        st.markdown("**Cooling**")
        if gf:
            inputs["cooling"] = cooling_widget(st, "Cooling", kw_now, "w_cool",
                                               "At or below 45 kW/rack choose air or rear-door (hybrid).")
        else:
            inputs["cooling"] = cooling_widget(st, "Future-ready cooling", kw_now, "w_cool",
                                               "Cooling for the new racks.")
            st.markdown("**Existing hall today**")
            inputs["current_kw"] = float(st.number_input("Current kW/rack", 3.0, 60.0, step=1.0, key="w_cur_kw",
                                                         help="Average power of today's racks."))
            inputs["current_cooling"] = cooling_widget(st, "Current cooling", inputs["current_kw"], "w_cur_cool",
                                                       "Today's cooling system.")
            c1, c2 = st.columns(2)
            inputs["current_gpus"] = int(c1.number_input("Current GPUs/rack", 0, 72, D["current_gpus"],
                                                         help="GPUs in each of today's racks."))
            inputs["current_gpu_price"] = float(c2.number_input("Current $/GPU-hr", 0.0, 20.0, D["current_gpu_price"],
                                                                step=0.25, help="Rental rate for today's GPUs."))
        st.markdown("**Schedule**")
        if gf:
            st.selectbox("Utility wait", list(UTILITY_WAITS), key="w_wait", on_change=_on_wait,
                         help="Quick settings for months to utility power. Primary markets: 2026 market reports show "
                              "average grid-connection waits above 4 years.")
            inputs["months_to_power"] = int(st.number_input("Months to utility power", 6, 120, key="w_mtp",
                                                            help="Months from start until the utility can energize the site "
                                                                 "(use the utility's committed timing)."))
            _gw, _gk, _gb = E.region_wait(inputs["region"], inputs.get("it_mw"))
            st.caption(("Published figure for this location: " if _gk == "published" else
                        "Modelled estimate (not a utility date): " if _gk == "estimate" else
                        "No sourced figure for this location, placeholder kept: ") + f"{_gw} months. {_gb}")
            inputs["scale_adjust"] = st.checkbox("Cost adjustment for sites under 20 MW", True, key="w_scale",
                                                 help="Sites of 5-19.9 MW cost about 13% more per MW than 20 MW and "
                                                      "above (industry survey of 2017-19 projects). Below 5 MW the same "
                                                      "ratio is used: no public figure found.")
            c1, c2 = st.columns(2)
            inputs["design_months"] = int(c1.number_input("Design months", 2, 36, key="w_dm",
                                                          help="Design and permits."))
            cm = int(c2.number_input("Build months (0 = auto)", 0, 60, key="w_cm",
                                     help="Construction from notice to proceed to energization start, per phase. "
                                          "0 = scales with phase MW: 12 + 12 x sqrt(MW/100), 12-40 months."))
            inputs["construction_months"] = cm or None
            c1, c2 = st.columns(2)
            ph = int(c1.number_input("Delivery phases (0 = auto)", 0, 20, 0, key="w_phases",
                                     help="Build the campus in equal phases with staggered energization. "
                                          "0 = one phase per 250 MW (a 1 GW campus is 4 x 250 MW)."))
            inputs["phases"] = ph or None
            inputs["phase_stagger_months"] = float(c2.number_input(
                "Months between phases", 1, 36, 6, key="w_stagger",
                help="Months between one phase's ready-for-IT and the next (utility steps, crews, deliveries)."))
        else:
            fb = int(st.number_input("Fit-out build months (0 = auto)", 0, 36, 0,
                                     help="0 = scales with MW: 8 + 6 x sqrt(MW/100), 8-24 months."))
            inputs["fitout_build_months"] = fb or None
        st.markdown("**Schedule factors**")
        c1, c2 = st.columns(2)
        inputs["overtime_hours"] = int(c1.selectbox("Work week (hours)", [40, 50, 60, 70], 0, key="w_ot",
                                                    help="Overtime shortens field work but loses productivity "
                                                         "(about 0.97 at 50 h, 0.88 at 60 h, 0.80 at 70 h). "
                                                         "Commissioning does not compress."))
        inputs["weather_factor"] = float(c2.slider("Weather allowance", 0.0, 0.30, 0.05, 0.01,
                                                   help="Extra time on exterior work (site, structure, dry-in)."))
        inputs["congestion_factor"] = float(st.slider("Congestion / stacking of trades", 0.0, 0.30, 0.0, 0.01,
                                                      help="Extra time on interior MEP, energization and "
                                                           "commissioning when trades share space."))
        st.markdown("**Engineering**")
        c1, c2 = st.columns(2)
        inputs["fuel_hours"] = float(c1.number_input("Fuel storage (hours)", 4.0, 168.0, D["fuel_hours"], step=4.0,
                                                     help="On-site diesel at full load."))
        inputs["battery_min"] = float(c2.number_input("UPS battery (minutes)", 1.0, 30.0, D["battery_min"], step=1.0,
                                                      help="Ride-through until generators take the load."))
        c1, c2 = st.columns(2)
        inputs["voltage"] = float(c1.selectbox("Distribution voltage (V)", [415.0, 480.0], 0,
                                               help="Low-voltage three-phase distribution to the racks."))
        inputs["tcs_dT"] = float(c2.number_input("Liquid loop dT (K)", 5.0, 20.0, D["tcs_dT"], step=1.0,
                                                 help="Supply-to-return rise in the rack liquid loop."))
        inputs["power_arch"] = st.selectbox(
            "Power architecture", DV.ARCHITECTURES, key="w_power_arch",
            help="AC to the racks, 800 VDC at the rack (power rack in an AC hall), or 800 VDC across the hall. "
                 "Kyber-class 600 kW racks are designed for native 800 VDC.")
        if inputs["power_arch"] != DV.AC and inputs["delivery_method"] != DX.DSX:
            dcr = float(st.number_input("800 VDC extra cost ($/MW IT, optional; 0 = excluded)", 0.0, 1e8, 0.0,
                                        step=1e4, key="w_dc_rate",
                                        help="Your own unit rate. No cost adder is assumed."))
            inputs["dc_cost_per_mw"] = dcr or None
        st.markdown("**Climate and site checks**")
        inputs["climate_basis"] = st.selectbox(
            "Design weather (ASHRAE 2021)", CLM.BASES, 0, key="w_clim",
            help="Dry-bulb used to choose dry, adiabatic or chiller-assisted heat rejection for 45 C liquid supply.")
        c1, c2 = st.columns(2)
        ap_ = float(c1.number_input("CDU + cooler approach (K, 0 = 9 K)", 0.0, 30.0, 0.0, step=0.5, key="w_appr",
                                    help="4 K across the CDU + 5 K across the dry cooler by default."))
        inputs["cooler_approach_k"] = ap_ or None
        db_ = float(c2.number_input("Design dry-bulb (C, 0 = ASHRAE)", 0.0, 60.0, 0.0, step=0.5, key="w_db",
                                    help="Your own design ambient; 0 uses the ASHRAE station for the location."))
        inputs["design_drybulb_c"] = db_ or None
        c1, c2 = st.columns(2)
        chm = float(c1.number_input("Clear height available (m, 0 = not entered)", 0.0, 30.0, 0.0, step=0.5,
                                    key="w_clear"))
        inputs["clear_height_m"] = chm or None
        sa = float(c2.number_input("Site area available (acres, 0 = not entered)", 0.0, 1e5, 0.0, step=5.0,
                                   key="w_acres"))
        inputs["site_acres"] = sa or None
        c1, c2 = st.columns(2)
        sds = float(c1.number_input("Seismic S_DS (g, 0 = not entered)", 0.0, 3.0, 0.0, step=0.05, key="w_sds",
                                    help="Design short-period spectral acceleration from the ASCE 7 hazard tool."))
        inputs["seismic_sds"] = sds or None
        inputs["risk_category"] = c2.selectbox("Risk category (ASCE 7)", ["II", "III", "IV"], 0, key="w_rc")
        c1, c2 = st.columns(2)
        ub = int(c1.number_input("UPS modules per block (N+1 per block; 0 = 4)", 0, 16, 0, key="w_upsb",
                                 help="Modules per paralleled UPS system. N+1 adds one spare module per block."))
        inputs["ups_block_modules"] = ub or None
        us_ = float(c2.number_input("MV/LV unit substation $ (0 = list-price basis)", 0.0, 5e6, 0.0, step=10_000.0,
                                    key="w_usub",
                                    help="3 MVA transformer + 4,000 A switchboard, equipment only. Default: midpoint "
                                         "of 2026 list prices (about $254k)."))
        inputs["unit_sub_price"] = us_ or None
        st.markdown("**Future-proof horizon**")
        fk = float(st.number_input("Target kW/rack (0 = horizon default)", 0.0, 2000.0, 0.0, step=10.0,
                                   help="Override the horizon's target density."))
        inputs["future_kw"] = fk or None
        fy = int(st.number_input("Year the target racks arrive (0 = default)", 0, 20, 0,
                                 help="Years after ready-for-service. Defaults: 3, 5 or 8 years."))
        inputs["future_year"] = fy or None
        inputs["future_probability"] = st.slider("Probability the target is deployed", 0.1, 1.0, 0.7, 0.05,
                                                 help="Weights the later works (assumption).")
        inputs["spare_utility_pct"] = st.slider("Spare utility capacity", 0.0, 1.0, 0.0, 0.05,
                                                help="Extra MW to reserve for the future target.")

    with st.expander("🤖 AI narrative settings", expanded=False):
        use_ai = st.toggle("Use Nemotron narrative", value=True,
                           help="NVIDIA Nemotron on Nebius Token Factory writes the narrative; numbers come from the model.")
        base_url = st.text_input("Base URL", os.environ.get("NEBIUS_BASE_URL", DEFAULT_BASE_URL),
                                 help="OpenAI-compatible endpoint.")
        model_choice = st.selectbox("Model", SUGGESTED_MODELS + ["Custom..."],
                                    0 if os.environ.get("NEBIUS_MODEL") is None else len(SUGGESTED_MODELS),
                                    help="Nemotron model id.")
        model = (st.text_input("Custom model id", os.environ.get("NEBIUS_MODEL", DEFAULT_MODEL), help="Model id.")
                 if model_choice == "Custom..." else model_choice)
        secrets = get_secrets()
        env_or_secret = resolve_api_key(None, secrets)
        sidebar_key = ""
        if env_or_secret:
            st.success("API key loaded from environment / secrets.")
        else:
            sidebar_key = st.text_input("NEBIUS_API_KEY", type="password",
                                        help="Or set env NEBIUS_API_KEY / .streamlit/secrets.toml")
        api_key = resolve_api_key(sidebar_key, secrets)
        regen = st.button("↻ Regenerate narrative", width="stretch", help="Ask the model again.")

# ----------------------------------------------------------------- engine
V.init_include_state()
inputs["include"] = V.include_from_state()
st.markdown("# ⚡ RackReady AI")
st.markdown('<div class="rr-sub"><b>What this is:</b> a planning model that works backward from the rack to the '
            'cost, the power date and the critical path, from today\'s 135 kW GB300 racks to tomorrow\'s 600 kW.</div>'
            '<div class="rr-dev">Still in progress: an early prototype. Results are indicative, not a quote.</div>',
            unsafe_allow_html=True)
st.markdown(f'<div class="rr-start">{G.START_HERE.replace("**Start here:**", "<b>Start here:</b>")}</div>',
            unsafe_allow_html=True)
@st.cache_data(max_entries=32, show_spinner=False)
def _run_cached(inp: dict):
    """The model is deterministic, so the same inputs reuse the last result (Streamlit cache, returns a copy)."""
    r = E.run_model(inp)
    return r, E.summary_for_llm(r)


try:
    with st.spinner("Calculating design, costs and schedule..."):
        res, payload = _run_cached(inputs)
except Exception as e:  # clear error, never a stack trace
    st.error(f"Could not compute this case: {type(e).__name__}: {e}. Check the inputs (size above zero, "
             "density within 5-1,500 kW/rack) or reload a preset.")
    st.stop()

h = R.headline(res)
badges = [h["platform"], f"{h['kw']:,.0f} kW/rack", f"{h['racks']:,} racks", f"{h['it_mw']:,.1f} MW IT",
          inputs["region"], E.RESILIENCE[inputs["resilience"]].split(" (")[0], f"Horizon: {inputs['horizon']}"]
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
            with st.spinner(f"Asking {model} on Nebius Token Factory..."):
                gen = stream_narrative(payload, api_key, base_url, model)
            text = st.write_stream(esc_stream(gen))
            if isinstance(text, list):
                text = "".join(str(t) for t in text)
            if not text or not str(text).strip():
                raise LLMError("The model returned an empty response.")
            text = str(text).replace("\\$", "$")
            src = f"AI narrative · {model} via Nebius Token Factory"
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
        src = ("Rule-based narrative (add a Nebius key under 🤖 AI narrative settings for Nemotron)"
               if use_ai and not api_key else "Rule-based narrative")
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
report_md = R.markdown_report(res, narrative, narrative_src)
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
        ("🗓️ Schedule & risks", V.tab_schedule), ("📜 Codes & procurement", V.tab_codes),
        ("🏗️ Build & commission", V.tab_build), ("📈 Operations & ROI", V.tab_ops),
        ("📊 Earned value", V.tab_evm),
        ("📚 Assumptions & sources", V.tab_assumptions)]
for tab, (_, view) in zip(st.tabs([t for t, _ in TABS]), TABS):
    with tab:
        view(res)

st.divider()
with st.expander("📘 How it works"):
    st.markdown("""
- **Design first, then cost.** Standard engineering formulas size the power, cooling, fire, water, network and
  land; a per-MW cost basis for the platform prices the build (redundancy, location, contingency, escalation).
- **Greenfield.** Greenfield is one new campus from scratch. Campuses above 250 MW are delivered in phases
  (for example 4 x 250 MW for 1 GW) with staggered energization and a ready-for-IT range per phase.
- **Risk.** A Monte Carlo run gives P50 and P80 cost and ready-for-IT months from the risk register.
- **Liquid above 45 kW/rack.** Air tops out near 30 kW/rack and rear-door coolers near 45 kW; above that every
  design uses direct-to-chip liquid cooling.
- **Future-ready.** For a 5, 10 or 15-year horizon it prices retrofit later vs provisions now vs full future
  build and picks the lowest present cost.
- **One total.** The total is the sum of the ticked cost lines, everywhere: cards, tabs, PDFs, exports, narrative.
- **AI.** Every number comes from the deterministic model; NVIDIA Nemotron on Nebius Token Factory writes the
  narrative, with a rule-based fallback when no key is set.
""")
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
st.caption(esc_md(f"{E.DISCLAIMER} {G.LEGAL} See {G.TERMS_TITLE} above."))
st.caption(esc_md(f"RackReady AI · Built for the Nebius x NVIDIA Global AI Hackathon · MIT License · "
                  f"{G.TRADEMARKS}"))
