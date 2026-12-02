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


# ------------------------------------------------------------------ summary
def summary(res):
    h = R.headline(res)
    rec = res["recommendation"]
    c = st.columns(4)
    off = len(h["excluded"])
    metric(c[0], h["label_total"], R.money(h["total"]),
           f"{off} line{'s' if off != 1 else ''} not ticked · all {R.money(h['total_all'])}")
    metric(c[1], h["label_per_mw"], f"{R.money(h['per_mw'])}/MW", f"{h['it_mw']:,.1f} MW IT")
    metric(c[2], "Payback (incl. IT)", R.yrs(h["payback"]), f"NPV {R.money(h['npv'])}")
    if h["phases"] > 1:
        metric(c[3], "Ready for IT, phase 1 (months)", h["rfs_text"].replace("about ", "").replace(" months from start", ""),
               f"all {h['phases']} phases: " + h["campus_rfs_text"].replace("about ", ""))
    else:
        metric(c[3], "Ready for IT (months)", h["rfs_text"].replace("about ", "").replace(" months from start", ""),
               "months from start (approx.)")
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
        "bought by the IT owner). Payback still counts IT hardware unless you switch it off in Advanced.")


# ------------------------------------------------------------------ costs
def tab_costs(res):
    if res["mode"] == "greenfield":
        d = res["design"]
        _mk(f"**One new build** · {d['platform']['label']} · {d['racks']:,} racks · {d['it_mw']:,.1f} MW IT · "
                    f"{d['cooling']}" + (f" ({E.D2C_NOTE})" if d["cooling_auto"] else ""))
        cost_checklist(res)
        dsx_cost_section(res)
        g = R.group_table(res)
        fig = go.Figure(go.Bar(x=g["$M"], y=g["Group"], orientation="h", marker_color=GREEN,
                               text=[f"${v:,.0f}M ({s:.0%})" for v, s in zip(g["$M"], g["Share"])],
                               textposition="auto"))
        fig.update_yaxes(autorange="reversed")
        st.plotly_chart(dark(fig, 340, title="Facility construction by trade group ($M)"), width="stretch")
        with st.expander("All 22 construction divisions"):
            _df(R.division_table(res), pct_cols=("Share",))
        if d["cost"]["changes"]:
            _mk("**Changes from the N+1, 48-hour-fuel basis** (priced from the design counts, +13% soft cost)")
            _df(pd.DataFrame([{"Change": a, "$M": c / M} for a, _, c in d["cost"]["changes"]]))
        with st.expander("How the facility cost is built"):
            _cp(f"Basis: {d['platform']['label']} facility cost {R.money(d['platform']['rate'])}/MW IT "
                   f"(range {R.money(d['platform']['low'])}-{R.money(d['platform']['high'])}) in 2026 dollars, N. Virginia, "
                   f"N+1, including general conditions and 4% contingency; then contingency set to "
                   f"{d['cost']['contingency_pct']:.0%}, location factor {d['cost']['region_factor']:.2f}, owner costs and "
                   "escalation. The cost lines above split this facility cost (they add back to it exactly) and add "
                   "spares, racks where the platform price excludes them, bridging power and IT.")
        return
    cur, f, up = res["current"], res["future"], res["upgrade"]
    _mk(f"**Existing building** · {cur['racks']:,} racks · current {cur['kw']:.0f} kW/rack ({cur['cooling']}) "
                f"vs future-ready {f['kw']:.0f} kW/rack ({f['cooling']})")
    cost_checklist(res)
    _mk("**Current vs future-ready: like-for-like construction cost** (same scope both ways)")
    _df(R.fitout_compare_table(res))
    sysn = list(f["systems"])
    fig = go.Figure([go.Bar(name="Current", x=sysn, y=[cur["systems"][k] / M for k in sysn], marker_color=GREY),
                     go.Bar(name="Future-ready", x=sysn, y=[f["systems"][k] / M for k in sysn], marker_color=GREEN)])
    st.plotly_chart(dark(fig, 340, barmode="group", title="Fit-out cost by system ($M)"), width="stretch")
    _mk(f"**Build current now, retrofit in year {up['year']}?**")
    _df(pd.DataFrame([
        {"Option": "Future-ready fit-out now", "Day one $M": up["day_one_capex"] / M, "Retrofit $M": 0.0,
         "Downtime $M": 0.0, "NPV $M": up["npv_a"] / M},
        {"Option": f"Current now + retrofit in year {up['year']}", "Day one $M": cur["capex"] / M,
         "Retrofit $M": up["retrofit_capex"] / M, "Downtime $M": up["downtime_cost"] / M, "NPV $M": up["npv_b"] / M}]))
    _cp(f"Retrofit priced at 1.35x new work in a live building, 6% demolition, partial reuse of existing "
               f"systems and {up['downtime_months']} months of lost revenue (assumptions). Recommendation: "
               f"**{up['recommended']}**.")
    ca = pd.Series(up["flows_a"]).cumsum() / M
    cb = pd.Series(up["flows_b"]).cumsum() / M
    fig = go.Figure([go.Scatter(y=ca, name="Future-ready now", line_color=GREEN),
                     go.Scatter(y=cb, name="Retrofit later", line_color=AMBER)])
    fig.update_xaxes(title="Year")
    st.plotly_chart(dark(fig, 300, title="Cumulative cash flow incl. IT ($M)"), width="stretch")


