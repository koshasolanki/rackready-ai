"""RackReady AI - Streamlit views: summary, tabs and charts."""
from __future__ import annotations

import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from datetime import date

import buildcx as CX
import delivery as DV
import design as DS
import dsx_pod as DX
import codes as CD
import costlines as CL
import engine as E
import evm as EV
import finance as FN
import guide as G
import platforms as PL
import procurement as PR
import report as R
import risk_mc as MC
import schedule_export as SX
import sources_named as SN
from ui_common import AMBER, GREEN, GREY, dark, esc_md, metric

M = 1e6


def _mk(t, **kw):
    return st.markdown(esc_md(t), **kw)


def _cp(t, **kw):
    return st.caption(esc_md(t), **kw)


def _sc(t, **kw):
    return st.success(esc_md(t), **kw)


def _in(t, **kw):
    return st.info(esc_md(t), **kw)


def _df(df: pd.DataFrame, money_cols=None, pct_cols=(), num_cols=(), height=None):
    def safe(pattern):
        return lambda v: pattern.format(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v

    fmt = {}
    for c in df.columns:
        if c in pct_cols:
            fmt[c] = safe("{:.0%}")
        elif "per MW" in str(c) and "$M" in str(c):
            fmt[c] = safe("{:,.2f}")
        elif "$M" in str(c) or (money_cols and c in money_cols):
            fmt[c] = safe("{:,.1f}")
        elif c in num_cols:
            fmt[c] = safe("{:,.0f}")
        elif pd.api.types.is_float_dtype(df[c]):
            fmt[c] = (lambda v: (f"{v:,.0f}" if abs(v) >= 100 or float(v).is_integer() else f"{v:,.2f}")
                      if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else v)
    kw = {"hide_index": True, "width": "stretch"}
    if height:
        kw["height"] = height
    st.dataframe(df.style.format(fmt, na_rep=""), **kw)



# ------------------------------------------------------------------ one look for every tab
def _h(t: str) -> str:
    import html
    return html.escape(str(t)).replace("$", "&#36;")


def head(title, sub=None):
    """Tab headline: one short sentence in plain English."""
    st.markdown(f'<div class="rr-h">{_h(title)}</div>' + (f'<div class="rr-hs">{_h(sub)}</div>' if sub else ""),
                unsafe_allow_html=True)


def crit(text, label="Critical path", kind="crit"):
    """One callout per tab: the thing that matters most."""
    st.markdown(f'<div class="rr-crit rr-{kind}"><b>{_h(label)}</b> · {_h(text)}</div>', unsafe_allow_html=True)


def mrow(items):
    """3-4 big numbers: (label, value, small note)."""
    cols = st.columns(len(items))
    for c, (lab, val, note) in zip(cols, items):
        metric(c, lab, val, note)


def fold(label, expanded=False):
    return st.expander(label, expanded=expanded)

# ------------------------------------------------------------------ summary
def summary(res):
    """Home: what it costs, when power and the first token arrive, what the bottleneck is (5-second read)."""
    h = R.headline(res)
    rec = res["recommendation"]
    b = R.bottleneck(res)
    x = _dsx(res)
    off = len(h["excluded"])
    if h["phases"] > 1:
        rfi = (f"month {h['rfs']:.0f}", f"phase 1 · all {h['phases']} phases " + h["campus_rfs_text"].replace("about ", "")
               .replace(" from start", ""))
    else:
        rfi = (f"month {h['rfs']:.0f}", h["rfs_text"].replace("about ", "").replace(" from start", ""))
    items = [(h["label_total"], R.money(h["total"]),
              f"{R.money(h['per_mw'])}/MW IT · {off} line{'s' if off != 1 else ''} not ticked"),
             ("Utility power on", f"month {b['power_month']:.0f}", "energization starts (best case)")]
    if x:
        S = x["schedule"]
        items.append(("First token (DSX POD)", f"month {S['first_token_month']:.1f}",
                      ("stick-built: " + rfi[0]) if S["lead_given"] else "POD lead time not entered"))
    else:
        items.append(("Ready for IT, phase 1" if h["phases"] > 1 else "Ready for IT", rfi[0], rfi[1]))
    irr = h.get("irr_after_tax")
    items.append(("Payback (incl. IT)", R.yrs(h["payback"]), f"after ready for IT · NPV {R.money(h['npv'])}"
                  + (f" · IRR {irr:.1%} after tax" if irr is not None else "")))
    mrow(items)
    crit(b["text"])
    if x and x["status"] != "Pass":
        dsx_status(x)
    _sc(f"**Verdict: {rec['headline']}.** {rec['detail']}")
    _cp(f"{E.DISCLAIMER} 2026 US dollars. Key design: {R.key_design_line(res)}.")


def init_include_state():
    """Checkbox state for the 'Include in total' list (read by the app before the engine runs)."""
    for k in CL.KEYS:
        st.session_state.setdefault(f"inc_{k}", CL.DEFAULT_INCLUDE[k])


def include_from_state() -> dict:
    return {k: bool(st.session_state.get(f"inc_{k}", CL.DEFAULT_INCLUDE[k])) for k in CL.KEYS}


def cost_checklist(res):
    cl = R.cost_lines(res)
    mw = R.headline(res)["it_mw"]
    _mk("**Tick a line to include it.** Every total in the app, the PDFs, the exports and the narrative is the sum "
        "of the ticked lines.")
    hdr = st.columns([5, 1.4, 1.4, 4])
    for col, t in zip(hdr, ("Include in total", "$M", "$M / MW", "Source type")):
        col.caption(t)
    for r in cl["rows"]:
        c = st.columns([5, 1.4, 1.4, 4])
        c[0].checkbox(r["label"], key=f"inc_{r['key']}")
        c[1].markdown(f"{r['amount'] / M:,.1f}")
        c[2].markdown(f"{r['amount'] / M / mw:,.2f}")
        c[3].caption(esc_md(r["source"]))
    c = st.columns([5, 1.4, 1.4, 4])
    c[0].markdown("**Total project cost (ticked lines)**")
    c[1].markdown(f"**{cl['total'] / M:,.1f}**")
    c[2].markdown(f"**{cl['per_mw'] / M:,.2f}**")
    c[3].caption(esc_md(f"Every line ticked: {R.money(cl['total_all'])} ({R.money(cl['per_mw_all'])}/MW)"))
    _cp("Unticked by default: on-site/bridging power, GPU and server hardware and the AI network fabric (often "
        "bought by the IT owner). Payback still counts IT hardware unless you switch it off in Financial.")


# ------------------------------------------------------------------ costs
def tab_costs(res):
    cl = R.cost_lines(res)
    amt = {r["key"]: r for r in cl["rows"]}
    if res["mode"] == "greenfield":
        d = res["design"]
        head(f"{R.money(cl['total'])} total · {R.money(cl['per_mw'])} per MW IT",
             f"{d['platform']['label']} · {d['racks']:,} racks · {d['it_mw']:,.1f} MW IT · {d['cooling']}"
             + (f" ({E.D2C_NOTE})" if d["cooling_auto"] else ""))
        it_amt = amt["gpu"]["amount"] + amt["fabric"]["amount"]
        it_in = amt["gpu"]["included"] or amt["fabric"]["included"]
        mrow([("Total (ticked lines)", R.money(cl["total"]), f"all lines {R.money(cl['total_all'])}"),
              ("Facility construction", R.money(d["cost"]["facility"]), f"{R.money(d['facility_per_mw'])}/MW"),
              ("GPU + network hardware", R.money(it_amt), "in the total" if it_in else "not in the total"),
              ("Contingency + escalation", R.money(amt["contingency"]["amount"]),
               f"contingency {d['cost']['contingency_pct']:.0%}, applied once")])
        g = R.group_table(res)
        top = g.loc[g["Share"].idxmax()]
        crit(f"{top['Group']} is the largest trade group: {top['Share']:.0%} of the facility "
             f"({R.money(top['$M'] * M)}).", label="Biggest cost driver")
        x = _dsx(res)
        if x:
            dsx_status(x)
        fig = go.Figure(go.Bar(x=g["$M"], y=g["Group"], orientation="h", marker_color=GREEN,
                               text=[f"${v:,.0f}M ({s:.0%})" for v, s in zip(g["$M"], g["Share"])],
                               textposition="auto"))
        fig.update_yaxes(autorange="reversed")
        st.plotly_chart(dark(fig, 340, title="Facility construction by trade group ($M)"), width="stretch")
        with fold("✅ Cost lines: choose what is in the total"):
            cost_checklist(res)
        if x:
            with fold("🧊 NVIDIA DSX POD cost build-up"):
                dsx_cost_section(res)
        with fold("All 22 construction divisions"):
            _df(R.division_table(res), pct_cols=("Share",))
        if d["cost"]["changes"]:
            with fold(f"Changes from the N+1, 48-hour-fuel basis ({len(d['cost']['changes'])})"):
                _cp("Priced from the design counts, +13% soft cost on equipment changes.")
                _df(pd.DataFrame([{"Change": a, "$M": c / M} for a, _, c in d["cost"]["changes"]]))
        with fold("How the facility cost is built (contingency applied once)"):
            _cp(f"Basis: {d['platform']['label']} facility cost {R.money(d['platform']['rate'])}/MW IT "
                f"(range {R.money(d['platform']['low'])}-{R.money(d['platform']['high'])}) in 2026 dollars, N. Virginia, "
                "N+1. The basis already holds general conditions and a 4% contingency, so only the difference to your "
                f"{d['cost']['contingency_pct']:.0%} is added: contingency is counted once. Then the location factor "
                f"{d['cost']['region_factor']:.2f}, owner costs and escalation. The Monte Carlo risk run takes this "
                "contingency out and replaces it with simulated pricing and delay costs, so it is not added twice. "
                "The cost lines split the facility cost (they add back to it exactly) and add spares, racks where the "
                "platform price excludes them, bridging power and IT.")
        return
    cur, f, up = res["current"], res["future"], res["upgrade"]
    head(f"{R.money(cl['total'])} total · {R.money(cl['per_mw'])} per MW IT",
         f"Existing building · {cur['racks']:,} racks · {cur['kw']:.0f} kW/rack today ({cur['cooling']}) vs "
         f"{f['kw']:.0f} kW/rack future-ready ({f['cooling']})")
    mrow([("Total (ticked lines)", R.money(cl["total"]), f"all lines {R.money(cl['total_all'])}"),
          ("Future-ready now (NPV)", R.money(up["npv_a"]), "fit-out for the target now"),
          (f"Retrofit in year {up['year']} (NPV)", R.money(up["npv_b"]), "current now, upgrade later")])
    crit(f"Recommended: {up['recommended']}.", label="Decision")
    sysn = list(f["systems"])
    fig = go.Figure([go.Bar(name="Current", x=sysn, y=[cur["systems"][k] / M for k in sysn], marker_color=GREY),
                     go.Bar(name="Future-ready", x=sysn, y=[f["systems"][k] / M for k in sysn], marker_color=GREEN)])
    st.plotly_chart(dark(fig, 340, barmode="group", title="Fit-out cost by system ($M)"), width="stretch")
    with fold("✅ Cost lines: choose what is in the total"):
        cost_checklist(res)
    with fold("Current vs future-ready: like-for-like construction cost"):
        _df(R.fitout_compare_table(res))
    with fold(f"Build current now, retrofit in year {up['year']}?"):
        _df(pd.DataFrame([
            {"Option": "Future-ready fit-out now", "Day one $M": up["day_one_capex"] / M, "Retrofit $M": 0.0,
             "Downtime $M": 0.0, "NPV $M": up["npv_a"] / M},
            {"Option": f"Current now + retrofit in year {up['year']}", "Day one $M": cur["capex"] / M,
             "Retrofit $M": up["retrofit_capex"] / M, "Downtime $M": up["downtime_cost"] / M, "NPV $M": up["npv_b"] / M}]))
        _cp(f"Retrofit priced at 1.35x new work in a live building, 6% demolition, partial reuse of existing "
            f"systems and {up['downtime_months']} months of lost revenue (assumptions).")
        ca = pd.Series(up["flows_a"]).cumsum() / M
        cb = pd.Series(up["flows_b"]).cumsum() / M
        fig = go.Figure([go.Scatter(y=ca, name="Future-ready now", line_color=GREEN),
                         go.Scatter(y=cb, name="Retrofit later", line_color=AMBER)])
        fig.update_xaxes(title="Year")
        st.plotly_chart(dark(fig, 300, title="Cumulative cash flow incl. IT ($M)"), width="stretch")


# ------------------------------------------------------------------ future-ready
def tab_future(res):
    f = R.horizon(res)
    gf = res["mode"] == "greenfield"
    rows = res["design"]["core_shell"] if gf else []
    now_fail = [r for r in rows if r["Result"] == "Fail"]
    if f.get("active"):
        t = R.future_table(res)
        hit = t[t["Best"] == "✓"]
        best = hit.iloc[0] if len(hit) else t.iloc[0]
        head(f"Best path to {f['target_kw']:,.0f} kW/rack: {f['best']}",
             f"Horizon {f['horizon']} · probability {f['probability']:.0%} (assumption)")
        mrow([("Day-one rack", R.day_one_density(res).split(" about ")[-1].split(";")[0][:24], "today"),
              ("Target rack", f"{f['target_kw']:,.0f} kW", f"about {f['target_racks']:,.0f} racks"),
              ("Best path, present cost", R.money(best["Present cost $M (probability-weighted)"] * M), str(best["Path"])),
              ("Core and shell", f"{len(now_fail)} fail" if gf else "n/a", "must be right now")])
    else:
        head("Future-proofing is off for this case", f["reason"])
        mrow([("Core and shell", f"{len(now_fail)} fail" if gf else "n/a", "must be right now"),
              ("Horizon", "Today only", "pick 5, 10 or 15 years in the sidebar")])
    if now_fail:
        crit(f"{len(now_fail)} core-and-shell item(s) fail for the next racks ("
             + "; ".join(r["Item"].split(" (")[0] for r in now_fail[:2])
             + "). Structure, slab and shell cannot be fixed later.", label="Must be right now")
    elif gf:
        crit("Core and shell carry the next racks; power and cooling can be added later if space is reserved.",
             label="Must be right now", kind="ok")
    _cp(f"Your day-one design: {R.day_one_density(res)}. " + R.ROADMAP_TEXT)
    if f.get("active"):
        fig = go.Figure(go.Bar(x=t["Path"], y=t["Present cost $M (probability-weighted)"],
                               marker_color=[GREEN if b else GREY for b in t["Best"]],
                               text=[f"${v:,.0f}M" for v in t["Present cost $M (probability-weighted)"]],
                               textposition="auto"))
        st.plotly_chart(dark(fig, 300, title="Present cost of getting to the target ($M)"), width="stretch")
    if gf:
        with fold("🏗️ Core and shell: is the building ready for the next racks?", expanded=not f.get("active")):
            core_shell_section(res)
    if not f.get("active"):
        return
    with fold("Paths compared (table)"):
        _mk(f"{f['horizon_text']} **{E.target_sentence(f)}**, same {f['target_mw']:,.1f} MW IT"
            + (f" (+{f['spare_pct']:.0%} spare utility capacity)" if f["spare_pct"] else "") +
            f", about {f['target_racks']:,.0f} racks, {f['target_cooling']}.")
        _df(t)
    with fold("Day one vs future target: what changes"):
        _df(R.compare_table(res), num_cols=("Day one", "Future target"))
    with fold(f"Provisions to build in now ({len(f['provisions'])})"):
        _df(pd.DataFrame([{"Provision": p["provision"], "What": p["what"], "When": p["when"], "Why": p["why"]}
                          for p in f["provisions"]]))
    with fold("Upgrade cost by item and pre-install share"):
        _df(R.future_rows_table(res), pct_cols=("Pre-install share",))
    with fold("Method and assumptions"):
        _cp(f"Facility-only comparison (IT hardware and revenue after the switch are the same on every path). "
            f"Later works escalated at {float(res['inputs'].get('escalation') or 0):.0%}/yr and discounted at 8%; "
            f"weighted by a {f['probability']:.0%} probability that the target is deployed at this site. Retrofit "
            "= 1.35x premium + 6% demolition + 4 months lost margin; provisions = pre-installed share now, the rest "
            "at 1.10x with 1 month lost margin; full build carries 2%/yr upkeep on idle capacity. All are assumptions "
            "you can change in Advanced.")


def core_shell_section(res):
    rows = res["design"]["core_shell"]
    fails = sum(r["Result"] == "Fail" for r in rows)
    _mk("**Core and shell: is the building ready for the next racks?** Day-one design vs Vera Rubin NVL72 and "
        "Kyber NVL144 racks at the same IT MW (announced platforms; rack weights and power are estimates).")
    _df(DV.core_shell_table(rows))
    if fails:
        _cp(f"{fails} 'must be right now' check(s) fail: the day-one structure cannot carry the future racks. "
            "Structure, slab, shell and clear height cannot be fixed later; power equipment and more CDUs can be "
            "added later only if the space is reserved now.")
    _cp("Method: floor live load q = rack weight / rack footprint (psf), the same calculation as the day-one floor "
        "loading. Slab point load = rack weight / 4 casters. CDUs and utility MVA come from the full design run at "
        "each target rack. Pass = the target is within the day-one design value. Clear height is not modeled: "
        "confirm it with the rack maker.")


# ------------------------------------------------------------------ design calcs
def power_arch_section(res):
    pa = res["design"]["power_arch"]
    _mk(f"**Power architecture: {pa['arch']}**")
    for n in pa["notes"]:
        _mk(f"- {n}")
    _df(pd.DataFrame(pa["steps"], columns=["Step", "Calculation"]))
    if pa["warning"]:
        st.warning(esc_md(pa["warning"]))
    _cp(pa["cost_note"])


def tab_design(res):
    options = {}
    gf = res["mode"] == "greenfield"
    if gf:
        options["Day-one design"] = res["design"]["design"]
    else:
        options["Future-ready fit-out"] = res["future"]["design"]
        options["Current racks"] = res["current"]["design"]
    f = R.horizon(res)
    if f.get("active"):
        options[f"Future target ({f['target_kw']:,.0f} kW/rack)"] = f["design_T"]
    v = next(iter(options.values()))["v"]
    head(f"{v['service_mva']:,.0f} MVA utility service · PUE {v['pue']:.2f}",
         "Sized with standard engineering formulas; every step shown below.")
    mrow([("Utility service", f"{v['service_mva']:,.0f} MVA", f"{v.get('main_tx', 0):,} main transformers"
                                                                if v.get("main_tx") else "utility MV service"),
          ("Generators / UPS", f"{v['gens']:,} / {v['ups_modules']:,}", "3 MW gensets / 1 MW UPS modules"),
          ("Cooling", f"{v['cool_tons']:,.0f} tons", f"{v.get('cdus', 0):,} CDUs" if v.get("cdus") else "air"),
          ("Building", f"{v['gross_sf']:,.0f} sf", f"{v['land_acres']:,.1f} acres of land")])
    pa = res["design"]["power_arch"] if gf else None
    x = _dsx(res)
    if pa and pa["warning"]:
        crit(pa["warning"], label="Power")
    elif x:
        fails = [c for c in x["checks"] if c["Result"] == "Fail"]
        crit(f"{len(fails)} of 10 DSX POD site checks fail; "
             f"{sum(c['Result'] in ('Enter', 'Confirm') for c in x['checks'])} need a site value or vendor drawing.",
             label="DSX POD site checks", kind="crit" if fails else "info")
    else:
        crit(f"The {v['service_mva']:,.0f} MVA service sets the transformer order, the longest lead on the job.",
             label="Critical path")
    if x:
        dsx_status(x)
        with fold("🧊 NVIDIA DSX POD: ten site checks", expanded=True):
            dsx_design_section(res)
    if gf:
        with fold(f"⚡ Power architecture: {pa['arch']}"):
            power_arch_section(res)
        clim = res["design"]["design"].get("climate")
        if clim and clim.get("known"):
            with fold(f"🌡️ Heat rejection for this climate: {clim['mode']}"):
                _df(pd.DataFrame([
                    ("Weather station (ASHRAE 2021)", f"{clim['station']} (WMO {clim['wmo']})"),
                    ("Design dry-bulb", f"{clim['design_db_c']:.1f} C ({clim['basis']})"),
                    ("Dry-cooler limit", f"{clim['limit_c']:.0f} C = 45 C supply - {clim['approach_k']:.0f} K approach"),
                    ("Pre-cooled air on the design day", f"{clim['precooled_c']:.1f} C (adiabatic, "
                                                         f"{clim['eta']:.0%} effective, wet-bulb {clim['mcwb_c']:.1f} C)"),
                    ("Hours a year above the dry limit", f"{clim['hours_above_dry']:,.0f} (estimate)"),
                    ("Trim-chiller hours", f"{clim['hours_trim']:,.0f}"),
                    ("WUE from adiabatic water", f"{clim['wue']:.3f} L/kWh (pad bleed-off not included)"),
                ], columns=["Item", "Value"]))
                _cp("Hours are estimated from ASHRAE monthly mean, spread and daily range (checked against the "
                    "0.4/1/2% design points to within about 2x); use hourly weather files for the real design. "
                    "PUE changes only when trim chillers run; dry-cooler fan energy is not climate-adjusted.")
    pick = st.radio("Design case", list(options), horizontal=True, key="design_case",
                    help="Choose which design the calculations below describe.")
    dz = options[pick]
    _cp("Formula, inputs and result for each step, US units with SI alongside. Standard relations: "
        "I = P / (sqrt3 x V x PF), Q = P / (rho x cp x dT), 1 ton = 3.517 kW, PUE as an annual energy ratio. "
        "Rules: no fixed 'IT x 2' sizing, liquid never captures 100%, air sized only for the residual heat.")
    df = R.design_table(dz)
    for sec, g in df.groupby("Section", sort=False):
        with fold(f"{sec} ({len(g)} steps)"):
            _df(g.drop(columns=["Section"]))


# ------------------------------------------------------------------ operations
def tab_ops(res):
    i = res["inputs"]
    if res["mode"] == "greenfield":
        cases = {"Design": res["design"]}
    else:
        cases = {"Future-ready": res["future"], "Current": res["current"]}
    x = next(iter(cases.values()))
    head(f"Payback {R.yrs(x['payback'])} · NPV {R.money(x['npv'])}",
         f"{x['gpus']:,} GPUs at ${x['gpu_price']:.2f}/GPU-hr and {i['utilization']:.0%} utilization")
    mrow([("Revenue, year 1", R.money(x["revenue"]), "GPU rental"),
          ("Operating cost, year 1", R.money(x["opex"]), "energy, staff, upkeep"),
          ("Net, year 1", R.money(x["revenue"] - x["opex"]), "before IT refresh"),
          ("NPV", R.money(x["npv"]), f"payback {R.yrs(x['payback'])}")])
    fin = x.get("finance")
    if fin:
        def _pc(v):
            return f"{v:.1%}" if v is not None else "n/a"
        mrow([("After-tax NPV", R.money(fin["npv_after_tax"]), "discounted to construction start"),
              ("IRR after tax", _pc(fin["irr_after_tax"]), f"pre-tax {_pc(fin['irr_pre_tax'])}"),
              ("Payback from construction start", R.yrs(fin["payback_years_from_ntp"]), "after tax"),
              ("Ready for IT", f"month {fin['rfs_months']:.0f}", "after construction start")])
        with fold("How the after-tax view is worked out (construction draws, tax, IRR)"):
            _cp("Headline NPV and payback above stay on the earlier basis (pre-tax, all investment at ready for IT) "
                "so they compare with earlier versions. This view is " + FN.BASIS_TEXT + ". Land and "
                "interconnection paid at construction start and an even draw are assumptions; tax rate is an input.")
            yrs_ = len(fin["taxes"])
            _df(pd.DataFrame({"Operating year": list(range(1, yrs_ + 1)),
                              "Depreciation $M": [round(v / M, 1) for v in fin["depreciation"]],
                              "Tax $M": [round(v / M, 1) for v in fin["taxes"]]}))
    if res["mode"] == "greenfield":
        rows = E.sensitivity(res)
        if rows:
            r0 = rows[0]
            crit(f"{r0['driver']} moves the return most: NPV {R.money(r0['worse_npv'])} to "
                 f"{R.money(r0['better_npv'])}.", label="Biggest driver")
    fig = go.Figure()
    for (name, x_), colr in zip(cases.items(), (GREEN, GREY)):
        fig.add_trace(go.Scatter(y=pd.Series(x_["cash_flows"]).cumsum() / M, name=name, line_color=colr))
    fig.update_xaxes(title="Year")
    st.plotly_chart(dark(fig, 300, title="Cumulative cash flow incl. IT hardware ($M)"), width="stretch")
    with fold("Operating cost by item"):
        cols = st.columns(len(cases))
        for col, (name, x_) in zip(cols, cases.items()):
            with col:
                _mk(f"**{name}**")
                _df(R.opex_table(x_))
                _mk(f"Revenue year 1 **{R.money(x_['revenue'])}** = {x_['gpus']:,} GPUs x ${x_['gpu_price']:.2f}/GPU-hr x "
                    f"{i['utilization']:.0%} x 8,760 h · Net year 1 **{R.money(x_['revenue'] - x_['opex'])}** · "
                    f"NPV **{R.money(x_['npv'])}** · payback **{R.yrs(x_['payback'])}**")
    if res["mode"] == "greenfield":
        with fold("What moves the return most (sensitivity)"):
            tornado(res)
    with fold("Operations readiness: handover, change control, incident levels, metrics"):
        for k, items in CX.OPS_READINESS.items():
            _mk(f"**{k}**")
            for x_ in items:
                _mk(f"- {x_}")
    with fold("Method and assumptions"):
        _cp(f"Investment at year 0 = facility + IT hardware. GPU rental price change "
            f"{float(i.get('price_change') or 0):+.0%}/yr between refreshes, IT refresh every 5 years at 70% of the "
            "original cost, 8% discount rate (assumptions). Payback counts from ready-for-service, not from the "
            "start of design.")


def tornado(res):
    rows = E.sensitivity(res)
    d = res["design"]
    base = d["npv"] / M
    _mk(f"**What moves the return most** (NPV; one driver at a time, everything else as entered). "
        f"Base NPV {R.money(d['npv'])}, payback {R.yrs(d['payback'])}.")
    rows = list(reversed(rows))   # largest swing at the top
    fig = go.Figure()
    fig.add_trace(go.Bar(y=[r["driver"] for r in rows], x=[r["worse_npv"] / M - base for r in rows], base=base,
                         orientation="h", name="Worse case", marker_color="#E5484D",
                         text=[r["worse_label"] for r in rows], textposition="auto"))
    fig.add_trace(go.Bar(y=[r["driver"] for r in rows], x=[r["better_npv"] / M - base for r in rows], base=base,
                         orientation="h", name="Better case", marker_color=GREEN,
                         text=[r["better_label"] for r in rows], textposition="auto"))
    fig.add_vline(x=base, line_dash="dot", line_color="#DDDDDD")
    fig.update_xaxes(title="NPV ($M)")
    fig = dark(fig, 360, title="ROI sensitivity (tornado): NPV range per driver ($M)", barmode="overlay")
    fig.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.2, x=0), margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(fig, width="stretch")
    with st.expander("Sensitivity table and steps"):
        _df(R.sensitivity_table(res))
        _cp("Steps: (1) run the model as entered (base NPV); (2) move one driver to its worse value and rerun; "
            "(3) move it to its better value and rerun; (4) sort drivers by the NPV swing between (2) and (3). "
            "Construction and hardware cost changes move the year-0 investment and the costs that scale with it.")
    gp = d["gpu_price"]
    rng = E.GPU_CONTRACT_RANGE.get(d["platform"]["name"])
    if rng:
        _cp(f"GPU rental rate in use ${gp:.2f}/GPU-hr. Public 3-year contract range for this platform: "
            f"${rng[0]:.2f}-{rng[1]:.2f}/GPU-hr (Oct 2026); change it in the sidebar under Advanced.")


