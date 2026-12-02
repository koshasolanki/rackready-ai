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
     "GB300 3-year contracts about $4.62-7.15 per GPU-hour; GB200 large-cloud 3-year $11.90",
     "https://computemarketprice.com/contracts/"),
    ("gpu.gl", "GPU cloud market brief", "Nov 30, 2026",
     "GPU rental ranges (H100, H200, B200, GB300); H200 and B200 3-year commitment lows",
     "https://gpu.gl/market/"),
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
    # Round 7 (read Dec 2, 2026)
    ("ASHRAE climate data portal", "Climatic design conditions 2021", "2021 edition (read Dec 2, 2026)",
     "Design dry-bulb, coincident wet-bulb and monthly statistics per station", "https://ashrae-meteo.info/v3.0/"),
    ("DC Blueprint", "Is 45 C coolant the end of chillers? A test in 16 cities", "2026",
     "4 K CDU + 5 K dry-cooler approach", "https://dcblueprint.com/insights/warm-water-cooling-45c-chiller-hours-europe"),
    ("EVAPCO", "Adiabatic pad saturation efficiency white paper", "Nov 2018",
     "74% at 600 fpm", "https://www.evapco.com/sites/evapco.com/files/2019-02/Adiabatic-Pad-Saturation-White-Paper-11.2018.pdf"),
    ("ToneCooling", "TC-DCU-1000 dry cooling unit datasheet", "2026",
     "1,000 kW at 300,000 m3/h, 30 to 40 C air", "https://tonecooling.com/coolant-distribution-unit-cdu/tc-dcu-1000/"),
    ("Bank of America via Wccftech", "Kyber rack priced at $41.6 million", "Aug 2026",
     "Kyber rack price, 144 GPU packages", "https://wccftech.com/nvidias-kyber-racks-to-sport-340-4tb-of-dram-with-hbm4e-priced-at-19-76-gb-and-each-rack-reportedly-priced-at-41-6-million/"),
    ("Claymont Global", "GPU-as-a-service reserved pricing", "Dec 2026",
     "GB200 $3.25-3.60, GB300 $3.50-3.90 per GPU-hr (reserved)", "https://claymontglobal.com/gpuaas"),
    ("Network World (SynMax study)", "40% of data center projects will be late this year", "Apr 22, 2026",
     "Monte Carlo calibration target", "https://www.networkworld.com/article/4162176/almost-40-of-data-center-projects-will-be-late-this-year-2027-looks-no-better.html"),
    ("Terrapin Construction Group", "Utility power interconnection timeline and cost (2026)", "2026",
     "Interconnection months by service size", "https://terrapincg.com/news/utility-power-interconnection-timeline-cost-2026"),
    ("KVRM Engineering", "AI-ready data centre design: 100 kW+ rack density", "2026",
     "At least 4.5 m clear height", "https://kvrm.in/ai-ready-data-centre-design-100kw-rack-density-infrastructure/"),
]
