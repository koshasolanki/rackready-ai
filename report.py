"""
RackReady AI - tables and exports (Markdown, CSV, Excel, one-page PDF) built from the engine result.
Used by the Streamlit UI and by the downloads so the app and the files always agree.
"""
from __future__ import annotations

from datetime import date

import dsx_pod as DX
import dsx_pod as DX_MOD
import io
import re

import pandas as pd

import buildcx as CX
import codes as CD
import costlines as CL
import delivery as DV
import engine as E
import guide as G
import platforms as PL
import procurement as PR

M = 1e6


def money(x) -> str:
    if x is None:
        return "n/a"
    if x < 0:
        return "-" + money(-x)
    a = abs(x)
    if a >= 1e9:
        return f"${x / 1e9:,.2f}B"
    if a >= 1e6:
        return f"${x / 1e6:,.1f}M"
    if a >= 1e3:
        return f"${x / 1e3:,.0f}K"
    return f"${x:,.0f}"


def yrs(x) -> str:
    return "not within period" if x is None else f"{x:.1f} years"


def val(step) -> str:
    v, u = step["value"], step["unit"]
    if isinstance(v, str):
        return v
    if u == "$":
        return money(v)
    if u in ("units", "racks", "units per row", "taps", "modules", "CDUs", "gal", "sf", "A"):
        d = 0
    elif u in ("", "x"):
        d = 2 if abs(v) < 10 else 0
    elif abs(v) < 10:
        d = 2
    elif abs(v) < 100:
        d = 1
    else:
        d = 0
    if u == "gpm" and abs(v) < 1000 and abs(v - round(v)) > 1e-9:
        d = max(d, 1)
    return f"{v:,.{d}f} {u}".strip()


# ------------------------------------------------------------------ views over the result
def main_design(res):
    return res["design"]["design"] if res["mode"] == "greenfield" else res["future"]["design"]


def horizon(res):
    return res["future"] if res["mode"] == "greenfield" else res["future_paths"]


def cost_lines(res) -> dict:
    return res["design"]["cost_lines"] if res["mode"] == "greenfield" else res["cost_lines"]


ROADMAP_TEXT = ("Rack roadmap: typical enterprise and earlier AI racks (H100/H200/B200 HGX class) about 40-60 kW · "
                "GB200/GB300 NVL72 about 120-140 kW (shipping today) · Vera Rubin NVL72 up to about 227 kW (shipping, "
                "since 2H 2026) · Kyber NVL144 rack (Vera Rubin Ultra) about 600 kW (announced; Jul 2026 analyst report: 2028; 800 VDC) · 1 MW racks "
                "(speculative).")


def day_one_density(res) -> str:
    """The selected platform's actual day-one rack density (and the existing racks for a fit-out)."""
    x = res["design"] if res["mode"] == "greenfield" else res["future"]
    name = res["inputs"]["platform"]
    out = f"{name} about {x['kw']:,.0f} kW/rack"
    if res["mode"] == "fitout":
        out += f" (existing racks {res['current']['kw']:,.0f} kW/rack)"
    return out


def headline(res) -> dict:
    """Numbers for the one-screen summary. The total is always the sum of the ticked cost lines."""
    cl = cost_lines(res)
    S = res["cx"]["schedule"]
    x = res["design"] if res["mode"] == "greenfield" else res["future"]
    common = {"total": cl["total"], "per_mw": cl["per_mw"], "total_all": cl["total_all"], "payback": x["payback"],
              "npv": x["npv"], "it_total": x["it_total"], "it_mw": x["it_mw"], "racks": x["racks"], "kw": x["kw"],
              "cooling": x["cooling"], "rfs": S["sc"], "rfs_low": S["sc_low"], "rfs_high": S["sc_high"],
              "rfs_text": S["range_text"], "label_total": "Total project cost (ticked lines)",
              "label_per_mw": "Cost per MW IT (ticked lines)",
              "excluded": [r["label"] for r in cl["rows"] if not r["included"] and r["amount"] > 0],
              "phases": S["phased"]["count"], "phase_mw": S["phased"]["phase_mw"],
              "campus_rfs_text": S["phased"]["campus_range_text"]}
    common["platform"] = res["design"]["platform"]["label"] if res["mode"] == "greenfield" else res["platform"]["label"]
    return common


def bottleneck(res) -> dict:
    """The one thing that sets the date: critical path, utility power month and the longest-lead item."""
    S = res["cx"]["schedule"]
    cp = S["critical_path"]
    items = S.get("items") or []
    top = max(items, key=lambda x: x["lead_typ"]) if items else None
    out = {"critical_path": cp, "cp_month": S["drivers"].get(cp, S["sc"]), "power_month": S["energization"],
           "item": top["item"] if top else None, "lead_wk": top["lead_typ"] if top else None,
           "po_month": max(top["po"], 0.0) if top else None, "flag": top["flag"] if top else ""}
    t = f"{cp} sets ready for IT (about month {out['cp_month']:.0f})."
    if top:
        t += (f" Longest lead: {top['item'].split(' (')[0]}, {top['lead_typ']:,} weeks; place the order by month "
              f"{out['po_month']:.0f}" + (" (before notice to proceed)." if top["flag"] == "Order before NTP" else "."))
    out["text"] = t
    return out


def key_design_line(res) -> str:
    v = main_design(res)["v"]
    return (f"{v['service_mva']:,.0f} MVA utility service · {v['gens']:,.0f} x 3 MW generators · "
            f"{v['ups_modules']:,.0f} x 1 MW UPS modules · {v['cool_tons']:,.0f} tons cooling"
            + (f" ({v['cdus']:,.0f} CDUs)" if v.get("cdus") else "") +
            f" · {v['gross_sf']:,.0f} sf building · PUE {v['pue']:.2f}")


def _land(i):
    return E._land_price(i)


# ------------------------------------------------------------------ tables
def design_table(dz) -> pd.DataFrame:
    return pd.DataFrame([{"Section": s["section"], "Item": s["item"], "Result": val(s), "SI / also": s["si"],
                          "Formula": s["formula"], "Inputs": s["inputs"], "Note": s["note"]}
                         for s in dz["steps"]])