# ------------------------------------------------------------------ schedule & risks
TRACK_COLOR = {"Pre-construction": GREY, "Build": GREEN, "Waiting": "#E5484D", "Commissioning": AMBER,
               "Closeout": "#5B8DEF", "Later phases": "#8E6BD8"}


def _gantt(S):
    ph = [p for p in S["phases"] if p["kind"] != "milestone"]
    fig = go.Figure()
    for tr, col in TRACK_COLOR.items():
        rows = [p for p in ph if p["track"] == tr]
        if rows:
            fig.add_trace(go.Bar(y=[p["phase"][:60] for p in rows], x=[max(p["dur"], 0.15) for p in rows],
                                 base=[p["start"] for p in rows], orientation="h", name=tr, marker_color=col,
                                 hovertext=[f"months {p['start']:.1f}-{p['end']:.1f}. {p['note']}" for p in rows]))
    for p in S["phases"]:
        if p["kind"] == "milestone":
            fig.add_vline(x=p["start"], line_dash="dot", line_color="#DDDDDD")
            fig.add_annotation(x=p["start"], y=1.02, yref="paper", text=p["phase"].split(" (")[0].split(" /")[0],
                               showarrow=False, font_size=10)
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title="Months from project start")
    return dark(fig, 120 + 26 * len(ph), title="Phase schedule", barmode="overlay")


