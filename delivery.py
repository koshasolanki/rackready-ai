"""Delivery method (stick-built vs factory-integrated pods), power architecture (AC vs 800 VDC) and the
core-and-shell future-readiness check. Deterministic. No invented costs: pod price and any 800 VDC cost are
user inputs; blank means excluded."""
from __future__ import annotations

import math

import design as DS
import platforms as PL

# ------------------------------------------------------------------ delivery method
STICK = "Stick-built (built on site)"
PODS = "Factory-integrated pods (modular)"
from dsx_pod import DSX  # noqa: E402

DELIVERY_METHODS = [STICK, PODS, DSX]
POD_DAYS_DEFAULT = 14.0
POD_DAYS_NOTE = ("Default 14 days = NVIDIA's \"as little as 14 days\" from delivery to running on a prepared site "
                 "(vendor best case). Change it to your vendor's committed figure.")
DAYS_PER_MONTH = 30.44
READINESS = [
    ("ready_power", "Utility power and the power chain energized (substation, transformers, switchgear)"),
    ("ready_water", "Facility water connected"),
    ("ready_cooling", "Cooling plant installed and tested (heat rejection, pumps, piping to the pod pads)"),
    ("ready_network", "Network fiber in place and lit"),
    ("ready_pads", "Foundations and pads built to the pod maker's drawings"),
]


def pods(i: dict, kw: float, it_mw: float, S: dict) -> dict:
    """Two clocks: (a) months to a prepared site, (b) pod delivery to first token. No pod MW or price invented."""
    method = i.get("delivery_method") or STICK
    if method != PODS:
        return {"active": False, "method": method}
    n = int(i.get("pod_count") or 0)
    basis = i.get("pod_basis") or "IT MW per pod"
    size = float(i.get("pod_size") or 0)
    mw_pod = size if basis == "IT MW per pod" else size * kw / 1000.0
    pod_mw = n * mw_pod
    days = float(i.get("pod_days") if i.get("pod_days") is not None else POD_DAYS_DEFAULT)
    # (a) prepared site: the power chain sets the date (utility power, transformers, switchgear energized)
    site_month = float(S["energization"])
    first_token = site_month + days / DAYS_PER_MONTH
    missing = [label for key, label in READINESS if not i.get(key)]
    notes, status = [], "Pass"
    if n <= 0 or size <= 0:
        status = "Incomplete"
        notes.append("Enter the number of pods and the IT MW or racks per pod. The tool does not assume a pod size.")
    if missing:
        status = "Fail"
        notes.append("The pod clock cannot start until the site is ready. Not yet confirmed: " + "; ".join(missing) + ".")
    if n > 0 and size > 0:
        if pod_mw > it_mw * 1.001:
            notes.append(f"Pods add up to {pod_mw:,.1f} MW, more than the {it_mw:,.1f} MW IT load. Check the pod count.")
        elif pod_mw < it_mw * 0.999:
            notes.append(f"Pods cover {pod_mw:,.1f} of {it_mw:,.1f} MW; the other {it_mw - pod_mw:,.1f} MW stays "
                         "stick-built.")
    per_pod = i.get("pod_capex")
    capex = float(per_pod) * n if per_pod else None
    if capex is None:
        notes.append("Pod price not entered: excluded from every total. Enter the vendor's price per pod to show it.")
    else:
        notes.append("Pod price is shown on its own and is not added to the cost lines: check the pod scope against "
                     "the MEP and white-space lines to avoid double counting.")
    saving = float(S["sc"]) - first_token
    notes.append(f"Stick-built ready for IT is about month {S['sc']:.1f}. With a prepared site at month {site_month:.1f} "
                 f"and {days:.0f} days from pod delivery to first token, first token is about month {first_token:.1f} "
                 f"({saving:+.1f} months vs stick-built). Pods shorten the building work, not the power-chain wait.")
    return {"active": True, "method": method, "count": n, "basis": basis, "size": size, "mw_per_pod": mw_pod,
            "pod_mw": pod_mw, "days": days, "site_month": site_month, "first_token_month": first_token,
            "stick_month": float(S["sc"]), "saving_months": saving, "missing": missing, "status": status,
            "capex_per_pod": float(per_pod) if per_pod else None, "capex": capex, "notes": notes,
            "steps": [
                ("Pod IT MW", f"{n} pods x {mw_pod:,.2f} MW = {pod_mw:,.1f} MW"
                 + ("" if basis == "IT MW per pod" else f" ({size:,.0f} racks x {kw:,.0f} kW)")),
                ("Clock (a): prepared site", f"power chain energization starts about month {site_month:.1f} (from the "
                 "schedule; best case, before power commissioning finishes)"),
                ("Clock (b): pod delivery to first token", f"{days:.0f} days / {DAYS_PER_MONTH} = "
                 f"{days / DAYS_PER_MONTH:.1f} months"),
                ("First token", f"{site_month:.1f} + {days / DAYS_PER_MONTH:.1f} = month {first_token:.1f}"),
                ("Pod cost", "not entered (excluded)" if capex is None else f"{n} x ${float(per_pod):,.0f} = ${capex:,.0f}"),
            ]}


