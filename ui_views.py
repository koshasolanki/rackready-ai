"""RackReady AI - Streamlit views: summary, tabs and charts."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from datetime import date

import buildcx as CX
import delivery as DV
import dsx_pod as DX
import codes as CD
import costlines as CL
import engine as E
import evm as EV
import guide as G
import new_tech as NT
import platforms as PL
import procurement as PR
import report as R
import token_econ as TK
import twin as TW
import twin_usd as TU
import risk_mc as MC
import schedule_export as SX
import sources_named as SN
from ui_common import AMBER, GREEN, GREY, dark, esc_md, metric, plain, plain_df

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
    ren = {c: plain(c) for c in df.columns}
    df = plain_df(df)
    money_cols = [ren.get(c, c) for c in money_cols] if money_cols else money_cols
    pct_cols = [ren.get(c, c) for c in pct_cols]
    num_cols = [ren.get(c, c) for c in num_cols]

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
    return html.escape(plain(str(t))).replace("$", "&#36;")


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
    return st.expander(plain(label), expanded=expanded)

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
    dev = R.in_development(res)
    ID = dev["label"]
    items = [("Total cost to build", ID if dev["cost"] else R.money(h["total"]),
              "no verified figure yet" if dev["cost"] else
              ("GPUs and servers not included" if off else "every cost line included")),
             ("Cost per megawatt", ID if dev["cost"] else R.money(h["per_mw"]), f"of IT load ({h['it_mw']:,.0f} MW)")]
    if x:
        S = x["schedule"]
        items.append(("First computing (DSX POD)", ID if dev["first"] else f"month {S['first_token_month']:.0f}",
                      f"built on site: {rfi[0]}"))
    else:
        items.append(("Ready to run, phase 1" if h["phases"] > 1 else "Ready to run", rfi[0], f"{rfi[1]} from start"))
    c = h.get("contract") or {}
    if dev["returns"] or not c.get("recovered_3yr"):
        items.append(("Earned back in a 3-year contract", ID, "no verified figure yet"))
    else:
        items.append(("Earned back in a 3-year contract", f"{c['recovered_3yr']:.0%} of the cost",
                      f"at ${c['rate']:.2f} per GPU-hour, every GPU contracted"))
    mrow(items)
    if dev["items"]:
        _cp("In development, not counted in these numbers until a verified figure exists: "
            + "; ".join((a[0].lower() + a[1:]) if a[1:2].islower() else a for a, _b in dev["items"]) + ".")
    if not dev["returns"] and c.get("rate_3yr"):
        _sc(f"**To earn back the full cost within a 3-year contract, the rental price needs to be about "
            f"${c['rate_3yr']:.2f} per GPU-hour; the published 3-year price today is ${c['rate']:.2f}.**")
    with fold("Why these numbers"):
        _mk(f"Day-one design: {R.key_design_line(res)}.")
        returns_drivers(res)
        crit(b["text"])
        if x and x["status"] != "Pass":
            dsx_status(x)
        benchmark_view(res)
        _mk("**Under research** (not shown and not counted until a published source exists)")
        for a_, b_ in dev["research"]:
            _mk(f"- {a_}: {b_}.")
        _cp(f"Utility power on at month {b['power_month']:.0f}. 2026 US dollars. Earned back = 3 years of rental "
            f"revenue less energy, published operating costs and overhead, divided by the full cost including GPUs, "
            f"for {E.CONTRACT_SCENARIO}.")
    _cp(E.DISCLAIMER)
    _cp(G.NOTICE_SHORT)   # one quiet legal line under the headline results


def benchmark_view(res):
    """How the cost per megawatt compares with the two published benchmarks, step by step."""
    b = R.benchmark_bridge(res)
    if not b or R.in_development(res)["cost"]:
        return
    _mk(f"**How {R.money(b['total'])} per megawatt compares with published benchmarks** (no GPUs in either)")
    for key in ("bernstein", "cw"):
        rows = [{"Step": a, "$M per MW": f"{v / M:+,.2f}" if i not in (0,) and not a.startswith("Same scope")
                 else f"{v / M:,.2f}"} for i, (a, v) in enumerate(b[key])]
        rows.append({"Step": "This project", "$M per MW": f"{b['total'] / M:,.2f}"})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    lo, hi = b["cw_range"]
    _cp(f"On the same scope this project is {b['same_scope_pct']:+.0%} against the investment-bank figure. In 2026 "
        f"dollars it is {R.money(b['ours_2026'])} per megawatt, inside the industry benchmark's "
        f"{R.money(lo)}-{R.money(hi)} range. "
        "The rest of the gap to the investment-bank figure is contingency and cost growth while the site "
        "waits for power. Both benchmarks are published industry figures.")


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
    if R.in_development(res)["cost"]:
        _in("The headline cost is in development for this case (no verified figure). The lines below are working "
            "estimates for planning conversations only; they are not shown in the headline, the summary PDF or "
            "the narrative.")
    cl = R.cost_lines(res)
    amt = {r["key"]: r for r in cl["rows"]}
    if res["mode"] == "greenfield":
        d = res["design"]
        head(f"{R.money(cl['total'])} total · {R.money(cl['per_mw'])} per MW IT",
             f"{d['platform']['label']} · {d['racks']:,} racks · {d['it_mw']:,.1f} MW IT · {d['cooling']}"
             + (" cooling (picked automatically above 45 kW/rack)" if d["cooling_auto"] else ""))
        it_amt = amt["gpu"]["amount"] + amt["fabric"]["amount"]
        it_in = amt["gpu"]["included"] or amt["fabric"]["included"]
        _cost_dev = R.in_development(res)["cost"]
        mrow([("Total (ticked lines)", R.money(cl["total"]),
               (f"planning assumption · all lines {R.money(cl['total_all'])}" if _cost_dev else f"all lines {R.money(cl['total_all'])}")),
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
        head(f"Getting ready for {f['target_kw']:,.0f} kW racks", f"Horizon {f['horizon']}")
        mrow([("Day-one rack", R.day_one_density(res).split(" about ")[-1].split(";")[0][:24], "today"),
              ("Target rack", f"{f['target_kw']:,.0f} kW", "announced specification"),
              ("Cost of each path", R.UNDER_RESEARCH, "no published price for 600 kW racks"),
              ("Core and shell", f"{len(now_fail)} fail" if gf else "n/a", "future rack check · must be right now")])
    else:
        head("Future-proofing is off for this case", f["reason"])
        mrow([("Core and shell", f"{len(now_fail)} fail" if gf else "n/a", "future rack check · must be right now"),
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
        _in("**Under research:** the cost of building now vs retrofitting later. It depends on announced 600 kW "
            "racks with no published price and on a discount rate, so no path cost or 'best path' is shown. The "
            "provisions below are design guidance from the announced rack specifications.")
    if gf:
        with fold("🏗️ Core and shell: is the building ready for the next racks?", expanded=not f.get("active")):
            core_shell_section(res)
    with fold("⚡ New technologies: pricing and notes (2027 power, cooling & modular blocks)", expanded=True):
        new_tech_section(res)
    if not f.get("active"):
        return
    with fold("Day one vs future target: what changes"):
        _df(R.compare_table(res), num_cols=("Day one", "Future target"))
    with fold(f"Provisions to build in now ({len(f['provisions'])})"):
        _df(pd.DataFrame([{"Provision": p["provision"], "What": p["what"], "When": p["when"], "Why": p["why"]}
                          for p in f["provisions"]]))


def new_tech_section(res):
    _cp(NT.NEW_TECH_NOTE)
    _df(R.new_tech_table(res))


def energy_2027_section(res):
    i = res["inputs"]
    if i.get("power_stress_2027"):
        pc = res["design"]["power_cost"] if res["mode"] == "greenfield" else res["future"]["power_cost"]
        _in(f"**2027 capacity & tariff stress test is ON (+1.5¢/kWh):** effective power price is now "
            f"${pc:.3f}/kWh (untick in the sidebar to return to the base rate).")
    with fold(f"⚡ {NT.ENERGY_2027_TITLE}", expanded=bool(i.get("power_stress_2027"))):
        _cp(NT.ENERGY_2027_SUMMARY)
        for b in NT.ENERGY_2027_BULLETS:
            _mk(f"- {b}")


def core_shell_section(res):
    rows = res["design"]["core_shell"]
    fails = sum(r["Result"] == "Fail" for r in rows)
    _mk("**Core and shell: is the building ready for the next racks?** Day-one design vs Vera Rubin NVL72 "
        "(shipping) and Kyber NVL144 (announced; its rack weight and power are estimates) at the same IT MW.")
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
          (("Generators", f"{v['gens']:,}", "3 MW generators; no UPS for the GPU racks (NVIDIA DSX design)")
           if gf and DX.no_rack_ups(res["inputs"]) else
           ("Generators / UPS", f"{v['gens']:,} / {v['ups_modules']:,}", "3 MW generators / 1 MW battery backup modules")),
          ("Cooling", f"{v['cool_tons']:,.0f} tons", f"{v.get('cdus', 0):,} CDUs" if v.get("cdus") else "air"),
          ("Building", f"{v['gross_sf']:,.0f} sf", f"{v['land_acres']:,.1f} acres of land")])
    pa = res["design"]["power_arch"] if gf else None
    x = _dsx(res)
    if pa and pa["warning"]:
        crit(pa["warning"], label="Power")
    elif x:
        fails = [c for c in x["checks"] if c["Result"] == "Fail"]
        crit(f"{len(fails)} of 10 DSX POD site checks fail; "
             f"{sum(c['Result'] in ('Site requirement', 'Vendor to supply') for c in x['checks'])} are site requirements or vendor items.",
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
    pick = st.radio("Design case", list(options), horizontal=True, key="design_case",
                    help="Choose which design the calculations below describe.")
    dz = options[pick]
    _cp("Formula, inputs and result for each step, US units with SI alongside. Standard relations: "
        "I = P / (sqrt3 x V x PF), Q = P / (rho x cp x dT), 1 ton = 3.517 kW, PUE as an annual energy ratio. "
        "Rules: no fixed 'IT x 2' sizing, air sized only for the residual heat; "
        + ("in a DSX POD the Vera Rubin racks are 100% liquid-cooled (NVIDIA), so no rack heat goes to room air."
           if _dsx(res) else "liquid never captures 100% in a stick-built hall."))
    if _dsx(res) and DX.no_rack_ups(res["inputs"]):
        _cp("DSX POD: NVIDIA's DSX facilities design provides no UPS for the GPU racks (\"Not provided for primary "
            "GPU compute loads\"). The UPS steps below (modules and battery energy) are the stick-built basis that the 800 VDC "
            "conversion line takes out of the cost; they are not built or counted for the POD.")
    df = R.design_table(dz)
    for sec, g in df.groupby("Section", sort=False):
        with fold(f"{sec} ({len(g)} steps)"):
            _df(g.drop(columns=["Section"]))


# ------------------------------------------------------------------ 3D campus
def tab_twin(res):
    campus, zoom, sc = TW.figures(res)
    if not sc["active"]:
        _in(sc["why"])
        return
    c = sc["counts"]
    if sc["dsx"]:
        head(f"{c['pods']:,} DSX PODs · {c['racks']:,} {sc['platform']} racks",
             f"{TW.SCHEMATIC}. DSX POD is in development.")
    else:
        head(f"{c['racks']:,} {sc['platform']} racks in {c['rows']:,} rows",
             f"{TW.SCHEMATIC}. Updates with every input.")
    v = res["design"]["design"]["v"]
    mrow([("Generators", f"{c['gens']:,}", f"{v['fuel_gal']:,.0f} gallons of fuel"),
          ("Main transformers", f"{c.get('main_tx', 0):,}" if c.get("main_tx") else "Utility service",
           f"{v['service_mva']:,.0f} MVA service"),
          ("Cooling", f"{c['cdus']:,} coolant units" if c.get("cdus") else "Air and chilled water",
           f"{v['reject_kw'] / 1000:,.0f} MW of heat to reject"),
          ("Site", f"{v['land_acres']:,.1f} acres", f"{sc['building_sf']:,.0f} sq ft building")])
    st.plotly_chart(campus, width="stretch", config={"displaylogo": False}, key="twin_campus")
    _cp(sc["note"] + " Drag to turn, scroll to zoom, hover for details; click a legend item to hide it.")
    for n in (sc["phases_note"], sc["pods_note"]):
        if n:
            _cp(n)
    with fold(f"🔎 {sc['close']['title']}", expanded=False):
        st.plotly_chart(zoom, width="stretch", config={"displaylogo": False}, key="twin_zoom")
        _cp("Rack footprints are true size; spacing between rows and PODs is illustrative.")
    with fold("📏 What is drawn and where each size comes from"):
        _df(pd.DataFrame(TW.table(sc)))
    usd = TU.build(res)
    if usd:
        st.download_button("⬇️ Download 3D model (OpenUSD)", data=usd, file_name=TU.FILE_NAME, mime="text/plain",
                           key="twin_usd", help="The same campus as an OpenUSD file, the 3D format NVIDIA Omniverse "
                           "opens. Same counts, with the schematic and In development labels inside.")
        _cp("The file is the same schematic as above: not to scale, and anything marked In development stays marked.")


# ------------------------------------------------------------------ operations
def _pct(v):
    return R.UNDER_RESEARCH if v is None else f"{v:.0%}"


def _yrs_simple(v):
    return "does not earn it back" if v is None else f"{v:,.1f} years"


def returns_drivers(res):
    """How the money is made, from sourced inputs only: the 3-year contract scenario, side by side."""
    dev = R.in_development(res)
    x = res["design"] if res["mode"] == "greenfield" else res["future"]
    c = x.get("contract") or {}
    if dev["returns"] or not c:
        _in(f"Returns: {dev['label']} for this case.")
        return
    rows = []
    if x.get("basis") == "gpu":
        rows.append(("Renting GPUs at the published 3-year price", f"${c['rate']:.2f} per GPU-hour", R.money(c["net"]),
                     _pct(c["recovered_3yr"]), _yrs_simple(c["years_to_recover"])))
        tc = (x.get("token") or {}).get("contract")
        if tc:
            rows.append(("Selling tokens (benchmark ceiling)", f"${tc['rate']:.2f} per GPU-hour", R.money(tc["net"]),
                         _pct(tc["recovered_3yr"]), _yrs_simple(tc["years_to_recover"])))
        elif x.get("token"):
            rows.append(("Selling tokens", R.IN_DEV, R.IN_DEV, R.IN_DEV, R.IN_DEV))
    L = x.get("lease") or {}
    if L:
        rows.append(("Facility only, leased to a GPU tenant", f"${L['rate']:,.2f} per kW per month",
                     R.money(c["lease_net"]), "(facility cost only)", _yrs_simple(c["lease_years_to_recover"])))
    _df(pd.DataFrame(rows, columns=["How the money is made", "Price", "Net per year", "Earned back in 3 years",
                                    "Years to earn back the cost (simple)"]))
    if x.get("basis") == "gpu" and c.get("rate_3yr"):
        _mk(f"**What has to be true:** about **${c['rate_3yr']:.2f}** per GPU-hour to earn back the full cost within a "
            f"3-year contract, or **${c['rate_5yr']:.2f}** if one price held for the 5-year hardware life, against "
            f"${c['rate']:.2f} published today.")
    _cp(f"Scenario: {E.CONTRACT_SCENARIO}. Net per year = revenue less energy (IT load x power usage effectiveness x "
        f"8,760 hours x power price), published operating costs per megawatt (14 May 2026) and "
        f"{E.OVERHEAD_PCT:.1%} overhead (published results of a public GPU cloud). Simple years = cost / net per year, "
        "no discounting. "
        f"Lease: {L.get('source', '')}; the tenant pays the electricity.")


def contract_drivers_view(res):
    rows = E.contract_drivers(res)
    if not rows:
        return
    _mk("**What moves the return most** (share of the full cost earned back in a 3-year contract, published ranges only)")
    _df(pd.DataFrame([(r["driver"], f"{r['worse_label']}: {_pct(r['worse'])}", f"{r['better_label']}: {_pct(r['better'])}",
                       r["range"]) for r in rows], columns=["Driver", "Higher cost / lower price", "Lower cost / higher price",
                                                             "Range used"]))


def token_view(res):
    """Token economics for every platform: tokens per second, per megawatt, revenue per GPU-hour (sourced)."""
    d = res["design"]
    t = d.get("token")
    if not t:
        return
    if t["status"] == TK.IN_DEVELOPMENT:
        _cp(f"Token view in development for this platform: {t['why']}")
    with fold("Token economics: method, sources and every platform"):
        _mk("**Why tokens and rental differ.** The token view assumes every GPU serves one popular open model at the "
            "benchmark's measured speed and today's median list price. That is a ceiling: real demand, model mix, "
            "longer prompts and falling token prices sit between it and the rental price, which is what the market "
            "pays today for a GPU-hour with that risk passed to the renter.")
        rows = []
        for k, p in PL.PLATFORMS.items():
            g = TK.per_gpu(k)
            if g:
                rows.append((p["label"], f"{g['tps']:,}", f"{g['tps'] * p['gpus'] / (p['kw'] / 1000) / 1e6:,.2f} million",
                             f"${g['usd_per_gpu_hr']:.2f}", f"${p['gpu_hr']:.2f}", g["dates"]))
            else:
                rows.append((p["label"], TK.IN_DEVELOPMENT, TK.IN_DEVELOPMENT, TK.IN_DEVELOPMENT,
                             f"${p['gpu_hr']:.2f}" if p.get("status") == "shipping" else TK.IN_DEVELOPMENT,
                             TK.WHY_NOT.get(k, "")))
        _df(pd.DataFrame(rows, columns=["Platform", "Tokens per second per GPU", "Tokens per second per megawatt of IT",
                                        "Token revenue per GPU-hour", "Rental price per GPU-hour", "Run dates / note"]))
        # Throughput source: SemiAnalysis InferenceX; price source: OpenRouter (see docs/VERIFICATION.md)
        _cp("NVIDIA's GTC DC blog (1 Dec 2026) cites up to 10x tokens per megawatt for Vera Rubin versus Grace Blackwell "
            "(per announced reference). On the shared benchmark above, measured Grace Blackwell throughput is 3.64 million "
            "tokens per second per megawatt (GB200 NVL72) and 3.24 million (GB300 NVL72); Vera Rubin stays In development "
            "until an independent like-for-like run is published.")
        _cp(f"Throughput: published inference benchmark runs, {TK.WORKLOAD} (read 2 Dec 2026). "
            f"Price: {TK.PRICE_NOTE}. Token revenue per GPU-hour = tokens per second x 3,600 x "
            "price per million / 1,000,000.")


def tab_ops(res):
    i = res["inputs"]
    x = res["design"] if res["mode"] == "greenfield" else res["future"]
    dev = R.in_development(res)
    if dev["returns"]:
        _in(f"Returns are {dev['label'].lower()} for this case: "
            + "; ".join(f"{a} ({b})" for a, b in dev["items"] + [r for r in dev["research"][:1]]) + ".")
        return
    c = x.get("contract") or {}
    head(f"Earned back in a 3-year contract: {_pct(c.get('recovered_3yr'))} of the full cost",
         f"{x['gpus']:,} GPUs at ${c.get('rate', 0):.2f} per GPU-hour, every GPU contracted")
    mrow([("Revenue per year", R.money(c["revenue"]), "fully contracted"),
          ("Energy per year", R.money(c["energy"]), "full power, published price"),
          ("Other operating costs", R.money(c["fixed"] + c["overhead"]), "published rates"),
          ("Net per year", R.money(c["net"]), "before any hardware refresh")])
    energy_2027_section(res)
    returns_drivers(res)
    if x.get("basis") == "gpu":
        _cp("Market context (Dec 2026): hourly and short-term GPU rental rates rose through late 2026 "
            "(daily public tracker medians on 21 Dec 2026: H100 $3.92/hr hourly / $3.14 mixed-term contract, "
            "H200 $4.59 / $3.74, B200 $8.50 / $5.11, GB200 $13.77 hourly, GB300 $18.00 / $6.84). "
            "For Vera Rubin, public short-term reserved blocks launched 1 Dec 2026 at $28.93 per GPU-hour "
            "(72-GPU server, Northern Virginia) and $25.83 (8-GPU node, Oregon; previous-generation B300 $16.15 on "
            "the same scheme). Published 3-year reserved medians are unchanged as of 21 Dec 2026, so the model "
            "keeps its 3-year reserved basis; override the rental rate in the sidebar to test higher short-term pricing.")
    if res["mode"] == "greenfield":
        token_view(res)
        contract_drivers_view(res)
    with fold("Operating cost by item (published rates)"):
        rows = [("Energy: IT load x power usage effectiveness x 8,760 h x power price", R.money(c["energy"]))]
        rows += [(f"{k} (${per:,.0f} per MW of IT a year)", R.money(per * x["it_mw"])) for k, per in E.OPEX_PER_MW.items()]
        rows.append((f"Cloud operations overhead ({E.OVERHEAD_PCT:.1%} of revenue)", R.money(c["overhead"])))
        rows.append(("Insurance", R.UNDER_RESEARCH))
        _df(pd.DataFrame(rows, columns=["Item", "Per year"]))
        _cp("Operating costs: published figures per MW of IT (14 May 2026). Overhead: published 2025 results of a "
            "public GPU cloud (26 Feb 2026). Insurance is not in the published "
            "model, so it is under research and not counted.")
    _in("**Under research:** payback and value over 10 years. They depend on rental prices after the 3-year "
        "contract, the price of the next hardware refresh and a discount rate, none of which is published.")
    with fold("Operations readiness: handover, change control, incident levels, metrics"):
        for k, items in CX.OPS_READINESS.items():
            _mk(f"**{k}**")
            for x_ in items:
                _mk(f"- {x_}")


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


def risk_section(res):
    _mk("**Cost and schedule risk (Monte Carlo)**: probability and delay range per active risk. Edit the table to "
        "use your own risk-workshop values.")
    base_rows = [{**r, "Risk": plain(r["Risk"])} for r in MC.risk_rows(res)]
    edited = st.data_editor(pd.DataFrame(base_rows), hide_index=True, width="stretch", key="mc_rows",
                            disabled=["Risk", "Uses float"],
                            column_config={"Probability": st.column_config.NumberColumn(min_value=0.0, max_value=1.0,
                                                                                        step=0.05, format="%.2f")})
    rows = edited.to_dict("records") if isinstance(edited, pd.DataFrame) else base_rows
    st.download_button("Download the risk table (CSV)", pd.DataFrame(rows).to_csv(index=False).encode(),
                       "risk_probabilities.csv", "text/csv", key="mc_csv")
    own = any(abs(float(a.get("Probability") or 0) - float(b.get("Probability") or 0)) > 1e-9
              for a, b in zip(rows, base_rows))
    if not own:
        _in("**Under research:** the starting probabilities in this table are planning placeholders with no published "
            "source, so no simulated cost or date is shown. The delay ranges come from the public evidence listed in "
            "the docs. With your own risk-workshop probabilities in the table, the run shows its results here.")
        return
    m = MC.simulate(res, rows)
    c = st.columns(4)
    metric(c[0], "Cost, likely", R.money(m["cost_p50"]), f"main estimate {R.money(m['base_cost'])}")
    metric(c[1], "Cost, cautious", R.money(m["cost_p80"]), f"+{R.money(m['cost_p80'] - m['base_cost'])} vs main estimate")
    metric(c[2], "Ready for IT, likely", f"month {m['rfi_p50']:.0f}", f"main schedule month {m['base_rfi']:.0f}")
    metric(c[3], "Ready for IT, cautious", f"month {m['rfi_p80']:.0f}", f"risk delay up to {m['delay_p80']:.0f} months")
    _cp("These four numbers include the risk events below; the main estimate and schedule elsewhere in the app "
        "assume none of them happen. Likely: half of the 5,000 simulated outcomes come out lower. Cautious: 8 in 10 "
        "chance it won't be exceeded.")
    fig = go.Figure(go.Histogram(x=m["rfi_samples"], nbinsx=40, marker_color=AMBER))
    for q, lab in ((m["rfi_p50"], "Likely"), (m["rfi_p80"], "Cautious")):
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
    _mk("**Export the schedule** for scheduling software (XML or XER file)")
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
    elif (x["status"] == "Incomplete" or x["it"].get("assumed") or x["schedule"].get("lead_assumed")):
        _in("DSX POD is in development: there is no public pricing or lead time yet, so its total cost, payback and "
            "first-computing date show In development. The site scope it replaces is worked out from NVIDIA's "
            "published POD contents.")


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
    _cp("Site requirement: what the site survey must show (the app works out the number). Vendor to supply: a drawing "
        "or rating from the POD maker. Planned: the schedule finishes it before the first POD.")


def dsx_cost_section(res):
    x = _dsx(res)
    if not x:
        return
    t = R.dsx_tables(res)
    _mk("**What the POD includes, and what the site still provides**")
    _df(pd.DataFrame(DX.SCOPE, columns=["Item", "Scope", "Basis"]))
    _cp("Source: " + DX.SCOPE_SOURCE + ". Items included in the POD are taken out of the site cost and added back "
        "as POD factory integration, so nothing is counted twice.")
    _mk("**NVIDIA DSX POD cost changes** (today's dollars, before the location factor)")
    _df(t["dsx_pod_cost_buildup"])
    _cp(f"GPU racks (IT line): {R.money(x['it']['total'])}: {x['it']['basis']}.")
    b = t.get("dsx_pod_bridge")
    if b is not None and not b.empty:
        _mk("**From stick-built to DSX POD, step by step** (same inputs; rows add up to the DSX POD total)")
        _df(b)
        _cp("Until a POD maker publishes a price, the factory is assumed to cost the same as the site work it replaces, "
            "so moving work into the POD does not lower the total. NVIDIA: the POD \"changes where integration occurs. "
            "It does not eliminate the supporting facility infrastructure.\"")


def dsx_clock_section(res):
    x = _dsx(res)
    if not x:
        return
    S = x["schedule"]
    _mk("**NVIDIA DSX POD clock (the last mile).** The 14-day install starts only when power, the 800 VDC "
        "conversion, the water loop and the cooler yard are ready.")
    _sched_dev = R.in_development(res)["first"]
    if _sched_dev:
        _cp("Planning assumption: the months below assume PODs are on site when utility power arrives. "
            "Headline first computing stays In development until you enter a vendor POD lead time.")
    c = st.columns(3)
    metric(c[0], "Site ready", f"month {S['site_month']:.0f}", "best case")
    metric(c[1], "First token", f"month {S['first_token_month']:.1f}",
           ("planning assumption · " if _sched_dev else "") + f"{S['saving_months']:+.1f} months vs stick-built")
    metric(c[2], "Last POD running", f"month {S['last_pod_month']:.1f}",
           ("planning assumption · " if _sched_dev else "") + f"{S['set_days']:,} crane days")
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
    elif pod["status"] in ("Incomplete", "Planned"):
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
        _sdev = R.in_development(res)["first"]
        items.append(("First token (DSX POD)", f"month {x['schedule']['first_token_month']:.1f}",
                      ("planning assumption · " if _sdev else "") + f"{x['schedule']['saving_months']:+.1f} months vs stick-built"))
    if b["item"]:
        items.append(("Longest lead", f"{b['lead_wk']:,} wk", b["item"].split(" (")[0][:30]))
    mrow(items)
    crit(b["text"])
    with fold("⚡ 2027 grid queues & bring-your-own-power lead times"):
        _cp("Heavy-frame natural gas turbines are backlogged into 2029-2031, pushing 2027 bridge builds toward "
            "solid-oxide fuel cells (months to ~1 year) or aeroderivative turbines (~18-24 months) paired with "
            "4-hour battery storage. Small modular nuclear reactors remain a 2030s option. Texas resumed large-load "
            "interconnection processing under stricter curtailment and voltage ride-through rules, and Dublin grid "
            "connections remain effectively paused until 2028. See Future-ready for verified public pricing and notes.")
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
        with fold("🎲 Cost and schedule risk: likely and cautious outcomes"):
            risk_section(res)
        with fold("⬇ Export the schedule (file for scheduling software)"):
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
    mr = EV.management_reserve(res)
    if mr:
        _cp(f"Planning contingency {R.money(mr)} is held outside the baseline as management reserve: it earns no value "
            "until it is released into a work package (standard earned value practice).")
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
        df = df.assign(**{"Work package": df["Work package"].map(plain)})
        edited = st.data_editor(df, hide_index=True, width="stretch", key=f"ev_rows_{int(example)}_{up is not None}",
                                disabled=["Work package"],
                                column_config={"% complete": st.column_config.NumberColumn(min_value=0.0, max_value=100.0),
                                               "Budget ($)": st.column_config.NumberColumn(format="dollar"),
                                               "Actual cost ($)": st.column_config.NumberColumn(format="dollar")})
    out = EV.compute(edited if isinstance(edited, pd.DataFrame) else df, status)
    T = out["totals"]
    c = st.columns(4)
    metric(c[0], "Planned value (PV)", R.money(T["PV"]), f"budget at completion {R.money(T['BAC'])}"
           + (f" + {R.money(mr)} reserve = {R.money(T['BAC'] + mr)}" if mr else ""))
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
        lines = ["Planned value = budget x planned % complete at the status month (spread evenly from planned start "
                 "to finish)",
                 "Earned value = budget x % complete;  actual cost = what has been spent to date",
                 "Schedule variance = earned value - planned value;  cost variance = earned value - actual cost;  "
                 "schedule efficiency = earned value / planned value;  cost efficiency = earned value / actual cost",
                 "Estimate at completion = budget at completion / cost efficiency (cost trend continues);  with "
                 "schedule pressure = actual cost + (budget at completion - earned value) / (cost efficiency x "
                 "schedule efficiency)",
                 "Cost still to come = estimate at completion - actual cost;  overrun at completion = budget at "
                 "completion - estimate at completion;  efficiency needed on the remaining work = (budget at "
                 "completion - earned value) / (budget at completion - actual cost)"]
        for n, x in enumerate(lines, 1):
            _mk(f"{n}. {x}")
        if T["has_progress"] and T["EAC_cpi_spi"]:
            _cp(f"This status: estimate at completion with schedule pressure {R.money(T['EAC_cpi_spi'])}; cost still "
                f"to come {R.money(T['ETC'])}; efficiency needed on the remaining work {T['TCPI']:.2f}."
                if T["TCPI"] else "")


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
     "for a traditional build, per NVIDIA); DSX MaxLPS cited at about 30% less power for the same output with dry coolers "
     "and near-zero water, and up to 10x tokens per megawatt versus Grace Blackwell (per announced reference; model numbers unchanged)"),
    ("NVIDIA newsroom, Oct 21, 2026", "Vera Rubin cooling liquid up to 45 C with dry coolers (near-zero cooling water); "
     "local climate decides whether extra mechanical cooling is needed during the hottest periods"),
    ("US government energy statistics, 2026", "US industrial electricity about 9 cents/kWh"),
    ("2025 transformer supply-chain study and 2026 procurement surveys", "Large power transformers: 128 weeks average (Q2 2025), waitlists about 162 weeks (Oct 2026, planning midpoint); "
     "MV switchgear 52-104 weeks; large diesel generators 50-110 weeks"),
    ("Public GPU price tracker (providers' own pricing pages), updated Dec 1, 2026", "Model defaults, one basis for "
     "every platform: median 3-year reserved price per GPU-hr. H100 $2.24, H200 $2.37, B200 $3.98, GB300 $5.10; GB200 "
     "(no 3-year price listed), Vera Rubin, Kyber and ASIC are labelled estimates"),
    ("Public GPU rental trackers, Dec 2, 2026", "Per GPU-hr, lowest spot or reserved to highest on-demand: H100 "
     "$1.18-11.06; H200 $2.00-10.60; B200 $3.15-14.24; GB200 $3.63-27.04 (deal to hyperscaler list); GB300 $4.62-18.00"),
    ("Public GPU contract-price tracker, rows dated Oct 2026", "GB300 3-year contracts about $4.62-7.15/GPU-hr; "
     "GB200 large-cloud 3-year $11.90; reported 3-year GB200 NVL72 deal $3.63 (Jun 2026)"),
    ("Public daily GPU price tracker and short-term cloud pricing, Dec 2026", "Hourly and short-term rates rose in late 2026 "
     "(21 Dec 2026 hourly medians: H100 $3.92, H200 $4.59, B200 $8.50, GB200 $13.77, GB300 $18.00); Vera Rubin short-term "
     "reserved blocks launched 1 Dec 2026 at $28.93/GPU-hr (72-GPU server, N. Virginia) and $25.83 (8-GPU, Oregon; B300 $16.15); "
     "3-year reserved medians unchanged"),
    ("US government diesel price survey, week of Dec 14, 2026", "US on-highway diesel about $5.02/gal"),
    ("Power-sector research, Oct 30, 2026", "Virginia grid wait 54 months at best, Ohio 84; heavy-frame gas turbine "
     "waitlist 278 weeks; transformer waitlist 162 weeks; circuit breakers 137 weeks"),
    # Source: ASHRAE TC 9.9 Thermal Guidelines
    ("Published thermal and liquid cooling guidance for data centers", "Recommended inlet 18-27 C for all air classes with "
     "dew-point limits; liquid classes W17-W45 and W+"),
    # Code bodies: NFPA, ICC, ASHRAE, TIA, BICSI, IEEE, UL, OSHA, EPA (listed in the Codes & procurement tab)
    ("US codes and standards",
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
          ("Public sources", f"{len(SOURCES)}", "by type")])
    crit(f"Contingency is counted once: {cont:.0%} in the estimate (the cost basis already holds 4%, only the "
         "difference is added). The Monte Carlo run replaces it with simulated pricing and delay costs instead of "
         "adding to it.", label="How contingency works", kind="info")
    _mk("**Main assumptions** (change them in the sidebar under Advanced and Financial)")
    x = res["design"] if res["mode"] == "greenfield" else res["future"]
    rows = [("Location factor", f"{E.REGIONS[i['region']]['factor']:.2f} vs N. Virginia", "Market cost indices; assumption"),
            ("Contingency", f"{cont:.0%}", E.CONTINGENCY_NOTE if abs(cont - E.CONTINGENCY_DEFAULT) < 1e-9 else
             "Your entry (default " + f"{E.CONTINGENCY_DEFAULT:.0%}" + "). " + E.CONTINGENCY_NOTE.split(". ", 1)[1]),
            ("Escalation", f"{float(i.get('escalation') or 0):.0%}/yr to construction mid-point", "Assumption; 2026 cost index: North America up 13% this year, 6-10% expected next year"),
            ("Power price", f"${x['power_cost']:.3f}/kWh", "Regional default; US government energy statistics"),
            ("GPU rental", f"${x['gpu_price']:.2f}/GPU-hr at {i['utilization']:.0%} utilization",
             "Mid-market 3-year contract rate; public GB300 contract range $4.62-7.15/GPU-hr (rows dated Oct 2026)"),
            ("Rental price change", f"{float(i.get('price_change') or 0):+.0%}/yr", "Assumption"),
            ("Land", f"${R._land(i):,.0f}/acre", "Indicative powered-land price; assumption"),
            ("Discount rate", "8%", "Assumption"),
            ("Cooling rule", "Direct-to-chip liquid above 45 kW/rack", "Air about 30 kW, rear-door about 45 kW practical limits"),
            ("Transformer lead", f"{E.TRANSFORMER_WEEKS} weeks planning midpoint (range 128-210)",
             "Waitlists about 162 weeks (Oct 2026); Q2 2025 average 128 weeks"),
            ("Power architecture", res["design"]["power_arch"]["arch"] if res["mode"] == "greenfield" else "AC",
             DV.ARCH_SOURCE + " No cost adder assumed."),
            ("Pod delivery to first token", f"{float(i.get('pod_days') or DV.POD_DAYS_DEFAULT):.0f} days",
             DV.POD_DAYS_NOTE + " No pod size or price assumed.")]
    _df(pd.DataFrame(rows, columns=["Item", "Value", "Basis"]))
    if res["mode"] == "greenfield":
        _gw, _gk, _gb = E.region_wait(i["region"])
        _cp(f"Months to utility power in use: {float(i['months_to_power']):.0f}. Default for this location: {_gw} months "
            f"({'published' if _gk == 'published' else 'modelled estimate' if _gk == 'estimate' else 'no sourced figure, placeholder'}). {_gb}.")
    rec = res.get("reconciliation")
    if rec:
        with fold("Reconciliation with the published 2026 industry average ($17.6M/MW all-in, excluding chips/GPUs)"):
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
        _mk("**Verified suppliers** (each backed by a public source)")
        _in(PR.DISCLAIMER)
        _df(sup.drop(columns=["URL"]))
