"""
RackReady AI - deterministic cost engine.

The app is greenfield only: ONE new build from scratch, sized by IT MW or racks for a GPU platform.
Facility cost = platform cost basis ($/MW IT, see platforms.py) x IT MW, split by CSI division, then adjusted
for resilience (counted from the design calculations), contingency, location, owner costs and escalation;
land, utility interconnection and IT hardware are added separately. Campuses above 250 MW are delivered in
phases (see buildcx.phase_plan); escalation uses the average phase mid-point.

A future-proof horizon sets a target rack density from the public GPU roadmap, priced three ways: build for
today and retrofit later / build today with pre-installed provisions / build the full future design on day one.

The older existing-building fit-out path (current racks vs a future-ready fit-out, trade unit rates in
FITOUT_RATES) is feature-flagged off: FITOUT_ENABLED = False hides it from the app. The code stays only so the
regression tests keep covering it; it can be deleted once those tests are retired.

Rule for every design: above 45 kW/rack the cooling is direct-to-chip (D2C) liquid, set
automatically. All figures are early budget estimates (±30-50%), not a bid.
"""
from __future__ import annotations

import math
from copy import deepcopy

import buildcx as CX
import costlines as CL
import delivery as DV
import design as DS
import dsx_pod as DX
import guide as G
import new_tech as NT
import platforms as PL
import token_econ as TK
from design import AIR, COOLING_TYPES, D2C, D2C_AUTO_KW, HYBRID, effective_cooling

D2C_NOTE = "Direct-to-chip liquid cooling picked automatically above 45 kW/rack"
SOURCES_CHECKED = "21 December 2026"
DISCLAIMER = ("Early planning estimate, not a bid: the real cost could be about 30% lower or 50% higher. "
              "Not an engineering deliverable. Sources last checked " + SOURCES_CHECKED + ".")
ESTIMATE_NOTE = ("Early budget estimate (±30–50%), not a bid: built from per-MW benchmarks and design quantities before any "
                 "drawings exist, so the final cost can land well above or below it.")
HOURS = 8760

FITOUT, GREENFIELD = "Existing building fit-out", "Greenfield (new build)"
FITOUT_ENABLED = False   # feature flag: the app is greenfield only (see module docstring)
PROJECT_TYPES = [GREENFIELD, FITOUT] if FITOUT_ENABLED else [GREENFIELD]

RESILIENCE = {
    "N": "N (Tier I-style, no redundancy)",
    "N+1": "N+1 (Tier III-style, concurrently maintainable)",
    "N+2": "N+2 generators (Tier III+)",
    "2N": "2N power (Tier IV-style, fault tolerant)",
}

HORIZONS = {
    "Today only": None,
    "5 years": 230.0,     # Vera Rubin NVL72 class (shipping; up to 227 kW TDP per NVIDIA, rounded up)
    "10 years": 600.0,    # Kyber NVL144 rack, Vera Rubin Ultra (announced, about 600 kW; Jul 2026 report: 2028)
    "15 years": 1000.0,   # 1 MW-class racks (industry direction, speculative)
}
HORIZON_TEXT = {
    "Today only": "No future-proofing: design only for the day-one platform.",
    "5 years": "Vera Rubin NVL72 class (earlier called NVL144), up to 227 kW/rack (shipping).",
    "10 years": "Kyber NVL144 rack with Vera Rubin Ultra, about 600 kW/rack with 800 VDC (announced for 2H 2027; an analyst report in Jul 2026 says 2028; estimate).",
    "15 years": "1 MW-class racks (NVIDIA 800 VDC roadmap); speculative.",
}
HORIZON_ARRIVAL = {"5 years": 3, "10 years": 5, "15 years": 8}   # year the target racks go in

# Location: construction cost factor (N. Virginia = 1.00) and indicative powered-land price ($/acre)
# Wholesale lease rate, $ per kW of IT capacity per month, 10 MW and up (asking rents, N+1 / Tier III; power is billed
# on top): CBRE North America Data Center Trends H1 2026 (27 Aug 2026,
# https://www.cbre.com/insights/books/north-america-data-center-trends-h1-2026), market bands as tabulated by
# https://datacenterscouts.com/data-center-lease-rates/ (5 Oct 2026). Midpoints: Northern Virginia $160-185, Phoenix
# $130-160. Elsewhere the H1 2026 report publishes no 10 MW+ band in this set, so the primary-market average ($165.31) is used.
LEASE_PRIMARY_AVG = 165.31
LEASE_PER_KW_MONTH = {"US - Northern Virginia": 172.50, "US - Phoenix": 145.00}
LEASE_URL = "https://www.cbre.com/insights/books/north-america-data-center-trends-h1-2026"


def lease_rate(region: str) -> tuple[float, str]:
    r = LEASE_PER_KW_MONTH.get(region)
    if r:
        # Source: CBRE North America Data Center Trends H1 2026 (see docs/VERIFICATION.md)
        return r, f"Published asking rent for facilities of 10 MW and up, 2026, midpoint for {region.replace('US - ', '')}"
    # Source: CBRE North America Data Center Trends H1 2026 (see docs/VERIFICATION.md)
    return LEASE_PRIMARY_AVG, "Published average asking rent for facilities of 10 MW and up, 2026, North American primary markets (no local band)"


REGIONS = {
    "US - Northern Virginia": {"factor": 1.00, "land": 2_500_000, "power": 0.085},
    "US - Dallas / Texas": {"factor": 0.92, "land": 500_000, "power": 0.075},
    "US - Phoenix": {"factor": 0.90, "land": 600_000, "power": 0.065},   # CBRE H1 2026: $0.06-0.07/kWh (was 0.080)
    "US - New York / New Jersey": {"factor": 1.12, "land": 1_500_000, "power": 0.120},
    "Ireland - Dublin": {"factor": 0.90, "land": 1_500_000, "power": 0.180},
    "Nordics - Stockholm / Oslo": {"factor": 1.07, "land": 250_000, "power": 0.060},
    "Singapore": {"factor": 1.26, "land": 10_000_000, "power": 0.170},
    "India - Mumbai": {"factor": 0.58, "land": 1_500_000, "power": 0.090},
}
REGION_NAMES = list(REGIONS)

# ---------------------------------------------------------------------------- months to utility power, by region
# (months, kind, basis). kind: "published" = a published figure for that region; "estimate" = a published but
# modelled estimate (not a utility date); "none" = no sourced figure found (1 Dec 2026), so 54 months (the only
# primary-source figure, Northern Virginia) is kept as a placeholder and flagged. Every figure is a planning default:
# the serving utility sets the real date after its own studies.
GRID_WAIT_PLACEHOLDER = 54
GRID_WAIT = {
    "US - Northern Virginia": (54, "published",
        # Source: Wood Mackenzie, "Speed to power: US data centre challenges", 30 Oct 2026 https://www.woodmac.com/blogs/the-edge/speed-to-power-solutions-us-data-centres-challenges/
        "public power-sector research, 30 Oct 2026: Virginia grid-connection wait 54 months at best; other "
        "2026 reports say 5-7 years in Ashburn"),
    "US - Dallas / Texas": (36, "published",
        # Source: ASHRAE AI Data Center Framework, as listed on datacentersiteselectioncriteria.com (rechecked Nov 2026)
        "interconnection typically 2 to 4 years (published industry framework on data center power availability, "
        "rechecked Nov 2026); "
        "mid-point of the range used; primary document not opened; a 500 MW transmission-tier request can take 4-6 years"),
    "US - Phoenix": (42, "estimate",
        # Source: DC Hub, "Time to power: Phoenix", 12 Nov 2026; cross-check: 2026 global data center outlook p. 18 (Jan 5, 2026, see docs/VERIFICATION.md) chart ~30 months (kept 42 as more recent and cautious)
        "modelled estimate of about 42 months from a public industry tracker, not a utility date "
        "(as of 12 Nov 2026)"),
    "US - New York / New Jersey": (GRID_WAIT_PLACEHOLDER, "none",
        "no sourced figure found (1 Dec 2026); 54 months is a placeholder, not a finding"),
    "Ireland - Dublin": (GRID_WAIT_PLACEHOLDER, "none",
        "no sourced time-to-power; the Irish grid operator's May 2026 overview calls greater Dublin fully constrained for "
        # Source: EirGrid, Data Centre Constrained Area Overview, May 2026; 2026 global data center outlook p. 18 (Jan 5, 2026, see docs/VERIFICATION.md) notes new connections paused until 2028
        "new data centres and new grid connections are paused until 2028, so 54 months is a placeholder and may be optimistic"),
    "Nordics - Stockholm / Oslo": (GRID_WAIT_PLACEHOLDER, "none",
        "no sourced figure found (1 Dec 2026); 54 months is a placeholder, not a finding"),
    "Singapore": (48, "published",
        # Source: 2026 global data center outlook, Jan 5, 2026, p. 18 (see docs/VERIFICATION.md; bar chart without data labels; approximate)
        "about 48 months (published, approximate reading from a 2026 global data center market chart without data labels; "
        "capacity is allocated by call for applications rather than a standard queue)"),
    "India - Mumbai": (24, "published",
        # Source: 2026 global data center outlook, Jan 5, 2026, p. 18 (see docs/VERIFICATION.md; bar chart without data labels; approximate)
        "about 24 months (published, approximate reading from a 2026 global data center market chart without data labels; "
        "actual dates are set by the serving utility)"),
}
GRID_WAIT_SOURCE = GRID_WAIT["US - Northern Virginia"][2]


def region_wait(region: str) -> tuple:
    """(months, kind, basis) for a region; unknown regions use the placeholder."""
    return GRID_WAIT.get(region, (GRID_WAIT_PLACEHOLDER, "none", "no sourced figure found"))


# Economies of scale on the facility basis (greenfield). data center industry research body, projects active 2017-2019,
# reported by trade press, 8 Jul 2020 (https://www.datacenterdynamics.com/en/news/building-scale-hyperscalers-aim-build-6m-mw/):
# facilities above 20 MW averaged $7-8M/MW, 5-19.9 MW averaged $8-9M/MW. Ratio of mid-points 8.5 / 7.5 = 1.133.
# The platform rates are taken as the >= 20 MW basis (the 2026 development cost guide average describes large modern facilities).
# Below 5 MW: no public figure found, so the 5-19.9 MW ratio is used and flagged. The data are old (2017-19) and
# only a ratio is used, not the dollar values.
SCALE = {"large_mw": 20.0, "medium_mw": 5.0, "medium_factor": 8.5 / 7.5,
         "source": "industry survey of 2017-19 projects, reported 8 Jul 2020: above 20 MW about $7-8M/MW vs "
                   "5-19.9 MW about $8-9M/MW; ratio of mid-points used; untick under Advanced"}


def scale_factor(it_mw: float, on: bool = True) -> float:
    """Facility-basis multiplier for project size (1.0 at >= 20 MW)."""
    if not on or float(it_mw) >= SCALE["large_mw"]:
        return 1.0
    return SCALE["medium_factor"]