# ------------------------------------------------------------------ power architecture
AC = "AC distribution (415/480 V)"
DC_RACK = "Rack-level 800 VDC (power rack in an AC hall)"
DC_HALL = "Hall-level 800 VDC (cluster or hall DC distribution)"
ARCHITECTURES = [AC, DC_RACK, DC_HALL]
DC_V = 800.0
NATIVE_DC_KW = 500.0   # at or above this rack power the platform is designed for native 800 VDC (Kyber class)
ARCH_NOTES = {
    AC: ["Proven and widely available: switchgear, UPS, PDUs and busway from many makers.",
         "Several conversion steps between the grid and the GPU (AC-DC in each rack power shelf).",
         "Very high currents and heavy copper at 200 kW+ racks; very large at 500 kW+."],
    DC_RACK: ["Power racks (sidecars) next to the compute racks convert AC to 800 VDC; the hall stays AC.",
              "Takes floor positions for power racks; confirm the ratio of power racks to compute racks with the "
              "maker.",
              "A step toward hall-level DC without changing the facility distribution."],
    DC_HALL: ["AC-DC conversion moves upstream (central rectifiers or solid-state transformers); 800 VDC busway to "
              "the racks.",
              "Fewer conversion steps and less copper; NVIDIA states 800 VDC supports racks beyond 1 MW.",
              "Early market: limited product choice, DC protection, arc-flash and code approval need early "
              "review with the AHJ and a licensed engineer."],
}
ARCH_SOURCE = ("NVIDIA technical blog, Oct 13, 2025: \"Building the 800 VDC Ecosystem for Efficient, Scalable AI "
               "Factories\" (800 VDC in place of 415/480 VAC, for racks up to and beyond 1 MW; the Kyber rack is "
               "designed for 800 VDC).")


def power_architecture(i: dict, kw: float, kw_peak: float, it_mw: float, v: dict) -> dict:
    arch = i.get("power_arch") or AC
    volt = float(i.get("voltage") or 415.0)
    ac_amps = float(v.get("rack_amps") or kw_peak * 1000 / (math.sqrt(3) * volt * 0.95))
    dc_amps = kw_peak * 1000 / DC_V
    pf = kw_peak * 1000 / (math.sqrt(3) * volt * ac_amps) if ac_amps else 0.95
    warn = None
    if kw >= NATIVE_DC_KW and arch == AC:
        warn = (f"{kw:,.0f} kW/rack is a native 800 VDC class rack (Kyber). Keeping AC distribution means about "
                f"{ac_amps:,.0f} A per rack at {volt:.0f} V vs {dc_amps:,.0f} A at 800 VDC. Choose rack-level or "
                "hall-level 800 VDC.")
    rate = i.get("dc_cost_per_mw")
    extra = float(rate) * it_mw if (rate and arch != AC) else None
    return {"arch": arch, "voltage": volt, "ac_amps": ac_amps, "dc_amps": dc_amps, "notes": ARCH_NOTES[arch],
            "warning": warn, "extra_cost": extra, "rate": float(rate) if rate else None,
            "steps": [("Rack current, AC", f"I = P / (sqrt3 x V x PF) = {kw_peak:,.0f} kW / (1.732 x {volt:.0f} V x "
                                           f"{pf:.2f}) = {ac_amps:,.0f} A (each of A and B feeds, peak power)"),
                      ("Rack current, 800 VDC", f"I = P / V = {kw_peak:,.0f} kW / 800 V = {dc_amps:,.0f} A")],
            "cost_note": ("No cost adder is assumed for 800 VDC. " +
                          ("Not entered: excluded." if extra is None else
                           f"Entered: ${float(rate):,.0f}/MW x {it_mw:,.1f} MW = ${extra:,.0f}, shown on its own, "
                           "not added to the cost lines."))}


# ------------------------------------------------------------------ core and shell
NOW = "Must be right now"
LATER = "Can be added later if space is reserved"
TARGETS = ["Vera Rubin NVL72", "Kyber NVL144 (Vera Rubin Ultra)"]


# Site checks (Round 7). Clear height: an engineering guide for 100 kW+ racks gives at least 4.5 m clear for
# overhead busway, coolant headers, cable tray and access (kvrm.in AI-ready design guide, read 2 Dec 2026).
# Seismic: ASCE 7-16 Table 11.6-1 (seismic design category from S_DS and risk category).
MIN_CLEAR_M = 4.5
M_PER_FT = 0.3048


def seismic_category(sds: float, risk: str = "II") -> str:
    """ASCE 7-16 Table 11.6-1 (short-period response)."""
    iv = str(risk).upper() == "IV"
    if sds < 0.167:
        return "A"
    if sds < 0.33:
        return "C" if iv else "B"
    if sds < 0.50:
        return "D" if iv else "C"
    return "D"