# ------------------------------------------------------------------ future-ready
def tab_future(res):
    f = R.horizon(res)
    _cp(f"Your day-one design: {R.day_one_density(res)}. " + R.ROADMAP_TEXT)
    if res["mode"] == "greenfield":
        core_shell_section(res)
    if not f.get("active"):
        _in(f["reason"] + " Choose a 5, 10 or 15-year horizon in the sidebar to price future-proofing.")
        return
    _mk(f"**Horizon: {f['horizon']}.** {f['horizon_text']} **{E.target_sentence(f)}**, same {f['target_mw']:,.1f} MW IT"
                + (f" (+{f['spare_pct']:.0%} spare utility capacity)" if f["spare_pct"] else "") +
                f", about {f['target_racks']:,.0f} racks, {f['target_cooling']}.")
    t = R.future_table(res)
    _df(t)
    fig = go.Figure(go.Bar(x=t["Path"], y=t["Present cost $M (probability-weighted)"],
                           marker_color=[GREEN if b else GREY for b in t["Best"]],
                           text=[f"${v:,.0f}M" for v in t["Present cost $M (probability-weighted)"]], textposition="auto"))
    st.plotly_chart(dark(fig, 300, title="Present cost of getting to the target ($M)"), width="stretch")
    with st.expander("Method and assumptions"):
        _cp(f"Facility-only comparison (IT hardware and revenue after the switch are the same on every path). "
               f"Later works escalated at {float(res['inputs'].get('escalation') or 0):.0%}/yr and discounted at 8%; "
               f"weighted by a {f['probability']:.0%} probability that the target is deployed at this site. Retrofit "
               "= 1.35x premium + 6% demolition + 4 months lost margin; provisions = pre-installed share now, the rest "
               "at 1.10x with 1 month lost margin; full build carries 2%/yr upkeep on idle capacity. All are assumptions "
               "you can change in Advanced.")
    _mk("**Day one vs future target: what changes**")
    _df(R.compare_table(res), num_cols=("Day one", "Future target"))
    _mk(f"**Provisions to build in now ({len(f['provisions'])})**")
    _df(pd.DataFrame([{"Provision": p["provision"], "What": p["what"], "When": p["when"], "Why": p["why"]}
                      for p in f["provisions"]]))
    with st.expander("Upgrade cost by item and pre-install share"):
        _df(R.future_rows_table(res), pct_cols=("Pre-install share",))