def phases_section(S, res):
    P = S["phased"]
    _mk(f"**Phased delivery: {P['count']} phases of {P['phase_mw']:,.0f} MW, {P['stagger']:,.0f} months apart.** "
        f"Phase 1 ready for IT {S['range_text']}; full campus {P['campus_range_text']}.")
    _df(R.phase_table(res))
    with st.expander("How the phases are worked out"):
        for n, x in enumerate(P["steps"], 1):
            _mk(f"{n}. {x}")
        _cp("The order-by table and the drivers below are for phase 1. Later phases order the same equipment "
            "the stagger later; the full-campus utility service is reserved from the start.")


@st.cache_data(max_entries=32, show_spinner=False)
def _mc_cached(_res, inputs_key: str, rows: list):
    """5,000-run Monte Carlo, cached on the inputs and the risk table (fixed seed, so results are identical)."""
    return MC.simulate(_res, rows)


def risk_section(res):
    _mk("**Cost and schedule risk (Monte Carlo)**: probability and delay range per active risk. Edit the table to "
        "use your own risk-workshop values.")
    base_rows = MC.risk_rows(res)
    edited = st.data_editor(pd.DataFrame(base_rows), hide_index=True, width="stretch", key="mc_rows",
                            disabled=["Risk", "Uses float"],
                            column_config={"Probability": st.column_config.NumberColumn(min_value=0.0, max_value=1.0,
                                                                                        step=0.05, format="%.2f")})
    rows = edited.to_dict("records") if isinstance(edited, pd.DataFrame) else base_rows
    st.download_button("Download the risk table (CSV)", pd.DataFrame(rows).to_csv(index=False).encode(),
                       "risk_probabilities.csv", "text/csv", key="mc_csv")
    m = _mc_cached(res, json.dumps(res["inputs"], sort_keys=True, default=str), rows)
    c = st.columns(4)
    metric(c[0], "Cost P50", R.money(m["cost_p50"]), f"estimate {R.money(m['base_cost'])}")
    metric(c[1], "Cost P80", R.money(m["cost_p80"]), f"+{R.money(m['cost_p80'] - m['base_cost'])} vs estimate")
    metric(c[2], "Ready for IT P50", f"month {m['rfi_p50']:.0f}", f"central case month {m['base_rfi']:.0f}")
    metric(c[3], "Ready for IT P80", f"month {m['rfi_p80']:.0f}", f"risk delay P80 {m['delay_p80']:.0f} months")
    fig = go.Figure(go.Histogram(x=m["rfi_samples"], nbinsx=40, marker_color=AMBER))
    for q, lab in ((m["rfi_p50"], "P50"), (m["rfi_p80"], "P80")):
        fig.add_vline(x=q, line_dash="dot", line_color="#DDDDDD", annotation_text=lab)
    fig.update_xaxes(title="Ready for IT (months from start)")
    st.plotly_chart(dark(fig, 260, title="Ready for IT: simulated months", showlegend=False), width="stretch")
    _cp(f"Each month of delay adds about {R.money(m['cost_per_month_delay'])} of cost and defers about "
        f"{R.money(m['net_revenue_per_month'])} of net revenue (year-1 revenue less operating cost, per month).")
    with st.expander("How the risk run is worked out"):
        for n, x in enumerate(m["steps"], 1):
            _mk(f"{n}. {x}")
        _df(pd.DataFrame(m["contributions"]))


