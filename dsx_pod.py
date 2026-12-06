"""RackReady AI - NVIDIA DSX POD delivery option (factory-built compute containers set on a prepared site).

The POD is the last mile. Its "as little as 14 days" install clock (NVIDIA claim) starts only when the site is
ready: utility power and transformers, the AC-to-800 VDC conversion, the facility water loop and the heat-rejection
yard. The rest of the project (power chain, cooling plant, site, grey space) is still built on site and is priced
by the normal model.

Cost method: the normal greenfield model, then itemised DSX changes. Every default is tagged:
  Sourced   = a public figure (source type and date in FACTS; named citations in docs/VERIFICATION.md)
  Estimate  = derived from sourced figures with the stated method
  Claim     = a vendor statement, not a measured result
  Input     = no defensible public basis; the user must enter it (blank = excluded and the result is Incomplete)
Nothing here changes any result unless the delivery method is DSX.
"""
from __future__ import annotations

import math

import platforms as PL

DSX = "NVIDIA DSX POD (factory-built containers)"
DEFAULT_PLATFORM = "Vera Rubin NVL72"
DAYS_PER_MONTH = 30.44
WEEKS_PER_MONTH = 4.345
KW_PER_TON = 3.517

# ------------------------------------------------------------------ facts and defaults
RACKS_PER_POD = 7               # Sourced: NVIDIA GTC Washington blog, 1 Dec 2026 ("seven liquid-cooled Vera Rubin racks")
POD_MASS_KG = 28_000            # Per announced reference: NVIDIA figure as reported by business press (not on NVIDIA pages)
POD_L_M, POD_W_M = 12.19, 2.44  # Estimate: ISO 40 ft container footprint assumed; NVIDIA has not published it
INSTALL_DAYS = 14.0             # Claim: NVIDIA "as little as 14 days" delivery to running, prepared site
LIQUID_SHARE_POD = 1.0          # Sourced: NVIDIA, Rubin is "the world's first to achieve 100% liquid cooling" (blog, 21 Jun 2026)
COOLANT_C = 45.0                # Sourced: NVIDIA, Vera Rubin coolant temperatures "of up to 45 degrees Celsius" (a maximum)
DRY_COOLER_M2_PER_MW = 1000 / 57   # Estimate: cooler maker's 57 kW of rejection per m2 of plot (vendor figure)
RACK_PRICE_RANGE = (7_800_000, 9_100_000)   # Sourced: two investment-bank estimates, May and Jun 2026
NETWORK_PER_RACK = 1_200_000    # Sourced: investment-bank estimate, Jun 2026 (cross-check only)

FEED_DC = "800 VDC to the POD (NVIDIA design)"
FEED_AC = "415/480 VAC to the POD (conversion inside; confirm with POD maker)"
FEEDS = [FEED_DC, FEED_AC]
CONV_RPC = "Rectifier power center (AC to 800 VDC, in the power yard)"
CONV_SST = "Solid-state transformer (medium voltage to 800 VDC)"
CONVERSIONS = [CONV_RPC, CONV_SST]
# Net extra cost of the 800 VDC conversion vs RackReady's AC basis, $/MW IT (Estimate; override with your rate)
UPS_CREDIT_PER_MW = PL.UNIT_PRICES["ups_module_1mw"]   # RackReady's own UPS unit price, removed with the UPS
RPC_DELIVERED_PER_MW = 900_000   # Sourced range $600-1,200/kW delivered (market report, Oct 2026); midpoint
SST_PER_MW = 1_250_000           # Sourced range $1.0-1.5M/MW (industry analysis, May 2026); midpoint
RACK_BATTERY_PER_MW = 200_000    # Sourced: about $200/kW rack-level storage (industry note, Oct 2026); weakest figure
LV_DISPLACED_PER_MW = 550_000    # Sourced: LV switchgear/transformers displaced by an SST (industry analysis, May 2026)
# Rack-level energy storage is not added for the POD: each Vera Rubin rack already carries it ("6x more rack-level
# energy storage", NVIDIA technical blog, 16 Mar 2026) and the rack price covers it, so adding it would count it twice.
DC_NET = {CONV_RPC: RPC_DELIVERED_PER_MW - UPS_CREDIT_PER_MW,
          CONV_SST: SST_PER_MW - UPS_CREDIT_PER_MW - LV_DISPLACED_PER_MW}

HEAT_DRY = "Dry coolers in the yard, extra cooling on the hottest days where the climate needs it (closed loop)"
HEAT_TOWER = "Cooling tower (open loop, uses water)"
HEATS = [HEAT_DRY, HEAT_TOWER]
DRY_PER_KW_TH = 160.0           # Sourced: dry-cooler order >$800M for 5 GW (cooler maker, Oct 2026) = $160/kW
DRY_INSTALL = 0.15              # Estimate: +15% installation (market-analysis method quoted with that order)
TOWER_PER_TON = 300.0           # Sourced: cooling towers about $300/ton installed (national-lab study, 2026)