# --------------------------------------------------------------------------- fit-out trade rates
FITOUT_RATES = {
    # Div 26 electrical, $ per kW IT (N+1)
    "electrical_per_kw": {"MV service & transformers": 650, "Switchgear & switchboards": 900,
                          "UPS & batteries": 950, "Generators & fuel": 850, "Busway, PDUs & RPPs": 450,
                          "Grounding, lighting & branch power": 250},
    "hd_electrical_premium_per_kw": 600, "hd_threshold_kw": 50,
    # Div 23 mechanical, $ per kW IT by cooling type
    "mechanical_per_kw": {
        AIR: {"Chillers / central plant": 950, "CRAH / fan walls": 850, "Piping & pumps": 350,
              "Cooling towers": 450},
        HYBRID: {"Chillers / central plant": 900, "CRAH / fan walls": 500, "Rear-door heat exchangers": 650,
                 "Piping & pumps": 450, "Cooling towers": 400},
        D2C: {"Trim chillers": 450, "Residual air (fan walls / CRAH)": 350,
              "Piping, headers & pumps (FWS/TCS)": 950, "Dry / adiabatic coolers": 900}},
    "cdu_skid": PL.UNIT_PRICES["cdu_skid"],
    "manifold_per_rack": {AIR: 0, HYBRID: 18_000, D2C: 30_000},
    "controls_per_kw": 250, "white_sf_per_rack": 30, "support_sf_per_mw": 3_000,
    "shell_per_gsf": 300, "fire_per_gsf": 14, "heavy_slab_per_sf": 75, "heavy_per_rack": 2_500,
    "rack_per_rack": 6_000, "rpdu_per_kw": 120, "cabling_per_rack": 12_000, "cabling_per_gpu": 400,
    "soft_pct": 0.14, "contingency_pct": 0.10,
    "redundancy": {"N": (0.85, 0.90), "N+1": (1.00, 1.00), "N+2": (1.06, 1.00), "2N": (1.35, 1.20)},
    "retrofit_premium": 1.35, "retrofit_demo_pct": 0.06, "retrofit_downtime_months": 4, "retrofit_year": 3,
    "retrofit_reuse": {"Electrical (Div 26)": 0.45, "Mechanical (Div 23)": 0.15,
                       "Liquid cooling: CDUs, manifolds (Div 23)": 0.0, "Controls (Div 25)": 0.50,
                       "Structure & architecture (Div 03-09)": 0.80, "Fire protection (Div 21)": 0.60,
                       "Racks, power strips & cabling (Div 27)": 0.40},
    "design_months": 4, "construction_months": 10,
}
FITOUT_SYSTEM_DIVS = {   # map fit-out systems to division codes (for the horizon ratio method)
    "Electrical (Div 26)": ["26"], "Mechanical (Div 23)": ["23"],
    "Liquid cooling: CDUs, manifolds (Div 23)": ["23"], "Controls (Div 25)": ["25"],
    "Structure & architecture (Div 03-09)": ["03", "04", "05", "06", "07", "08", "09"],
    "Fire protection (Div 21)": ["21"], "Racks, power strips & cabling (Div 27)": ["27"],
}

# Share of the future upgrade that is worth pre-installing on day one ("provisions"): things that
# are cheap now and very expensive later (structure, slab, site, pathways, oversized headers, pads).
PROVISION_SHARE = {"01": None, "02": 1.0, "03": 1.0, "04": 0.5, "05": 1.0, "06": 0.5, "07": 1.0,
                   "08": 0.5, "09": 0.5, "10-12": 0.5, "13": 0.0, "14": 0.5, "21": 0.25, "22": 0.5,
                   "23": 0.40, "25": 0.25, "26": 0.25, "27": 0.25, "28": 0.25, "31": 1.0, "32": 1.0,
                   "33": 1.0}
FUTURE = {"retrofit_premium": 1.35, "phased_premium": 1.10, "demo_pct": 0.06,
          "retrofit_downtime_months": 4.0, "provision_downtime_months": 1.0,
          "probability": 0.70, "idle_carry_pct": 0.02}

# Operating costs per MW of IT per year: Epoch AI, "Total cost of ownership of a one-gigawatt AI data center"
# (14 May 2026, https://epoch.ai/data-insights/ai-datacenter-cost-breakdown): for 1 GW of IT, maintenance $120M,
# labor $40M, taxes $143M (real property, personal property, payroll; after typical abatements), water $6M a year.
# Was 2% / 8+0.5 FTE / 0.3% insurance / 0.5% tax / $2 per m3, all unsourced. Insurance is not in the published
# model, so it is Under research and not counted.
EPOCH_URL = "https://epoch.ai/data-insights/ai-datacenter-cost-breakdown"
OPEX_PER_MW = {"Maintenance": 120_000, "Staff": 40_000, "Taxes (property and payroll)": 143_000, "Water": 6_000}
# Cloud operations overhead: CoreWeave FY2025 sales and marketing ($144M) + general and administrative ($651M) on
# revenue of $5,131M = 15.5% (results of 26 Feb 2026,
# https://investors.coreweave.com/news/news-details/2026/CoreWeave-Reports-Strong-Fourth-Quarter-and-Fiscal-Year-2025-Results/default.aspx).
OVERHEAD_PCT = round((144 + 651) / 5131, 3)
OVERHEAD_URL = ("https://investors.coreweave.com/news/news-details/2026/"
                "CoreWeave-Reports-Strong-Fourth-Quarter-and-Fiscal-Year-2025-Results/default.aspx")
CONTRACT_SCENARIO = ("every GPU under a 3-year reserved contract at the published price, running at full power")
OPEX = {
        "hw_life_years": 5, "refresh_factor": 0.70, "discount_rate": 0.08}

# Long-lead equipment (weeks), current 2026 ranges: see buildcx.LEAD_TIMES (single source of truth).
LONG_LEAD = [(name, lo, hi, basis) for _k, name, lo, hi, _t, basis in CX.LEAD_TIMES]
TRANSFORMER_WEEKS = 162   # planning midpoint (Oct 2026 waitlists); 128 = Q2 2025 average

# Default planning contingency 15% (was 8%). Basis: AACE International PGD 02, Guide to Quantitative Risk Analysis
# (https://library.aacei.org/pgd02/pgd02.shtml, read 2 Dec 2026) gives "20, 15, and 10 percent for Class 5, 4 and 3"
# as an example of simple predetermined percentages (and warns they are generally not recommended over a risk
# analysis); AACE RP 119R-21 (Rev. 28 Nov 2022, https://web.aacei.org/docs/default-source/toc/toc_119r-21.pdf) notes
# a Class 5-style +50/-30% range goes with a contingency of about 25%. This early estimate is labelled +/-30-50%
# (Class 5-like), so 15% is a planning ASSUMPTION at the low end of those references; the Monte Carlo tab shows P50/P80.
CONTINGENCY_DEFAULT = 0.15
# Contingency basis: AACE International PGD 02 and RP 119R-21 (see the comment above and docs/VERIFICATION.md)
CONTINGENCY_NOTE = ("15% planning assumption (was 8%). Published cost-engineering risk guidance "
                    "gives 20%, 15% and 10% as simple example contingencies for early, feasibility and budget-stage "
                    "estimates, and ties a +50/-30% accuracy range to about 25%. Applied once: the cost basis holds "
                    "4%, only the difference is added; the Monte Carlo replaces it rather than adding to it")

DEFAULT_INPUTS = {
    "project_type": GREENFIELD, "project_name": "AI campus - 100 MW",
    "size_by": "IT MW", "it_mw": 100.0, "racks": 200,
    "platform": PL.DEFAULT_PLATFORM, "custom_kw": 135.0, "custom_gpus": None, "custom_it_per_rack": None,
    "region": "US - Northern Virginia", "resilience": "N+1", "horizon": "10 years", "cooling": None,
    # fit-out: the existing hall today
    "current_kw": 15.0, "current_cooling": AIR, "current_gpus": 8, "current_gpu_price": 2.50,
    "current_gpu_hw": 30_000,
    # operations & revenue
    "power_cost": None, "power_stress_2027": False, "utilization": 0.80, "years": 10, "gpu_price": None, "price_change": -0.08,
    "include_it": True, "include_fabric": True,
    # cost options
    # owner_pct: no published rate, so Under research and 0 by default (was 3%, unsourced)
    "contingency": CONTINGENCY_DEFAULT, "owner_pct": 0.0, "escalation": 0.06, "land_per_acre": None,
    "interconnect": None, "months_to_power": 54,   # fallback only; the region default (GRID_WAIT) applies when unset
    "scale_adjust": True,
    "design_months": 9, "construction_months": None,
    # phased delivery: phases None/0 = auto (one phase per 250 MW); months between phase energizations
    "phases": None, "phase_stagger_months": 6.0,
    # sensitivity multipliers (1.0 = as estimated); used by the tornado chart
    "capex_factor": 1.0, "it_factor": 1.0,
    # schedule (None / 0 = auto from MW)
    "fitout_build_months": None, "overtime_hours": 40, "weather_factor": 0.05,
    "congestion_factor": 0.0,
    # engineering
    "fuel_hours": 48.0, "battery_min": 5.0, "voltage": 415.0, "tcs_dT": 10.0,
    # power architecture: AC, rack-level 800 VDC or hall-level 800 VDC; optional user-entered $/MW (None = excluded)
    "power_arch": DV.AC, "dc_cost_per_mw": None,
    # delivery method: stick-built or factory-integrated pods (no pod size or price assumed)
    "delivery_method": DV.STICK, "pod_count": 0, "pod_basis": "IT MW per pod", "pod_size": 0.0,
    "pod_days": DV.POD_DAYS_DEFAULT, "pod_capex": None,
    "ready_power": False, "ready_water": False, "ready_cooling": False, "ready_network": False, "ready_pads": False,
    # NVIDIA DSX POD (used only when delivery_method is DX.DSX; None = not entered)
    "dsx_pods": 0, "dsx_racks_per_pod": DX.RACKS_PER_POD, "dsx_mw_per_pod": None, "dsx_assume_defaults": True,
    "dsx_price_per_pod": None, "dsx_price_per_mw": None, "dsx_integration_per_pod": None, "dsx_lead_weeks": None,
    "dsx_feed": DX.FEED_DC, "dsx_conversion": DX.CONV_RPC, "dsx_conv_lead_weeks": None, "dsx_heat": DX.HEAT_DRY,
    "dsx_freight_miles": DX.FREIGHT_MILES, "dsx_freight_per_mile": DX.FREIGHT_PER_MILE,
    "dsx_crane_per_pod": DX.CRANE_PER_POD, "dsx_pad_per_cy": DX.PAD_PER_CY, "dsx_pods_per_day": DX.PODS_PER_DAY,
    "dsx_soil_kpa": None, "dsx_yard_m2": None, "dsx_design_drybulb_c": None, "dsx_approach_k": None,
    "dsx_crane_t": None, "dsx_route_t": None,
    # future-proof horizon
    "future_kw": None, "future_year": None, "spare_utility_pct": 0.0, "future_probability": 0.70,
    "overhead_pct": OVERHEAD_PCT,
    # "Include in total" checklist (see costlines.py); None = defaults
    "include": None,
}

PRESETS = {
    "100 MW AI campus": {
        "project_type": GREENFIELD, "project_name": "AI campus - 100 MW", "size_by": "IT MW", "it_mw": 100.0,
        "platform": "Vera Rubin NVL72", "region": "US - Northern Virginia", "resilience": "N+1",
        "horizon": "10 years"},
    "10 MW edge AI hall": {
        "project_type": GREENFIELD, "project_name": "Edge AI hall - 10 MW", "size_by": "IT MW", "it_mw": 10.0,
        "platform": "Vera Rubin NVL72", "region": "US - Dallas / Texas", "resilience": "N+1", "horizon": "5 years",
        "design_months": 6},   # utility wait follows the location (Dallas 36 months)
    "Existing-hall fit-out (200 racks, 15 kW -> Vera Rubin)": {
        "project_type": FITOUT, "project_name": "Existing hall - 200 racks", "size_by": "Racks", "racks": 200,
        "platform": "Vera Rubin NVL72", "region": "US - Northern Virginia", "resilience": "N+1",
        "horizon": "5 years", "current_kw": 15.0, "current_cooling": AIR},
    "1 GW AI campus (phased)": {
        "project_type": GREENFIELD, "project_name": "AI campus - 1 GW", "size_by": "IT MW", "it_mw": 1000.0,
        "platform": "Vera Rubin NVL72", "region": "US - Northern Virginia", "resilience": "N+1",
        "horizon": "10 years"},
}
DEFAULT_PRESET = next(iter(PRESETS))


def merged(inp: dict | None) -> dict:
    i = deepcopy(DEFAULT_INPUTS)
    i.update({k: v for k, v in (inp or {}).items()})
    if "months_to_power" not in (inp or {}):                 # not set by the caller: use the region's default
        i["months_to_power"] = region_wait(i.get("region"))[0]
    return i


def is_greenfield(i: dict) -> bool:
    return str(i.get("project_type", "")).lower().startswith("greenfield")


def _npv(rate, flows):
    return sum(cf / (1 + rate) ** t for t, cf in enumerate(flows))


def _payback(flows):
    cum = 0.0
    for t, cf in enumerate(flows):
        prev = cum
        cum += cf
        if t > 0 and cum >= 0 > prev:
            return t - 1 + (-prev / cf if cf else 0)
    return None