def core_shell_section(res):
    rows = res["design"]["core_shell"]
    fails = sum(r["Result"] == "Fail" for r in rows)
    _mk("**Core and shell: is the building ready for the next racks?** Day-one design vs Vera Rubin NVL72 and "
        "Kyber NVL144 racks at the same IT MW (announced platforms; rack weights and power are estimates).")
    _df(DV.core_shell_table(rows))
    if fails:
        st.error(esc_md(f"{fails} 'must be right now' check(s) fail: the day-one structure cannot carry the future racks. "
            "Structure, slab, shell and clear height cannot be fixed later; power equipment and more CDUs can be "
            "added later only if the space is reserved now."))
    with st.expander("How the core-and-shell checks are worked out"):
        _cp("Floor live load q = rack weight / rack footprint (psf), the same calculation as the day-one floor "
            "loading. Slab point load = rack weight / 4 casters. CDUs and utility MVA come from the full design run "
            "at each target rack. Pass = the target is within the day-one design value. Clear height is not "
            "modeled: confirm it with the rack maker.")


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
    if res["mode"] == "greenfield":
        options["Day-one design"] = res["design"]["design"]
    else:
        options["Future-ready fit-out"] = res["future"]["design"]
        options["Current racks"] = res["current"]["design"]
    f = R.horizon(res)
    if f.get("active"):
        options[f"Future target ({f['target_kw']:,.0f} kW/rack)"] = f["design_T"]
    if res["mode"] == "greenfield":
        dsx_design_section(res)
        power_arch_section(res)
    pick = st.radio("Design case", list(options), horizontal=True, key="design_case",
                    help="Choose which design the calculations below describe.")
    dz = options[pick]
    _cp("Formula, inputs and result for each step, US units with SI alongside. Standard relations: "
               "I = P / (sqrt3 x V x PF), Q = P / (rho x cp x dT), 1 ton = 3.517 kW, PUE as an annual energy ratio. "
               "Rules: no fixed 'IT x 2' sizing, liquid never captures 100%, air sized only for the residual heat.")
    df = R.design_table(dz)
    for sec, g in df.groupby("Section", sort=False):
        _mk(f"**{sec}**")
        _df(g.drop(columns=["Section"]))


# ------------------------------------------------------------------ operations
def tab_ops(res):
    i = res["inputs"]
    if res["mode"] == "greenfield":
        cases = {"Design": res["design"]}
    else:
        cases = {"Future-ready": res["future"], "Current": res["current"]}
    cols = st.columns(len(cases))
    for col, (name, x) in zip(cols, cases.items()):
        with col:
            _mk(f"**{name}**")
            _df(R.opex_table(x))
            _mk(f"Revenue year 1 **{R.money(x['revenue'])}** = {x['gpus']:,} GPUs x ${x['gpu_price']:.2f}/GPU-hr x "
                        f"{i['utilization']:.0%} x 8,760 h · Net year 1 **{R.money(x['revenue'] - x['opex'])}** · "
                        f"NPV **{R.money(x['npv'])}** · payback **{R.yrs(x['payback'])}**")
            if x.get("npv_basis"):
                _cp(x["npv_basis"])
    fig = go.Figure()
    for (name, x), colr in zip(cases.items(), (GREEN, GREY)):
        fig.add_trace(go.Scatter(y=pd.Series(x["cash_flows"]).cumsum() / M, name=name, line_color=colr))
    fig.update_xaxes(title="Year")
    st.plotly_chart(dark(fig, 300, title="Cumulative cash flow incl. IT hardware ($M)"), width="stretch")
    if res["mode"] == "greenfield":
        tornado(res)
    with st.expander("Operations readiness: handover, change control, incident levels, metrics"):
        for k, items in CX.OPS_READINESS.items():
            _mk(f"**{k}**")
            for x in items:
                _mk(f"- {x}")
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
    m = MC.simulate(res, rows)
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
        st.error(esc_md("DSX POD: a site check FAILS. See the ten site checks in Design."))
    elif x["status"] == "Incomplete":
        _in("DSX POD is Incomplete: " + " ".join(x["notes"][:2]))