PAD_OVERHANG_M = 0.3            # Estimate: pad 0.3 m wider than the POD on every side (engineering assumption)
PAD_THICK_M = 0.305             # Estimate: 12 in slab-on-grade pad (engineering assumption; geotech sets it)
PAD_PER_CY = 1_266.0            # Sourced: equipment pad $2,200-3,800 for 2.37 cy (cost guide, 2026) midpoint
FREIGHT_PER_MILE = 10.0         # Sourced: oversize heavy haul $5-15/mile (carrier guide, 2026) midpoint
FREIGHT_MILES = 1_400.0         # Estimate: Gulf-coast factory to the site; enter your own distance
CRANE_PER_POD = 8_800.0         # Estimate: one 8 h day of a 500 t all-terrain crane at $1,100/h with crew (rate survey, Nov 2026)
PODS_PER_DAY = 1.0              # Estimate: one POD set and hooked up per crane day
CY_PER_M3 = 1.30795
KPA_PER_PSF = 0.04788
STRUCTURE_DIVS = ("03", "04", "05", "06", "07", "08", "09", "10-12", "14")   # building shell the POD replaces

# (item, value, tag, basis/method)
FACTS = [
    ("Racks per POD", "7 Vera Rubin NVL72 racks", "Sourced",
     "NVIDIA GTC Washington blog, 1 Dec 2026: \"Packed with seven liquid-cooled Vera Rubin racks, fully cabled and "
     "factory tested\". 504 GPUs and 252 CPUs follow from 72 GPUs and 36 CPUs per NVL72 rack"),
    ("POD mass", "about 28,000 kg (about 62,000 lb)", "Claim",
     "Per announced reference: reported as an NVIDIA figure by business press, 21 Oct 2026; not on NVIDIA's own pages"),
    ("First PODs", "announced for early 2027", "Sourced",
     "NVIDIA press release, 21 Oct 2026: partners deliver DSX POD \"worldwide in early 2027\"; not a fixed date"),
    ("POD footprint", f"{POD_L_M} x {POD_W_M} m", "Estimate", "ISO 40 ft container assumed; not published"),
    ("Install, delivery to running", "14 days", "Claim", "NVIDIA \"as little as 14 days\" on a prepared site"),
    ("Coolant into the racks", "up to 45 C warm water", "Sourced",
     "NVIDIA newsroom, 21 Oct 2026: Vera Rubin supports 100% liquid cooling \"with coolant temperatures of up to 45 "
     "degrees Celsius\"; a maximum, not a set point"),
    ("Heat rejection", "Closed-loop dry coolers; extra mechanical cooling only where the climate needs it in the "
     "hottest periods", "Sourced",
     "NVIDIA newsroom, 21 Oct 2026: dry-cooler designs cut cooling water to near zero; \"Local climate determines "
     "whether supplemental mechanical cooling is needed during the hottest periods\". No share of the year is "
     "published. Dry coolers stay site equipment, not part of the POD"),
    ("POD power input", "800 VDC", "Sourced",
     "NVIDIA DSX POD technical blog, 21 Oct 2026: \"a standard input 800 VDC power design that begins with the "
     "electrical input to the core containers\"; partners engineer the upstream conversion for the site"),
    ("Rack power", "227 kW (Vera Rubin NVL72)", "Sourced", "NVIDIA reference architecture"),
    ("Rack price (GPUs and rack, without the scale-out network)", "$7.85M", "Sourced",
     "Two investment-bank estimates: $7.8M (May 2026) and $9.1M including $1.2M of networking (Jun 2026)"),
    ("POD factory integration, container, in-POD power and piping", "No public price", "Assumption",
     "Default: the same cost as the site scope the POD replaces (no public pricing yet)"),
    ("POD all-in price (racks + integration)", "Optional", "Input", "Replaces racks + integration when entered"),
    ("POD lead time", "No public figure", "Input", "No public lead time yet; the POD clock is in development"),
    ("800 VDC rectifier power center, net", f"${DC_NET[CONV_RPC]/1e3:,.0f}k/MW IT", "Estimate",
     "$900k/MW delivered (midpoint of $600-1,200/kW, market report Oct 2026) minus RackReady's $600k/MW UPS"),
    ("800 VDC solid-state transformer, net", f"${DC_NET[CONV_SST]/1e3:,.0f}k/MW IT", "Estimate",
     "$1.25M/MW solid-state transformer (midpoint $1.0-1.5M, industry analysis May 2026) - $600k UPS - $550k "
     "displaced low-voltage gear. Rack energy storage is not added: it comes inside each Vera Rubin rack. A bank note "
     "(Oct 2026) puts these transformers at $100-350k/MW: conflicting, so override it"),
    ("Dry coolers", f"${DRY_PER_KW_TH:,.0f}/kW of heat, +{DRY_INSTALL:.0%} install", "Sourced",
     "Cooler maker's >$800M order for 5 GW, Oct 2026; install share is an estimate"),
    ("Cooling towers", f"${TOWER_PER_TON:,.0f}/ton installed", "Sourced", "National-lab cooling cost study, 2026"),
    ("Heat-rejection basis", "Dry/adiabatic coolers in the 23 HVAC rate", "Estimate",
     "RackReady's liquid-cooled cost basis already prices dry/adiabatic coolers; a tower is priced as a credit"),
    ("Dry-cooler yard area", f"{DRY_COOLER_M2_PER_MW:.1f} m2 per MW of heat", "Estimate",
     "Cooler maker's 57 kW/m2 plot density (vendor figure)"),
    ("POD pad", f"{PAD_THICK_M:.2f} m thick, {PAD_OVERHANG_M} m overhang, ${PAD_PER_CY:,.0f}/cy", "Estimate",
     "Engineering assumption for size; $/cy = midpoint of a 2026 equipment-pad cost guide (older unit-cost "
     "book about $405/cy)"),
    ("Freight", f"${FREIGHT_PER_MILE:.0f}/mile x {FREIGHT_MILES:,.0f} miles", "Estimate",
     "Oversize heavy-haul $5-15/mile (carrier guide, 2026); distance assumed, enter yours"),
    ("Crane", f"${CRANE_PER_POD:,.0f} per POD", "Estimate",
     "One 8 h day of a 500 t all-terrain crane at about $1,100/h with crew (rate survey, Nov 2026)"),
    ("Building shell removed", "Div 03-14 x white-space share of gross area", "Estimate",
     "The container replaces the white space; grey space (power, mechanical) is still built"),
    ("Network fabric", "RackReady platform default", "Sourced",
     "Cross-check: about $1.2M/rack networking (investment-bank estimate, Jun 2026)"),
    ("Coolant distribution units", "Site scope (kept in the facility cost)", "Claim",
     "Per announced reference: NVIDIA does not say whether the POD carries them; NVIDIA's DSX building design puts "
     "them in a mechanical gallery fed by facility water, so they stay in the site cost (not removed, not added)"),
    ("Backup power (UPS) for the GPU racks", "Not provided in NVIDIA's DSX design", "Sourced",
     "NVIDIA DSX facilities reference design: UPS \"Not provided for primary GPU compute loads\"; the network core "
     "and indoor mechanical equipment keep UPS. The 800-volt conversion line is priced net of the UPS it replaces"),
    ("Liquid share of rack heat", "100% (no fans in the racks)", "Sourced",
     "NVIDIA blog, 21 Jun 2026: Rubin is \"the world's first to achieve 100% liquid cooling\"; the POD design uses "
     "100% (the stick-built design keeps the platform default)"),
]