def cost_table(res) -> pd.DataFrame:
    """All end-to-end cost lines with the 'Include in total' state; total = sum of ticked lines."""
    cl = cost_lines(res)
    mw = headline(res)["it_mw"]
    rows = [{"Include": "✓" if r["included"] else "–", "Cost line": r["label"], "$M": r["amount"] / M,
             "$M per MW IT": r["amount"] / M / mw, "Source type": r["source"]} for r in cl["rows"]]
    rows.append({"Include": "", "Cost line": "Total project cost (ticked lines)", "$M": cl["total"] / M,
                 "$M per MW IT": cl["per_mw"] / M, "Source type": "Sum of the ticked lines"})
    rows.append({"Include": "", "Cost line": "Total if every line is ticked", "$M": cl["total_all"] / M,
                 "$M per MW IT": cl["per_mw_all"] / M, "Source type": "Sum of all lines"})
    return pd.DataFrame(rows)


def fitout_compare_table(res) -> pd.DataFrame:
    """Like-for-like construction cost of the current racks vs the future-ready fit-out (same scope)."""
    cur, f = res["current"], res["future"]
    rows = []
    for k in f["systems"]:
        rows.append({"Cost line": k, "Current $M": cur["systems"][k] / M, "Future-ready $M": f["systems"][k] / M})
    for lbl, key in (("Soft costs (design, permits, Cx) 14%", "soft"), ("Contingency 10%", "contingency"),
                     ("Escalation to mid-point", "escalation"), ("Construction cost (like for like)", "capex")):
        rows.append({"Cost line": lbl, "Current $M": cur[key] / M, "Future-ready $M": f[key] / M})
    rows.append({"Cost line": "Construction cost per MW IT", "Current $M": cur["capex_per_mw"] / M,
                 "Future-ready $M": f["capex_per_mw"] / M})
    return pd.DataFrame(rows)


def division_table(res) -> pd.DataFrame:
    d = res["design"]
    rows = [{"Group": PL.group_of(k), "Division": k, "$M": v / M,
             "Share": v / sum(d["cost"]["divisions"].values())} for k, v in d["cost"]["divisions"].items()]
    return pd.DataFrame(rows)


def group_table(res) -> pd.DataFrame:
    df = division_table(res)
    g = df.groupby("Group", sort=False)[["$M", "Share"]].sum().reset_index()
    return g


def future_table(res) -> pd.DataFrame:
    f = horizon(res)
    if not f.get("active"):
        return pd.DataFrame()
    return pd.DataFrame([{"Path": x["path"], "Day one $M": x["day1"] / M,
                          f"Year {f['year']} works $M (escalated)": x["later_nominal"] / M,
                          "Downtime (months)": x["downtime_months"], "Lost margin $M": x["downtime_cost"] / M,
                          "Idle-capacity carrying $M (PV)": x["idle_carry"] / M,
                          "Present cost $M (probability-weighted)": x["pv_total"] / M,
                          "Best": "✓" if x["path"] == f["best"] else ""} for x in f["paths"]])


def future_rows_table(res) -> pd.DataFrame:
    f = horizon(res)
    if not f.get("active"):
        return pd.DataFrame()
    return pd.DataFrame([{"Item": r["item"], "Today $M": r["today"] / M, "At target $M": r["future"] / M,
                          "Upgrade $M": r["delta"] / M, "Pre-install share": r["share"],
                          "Provision now $M": r["delta"] * r["share"] / M} for r in f["rows"] if r["delta"] > 0])


def compare_table(res) -> pd.DataFrame:
    """Day-one vs future-target design values side by side."""
    f = horizon(res)
    if not f.get("active"):
        return pd.DataFrame()
    v0, vT = main_design(res)["v"], f["design_T"]["v"]
    rows = [("Rack density", "kW/rack", headline(res)["kw"], f["target_kw"]),
            ("Racks", "racks", v0["taps"] / 2, vT["taps"] / 2),
            ("Utility service", "MVA", v0["service_mva"], vT["service_mva"]),
            ("Generators (3 MW)", "units", v0["gens"], vT["gens"]),
            ("Rack feed current", "A", v0["rack_amps"], vT["rack_amps"]),
            ("Busway runs per 10-rack row", "runs", v0["busway_runs"], vT["busway_runs"]),
            ("Busway rating per run", "A", v0["busway_rating"], vT["busway_rating"]),
            ("CDUs", "units", v0["cdus"], vT["cdus"]),
            ("Liquid flow (TCS)", "L/s", v0["tcs_lps"], vT["tcs_lps"]),
            ("Heat rejection", "kW", v0["reject_kw"], vT["reject_kw"]),
            ("Floor load on rack footprint", "psf", v0["rack_psf"], vT["rack_psf"]),
            ("White space", "sf", v0["white_sf"], vT["white_sf"])]
    return pd.DataFrame([{"Item": a, "Unit": u, "Day one": b, "Future target": c} for a, u, b, c in rows])


def opex_table(x) -> pd.DataFrame:
    return pd.DataFrame([{"Item": k, "$M per year": v / M} for k, v in x["opex_items"].items()] +
                        [{"Item": "Total operating cost", "$M per year": x["opex"] / M}])


def cash_table(x, years) -> pd.DataFrame:
    flows = x["cash_flows"]
    cum, rows = 0.0, []
    for t, cf in enumerate(flows):
        cum += cf
        rows.append({"Year": t, "Cash flow $M": cf / M, "Cumulative $M": cum / M})
    return pd.DataFrame(rows)


def schedule_table(sch) -> pd.DataFrame:
    return pd.DataFrame([{"Driver": k, "Months": v, "Critical": "✓" if k == sch["critical_path"] else ""}
                         for k, v in sch["drivers"].items()])


def long_lead_table() -> pd.DataFrame:
    return pd.DataFrame([{"Equipment": a, "Weeks (low)": b, "Weeks (high)": c, "Source": d}
                         for a, b, c, d in E.LONG_LEAD])


def cx_tables(res) -> dict[str, pd.DataFrame]:
    """Build, commission and schedule tables (when to order, Gantt, risks, checklists ...)."""
    return {k: pd.DataFrame(v) for k, v in res["cx"]["tables"].items()}


def order_by_table(res) -> pd.DataFrame:
    return cx_tables(res)["order_by"]


def gantt_table(res) -> pd.DataFrame:
    return cx_tables(res)["gantt"]


def risk_table(res, active_only=False) -> pd.DataFrame:
    df = cx_tables(res)["risks"]
    return df[df["Active"] == "Yes"].reset_index(drop=True) if active_only else df


