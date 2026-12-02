"""Location climate for heat rejection (Round 7).

Design weather: ASHRAE Handbook of Fundamentals 2021 climatic design conditions (read from ashrae-meteo.info,
version 2021, SI, 2 Dec 2026) for the nearest major station to each region (WMO id kept with each record).

Method (liquid-cooled, D2C designs; air-cooled and hybrid halls keep chillers and towers):
* Rack coolant supply limit 45 C (NVIDIA warm-water liquid cooling, same figure as the DSX check).
* Total approach 9 K = 4 K across the CDU (CDU maker's datasheet) + 5 K across the dry cooler (assumption, at the low
  end of the 5-8 K typical range). So dry coolers alone work while ambient dry-bulb <= 36 C.
* Adiabatic pre-cooling lowers the air entering the coil to DB - eta x (DB - WB); eta = 0.70 (assumption inside the
  60-75% realistic range for wetted pads; one maker's test measured 74% at 600 fpm). WB = ASHRAE mean coincident
  wet-bulb at the 0.4% dry-bulb (the coincident value for the extreme dry-bulb is not published).
* If pre-cooled air still exceeds the limit: trim chillers (COP from the design defaults) on those hours.
* Hours above a temperature: each month's hourly dry-bulb is modelled as the ASHRAE monthly mean daily temperature
  (normal, monthly standard deviation) plus a daily cosine swing of the ASHRAE monthly mean daily range. This
  is an estimate; checked against the ASHRAE 0.4/1/2% points (35/88/175 h) it lands within about a factor of 2.
  Use hourly weather files for a real design.
* Adiabatic water: to cool air by d K takes cp x d / h_fg kg of water per kg of air; a 1,000 kW dry cooler moves
  300,000 m3/h of air with a 10 K rise (maker's datasheet), so about 3,600 / (10 x 2,430) = 0.148 L per kWh rejected
  per K of pre-cooling. Pad bleed-off is not included.
"""
from __future__ import annotations

import math