# What a DSX POD includes and what the site still provides (NVIDIA DSX POD technical blog and press release,
# 21 Oct 2026; NVIDIA DSX POD product page). Items marked Included in POD are removed from the site cost.
SCOPE = [
    ("Seven Vera Rubin NVL72 racks, 100% liquid-cooled, with their power shelves, in-rack cold plates and in-rack "
     "energy storage", "Included in POD", "Sourced (priced in the GPU racks line)"),
    ("Rack-to-rack network, power and control cabling, installed and tested", "Included in POD", "Sourced"),
    ("Scale-out network switches, network cards and optics", "Not in the build total",
     "NVIDIA says the design defines the networking but not who supplies the switches; kept in the network fabric line "
     "(outside the build total), counted once"),
    ("800-volt DC input, protection, distribution, grounding and rack connections (the POD's internal busway and "
     "power distribution)", "Included in POD", "Sourced"),
    ("Controls, sensors and telemetry inside the POD", "Included in POD", "Sourced (site controls and monitoring stay)"),
    ("Internal liquid loop: manifolds, isolation valves, instruments, leak detection (flushed and pressure-tested)",
     "Included in POD", "Sourced"),
    ("Container structure, and the airflow inside it: replaces the building shell and air handling for the racks",
     "Included in POD", "Sourced"),
    ("Fire detection and suppression inside the POD", "In development", "Not stated by NVIDIA; kept in the site cost"),
    ("Pads and foundations, crane and delivery route", "Site provides", "Sourced"),
    ("Power generation and conversion to 800-volt DC upstream of the POD", "Site provides", "Sourced"),
    ("Backup power (UPS) for the GPU racks", "Not needed", "Sourced (NVIDIA's DSX design gives the GPU racks no UPS)"),
    ("Site battery storage", "Site option, not in the cost", "Sourced (NVIDIA: sized case by case)"),
    ("Facility water and heat rejection (dry coolers in the yard, not on the POD)", "Site provides", "Sourced"),
    ("Extra mechanical cooling for the hottest periods, where the local climate needs it", "Site provides",
     "Sourced (already in the cooling cost)"),
    ("Coolant distribution units", "Site provides", "Per announced reference (not stated by NVIDIA for the POD)"),
    ("External network fiber, storage and service containers", "Site provides", "Sourced"),
    ("Final commissioning of the complete loop under load", "Site provides", "Sourced"),
]
SCOPE_SOURCE = ("NVIDIA DSX POD technical blog, 21 Oct 2026 "
                "(https://developer.nvidia.com/blog/achieve-productive-ai-capacity-faster-and-more-predictably-with-"
                "nvidia-dsx-pod/); NVIDIA DSX POD page (https://www.nvidia.com/en-us/data-center/products/dsx/pod/); "
                "NVIDIA DSX facilities reference design (https://docs.nvidia.com/dsx/facilities-infra/"
                "reference-design-overview); NVIDIA blog on 100% liquid cooling "
                "(https://blogs.nvidia.com/blog/liquid-cooling-ai-factories/)")


def active(i: dict) -> bool:
    return (i.get("delivery_method") or "") == DSX


