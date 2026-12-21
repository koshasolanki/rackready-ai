"""
RackReady AI - emerging 2027 data center technologies (verified public pricing & notes)
and 2027 energy and grid reality context.

User-facing strings name no outside company, publisher, or utility except NVIDIA.
All exact source citations, publication dates, and URLs are kept in docs/VERIFICATION.md,
sources_named.py, and code comments below.

Primary public power-generation cost source:
  U.S. Energy Information Administration (EIA), "Assumptions to the Annual Energy Outlook 2026:
  Electricity Market Module", Table 3 (April 2026, 2025$/kW overnight capital cost, before regional
  multipliers, financing, or investment tax credits).
  URL: https://www.eia.gov/outlooks/aeo/assumptions/pdf/EMM_Assumptions.pdf
  Note: AEO2026 Table 3 already includes ~+40% simple-cycle and ~+20% combined-cycle upward
  adjustments based on the Brattle Group / Sargent & Lundy PJM CONE supply-shortage study.
"""
from __future__ import annotations

import pandas as pd

POWER_STRESS_ADDER = 0.015  # +$0.015/kWh (+1.5 cents/kWh) optional 2027 capacity & tariff stress test

NEW_TECH_NOTE = (
    "Planning reference only: indicative site ballparks are scaled to your IT load and are NOT added to the "
    "project total (no double-counting). On-site power generation for a full campus must also cover cooling and "
    "electrical losses (multiply by power usage effectiveness) plus backup redundancy. Capital costs for "
    "power-generation and storage technologies are US government 2025 overnight estimates before regional "
    "multipliers, financing, or tax credits; items without a verified commercial price stay labelled "
    "In development or Under research."
)

# Each row: dict with user-facing fields only (no non-NVIDIA company names or external URLs).
# usd_per_kw is None when no verified public commercial $/kW benchmark exists.
NEW_TECH: list[dict] = [
    {
        "technology": "Solid-oxide fuel cells (with 800-volt DC option)",
        "category": "On-site power",
        "status": "Commercial (2027 bridge)",
        "published_price": "$8,287/kW overnight ($8.29M/MW); fixed O&M $37.77/kW-yr",
        "usd_per_kw": 8287.0,
        "lead_time": "Months to ~1 year modular behind-the-meter (3 years central-station baseline)",
        "notes": (
            "Fastest 2027 bring-your-own-power bridge when utility substations take 3-5 years. "
            "Runs continuously on natural gas or biogas without combustion turbines. An 800-volt DC-native "
            "option can skip alternating-current conversion stages. Commercial turnkey pricing after tax "
            "credits or power-purchase agreements varies by project."
        ),
    },
    {
        "technology": "Heavy-frame natural gas turbines (bring-your-own-power)",
        "category": "On-site power",
        "status": "Backlogged (2029-2031)",
        "published_price": "$1,086/kW combined-cycle; $1,158/kW simple-cycle overnight",
        "usd_per_kw": 1086.0,
        "lead_time": "4-5+ years from order (2029-2031 delivery slots; 2-3 years site build once delivered)",
        "notes": (
            "Lowest overnight capital cost per megawatt for large continuous campus power, and the 2026 "
            "government benchmark already reflects +20% combined-cycle and +40% simple-cycle supply-tightness "
            "increases. Heavy-frame factory slots are sold out into 2029-2031, and turnkey construction quotes "
            "in tight queues can run higher. Requires natural gas pipeline capacity and air permits."
        ),
    },
    {
        "technology": "Aeroderivative gas turbines (faster bridge power)",
        "category": "On-site power",
        "status": "Commercial (2027 bridge)",
        "published_price": "$2,275/kW overnight ($2.28M/MW); fixed O&M $9.99/kW-yr",
        "usd_per_kw": 2275.0,
        "lead_time": "~18-24 months",
        "notes": (
            "Shorter delivery window and faster start-up than heavy-frame turbines, making them a realistic "
            "2027-2028 bridge option. Costs roughly double per kilowatt and burns more fuel per megawatt-hour "
            "than a combined-cycle plant."
        ),
    },
    {
        "technology": "Utility-scale battery energy storage (4-hour lithium-ion)",
        "category": "Grid support & storage",
        "status": "Commercial",
        "published_price": "$1,521/kW overnight ($380/kWh for 4-hour duration); fixed O&M $41.84/kW-yr",
        "usd_per_kw": 1521.0,
        "lead_time": "~12 months",
        "notes": (
            "Used for peak shaving, utility voltage ride-through compliance, and smoothing on-site fuel cells "
            "or turbines. Not multi-day baseload power: a 4-hour system covers short grid disturbances and peak "
            "windows, not multi-day outages."
        ),
    },
    {
        "technology": "Small modular nuclear reactors",
        "category": "Long-term baseload",
        "status": "Under research (2030s)",
        "published_price": "$9,831/kW overnight ($9.83M/MW, first-of-a-kind estimate)",
        "usd_per_kw": 9831.0,
        "lead_time": "6-year build; earliest commercial availability ~2031+",
        "notes": (
            "Carbon-free continuous baseload power for 2030s campus expansions, not available for 2027 "
            "greenfield builds. Includes a 10% first-of-a-kind optimism factor; licensing, supply-chain and "
            "construction costs remain uncertain."
        ),
    },
    {
        "technology": "800-volt DC power architecture & solid-state transformers",
        "category": "Power distribution",
        "status": "In development",
        "published_price": "In development",
        "usd_per_kw": None,
        "lead_time": "Power center targeted Q2 2027; full electrical code coverage expected 2029",
        "notes": (
            "Cuts copper and conversion losses for 600 kW+ racks. A medium-voltage power-electronics "
            "certification program opened in September 2026, but listed gear is still emerging and published "
            "conversion cost figures disagree, so net pricing stays in development."
        ),
    },
    {
        "technology": "Two-phase liquid & immersion cooling",
        "category": "Cooling",
        "status": "Under research",
        "published_price": "Under research",
        "usd_per_kw": None,
        "lead_time": "Vendor-specific (project-by-project)",
        "notes": (
            "Matters above ~250-600 kW per rack where single-phase direct-to-chip water loops approach thermal "
            "or flow limits. No consistent public cost per megawatt benchmark exists across immersion tanks and "
            "two-phase cold plates; also affects server warranties, dielectric fluids and service workflows."
        ),
    },
    {
        "technology": "NVIDIA DSX POD (factory-built modular block)",
        "category": "Modular delivery",
        "status": "In development",
        "published_price": "In development",
        "usd_per_kw": None,
        "lead_time": "Early 2027 target; 14-day site install once power and concrete slab are ready",
        "notes": (
            "Factory-built 7-rack modular block for Vera Rubin NVL72 (per NVIDIA Dec 2026). NVIDIA has not "
            "published a POD price or total weight, so DSX POD totals stay labelled as working planning "
            "assumptions until a vendor quote is entered."
        ),
    },
    {
        "technology": "NVIDIA Kyber NVL144 (600 kW rack)",
        "category": "Future GPU rack",
        "status": "Under research",
        "published_price": "Under research",
        "usd_per_kw": None,
        "lead_time": "Second half of 2027 on NVIDIA roadmap (secondary reports cite 2028)",
        "notes": (
            "600 kW per rack (per NVIDIA announcement) requires 800-volt DC distribution, high-capacity liquid "
            "cooling and structural slab-load verification. Rack price and weight are not published."
        ),
    },
]

