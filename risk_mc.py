"""
RackReady AI - Monte Carlo cost and schedule risk (planning level).

Deterministic: a fixed random seed, so the same inputs always give the same P50 and P80.

Method (every step is shown in the app):
  1. Base ready-for-IT month: triangular(low, typical, high) from the schedule range (shortest to longest lead
     times and weather allowance).
  2. Each active risk occurs with its probability. When it occurs its delay is triangular(low, mode, high)
     months, mode = low + (high - low) / 3 (most delays sit near the low end, with a long tail).
  3. Pre-construction risks that slow design, permits or the site (not the utility date) first use up the float
     between the field-work path and the utility power date; only the excess delays ready for IT. Utility,
     transmission and power-supply risks delay the power date directly and get no float.
  4. Delays overlap: the largest occurring delay counts in full and each other occurring delay counts at
     OVERLAP (30%), because several risks hit the same months.
  5. Base cost: the ticked non-IT lines WITHOUT the planning contingency (contingency is applied once: the run
     replaces it) x triangular(0.90, 1.00, 1.20) (pricing spread at this stage, skewed
     high), plus the ticked IT lines x triangular(0.90, 1.00, 1.10).
  6. Cost of delay: each month of delay adds TIME_COST_PCT of the facility cost (extended site overheads, owner
     team, insurance, standby) plus escalation on the half of the works not yet bought.
  7. P50 / P80 = the 50th / 80th percentile of the simulated results.
  8. Bridging-power risks (gas supply, turbine availability) enter the run only when on-site or bridging power is
     ticked; otherwise ready for IT already waits for the utility date and they cannot move it.
No revenue is included in the cost; lost revenue per month of delay is reported separately.
"""
from __future__ import annotations

import numpy as np

SEED = 20261201
ITERATIONS = 5000
OVERLAP = 0.30
TIME_COST_PCT = 0.005            # of facility cost per month of delay (assumption)
COST_SPREAD = (0.90, 1.00, 1.20)  # non-IT ticked lines (assumption)
IT_SPREAD = (0.90, 1.00, 1.10)    # IT lines (assumption)


# Assumed planning probability that each risk occurs (0-1). Generic starting values for the Monte Carlo;
# replace them with the project's own risk-workshop values in the app.
RISK_PROBABILITY = {
    "Utility interconnection": 0.40, "Long-lead equipment": 0.40,
    "Permits and environmental (air, stormwater, wetlands)": 0.30, "Geotechnical and contamination": 0.20,
    "Labor availability": 0.40, "Density or scope change": 0.30, "Design coordination": 0.50,
    "Slab flatness and floor loading": 0.20, "Liquid-loop leaks and cleanliness": 0.30,
    "CDU redundancy and coolant supply": 0.20, "IST failure or load-bank availability": 0.30, "Weather": 0.40,
    "OT cybersecurity": 0.10, "Trade policy and supply shocks": 0.30, "Safety incident": 0.10,
    "Clean-agent supply": 0.20, "Roadmap uncertainty": 0.30, "Community opposition": 0.25,
    "Water supply and wastewater": 0.20, "Transmission constraints": 0.30, "Gas supply for on-site power": 0.30,
    "Financing": 0.20, "Bridging power availability": 0.30,
}
DEFAULT_RISK_PROBABILITY = 0.25

# Calibration (Round 7). The per-risk values above are generic workshop starting points, not sourced. They are
# scaled by one factor so that, on the reference project (100 MW AI campus preset), the simulated chance of
# finishing more than 3 months after the deterministic date matches published 2026 evidence: a satellite-imagery
# study (reported 22 Apr 2026) found nearly 40% of data center projects due in 2026 likely to miss their dates by
# more than three months, and a Feb 2026 pipeline outlook put 30-50% of 2026 large-site capacity at risk of delay.
CAL_TARGET = 0.40          # share of projects more than CAL_THRESHOLD months late (sourced, see above)
CAL_RANGE = (0.30, 0.50)   # published range
CAL_THRESHOLD = 3.0        # months
CAL_SOURCE = ("nearly 40% of data center projects due in 2026 likely to miss completion by more than 3 months "
              "(satellite-imagery study, trade press 22 Apr 2026); 30-50% of the 2026 pipeline at risk of delay "
              "(pipeline outlook, Feb 2026)")
CALIBRATION = 0.232        # calibrate() on the 100 MW preset (Round 7, 2 Dec 2026); re-run it if risks change