def codes_table() -> pd.DataFrame:
    return pd.DataFrame(CD.codes_rows())


def confirm_locally_table() -> pd.DataFrame:
    return pd.DataFrame([{"Confirm locally": x, "Done": ""} for x in CD.CONFIRM_LOCALLY])


def procurement_table() -> pd.DataFrame:
    return pd.DataFrame(PR.rows())


def supplier_table() -> pd.DataFrame:
    return pd.DataFrame(PR.supplier_rows())


def delays_table() -> pd.DataFrame:
    return pd.DataFrame([{"Cause": a, "What public reporting shows": b, "Proven fixes": c} for a, b, c in G.DELAYS])


def how_it_works_table() -> pd.DataFrame:
    return pd.DataFrame([{"Term": a, "Plain explanation": b} for a, b in G.HOW_IT_WORKS])


def checks_table(res) -> pd.DataFrame:
    names = {"facility_per_mw_air": "Facility $M per MW (air)", "facility_per_mw_hd": "Facility $M per MW (high density)",
             "fitout_per_mw": "Fit-out $M per MW", "pue": "PUE", "power_cost": "Power price $/kWh",
             "transformer_weeks": "Transformer lead (weeks)", "wue": "WUE L/kWh", "gpu_price": "GPU rental $/GPU-hr"}
    rows = []
    for c in res["checks"]:
        scale = M if "per_mw" in c["check"] else 1
        rows.append({"Check": names.get(c["check"], c["check"]), "Value": c["value"] / scale,
                     "Range": f"{c['low'] / scale:,.2f} - {c['high'] / scale:,.2f}",
                     "Status": "✓ in range" if c["ok"] else "⚠ outside range", "Basis": c["source"]})
    return pd.DataFrame(rows)


def platform_table() -> pd.DataFrame:
    rows = []
    for n, p in PL.PLATFORMS.items():
        rows.append({"Platform": p["label"], "Status": p["status"], "kW/rack (peak)": f"{p['kw']:,.0f} ({p['kw_peak']:,.0f})",
                     "GPUs/rack": p["gpus"], "Liquid share": f"{p['liquid']:.0%}",
                     "Facility $M/MW (low-high)": f"{p['rate'] / M:,.1f} ({p['low'] / M:,.1f}-{p['high'] / M:,.1f})",
                     "IT $M/rack": p["it_per_rack"] / M, "$/GPU-hr": p["gpu_hr"], "Public spec": p["spec_note"]})
    return pd.DataFrame(rows)


def phase_table(res) -> pd.DataFrame:
    return cx_tables(res)["phases"]


def sensitivity_table(res) -> pd.DataFrame:
    rows = []
    for x in E.sensitivity(res):
        rows.append({"Driver": x["driver"], "Worse case": x["worse_label"], "NPV worse ($M)": x["worse_npv"] / M,
                     "Payback worse": yrs(x["worse_payback"]), "Better case": x["better_label"],
                     "NPV better ($M)": x["better_npv"] / M, "Payback better": yrs(x["better_payback"]),
                     "NPV swing ($M)": x["swing"] / M})
    return pd.DataFrame(rows)


def monte_carlo_tables(res, rows=None) -> dict[str, pd.DataFrame]:
    import risk_mc as MC
    m = MC.simulate(res, rows)
    summ = pd.DataFrame([
        {"Result": "Total project cost (ticked lines), $M", "Estimate": m["base_cost"] / M, "P50": m["cost_p50"] / M,
         "P80": m["cost_p80"] / M},
        {"Result": "Ready for IT, months from start", "Estimate": m["base_rfi"], "P50": m["rfi_p50"],
         "P80": m["rfi_p80"]},
        {"Result": "Risk delay, months", "Estimate": 0.0, "P50": m["delay_p50"], "P80": m["delay_p80"]}])
    risks = pd.DataFrame(MC.risk_rows(res) if rows is None else rows)
    contrib = pd.DataFrame(m["contributions"])
    steps = pd.DataFrame({"Step": range(1, len(m["steps"]) + 1), "How it is worked out": m["steps"]})
    return {"risk_p50_p80": summ, "risk_inputs": risks, "risk_expected_delay": contrib, "risk_method": steps}


def dsx_tables(res) -> dict[str, pd.DataFrame]:
    """NVIDIA DSX POD: sizing, cost build-up, POD clock, ten site checks, facts vs estimates."""
    x = res["design"].get("dsx") if res["mode"] == "greenfield" else None
    if not x or not x.get("active"):
        return {}
    z, it, S = x["sizing"], x["it"], x["schedule"]
    summ = [("PODs", f"{z['pods']:,} ({z['how']})"), ("Racks per POD", f"{z['racks_per_pod']}"),
            ("MW per POD", f"{z['mw_per_pod']:,.3f}" + (" (your override)" if z["mw_override"] else "")),
            ("Racks / GPUs", f"{z['racks']:,} / {z['gpus']:,}"), ("IT MW", f"{z['it_mw']:,.1f}"),
            ("Power to the POD", x["feed"]), ("800 VDC conversion", x["conversion"]), ("Heat rejection", x["heat"]),
            ("GPU racks (IT line)", f"{money(it['total'])}: {it['basis']}"),
            ("First token", f"month {S['first_token_month']:.1f} ({S['saving_months']:+.1f} months vs stick-built)"),
            ("Status", x["status"])] + [("Note", n) for n in x["notes"]]
    cost = pd.DataFrame(x["cost_rows"])
    if not cost.empty:
        cost["Amount"] = cost["Amount"].map(lambda v: money(v) if v else "$0 (in basis)")
        cost = cost.drop(columns=[c for c in ("Moved",) if c in cost.columns])
        cost = cost.rename(columns={"Tag": "Basis"})
    return {"dsx_pod_summary": pd.DataFrame(summ, columns=["Item", "Value"]),
            "dsx_pod_cost_buildup": cost,
            "dsx_pod_clock": pd.DataFrame(S["steps"], columns=["Step", "Calculation"]),
            "dsx_pod_site_checks": pd.DataFrame(x["checks"]),
            "dsx_pod_facts_vs_estimates": pd.DataFrame(x["facts"])}