def _platform(i: dict) -> dict:
    p = PL.platform(i["platform"], i.get("custom_kw"))
    if i["platform"] not in PL.PLATFORMS:
        if i.get("custom_gpus"):
            p["gpus"] = int(i["custom_gpus"])
        if i.get("custom_it_per_rack"):
            p["it_per_rack"] = float(i["custom_it_per_rack"])
    return p


def _gpu_price(i, p):
    return float(i["gpu_price"]) if i.get("gpu_price") else float(p["gpu_hr"])


def _power_cost(i):
    base = float(i["power_cost"]) if i.get("power_cost") else REGIONS[i["region"]]["power"]
    return base + (NT.POWER_STRESS_ADDER if i.get("power_stress_2027") else 0.0)


def _land_price(i):
    return float(i["land_per_acre"]) if i.get("land_per_acre") is not None else REGIONS[i["region"]]["land"]


def _design(p: dict, racks: float, cooling: str, i: dict, land_per_acre=0.0, gsf_per_mw=None):
    params = {"fuel_hours": i.get("fuel_hours"), "battery_min": i.get("battery_min"),
              "voltage": i.get("voltage"), "tcs_dT": i.get("tcs_dT"), "wue_dry": i.get("_dsx_wue")}
    return DS.design(racks=racks, kw=p["kw"], kw_peak=p["kw_peak"], cooling=cooling, liquid=p["liquid"],
                     weight_lb=p["weight_lb"], rack_w_m=p["rack_w_m"], rack_d_m=p["rack_d_m"],
                     white_sf=p["white_sf"], gsf_per_mw=gsf_per_mw or p["gsf_per_mw"], cdu_mw=p["cdu_mw"],
                     resilience=i["resilience"], utilization=i["utilization"], land_per_acre=land_per_acre,
                     params=params, gpus=int(p.get("gpus") or 0))


CONTRACT_YEARS = 3            # every platform's rate is a 3-year reserved price (see platforms.RATE_URL)