def export_section(res):
    _mk("**Export the schedule** for scheduling tools (MS Project XML or XER)")
    _cp("Scheduling tools need a calendar start date to place the bars; the app itself stays in months from start.")
    t = date.today()
    first = date(t.year + (t.month == 12), t.month % 12 + 1, 1)
    start = st.date_input("Start date for the export", first, key="sx_start")
    c1, c2 = st.columns(2)
    c1.download_button("⬇ Schedule (MS Project XML)", SX.to_mspdi(res, start), file_name="rackready_schedule.xml",
                       mime="application/xml", width="stretch", key="dl_mspdi",
                       help="Phases, milestones, long-lead procurement and the links between them.")
    c2.download_button("⬇ Schedule (XER)", SX.to_xer(res, start), file_name="rackready_schedule.xer",
                       mime="text/plain", width="stretch", key="dl_xer",
                       help="Same tasks and links in the XER exchange format. Check the import before use.")


def _dsx(res):
    x = res["design"].get("dsx") if res["mode"] == "greenfield" else None
    return x if x and x.get("active") else None


def dsx_status(x):
    if x["status"] == "Fail":
        st.error(esc_md("DSX POD: a site check FAILS. See the ten site checks in Design calculations."))
    elif x["status"] == "Incomplete":
        need = []
        if not x["it"]["complete"]:
            need.append("POD integration price (or an all-in POD price)")
        if not x["schedule"]["lead_given"]:
            need.append("POD lead time")
        _in("DSX POD: almost there. Add " + " and ".join(need) + " under 🧊 DSX POD in the sidebar. No public "
            "figure exists, so nothing is assumed; every other number is already filled in.")