def pod_platform(i: dict, p: dict) -> dict:
    """Platform as designed inside a DSX POD: Vera Rubin racks are 100% liquid-cooled (NVIDIA), so no rack heat goes
    to air. Only applies when DSX POD is selected; stick-built keeps the platform default."""
    if active(i) and i.get("platform") == DEFAULT_PLATFORM:
        return {**p, "liquid": LIQUID_SHARE_POD}
    return p


def _f(i, k, default=None):
    v = i.get(k)
    return default if v in (None, "") else float(v)


# ------------------------------------------------------------------ sizing
def sizing(i: dict, p: dict, it_mw: float, racks: int) -> dict:
    """POD count x racks per POD x rack kW (or a per-POD MW override)."""
    rpp = int(i.get("dsx_racks_per_pod") or RACKS_PER_POD)
    mw_override = _f(i, "dsx_mw_per_pod")
    mw_pod = mw_override if mw_override else rpp * p["kw"] / 1000.0
    n = int(i.get("dsx_pods") or 0)
    how = "entered"
    if n <= 0:
        n = (math.ceil(racks / rpp - 1e-9) if i.get("size_by") == "Racks" else math.ceil(it_mw / mw_pod - 1e-9))
        how = "rounded up from the size entered"
    n = max(n, 1)
    return {"pods": n, "racks_per_pod": rpp, "mw_per_pod": mw_pod, "mw_override": bool(mw_override),
            "racks": n * rpp, "it_mw": n * mw_pod, "gpus": n * rpp * int(p.get("gpus") or 0), "how": how}


def pods_for(i: dict, p: dict, it_mw: float) -> tuple[int, float]:
    rpp = int(i.get("dsx_racks_per_pod") or RACKS_PER_POD)
    mw_pod = _f(i, "dsx_mw_per_pod") or rpp * p["kw"] / 1000.0
    return max(1, math.ceil(it_mw / mw_pod - 1e-9)), mw_pod


# ------------------------------------------------------------------ water
def tower_wue(reject_ratio: float, h_fg: float = 2430.0, coc: float = 5.0) -> float:
    """Evaporation + blowdown, the same formula RackReady uses for towers (L/kWh of IT)."""
    return 3600 / h_fg * (1 + 1 / (coc - 1)) * reject_ratio


def heat(i: dict) -> str:
    return i.get("dsx_heat") or HEAT_DRY


# ------------------------------------------------------------------ cost
def no_rack_ups(i: dict) -> bool:
    """True for a DSX POD fed at 800 VDC: NVIDIA's DSX facilities design has no UPS for the GPU racks
    ("Not provided for primary GPU compute loads"); the conversion line nets the UPS out of the cost."""
    return i.get("delivery_method") == DSX and (i.get("dsx_feed") or FEED_DC) == FEED_DC


def dc_net_per_mw(i: dict) -> tuple[float, str]:
    if (i.get("dsx_feed") or FEED_DC) == FEED_AC:
        return 0.0, "Input"
    if i.get("dc_cost_per_mw"):
        return float(i["dc_cost_per_mw"]), "Input"
    return DC_NET[i.get("dsx_conversion") or CONV_RPC], "Estimate"