def site_checks(i: dict, v0: dict) -> list[dict]:
    i = i or {}
    rows = []

    def add(item, d1, tgt, unit, ok, fix):
        rows.append({"Item": item, "Tag": NOW, "Day one": d1, "Target": tgt, "Unit": unit,
                     "Result": ok, "What to do": fix})
    ch = i.get("clear_height_m")
    add("Clear height (data hall)", f"{float(ch):.1f}" if ch else "enter", f">= {MIN_CLEAR_M:.1f}", "m",
        ("Pass" if float(ch) >= MIN_CLEAR_M else "Fail") if ch else "Enter",
        f"Minimum {MIN_CLEAR_M} m clear for 100 kW+ racks with overhead busway, coolant headers and tray "
        "(engineering guide); confirm the tallest target rack with its maker.")
    sds = i.get("seismic_sds")
    rc = i.get("risk_category") or "II"
    if sds is not None:
        cat = seismic_category(float(sds), rc)
        add("Seismic design category (ASCE 7-16 Table 11.6-1)", f"S_DS {float(sds):.2f}, risk {rc}", "A-C", "SDC",
            "Pass" if cat in ("A", "B", "C") else "Design for it",
            f"SDC {cat}." + (" Anchor racks, CDUs and piping and brace overhead services (ASCE 7 Chapter 13); "
                             "heavy racks need engineered anchorage." if cat == "D" else ""))
    else:
        add("Seismic design category (ASCE 7-16 Table 11.6-1)", "enter S_DS", "A-C", "SDC", "Enter",
            "Enter the site's design short-period acceleration S_DS from the ASCE hazard tool.")
    have = i.get("site_acres")
    need = float(v0.get("land_acres") or 0)
    add("Site area", f"{float(have):,.1f}" if have else "enter", f">= {need:,.1f}", "acres",
        ("Pass" if float(have) >= need else "Fail") if have else "Enter",
        "Land the design needs (building footprint + yards at the coverage ratio) against the site you have.")
    return rows


def core_shell(day1: dict, targets: dict, i: dict | None = None) -> list[dict]:
    """day1 / targets[name] = {"kw", "weight_lb", "v": design values}. Pass/fail against the day-one design."""
    v0 = day1["v"]
    rows = site_checks(i, v0)

    def add(item, tag, d1, tgt, unit, ok, fix):
        rows.append({"Item": item, "Tag": tag, "Day one": d1, "Target": tgt, "Unit": unit,
                     "Result": ok, "What to do": fix})

    for name, t in targets.items():
        vt = t["v"]
        lab = f"{name} ({t['kw']:,.0f} kW" + (", estimate)" if t.get("status") == "announced" else ")")
        ok = vt["rack_psf"] <= v0["rack_psf"] + 0.5
        add(f"Floor live load under racks · {lab}", NOW, round(v0["rack_psf"]), round(vt["rack_psf"]), "psf",
            "Pass" if ok else "Fail",
            "Day-one structure carries it." if ok else
            f"Structure designed for {v0['rack_psf']:,.0f} psf cannot carry {vt['rack_psf']:,.0f} psf: design the "
            "floor for the target now; it cannot be added later.")
        ok = vt["caster_kn"] <= v0["caster_kn"] + 0.01
        add(f"Slab: point load per caster · {lab}", NOW, round(v0["caster_kn"], 2), round(vt["caster_kn"], 2), "kN",
            "Pass" if ok else "Fail",
            "Slab carries it." if ok else "Design the slab and topping for the heavier caster load now.")
        more = int(vt["cdus"]) - int(v0["cdus"])
        add(f"Reserved MEP / CDU area · {lab}", LATER, int(v0["cdus"]), int(vt["cdus"]), "CDUs",
            "Pass" if more <= 0 else "Reserve space",
            "No extra CDUs." if more <= 0 else f"Reserve floor space and pipe connections for {more} more CDUs.")
        add(f"Spare busway / transformer capacity · {lab}", LATER, round(v0["service_mva"]), round(vt["service_mva"]),
            "MVA", "Pass" if vt["service_mva"] <= v0["service_mva"] + 0.5 else "Reserve space",
            "Day-one service covers it." if vt["service_mva"] <= v0["service_mva"] + 0.5 else
            f"Reserve pads and room for about {vt['service_mva'] - v0['service_mva']:,.0f} MVA more transformer "
            "capacity and spare busway positions.")
    return rows


def _fmt(x):
    if isinstance(x, str):
        return x
    return f"{x:,.0f}" if float(x).is_integer() else f"{x:,.2f}"


def core_shell_table(rows: list[dict]):
    import pandas as pd
    return pd.DataFrame([{**r, "Day one": _fmt(r["Day one"]), "Target": _fmt(r["Target"])} for r in rows])


def target_designs(i: dict, it_mw: float, design_fn) -> dict:
    out = {}
    for n in TARGETS:
        p = dict(PL.PLATFORMS[n])
        dz = design_fn(p, it_mw * 1000 / p["kw"], DS.D2C, i, 0.0)
        out[n] = {"kw": p["kw"], "weight_lb": p["weight_lb"], "status": p.get("status"), "v": dz["v"]}
    return out