# Risks that move the utility power date itself (no float against the power wait)
POWER_DATE_RISKS = {"Utility interconnection", "Transmission constraints", "Gas supply for on-site power",
                    "Bridging power availability"}


def calibrate(res, target: float = CAL_TARGET, threshold: float = CAL_THRESHOLD) -> float:
    """Factor k on every base probability so P(ready for IT > deterministic + threshold) = target (bisection)."""
    global CALIBRATION
    keep = CALIBRATION
    lo, hi = 0.05, 4.0
    try:
        for _ in range(40):
            CALIBRATION = (lo + hi) / 2
            share = simulate(res, n=3000)["late_share"]
            if share < target:
                lo = CALIBRATION
            else:
                hi = CALIBRATION
        return round((lo + hi) / 2, 3)
    finally:
        CALIBRATION = keep


def schedule_float(res) -> float:
    """Months the design-permits-construction path can slip before it delays ready for IT."""
    S = res["cx"]["schedule"]
    path = (S.get("drivers") or {}).get("Design, permits and construction", S["sc"])
    return max(0.0, S["sc"] - path)


def _tri(rng, lo, mode, hi, n):
    lo, mode, hi = float(lo), float(mode), float(hi)
    if hi - lo < 1e-9:
        return np.full(n, mode)
    mode = min(max(mode, lo), hi)
    return rng.triangular(lo, mode, hi, n)


# Risks that only bite when on-site or bridging power is part of the plan: without it, ready for IT waits for the
# utility date anyway, so a missing gas lateral or turbine cannot move it (they stay in the risk register).
BRIDGING_RISKS = {"Gas supply for on-site power", "Bridging power availability"}


def _case(res) -> dict:
    """The priced case: the greenfield design, or the future-ready fit-out (fit-out is feature-flagged off)."""
    return res.get("design") if res.get("mode") == "greenfield" else res.get("future")


def _bridging_planned(res) -> bool:
    inc = (_case(res) or {}).get("cost_lines", {}).get("include") or {}
    return bool(inc.get("onsite"))


def risk_rows(res) -> list[dict]:
    """Active risks with probability and delay range (editable copy for the app). Bridging-power risks are left out
    unless on-site or bridging power is ticked in the cost lines."""
    bridging = _bridging_planned(res)
    return [{"Risk": r["category"],
             "Probability": min(0.95, CALIBRATION * RISK_PROBABILITY.get(r["category"], DEFAULT_RISK_PROBABILITY)),
             "Delay low (months)": float(r["impact_low"]),
             "Delay high (months)": float(r["impact_high"]),
             "Uses float": bool(r["phase"].startswith("Pre-construction") and r["category"] not in POWER_DATE_RISKS)}
            for r in res["cx"]["risks"] if r["active"] and (bridging or r["category"] not in BRIDGING_RISKS)]