SUPPLY_C = 45.0
CDU_APPROACH_K = 4.0
COOLER_APPROACH_K = 5.0
TOTAL_APPROACH_K = CDU_APPROACH_K + COOLER_APPROACH_K
ETA_ADIABATIC = 0.70
AIR_DT_K = 10.0
H_FG = 2430.0
CP_AIR = 1.006
L_PER_KWH_PER_K = 3600 / (AIR_DT_K * H_FG)   # water per kWh of heat rejected per K of pre-cooling (~0.148)
BASIS_EXTREME = "n=20-year extreme dry-bulb"
BASIS_04 = "0.4% annual dry-bulb"
BASES = [BASIS_EXTREME, BASIS_04]
DEFAULT_BASIS = BASIS_EXTREME
MODE_DRY = "Dry coolers"
MODE_ADIABATIC = "Adiabatic dry coolers"
MODE_TRIM = "Dry coolers + trim chillers"
_DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
ASHRAE = {
    'US - Northern Virginia': {'station': 'Washington Dulles, Va, USA', 'wmo': '724030', 'db04': 34.0, 'mcwb04': 23.6, 'db1': 32.6, 'db2': 31.3, 'db_n20': 39.7, 'wb_ext': 28.9, 'dbavg': [1.0, 2.5, 6.9, 13.0, 17.8, 22.6, 25.0, 24.3, 20.5, 13.9, 7.8, 3.4], 'dbstd': [5.85, 5.38, 5.38, 4.86, 4.33, 3.28, 2.67, 2.73, 3.72, 4.55, 4.74, 4.92], 'mdbr': [9.0, 10.0, 11.2, 12.4, 11.5, 10.9, 10.8, 10.9, 11.0, 11.6, 10.9, 9.2]},
    'US - Dallas / Texas': {'station': 'Dallas Fort Worth, Tx, USA', 'wmo': '722590', 'db04': 38.6, 'mcwb04': 23.4, 'db1': 37.3, 'db2': 36.1, 'db_n20': 43.6, 'wb_ext': 28.3, 'dbavg': [8.4, 10.6, 14.8, 19.0, 23.7, 28.0, 30.1, 30.2, 26.3, 20.3, 14.2, 9.2], 'dbstd': [5.61, 5.95, 5.32, 4.1, 3.57, 2.44, 2.19, 2.52, 3.52, 4.51, 5.16, 5.3], 'mdbr': [11.0, 11.0, 11.0, 11.0, 10.1, 10.1, 10.5, 10.6, 10.5, 11.1, 10.7, 10.4]},
    'US - Phoenix': {'station': 'Phoenix Sky Harbor, Az, USA', 'wmo': '722780', 'db04': 43.6, 'mcwb04': 20.7, 'db1': 42.5, 'db2': 41.5, 'db_n20': 48.5, 'wb_ext': 27.5, 'dbavg': [13.8, 15.4, 19.1, 22.6, 27.5, 33.0, 35.1, 34.5, 31.6, 24.9, 18.4, 13.3], 'dbstd': [3.02, 3.32, 3.67, 3.86, 3.64, 2.99, 2.45, 2.43, 2.81, 3.76, 3.71, 2.99], 'mdbr': [11.5, 11.5, 12.6, 12.9, 13.1, 13.5, 11.4, 11.1, 11.6, 12.4, 12.0, 11.0]},
    'US - New York / New Jersey': {'station': 'Newark Intl, Nj, USA', 'wmo': '725020', 'db04': 34.5, 'mcwb04': 23.5, 'db1': 32.8, 'db2': 31.3, 'db_n20': 40.7, 'wb_ext': 30.7, 'dbavg': [0.4, 1.8, 6.0, 12.1, 17.4, 22.6, 25.6, 24.7, 20.9, 14.4, 8.4, 3.5], 'dbstd': [5.59, 5.14, 4.99, 4.58, 4.17, 3.67, 2.95, 2.78, 3.51, 4.22, 4.54, 4.85], 'mdbr': [7.3, 8.0, 8.6, 9.5, 9.5, 9.1, 8.9, 8.5, 8.6, 8.6, 8.0, 6.9]},
    'Ireland - Dublin': {'station': 'Dublin Ap, Ireland', 'wmo': '039690', 'db04': 22.1, 'mcwb04': 17.0, 'db1': 20.6, 'db2': 19.4, 'db_n20': 27.2, 'wb_ext': 21.1, 'dbavg': [5.3, 5.4, 6.4, 8.1, 10.6, 13.3, 15.2, 15.0, 13.1, 10.5, 7.4, 5.7], 'dbstd': [2.88, 2.77, 2.73, 2.56, 2.42, 2.24, 2.05, 2.0, 2.23, 2.65, 2.93, 3.25], 'mdbr': [5.1, 5.8, 6.7, 7.4, 7.7, 7.9, 7.6, 7.3, 7.1, 6.2, 5.4, 5.2]},
    'Nordics - Stockholm / Oslo': {'station': 'Stockholm Arlanda, Sweden', 'wmo': '024600', 'db04': 27.4, 'mcwb04': 17.9, 'db1': 25.6, 'db2': 23.9, 'db_n20': 33.3, 'wb_ext': 23.3, 'dbavg': [-2.6, -2.6, 0.4, 5.4, 10.4, 14.7, 17.8, 16.6, 12.1, 6.8, 2.3, -0.9], 'dbstd': [5.0, 4.96, 4.17, 3.62, 3.79, 3.01, 2.91, 2.89, 3.21, 3.59, 3.92, 4.98], 'mdbr': [4.8, 5.8, 7.3, 9.6, 10.5, 9.7, 9.8, 9.4, 8.3, 6.3, 4.5, 4.5]},
    'Singapore': {'station': 'Singapore Changi Intl, Singapore', 'wmo': '486980', 'db04': 33.2, 'mcwb04': 26.3, 'db1': 33.0, 'db2': 32.2, 'db_n20': 35.7, 'wb_ext': 29.1, 'dbavg': [27.5, 28.0, 28.5, 28.8, 29.1, 28.8, 28.5, 28.4, 28.4, 28.4, 28.0, 27.5], 'dbstd': [1.11, 1.07, 1.15, 1.03, 1.11, 1.21, 1.19, 1.18, 1.09, 1.03, 0.94, 1.04], 'mdbr': [5.5, 6.2, 6.5, 6.3, 5.8, 5.4, 5.2, 5.3, 5.6, 6.1, 6.0, 5.6]},
    'India - Mumbai': {'station': 'Mumbai Shivaji Intl, India', 'wmo': '430030', 'db04': 36.0, 'mcwb04': 22.7, 'db1': 35.0, 'db2': 34.1, 'db_n20': 41.7, 'wb_ext': 30.8, 'dbavg': [25.2, 26.1, 28.2, 29.4, 30.4, 29.4, 28.0, 27.9, 28.1, 29.5, 28.6, 26.5], 'dbstd': [2.09, 2.35, 1.94, 1.41, 0.99, 1.68, 1.2, 1.04, 1.13, 1.51, 1.59, 1.91], 'mdbr': [10.7, 10.3, 9.1, 7.0, 5.0, 4.5, 3.8, 3.7, 4.8, 7.7, 9.8, 10.6]},
}