def dsx_design_section(res):
    x = _dsx(res)
    if not x:
        return
    z = x["sizing"]
    _mk(f"**NVIDIA DSX POD** · {z['pods']:,} PODs x {z['racks_per_pod']} racks = {z['racks']:,} racks · "
        f"{z['mw_per_pod']:,.2f} MW per POD · {z['it_mw']:,.1f} MW IT · {x['feed']} · {x['heat']}")
    t = R.dsx_tables(res)
    _mk("**Ten site checks** (core and shell for PODs)")
    _df(t["dsx_pod_site_checks"])
    _cp("Enter, Confirm and Reserve rows need a site value, a vendor drawing or a space reservation. "
        "No value is assumed for them.")


def dsx_cost_section(res):
    x = _dsx(res)
    if not x:
        return
    t = R.dsx_tables(res)
    _mk("**NVIDIA DSX POD cost build-up** (changes to the CSI divisions, today's $, before the location factor)")
    _df(t["dsx_pod_cost_buildup"])
    _cp(f"GPU racks + POD integration (IT line): {R.money(x['it']['total'])}: {x['it']['basis']}.")


def dsx_clock_section(res):
    x = _dsx(res)
    if not x:
        return
    S = x["schedule"]
    _mk("**NVIDIA DSX POD clock (the last mile).** The 14-day install starts only when power, the 800 VDC "
        "conversion, the water loop and the cooler yard are ready.")
    c = st.columns(3)
    metric(c[0], "Site ready", f"month {S['site_month']:.0f}", "best case")
    metric(c[1], "First token", f"month {S['first_token_month']:.1f}", f"{S['saving_months']:+.1f} months vs stick-built")
    metric(c[2], "Last POD running", f"month {S['last_pod_month']:.1f}", f"{S['set_days']:,} crane days")
    _df(R.dsx_tables(res)["dsx_pod_clock"])


def pods_section(res):
    pod = res["design"]["pods"]
    if not pod["active"]:
        return
    _mk(f"**Delivery method: {pod['method']}.** Two clocks: (a) time to a prepared site, (b) pod delivery to first "
        "token.")
    c = st.columns(3)
    metric(c[0], "Prepared site", f"month {pod['site_month']:.0f}", "energization starts (best case)")
    metric(c[1], "Pod delivery to first token", f"{pod['days']:.0f} days", "vendor claim; editable")
    metric(c[2], "First token", f"month {pod['first_token_month']:.0f}",
           f"{pod['saving_months']:+.1f} months vs stick-built")
    if pod["status"] == "Fail":
        st.error(esc_md("Site readiness: FAIL. " + pod["notes"][0]))
    elif pod["status"] == "Incomplete":
        _in(pod["notes"][0])
    for n in pod["notes"][(1 if pod["status"] != "Pass" else 0):]:
        _cp(n)
    _df(pd.DataFrame(pod["steps"], columns=["Step", "Calculation"]))
    _cp(DV.POD_DAYS_NOTE)


def tab_schedule(res):
    S = res["cx"]["schedule"]
    b = R.bottleneck(res)
    gf = res["mode"] == "greenfield"
    x = _dsx(res)
    head(f"Ready for IT {S['range_text']}", f"Critical path: {S['critical_path']}")
    items = [("Utility power on", f"month {b['power_month']:.0f}", "energization starts"),
             ("Ready for IT", f"month {S['sc']:.0f}", S["range_text"].replace("about ", "").replace(" from start", ""))]
    if x:
        items.append(("First token (DSX POD)", f"month {x['schedule']['first_token_month']:.1f}",
                      f"{x['schedule']['saving_months']:+.1f} months vs stick-built"))
    if b["item"]:
        items.append(("Longest lead", f"{b['lead_wk']:,} wk", b["item"].split(" (")[0][:30]))
    mrow(items)
    crit(b["text"])
    st.plotly_chart(_gantt(S), width="stretch")
    if x:
        with fold("🧊 NVIDIA DSX POD clock", expanded=True):
            dsx_clock_section(res)
    if gf and res["design"]["pods"]["active"]:
        with fold("Factory-integrated pods: two clocks", expanded=True):
            pods_section(res)
    if S["phased"]["count"] > 1:
        with fold(f"Phased delivery: {S['phased']['count']} phases", expanded=True):
            phases_section(S, res)
    with fold("What sets the finish"):
        t = R.schedule_table(res["design"]["schedule"] if gf else res["schedule"])
        fig = go.Figure(go.Bar(x=t["Months"], y=t["Driver"], orientation="h",
                               marker_color=[GREEN if c else GREY for c in t["Critical"]],
                               text=[f"{m:.0f} mo" for m in t["Months"]], textposition="auto"))
        st.plotly_chart(dark(fig, 240, title="Completion month if each constraint acted alone"), width="stretch")
        _cp(f"Notice to proceed about month {S['ntp']:.0f}; build {S['build_months']:.1f} months"
            f"{' (auto from MW)' if S['build_months_auto'] else ''}; energization starts about month "
            f"{S['energization']:.0f}; commissioning about month {S['cx_start']:.0f}.")
    with fold("📦 When to order long-lead equipment"):
        _mk("**When to order** (reverse schedule from when each item is needed on site)")
        _df(R.order_by_table(res))
        _cp(f"Chain per item: specification and RFQ {CX.PROCUREMENT['spec_rfq']} wk + bids {CX.PROCUREMENT['bids']} wk + "
            f"award/PO {CX.PROCUREMENT['po']} wk + submittals {CX.SUBMITTAL_WEEKS} wk + quoted lead + "
            f"{CX.PROCUREMENT['staging']} wk staging, plus a {CX.PROCUREMENT['buffer_pct']:.0%} buffer on submittals and "
            "lead. 'Order before NTP' means the PO must be placed before construction starts (owner-direct purchase "
            "or an early-release package). " + CX.TURBINE_NOTE)
    with fold("⚠️ Risk register"):
        _cp("Auto-enabled from your inputs; impact in months. The risk run adds assumed probabilities.")
        show_all = st.toggle("Show inactive risks too", False, key="risk_all")
        _df(R.risk_table(res, active_only=not show_all))
    if gf:
        with fold("🎲 Cost and schedule risk (Monte Carlo P50 / P80)"):
            risk_section(res)
        with fold("⬇ Export the schedule (MS Project XML or XER)"):
            export_section(res)
    with fold("How to avoid delays"):
        _mk("**How to avoid delays**")
        for x_ in G.HOW_TO_AVOID:
            _mk(f"- {x_}")
        _mk("**Common causes of delay and proven fixes (public reporting)**")
        _df(R.delays_table())
    with fold("Long-lead equipment, 2026 ranges"):
        _df(R.long_lead_table())
    with fold("Schedule basis"):
        _cp("Months count from the start (go decision). Range: shortest published lead times with no weather "
            "allowance, to the longest lead times with 10% more weather and productivity allowance. "
            f"Work week {S['overtime_hours']} h (field-work factor {S['overtime_factor']:.2f}), weather "
            f"+{S['weather']:.0%} on exterior work, congestion +{S['congestion']:.0%} on interior work and "
            "commissioning. Overtime does not compress commissioning. Build duration auto-scales with MW when "
            "Build months = 0.")


