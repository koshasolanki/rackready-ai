"""Construction-period cash flows, tax and IRR (Round 7).

Time zero is the start of construction (notice to proceed, NTP). Every amount is placed in the month it is paid:

* land and grid interconnection: paid at NTP (assumption: up-front deposit / purchase);
* other non-IT capital (facility, owner costs, escalation, other ticked lines): drawn straight-line from NTP to the
  end of building (assumption: no public S-curve was found that fits every project, so a flat draw is used);
* GPU / IT hardware and fabric: paid when the site is ready for IT;
* operating cash flows: one amount at the end of each operating year after ready for IT (same as the pre-tax view).

Tax (inputs, labelled): US federal corporate rate 21% (26 U.S.C. 11(b)); state tax not modelled. Losses are carried
forward and can offset at most 80% of a later year's taxable income (26 U.S.C. 172(a)(2), losses after 2017).
Depreciation is straight-line (no MACRS or bonus): non-IT capital over 39 years (nonresidential real property,
IRS Publication 946) and IT over 5 years (information-systems class, IRS Publication 946 Table B-1), both from ready
for IT. Land is not depreciated; the interconnection payment is (with the building). No terminal value is added, the same as the pre-tax view.
"""
from __future__ import annotations

TAX_RATE = 0.21
NOL_LIMIT = 0.80
LIFE_FACILITY = 39
LIFE_IT = 5
METHOD = "straight-line"
BASIS_TEXT = ("after tax, discounted to the start of construction: land and interconnection at construction start, "
              "other non-IT capital drawn evenly over the build, IT at ready for IT; 21% federal tax, straight-line "
              "depreciation (non-IT 39 years, IT 5 years), losses carried forward")


def irr(flows_by_month: dict) -> float | None:
    """Annual IRR of {month: amount} by bisection; None when there is no sign change or no root in range."""
    if not flows_by_month or min(flows_by_month.values()) >= 0 or max(flows_by_month.values()) <= 0:
        return None

    def npv(r):
        return sum(v / (1 + r) ** (m / 12) for m, v in flows_by_month.items())
    lo, hi = -0.99, 10.0
    f_lo, f_hi = npv(lo), npv(hi)
    if f_lo * f_hi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        f = npv(mid)
        if abs(f) < 1e-6:
            break
        if f_lo * f > 0:
            lo, f_lo = mid, f
        else:
            hi = mid
    return (lo + hi) / 2


def npv_m(rate: float, flows_by_month: dict) -> float:
    return sum(v / (1 + rate) ** (m / 12) for m, v in flows_by_month.items())


def _add(d, m, v):
    d[round(m, 4)] = d.get(round(m, 4), 0.0) + v


def timeline(*, land_inter: float, other_non_it: float, depreciable_upfront: float = 0.0, it_total: float, build_months: float, rfs_months: float,
             op_cash: list, it_refresh: list, rate: float, tax_rate: float = TAX_RATE, taxable: bool = True) -> dict:
    """op_cash[y-1] = pre-tax operating cash in operating year y (revenue less opex, before any refresh);
    it_refresh[y-1] = IT refresh capital in that year. Months are counted from NTP."""
    build = max(float(build_months), 1.0)
    rfs = max(float(rfs_months), 0.0)
    pre, post = {}, {}
    _add(pre, 0.0, -land_inter)
    n = max(int(round(build)), 1)
    for k in range(n):
        _add(pre, (k + 0.5) * build / n, -other_non_it / n)
    _add(pre, rfs, -it_total)
    # depreciation schedules from ready for IT (refreshes depreciate from the year they are bought)
    dep = [0.0] * len(op_cash)
    for y in range(len(op_cash)):
        dep[y] += (other_non_it + depreciable_upfront) / LIFE_FACILITY
        if y < LIFE_IT:
            dep[y] += it_total / LIFE_IT
    for y0, amt in enumerate(it_refresh):
        if amt:
            for y in range(y0 + 1, min(y0 + 1 + LIFE_IT, len(op_cash))):
                dep[y] += amt / LIFE_IT
    nol, taxes = 0.0, []
    for y, cash in enumerate(op_cash):
        ti = cash - dep[y]
        if ti <= 0:
            nol += -ti
            tax = 0.0
        else:
            use = min(nol, NOL_LIMIT * ti)
            nol -= use
            tax = (ti - use) * tax_rate if taxable else 0.0
        taxes.append(tax)
    after = dict(pre)
    for y, cash in enumerate(op_cash):
        m = rfs + 12 * (y + 1)
        _add(post, m, cash - it_refresh[y])
        _add(after, m, cash - it_refresh[y] - taxes[y])
    pretax = dict(pre)
    for m, v in post.items():
        _add(pretax, m, v)
    cum, pb = 0.0, None
    for m in sorted(after):
        prev = cum
        cum += after[m]
        if pb is None and cum >= 0 > prev and after[m] > 0:
            pb = (m - 12 + 12 * (-prev / after[m])) / 12
    return {"after_tax": after, "pre_tax": pretax, "taxes": taxes, "depreciation": dep,
            "npv_after_tax": npv_m(rate, after), "npv_pre_tax": npv_m(rate, pretax),
            "irr_after_tax": irr(after), "irr_pre_tax": irr(pretax), "payback_years_from_ntp": pb,
            "rfs_months": rfs, "build_months": build, "basis": BASIS_TEXT, "method": METHOD}