ENERGY_2027_TITLE = "2027 energy and grid reality"
ENERGY_2027_SUMMARY = (
    "Power supply and utility contracts are the sharpest 2027 risk outside construction cost. "
    "These grid charges and contract rules are not added to your baseline automatically; use the optional "
    "+1.5 cents per kilowatt-hour stress test in the sidebar to test their effect on annual energy spend "
    "and 3-year contract recovery."
)
ENERGY_2027_BULLETS = [
    (
        "Capacity-auction price spikes: constrained East Coast grid capacity auctions hit the federal price cap "
        "three years running ($325-$333 per MW-day for 2027-2029, with a 6,831 MW reliability shortfall in the "
        "latest auction). For a 100 MW IT campus, that adds roughly $15M+ a year (about 1.4 cents per kWh) in "
        "capacity charges alone."
    ),
    (
        "2027 large-load utility tariffs: new utility contracts starting January 2027 lock in 14-year terms, "
        "85% minimum monthly billing demand floors, and upfront cash collateral during multi-year ramp-up, "
        "alongside rising US industrial electricity forecasts (~9.16 cents per kWh for 2027)."
    ),
    (
        "Curtailment and grid reliability: Texas resumed large-load interconnection processing under stricter "
        "curtailment and voltage ride-through rules; Dublin grid connections remain effectively paused until "
        "2028; and North American reliability assessments warn of elevated winter shortfall risk."
    ),
    (
        "Bring-your-own-power lead times: heavy-frame natural gas turbines are backlogged into 2029-2031, "
        "pushing 2027 bridge builds toward solid-oxide fuel cells (months to ~1 year) or aeroderivative "
        "turbines (~18-24 months) paired with 4-hour battery storage, while small modular nuclear reactors "
        "remain a 2030s play."
    ),
]


def new_tech_table(it_mw: float = 100.0) -> pd.DataFrame:
    """Return the New technologies: pricing and notes table with an indicative site ballpark column.

    The ballpark column is strictly informational and NEVER added to the project total.
    """
    mw = max(float(it_mw), 0.0)
    col_ballpark = f"Ballpark at {mw:,.0f} MW (not in total)"
    rows = []
    for item in NEW_TECH:
        rate = item["usd_per_kw"]
        if rate is not None:
            est_m = rate * mw * 1000.0 / 1e6
            ballpark = f"${est_m:,.0f}M (planning ballpark, not added)"
        else:
            ballpark = item["status"]
        rows.append({
            "Technology": item["technology"],
            "Category": item["category"],
            "Status": item["status"],
            "Published price": item["published_price"],
            col_ballpark: ballpark,
            "Lead time": item["lead_time"],
            "Notes": item["notes"],
        })
    return pd.DataFrame(rows)