# ------------------------------------------------------------------ build & commission
def tab_build(res):
    cx = res["cx"]
    T = R.cx_tables(res)
    lb = cx["load_banks"]
    head("Commission in five levels; IT power-on only after a passed IST",
         "L1 factory tests to L5 integrated systems test, with load banks sized from the design.")
    st.warning(esc_md("🛑 " + CX.HARD_STOP))
    mrow([("Halls for IST", f"{lb['halls']}", f"{lb['hall_mw']:,.1f} MW each"),
          ("Liquid load banks / hall", f"{lb['liquid_units_250kw']}", f"{lb['liquid_mw']:,.1f} MW (250 kW units)"),
          ("Air load banks / hall", f"{lb['air_units_1mw']}", f"{lb['air_mw']:,.1f} MW (1 MW units)"),
          ("Generator test", "2 h", "NFPA 110: 30% / 50% / 100%")])
    _mk("**Commissioning levels L1-L5**")
    _df(T["cx_levels"])
    with fold("Load banks: notes"):
        for n in lb["notes"]:
            _mk(f"- {n}")
    with fold("Integrated systems test: failure scenarios"):
        _df(T["ist_scenarios"])
    with fold("Handoff feeds: scope boundary, spec, test, common failure and prevention"):
        _df(T["handoff_feeds"])
    with fold("IT-readiness sequence (30 steps, in order)"):
        _df(T["it_readiness"], height=420)
    with fold(f"QA checklists ({len(CX.CHECKLISTS)})"):
        for k, items in CX.CHECKLISTS.items():
            _mk(f"**{k}**")
            for x in items:
                _mk(f"- [ ] {x}")
    with fold("⬇ Downloads: checklists and commissioning plan"):
        c1, c2, c3 = st.columns(3)
        c1.download_button("⬇ Checklists (PDF)", R.checklist_pdf(res), file_name="rackready_build_checklists.pdf",
                           mime="application/pdf", width="stretch", key="dl_cx_pdf",
                           help="Multi-page field checklist: hard stop, order-by months, L1-L5, IST, feeds, QA lists.")
        md = "\n\n".join([f"# Build & commission: {res['inputs']['project_name']}", CX.HARD_STOP] +
                          [f"## {k.replace('_', ' ').title()}\n\n{v.to_markdown(index=False)}" for k, v in T.items()])
        c2.download_button("⬇ Build & commission (Markdown)", md, file_name="rackready_build_commission.md",
                           mime="text/markdown", width="stretch", key="dl_cx_md")
        c3.download_button("⬇ Checklists (CSV)", T["checklists"].to_csv(index=False),
                           file_name="rackready_checklists.csv", mime="text/csv", width="stretch", key="dl_cx_csv")


# ------------------------------------------------------------------ earned value
def tab_evm(res):
    if res["mode"] != "greenfield":
        _in("Earned value is available for greenfield projects.")
        return
    S = res["cx"]["schedule"]
    head("Earned value: are we on plan and on budget?",
         "Baseline = the ticked cost lines spread over the schedule. Enter progress to see SPI and CPI.")
    base = EV.baseline(res)
    with fold("✏️ Enter progress (status month, % complete, actual cost)"):
        _cp("Enter % complete and actual cost per work package, or upload a CSV in the same layout.")
        c1, c2 = st.columns([1, 2])
        status = float(c1.number_input("Status month (months from start)", 0.0, 240.0,
                                       float(round(min(S["ntp"] + 12, S["sc"]))), step=1.0, key="ev_month"))
        example = c2.toggle("Fill in an illustrative example (10% behind plan, 8% over cost)", False, key="ev_example")
        up = st.file_uploader("Upload progress CSV (optional)", type=["csv"], key="ev_csv")
        df = EV.example_progress(base, status) if example else base
        if up is not None:
            try:
                df = EV.read_csv(up.getvalue())
            except Exception as e:  # plain message, keep the baseline
                st.error(f"Could not read the CSV ({e}). Using the baseline table.")
        st.download_button("⬇ Progress template (CSV)", base.to_csv(index=False), file_name="rackready_progress.csv",
                           mime="text/csv", key="dl_ev_tpl")
        edited = st.data_editor(df, hide_index=True, width="stretch", key=f"ev_rows_{int(example)}_{up is not None}",
                                disabled=["Work package"],
                                column_config={"% complete": st.column_config.NumberColumn(min_value=0.0, max_value=100.0),
                                               "Budget ($)": st.column_config.NumberColumn(format="dollar"),
                                               "Actual cost ($)": st.column_config.NumberColumn(format="dollar")})
    out = EV.compute(edited if isinstance(edited, pd.DataFrame) else df, status)
    T = out["totals"]
    c = st.columns(4)
    metric(c[0], "Planned value (PV)", R.money(T["PV"]), f"budget at completion {R.money(T['BAC'])}")
    metric(c[1], "Earned value (EV)", R.money(T["EV"]), f"actual cost {R.money(T['AC'])}")
    metric(c[2], "SPI / CPI", f"{T['SPI']:.2f} / {T['CPI']:.2f}" if (T["SPI"] and T["CPI"]) else "enter progress",
           "1.00 = on plan; below 1 = behind / over")
    metric(c[3], "Estimate at completion (EAC)", R.money(T["EAC"]) if T["EAC"] else "enter progress",
           f"variance at completion {R.money(T['VAC'])}" if T["VAC"] is not None else "BAC / CPI")
    rows = out["rows"].copy()
    for col in ("BAC", "PV", "EV", "AC", "SV", "CV"):
        rows[col] = rows[col] / M
    for col in ("SPI", "CPI"):
        rows[col] = pd.to_numeric(rows[col], errors="coerce")
    rows = rows.rename(columns={c_: f"{c_} ($M)" for c_ in ("BAC", "PV", "EV", "AC", "SV", "CV")})
    if T["has_progress"] and T["SPI"] and T["CPI"]:
        late, over = T["SPI"] < 1, T["CPI"] < 1
        crit(f"SPI {T['SPI']:.2f}, CPI {T['CPI']:.2f}: " + ("behind plan" if late else "on or ahead of plan") + ", "
             + ("over budget" if over else "on or under budget") + ".", label="Status",
             kind="crit" if (late or over) else "ok")
    with fold("Work packages: PV, EV, AC and variances"):
        _df(rows)
    curve = EV.pv_curve(edited if isinstance(edited, pd.DataFrame) else df, max(S["sc"] + 3, status))
    fig = go.Figure(go.Scatter(x=curve["Month"], y=curve["Planned value ($)"] / M, name="Planned value (baseline)",
                               line_color=GREY))
    if T["has_progress"]:
        fig.add_trace(go.Scatter(x=[status], y=[T["EV"] / M], mode="markers", name="Earned value",
                                 marker=dict(color=GREEN, size=11)))
        fig.add_trace(go.Scatter(x=[status], y=[T["AC"] / M], mode="markers", name="Actual cost",
                                 marker=dict(color="#E5484D", size=11)))
    fig.update_xaxes(title="Months from start")
    st.plotly_chart(dark(fig, 300, title="Baseline S-curve with earned value and actual cost ($M)"), width="stretch")
    with st.expander("Formulas and steps"):
        lines = ["PV = budget x planned % complete at the status month (spread evenly from planned start to finish)",
                 "EV = budget x % complete;  AC = actual cost to date",
                 "SV = EV - PV;  CV = EV - AC;  SPI = EV / PV;  CPI = EV / AC",
                 "EAC = BAC / CPI (cost trend continues);  EAC (schedule pressure) = AC + (BAC - EV) / (CPI x SPI)",
                 "ETC = EAC - AC;  VAC = BAC - EAC;  TCPI = (BAC - EV) / (BAC - AC)"]
        for n, x in enumerate(lines, 1):
            _mk(f"{n}. {x}")
        if T["has_progress"] and T["EAC_cpi_spi"]:
            _cp(f"This status: EAC (CPI x SPI) {R.money(T['EAC_cpi_spi'])}; ETC {R.money(T['ETC'])}; "
                f"TCPI {T['TCPI']:.2f}." if T["TCPI"] else "")


