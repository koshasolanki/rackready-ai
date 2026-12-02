"""
RackReady AI - named public sources with dates (feature-flagged).

Standing product rule: the app names no companies or people, except verified suppliers in the procurement
section. A review recommended naming the benchmark publishers with dates in the Assumptions & sources tab.
These two conflict, so the named list is kept here behind SHOW_NAMED_SOURCES and is OFF by default.
Turning it on shows the list only in the Assumptions & sources tab (never in the narrative, PDFs or exports).
"""
from __future__ import annotations

SHOW_NAMED_SOURCES = False   # owner decision pending: True shows the list in the Assumptions & sources tab

# (publisher, title, date, what the app uses it for, link)
NAMED_SOURCES = [
    ("Cushman & Wakefield", "2026 Data Center Development Cost Guide", "Sep 3, 2026",
     "All-in greenfield cost about $17.6M/MW excluding IT; land about $584k/MW",
     "https://www.cushmanwakefield.com/en/united-states/insights/data-center-development-cost-guide"),
    ("JLL", "2026 Global Data Center Outlook", "Jan 5, 2026",
     "Shell and core about $11.3M/MW (air-cooled); grid waits in primary markets",
     "https://www.jll.com/en-us/insights/market-outlook/data-center-outlook"),
    ("Turner & Townsend", "Data Centre Construction Cost Index 2026", "Oct 26, 2026",
     "North America cost per watt +13% in 2026 (global 6%); US AI-ready premium about 10%",
     "https://reports.turnerandtownsend.com/data-centre-construction-cost-index-2026/ai-data-centres"),
    ("Wood Mackenzie", "Mind the gap: T&D supply chain", "Oct 15, 2025",
     "Large power transformers average about 128 weeks (Q2 2025)",
     "https://www.woodmac.com/news/opinion/mind-the-gap-tackling-supply-chain-challenges-in-the-electric-td-sector/"),
    ("Wood Mackenzie", "Speed to power: US data centre challenges", "Oct 30, 2026",
     "Transformer waitlists about 162 weeks (the planning midpoint)",
     "https://www.woodmac.com/blogs/the-edge/speed-to-power-solutions-us-data-centres-challenges/"),
    ("Compute Market Price", "GPU contract prices", "rows dated Oct 2026 (re-read Dec 1, 2026)",
     "GB300 3-year contracts about $4.62-7.15 per GPU-hour; GB200 large-cloud 3-year $11.90; GB200 3-year deal $3.63",
     "https://computemarketprice.com/contracts/"),
    ("gpu.gl", "GPU cloud market brief", "Dec 2, 2026",
     "GPU rental ranges (H100, H200, B200, GB300): on-demand highs and spot lows",
     "https://gpu.gl/market/"),
    ("AM Compute", "GPU cloud price pages (H100, H200, B200, GB200, GB300)", "updated Dec 1, 2026 (re-read Dec 2, 2026)",
     "Default rental rates for every platform: median 3-year reserved price across providers (H100 $2.24, H200 $2.37, "
     "B200 $3.98, GB300 $5.10); GB200 has only a 1-year price ($6.04)",
     "https://www.amcompute.com/gpu-cloud-prices/"),
    ("AACE International", "PGD 02 Guide to Quantitative Risk Analysis; RP 119R-21 (Rev. Nov 28, 2022)", "read Dec 2, 2026",
     "Default contingency 15%: simple example percentages 20/15/10% for Class 5/4/3; a +50/-30% range goes with about 25%",
     "https://library.aacei.org/pgd02/pgd02.shtml"),
    ("Wood Mackenzie", "Speed to power: US data centre challenges", "Oct 30, 2026",
     "Virginia grid wait 54 months at best (Ohio 84); gas turbine waitlist 278 weeks; circuit breakers 137 weeks",
     "https://www.woodmac.com/blogs/the-edge/speed-to-power-solutions-us-data-centres-challenges/"),
    ("Uptime Institute via DatacenterDynamics", "Building at Scale: hyperscalers aim to build at $6m per MW", "Jul 8, 2020",
     "Size factor: 5-19.9 MW sites about $8-9M/MW vs above 20 MW about $7-8M/MW (2017-19 projects)",
     "https://www.datacenterdynamics.com/en/news/building-scale-hyperscalers-aim-build-6m-mw/"),
    ("US EIA", "Gasoline and Diesel Fuel Update", "week of Nov 30, 2026",
     "US on-highway diesel $5.474/gal", "https://www.eia.gov/petroleum/gasdiesel/"),
    ("DC Hub", "Time to power: Phoenix", "Nov 12, 2026",
     "Modelled estimate about 42 months (not a utility date)", "https://dchub.cloud/ai-answers/time-to-power-phoenix"),
]