def _revenue_flows(invest, year1_rev, opex, hw, years, change, refresh_factor, life, rev_share=0.0):
    """Cash flows: year 0 = -invest; the rental rate is a 3-year reserved price, so it is held for each 3-year
    contract and re-priced at the market change (`change`/yr compounded over the contract) at each renewal; it
    resets with new hardware at a refresh. `opex` is the fixed yearly cost; `rev_share` is the revenue-linked cost
    (cloud operations overhead), which follows each year's revenue instead of staying at its year-1 amount."""
    flows, revs, age = [-invest], [], 0
    for y in range(1, years + 1):
        rev = year1_rev * (1 + change) ** (CONTRACT_YEARS * (age // CONTRACT_YEARS))
        cf = rev * (1 - rev_share) - opex
        if hw and y % life == 0 and y < years:
            cf -= hw * refresh_factor
            age = -1
        age += 1
        flows.append(cf)
        revs.append(rev)
    return flows, revs


def _plan(i, p, it_mw, racks, dz, gf=True, needs_new_service=True, horizon_active=False):
    """Schedule, order-by dates, commissioning and risks (buildcx). months_to_rfs = substantial completion."""
    cx = CX.plan(it_mw=it_mw, racks=racks, kw=p["kw"], cooling_d2c=dz["cooling"] == D2C, liquid=dz["liquid"],
                 onsite_hv=bool(dz.get("onsite_hv")), greenfield=gf, i=i, platform_status=p.get("status", "shipping"),
                 horizon_active=horizon_active, needs_new_service=needs_new_service,
                 gen_mw=float(dz["params"].get("gen_mw", 3.0)))
    return cx["schedule"], cx


def _planned_energization(sch: dict) -> float:
    """Month field work alone would allow energization (start of the 'Waiting' bar, else the energization month)."""
    w = [ph["start"] for ph in sch["phases"] if ph.get("kind") == "wait"]
    return w[0] if w else sch["energization"]


def _esc(i, months):
    return (1 + float(i.get("escalation") or 0)) ** (months / 12) - 1


# =============================================================================== GREENFIELD
def greenfield_cost(p: dict, it_mw: float, design: dict, i: dict, include_land=True) -> dict:
    """Facility cost for one design point (today's dollars before escalation)."""
    reg = REGIONS[i["region"]]["factor"]
    size_f = scale_factor(it_mw, bool(i.get("scale_adjust", True)))
    base = p["rate"] * it_mw * size_f
    div = {d: base * s for d, s in p["mix"].items()}
    U = PL.UNIT_PRICES
    soft = 1 + U["soft_on_change"]
    v = design["v"]
    # resilience changes priced from the design counts vs the N+1 basis
    changes = []
    if i["resilience"] != "N+1":
        ref = DS.design(**{**design["_args"], "resilience": "N+1"})["v"]
        g = v["gens"] - ref["gens"]
        mult = {"N+2": U["generator_multiplier_n2"], "2N": U["generator_multiplier_2n"]}.get(i["resilience"], 1.0)
        if g:
            changes.append((f"Generators {ref['gens']:,.0f} -> {v['gens']:,.0f}", "26", g * U["generator_3mw"] * mult * soft))
        u = v["ups_modules"] - ref["ups_modules"]
        # DSX POD on 800 VDC: NVIDIA's DSX design provides no UPS for the GPU racks and the 800 VDC conversion
        # line already nets the UPS out, so extra UPS modules for a higher tier are not added (no double count).
        if u and not DX.no_rack_ups(i):
            m = U["ups_multiplier_2n"] if i["resilience"] == "2N" else 1.0
            changes.append((f"UPS modules {ref['ups_modules']:,.0f} -> {v['ups_modules']:,.0f}", "26",
                            u * U["ups_module_1mw"] * m * soft))
        t = (v["unit_subs_it"] + v["unit_subs_mech"]) - (ref["unit_subs_it"] + ref["unit_subs_mech"])
        if t:
            changes.append((f"MV/LV transformers + switchboards {t:+,.0f}", "26", t * 450_000 * soft))
        cd = v["cdus"] - ref["cdus"]
        if cd:
            changes.append((f"CDUs {ref['cdus']:,.0f} -> {v['cdus']:,.0f}", "23", cd * U["cdu_skid"] * soft))
    fh = float(i.get("fuel_hours") or 48)
    if abs(fh - 48) > 1e-9:
        changes.append((f"Fuel storage 48 h -> {fh:.0f} h", "22", PL.FUEL_COST_PER_MW_HOUR * it_mw * (fh - 48) * soft))
    dsx_rows = []
    if DX.active(i):
        dch, dsx_rows = DX.cost_changes(i, p, it_mw, design, div)
        changes += dch
    cont = float(i.get("contingency") if i.get("contingency") is not None else PL.BASE_CONTINGENCY)
    cont_adj = base / PL.GC_AND_CONTINGENCY_DIVISOR * (cont - PL.BASE_CONTINGENCY)
    capped = []
    for name, d, amt in changes:
        key = next(k for k in div if k.startswith(d))
        # a reduction cannot remove more than half of its division (tiny sites: one fewer 3 MW unit
        # would otherwise make the division negative)
        amt = max(amt, -0.5 * div[key])
        div[key] += amt
        capped.append((name, d, amt))
    changes = capped
    hard = sum(div.values())
    region_adj = (hard + cont_adj) * (reg - 1)
    facility = hard + cont_adj + region_adj
    owner = facility * float(i.get("owner_pct") or 0)
    land = design["v"]["land_acres"] * _land_price(i) if include_land else 0.0
    # Utility-side works: the facility basis (Bernstein's scope) already includes substations, so no separate
    # allowance is added (was an unsourced $80k per MW of service). A user-entered figure still counts.
    inter = float(i["interconnect"]) if i.get("interconnect") is not None else 0.0
    return {"base": base, "size_factor": size_f, "divisions": div, "changes": changes, "contingency_pct": cont,
            "contingency_adj": cont_adj, "region_factor": reg, "region_adj": region_adj, "facility": facility,
            "owner": owner, "land": land, "interconnect": inter, "dsx_rows": dsx_rows}


def run_greenfield(i: dict) -> dict:
    p = _platform(i)
    kw = p["kw"]
    cooling, auto = effective_cooling(kw, i.get("cooling"))
    if i.get("size_by") == "Racks":
        racks = int(i["racks"])
        it_mw = racks * kw / 1000
    else:
        it_mw = float(i["it_mw"])
        racks = math.ceil(it_mw * 1000 / kw - 1e-9)
    sz = None
    if DX.active(i):
        # DSX POD: whole PODs (count x racks per POD x rack kW, or your per-POD MW)
        sz = DX.sizing(i, p, it_mw, racks)
        it_mw, racks = sz["it_mw"], sz["racks"]
        p = DX.pod_platform(i, p)             # Vera Rubin inside the POD: 100% of rack heat to liquid
    land_price = _land_price(i)
    # IT MW is kept exact; the design uses the exact (fractional) rack count, positions are whole racks
    dz = _design(p, it_mw * 1000 / kw, cooling, i, land_price)
    if sz and DX.heat(i) == DX.HEAT_TOWER and cooling == D2C:
        # open towers evaporate water: same evaporation + blowdown formula as the air-cooled designs
        i = {**i, "_dsx_wue": DX.tower_wue(dz["v"]["reject_kw"] / (it_mw * 1000),
                                           DS.DEFAULTS["h_fg"], DS.DEFAULTS["coc"])}
        dz = _design(p, it_mw * 1000 / kw, cooling, i, land_price)
    dz["_args"] = dict(racks=it_mw * 1000 / kw, kw=p["kw"], kw_peak=p["kw_peak"], cooling=cooling, liquid=p["liquid"],
                       weight_lb=p["weight_lb"], rack_w_m=p["rack_w_m"], rack_d_m=p["rack_d_m"],
                       white_sf=p["white_sf"], gsf_per_mw=p["gsf_per_mw"], cdu_mw=p["cdu_mw"],
                       resilience=i["resilience"], utilization=i["utilization"], land_per_acre=land_price,
                       params={"fuel_hours": i.get("fuel_hours"), "battery_min": i.get("battery_min"),
                               "voltage": i.get("voltage"), "tcs_dT": i.get("tcs_dT"), "wue_dry": i.get("_dsx_wue")})
    c = greenfield_cost(p, it_mw, dz, i)
    h = i.get("horizon") or "Today only"
    sch, cx = _plan(i, p, it_mw, racks, dz, gf=True,
                    horizon_active=bool((i.get("future_kw") or HORIZONS.get(h) or 0) > p["kw"]))
    esc = (c["facility"] + c["owner"]) * _esc(i, sch["mid_point_months"])
    # The estimate escalates to the PLANNED construction mid-point (NTP + build / 2) and assumes the works are built
    # early and wait for utility power. If instead construction is started later so it finishes at the power date,
    # the mid-point moves by the wait and escalation is higher; shown, not added to the total (owner's choice).
    wait = max(sch["energization"] - _planned_energization(sch), 0.0)
    esc_late = (c["facility"] + c["owner"]) * _esc(i, sch["mid_point_months"] + wait) - esc
    sch["escalation_if_back_scheduled"] = esc_late
    sch["wait_months"] = wait
    for ph in sch["phases"]:
        if ph.get("kind") == "wait" and esc_late > 0:
            ph["note"] = (ph.get("note", "") + f". If construction starts later so it finishes at the power date, the "
                          f"spend mid-point moves {wait:,.0f} months and escalation adds about {_money(esc_late)} (not in "
                          "the total, which escalates to the planned mid-point); building early instead carries idle "
                          "capital for those months.")
    construction = c["facility"] + c["owner"] + esc + c["land"] + c["interconnect"]
    # IT and economics
    gpus = racks * p["gpus"]
    it_hw = racks * p["it_per_rack"]
    dsx = None
    if sz:
        moved = -sum(r["Amount"] for r in c["dsx_rows"] if r.get("Moved"))   # site scope that moved into the POD
        dit = DX.it_hardware(i, p, sz, moved * c["region_factor"] / max(sz["pods"], 1))
        it_hw = dit["total"]
        dsch = DX.schedule(i, sch, sz)
        sch["phases"] += dsch["phases"]
        sch["dsx"] = dsch
        cx["risks"] += DX.risks(dsch, dit["complete"])
        cx["tables"] = CX.tables(cx)
        dsx = (dit, dsch)
    fabric = p["fabric_per_mw"] * it_mw
    cl = CL.greenfield_lines(c, dz, p, it_mw, it_mw * 1000 / kw, esc, it_hw, fabric, i.get("include"))
    capex = cl["total"]
    lines = {r["label"]: r["amount"] for r in cl["rows"] if r["included"]}
    it_total = _it_total(i, cl, it_hw, fabric)
    cf, itf = float(i.get("capex_factor") or 1.0), float(i.get("it_factor") or 1.0)
    eco = _economics(i, it_mw, dz, cl["non_it_total"] * cf, c["facility"] * cf, gpus, _gpu_price(i, p), it_total * itf,
                     plat=p)
    eco.update(npv_from_today(eco, sch["mid_point_months"], sch["sc"]))
    fut = future_paths(i, p, it_mw, cooling, dz, mode="greenfield", day1_cost=c, eco=eco)
    d = {"platform": p, "kw": kw, "racks": racks, "it_mw": it_mw, "cooling": cooling, "cooling_auto": auto,
         "design": dz, "cost": c, "lines": lines, "escalation": esc, "capex": capex, "cost_lines": cl,
         "construction_basis": construction, "capex_all": cl["total_all"],
         "facility_per_mw": c["facility"] / it_mw, "capex_per_mw": capex / it_mw,
         "gsf": dz["v"]["gross_sf"], "facility_per_gsf": c["facility"] / dz["v"]["gross_sf"],
         "gpus": gpus, "it_hw": it_hw, "fabric": fabric, "schedule": sch, **eco}
    if sz and (i.get("dsx_feed") or DX.FEED_DC) == DX.FEED_DC:
        # the POD takes 800 VDC: conversion sits upstream (hall-level DC), priced in Div 26 by the DSX build-up
        d["power_arch"] = DV.power_architecture({**i, "power_arch": DV.DC_HALL}, kw, p["kw_peak"], it_mw, dz["v"])
        rate_dc, tag = DX.dc_net_per_mw(i)
        d["power_arch"]["extra_cost"] = None
        d["power_arch"]["cost_note"] = (f"DSX POD: 800 VDC conversion priced in Div 26 at ${rate_dc:,.0f}/MW net "
                                        f"({tag}), included in the cost lines.")
    else:
        d["power_arch"] = DV.power_architecture(i, kw, p["kw_peak"], it_mw, dz["v"])
    d["pods"] = DV.pods(i, kw, it_mw, cx["schedule"])
    d["core_shell"] = DV.core_shell(dz, DV.target_designs(i, it_mw, _design))
    d["dsx"] = ({"active": False} if not sz else
                DX.summary(i, p, sz, dsx[0], dsx[1], c["dsx_rows"], DX.checks(i, p, sz, dsx[1], dz["v"], it_mw)))
    res = {"mode": "greenfield", "inputs": i, "design": d, "future": fut, "long_lead": LONG_LEAD, "cx": cx}
    res["warnings"] = _warnings(res)
    if d["dsx"]["active"]:
        res["warnings"] += ["DSX POD: " + n for n in d["dsx"]["notes"]]
    res["checks"] = benchmark_checks(res)
    res["reconciliation"] = cw_reconciliation(res)
    res["recommendation"] = recommendation(res)
    return res


def _it_total(i, cl, it_hw, fabric):
    """IT in the ROI: ticked IT lines always count; 'Include GPU / IT hardware in ROI' adds them too."""
    inc = cl["include"]
    roi = bool(i.get("include_it", True))
    return ((it_hw if (roi or inc["gpu"]) else 0.0) +
            (fabric if ((roi and i.get("include_fabric", True)) or inc["fabric"]) else 0.0))


def _economics(i, it_mw, dz, capex, facility, gpus, price, it_total, plat=None):
    v = dz["v"]
    pc = _power_cost(i)
    reg = REGIONS[i["region"]]["factor"]
    it_energy = v["it_mwh"] * 1000 * pc
    fac_energy = v["fac_mwh"] * 1000 * pc
    over = fac_energy - it_energy
    cool_share = dz["params"]["cool_avg"][dz["cooling"]] / max(v["pue"] - 1, 1e-9)
    opex_items = {"IT energy": it_energy, "Cooling energy": over * cool_share,
                  "Other facility energy (UPS losses, lighting)": over * (1 - cool_share)}
    opex_items.update({f"{k} (published, per MW of IT)": per * it_mw for k, per in OPEX_PER_MW.items()})
    util = i["utilization"]
    rev1 = gpus * price * util * HOURS
    oh = float(i.get("overhead_pct") if i.get("overhead_pct") is not None else OVERHEAD_PCT)
    opex_items[f"Cloud operations overhead ({oh:.1%} of revenue: sales and administration)"] = rev1 * oh
    opex = sum(opex_items.values())
    invest = capex + it_total
    years = int(i["years"])
    flows, revs = _revenue_flows(invest, rev1, opex - rev1 * oh, it_total, years, float(i.get("price_change") or 0),
                                 OPEX["refresh_factor"], OPEX["hw_life_years"], rev_share=oh)
    out = {"opex_items": opex_items, "opex": opex, "power_cost": pc, "gpu_price": price, "revenue": rev1,
           "revenues": revs, "it_total": it_total, "total_invest": invest, "net_year1": rev1 - opex,
           "cash_flows": flows, "npv": _npv(OPEX["discount_rate"], flows), "payback": _payback(flows),
           "overhead_pct": oh, "opex_fixed": opex - rev1 * oh, "basis": "gpu"}
    # Facility-only view: the owner leases the powered hall to a tenant who owns the GPUs. Revenue is the wholesale
    # lease rate; electricity is billed to the tenant on top (CBRE H1 2026), so energy is not an owner cost here.
    lr, lsrc = lease_rate(i["region"])
    lrev = it_mw * 1000 * lr * 12
    energy_keys = ("IT energy", "Cooling energy", "Other facility energy (UPS losses, lighting)")
    lopex = sum(v_ for k_, v_ in opex_items.items() if k_ not in energy_keys and not k_.startswith("Cloud operations"))
    lflows = [-capex] + [lrev - lopex] * years
    out["lease"] = {"rate": lr, "source": lsrc, "revenue": lrev, "opex": lopex, "invest": capex, "cash_flows": lflows,
                    "npv": _npv(OPEX["discount_rate"], lflows), "payback": _payback(lflows)}
    if it_total:
        def _pb(rate):
            r1 = gpus * rate * util * HOURS
            fl, _ = _revenue_flows(invest, r1, opex - rev1 * oh, it_total, years, float(i.get("price_change") or 0),
                                   OPEX["refresh_factor"], OPEX["hw_life_years"], rev_share=oh)
            pb = _payback(fl)
            return 99.0 if pb is None else pb

        def _need(target):
            lo, hi = 0.0, max(price, 1.0) * 20
            if _pb(hi) > target:
                return None
            for _ in range(60):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if _pb(mid) > target else (lo, mid)
            return hi
        out["breakeven"] = {"rate_3yr_payback": _need(3.0), "rate_life_payback": _need(float(OPEX["hw_life_years"])),
                            "life_years": OPEX["hw_life_years"]}
    if plat is not None and it_total:
        tv = TK.view(plat["name"], gpus, int(plat.get("gpus") or 0), float(plat["kw"]))
        if tv["status"] == TK.IN_DEVELOPMENT:
            out["token"] = tv
        else:
            trev = gpus * tv["usd_per_gpu_hr"] * util * HOURS
            tfl, _ = _revenue_flows(invest, trev, opex - rev1 * oh, it_total, years,
                                    float(i.get("price_change") or 0), OPEX["refresh_factor"], OPEX["hw_life_years"],
                                    rev_share=oh)
            tv.update({"revenue": trev, "net_year1": trev * (1 - oh) - (opex - rev1 * oh), "cash_flows": tfl,
                       "npv": _npv(OPEX["discount_rate"], tfl), "payback": _payback(tfl)})
            tv["margin"] = tv["net_year1"] / trev if trev else None
            out["token"] = tv
    out["contract"] = _contract_view(out, v, it_mw, pc, invest, capex, gpus, price, oh, lrev, lopex)
    if out.get("token", {}).get("usd_per_gpu_hr") and it_total:
        out["token"]["contract"] = _contract_view(out, v, it_mw, pc, invest, capex, gpus, out["token"]["usd_per_gpu_hr"],
                                                  oh, lrev, lopex)
    if not bool(i.get("include_it", True)) and not it_total:
        # IT hardware left out: GPU rental revenue would be income without its cost, so use the lease view instead.
        out.update({"revenue": lrev, "revenues": [lrev] * years, "opex": lopex, "net_year1": lrev - lopex,
                    "cash_flows": lflows, "npv": out["lease"]["npv"], "payback": out["lease"]["payback"],
                    "overhead_pct": 0.0, "opex_fixed": lopex, "basis": "lease",
                    "opex_items": {k_: v_ for k_, v_ in opex_items.items()
                                   if k_ not in energy_keys and not k_.startswith("Cloud operations")}})
    return out


def _contract_view(eco, v, it_mw, pc, invest, capex, gpus, rate, oh, lrev, lopex) -> dict:
    """Returns from sourced inputs only (no future prices, refresh cost or discount rate): the scenario is every GPU
    under a 3-year reserved contract at the published price, running at full power. Energy = IT load x PUE x 8,760 h
    x power price; fixed costs = published per-MW figures; overhead = published share of revenue."""
    fixed = sum(per * it_mw for per in OPEX_PER_MW.values())
    energy = it_mw * 1000 * HOURS * float(v["pue"]) * pc
    rev = gpus * rate * HOURS
    net = rev * (1 - oh) - energy - fixed
    def need(years):
        return (invest / years + energy + fixed) / (gpus * HOURS * (1 - oh)) if gpus else None
    lnet = lrev - lopex
    return {"rate": rate, "revenue": rev, "energy": energy, "fixed": fixed, "overhead": rev * oh, "net": net,
            "invest": invest, "recovered_3yr": 3 * net / invest if invest else None,
            "years_to_recover": invest / net if net > 0 else None,
            "rate_3yr": need(3), "rate_5yr": need(5),
            "lease_years_to_recover": capex / lnet if lnet > 0 else None, "lease_net": lnet}


def npv_from_today(eco: dict, mid_months: float, rfi_months: float) -> dict:
    """The ROI cash flows start at ready for IT (year 0 = the month the facility is ready, year 1 = first year of
    revenue), so NPV and payback are measured FROM READY FOR IT, pre-tax and unlevered. This adds the same project
    valued from today: non-IT construction spend at the construction mid-point, IT hardware at ready for IT and the
    operating years shifted by the months to ready for IT, all at the same discount rate."""
    r = OPEX["discount_rate"]
    flows = eco["cash_flows"]
    it = eco["it_total"]
    non_it = eco["total_invest"] - it
    yr = max(float(rfi_months or 0), 0.0) / 12
    ym = min(max(float(mid_months or 0), 0.0) / 12, yr)
    npv0 = (-non_it / (1 + r) ** ym - it / (1 + r) ** yr
            + sum(cf / (1 + r) ** (t + yr) for t, cf in enumerate(flows) if t > 0))
    return {"npv_today": npv0, "rfi_months": float(rfi_months or 0),
            "npv_basis": (f"NPV and payback count from ready for IT (month {float(rfi_months or 0):,.0f}), pre-tax and "
                          f"unlevered at {r:.0%}; valued from today (construction spend at its mid-point, revenue from "
                          f"ready for IT) the NPV is {_money(npv0)}.")}


# =============================================================================== FUTURE PATHS
def _target_platform(T: float) -> dict:
    for n in PL.LADDER:
        if abs(PL.PLATFORMS[n]["kw"] - T) < 1e-9:
            return dict(PL.PLATFORMS[n])
    return PL.custom_platform(T)


def future_paths(i, p0, it_mw, cooling0, dz0, mode, day1_cost=None, eco=None, fit=None):
    h = i.get("horizon") or "Today only"
    T = i.get("future_kw") or HORIZONS.get(h)
    if not T or T <= p0["kw"] + 1e-9:
        return {"active": False, "horizon": h, "target_kw": T,
                "reason": ("No future-proof horizon selected." if not T else
                           f"The day-one platform ({p0['kw']:.0f} kW/rack) already meets the {h} target.")}
    T = float(T)
    pT = _target_platform(T)
    spare = float(i.get("spare_utility_pct") or 0)
    mw_T = it_mw * (1 + spare)
    racks_T = mw_T * 1000 / T
    cool_T, _ = effective_cooling(T, D2C)
    dzT = _design(pT, racks_T, cool_T, i, 0.0)
    years = int(i["years"])
    Y = int(i.get("future_year") or HORIZON_ARRIVAL.get(h, 5))
    Y = max(1, min(Y, years))
    reg = REGIONS[i["region"]]["factor"]
    # ---- division deltas (positive part), today's dollars
    if mode == "greenfield":
        mult = (1 + day1_cost["contingency_adj"] / day1_cost["base"]) * reg * (1 + float(i.get("owner_pct") or 0))
        c0 = {d: p0["rate"] * it_mw * s * mult for d, s in p0["mix"].items()}
        cT = {d: pT["rate"] * mw_T * s * mult for d, s in pT["mix"].items()}
        rows = []
        for d in PL.DIVISIONS:
            delta = max(cT[d] - c0[d], 0.0)
            code = d.split(" ")[0]
            rows.append({"item": d, "group": PL.group_of(d), "today": c0[d], "future": cT[d], "delta": delta,
                         "code": code})
        nonzero = [r for r in rows if r["code"] != "01"]
        tot = sum(r["delta"] for r in nonzero) or 1.0
        gc_share = sum(r["delta"] * PROVISION_SHARE[r["code"]] for r in nonzero) / tot
        for r in rows:
            r["share"] = gc_share if r["code"] == "01" else PROVISION_SHARE[r["code"]]
        replaced_base = sum(c0[d] for d in PL.DIVISIONS if d.split(" ")[0] in ("13", "23", "26"))
        monthly_rev = _margin_in_year(eco, Y) / 12
    else:
        rows = []
        f_soft = (1 + FITOUT_RATES["soft_pct"]) * (1 + FITOUT_RATES["contingency_pct"])
        for sysname, cost in fit["systems"].items():
            codes = FITOUT_SYSTEM_DIVS[sysname]
            g0 = p0["rate"] * sum(s for d, s in p0["mix"].items() if d.split(" ")[0] in codes)
            gT = pT["rate"] * sum(s for d, s in pT["mix"].items() if d.split(" ")[0] in codes)
            ratio = (gT * mw_T) / (g0 * it_mw) if g0 else 1.0
            delta = max(cost * (ratio - 1), 0.0) * f_soft
            share = {"Structure & architecture (Div 03-09)": 1.0, "Mechanical (Div 23)": 0.40,
                     "Liquid cooling: CDUs, manifolds (Div 23)": 0.40}.get(sysname, 0.25)
            rows.append({"item": sysname, "group": sysname, "today": cost * f_soft, "future": cost * f_soft + delta,
                         "delta": delta, "share": share, "code": sysname})
        replaced_base = sum(v * f_soft for k, v in fit["systems"].items()
                            if k.startswith(("Electrical", "Mechanical", "Liquid")))
        monthly_rev = _margin_in_year(fit, Y) / 12
    delta = sum(r["delta"] for r in rows)
    prov = sum(r["delta"] * r["share"] for r in rows)
    F = FUTURE
    esc_y = (1 + float(i.get("escalation") or 0)) ** Y
    disc = (1 + OPEX["discount_rate"]) ** Y
    A_later = delta * F["retrofit_premium"] + replaced_base * F["demo_pct"]
    B_later = (delta - prov) * F["phased_premium"]
    paths = [
        {"path": "Build for today, retrofit later", "day1": 0.0, "later": A_later,
         "downtime_months": F["retrofit_downtime_months"]},
        {"path": "Build today + future-ready provisions", "day1": prov, "later": B_later,
         "downtime_months": F["provision_downtime_months"]},
        {"path": "Full future build on day one", "day1": delta, "later": 0.0, "downtime_months": 0.0},
    ]
    prob = float(i.get("future_probability") if i.get("future_probability") is not None else F["probability"])
    carry_pv = sum(F["idle_carry_pct"] / (1 + OPEX["discount_rate"]) ** t for t in range(1, Y + 1))
    for x in paths:
        x["later_nominal"] = x["later"] * esc_y
        x["downtime_cost"] = x["downtime_months"] * monthly_rev
        x["idle_carry"] = (x["day1"] - prov if x["path"].startswith("Full") else 0.0) * carry_pv
        x["nominal_total"] = x["day1"] + x["later_nominal"] + x["downtime_cost"]
        x["pv_total"] = x["day1"] + x["idle_carry"] + prob * (x["later_nominal"] + x["downtime_cost"]) / disc
    best = min(paths, key=lambda x: x["pv_total"])
    provisions = provision_list(p0, pT, dz0, dzT, T, spare, mode)
    return {"active": True, "horizon": h, "horizon_text": HORIZON_TEXT.get(h, f"Target {T:,.0f} kW/rack"),
            "target_kw": T, "target_platform": pT, "target_mw": mw_T, "target_racks": racks_T,
            "target_cooling": cool_T, "design_T": dzT, "year": Y, "rows": rows, "delta": delta,
            "provisions_cost": prov, "paths": paths, "best": best["path"], "spare_pct": spare,
            "provisions": provisions, "probability": prob, "monthly_margin": monthly_rev}


def _margin_in_year(eco, Y):
    revs = eco["revenues"]
    rev = revs[min(Y, len(revs)) - 1] if revs else eco["revenue"]
    oh = float(eco.get("overhead_pct") or 0.0)
    return max(rev * (1 - oh) - eco.get("opex_fixed", eco["opex"]), 0.0)


def provision_list(p0, pT, dz0, dzT, T, spare, mode):
    """Future-ready provisions: what to build in now, when to buy the rest, and why it pays."""
    v0, vT = dz0["v"], dzT["v"]
    gf = mode == "greenfield"
    items = [
        ("Structure and floor load", f"Design the slab/structure for {pT['weight_lb']:,.0f} lb racks "
         f"({vT['rack_psf']:,.0f} psf on the footprint, {vT['caster_kn']:.1f} kN per caster) vs "
         f"{v0['rack_psf']:,.0f} psf today; reserve overhead hanger capacity for liquid headers.",
         "Pre-install (cheap now, near-impossible later)",
         "Rack weight rises every generation; strengthening a live hall means shutdowns, shoring and coring."),
        ("Clear height", "Keep about 18-20 ft clear under structure in the data halls (slab-on-grade, overhead "
         "busway, tray and liquid headers stacked in tiers).", "Structure now" if gf else "Check the existing hall",
         "Overhead services multiply with density; height cannot be added to a finished building."),
        ("Liquid cooling", f"Size headers and pipe galleries for {vT['tcs_lps'] / max(vT['taps'] / 2, 1) * 60:,.0f} L/min "
         f"per rack (today {v0['tcs_lps'] / max(v0['taps'] / 2, 1) * 60:,.0f}); valved taps for future CDUs.",
         "Oversize pipework now; add CDUs later",
         "Hot-tapping a live coolant loop risks the IT; pipe is a small share of cooling cost."),
        ("CDU space", f"Reserve floor space, power and valved connections for {vT['cdus']:,.0f} CDUs at the target "
         f"(today {v0['cdus']:,.0f}).", "Reserve space; buy later",
         "CDUs are long-lead (30-50 weeks) and need floor area next to the halls."),
        ("Power distribution", f"Busway pathways and tap-off space for {vT['rack_amps']:,.0f} A per rack feed "
         f"(today {v0['rack_amps']:,.0f} A); {vT['busway_rating']:,.0f} A row busway.",
         "Pathways and supports now; busway later",
         "Supports, penetrations and firestopping are cheap during construction and disruptive later."),
        ("Pathways at 2x", "Cable tray, conduit and duct-bank capacity at about twice day-one fill, with "
         "fire-rated sleeves left spare.", "Build the pathways now",
         "Fabric fiber counts grow with every GPU generation; pathways are the hard part to add."),
        ("800 VDC readiness", f"Reserve space and pathways for 800 VDC power conversion (sidecars or central "
         f"rectifiers); a {T:,.0f} kW rack draws {T * 1000 / 54:,.0f} A at 54 VDC vs {T * 1000 / 800:,.0f} A at 800 VDC.",
         "Reserve space and pathways; buy later",
         "Announced MW-class racks move to 800 VDC distribution; at 54 VDC the copper becomes impractical."),
        ("Rack bay", f"Rack position {pT['rack_w_m'] * 1000:,.0f} x {pT['rack_d_m'] * 1000:,.0f} mm at the target "
         f"(today {p0['rack_w_m'] * 1000:,.0f} x {p0['rack_d_m'] * 1000:,.0f} mm); plan rows for "
         f"{dzT['v']['taps'] / 2:,.0f} racks.", "Lay out rows and containment for both",
         "Row pitch fixes the white space; changing it later moves every pipe and busway."),
        ("Power headroom", f"Utility service {vT['service_mva']:,.0f} MVA at the target vs {v0['service_mva']:,.0f} MVA "
         "today; spare transformer and switchgear bays, duct banks and pads.", "Contract the MW and build pads now",
         "Utility capacity and large transformers are the longest leads (years); a bay is cheap."),
        ("Heat rejection and warm water", f"Yard space for {vT['reject_kw'] / 1000:,.1f} MW of heat rejection "
         f"(today {v0['reject_kw'] / 1000:,.1f} MW); warm-water design (facility supply about 30-45 C) for dry "
         "coolers and future heat reuse.", "Reserve yard; add units later",
         "Warm water allows dry coolers with little or no water use and makes heat export possible."),
        ("Generators and on-site power", "Multi-fuel-capable generator plant (renewable diesel; gas-ready "
         "pads) and yard space for on-site generation or battery storage.", "Reserve space and connections",
         "Grid waits are long; bridging or on-site power may be needed later and needs space and permits."),
    ]
    return [{"provision": a, "what": b, "when": c, "why": w} for a, b, c, w in items]


# =============================================================================== FIT-OUT
def fitout_scenario(name, racks, kw, cooling_chosen, gpus_per_rack, gpu_price, gpu_hw_each, i, p=None):
    R = FITOUT_RATES
    cooling, auto = effective_cooling(kw, cooling_chosen)
    reg = REGIONS[i["region"]]["factor"]
    fe, fm = R["redundancy"][i["resilience"]]
    it_kw = racks * kw
    it_mw = it_kw / 1000
    hd = kw > R["hd_threshold_kw"]
    elec = {k: v * it_kw * fe for k, v in R["electrical_per_kw"].items()}
    if hd:
        elec["High-density distribution premium"] = R["hd_electrical_premium_per_kw"] * it_kw * fe
    mech = {k: v * it_kw * fm for k, v in R["mechanical_per_kw"][cooling].items()}
    liquid = {}
    if cooling == D2C:
        lf = (p or {}).get("liquid", 0.85)
        n_cdu = math.ceil(it_mw * lf / 1.6 - 1e-9)
        n_cdu += DS.spares(n_cdu, i["resilience"], DS.DEFAULTS["cdu_group"])
        liquid[f"CDUs ({n_cdu} x 1.6 MW)"] = n_cdu * R["cdu_skid"]
    if R["manifold_per_rack"][cooling]:
        liquid["Rack manifolds / rear doors"] = R["manifold_per_rack"][cooling] * racks
    white = R["white_sf_per_rack"] * racks
    gsf = white + R["support_sf_per_mw"] * it_mw
    struct = {"Shell refurbishment & architectural fit-out": R["shell_per_gsf"] * gsf}
    if hd:
        struct["Heavy-rack slab strengthening & bracing"] = R["heavy_slab_per_sf"] * white + R["heavy_per_rack"] * racks
    systems_detail = {
        "Electrical (Div 26)": elec, "Mechanical (Div 23)": mech,
        "Liquid cooling: CDUs, manifolds (Div 23)": liquid,
        "Controls (Div 25)": {"BMS + EPMS": R["controls_per_kw"] * it_kw},
        "Structure & architecture (Div 03-09)": struct,
        "Fire protection (Div 21)": {"Pre-action sprinklers, VESDA, clean agent": R["fire_per_gsf"] * gsf},
        "Racks, power strips & cabling (Div 27)": {"Racks, rPDUs, cabling, fibre": racks * (
            R["rack_per_rack"] + R["rpdu_per_kw"] * kw + R["cabling_per_rack"] + R["cabling_per_gpu"] * gpus_per_rack)},
    }
    systems = {k: sum(v.values()) * reg for k, v in systems_detail.items()}
    direct = sum(systems.values())
    soft = direct * R["soft_pct"]
    cont = (direct + soft) * R["contingency_pct"]
    months_mid = R["design_months"] + R["construction_months"] / 2
    esc = (direct + soft + cont) * _esc(i, months_mid)
    capex = direct + soft + cont + esc
    gpus = racks * gpus_per_rack
    return {"name": name, "racks": racks, "kw": kw, "cooling": cooling, "cooling_chosen": cooling_chosen,
            "cooling_auto": auto, "it_kw": it_kw, "it_mw": it_mw, "gsf": gsf, "systems": systems,
            "systems_detail": {k: {a: b * reg for a, b in v.items()} for k, v in systems_detail.items()},
            "direct": direct, "soft": soft, "contingency": cont, "escalation": esc, "capex": capex,
            "capex_per_mw": capex / it_mw if it_mw else 0, "gpus": gpus, "gpu_price": gpu_price,
            "gpu_hw": gpus * gpu_hw_each if i.get("include_it", True) else 0.0,
            "cooling_ok": kw <= DS.MAX_KW[cooling], "cooling_max": DS.MAX_KW[cooling]}


def run_fitout(i: dict) -> dict:
    p = _platform(i)
    if i.get("size_by") == "IT MW":
        racks = math.ceil(float(i["it_mw"]) * 1000 / p["kw"] - 1e-9)
    else:
        racks = int(i["racks"])
    cur_p = dict(PL.custom_platform(float(i["current_kw"])), weight_lb=1_200, rack_w_m=0.6, rack_d_m=1.2,
                 white_sf=FITOUT_RATES["white_sf_per_rack"])
    cur = fitout_scenario("Current", racks, float(i["current_kw"]), i.get("current_cooling") or AIR,
                          int(i["current_gpus"]), float(i["current_gpu_price"]), float(i["current_gpu_hw"]), i, cur_p)
    fut_cool_choice = i.get("cooling")
    fut = fitout_scenario("Future-ready", racks, p["kw"], fut_cool_choice, p["gpus"], _gpu_price(i, p),
                          p["it_per_rack"] / max(p["gpus"], 1), i, p)
    for s, pp in ((cur, cur_p), (fut, p)):
        dz = _design(pp, s["racks"], s["cooling"], i, 0.0, gsf_per_mw=s["gsf"] / max(s["it_mw"], 1e-9))
        s["design"] = dz
    new_service = fut["design"]["v"]["service_mva"] > cur["design"]["v"]["service_mva"] * 1.1
    inter = (float(i["interconnect"]) if i.get("interconnect") is not None
             else 80_000 * fut["design"]["v"]["service_mw"] if new_service else 0.0)
    cl = CL.fitout_lines(fut, p, i, FITOUT_RATES, REGIONS[i["region"]]["factor"], inter, i.get("include"))
    fut["cost_lines"] = cl
    fut["construction_cost"] = fut["capex"]
    fut["checked_total"] = cl["total"]
    fut_it = _it_total(i, cl, cl["rows"][CL.KEYS.index("gpu")]["amount"], cl["rows"][CL.KEYS.index("fabric")]["amount"])
    for s in (cur, fut):
        if s is fut:
            eco = _economics(i, s["it_mw"], s["design"], cl["non_it_total"], s["capex"], s["gpus"], s["gpu_price"], fut_it)
        else:
            eco = _economics(i, s["it_mw"], s["design"], s["capex"], s["capex"], s["gpus"], s["gpu_price"], s["gpu_hw"])
        s.update(eco)
    up = _retrofit(cur, fut, i)
    fut_paths = future_paths(i, p, fut["it_mw"], fut["cooling"], fut["design"], mode="fitout", fit=fut)
    sch, cx = _plan(i, p, fut["it_mw"], fut["racks"], fut["design"], gf=False,
                    needs_new_service=new_service, horizon_active=bool(fut_paths.get("active")))
    res = {"mode": "fitout", "inputs": i, "platform": p, "current": cur, "future": fut, "upgrade": up, "cost_lines": cl,
           "future_paths": fut_paths, "long_lead": LONG_LEAD, "schedule": sch, "cx": cx}
    res["warnings"] = _warnings(res)
    res["checks"] = benchmark_checks(res)
    res["recommendation"] = recommendation(res)
    return res


def _retrofit(cur, fut, i):
    R = FITOUT_RATES
    Y = min(R["retrofit_year"], int(i["years"]))
    rows, direct = [], 0.0
    for sysname, fcost in fut["systems"].items():
        ccost = cur["systems"].get(sysname, 0.0)
        reused = ccost * R["retrofit_reuse"].get(sysname, 0.0)
        new = max(fcost - reused, 0.0) * R["retrofit_premium"]
        direct += new
        rows.append((sysname, ccost, fcost, reused, new))
    demo = cur["direct"] * R["retrofit_demo_pct"]
    direct += demo
    soft = direct * R["soft_pct"]
    cont = (direct + soft) * R["contingency_pct"]
    retro = (direct + soft + cont) * (1 + float(i.get("escalation") or 0)) ** Y
    downtime = cur["revenue"] / 12 * R["retrofit_downtime_months"]
    H, r = int(i["years"]), OPEX["discount_rate"]
    fa = fut["cash_flows"]
    fb = [-(cur["capex"] + cur["it_total"])]
    for y in range(1, H + 1):
        if y < Y:
            cf = cur["cash_flows"][y]
        elif y == Y:
            cf = cur["cash_flows"][y] - downtime - retro - fut["it_total"]
        else:
            cf = fut["cash_flows"][min(y - Y, len(fut["cash_flows"]) - 1)]
        fb.append(cf)
    up = {"year": Y, "rows": rows, "demo": demo, "retrofit_capex": retro, "downtime_cost": downtime,
          "downtime_months": R["retrofit_downtime_months"], "day_one_capex": fut["capex"],
          "path_b_total": cur["capex"] + retro + downtime, "day_one_premium": fut["capex"] - cur["capex"],
          "penalty": cur["capex"] + retro + downtime - fut["capex"], "npv_a": _npv(r, fa), "npv_b": _npv(r, fb),
          "flows_a": fa, "flows_b": fb}
    up["recommended"] = ("Fit out future-ready now" if up["npv_a"] >= up["npv_b"]
                         else "Keep the current design, retrofit later")
    return up


# =============================================================================== checks
def _warnings(res):
    w = []
    i = res["inputs"]
    designs = ([("Design", res["design"])] if res["mode"] == "greenfield"
               else [("Current", res["current"]), ("Future-ready", res["future"])])
    for name, d in designs:
        kw = d["kw"]
        chosen = i.get("current_cooling") if name == "Current" else i.get("cooling")
        if d["cooling_auto"] and chosen and chosen != D2C:
            w.append(f"{name}: {kw:.0f} kW/rack is above 45 kW/rack, so direct-to-chip (D2C) liquid cooling was "
                     f"selected automatically ({chosen} cannot cool this density).")
        if kw > DS.MAX_KW[d["cooling"]]:
            w.append(f"{name}: {kw:.0f} kW/rack is above what {d['cooling']} can practically cool "
                     f"(about {DS.MAX_KW[d['cooling']]:.0f} kW/rack). Choose rear-door (Hybrid) or D2C.")
    p = res["design"]["platform"] if res["mode"] == "greenfield" else res["platform"]
    if p.get("status") == "announced":
        w.append(f"{p['label']}: announced roadmap product. Rack power, weight, price and rental rate are estimates; "
                 "confirm with the platform and system makers before committing budget.")
    if p.get("timing_note"):
        w.append(f"{p['label']}: {p['timing_note']}")
    if p.get("rate_note") and "ESTIMATE" in p["rate_note"] and not i.get("gpu_price"):
        w.append(f"{p['label']}: {p['rate_note']}")     # estimated rental rates only; sourced rates sit in Assumptions
    elif p.get("rate_note") and "pre-order" in p["rate_note"] and not i.get("gpu_price"):
        w.append(f"{p['label']}: rental rate ${p['gpu_hr']:.2f} per GPU-hour comes from two published pre-order prices "
                 "for 2027 capacity, one marked indicative. Enter your own rate if you have a quote.")
    if p.get("status") == "speculative":
        w.append(f"{p['kw']:,.0f} kW/rack is beyond announced products: the cost basis is speculative.")
    if p.get("status") == "estimated":
        w.append(f"{p['label']}: values are estimates (no public per-rack spec).")
    if res["mode"] == "greenfield":
        gw, gk, gb = region_wait(i["region"])
        mtp = float(i.get("months_to_power") or 0)
        if gk == "published" and mtp < gw:
            w.append(f"Months to utility power ({mtp:.0f}) is below the published grid-connection wait for this region "
                     f"({gw} months; {gb}). Use the utility's committed date.")
        elif gk == "estimate":
            w.append(f"Months to utility power for this region is a modelled estimate ({gw} months), not a utility date: {gb}.")
        elif gk == "none" and mtp == GRID_WAIT_PLACEHOLDER:
            w.append(f"Months to utility power: {gb}. Enter the utility's committed date.")
        sf = res["design"]["cost"].get("size_factor", 1.0)
        if sf > 1.0:
            w.append(f"Facility basis raised {sf - 1:.0%} for a project below {SCALE['large_mw']:.0f} MW "
                     f"({SCALE['source']})." + (" Below 5 MW no public figure was found; the 5-19.9 MW ratio is "
                                                "used." if res["design"]["it_mw"] < SCALE["medium_mw"] else ""))
        if i.get("months_to_power") is not None and float(i["months_to_power"]) < 18:
            w.append("Months to utility power below 18 is optimistic for new large loads; 2026 market reports show average "
                     "grid-connection waits above 4 years in primary markets. Use the utility's committed timing.")
        pa, pod = res["design"]["power_arch"], res["design"]["pods"]
        if pa["warning"]:
            w.append(pa["warning"])
        if pod["active"] and pod["status"] in ("Incomplete", "Fail"):
            w.append("Pods: " + pod["notes"][0])
        if res["design"]["design"]["v"]["service_mva"] > 300:
            w.append("Utility service above 300 MVA usually needs a dedicated transmission-level substation and "
                     "multi-year interconnection studies.")
    else:
        if res["future"]["it_mw"] > 60:
            w.append(f"The future-ready hall needs {res['future']['it_mw']:,.0f} MW of IT power: existing buildings "
                     "rarely have this much utility capacity. Confirm firm MW with the utility.")
        if i["current_kw"] >= res["future"]["kw"]:
            w.append("The GPU platform is not denser than the current racks; the upgrade comparison is trivial.")
    return w


# Documented sanity ranges (see docs/VERIFICATION.md). Used by tests and shown in the app.
RANGES = {
    "facility_per_mw_air": (9e6, 16e6, "Air-cooled (<=30 kW/rack) facility $/MW IT: 2026 market outlooks $11.3M/MW shell & core, "
                                       "$17.6M/MW all-in"),
    "fitout_per_mw": (7e6, 30e6, "Fit-out of an existing shell $/MW IT (no land, site or new shell): "
                                 "assumption, below the all-in new-build ranges above"),
    "facility_per_mw_hd": (14e6, 40e6, "High-density / liquid facility $/MW IT: $15-25M+/MW (AI fit-out up to $25M/MW; "
                                       "Kyber-class above)"),
    "pue": (1.10, 1.55, "PUE: 2025 industry survey average 1.54; sites of 20 MW or more 1.44; liquid-cooled about 1.1-1.25"),
    "power_cost": (0.05, 0.20, "Power $/kWh: US government data, industrial 2026 YTD about $0.09/kWh; Europe/Asia higher"),
    "transformer_weeks": (128, 210, "Large power transformer lead time: Oct 2026 waitlists about 162 weeks; Q2 2025 industry supply-chain study average "
                                    "128 weeks"),
    "wue": (0.0, 2.6, "WUE L/kWh: dry/closed loop about 0-0.5; evaporative towers about 1.8-2.4"),
}
# (low, high) $/GPU-hr across spot, reserved and on-demand. Re-read 2 Dec 2026 (was 30 Nov 2026):
# low = lowest public spot or reserved price on either tracker below; high = highest on-demand list price.
#   H100 SXM 1.18-11.06, H200 2.00-10.60, B200 3.15-14.24: amcompute.com GPU price pages (updated 1 Dec 2026; spot /
#   3-year lows) and the gpu.gl market brief dated 2 Dec 2026 (https://gpu.gl/market/; on-demand highs).
# GB200 NVL72 3.63-27.04: reported 3-year deal (HIVE -> Cohere, Jun 2026, https://computemarketprice.com/contracts/) to
#   Azure West US 3 on-demand list (https://gpueconomy.com/providers/azure/gb200, read 2 Dec 2026). The lowest LISTED
#   GB200 price is $6.04 (1-year, amcompute.com), so the app's $4.73 estimate sits between deal and list prices.
# GB300 4.62-18.00: lowest 3-year list (amcompute.com / computemarketprice.com) to highest on-demand (gpu.gl, 2 Dec 2026).
# The DEFAULT rates use one basis for every platform: platforms.RATE_BASIS.
GPU_MARKET = {
    "H100 HGX": (1.18, 11.06), "H200 HGX": (2.00, 10.60), "B200 HGX": (3.15, 14.24), "GB200 NVL72": (3.63, 27.04),
    "GB300 NVL72": (4.62, 18.00),
}
GPU_MARKET_DATE = "2 Dec 2026"
GPU_CONTRACT_RANGE = {"GB300 NVL72": (4.62, 7.15)}   # 3-year list range; tracker rows dated Oct 2026


def benchmark_checks(res):
    out = []
    i = res["inputs"]
    if res["mode"] == "greenfield":
        d = res["design"]
        fpm, kw, pue = d["facility_per_mw"], d["kw"], d["design"]["v"]["pue"]
        wue = d["design"]["v"]["wue"]
        price, pc, name = d["gpu_price"], d["power_cost"], d["platform"]["name"]
    else:
        f = res["future"]
        fpm, kw, pue = f["capex_per_mw"], f["kw"], f["design"]["v"]["pue"]
        wue = f["design"]["v"]["wue"]
        price, pc, name = f["gpu_price"], f["power_cost"], res["platform"]["name"]
    key = ("fitout_per_mw" if res["mode"] == "fitout" else
           "facility_per_mw_air" if kw <= 30 else "facility_per_mw_hd")
    for k, val in ((key, fpm), ("pue", pue), ("power_cost", pc), ("transformer_weeks", TRANSFORMER_WEEKS),
                   ("wue", wue)):
        lo, hi, src = RANGES[k]
        out.append({"check": k, "value": val, "low": lo, "high": hi, "ok": lo <= val <= hi, "source": src})
    if name in GPU_MARKET:
        lo, hi = GPU_MARKET[name]
        out.append({"check": "gpu_price", "value": price, "low": lo, "high": hi, "ok": lo <= price <= hi,
                    "source": f"{name} rental $/GPU-hr, public trackers read {GPU_MARKET_DATE} (lowest spot or reserved to "
                              f"highest on-demand); default = {PL.RATE_BASIS}"})
    return out


# 2026 data center development cost guide (commercial real-estate advisor), press release 3 Sep 2026 (investor-
# relations site) and guide page https://www.cushmanwakefield.com/en/united-states/insights/data-center-development-
# cost-guide: all-in greenfield average
# $17.6M/MW (US/Canada, most modern facilities, excluding chips/GPUs), up 21% per MW since Q4 2024. Cost mix (guide
# PDF, Aug 2026): tenant costs (OFCI 8% + IT/network 7%) = 15% of all-in. Range $8.9-23.3M/MW is reported only by
# secondary coverage (e.g. https://www.blackforgedatacenters.com/guides/data-center-construction-costs-and-site-
# drivers), not confirmed on the publisher's page.
CW = {"avg": 17.6e6, "range_low": 8.9e6, "range_high": 23.3e6, "tenant_share": 0.15, "date": "3 Sep 2026",
      "url": "https://www.cushmanwakefield.com/en/united-states/insights/data-center-development-cost-guide"}


def cw_reconciliation(res) -> list[dict] | None:
    """App all-in $/MW (ticked lines, IT excluded) vs the 2026 development cost guide average, with the main reasons they differ."""
    if res["mode"] != "greenfield":
        return None
    d = res["design"]
    app = d["cost_lines"]["non_it_total"] / d["it_mw"] if "non_it_total" in d["cost_lines"] else d["capex_per_mw"]
    ex_tenant = CW["avg"] * (1 - CW["tenant_share"])
    return [
        {"Item": "App all-in, ticked lines excluding GPU/IT", "$/MW": app, "Note": f"{d['platform']['label']}, "
         f"{d['kw']:,.0f} kW/rack, {res['inputs']['region']}, {res['inputs']['resilience']}"},
        {"Item": "2026 industry benchmark: all-in greenfield average (US/Canada, excl. chips/GPUs)", "$/MW": CW["avg"],
         # Source: Cushman & Wakefield, 2026 Data Center Development Cost Guide, 3 Sep 2026
         "Note": f"Public industry benchmark from a commercial real-estate advisor, {CW['date']}"},
        {"Item": "Difference (app vs benchmark average)", "$/MW": app - CW["avg"],
         "Note": f"{app / CW['avg'] - 1:+.0%}"},
        {"Item": "Benchmark average without tenant items (OFCI + IT/network, 15% of all-in)", "$/MW": ex_tenant,
         "Note": "Derived: 17.6 x 0.85. The app prices racks/CDUs in its own lines and AI network/GPUs separately"},
        {"Item": "Benchmark reported range, high end", "$/MW": CW["range_high"],
         "Note": "Range $8.9-23.3M/MW per secondary coverage; not confirmed on the original publisher's page"},
        {"Item": "Why they differ", "$/MW": None,
         "Note": "The benchmark is an average across workloads and densities; the app prices one liquid-cooled design at its "
                 "kW/rack, with the contingency, escalation and redundancy you selected. A large gap is a prompt to "
                 "review the basis, not proof of an error."},
    ]


def _money(x):
    return f"${x / 1e9:,.2f}B" if abs(x) >= 1e9 else f"${x / 1e6:,.1f}M"


def _hz(h):
    return h.replace(" years", "-year") if h and h[0].isdigit() else h


def target_phrase(f) -> str:
    """The future target in words. The horizon is the planning window; the target racks go in earlier, in year
    f['year'] after ready for IT (defaults 3, 5, 8), e.g. 10-year horizon -> 600 kW/rack installed in year 5."""
    return f"a {f['target_kw']:,.0f} kW/rack target installed in year {f['year']} after ready for IT"


def target_sentence(f) -> str:
    t = target_phrase(f)
    return t[0].upper() + t[1:]


def recommendation(res):
    if res["mode"] == "greenfield":
        d, f = res["design"], res["future"]
        if f["active"]:
            return {"headline": "Build as designed and reserve the future-ready provisions",
                    "detail": f"Planning for {target_phrase(f)} over the {_hz(f['horizon'])} horizon. The cost of "
                    "each path (build now, provisions, retrofit later) is under research: the target racks have no "
                    "published price."}
        return {"headline": "Build as designed", "detail": f["reason"]}
    f = res["future_paths"]
    det = (f"Fit out now vs keep {res['current']['kw']:.0f} kW racks and retrofit later: under research (fit-out unit "
           "rates have no published source yet).")
    if f["active"]:
        det += f" For the {_hz(f['horizon'])} horizon: {target_phrase(f)}."
    return {"headline": "Under research", "detail": det}


SENSITIVITY = [   # (driver, input key, low value fn, high value fn, low label, high label)
    ("GPU rental rate", "gpu_price", lambda v: v * 0.8, lambda v: v * 1.2, "-20%", "+20%"),
    ("Utilization", "utilization", lambda v: max(v - 0.10, 0.05), lambda v: min(v + 0.10, 1.0), "-10 pts", "+10 pts"),
    ("Construction cost (non-IT)", "capex_factor", lambda v: v * 1.2, lambda v: v * 0.8, "+20%", "-20%"),
    ("GPU and network hardware cost", "it_factor", lambda v: v * 1.2, lambda v: v * 0.8, "+20%", "-20%"),
    ("Power price", "power_cost", lambda v: v * 1.25, lambda v: v * 0.75, "+25%", "-25%"),
    ("GPU rental price change per year", "price_change", lambda v: v - 0.06, lambda v: v + 0.06, "-6 pts", "+6 pts"),
]


def sensitivity(res: dict) -> list[dict]:
    """Tornado data: NPV and payback when one driver moves to its worse and better value, all else fixed.
    Rows are sorted by NPV swing (largest first). Greenfield only."""
    i = res["inputs"]
    d = res["design"]
    base = {"gpu_price": d["gpu_price"], "utilization": float(i["utilization"]), "power_cost": d["power_cost"],
            "price_change": float(i.get("price_change") or 0), "capex_factor": float(i.get("capex_factor") or 1.0),
            "it_factor": float(i.get("it_factor") or 1.0)}
    rows = []
    for name, key, f_lo, f_hi, l_lo, l_hi in SENSITIVITY:
        out = {}
        for side, fn, lab in (("worse", f_lo, l_lo), ("better", f_hi, l_hi)):
            r = run_model({**i, key: fn(base[key])})["design"]
            out[side] = (r["npv"], r["payback"], lab)
        rows.append({"driver": name, "base_npv": d["npv"], "base_payback": d["payback"],
                     "worse_npv": out["worse"][0], "worse_payback": out["worse"][1], "worse_label": out["worse"][2],
                     "better_npv": out["better"][0], "better_payback": out["better"][1],
                     "better_label": out["better"][2], "swing": abs(out["better"][0] - out["worse"][0])})
    rows.sort(key=lambda x: -x["swing"])
    return rows


def validate(i: dict) -> None:
    """Reject inputs the model cannot price meaningfully (the app's widgets already enforce these ranges; this
    protects the engine API, exports and tests). One ValueError listing every problem in plain English.
    Merges the checks from PR #3 (sizing only for greenfield, plain messages) and the Dec 2026 full review."""
    def num(k, default=None):
        v = i.get(k, default)
        return None if v is None else float(v)
    errs = []
    if i.get("region") not in REGIONS:
        errs.append(f"unknown region {i.get('region')!r}")
    if i.get("resilience") not in RESILIENCE:
        errs.append(f"unknown resilience {i.get('resilience')!r}")
    if i.get("platform") not in PL.PLATFORMS and i.get("platform") != PL.CUSTOM:
        errs.append(f"unknown platform {i.get('platform')!r}")
    if i.get("platform") == PL.CUSTOM and not (1.0 <= (num("custom_kw") or 135.0) <= 2_000.0):
        errs.append("custom density must be 1-2,000 kW/rack")
    if is_greenfield(i):
        if str(i.get("size_by", "IT MW")).lower().startswith("rack"):
            if (num("racks") or 0) < 1:
                errs.append("number of racks must be at least 1")
        elif not (num("it_mw") or 0) > 0:
            errs.append("IT load must be above 0 MW")
    u = num("utilization")
    if u is None or not 0 < u <= 1:
        errs.append("utilization must be above 0% and at most 100%")
    if i.get("years") is not None and int(num("years")) < 1:
        errs.append("Analysis period must be at least 1 year")
    for k in ("contingency", "owner_pct", "escalation", "overhead_pct", "spare_utility_pct"):
        v = num(k)
        if v is not None and not 0 <= v <= 1:
            errs.append(f"{k} must be between 0 and 1 (a fraction, e.g. 0.15 for 15%; got {v:g})")
    for k in ("power_cost", "gpu_price", "land_per_acre", "interconnect", "months_to_power"):
        v = num(k)
        if v is not None and v < 0:
            errs.append(f"{k} cannot be negative")
    if errs:
        raise ValueError("Invalid inputs: " + "; ".join(errs) + ".")


def run_model(inp: dict | None = None) -> dict:
    i = merged(inp)
    validate(i)
    return run_greenfield(i) if is_greenfield(i) else run_fitout(i)


# =============================================================================== LLM payload
def key_design(dz):
    v = dz["v"]
    keys = ["it_kw", "fac_peak_kw", "pue", "service_mva", "main_tx", "unit_subs_it", "gens", "fuel_gal",
            "ups_modules", "battery_kwh", "rack_amps", "busway_rating", "cool_tons", "liquid_kw", "air_kw",
            "cdus", "tcs_lps", "fws_lps", "chw_lps", "reject_kw", "wue", "water_m3", "white_sf", "gross_sf",
            "rack_psf", "land_acres"]
    return {k: (round(v.get(k, 0)) if abs(v.get(k, 0)) >= 100 else round(v.get(k, 0), 2)) for k in keys}


def _pod_summary(pod: dict) -> dict:
    if not pod["active"]:
        return {"method": pod["method"]}
    return {"method": pod["method"], "pods": pod["count"], "pod_it_mw": round(pod["pod_mw"], 1),
            "prepared_site_month": round(pod["site_month"], 1), "delivery_to_first_token_days": pod["days"],
            "first_token_month": round(pod["first_token_month"], 1), "status": pod["status"],
            "pod_capex_usd": None if pod["capex"] is None else round(pod["capex"]), "notes": pod["notes"]}


def summary_for_llm(res: dict) -> dict:
    i = res["inputs"]
    base = {"project": i["project_name"], "project_type": i["project_type"], "location": i["region"],
            "resilience": RESILIENCE[i["resilience"]], "disclaimer": DISCLAIMER,
            "warnings": res["warnings"], "recommendation": res["recommendation"],
            "benchmark_checks": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in c.items()}
                                 for c in res["checks"]]}
    import report as _R          # lazy: report imports engine
    _dev = _R.in_development(res)
    base["in_development"] = {"items": [f"{a}: {b}" for a, b in _dev["items"]], "cost": _dev["cost"],
                              "returns": _dev["returns"],
                              "rule": "Do not state a figure for any item listed here; say it is in development."}
    S = res["cx"]["schedule"]
    base["schedule"] = {
        "notice_to_proceed_month": round(S["ntp"], 1), "build_months": round(S["build_months"], 1),
        "energization_start_month": round(S["energization"], 1), "commissioning_start_month": round(S["cx_start"], 1),
        "substantial_completion_month": round(S["sc"], 1), "critical_path": S["critical_path"],
        "months_waiting_for_power_or_equipment": round(S.get("wait_months", 0.0), 1),
        "extra_escalation_if_construction_back_scheduled_usd": round(S.get("escalation_if_back_scheduled", 0.0)),
        "ready_for_it": S["range_text"], "ready_for_it_months_low": round(S["sc_low"], 1),
        "ready_for_it_months_high": round(S["sc_high"], 1),
        "delivery_phases": S["phased"]["count"],
        "phase_it_mw": round(S["phased"]["phase_mw"], 1),
        "months_between_phases": S["phased"]["stagger"],
        "ready_for_it_by_phase": [{"phase": x["phase"], "cumulative_it_mw": round(x["cumulative_mw"], 1),
                                   "ready_for_it": x["text"]} for x in S["phased"]["phases"]],
        "full_campus_ready_for_it": S["phased"]["campus_range_text"],
        "order_by": [{"item": x["item"], "send_rfq_months_after_start": round(max(x["rfq"], 0.0), 1),
                      "place_po_months_after_start": round(max(x["po"], 0.0), 1),
                      "needed_months_after_start": round(x["need"], 1),
                      "order_months_before_needed": round(x["order_ahead"]), "flag": x["flag"]} for x in S["items"]]}
    base["risk_register"] = [{"category": r["category"], "mitigation": r["mitigation"], "owner": r["owner"],
                              "impact_months": f"{r['impact_low']}-{r['impact_high']}"}
                             for r in res["cx"]["risks"] if r["active"]]
    base["estimate_accuracy"] = CX.ESTIMATE_LABEL
    cl = res["design"]["cost_lines"] if res["mode"] == "greenfield" else res["cost_lines"]
    base["cost_lines"] = [{"line": r["label"], "usd": round(r["amount"]), "included": r["included"]} for r in cl["rows"]]
    base["total_capex_usd"] = round(cl["total"])
    base["total_capex_usd_per_mw_it"] = round(cl["per_mw"])
    base["total_if_every_line_ticked_usd"] = round(cl["total_all"])
    _dsx_dev = bool(_dev["cost"] and res["mode"] == "greenfield" and (res["design"].get("dsx") or {}).get("active"))
    if _dsx_dev:
        # DSX POD headline cost is in development (no public POD price): the narrative gets no cost figures,
        # matching the first screen and the PDF
        dv = "In development (no verified figure)"
        base["cost_lines"] = [{"line": r["label"], "included": r["included"]} for r in cl["rows"]]
        base["total_capex_usd"] = base["total_capex_usd_per_mw_it"] = base["total_if_every_line_ticked_usd"] = dv
    base["how_to_avoid_delays"] = G.HOW_TO_AVOID
    base["legal"] = G.LEGAL
    base["commissioning"] = {"levels": [c["level"] + " " + c["name"] for c in CX.CX_LEVELS], "hard_stop": CX.HARD_STOP,
                             "load_banks": res["cx"]["load_banks"]["notes"][:2]}
    fut = res["future"] if res["mode"] == "greenfield" else res["future_paths"]
    fp = None
    if fut.get("active"):
        fp = {"horizon": fut["horizon"], "target_kw_per_rack": fut["target_kw"], "target_year": fut["year"],
              "target_in_words": target_phrase(fut),
              "paths_cost": "Under research: no published price for the target racks, so no path cost or best path",
              "provisions": fut["provisions"]}
    if res["mode"] == "greenfield":
        d = res["design"]
        return {**base, "single_build": "Greenfield is ONE new build: there is no current-vs-future comparison.",
                "platform": d["platform"]["label"], "kw_per_rack": d["kw"], "racks": d["racks"],
                "it_mw": round(d["it_mw"], 2), "cooling": d["cooling"],
                "cooling_rule": D2C_NOTE if d["cooling_auto"] else "user choice (<= 45 kW/rack)",
                "design_calculations": ({**key_design(d["design"]), "ups_modules": "none for the GPU racks (NVIDIA DSX "
                                         "design; 800 VDC conversion in its place)", "battery_kwh": "not used"}
                                        if DX.no_rack_ups(i) else key_design(d["design"])),
                "facility_usd_per_mw_it": ("In development (no verified figure)" if _dsx_dev
                                           else round(d["facility_per_mw"])),
                "it_hardware_usd": round(d["it_total"]),
                "opex_usd_per_year": round(d["opex"]), "revenue_year1_usd": round(d["revenue"]),
                "gpu_price_per_hr": d["gpu_price"],
                "three_year_contract": ({"scenario": CONTRACT_SCENARIO,
                                         "share_of_full_cost_earned_back": round(d["contract"]["recovered_3yr"], 3),
                                         "net_per_year_usd": round(d["contract"]["net"]),
                                         "rate_needed_for_3_years": round(d["contract"]["rate_3yr"], 2)}
                                        if d.get("contract") and d["contract"].get("rate_3yr") else "In development"),
                "payback_and_npv": "Under research: depend on unpublished future prices, refresh cost and discount rate",
                "schedule_months": {k: round(v, 1) for k, v in d["schedule"]["drivers"].items()},
                "critical_path": d["schedule"]["critical_path"], "future_ready": fp,
                "power_architecture": {"choice": d["power_arch"]["arch"],
                                       "rack_amps_ac": round(d["power_arch"]["ac_amps"]),
                                       "rack_amps_800vdc": round(d["power_arch"]["dc_amps"]),
                                       "notes": d["power_arch"]["notes"]},
                "delivery_method": _pod_summary(d["pods"]),
                "core_and_shell_check": [{k: r[k] for k in ("Item", "Tag", "Result")} for r in d["core_shell"]]}
    cur, f, up = res["current"], res["future"], res["upgrade"]

    def s(x):
        return {"racks": x["racks"], "kw_per_rack": x["kw"], "cooling": x["cooling"], "it_mw": round(x["it_mw"], 2),
                "construction_cost_like_for_like_usd": round(x["capex"]), "construction_per_mw_usd": round(x["capex_per_mw"]),
                "opex_usd": round(x["opex"]), "revenue_usd": round(x["revenue"]),
                "payback_years": None if x["payback"] is None else round(x["payback"], 1),
                "design_calculations": key_design(x["design"])}
    return {**base, "platform": res["platform"]["label"], "current": s(cur), "future_ready": s(f),
            "retrofit_comparison": {"retrofit_year": up["year"], "retrofit_capex_usd": round(up["retrofit_capex"]),
                                    "downtime_cost_usd": round(up["downtime_cost"]),
                                    "penalty_vs_day_one_usd": round(up["penalty"]),
                                    "npv_day_one_usd": round(up["npv_a"]), "npv_retrofit_usd": round(up["npv_b"]),
                                    "engine_recommendation": up["recommended"]},
            "future_proof_horizon": fp}