def dsx_design_section(res):
    x = _dsx(res)
    if not x:
        return
    z = x["sizing"]
    _mk(f"**NVIDIA DSX POD** · {z['pods']:,} PODs x {z['racks_per_pod']} racks = {z['racks']:,} racks · "
        f"{z['mw_per_pod']:,.2f} MW per POD · {z['it_mw']:,.1f} MW IT · {x['feed']} · {x['heat']}")
    dsx_status(x)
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
    dsx_status(x)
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
    _mk(f"**Ready for IT (substantial completion): {S['range_text']}.** "
        f"Critical path: {S['critical_path']}. Notice to proceed about month {S['ntp']:.0f}; build "
        f"{S['build_months']:.1f} months{' (auto from MW)' if S['build_months_auto'] else ''}; energization starts "
        f"about month {S['energization']:.0f}; commissioning about month {S['cx_start']:.0f}.")
    st.plotly_chart(_gantt(S), width="stretch")
    if res["mode"] == "greenfield":
        pods_section(res)
        dsx_clock_section(res)
    if S["phased"]["count"] > 1:
        phases_section(S, res)
    with st.expander("Schedule basis"):
        _cp("Months count from the start (go decision). Range: shortest published lead times with no weather "
            "allowance, to the longest lead times with 10% more weather and productivity allowance. "
            f"Work week {S['overtime_hours']} h (field-work factor {S['overtime_factor']:.2f}), weather "
        f"+{S['weather']:.0%} on exterior work, congestion +{S['congestion']:.0%} on interior work and commissioning. "
        "Overtime does not compress commissioning. Build duration auto-scales with MW when Build months = 0.")
    t = R.schedule_table(res["design"]["schedule"] if res["mode"] == "greenfield" else res["schedule"])
    fig = go.Figure(go.Bar(x=t["Months"], y=t["Driver"], orientation="h",
                           marker_color=[GREEN if c else GREY for c in t["Critical"]],
                           text=[f"{m:.0f} mo" for m in t["Months"]], textposition="auto"))
    st.plotly_chart(dark(fig, 240, title="What sets the finish: completion month if each constraint acted alone"),
                    width="stretch")
    _mk("**When to order** (reverse schedule from when each item is needed on site)")
    _df(R.order_by_table(res))
    with st.expander("How the order months are worked out"):
        _cp(f"Chain per item: specification and RFQ {CX.PROCUREMENT['spec_rfq']} wk + bids {CX.PROCUREMENT['bids']} wk + "
        f"award/PO {CX.PROCUREMENT['po']} wk + submittals {CX.SUBMITTAL_WEEKS} wk + quoted lead + "
        f"{CX.PROCUREMENT['staging']} wk staging, plus a {CX.PROCUREMENT['buffer_pct']:.0%} buffer on submittals and lead. "
        "'Order before NTP' means the PO must be placed before construction starts (owner-direct purchase or an "
        "early-release package). " + CX.TURBINE_NOTE)
    _mk("**Risk register** (auto-enabled from your inputs; impact in months, no probabilities; the risk run below "
        "adds assumed probabilities)")
    show_all = st.toggle("Show inactive risks too", False, key="risk_all")
    _df(R.risk_table(res, active_only=not show_all))
    if res["mode"] == "greenfield":
        risk_section(res)
        export_section(res)
    _mk("**How to avoid delays**")
    for x in G.HOW_TO_AVOID:
        _mk(f"- {x}")
    with st.expander("Common causes of delay and proven fixes (public reporting)"):
        _df(R.delays_table())
    with st.expander("Long-lead equipment, 2026 ranges"):
        _df(R.long_lead_table())