def cost_changes(i: dict, p: dict, it_mw: float, design: dict, div: dict) -> tuple[list, list]:
    """Division changes (name, CSI code, $ today, before location factor) and a component table."""
    v = design["v"]
    n, _ = pods_for(i, p, it_mw)
    rows, ch = [], []

    def add(name, code, amt, tag, method, moved=False):
        ch.append((f"DSX POD: {name}", code, amt))
        rows.append({"Component": name, "Division": code, "Amount": amt, "Tag": tag, "Method": method,
                     "Moved": moved})

    # 1. scope that moves into the POD (NVIDIA DSX POD technical blog, 21 Oct 2026): the container replaces the
    #    white-space building; in-POD power distribution, rack connections, grounding and controls; in-POD liquid
    #    plumbing (manifolds, isolation, instrumentation, leak detection); rack-to-rack cabling. Each is removed
    #    from the site scope and added to the POD integration price, so nothing is counted twice.
    import engine as E   # noqa: PLC0415 (trade rates live in the engine)
    T = E.FITOUT_RATES
    rpp = int(i.get("dsx_racks_per_pod") or RACKS_PER_POD)
    pod_racks = n * rpp
    pod_kw = pod_racks * p["kw"]
    gross = max(float(v.get("gross_sf") or 0), 1.0)
    white = min(float(v.get("white_sf") or 0) / gross, 1.0)
    shell = sum(a for k, a in div.items() if k.split(" ")[0] in STRUCTURE_DIVS)
    add("building shell not needed for the rack room", "03", -shell * white, "Included in POD",
        f"Divisions 03-14 ${shell / 1e6:,.1f}M x rack-room share {white:.1%} of gross area", True)
    add("row power distribution to the racks (busway, tap-offs)", "26", -T["electrical_per_kw"]["Busway, PDUs & RPPs"]
        * pod_kw, "Included in POD", f"{pod_kw / 1000:,.1f} MW x ${T['electrical_per_kw']['Busway, PDUs & RPPs']}/kW "
        "(RackReady trade rate): the POD carries 800-volt DC distribution, protection and rack connections", True)
    man = T["manifold_per_rack"][E.D2C] * pod_racks
    add("row manifolds, valves and leak detection to each rack", "23", -man, "Included in POD",
        f"{pod_racks:,} racks x ${T["manifold_per_rack"][E.D2C]:,.0f} (RackReady trade rate): the POD's internal "
        "loop is piped, flushed and pressure-tested at the factory", True)
    rows[-1]["Carve"] = "manifolds"
    air_rate = T["mechanical_per_kw"][E.D2C]["Residual air (fan walls / CRAH)"]
    add("air handling for the rack room (fan walls)", "23", -air_rate * pod_kw, "Included in POD",
        f"{pod_kw / 1000:,.1f} MW x ${air_rate}/kW (RackReady trade rate): the container replaces the rack room and "
        "its airflow; the racks are 100% liquid-cooled. Facility water, coolant distribution units, dry coolers and "
        "hot-day cooling stay on site", True)
    cab = (T["cabling_per_rack"] + T["cabling_per_gpu"] * p["gpus"]) * pod_racks
    add("rack-to-rack network and power cabling", "27", -cab, "Included in POD",
        f"{pod_racks:,} racks x (${T['cabling_per_rack']:,.0f} + {p['gpus']} GPUs x ${T['cabling_per_gpu']}) "
        "(RackReady trade rate): cabled and tested in the factory; site backbone fiber stays", True)
    # Fire protection stays in the site cost: NVIDIA does not say what detection and suppression the POD carries.
    # 1b. POD factory integration: the scope above is not free, it is built in the factory instead (Division 13,
    #     prefabricated modules). Your quote replaces it; an all-in POD price covers it in the IT line.
    moved_total = -sum(r["Amount"] for r in rows if r.get("Moved"))
    integ_user = _f(i, "dsx_integration_per_pod")
    if _f(i, "dsx_price_per_pod") or _f(i, "dsx_price_per_mw"):
        rows.append({"Component": "POD factory integration", "Division": "13", "Amount": 0.0, "Tag": "Input",
                     "Method": "Inside your all-in POD price (IT line)", "Moved": False})
    elif integ_user:
        add("POD factory integration (your quote)", "13", n * integ_user, "Input", f"{n:,} x ${integ_user:,.0f}")
    elif assume_defaults(i):
        add("POD factory integration: the scope above, built in the factory", "13", moved_total, "Assumption",
            f"{n:,} PODs x ${moved_total / max(n, 1):,.0f}: no public POD price, so the factory is assumed to cost "
            "the same as the site work it replaces (no public pricing yet)")
    # 2. POD pads
    cy = (POD_L_M + 2 * PAD_OVERHANG_M) * (POD_W_M + 2 * PAD_OVERHANG_M) * PAD_THICK_M * CY_PER_M3
    rate = _f(i, "dsx_pad_per_cy", PAD_PER_CY)
    add(f"{n:,} POD pads", "03", n * cy * rate, "Estimate" if rate == PAD_PER_CY else "Input",
        f"{n:,} x {cy:,.1f} cy x ${rate:,.0f}/cy")
    # 3. freight and crane
    miles, pm = _f(i, "dsx_freight_miles", FREIGHT_MILES), _f(i, "dsx_freight_per_mile", FREIGHT_PER_MILE)
    add("freight, oversize", "01", n * miles * pm, "Estimate", f"{n:,} x {miles:,.0f} mi x ${pm:,.0f}/mi")
    crane = _f(i, "dsx_crane_per_pod", CRANE_PER_POD)
    add("crane setting", "01", n * crane, "Estimate" if crane == CRANE_PER_POD else "Input",
        f"{n:,} x ${crane:,.0f}")
    # 4. heat rejection (basis = dry/adiabatic coolers inside Div 23)
    ratio = float(v.get("reject_kw") or 0) / max(it_mw * 1000, 1e-9) or 1.0
    if heat(i) == HEAT_TOWER:
        dry = DRY_PER_KW_TH * (1 + DRY_INSTALL)
        tower = TOWER_PER_TON / KW_PER_TON
        add("cooling tower instead of dry coolers", "23", (tower - dry) * ratio * it_mw * 1000, "Estimate",
            f"(${tower:,.0f} - ${dry:,.0f})/kW of heat x {ratio:.2f} kW heat per kW IT x {it_mw:,.1f} MW")
    else:
        rows.append({"Component": "dry-cooler yard", "Division": "23", "Amount": 0.0, "Tag": "Estimate",
                     "Method": "Already in the 23 HVAC rate (dry/adiabatic basis); about "
                               f"${DRY_PER_KW_TH * (1 + DRY_INSTALL) * ratio * 1000 * it_mw / 1e6:,.1f}M of it "
                               f"at ${DRY_PER_KW_TH:,.0f}/kW + {DRY_INSTALL:.0%} install"})
    # 5. 800 VDC conversion
    rate_dc, tag = dc_net_per_mw(i)
    if rate_dc:
        add("800 VDC conversion, net of the backup batteries (UPS) and low-voltage gear it replaces", "26", rate_dc * it_mw, tag,
            f"${rate_dc / 1e3:,.0f}k/MW x {it_mw:,.1f} MW ({i.get('dsx_conversion') or CONV_RPC})")
    else:
        rows.append({"Component": "800 VDC conversion", "Division": "26", "Amount": 0.0, "Tag": "Input",
                     "Method": "AC feed to the POD: no adder; the POD maker must confirm AC input"})
    return ch, rows