# ------------------------------------------------------------------ assumptions & sources
SOURCES = [
    ("Global data center cost outlooks, 2026 (commercial real-estate advisors)", "Average shell & core about "
     "$11.3M/MW (2026 forecast), AI fit-out can reach $25M/MW; US & Canada greenfield "
     "all-in about $17.6M/MW excluding IT; grid waits above 4 years in primary markets"),
    ("Data center construction cost index, 2026 (cost consultancy)", "US AI-ready builds about 10% above traditional; "
     "the most advanced US AI sites about $14-16 per watt vs a $12.08 US average; North American cost per watt up 13% "
     "in 2026 (global 6%), with 6-10% expected next year"),
    ("Global data center industry survey, 2025", "Average PUE 1.54; sites built in the last 5 years 1.48; sites of 20 MW or more 1.44"),
    ("GB300 NVL72 published specifications (platform and system makers)", "132-140 kW operating, up to 155 kW peak, "
     "about 3,300-3,480 lb, about 90% liquid-cooled"),
    ("Public GPU roadmap and NVIDIA reference architecture, 2025-26", "Vera Rubin NVL72 shipping, up to 227 kW per rack, roughly 4,000 lb; Kyber NVL144 rack with Vera Rubin Ultra about 600 kW (announced; a Jul 2026 analyst report says 2028), 800 VDC "
     "for MW-class racks"),
    ("NVIDIA technical blog, Oct 13, 2025", "800 VDC power distribution in place of 415/480 VAC, for racks beyond 1 MW; "
     "the Kyber rack is designed for 800 VDC"),
    ("NVIDIA technical blog, Mar 16, 2026", "Vera Rubin POD: Vera Rubin NVL72 rack; Vera Rubin Ultra NVL576 = eight MGX "
     "racks; Kyber NVL144 rack; Vera Rubin DSX reference design"),
    ("NVIDIA DSX POD page and GTC DC blog, Dec 1, 2026", "Factory-built containers with seven liquid-cooled Vera Rubin "
     "racks: \"as little as 14 days\" from delivery to running on a prepared site (vendor claim; about six months "
     "for a traditional build, per NVIDIA)"),
    ("US government energy statistics, 2026", "US industrial electricity about 9 cents/kWh"),
    ("2025 transformer supply-chain study and 2026 procurement surveys", "Large power transformers: 128 weeks average (Q2 2025), waitlists about 162 weeks (Oct 2026, planning midpoint); "
     "MV switchgear 52-104 weeks; large diesel gensets 50-110 weeks"),
    ("Public GPU rental trackers, Nov 30, 2026", "Per GPU-hr, spot to on-demand: H100 $1.54-11.06; H200 $2.29-10.60; "
     "B200 $4.09-14.24; GB300 on-demand $15-18. Model defaults use the lowest 3-year commitment price"),
    ("Public GPU contract-price tracker, rows dated Oct 2026", "GB300 3-year contracts about $4.62-7.15/GPU-hr; "
     "GB200 large-cloud 3-year $11.90, neocloud on-demand $10.50"),
    ("US government diesel price survey, week of Nov 30, 2026", "US on-highway diesel about $5.47/gal"),
    ("Power-sector research, Oct 30, 2026", "Virginia grid wait 54 months at best, Ohio 84; heavy-frame gas turbine "
     "waitlist 278 weeks; transformer waitlist 162 weeks; circuit breakers 137 weeks"),
    ("ASHRAE TC 9.9 thermal and liquid cooling guidance", "Recommended inlet 18-27 C for all air classes with "
     "dew-point limits; liquid classes W17-W45 and W+"),
    ("ASHRAE 2021 climatic design conditions (one station per location)", "Design dry-bulb (0.4% and n=20-year "
     "extreme), coincident wet-bulb, monthly means, spreads and daily ranges: heat rejection mode and WUE"),
    ("45 C warm-water chiller-hours analysis and dry-cooler datasheets, 2026", "4 K CDU + 5 K cooler approach (dry "
     "coolers alone to about 36 C); 1,000 kW cooler: 300,000 m3/h with a 10 K air rise"),
    ("Adiabatic pad test white paper", "Saturation efficiency about 74% at 600 fpm (model uses 70%)"),
    ("Analyst rack-price estimates, 2026", "Vera Rubin NVL72 $7.8-9.1M; Kyber (144 GPU packages) about $41.6M (Aug 2026)"),
    ("Reserved GPU list prices, Dec 2026", "GB200 $3.25-3.60 and GB300 $3.50-3.90 per GPU-hr at one seller: the ratio "
     "used to derive the GB200 3-year rate"),
    ("2026 data center delay studies", "Nearly 40% of 2026 projects likely > 3 months late (satellite study); 30-50% "
     "of 2026 capacity at risk of delay: Monte Carlo calibration"),
    ("2026 interconnection planning guide", "Under 1 MW 4-9 months, 1-5 MW 8-18, 5-20 MW 14-30; constrained markets "
     "+50-100%"),
    ("2026 new-equipment list prices", "3,000 kVA pad-mount transformer $79-139k; 4,000 A 480 V switchboard $139-152k"),
    ("US tax code and IRS Publication 946", "21% federal rate; 39-year nonresidential real property; 5-year computers; "
     "80% cap on loss carryforward use"),
    ("ASCE 7-16 Table 11.6-1; 100 kW+ hall design guide", "Seismic design category from S_DS and risk category; at "
     "least 4.5 m clear height"),
    ("US codes and standards (NFPA, ICC, ASHRAE, TIA, BICSI, IEEE, UL, OSHA, EPA)",
     "Latest editions listed in the Codes & procurement tab; the design calculations follow their rules"),
]