def _phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _pdf(x: float) -> float:
    return math.exp(-x * x / 2) / math.sqrt(2 * math.pi)


def station(region: str) -> dict | None:
    return ASHRAE.get(region)


def hours_above(region: str, limit: float) -> tuple:
    """(hours per year above `limit`, degree-hours above it) from the monthly statistics (estimate)."""
    s = ASHRAE.get(region)
    if not s:
        return 0.0, 0.0
    hrs = dh = 0.0
    for mu, sd, rng, n in zip(s["dbavg"], s["dbstd"], s["mdbr"], _DAYS):
        sd = max(sd, 1e-6)
        for k in range(24):
            z = (limit - (mu + rng / 2 * math.cos(2 * math.pi * (k - 15) / 24))) / sd
            p = 1 - _phi(z)
            hrs += p * n
            dh += sd * (_pdf(z) - z * p) * n       # E[(T - L)+] for a normal T
    return hrs, dh


def design_db(region: str, basis: str = DEFAULT_BASIS) -> float | None:
    s = ASHRAE.get(region)
    if not s:
        return None
    return s["db04"] if basis == BASIS_04 else s["db_n20"]


def heat_rejection(region: str, basis: str = DEFAULT_BASIS, approach_k: float | None = None,
                   eta: float = ETA_ADIABATIC, reject_ratio: float = 1.0, cop: float = 6.0,
                   design_db_c: float | None = None) -> dict:
    """Choose the heat-rejection mode for a 45 C supply and estimate its yearly water and chiller energy.
    reject_ratio = heat rejected per kW IT (from the design)."""
    s = ASHRAE.get(region)
    ap = TOTAL_APPROACH_K if approach_k is None else float(approach_k)
    lim = SUPPLY_C - ap
    db = design_db_c if design_db_c is not None else design_db(region, basis)
    if db is None or not s:
        return {"known": False, "limit_c": lim, "approach_k": ap, "mode": MODE_DRY, "wue": None, "cool_add": 0.0,
                "note": "no climate record for this region: enter design dry-bulb"}
    wb = s["mcwb04"]
    pre = db - eta * (db - wb)
    mode = MODE_DRY if db <= lim else (MODE_ADIABATIC if pre <= lim else MODE_TRIM)
    h_dry, dh_dry = hours_above(region, lim)
    # air hotter than this still exceeds the limit after pre-cooling (WB held at the coincident value)
    t_chill = (lim - eta * wb) / (1 - eta) if eta < 1 else float("inf")
    h_ch, dh_ch = hours_above(region, t_chill)
    # pre-cooling needed, K x h: all excess above the limit, less the part pre-cooling cannot reach
    dh_pre = max(dh_dry - dh_ch, 0.0)
    wue = reject_ratio * L_PER_KWH_PER_K * dh_pre / 8760          # L per kWh IT (at full load, utilisation cancels)
    # trim chiller: lift the remaining excess; energy share = hours x reject / COP (upper bound: full load)
    cool_add = (h_ch / 8760) * reject_ratio / max(cop, 1e-9)
    return {"known": True, "station": s["station"], "wmo": s["wmo"], "basis": basis, "design_db_c": db,
            "mcwb_c": wb, "precooled_c": pre, "limit_c": lim, "approach_k": ap, "eta": eta, "mode": mode,
            "hours_above_dry": h_dry, "degree_hours_above_dry": dh_dry, "hours_trim": h_ch,
            "chiller_above_c": t_chill, "wue": wue, "cool_add": cool_add,
            "db04": s["db04"], "db_n20": s["db_n20"]}