def assume_defaults(i: dict) -> bool:
    """True (default): use labelled defaults for the POD integration price and lead time so results show at once."""
    v = i.get("dsx_assume_defaults")
    return True if v is None else bool(v)


def it_hardware(i: dict, p: dict, sz: dict, shell_credit_per_pod: float | None = None) -> dict:
    """GPU racks for the IT line (not location-adjusted). An all-in POD price replaces the build-up. POD factory
    integration is reported here for information but costed in the facility (Division 13): either the user's quote or,
    with defaults on, an ASSUMED price equal to the site scope the POD replaces (no public POD price exists)."""
    n = sz["pods"]
    racks = n * sz["racks_per_pod"] * p["it_per_rack"]
    pp, pmw, integ = _f(i, "dsx_price_per_pod"), _f(i, "dsx_price_per_mw"), _f(i, "dsx_integration_per_pod")
    if pp:
        return {"total": n * pp, "racks": None, "integration": None, "basis": f"{n:,} PODs x ${pp:,.0f} (your price)",
                "complete": True, "tag": "Input"}
    if pmw:
        return {"total": pmw * sz["it_mw"], "racks": None, "integration": None,
                "basis": f"${pmw:,.0f}/MW x {sz['it_mw']:,.1f} MW (your price)", "complete": True, "tag": "Input"}
    if not integ and assume_defaults(i) and shell_credit_per_pod and shell_credit_per_pod > 0:
        a = float(shell_credit_per_pod)
        return {"total": racks, "racks": racks, "integration": n * a, "assumed": True,
                "basis": (f"{n * sz['racks_per_pod']:,} racks x ${p['it_per_rack']:,.0f}; POD factory integration "
                          f"{n:,} x ${a:,.0f} sits in the facility cost (Assumption: the same cost as the site work it "
                          "replaces; no public pricing yet)"),
                "complete": True, "tag": "Estimate + Assumption"}
    return {"total": racks, "racks": racks, "integration": n * integ if integ else None,
            "basis": (f"{n * sz['racks_per_pod']:,} racks x ${p['it_per_rack']:,.0f}"
                      + (f"; POD factory integration {n:,} x ${integ:,.0f} sits in the facility cost" if integ
                         else "; POD factory integration NOT INCLUDED")),
            "complete": bool(integ), "tag": "Estimate + Input" if integ else "Estimate; integration missing"}


# ------------------------------------------------------------------ schedule
def schedule(i: dict, S: dict, sz: dict) -> dict:
    """POD clock: starts at the later of site ready and POD arrival; adds Gantt rows."""
    ntp, energ = float(S["ntp"]), float(S["energization"])
    conv = _f(i, "dsx_conv_lead_weeks")
    site = max(energ, ntp + conv / WEEKS_PER_MONTH) if conv else energ
    lead = _f(i, "dsx_lead_weeks")
    assumed = not lead and assume_defaults(i)
    if assumed:          # Assumption: ordered so it arrives when the site is ready (no public lead time)
        lead = max(site - ntp, 0.0) * WEEKS_PER_MONTH
    arrive = ntp + lead / WEEKS_PER_MONTH if lead else (ntp if assumed else None)
    start = max(site, arrive) if arrive is not None else site
    days = _f(i, "pod_days", INSTALL_DAYS)
    per_day = _f(i, "dsx_pods_per_day", PODS_PER_DAY)
    set_days = math.ceil(sz["pods"] / max(per_day, 1e-9))
    first = start + days / DAYS_PER_MONTH
    last = start + (set_days - 1 + days) / DAYS_PER_MONTH
    steps = [("Site ready (best case)", f"energization month {energ:.1f}"
              + (f"; 800 VDC conversion lead {conv:,.0f} weeks from notice to proceed = month {ntp + conv / WEEKS_PER_MONTH:.1f}"
                 if conv else "") + f" -> month {site:.1f}"),
             ("POD arrival", (f"Assumption: ordered to arrive when the site is ready, month {arrive:.1f} "
                              f"({lead:,.0f} weeks after notice to proceed); no public lead time yet" if assumed else
                              f"ordered at notice to proceed (month {ntp:.1f}) + {lead:,.0f} weeks = month {arrive:.1f}") if arrive is not None
              else "No public POD lead time yet: arrival assumed not to bind"),
             ("Install clock", f"{days:.0f} days delivery to running per POD (NVIDIA claim, prepared site)"),
             ("Setting rate", f"{sz['pods']:,} PODs at {per_day:g}/day = {set_days:,} crane days"),
             ("First token", f"month {first:.1f}"), ("Last POD running", f"month {last:.1f}"),
             ("Stick-built ready for IT", f"month {S['sc']:.1f}"),
             ("Commissioning", "Confirm with the POD maker which tests run at the factory and which run on site; "
                               "site power, water and cooler-yard tests (levels 1-4) finish before the first POD; "
                               "integrated tests (level 5) run as PODs connect")]
    phases = [
        {"phase": "DSX POD factory build and delivery", "track": "DSX POD", "start": ntp,
         "dur": (arrive - ntp) if arrive is not None else 0.0, "end": arrive if arrive is not None else ntp,
         "kind": "task", "note": ("Assumption: arrives when the site is ready (no public lead time)" if assumed else
                                  "POD maker's lead time (your input)" if lead else "No public lead time yet")},
        {"phase": "DSX POD setting and hook-up (14-day install per POD, NVIDIA claim)", "track": "DSX POD",
         "start": start, "dur": last - start, "end": last, "kind": "task",
         "note": "Starts only when power, 800 VDC conversion, water loop and cooler yard are ready"},
        {"phase": "First token (DSX POD)", "track": "Milestone", "start": first, "dur": 0.0, "end": first,
         "kind": "milestone", "note": "Vendor best case on a prepared site"},
    ]
    return {"site_month": site, "arrival_month": arrive, "start_month": start, "first_token_month": first,
            "last_pod_month": last, "days": days, "set_days": set_days, "stick_sc": S["sc"],
            "saving_months": S["sc"] - first, "lead_given": bool(lead) and not assumed, "lead_assumed": assumed,
            "steps": steps, "phases": phases,
            "idle_months": (site - arrive) if (arrive is not None and arrive < site) else 0.0}


