"""
RackReady AI - earned value (project controls) on top of the estimate and schedule.

Baseline: each ticked cost line becomes a work package with a budget (BAC) and a planned start and finish
month taken from the phase schedule. Planned value is spread evenly between start and finish.
Progress: the user enters % complete and actual cost per package (table or CSV upload).

Standard earned value formulas (status month t):
  PV  = BAC x planned % complete at t        EV  = BAC x actual % complete      AC = actual cost to date
  SV  = EV - PV       CV  = EV - AC          SPI = EV / PV                      CPI = EV / AC
  EAC = BAC / CPI (cost trend continues)     EAC (CPI x SPI) = AC + (BAC - EV) / (CPI x SPI)
  ETC = EAC - AC      VAC = BAC - EAC        TCPI = (BAC - EV) / (BAC - AC)
"""
from __future__ import annotations

import io

import pandas as pd

COLUMNS = ["Work package", "Budget ($)", "Planned start (month)", "Planned finish (month)", "% complete",
           "Actual cost ($)"]


def _phase_start(S, prefix, default):
    for p in S["phases"]:
        if p["phase"].startswith(prefix):
            return p["start"]
    return default


def windows(res) -> dict:
    """Planned (start, finish) month per cost-line key, from the schedule."""
    S = res["cx"]["schedule"]
    ntp, en, cx, sc = S["ntp"], S["energization"], S["cx_start"], S["sc"]
    mep = _phase_start(S, "MEP rough-in", ntp)
    design_end = next((p["end"] for p in S["phases"] if p["phase"].startswith("Design:")), ntp)
    site_end = next((p["end"] for p in S["phases"] if p["phase"].startswith("Site work")), ntp + 3)
    return {"land": (0.0, site_end), "interconnect": (0.0, en), "design": (0.0, max(design_end, ntp)),
            "facility": (ntp, sc), "fiber": (mep, sc), "racks": (mep, sc), "security": (mep, sc),
            "commissioning": (cx, sc), "contingency": (ntp, sc), "spares": (en, sc), "onsite": (ntp, en),
            "gpu": (sc, sc + 3.0), "fabric": (sc, sc + 3.0)}


def management_reserve(res) -> float:
    """Planning contingency in the ticked lines. It is a reserve held outside the performance measurement baseline
    (standard earned value practice, e.g. EIA-748): it earns no value until it is moved into a work package."""
    cl = res["design"]["cost_lines"]
    on = any(r["key"] == "contingency" and r["included"] for r in cl["rows"])
    return float(cl.get("carve", {}).get("contingency", 0.0)) if on else 0.0


def baseline(res) -> pd.DataFrame:
    """Work packages from the ticked cost lines (budget = line amount), with zero progress. The planning contingency
    is held outside the baseline as management reserve (see management_reserve); escalation stays in, as its own
    work package, because it is expected price growth on the works."""
    W = windows(res)
    S = res["cx"]["schedule"]
    reserve = management_reserve(res)
    rows = []
    for r in res["design"]["cost_lines"]["rows"]:
        amt = r["amount"] - (reserve if r["key"] == "contingency" else 0.0)
        if not r["included"] or amt <= 0.5:
            continue
        label = "Escalation (to the construction mid-point)" if r["key"] == "contingency" else r["label"]
        s, f = W.get(r["key"], (S["ntp"], S["sc"]))
        rows.append({"Work package": label, "Budget ($)": round(amt), "Planned start (month)": round(s, 1),
                     "Planned finish (month)": round(max(f, s + 0.1), 1), "% complete": 0.0, "Actual cost ($)": 0.0})
    return pd.DataFrame(rows, columns=COLUMNS)


def planned_pct(start: float, finish: float, t: float) -> float:
    if t <= start:
        return 0.0
    if t >= finish:
        return 1.0
    return (t - start) / (finish - start)


def example_progress(base: pd.DataFrame, status_month: float) -> pd.DataFrame:
    """Illustrative progress only: work 10% behind plan and costing 8% more than earned."""
    df = base.copy()
    for n, r in df.iterrows():
        pp = planned_pct(r["Planned start (month)"], r["Planned finish (month)"], status_month)
        done = round(100 * pp * 0.9, 1)
        df.at[n, "% complete"] = done
        df.at[n, "Actual cost ($)"] = round(r["Budget ($)"] * done / 100 * 1.08)
    return df


def read_csv(data: bytes | str) -> pd.DataFrame:
    """Load a progress CSV with the template columns; raises ValueError with a plain message."""
    text = data.decode("utf-8-sig") if isinstance(data, bytes) else data
    df = pd.read_csv(io.StringIO(text))
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing))
    df = df[COLUMNS].copy()
    for c in COLUMNS[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    return df


def _ratio(a, b):
    return a / b if b else None


def compute(df: pd.DataFrame, status_month: float) -> dict:
    rows = []
    for _, r in df.iterrows():
        bac = float(r["Budget ($)"])
        pv = bac * planned_pct(float(r["Planned start (month)"]), float(r["Planned finish (month)"]), status_month)
        pct = min(max(float(r["% complete"]), 0.0), 100.0) / 100
        ev = bac * pct
        ac = max(float(r["Actual cost ($)"]), 0.0)   # a negative actual cost is a typing error, not a credit
        rows.append({"Work package": r["Work package"], "BAC": bac, "PV": pv, "EV": ev, "AC": ac, "SV": ev - pv,
                     "CV": ev - ac, "SPI": _ratio(ev, pv), "CPI": _ratio(ev, ac)})
    t = pd.DataFrame(rows)
    BAC, PV, EV, AC = (float(t[c].sum()) if len(t) else 0.0 for c in ("BAC", "PV", "EV", "AC"))
    spi, cpi = _ratio(EV, PV), _ratio(EV, AC)
    eac = BAC / cpi if cpi else None
    eac2 = AC + (BAC - EV) / (cpi * spi) if (cpi and spi) else None
    tot = {"BAC": BAC, "PV": PV, "EV": EV, "AC": AC, "SV": EV - PV, "CV": EV - AC, "SPI": spi, "CPI": cpi,
           "EAC": eac, "EAC_cpi_spi": eac2, "ETC": (eac - AC) if eac is not None else None,
           "VAC": (BAC - eac) if eac is not None else None, "TCPI": _ratio(BAC - EV, BAC - AC),
           "has_progress": EV > 0 or AC > 0}
    return {"rows": t, "totals": tot}


def pv_curve(df: pd.DataFrame, months: float, step: float = 1.0) -> pd.DataFrame:
    """Cumulative planned value by month (the baseline S-curve)."""
    out, m = [], 0.0
    while m <= months + 1e-9:
        pv = sum(float(r["Budget ($)"]) * planned_pct(float(r["Planned start (month)"]),
                                                      float(r["Planned finish (month)"]), m) for _, r in df.iterrows())
        out.append({"Month": m, "Planned value ($)": pv})
        m += step
    return pd.DataFrame(out)