# ------------------------------------------------------------------ build & commission
def tab_build(res):
    cx = res["cx"]
    T = R.cx_tables(res)
    st.warning(esc_md("🛑 " + CX.HARD_STOP))
    _mk("**Commissioning levels L1-L5**")
    _df(T["cx_levels"])
    lb = cx["load_banks"]
    c = st.columns(4)
    metric(c[0], "Halls for IST", f"{lb['halls']}", f"{lb['hall_mw']:,.1f} MW each")
    metric(c[1], "Liquid load banks / hall", f"{lb['liquid_units_250kw']}", f"{lb['liquid_mw']:,.1f} MW (250 kW units)")
    metric(c[2], "Air load banks / hall", f"{lb['air_units_1mw']}", f"{lb['air_mw']:,.1f} MW (1 MW units)")
    metric(c[3], "Generator test", "2 h", "NFPA 110: 30% / 50% / 100%")
    for n in lb["notes"]:
        _mk(f"- {n}")
    _mk("**Integrated systems test: failure scenarios**")
    _df(T["ist_scenarios"])
    _mk("**Handoff feeds**: scope boundary, spec, test, common failure and prevention")
    _df(T["handoff_feeds"])
    with st.expander("IT-readiness sequence (30 steps, in order)"):
        _df(T["it_readiness"], height=420)
    _mk("**QA checklists**")
    for k, items in CX.CHECKLISTS.items():
        with st.expander(k):
            for x in items:
                _mk(f"- [ ] {x}")
    c1, c2, c3 = st.columns(3)
    c1.download_button("⬇ Checklists (PDF)", R.checklist_pdf(res), file_name="rackready_build_checklists.pdf",
                       mime="application/pdf", width="stretch", key="dl_cx_pdf",
                       help="Multi-page field checklist: hard stop, order-by months, L1-L5, IST, feeds, QA lists.")
    md = "\n\n".join([f"# Build & commission: {res['inputs']['project_name']}", CX.HARD_STOP] +
                       [f"## {k.replace('_', ' ').title()}\n\n{v.to_markdown(index=False)}" for k, v in T.items()])
    c2.download_button("⬇ Build & commission (Markdown)", md, file_name="rackready_build_commission.md",
                       mime="text/markdown", width="stretch", key="dl_cx_md")
    c3.download_button("⬇ Checklists (CSV)", T["checklists"].to_csv(index=False), file_name="rackready_checklists.csv",
                       mime="text/csv", width="stretch", key="dl_cx_csv")


# ------------------------------------------------------------------ earned value
def tab_evm(res):
    if res["mode"] != "greenfield":
        _in("Earned value is available for greenfield projects.")
        return
    S = res["cx"]["schedule"]
    _mk("**Earned value**: track progress against the baseline built from the ticked cost lines and the schedule. "
        "Enter % complete and actual cost per work package, or upload a CSV in the same layout.")
    base = EV.baseline(res)
    mr = EV.management_reserve(res)
    if mr:
        _cp(f"Planning contingency {R.money(mr)} is held outside the baseline as management reserve: it earns no value "
            "until it is released into a work package (standard earned value practice).")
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
    ("Public GPU roadmap and NVIDIA reference architecture, 2025-26", "Vera Rubin NVL72 shipping, up to 227 kW per rack, roughly 4,000 lb; Kyber NVL144 rack with Vera Rubin Ultra about 600 kW (2H 2027), 800 VDC "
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
     "MV switchgear 52-104 weeks; large diesel gensets 62-110 weeks"),
    ("Public GPU rental trackers, Nov 30, 2026", "Per GPU-hr, spot to on-demand: H100 $1.54-11.06; H200 $2.29-10.60; "
     "B200 $4.09-14.24; GB300 on-demand $15-18. Model defaults use the lowest 3-year commitment price"),
    ("Public GPU contract-price tracker, rows dated Oct 2026", "GB300 3-year contracts about $4.62-7.15/GPU-hr; "
     "GB200 large-cloud 3-year $11.90, neocloud on-demand $10.50"),
    ("US government diesel price survey, week of Nov 30, 2026", "US on-highway diesel about $5.47/gal"),
    ("Power-sector research, Oct 30, 2026", "Virginia grid wait 54 months at best, Ohio 84; heavy-frame gas turbine "
     "waitlist 278 weeks; transformer waitlist 162 weeks; circuit breakers 137 weeks"),
    ("ASHRAE TC 9.9 thermal and liquid cooling guidance", "Recommended inlet 18-27 C for all air classes with "
     "dew-point limits; liquid classes W17-W45 and W+"),
    ("US codes and standards (NFPA, ICC, ASHRAE, TIA, BICSI, IEEE, UL, OSHA, EPA)",
     "Latest editions listed in the Codes & procurement tab; the design calculations follow their rules"),
]