# ------------------------------------------------------------------ risks
def risks(sch: dict, it_complete: bool) -> list[dict]:
    def r(cat, trigger, mit, lo, hi, why):
        return {"category": cat, "trigger": trigger, "mitigation": mit, "owner": "Owner", "phase": "Construction",
                "impact_low": lo, "impact_high": hi, "active": True, "why": why}
    out = [r("POD supply and first-of-a-kind delivery", "NVIDIA announced first deliveries for early 2027; slots "
             "and factory capacity are not confirmed", "Reserve factory slots with a dated delivery; liquidated damages",
             1, 6, "DSX POD selected"),
           r("POD site-ready interfaces", "Pads, 800 VDC, water loop or cooler yard not ready when PODs arrive",
             "Interface control document with the POD maker; site-ready gate before shipping", 1, 4,
             "The 14-day clock assumes a fully prepared site")]
    if sch["idle_months"] > 0:
        out.append(r("PODs idle on site", f"PODs arrive {sch['idle_months']:.1f} months before the site is ready",
                     "Delay shipment or secure storage and insurance", 0, 2, "Arrival before site ready"))
    return out


# ------------------------------------------------------------------ ten site checks
def _row(n, check, when, value, limit, result, basis):
    return {"#": n, "Check": check, "When": when, "Value": value, "Limit": limit, "Result": result, "Basis": basis}