def tab_assumptions(res):
    i = res["inputs"]
    ck = R.checks_table(res)
    ok = int((ck["Status"] == "✓ in range").sum()) if len(ck) else 0
    head("Where the numbers come from", "Every value is sourced or labelled as an assumption; change them in the sidebar.")
    cont = float(i["contingency"]) if res["mode"] == "greenfield" else 0.10
    mrow([("Benchmark checks in range", f"{ok} of {len(ck)}", "public ranges"),
          ("Estimate accuracy", "±30–50%", "planning stage"),
          ("Contingency", f"{cont:.0%}", "applied once"),
          ("Public sources", f"{len(SOURCES)}", "plus docs/VERIFICATION.md")])
    crit(f"Contingency is counted once: {cont:.0%} in the estimate (the cost basis already holds 4%, only the "
         "difference is added). The Monte Carlo run replaces it with simulated pricing and delay costs instead of "
         "adding to it.", label="How contingency works", kind="info")
    _mk("**Main assumptions** (change them in the sidebar under Advanced and Financial)")
    x = res["design"] if res["mode"] == "greenfield" else res["future"]
    rows = [("Location factor", f"{E.REGIONS[i['region']]['factor']:.2f} vs N. Virginia", "Market cost indices; assumption"),
            ("Contingency", f"{cont:.0%}", "Planning stage; assumption. Applied once: the cost basis holds 4%, only the difference is added; the Monte Carlo replaces it rather than adding to it"),
            ("Escalation", f"{float(i.get('escalation') or 0):.0%}/yr to construction mid-point", "Assumption; 2026 cost index: North America up 13% this year, 6-10% expected next year"),
            ("Power price", f"${x['power_cost']:.3f}/kWh", "Regional default; US government energy statistics"),
            ("GPU rental", f"${x['gpu_price']:.2f}/GPU-hr at {i['utilization']:.0%} utilization",
             "Mid-market 3-year contract rate; public GB300 contract range $4.62-7.15/GPU-hr (rows dated Oct 2026)"),
            ("Rental price change", f"{float(i.get('price_change') or 0):+.0%}/yr", "Assumption"),
            ("Land", f"${R._land(i):,.0f}/acre", "Indicative powered-land price; assumption"),
            ("Discount rate", "8%", "Assumption"),
            ("GPU rate basis", f"${x['gpu_price']:.2f}/GPU-hr" + (" (your rate)" if i.get("gpu_price") else
                               " (on-demand list)" if i.get("gpu_rate_basis") == E.GPU_BASIS_ONDEMAND else
                               " (3-year contract)"),
             f"{(res['design']['platform'] if res['mode'] == 'greenfield' else res['platform']).get('gpu_hr_label', '')}: "
             f"{(res['design']['platform'] if res['mode'] == 'greenfield' else res['platform']).get('gpu_hr_source', '')}"),
            ("Tax and depreciation", f"{float(i.get('tax_rate') if i.get('tax_rate') is not None else FN.TAX_RATE):.0%}"
                                     " federal, straight-line", FN.BASIS_TEXT),
            ("Monte Carlo probabilities", f"generic values x {MC.CALIBRATION:.2f}", "Calibrated: " + MC.CAL_SOURCE),
            ("UPS N+1", "one spare module per paralleled block of "
                        f"{int(i.get('ups_block_modules') or DS.DEFAULTS['ups_group'])}",
             "Parallel-redundant definition (UPS maker's configuration white paper); block size is an input"),
            ("Cooling rule", "Direct-to-chip liquid above 45 kW/rack", "Air about 30 kW, rear-door about 45 kW practical limits"),
            ("Transformer lead", f"{E.TRANSFORMER_WEEKS} weeks planning midpoint (range 128-210)",
             "Waitlists about 162 weeks (Oct 2026); Q2 2025 average 128 weeks"),
            ("Power architecture", res["design"]["power_arch"]["arch"] if res["mode"] == "greenfield" else "AC",
             DV.ARCH_SOURCE + " No cost adder assumed."),
            ("Pod delivery to first token", f"{float(i.get('pod_days') or DV.POD_DAYS_DEFAULT):.0f} days",
             DV.POD_DAYS_NOTE + " No pod size or price assumed.")]
    _df(pd.DataFrame(rows, columns=["Item", "Value", "Basis"]))
    if res["mode"] == "greenfield":
        _gw, _gk, _gb = E.region_wait(i["region"], res["design"]["it_mw"] if res.get("mode") == "greenfield" else None)
        _cp(f"Months to utility power in use: {float(i['months_to_power']):.0f}. Default for this location: {_gw} months "
            f"({'published' if _gk == 'published' else 'modelled estimate' if _gk == 'estimate' else 'no sourced figure, placeholder'}). {_gb}.")
    rec = res.get("reconciliation")
    if rec:
        with fold("Reconciliation with the published 2026 average ($17.6M/MW all-in, excluding chips/GPUs)"):
            _df(pd.DataFrame([{**r, "$/MW": (f"${r['$/MW'] / 1e6:,.1f}M" if r["$/MW"] is not None else "")} for r in rec]))
    with fold("Benchmark checks: each key result against a public range"):
        _df(ck)
    with fold("🧊 NVIDIA DSX POD: facts vs estimates"):
        _mk("**NVIDIA DSX POD: facts vs estimates** (Sourced = public figure; Estimate = derived, method shown; "
            "Claim = vendor statement; Input = no public basis, you enter it)")
        _df(pd.DataFrame(DX.facts_table()))
    with fold("Estimate accuracy and stage gates 0-7"):
        _cp("±30–50%: " + CX.ESTIMATE_LABEL.split(": ", 1)[1])
        _df(R.cx_tables(res)["stage_gates"])
    with fold("Specification quick reference (current codes and standards)"):
        _df(R.cx_tables(res)["spec_reference"], height=420)
    with fold("Planning notes"):
        for k, items in CX.PLANNING_NOTES.items():
            _mk(f"**{k}**")
            for x_ in items:
                _mk(f"- {x_}")
    with fold("GPU platforms"):
        _df(R.platform_table())
    with fold(f"Public sources ({len(SOURCES)})"):
        for a, b in SOURCES:
            _mk(f"- **{a}**: {b}")
        if SN.SHOW_NAMED_SOURCES:
            _mk("**Citations** (publisher, title, date)")
            for pub, title, when, use, url in SN.NAMED_SOURCES:
                _mk(f"- {pub}, *{title}* ({when}): {use}. {url}")
        _cp("Every number, range and source link: docs/VERIFICATION.md in the repository.")


# ------------------------------------------------------------------ codes & procurement
def tab_codes(res):
    df = R.codes_table()
    proc = R.procurement_table()
    sup = R.supplier_table()
    pre = [x["item"].split(" (")[0] for x in res["cx"]["schedule"]["items"]
           if x["flag"] == "Order before NTP" or x["flag"].startswith(("Critical", "Order now"))]
    head("Codes to follow and what to buy first", "Latest US editions; long-lead packages and verified suppliers.")
    mrow([("Codes and standards", f"{len(df)}", f"{df['Group'].nunique()} groups"),
          ("Long-lead packages", f"{len(proc)}", "US procurement"),
          ("Verified suppliers", f"{len(sup)}", "public sources"),
          ("Order early", f"{len(pre)}", "before NTP or now")])
    if pre:
        crit("Order before construction starts: " + ", ".join(pre[:4]) + ".", label="Buy first")
    _mk("**US procurement: long-lead packages**")
    _df(proc)
    with fold("📜 Codes and standards to follow"):
        _mk("**Codes and standards to follow** (latest US editions, each checked on the publisher's site)")
        _cp(CD.CODES_NOTE)
        for g, grp in df.groupby("Group", sort=False):
            _mk(f"**{g}**")
            _df(grp.drop(columns=["Group"]))
    with fold("Confirm locally"):
        for x in CD.CONFIRM_LOCALLY:
            _mk(f"- [ ] {x}")
    with fold("Tariffs and trade (2026)"):
        _cp(PR.TARIFF_2026)
    with fold("Verified suppliers"):
        _mk("**Verified suppliers** (each backed by a public source; full links in docs/VERIFICATION.md)")
        _in(PR.DISCLAIMER)
        _df(sup.drop(columns=["URL"]))