def tab_assumptions(res):
    i = res["inputs"]
    _mk("**Benchmark checks**: each key result against a public range")
    _df(R.checks_table(res))
    _mk("**Main assumptions** (change them in the sidebar under Advanced)")
    x = res["design"] if res["mode"] == "greenfield" else res["future"]
    rows = [("Location factor", f"{E.REGIONS[i['region']]['factor']:.2f} vs N. Virginia", "Market cost indices; assumption"),
            ("Contingency", f"{float(i['contingency']):.0%}" if res["mode"] == "greenfield" else "10%", "Planning stage; assumption"),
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
    rec = res.get("reconciliation")
    if rec:
        _mk("**Reconciliation with the published 2026 average** ($17.6M/MW all-in, excluding chips/GPUs)")
        _df(pd.DataFrame([{**r, "$/MW": (f"${r['$/MW'] / 1e6:,.1f}M" if r["$/MW"] is not None else "")} for r in rec]))
    if res["mode"] == "greenfield":
        _gw, _gk, _gb = E.region_wait(i["region"])
        _cp(f"Months to utility power in use: {float(i['months_to_power']):.0f}. Default for this location: {_gw} months "
            f"({'published' if _gk == 'published' else 'modelled estimate' if _gk == 'estimate' else 'no sourced figure, placeholder'}). {_gb}.")
    _mk("**NVIDIA DSX POD: facts vs estimates** (Sourced = public figure; Estimate = derived, method shown; "
        "Claim = vendor statement; Input = no public basis, you enter it)")
    _df(pd.DataFrame(DX.facts_table()))
    _mk("**Estimate accuracy**")
    _cp("±30–50%: " + CX.ESTIMATE_LABEL.split(": ", 1)[1])
    _mk("**Stage gates 0-7**")
    _df(R.cx_tables(res)["stage_gates"])
    _mk("**Specification quick reference** (current codes and standards)")
    _df(R.cx_tables(res)["spec_reference"], height=420)
    for k, items in CX.PLANNING_NOTES.items():
        with st.expander(k):
            for x in items:
                _mk(f"- {x}")
    _mk("**GPU platforms**")
    _df(R.platform_table())
    _mk("**Public sources**")
    for a, b in SOURCES:
        _mk(f"- **{a}**: {b}")
    if SN.SHOW_NAMED_SOURCES:
        _mk("**Citations** (publisher, title, date)")
        for pub, title, when, use, url in SN.NAMED_SOURCES:
            _mk(f"- {pub}, *{title}* ({when}): {use}. {url}")
    _cp("Every number, range and source link: docs/VERIFICATION.md in the repository.")


# ------------------------------------------------------------------ codes & procurement
def tab_codes(res):
    _mk("**Codes and standards to follow** (latest US editions, each checked on the publisher's site)")
    _cp(CD.CODES_NOTE)
    df = R.codes_table()
    for g, grp in df.groupby("Group", sort=False):
        _mk(f"**{g}**")
        _df(grp.drop(columns=["Group"]))
    _mk("**Confirm locally**")
    for x in CD.CONFIRM_LOCALLY:
        _mk(f"- [ ] {x}")
    st.divider()
    _mk("**US procurement: long-lead packages**")
    _cp(PR.TARIFF_2026)
    _df(R.procurement_table())
    _mk("**Verified suppliers** (each backed by a public source; full links in docs/VERIFICATION.md)")
    _in(PR.DISCLAIMER)
    _df(R.supplier_table().drop(columns=["URL"]))