def simulate(res, rows: list[dict] | None = None, n: int = ITERATIONS, seed: int = SEED) -> dict:
    rows = risk_rows(res) if rows is None else rows
    rng = np.random.default_rng(seed)
    S = res["cx"]["schedule"]
    d = _case(res)
    cl = d["cost_lines"]
    i = res["inputs"]
    it_ticked = sum(r["amount"] for r in cl["rows"] if r["included"] and r["key"] in ("gpu", "fabric"))
    non_it = cl["total"] - it_ticked
    # Contingency is applied once: the planning contingency in the estimate is the deterministic allowance for
    # the same pricing and delay risks this run simulates, so the run starts from the estimate WITHOUT it.
    cont_in = (cl.get("carve", {}).get("contingency", 0.0)
               if any(r["key"] == "contingency" and r["included"] for r in cl["rows"]) else 0.0)
    non_it -= cont_in
    facility = (d.get("cost") or {}).get("facility") or float(d.get("construction_cost") or non_it)
    esc = float(i.get("escalation") or 0)
    per_month = facility * TIME_COST_PCT + facility * 0.5 * esc / 12

    flt = schedule_float(res)
    base_t = _tri(rng, S["sc_low"], S["sc"], S["sc_high"], n)
    delays = np.zeros((n, max(len(rows), 1)))
    for k, r in enumerate(rows):
        p = min(max(float(r["Probability"]), 0.0), 1.0)
        lo, hi = sorted((max(float(r["Delay low (months)"]), 0.0), max(float(r["Delay high (months)"]), 0.0)))
        hit = rng.random(n) < p
        dk = _tri(rng, lo, lo + (hi - lo) / 3, hi, n)
        if r.get("Uses float"):
            dk = np.maximum(dk - flt, 0.0)
        delays[:, k] = np.where(hit, dk, 0.0)
    biggest = delays.max(axis=1)
    delay = biggest + OVERLAP * (delays.sum(axis=1) - biggest)
    t = base_t + delay
    cost = (non_it * _tri(rng, *COST_SPREAD, n) + it_ticked * _tri(rng, *IT_SPREAD, n) + delay * per_month)

    def pct(x, q):
        return float(np.percentile(x, q))
    base_p50 = pct(base_t, 50)
    late_share = float((t - S["sc"] > CAL_THRESHOLD).mean())

    contrib = []
    for k, r in enumerate(rows):
        contrib.append({"Risk": r["Risk"], "Probability": float(r["Probability"]),
                        "Expected delay (months)": float(delays[:, k].mean())})
    contrib.sort(key=lambda x: -x["Expected delay (months)"])
    net_month = (d["revenue"] - d["opex"]) / 12
    return {
        "iterations": n, "seed": seed, "base_cost": cl["total"], "contingency_in_estimate": cont_in,
        "base_cost_ex_contingency": cl["total"] - cont_in, "float_months": flt, "base_rfi": S["sc"],
        "cost_p10": pct(cost, 10), "cost_p50": pct(cost, 50), "cost_p80": pct(cost, 80), "cost_p90": pct(cost, 90),
        "rfi_p10": pct(t, 10), "rfi_p50": pct(t, 50), "rfi_p80": pct(t, 80), "rfi_p90": pct(t, 90),
        "delay_p50": pct(delay, 50), "delay_p80": pct(delay, 80), "cost_per_month_delay": per_month,
        "p50_gap": pct(t, 50) - S["sc"], "p50_gap_base": base_p50 - S["sc"], "p50_gap_risks": pct(t, 50) - base_p50,
        "late_share": late_share, "calibration": CALIBRATION,
        "net_revenue_per_month": net_month, "cost_samples": cost, "rfi_samples": t, "contributions": contrib,
        "steps": [
            f"Base ready for IT: triangular({S['sc_low']:.1f}, {S['sc']:.1f}, {S['sc_high']:.1f}) months",
            f"{len(rows)} active risks: occurs with its probability; delay triangular(low, low + (high - low)/3, high)",
            f"Float before pre-construction delays reach ready for IT: {flt:.1f} months (design, permits and "
            "site risks only; utility and power-supply risks get none)",
            f"Overlap: largest delay in full + {OVERLAP:.0%} of each other occurring delay",
            ("Bridging-power risks included: on-site or bridging power is ticked" if _bridging_planned(res) else
             "Bridging-power risks (gas supply, turbines) left out: no on-site or bridging power is ticked, so ready "
             "for IT already waits for the utility date"),
            f"Contingency applied once: the estimate's planning contingency (${cont_in / 1e6:,.0f}M) is taken out and "
            "replaced by the simulated pricing spread and delay cost; P80 minus the estimate shows whether the "
            "planning contingency is enough",
            f"Base cost: ticked non-IT lines excluding contingency ${non_it / 1e6:,.0f}M x triangular{COST_SPREAD}"
            + (f" + IT lines ${it_ticked / 1e6:,.0f}M x triangular{IT_SPREAD}" if it_ticked else ""),
            f"Cost of delay per month = facility ${facility / 1e6:,.0f}M x {TIME_COST_PCT:.1%} + escalation "
            f"{esc:.1%}/yr / 12 x 50% of facility = ${per_month / 1e6:,.1f}M",
            f"Probabilities: generic starting values x {CALIBRATION:.2f}, the factor that makes the reference 100 MW "
            f"project finish more than {CAL_THRESHOLD:.0f} months late in {CAL_TARGET:.0%} of runs ({CAL_SOURCE})",
            f"P50 vs the deterministic date ({S['sc']:.1f} months): +{pct(t, 50) - S['sc']:.1f} months = "
            f"+{base_p50 - S['sc']:.1f} from the schedule range (the base spread is skewed late: shortest "
            f"{S['sc_low']:.1f}, longest {S['sc_high']:.1f}) + {pct(t, 50) - base_p50:.1f} from risks that occur; "
            f"{late_share:.0%} of runs finish more than {CAL_THRESHOLD:.0f} months late",
            f"{n:,} iterations, fixed seed (same inputs give the same results)",
        ],
    }