def all_tables(res) -> dict[str, pd.DataFrame]:
    t = {"summary_costs": cost_table(res), "design_calculations": design_table(main_design(res)),
         "benchmark_checks": checks_table(res), "schedule": schedule_table(
             res["design"]["schedule"] if res["mode"] == "greenfield" else res["schedule"]),
         "long_lead": long_lead_table(), "platforms": platform_table(), "codes_and_standards": codes_table(),
         "confirm_locally": confirm_locally_table(), "us_procurement": procurement_table(),
         "procurement_suppliers": supplier_table(), "delays_and_fixes": delays_table(),
         "how_it_works": how_it_works_table()}
    t.update(cx_tables(res))
    if res["mode"] == "greenfield":
        t["divisions"] = division_table(res)
        t["opex"] = opex_table(res["design"])
        t["cash_flow"] = cash_table(res["design"], res["inputs"]["years"])
        t["roi_sensitivity"] = sensitivity_table(res)
        t.update(monte_carlo_tables(res))
        d = res["design"]
        t["core_and_shell_check"] = DV.core_shell_table(d["core_shell"])
        t["power_architecture"] = pd.DataFrame(d["power_arch"]["steps"] + [("Choice", d["power_arch"]["arch"])]
                                               + [("Note", n) for n in d["power_arch"]["notes"]]
                                               + [("Cost", d["power_arch"]["cost_note"])], columns=["Item", "Value"])
        if d["pods"]["active"]:
            t["delivery_pods"] = pd.DataFrame(d["pods"]["steps"] + [("Status", d["pods"]["status"])]
                                              + [("Note", n) for n in d["pods"]["notes"]], columns=["Item", "Value"])
        t.update(dsx_tables(res))
    else:
        t["fitout_current_vs_future"] = fitout_compare_table(res)
        t["design_calculations_current"] = design_table(res["current"]["design"])
        t["opex_future_ready"] = opex_table(res["future"])
        t["opex_current"] = opex_table(res["current"])
        t["cash_flow_future_ready"] = cash_table(res["future"], res["inputs"]["years"])
    if horizon(res).get("active"):
        t["future_paths"] = future_table(res)
        t["future_upgrade_items"] = future_rows_table(res)
        t["future_design_compare"] = compare_table(res)
        t["future_design_calculations"] = design_table(horizon(res)["design_T"])
    return t


# ------------------------------------------------------------------ Excel export
def _sheet_name(name: str, used: set) -> str:
    up = {"us": "US", "roi": "ROI", "it": "IT", "ist": "IST", "cx": "Commissioning", "p50": "P50", "p80": "P80"}
    words = [up.get(w, w) if (w != "it" or n == 0) else w
             for n, w in enumerate(re.sub(r"[\[\]:*?/\\]", " ", name.replace("_", " ")).split())]
    text = " ".join(words)
    base = (text[:1].upper() + text[1:])[:31] or "Table"
    out, n = base, 2
    while out.lower() in used:
        suffix = f" {n}"
        out, n = base[:31 - len(suffix)] + suffix, n + 1
    used.add(out.lower())
    return out


def excel_bytes(res, extra: dict[str, pd.DataFrame] | None = None) -> bytes:
    """Every table in one .xlsx file: a contents sheet, then one sheet per table (same data as the CSV zip)."""
    tables = {**all_tables(res), **(extra or {})}
    buf = io.BytesIO()
    used: set = {"contents"}
    names = {k: _sheet_name(k, used) for k in tables}
    i, h = res["inputs"], headline(res)
    contents = pd.DataFrame(
        [{"Sheet": "Contents", "What it holds": f"{i['project_name']} · {h['platform']} · {h['it_mw']:,.1f} MW IT · "
                                                f"{E.DISCLAIMER}"}] +
        [{"Sheet": names[k], "What it holds": k.replace("_", " ")} for k in tables])
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        contents.to_excel(xw, sheet_name="Contents", index=False)
        for k, df in tables.items():
            df.to_excel(xw, sheet_name=names[k], index=False)
        for ws in xw.book.worksheets:
            for col in ws.columns:
                width = max((len(str(c.value)) if c.value is not None else 0) for c in col[:200])
                ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 60)
            ws.freeze_panes = "A2"
    return buf.getvalue()


# ------------------------------------------------------------------ markdown report
def _md(df, money_cols=(), pct_cols=(), num_cols=()):
    d = df.copy()
    for c in d.columns:
        if c in pct_cols:
            d[c] = d[c].map(lambda v: f"{v:.0%}")
        elif "per MW" in str(c) and "$M" in str(c):
            d[c] = d[c].map(lambda v: f"{v:,.2f}" if isinstance(v, (int, float)) else v)
        elif c in money_cols or "$M" in str(c):
            d[c] = d[c].map(lambda v: f"{v:,.1f}" if isinstance(v, (int, float)) else v)
        elif c in num_cols:
            d[c] = d[c].map(lambda v: f"{v:,.0f}" if isinstance(v, (int, float)) else v)
        else:
            d[c] = d[c].map(_num)
    return d.to_markdown(index=False, disable_numparse=True)