def checks(i: dict, p: dict, sz: dict, sch: dict, v: dict, it_mw: float) -> list[dict]:
    NOW, LATER = "Must be right now", "Can add later"
    R = []
    # 1 site-ready gate
    ready = [k for k in ("ready_power", "ready_water", "ready_cooling", "ready_network", "ready_pads") if i.get(k)]
    R.append(_row(1, "Site ready before PODs ship", NOW,
                  "all 5 done" if len(ready) == 5 else
                  f"planned: power, water, cooling plant, fiber and pads finish by energization (month {sch['site_month']:.0f})",
                  "all 5 before the first POD", "Pass" if len(ready) == 5 else "Planned",
                  "The schedule puts every site-ready item before energization; the install clock starts there"))
    # 2 pad bearing pressure
    area = (POD_L_M + 2 * PAD_OVERHANG_M) * (POD_W_M + 2 * PAD_OVERHANG_M)
    q = POD_MASS_KG * 9.81 / 1000 / area + PAD_THICK_M * 23.6          # kPa incl. pad self-weight
    cap = _f(i, "dsx_soil_kpa")
    R.append(_row(2, "Soil bearing under each POD pad", NOW, f"{q:,.1f} kPa ({q / KPA_PER_PSF:,.0f} psf)",
                  f"{cap:,.0f} kPa" if cap else f"soil report must show at least {q:,.0f} kPa allowable",
                  ("Pass" if q <= cap else "Fail") if cap else "Site requirement",
                  "28,000 kg over the pad area plus 24 kN/m3 concrete; footprint assumed (ISO 40 ft)"))
    # 3 point loads
    R.append(_row(3, "Support-point loads and anchors", NOW, f"{POD_MASS_KG * 9.81 / 1000 / 4:,.0f} kN per corner if on 4",
                  "POD maker's drawing", "Vendor to supply", "Support layout is not published"))
    # 4 cooler yard area
    rej_mw = float(v.get("reject_kw") or it_mw * 1000) / 1000
    need = rej_mw * DRY_COOLER_M2_PER_MW if heat(i) == HEAT_DRY else None
    have = _f(i, "dsx_yard_m2")
    R.append(_row(4, "Heat-rejection yard area", NOW,
                  f"{need:,.0f} m2 for {rej_mw:,.1f} MW of heat" if need else "tower plot per vendor",
                  f"{have:,.0f} m2 available" if have else (f"reserve at least {need:,.0f} m2 of yard" if need else "tower plot"),
                  (("Pass" if need <= have else "Fail") if have else "Site requirement") if need else "Vendor to supply",
                  "Estimate: cooler maker's 57 kW/m2 plot density; spacing and noise can need more"))
    # 5 dry cooler capability
    db, ap = _f(i, "dsx_design_drybulb_c"), _f(i, "dsx_approach_k")
    if heat(i) == HEAT_DRY:
        R.append(_row(5, "Dry coolers hold 45 C supply on the design day", NOW,
                      f"{db:.1f} C + {ap:.1f} K = {db + ap:.1f} C" if (db is not None and ap is not None)
                      else "local design-day dry-bulb + cooler approach", f"<= {COOLANT_C:.0f} C",
                      ("Pass" if db + ap <= COOLANT_C else "Fail") if (db is not None and ap is not None) else "Site requirement",
                      "Local extreme dry-bulb (ASHRAE climate data) + cooler maker's approach"))
    else:
        R.append(_row(5, "Tower make-up water secured", NOW, "towers evaporate water", "utility letter",
                      "Site requirement", "Open towers need make-up water and blowdown discharge permits"))
    # 6 crane and route
    ct, rt = _f(i, "dsx_crane_t"), _f(i, "dsx_route_t")
    lim = min([x for x in (ct, rt) if x] or [0])
    R.append(_row(6, "Crane and delivery route", NOW, "28 t POD, per announced reference (plus rigging)",
                  f"{lim:,.0f} t" if lim else "crane and route rated above 28 t plus rigging",
                  ("Pass" if lim >= POD_MASS_KG / 1000 else "Fail") if lim else "Site requirement",
                  "Crane chart at the actual radius; bridges, turns and permits on the route"))
    # 7 800 VDC conversion capacity
    feed = i.get("dsx_feed") or FEED_DC
    R.append(_row(7, "800 VDC conversion sized for the PODs", NOW if feed == FEED_DC else LATER,
                  f"{it_mw:,.1f} MW IT ({sz['pods']:,} x {sz['mw_per_pod']:,.2f} MW)", "conversion rating + N+1",
                  "Vendor to supply",
                  "AC-to-800 VDC conversion must be built and tested before the first POD" if feed == FEED_DC
                  else "AC feed: the POD maker must confirm AC input; NVIDIA's design is 800 VDC"))
    # 8 arrival vs site ready
    if sch["arrival_month"] is None:
        R.append(_row(8, "POD arrival vs site ready", NOW, "lead time not entered", "arrive at or after site ready",
                      "Vendor to supply", "POD maker's lead time"))
    else:
        early = sch["site_month"] - sch["arrival_month"]
        R.append(_row(8, "POD arrival vs site ready", NOW, f"arrive month {sch['arrival_month']:.1f}, site month "
                      f"{sch['site_month']:.1f}", "arrive at or after site ready",
                      "Pass" if early <= 0 else "Warn", "Early PODs sit idle: storage, insurance, warranty clock"))
    # 9 power-room / conversion space
    R.append(_row(9, "Space for conversion equipment and switchgear", NOW, "power yard in the land area",
                  "conversion maker's footprint", "Vendor to supply", "No public footprint for 800 VDC conversion equipment"))
    # 10 next-generation fit
    ky = PL.PLATFORMS.get("Kyber NVL144 (Vera Rubin Ultra)", {})
    R.append(_row(10, "Next generation (600 kW racks) on the same pads", LATER,
                  f"{RACKS_PER_POD} x {ky.get('kw', 600):,.0f} kW = {RACKS_PER_POD * ky.get('kw', 600) / 1000:,.1f} MW per POD position",
                  f"{sz['mw_per_pod']:,.2f} MW built today", "Reserve",
                  "A future POD needs about 2.6x the power and heat per pad: reserve conduit, pipe and yard space now"))
    return R


def facts_table() -> list[dict]:
    return [{"Item": a, "Value": b, "Tag": c, "Basis": d} for a, b, c, d in FACTS]


def summary(i, p, sz, it, sch, cost_rows, ck) -> dict:
    status = "Pass"
    notes = []
    if not it["complete"]:
        status = "Incomplete"
        notes.append("No public POD integration price yet: the IT line holds the racks only.")
    if it.get("assumed"):
        notes.append("POD integration price is an assumption (priced the same as the site work the POD replaces); "
                     "no public pricing yet.")
    if sch.get("lead_assumed"):
        notes.append("POD lead time is an assumption (arrives when the site is ready); no public lead time yet.")
    elif not sch["lead_given"]:
        status = "Incomplete"
        notes.append("No public POD lead time yet: the POD clock assumes arrival does not bind.")
    if any(r["Result"] == "Fail" for r in ck):
        status = "Fail"
    if p["kw"] != PL.PLATFORMS[DEFAULT_PLATFORM]["kw"]:
        notes.append(f"DSX POD is designed for {DEFAULT_PLATFORM}; {i.get('platform')} "
                     "in a POD is your assumption.")
    if sz["mw_override"]:
        notes.append("Per-POD MW entered by you; racks per POD kept for counts.")
    return {"active": True, "method": DSX, "sizing": sz, "it": it, "schedule": sch, "cost_rows": cost_rows,
            "checks": ck, "facts": facts_table(), "status": status, "notes": notes,
            "feed": i.get("dsx_feed") or FEED_DC, "heat": heat(i),
            "conversion": i.get("dsx_conversion") or CONV_RPC}