if __name__ == "__main__":
    import json
    print(json.dumps(summary_for_llm(run_model()), indent=1, default=str)[:4000])


# Payback drivers: each moves by a stated range around the case as entered (greenfield).
# Published ranges only (read 2 Dec 2026). Rental: lowest and highest published 3-year price for the platform.
RATE_3YR_RANGE = {"Vera Rubin NVL72": (7.25, 7.45),        # Runware, STN (indicative)
                  "GB300 NVL72": (4.62, 5.95)}             # AM Compute GB300 page, three providers
POWER_BAND = {"US - Northern Virginia": (0.07, 0.10), "US - Phoenix": (0.06, 0.07),
              "US - Dallas / Texas": (0.07, 0.085)}        # CBRE North America Data Center Trends H1 2026
FACILITY_LOW_FACTOR = 12 / 15                               # operators' observed $12-15B per GW (Bernstein, Jun 2026)


def contract_drivers(res: dict) -> list[dict]:
    """Share of the full cost earned back in a 3-year contract when one input moves across a PUBLISHED range;
    rows without a published range are left out. Sorted by swing."""
    if res["mode"] != "greenfield":
        return []
    i, d = res["inputs"], res["design"]
    c = d.get("contract") or {}
    base = c.get("recovered_3yr")
    if base is None:
        return []
    plat = d["platform"].get("name") or i.get("platform")

    def rec(**kw):
        return (run_model({**i, **kw})["design"].get("contract") or {}).get("recovered_3yr")
    rows = []
    rr = RATE_3YR_RANGE.get(plat)
    if rr and not i.get("gpu_price"):
        rows.append(("Rental price per GPU-hour", f"${rr[0]:.2f}", f"${rr[1]:.2f}", rec(gpu_price=rr[0]),
                     rec(gpu_price=rr[1]), "lowest and highest published 3-year price"))
    pb = POWER_BAND.get(i["region"])
    if pb and not i.get("power_cost"):
        rows.append(("Power price", f"${pb[1]:.3f}/kWh", f"${pb[0]:.3f}/kWh", rec(power_cost=pb[1]),
                     rec(power_cost=pb[0]), "published band for this market"))
    rows.append(("Facility cost", "as estimated", f"{FACILITY_LOW_FACTOR:.0%} of it", base,
                 rec(capex_factor=FACILITY_LOW_FACTOR * float(i.get("capex_factor") or 1.0)),
                 "low end of the cost operators report for new top-tier sites"))
    out = [{"driver": n, "worse_label": wl, "better_label": bl, "worse": w, "better": b_, "base": base, "range": why,
            "swing": abs((b_ or 0) - (w or 0))} for n, wl, bl, w, b_, why in rows]
    return sorted(out, key=lambda r: -r["swing"])