def _num(v):
    """Same number style as the app tables: whole numbers with separators, else 2 decimals."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return "" if v is None else v
    if v != v:
        return ""
    return f"{v:,.0f}" if abs(v) >= 100 or float(v).is_integer() else f"{v:,.2f}"


def markdown_report(res, narrative: str = "", narrative_src: str = "") -> str:
    i, h = res["inputs"], headline(res)
    rec = res["recommendation"]
    dev = in_development(res)
    out = [f"# RackReady AI report: {i['project_name']}",
           f"_Generated {date.today().isoformat()} · {E.ESTIMATE_NOTE} 2026 US dollars. "
           f"Sources last checked {E.SOURCES_CHECKED}._",
           "## Summary",
           f"- **Project:** {i['project_type']}, {i['region']}, {E.RESILIENCE[i['resilience']]}",
           f"- **Design:** {h['platform']}, {h['kw']:,.0f} kW/rack, {h['racks']:,} racks, {h['it_mw']:,.1f} MW IT, {h['cooling']}",
           (f"- **{h['label_total']}:** {IN_DEV} (no verified figure; working lines below are estimates)"
            if dev["cost"] else
            f"- **{h['label_total']}:** {money(h['total'])} ({money(h['per_mw'])} per MW IT); every line ticked: "
            f"{money(h['total_all'])}"),
           "- **Not in the total (unticked):** " + (", ".join(h["excluded"]) if h["excluded"] else "none"),
           (f"- **Payback and value:** {IN_DEV}" if dev["returns"] else
            f"- **Payback (incl. IT, from ready-for-service):** {yrs(h['payback'])}; NPV {money(h['npv'])}"),
           f"- **Ready for IT:** {h['rfs_text']}",
           f"- **Verdict:** {rec['headline']}. {rec['detail']}",
           f"- **Key design:** {key_design_line(res)}"]
    if dev["items"]:
        out.append(f"**{IN_DEV}** (not in the totals or headlines)\n\n" + "\n".join(f"- {a}: {b}" for a, b in dev["items"]))
    if res["warnings"]:
        out.append("**Warnings**\n\n" + "\n".join(f"- {w}" for w in res["warnings"]))
    out += ["## Costs (end to end; the total is the sum of the ticked lines)", _md(cost_table(res))]
    if res["mode"] == "greenfield":
        out += ["### Facility construction by trade group", _md(group_table(res), pct_cols=("Share",))]
        dt = dsx_tables(res)
        if dt:
            out += ["## NVIDIA DSX POD", "Tags: Sourced = public figure; Estimate = derived with the stated method; "
                    "Claim = vendor statement; Input = no public basis, you enter it.",
                    dt["dsx_pod_summary"].to_markdown(index=False), "### What the POD includes",
                    pd.DataFrame(DX.SCOPE, columns=["Item", "Scope", "Basis"]).to_markdown(index=False),
                    "### Cost changes",
                    dt["dsx_pod_cost_buildup"].to_markdown(index=False), "### POD clock (the last mile)",
                    dt["dsx_pod_clock"].to_markdown(index=False), "### Ten site checks",
                    dt["dsx_pod_site_checks"].to_markdown(index=False), "### Facts vs estimates",
                    dt["dsx_pod_facts_vs_estimates"].to_markdown(index=False)]
    else:
        out += ["### Current vs future-ready (like-for-like construction cost)", _md(fitout_compare_table(res))]
    f = horizon(res)
    out.append("## Future-ready horizon")
    if f.get("active"):
        out += [f"Horizon **{f['horizon']}**: {f['horizon_text']} {E.target_sentence(f)}; probability it is deployed here {f['probability']:.0%} (assumption). "
                f"Best path: **{f['best']}**.",
                _md(future_table(res)), "### Day one vs target design", _md(compare_table(res), num_cols=("Day one", "Future target")),
                "### Provisions", pd.DataFrame(f["provisions"]).rename(columns=str.title).to_markdown(index=False)]
    else:
        out.append(f["reason"])
    out += ["## Design calculations",
            "US units with SI in brackets. Formulas use standard engineering relations "
            "(three-phase current, heat-transfer flow, refrigeration tons).",
            design_table(main_design(res)).drop(columns=["Section"]).to_markdown(index=False)]
    x = res["design"] if res["mode"] == "greenfield" else res["future"]
    out += ["## Operations & ROI", _md(opex_table(x)),
            f"Revenue year 1: {money(x['revenue'])} at ${x['gpu_price']:.2f}/GPU-hr and {i['utilization']:.0%} "
            f"utilization; rental price change {float(i.get('price_change') or 0):+.0%}/yr, reset at hardware refresh "
            "(assumption)."]
    if res["mode"] == "greenfield":
        out += ["### ROI sensitivity (one driver at a time)", _md(sensitivity_table(res))]
    sch = res["design"]["schedule"] if res["mode"] == "greenfield" else res["schedule"]
    S = res["cx"]["schedule"]
    out += ["## Schedule & risks",
            f"Ready for IT (substantial completion) {S['range_text']} (central case month {S['sc']:.0f}). Notice to "
            f"proceed about month {S['ntp']:.0f}; build {S['build_months']:.1f} months"
            f"{' (auto from MW)' if S['build_months_auto'] else ''}; energization starts about month "
            f"{S['energization']:.0f}. Work week {S['overtime_hours']} h, weather +{S['weather']:.0%}, congestion "
            f"+{S['congestion']:.0%}. Range: shortest published lead times without weather allowance, to the longest "
            "lead times with 10% more weather and productivity allowance.",
            *([f"### Phased delivery ({S['phased']['count']} phases of {S['phased']['phase_mw']:,.0f} MW, "
               f"{S['phased']['stagger']:,.0f} months apart)",
               "\n".join(f"- {x}" for x in S["phased"]["steps"]),
               phase_table(res).to_markdown(index=False),
               f"Full campus ready for IT {S['phased']['campus_range_text']}."] if S["phased"]["count"] > 1 else []),
            "### What sets the finish", _md(schedule_table(sch), num_cols=("Months",)),
            "### When to order (reverse schedule with buffer)", order_by_table(res).to_markdown(index=False),
            "### Phases", gantt_table(res).to_markdown(index=False),
            "### Risk register (active)", risk_table(res, True).to_markdown(index=False),
            *([] if res["mode"] != "greenfield" else
              ["### Cost and schedule risk (Monte Carlo, P50 and P80)",
               _md(monte_carlo_tables(res)["risk_p50_p80"], num_cols=("Estimate", "P50", "P80")),
               "\n".join(f"- {x}" for x in monte_carlo_tables(res)["risk_method"]["How it is worked out"])]),
            "### How to avoid delays", "\n".join(f"- {x}" for x in G.HOW_TO_AVOID),
            "### Common causes of delay and proven fixes", delays_table().to_markdown(index=False),
            "### Long-lead equipment (2026)", _md(long_lead_table()), CX.TURBINE_NOTE]
    T = cx_tables(res)
    lb = res["cx"]["load_banks"]
    out += ["## Build & commission", CX.HARD_STOP,
            "### Commissioning levels", T["cx_levels"].to_markdown(index=False),
            "### Integrated systems test scenarios", T["ist_scenarios"].to_markdown(index=False),
            "### Load banks", "\n".join(f"- {n}" for n in lb["notes"]),
            "### Handoff feeds", T["handoff_feeds"].to_markdown(index=False),
            "### IT-readiness sequence", T["it_readiness"].to_markdown(index=False),
            "### QA checklists", T["checklists"].to_markdown(index=False),
            "## Stage gates", T["stage_gates"].to_markdown(index=False),
            "## Specification quick reference", T["spec_reference"].to_markdown(index=False),
            "## Codes and standards to follow", CD.CODES_NOTE, codes_table().drop(columns=["Group"]).to_markdown(index=False),
            "### Confirm locally", "\n".join(f"- [ ] {x}" for x in CD.CONFIRM_LOCALLY),
            "## US procurement (long-lead packages)", PR.TARIFF_2026, procurement_table().to_markdown(index=False),
            "### Verified suppliers and sources", PR.DISCLAIMER,
            supplier_table().drop(columns=["URL"]).to_markdown(index=False),
            "## How it works", how_it_works_table().to_markdown(index=False)]
    out += ["## Benchmark checks", _md(checks_table(res))]
    if narrative:
        out += ["## Narrative", f"_{narrative_src}_", narrative]
    out.append(f"_{G.LEGAL} {G.TRADEMARKS} Sources and ranges: docs/VERIFICATION.md; terms of use: TERMS.md "
               "(both in the project repository)._")
    return "\n\n".join(out)


def _order_line(res) -> str:
    first = [x for x in res["cx"]["schedule"]["items"] if not x["flag"].startswith("After")]
    if not first:
        return "All long-lead orders can follow notice to proceed."
    return "Order first: " + "; ".join(f"{x['item'].split(' (')[0]} (order it {x['order_ahead']:,.0f} months before "
                                       f"you need it, RFQ at month {max(x['rfq'], 0):.0f})" for x in first[:3]) + "."


# ------------------------------------------------------------------ one-page PDF
def _latin(s: str) -> str:
    rep = {"≤": "<=", "≥": ">=", "→": "->", "·": "-", "✓": "ok", "⚠": "!", "√": "sqrt", "–": "-", "—": "-",
           "’": "'", "“": '"', "”": '"', "×": "x", "°": " deg", "³": "3", "²": "2", "ρ": "rho", "Δ": "d"}
    for a, b in rep.items():
        s = s.replace(a, b)
    return s.encode("latin-1", "replace").decode("latin-1")


def pdf_report(res) -> bytes:
    """One-page summary: headline numbers, how the money is made, what moves it, key assumptions, sources, date."""
    from fpdf import FPDF
    from ui_common import plain

    i, h = res["inputs"], headline(res)
    dev = in_development(res)
    x = res["design"] if res["mode"] == "greenfield" else res["future"]
    p = res["design"]["platform"] if res["mode"] == "greenfield" else res["platform"]
    pdf = FPDF(orientation="P", unit="mm", format="Letter")
    pdf.set_compression(False)          # small file; keeps the text searchable by simple tools and the tests
    pdf.set_auto_page_break(False)
    pdf.set_margins(14, 12, 14)
    pdf.add_page()
    W = pdf.w - 28

    def text(s, size=8.5, style="", h_=4.2, color=(30, 30, 30)):
        pdf.set_font("Helvetica", style, size)
        pdf.set_text_color(*color)
        pdf.multi_cell(W, h_, _latin(plain(s)), new_x="LMARGIN", new_y="NEXT")

    def head(s):
        pdf.ln(1.5)
        pdf.set_font("Helvetica", "B", 10.5)
        pdf.set_text_color(70, 120, 0)
        pdf.cell(W, 5.5, _latin(s), new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(118, 185, 0)
        pdf.line(14, pdf.get_y(), 14 + W, pdf.get_y())
        pdf.ln(1)

    def table(rows, widths, size=8, bold_first=True):
        pdf.set_text_color(30, 30, 30)
        for r_i, r in enumerate(rows):
            pdf.set_font("Helvetica", "B" if (bold_first and r_i == 0) else "", size)
            for c_i, (cell, w) in enumerate(zip(r, widths)):
                pdf.cell(w, 4.4, _latin(plain(str(cell)))[:int(w * 0.68)], border=0, align="L")
            pdf.ln(4.4)

    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(20, 20, 20)
    pdf.cell(W, 8, _latin(f"RackReady AI - {i['project_name']}"), new_x="LMARGIN", new_y="NEXT")
    text(f"{p['label']} | {h['racks']:,} racks | {h['it_mw']:,.0f} MW of IT load | {i['region']} | "
         f"generated {date.today().strftime('%d %B %Y')}", 8, color=(90, 90, 90))
    text(E.DISCLAIMER, 8, style="I", color=(90, 90, 90))
    head("Headline numbers")
    ready = h["rfs_text"].replace(" from start", "")
    dx = res["design"].get("dsx") if res["mode"] == "greenfield" else None
    if dx and dx.get("active"):
        ready = IN_DEV if dev["first"] else f"month {dx['schedule']['first_token_month']:.0f} (first computing)"
    table([["Total cost to build", "Cost per megawatt", "Ready to run", "Pays back in"],
           [IN_DEV if dev["cost"] else money(h["total"]), IN_DEV if dev["cost"] else money(h["per_mw"]), ready,
            IN_DEV if dev["returns"] else yrs(h["payback"])]], [W / 4] * 4, size=9.5)
    if not dev["cost"] and h["excluded"]:
        text("Total excludes: " + "; ".join(h["excluded"]) + ".", 7.5, color=(90, 90, 90), h_=3.6)
    head("How the money is made")
    if dev["returns"]:
        text("In development: no verified payback or value for this case.")
    else:
        rows = [["View", "Revenue, year 1", "Payback", "Net present value"],
                [f"Renting GPUs at ${x['gpu_price']:.2f} per GPU-hour", money(x["revenue"]), yrs(x["payback"]),
                 money(x["npv"])]]
        L = x.get("lease")
        if L:
            rows.append([f"Facility only, leased at ${L['rate']:.2f} per kW per month", money(L["revenue"]),
                         yrs(L["payback"]), money(L["npv"])])
        t = x.get("token") or {}
        if t.get("status") == "Sourced":
            rows.append(["Selling tokens (DeepSeek R1, ceiling)", money(t["revenue"]), yrs(t["payback"]),
                         money(t["npv"])])
        elif t:
            rows.append(["Selling tokens (DeepSeek R1)", IN_DEV, IN_DEV, IN_DEV])
        table(rows, [W * 0.43, W * 0.19, W * 0.17, W * 0.21])
        b = x.get("breakeven") or {}
        if b.get("rate_life_payback"):
            text(f"What has to be true: ${b['rate_life_payback']:.2f} per GPU-hour to pay back within the "
                 f"{b['life_years']}-year hardware life" + (f"; ${b['rate_3yr_payback']:.2f} for 3 years"
                                                           if b.get("rate_3yr_payback") else "")
                 + f" (today ${x['gpu_price']:.2f}).", 8)
        rows = E.payback_drivers(res)
        if rows:
            head("What moves the return most (change in years to pay back)")
            def chg(v, base):
                if v is None:
                    return "does not pay back"
                return "no change" if base is None or abs(v - base) < 0.05 else f"{v - base:+.1f} years"
            table([["Driver", "Worse", "Better"]] +
                  [[r["driver"], f"{r['worse_label']}: {chg(r['worse'], r['base'])}",
                    f"{r['better_label']}: {chg(r['better'], r['base'])}"] for r in rows], [W * 0.36, W * 0.32, W * 0.32])
    head("Key assumptions")
    for line in [
        f"Rack: {p['label']}, {p['kw']:,.0f} kW, {p['gpus']} GPUs. {p.get('rate_note', '')}",
        f"Power price ${x['power_cost']:.3f} per kWh; {i['utilization']:.0%} of GPU-hours sold; rental rate held for "
        f"each 3-year contract, then {float(i.get('price_change') or 0):+.0%} a year; hardware refreshed every 5 "
        "years at 70% of its price; 8% discount rate.",
        f"Contingency {float(i.get('contingency') or 0):.0%} of construction, applied once; cost growth "
        f"{float(i.get('escalation') or 0):.0%} a year to the middle of construction; owner costs "
        f"{float(i.get('owner_pct') or 0):.0%}.",
    ]:
        text("- " + line, 7.6, h_=3.7)
    if dev["items"]:
        head("In development (not in the totals or headlines)")
        for a, b_ in dev["items"]:
            text(f"- {a}: {b_}", 7.6, h_=3.7)
    head("Sources (last checked " + E.SOURCES_CHECKED + ")")
    text("NVIDIA Vera Rubin NVL72 reference architecture (docs.nvidia.com); NVIDIA DSX POD technical blog "
         "(developer.nvidia.com, 21 Oct 2026); GPU rental prices: amcompute.com, runware.ai/compute, stninc.com/pricing; "
         "rack prices: Morgan Stanley (May 2026) and Bernstein (Jun 2026) as reported; lease rates and power prices: "
         "CBRE North America Data Center Trends H1 2026; token throughput: SemiAnalysis InferenceX; token prices: "
         "OpenRouter; contingency: AACE International. Full list with links: docs/VERIFICATION.md.", 7.2, h_=3.5)
    pdf.set_y(-13)
    text(f"{G.LEGAL} {G.TRADEMARKS}", 6, color=(110, 110, 110), h_=2.7)
    return bytes(pdf.output())


# ------------------------------------------------------------------ build & commission checklist PDF (multi-page)
def checklist_pdf(res) -> bytes:
    from fpdf import FPDF

    i = res["inputs"]
    cx = res["cx"]
    T = cx["tables"]
    pdf = FPDF(orientation="P", unit="mm", format="Letter")
    pdf.set_auto_page_break(True, 12)
    pdf.set_margins(14, 12, 14)
    pdf.add_page()
    W = pdf.w - 28

    def text(s, size=8.5, style="", h_=4.2, color=(30, 30, 30)):
        pdf.set_font("Helvetica", style, size)
        pdf.set_text_color(*color)
        pdf.multi_cell(W, h_, _latin(s), new_x="LMARGIN", new_y="NEXT")

    def head(s, size=11):
        pdf.ln(2)
        pdf.set_font("Helvetica", "B", size)
        pdf.set_text_color(70, 120, 0)
        pdf.multi_cell(W, 5.5, _latin(s), new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(118, 185, 0)
        pdf.line(14, pdf.get_y(), 14 + W, pdf.get_y())
        pdf.ln(1)

    def box(s):
        pdf.set_font("Helvetica", "", 8.5)
        pdf.set_text_color(30, 30, 30)
        y = pdf.get_y()
        if y > pdf.h - 20:
            pdf.add_page()
            y = pdf.get_y()
        pdf.rect(14, y + 0.8, 2.8, 2.8)
        pdf.set_x(19)
        pdf.multi_cell(W - 5, 4.2, _latin(s), new_x="LMARGIN", new_y="NEXT")

    S = cx["schedule"]
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(W, 7, _latin(f"Build & commission checklist - {i['project_name']}"), new_x="LMARGIN", new_y="NEXT")
    text(f"{i['project_type']} | generated {date.today().isoformat()} | notice to proceed about month {S['ntp']:.0f} | "
         f"ready for IT {S['range_text']}. {E.DISCLAIMER} {G.LEGAL} Field use: confirm every value against the "
         "project specifications, the approved submittals and the AHJ.", 8, color=(90, 90, 90))
    head("Liquid-loop hard stop")
    text(CX.HARD_STOP, 8.5, "B")
    head("When to order")
    for r in T["order_by"]:
        box(f"{r['Item']}: {r['Order ahead']}. Send RFQ by month {r['Send RFQ (months after start)']}, place PO by "
            f"month {r['Place PO (months after start)']}, needed on site at month "
            f"{r['Needed on site (months after start)']}. {r['Flag']}.")
    head("Commissioning levels L1-L5")
    for c in T["cx_levels"]:
        text(f"{c['Level']} {c['Name']}", 9, "B")
        text(f"Proves: {c['Proves']}")
        box(f"Entry: {c['Entry']}")
        box(f"Exit: {c['Exit']}")
        text(f"Witnesses: {c['Witnesses']}", 8, color=(90, 90, 90))
    head("Integrated systems test scenarios")
    for r in T["ist_scenarios"]:
        box(f"{r['Scenario']}: {r['Pass criteria']}")
    head("Load banks")
    for n in cx["load_banks"]["notes"]:
        box(n)
    head("Handoff feeds")
    for r in T["handoff_feeds"]:
        text(r["Feed"], 9, "B")
        text(f"Scope: {r['Scope boundary']}  Spec: {r['Spec']}")
        box(f"Test: {r['Test']}")
        text(f"Common failure: {r['Common failure']}  Prevention: {r['Prevention']}", 8, color=(90, 90, 90))
    head("IT-readiness sequence (30 steps)")
    for r in T["it_readiness"]:
        box(f"{r['Step']}. {r['Activity']}")
    cur = None
    for r in T["checklists"]:
        if r["Checklist"] != cur:
            cur = r["Checklist"]
            head(f"QA checklist: {cur}", 10)
        box(r["Item"])
    head("Codes and standards to follow (latest editions; confirm the adopted edition with the AHJ)")
    for c in CD.CODES:
        box(f"{c[0]} ({c[2]}): {c[4]}")
    head("Confirm locally")
    for x in CD.CONFIRM_LOCALLY:
        box(x)
    head("How to avoid delays")
    for x in G.HOW_TO_AVOID:
        box(x)
    head("Active risks")
    for r in cx["risks"]:
        if r["active"]:
            box(f"{r['category']} (impact {r['impact_low']}-{r['impact_high']} months; owner {r['owner']}; "
                f"{r['phase']}): trigger {r['trigger']}. Mitigation: {r['mitigation']}")
    return bytes(pdf.output())


# ------------------------------------------------------------------ outputs still in development
IN_DEV = "In development"


# Published facility benchmarks ($ per MW, no GPUs). Scope read 2 Dec 2026.
BENCH_BERNSTEIN_PER_GW = 15e9          # land, buildings, substations, mechanical, electrical, cooling; per GW of facility power
BENCH_BERNSTEIN_RACK_SHARE = 0.78      # racks are about 78% of facility power (PUE 1.15, racks 90% of IT), Bernstein's ratio
BENCH_BERNSTEIN_URL = ("https://www.investing.com/news/technology-news/"
                       "what-it-costs-to-deploy-1gw-of-nvidia-vera-rubin-infrastructure-4740730")
BENCH_CW_PER_MW = 17.6e6               # all-in greenfield, most modern US/Canada facilities: land, site, power, build, contingency
BENCH_CW_RANGE = (8.9e6, 23.3e6)
BENCH_CW_URL = ("https://ir.cushmanwakefield.com/news/press-release-details/2026/Cushman--Wakefield-Releases-2026-Data-"
                "Center-Development-Cost-Guide-Citing-21-Rise-in-Per-MW-Construction-Costs/default.aspx")
BENCH_AI_PREMIUM = 0.10                # AI / liquid-cooled builds about 10% above comparable builds (2025-26 cost index)


def benchmark_bridge(res):
    """Plain bridge from each published benchmark to this project's cost per MW (greenfield only), or None.
    Every step is a line the app already computes; the unexplained remainder is shown, not forced to zero."""
    if res["mode"] != "greenfield":
        return None
    d = res["design"]
    c, mw = d["cost"], max(d["it_mw"], 1e-9)
    per = lambda v: v / mw                                          # noqa: E731
    spares = d["capex"] - d["construction_basis"]
    ours_same_b = per(c["base"] + c.get("region_adj", 0.0) + c["land"] + c["interconnect"])   # location factor included
    b0 = BENCH_BERNSTEIN_PER_GW / (1000 * BENCH_BERNSTEIN_RACK_SHARE)
    after = [("Contingency raised to 15% (the base holds 4%)", per(c["contingency_adj"])),
             ("Owner costs (3%)", per(c["owner"])),
             ("Cost growth to the middle of construction (6% a year)", per(d["escalation"])),
             ("Spares and first fill", per(spares))]
    bern = [("Investment-bank estimate for Vera Rubin sites (Bernstein, Jun 2026): $15B per GW of facility power, "
             "including land, buildings, substations, power and cooling = $19.2M per MW of rack load (racks are about "
             "78% of facility power)", b0),
            ("Difference on the same scope (building, power, cooling, land, utility connection, 2026 dollars)",
             ours_same_b - b0)] + after
    ours_2026 = per(d["capex"] - d["escalation"])
    cw0, prem = BENCH_CW_PER_MW, BENCH_CW_PER_MW * BENCH_AI_PREMIUM
    cw = [("2026 Data Center Development Cost Guide average (Cushman & Wakefield): $17.6M per MW, all-in, most "
           "modern facilities, including land and contingency", cw0),
          ("Liquid-cooled AI premium, about 10% (2025-26 cost index)", prem),
          ("Remainder the guide does not break out (15% contingency here; backup power and liquid cooling sized for "
           "227 kW racks)", ours_2026 - cw0 - prem),
          ("Same scope here, in 2026 dollars", ours_2026),
          ("Cost growth to the middle of construction (6% a year)", per(d["escalation"]))]
    total = per(d["capex"])
    return {"total": total, "bernstein": bern, "cw": cw, "cw_range": BENCH_CW_RANGE, "ours_2026": ours_2026,
            "same_scope_diff": ours_same_b - b0, "same_scope_pct": ours_same_b / b0 - 1,
            "sources": [("Bernstein, as reported", BENCH_BERNSTEIN_URL), ("2026 Data Center Development Cost Guide", BENCH_CW_URL)]}


def in_development(res) -> dict:
    """Outputs with no verifiable source or sound derivation: shown as 'In development', kept out of headlines."""
    items = []
    p = res["design"]["platform"] if res["mode"] == "greenfield" else res["platform"]
    status = p.get("status")
    cost = ret = first = False
    if status in ("announced", "estimated"):
        cost = ret = True
        items.append(("Cost, cost per megawatt, payback and value for " + p["label"],
                      "rack price, facility cost and rental price have no public figure for this platform"))
    x = res["design"] if res["mode"] == "greenfield" else res["future"]
    t = x.get("token") or {}
    if t.get("status") == IN_DEV:
        items.append(("Token revenue view for " + p["label"], t.get("why", "")))
    dx = res["design"].get("dsx") if res["mode"] == "greenfield" else None
    if dx and dx.get("active"):
        if dx["it"].get("assumed"):
            cost = ret = True
            items.append(("NVIDIA DSX POD total cost, payback and value",
                          "no public POD integration price; enter the POD maker's quote to show them"))
        if dx["schedule"].get("lead_assumed") or not dx["schedule"].get("lead_given"):
            first = True
            items.append(("NVIDIA DSX POD first computing date",
                          "no public POD lead time; enter the POD maker's lead time to show it"))
        for name, _scope, basis in getattr(DX_MOD, "SCOPE", []):
            if _scope == IN_DEV:
                items.append((f"DSX POD scope: {name}", "not stated by NVIDIA"))
    return {"cost": cost, "returns": ret, "first": first, "items": items}
