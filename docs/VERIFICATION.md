# RackReady AI: verification of numbers

Every number the model uses, its value, the range it must sit in, and the public source or the reason it is
an assumption. The automated tests (`tests/test_rackready.py`) enforce the ranges and the physics.
**Early budget estimate (±30–50%), not a bid.** Prices are 2026 US dollars. Not engineering, legal or financial
advice: a licensed professional engineer and the authority having jurisdiction (AHJ) must review any design.

Status: **Verified** = matches a public 2025-2026 source. **Derived** = computed from verified inputs with a
standard formula. **Assumption** = planning judgement with no single public source; you can change it.

## 0. Fact check of 2 December 2026 (Vera Rubin default, DSX POD scope, returns)

Status: **Verified** = read on the primary or cited page on the date shown. **Sourced, indicative** = published
but a pre-order or "from" price. **Estimate** = derived, method shown. **Assumption** = planning judgement.

| Item | Value used | Source | Date read | Status |
|---|---|---|---|---|
| Vera Rubin NVL72 GPUs and CPUs per rack | 72 GPUs (packages), 36 CPUs | [NVIDIA reference architecture, system hardware](https://docs.nvidia.com/reference-architectures/vera-rubin-nvl72-ai-factory/system-hardware) | 2 Dec 2026 | Verified |
| Vera Rubin NVL72 rack power | up to 227 kW thermal design power; four 110 kW power shelves | same page | 2 Dec 2026 | Verified |
| Vera Rubin NVL72 leak detection | tray-level and rack-level, integrated | same page | 2 Dec 2026 | Verified |
| Vera Rubin NVL72 rack price | $7.85M without the scale-out network (was $8.5M) | Morgan Stanley $7.80M ([Tom's Hardware, 21 May 2026](https://www.tomshardware.com/tech-industry/artificial-intelligence/nvidias-memory-costs-soar-485-percent-latest-ai-systems-now-cost-usd7-8-million-to-build-memory-now-comprises-25-percent-of-the-total-cost-rubin-gpus-a-mere-usd50-000-apiece)); Bernstein $9.1M including about $1.2M networking ([Investing.com, 12 Jun 2026](https://www.investing.com/news/technology-news/what-it-costs-to-deploy-1gw-of-nvidia-vera-rubin-infrastructure-4740730)) | 2 Dec 2026 | Sourced (analyst estimates) |
| Vera Rubin scale-out network | $1.2M per rack ($5.29M per MW at 227 kW) | Bernstein, same article | 2 Dec 2026 | Sourced (analyst estimate) |
| Vera Rubin rental rate | $7.35 per GPU-hour, 3-year reserved (was $10.84 estimate) | median of [Runware](https://runware.ai/compute) $7.25 (3 years, 50% upfront) and [STN](https://www.stninc.com/pricing) $7.45 (3 years, indicative; "GPUs are counted as packages") | 2 Dec 2026 | Sourced, indicative (pre-orders for 2027 capacity; two providers) |
| GB300 NVL72 rental rate | $5.10 per GPU-hour, 3-year reserved median | [AM Compute GB300 page](https://www.amcompute.com/gpu-cloud-prices/gb300): $4.62, $5.10, $5.95 | 2 Dec 2026 | Verified |
| H100 / H200 / B200 rental rates | $2.24 / $2.37 / $3.98, 3-year reserved medians | [AM Compute](https://www.amcompute.com/gpu-cloud-prices/), "Reserved vs on-demand" table | 2 Dec 2026 | Verified |
| Wholesale lease rate (facility-only view) | $172.50 per kW per month, Northern Virginia (midpoint of $160-185, 10 MW and up); Phoenix $145; elsewhere $165.31 primary-market average | [CBRE North America Data Center Trends H1 2026](https://www.cbre.com/insights/books/north-america-data-center-trends-h1-2026), bands as tabulated by [Data Center Scouts](https://datacenterscouts.com/data-center-lease-rates/) | 2 Dec 2026 | Sourced (asking rents) |
| Power price, Phoenix | $0.065 per kWh (was $0.080) | CBRE H1 2026: $0.06-0.07 | 2 Dec 2026 | Sourced |
| Power price, Northern Virginia / Dallas | $0.085 / $0.075 per kWh | CBRE H1 2026: $0.07-0.10 / $0.07-0.085 | 2 Dec 2026 | Sourced (inside the band) |
| DSX POD racks | 7 Vera Rubin NVL72 racks per POD (504 GPUs and 252 CPUs follow from 72 and 36 per rack) | [NVIDIA GTC Washington blog](https://blogs.nvidia.com/blog/ian-buck-gtc-dc-26/), 1 Dec 2026: "Packed with seven liquid-cooled Vera Rubin racks, fully cabled and factory tested" (the 21 Oct 2026 press release does not give the rack count) | 5 Dec 2026 | Verified |
| DSX POD first deliveries | shown as "announced for early 2027", never a fixed date (not "Q1 2027": NVIDIA does not say that) | [NVIDIA press release](https://nvidianews.nvidia.com/news/nvidia-introduces-dsx-pod-ai-factories-to-accelerate-europes-infrastructure-deployment), 21 Oct 2026: partners "to deliver DSX POD worldwide in early 2027" | 5 Dec 2026 | Verified |
| DSX POD coolant temperature | "up to 45 C" is a maximum, not a set point | [NVIDIA newsroom, DSX ecosystem release](https://nvidianews.nvidia.com/news/european-ecosystem-builds-worlds-most-efficient-ai-factories-with-nvidia-dsx), 21 Oct 2026: "Vera Rubin infrastructure supports 100% liquid cooling with coolant temperatures of up to 45 degrees Celsius" | 5 Dec 2026 | Verified |
| DSX POD heat rejection | closed-loop dry coolers cut cooling water to near zero; extra mechanical cooling only where the climate needs it in the hottest periods. No share of the year or hot-day temperature is published, so the app shows none | same release: "Local climate determines whether supplemental mechanical cooling is needed during the hottest periods" | 5 Dec 2026 | Verified (no number) |
| DSX POD mass (about 28,000 kg) | not on NVIDIA's own pages; shown as "per announced reference" (Claim) | reported as an NVIDIA figure by business press, 21 Oct 2026 | 5 Dec 2026 | Not confirmed on NVIDIA pages |
| DSX POD power | 800-volt DC input, protection, distribution, grounding, rack connections, controls, telemetry inside the POD; upstream generation and conversion by partners for the site | [NVIDIA DSX POD technical blog](https://developer.nvidia.com/blog/achieve-productive-ai-capacity-faster-and-more-predictably-with-nvidia-dsx-pod/), 21 Oct 2026 | 2 Dec 2026 | Verified |
| DSX POD liquid cooling | inside the POD: manifolds, isolation, instrumentation, leak detection, flushed and pressure-tested at the factory; at the site: "prepared water and heat-rejection infrastructure" | same blog | 2 Dec 2026 | Verified |
| DSX POD dry coolers | **not on the POD**: heat rejection is site infrastructure ("It does not eliminate the supporting facility infrastructure") | same blog | 2 Dec 2026 | Verified |
| DSX POD coolant distribution units | kept in the site cost: not removed, not added | NVIDIA does not say whether the POD carries them; [NVIDIA DSX facilities reference design](https://docs.nvidia.com/dsx/facilities-infra/reference-design-overview) puts them in a mechanical gallery: "CDUs receive high-temperature facility water from the CUB" | 5 Dec 2026 | Per announced reference (unconfirmed for the POD) |
| DSX POD fire suppression | In development: kept in the site cost (no credit) | not stated by NVIDIA | 2 Dec 2026 | In development |
| DSX POD cabling | rack-to-rack network, power and control wiring done in the factory | same blog | 2 Dec 2026 | Verified |
| DSX POD integration price | equal to the site scope it replaces (building shell for the rack room, row power distribution, manifolds, rack-room air handling, cabling) | no public price | 5 Dec 2026 | Assumption |
| DSX POD 800-volt DC input | Verified for the POD: "a standard input 800 VDC power design that begins with the electrical input to the core containers"; the conversion upstream is site scope ("Partners then engineer the upstream generation, conversion, and regional electrical solution") | [NVIDIA DSX POD technical blog](https://developer.nvidia.com/blog/achieve-productive-ai-capacity-faster-and-more-predictably-with-nvidia-dsx-pod/), 21 Oct 2026 | 5 Dec 2026 | Verified (conversion price is an Estimate) |
| DSX POD backup batteries (UPS) | none for the GPU racks; the 800-volt conversion line is priced net of the UPS it replaces | [NVIDIA DSX facilities reference design](https://docs.nvidia.com/dsx/facilities-infra/reference-design-overview): UPS "Not provided for primary GPU compute loads" | 5 Dec 2026 | Verified (DSX building design; applied to the POD) |
| DSX POD rack energy storage | inside each Vera Rubin rack (priced with the rack); no longer added again in the solid-state transformer option (was +$200k per MW, a double count) | [NVIDIA technical blog, Vera Rubin POD](https://developer.nvidia.com/blog/nvidia-vera-rubin-pod-seven-chips-five-rack-scale-systems-one-ai-supercomputer/), 16 Mar 2026: "6x more rack-level energy storage" | 5 Dec 2026 | Verified |
| DSX POD liquid share | 100% of rack heat to liquid inside the POD (was the platform default 95%); stick-built keeps 95% (flagged for review) | [NVIDIA blog](https://blogs.nvidia.com/blog/liquid-cooling-ai-factories/), 21 Jun 2026: Rubin is "the world's first to achieve 100% liquid cooling" | 5 Dec 2026 | Verified |
| DSX POD rack-room air handling | moved into the POD with the container ($350 per kW trade rate, priced back as factory integration) | NVIDIA DSX POD technical blog: the compute container design covers "airflow and liquid-cooling access" | 5 Dec 2026 | Verified scope; rate is the RackReady trade rate |
| DSX POD site battery storage | site option, not in the cost (same as stick-built) | NVIDIA DSX facilities reference design: "BESS applicability and sizing: deployment-specific and evaluated case-by-case" | 5 Dec 2026 | Verified |
| DSX POD hot-day cooling | already in the cooling cost (trim chillers in the liquid-cooling rate); nothing added | NVIDIA newsroom, 21 Oct 2026: "Local climate determines whether supplemental mechanical cooling is needed during the hottest periods" | 5 Dec 2026 | Verified |
| Contingency | 15% of hard cost, applied once (4% inside the cost basis + 11%) | AACE International PGD 02 and RP 119R-21 (see section 2) | 2 Dec 2026 | Assumption, referenced |

### Token economics (the "Selling tokens" view, 2 Dec 2026)

Workload: DeepSeek R1 0528, 8,000 input / 1,000 output tokens, 50 tokens per second per user (interactive), from
[SemiAnalysis InferenceX](https://inferencex.semianalysis.com/inference). Price: median of the published DeepSeek R1
0528 provider prices on [OpenRouter](https://openrouter.ai/deepseek/deepseek-r1-0528/providers): $0.50 per million
input and $2.18 per million output tokens, so $0.687 per million at the 8:1 mix. Revenue per GPU-hour = tokens per
second x 3,600 x $0.687 / 1,000,000 (tested). It is a ceiling: it assumes every token is sold at today's price.

| Platform | Tokens/s per GPU | Run dates | Revenue per GPU-hour | Status |
|---|---|---|---|---|
| H100 | 148 | 8-13 Feb 2026 | $0.37 | Verified (benchmark) |
| H200 | 1,196 | 15 Dec 2025 - 22 Oct 2026 | $2.96 | Verified (benchmark) |
| B200 | 7,343 | 29 Jan - 16 Sep 2026 | $18.15 | Verified (benchmark) |
| GB200 | 6,069 | 5 Feb - 23 Mar 2026 | $15.00 | Verified (benchmark) |
| GB300 | 6,079 | 3 Feb - 17 Jun 2026 | $15.03 | Verified (benchmark) |
| Vera Rubin NVL72 | none on this benchmark | - | - | In development (MLPerf Inference v6.1 has a vendor preview on a different benchmark: 1,175,890 tokens/s on 72 GPUs, not mixed in) |
| Kyber NVL144, ASIC rack | none | - | - | In development |

Why tokens and rental differ: renting earns the published GPU-hour price whatever the tenant runs; selling tokens
earns the benchmark ceiling only if demand fills every GPU at today's token price. Token prices fall fast and real
fleets serve many models at lower batch efficiency, so the token view is an upper bound, not a forecast.

### In development (shown as "In development"; left out of totals and headlines)

| Item | Why |
|---|---|
| Kyber NVL144 cost, payback and value | announced, not shipping; rack power, price and rental rate are estimates |
| ASIC rack cost, payback and value | no public per-rack specification or price |
| Token view for Vera Rubin, Kyber and ASIC | no InferenceX run on the shared benchmark |
| DSX POD total cost, payback and value with default inputs | no public integration price (assumed equal to the site work it replaces) until you enter a quote |
| DSX POD first computing date with default inputs | no published lead time until you enter one |
| Fire detection and suppression inside the DSX POD | not stated by NVIDIA; kept in the site cost |

What to ask NVIDIA and the POD makers to close these: [DSX_POD_DATA_REQUEST.md](DSX_POD_DATA_REQUEST.md).

### Cross-checks that disagree (open)

| Item | RackReady | Other source | Note |
|---|---|---|---|
| Facility cost per MW, Vera Rubin | **Resolved 2 Dec 2026**: $19.16M/MW basis (was $21.63M, interpolated with no source) -> $24.02M/MW all-in | Bernstein $15B per GW of facility power = $19.2M per MW of rack load; 2026 Data Center Development Cost Guide $17.6M/MW all-in | See the bridge below. Same scope is within 3% of Bernstein; the rest is contingency, owner costs and cost growth. |
| Facility residual value | not counted (10-year analysis) | buildings last 20-30 years | Conservative: understates net present value; payback is unaffected. |

### Benchmark bridge: published figure -> this app (100 MW Vera Rubin preset, $M per MW of IT, no GPUs)

Scopes, read 2 Dec 2026:
- **Bernstein** (8 Jun 2026, [as reported](https://www.investing.com/news/technology-news/what-it-costs-to-deploy-1gw-of-nvidia-vera-rubin-infrastructure-4740730); full note text at [Plugin Capital](https://plugin-capital.com/2026/06/15/how-much-would-it-cost-to-build-a-gw-level-vera-rubin-data-center/)): $15B per GW of **total facility power**, covering land, buildings, substations, mechanical, electrical and cooling. It uses the same figure as Blackwell. Racks draw about 78% of facility power, so this is **$19.2M per MW of rack load**, which is the app's MW.
- **Cushman & Wakefield**, [2026 Data Center Development Cost Guide](https://ir.cushmanwakefield.com/news/press-release-details/2026/Cushman--Wakefield-Releases-2026-Data-Center-Development-Cost-Guide-Citing-21-Rise-in-Per-MW-Construction-Costs/default.aspx) (3 Sep 2026): $17.6M per MW all-in for the most modern US and Canadian facilities. It includes land, site, power infrastructure, construction and contingency, and excludes chips and GPUs. Its range is $8.9-23.3M. It is a 2026-dollar average across workload types, not a 227 kW liquid-cooled build.

| Step | Bernstein | 2026 Development Cost Guide |
|---|---|---|
| Published figure, converted to $ per MW of rack load | 19.23 | 17.60 |
| Same scope, 2026 dollars: difference (this app's building, power, cooling, land, on-site substation, location factor) | +0.49 (+3%) | |
| Liquid-cooled AI premium, about 10% (2025-26 cost index) | | +1.76 |
| Remainder not broken out by the guide (15% contingency here; backup power and liquid cooling sized for 227 kW racks) | | +2.25 |
| Contingency raised to 15% (the base holds 4%) | +1.87 | (in the remainder) |
| Diesel first fill | +0.02 | (in the remainder) |
| **Same scope, 2026 dollars** | 21.61 | 21.61 (inside the guide's range) |
| Cost growth to the middle of construction (6% a year; the 54-month utility wait pushes construction out) | +2.42 | +2.42 |
| **This app** | **24.02** | **24.02** |

**What was wrong:** the Vera Rubin facility rate ($21.63M) was interpolated on a density ladder, and no source supports the step up from GB300. It is now the sourced basis ($19.16M). Owner costs (3%), a utility network upgrade allowance and critical spares had no published rate; they are now Under research and not counted (you can enter owner costs yourself). 100 MW total cost to build went from $2.81B to $2.40B, and cost per MW from $28.1M to $24.0M. **What is legitimate:** 15% contingency (AACE, low end for this accuracy class) and cost growth while the site waits 54 months for power. The bridge is computed in the app (`report.benchmark_bridge`), and tests check that it adds up exactly.

### Sourcing pass of 2 December 2026: every shown number has a source, the rest is Under research

| Item | Before | Now | Source |
|---|---|---|---|
| Operating cost | percentages of capex and revenue (assumptions) | per MW of IT a year: maintenance $120k, staff $40k, property and payroll taxes $143k, water $6k | [Epoch AI, AI data center cost breakdown](https://epoch.ai/data-insights/ai-datacenter-cost-breakdown) (14 May 2026) |
| Cloud operations overhead | 10% (assumption) | 15.5% of revenue = (sales and marketing $144M + general and administrative $651M) / revenue $5,131M | [CoreWeave fiscal 2025 results](https://investors.coreweave.com/news/news-details/2026/CoreWeave-Reports-Strong-Fourth-Quarter-and-Fiscal-Year-2025-Results/default.aspx) (26 Feb 2026) |
| Headline return | payback over 10 years (8.3 years for Vera Rubin) | share of the full cost (facility + GPUs + network) earned back in one 3-year contract, every GPU contracted at the published 3-year price: Vera Rubin 75%; about $9.58 per GPU-hour earns it all back in 3 years | published 3-year prices (section 4) + the costs above |
| Payback and value over 10 years | shown | **Under research**: depend on rental prices after the contract, the next refresh price and a discount rate, none published | |
| Future-ready path costs (build now vs retrofit later) | shown, "best path" picked | **Under research**: 600 kW racks have no published price | provisions list kept (announced rack specifications) |
| Risk simulation (likely / cautious) | shown from placeholder probabilities | **Under research** until you enter your own probabilities; delay ranges keep their public evidence (section 11) | |
| Owner costs, utility network upgrades, critical spares, insurance | 3%, allowance, 1%, 0.5% | **Under research**, not counted | |
| Existing-hall fit-out and non-US regions | shown | **Under research** (fit-out unit rates and non-US land and power prices have no published source) | |

Other platforms on the same 3-year contract basis (100 MW, published medians): H100 71%, H200 64%, B200 74%, GB200 107%, GB300 97%, Vera Rubin 75%. Kyber and ASIC racks stay In development.

### Double-count audit (tests/test_reconciliation.py)

| Check | Result |
|---|---|
| Cost lines add to the total, each line once | Pass |
| Facility carve (site, fiber, security, commissioning, design, racks, substation, contingency, core) adds back to the facility cost exactly | Pass |
| Contingency 15% once; escalation on facility + owner once; owner costs only if entered, once | Pass |
| IT hardware and network counted once in the return, ticked or not | Pass |
| Vera Rubin network: was counted partly twice ($8.5M rack price included part of the network and the fabric line added $1.36M per rack); now $7.85M + $1.2M | **Fixed** |
| Energy cost = facility energy = IT energy x power usage effectiveness | Pass |
| Revenue = GPUs x rate x share sold x 8,760 h; energy uses the same share | Pass |
| GPU rental revenue with the GPU cost switched off | **Fixed**: switching IT hardware off now uses the facility lease view (tenant pays electricity) |
| 3-year reserved rate cut every year | **Fixed**: held for each 3-year contract, re-priced at renewal |
| DSX POD scope removed from the site once and charged once as factory integration; no reduction capped away | Pass |
| Risk simulation vs the estimate's contingency | Pass (contingency removed before the simulation, PR #3) |

### DSX POD scope review of 5 December 2026: what the POD includes and what the site provides

Every DSX POD cost line, check and auto-selection follows this table (`dsx_pod.SCOPE`). Included in POD = removed
from the site cost and priced once as POD factory integration. Site provides = stays in the site cost.

| Item | Scope | NVIDIA source and quote |
|---|---|---|
| Seven Vera Rubin NVL72 racks, with power shelves, cold plates and in-rack energy storage | Included in POD (priced in the GPU racks line) | [GTC Washington blog](https://blogs.nvidia.com/blog/ian-buck-gtc-dc-26/): "Packed with seven liquid-cooled Vera Rubin racks, fully cabled and factory tested"; [Vera Rubin POD blog](https://developer.nvidia.com/blog/nvidia-vera-rubin-pod-seven-chips-five-rack-scale-systems-one-ai-supercomputer/): "6x more rack-level energy storage" |
| Rack-to-rack network, power and control cabling | Included in POD | [DSX POD technical blog](https://developer.nvidia.com/blog/achieve-productive-ai-capacity-faster-and-more-predictably-with-nvidia-dsx-pod/): "moving rack-to-rack network cabling, power wiring, control wiring, and sensor integration into the factory wherever practical" |
| Scale-out switches, network cards, optics | Not in the build total: who supplies them is not stated, so they stay in the network fabric line (counted once, outside the build total) | same blog: "The design defines the connectivity required within a compute container, between containers, and from the modular system to the customer's external network" |
| In-POD liquid loop: routing, manifolds, isolation, instruments, leak detection | Included in POD | same blog: "Within the container, the design covers the plumbing that connects racks to the container cooling interface, including routing, manifolds, isolation, instrumentation, leak detection" |
| Coolant distribution units | Site provides; per announced reference (not stated for the POD) | [DSX facilities reference design](https://docs.nvidia.com/dsx/facilities-infra/reference-design-overview) (building design): "CDUs receive high-temperature facility water from the CUB" |
| Facility water and heat rejection (dry coolers in the yard, not on the POD) | Site provides | same blog: "At the site, they connect the container to prepared water and heat-rejection infrastructure"; "It does not eliminate the supporting facility infrastructure" |
| Extra mechanical cooling on the hottest days | Site provides, only where the climate needs it (already in the cooling cost) | [NVIDIA newsroom](https://nvidianews.nvidia.com/news/european-ecosystem-builds-worlds-most-efficient-ai-factories-with-nvidia-dsx): "Local climate determines whether supplemental mechanical cooling is needed during the hottest periods" |
| In-POD power: 800-volt DC input, protection, distribution (busway), grounding, rack connections | Included in POD | technical blog: "a standard input 800 VDC power design that begins with the electrical input to the core containers and continues through protection, distribution, grounding, rack connections, controls, and telemetry" |
| Conversion to 800-volt DC and power generation upstream | Site provides | technical blog: "Partners then engineer the upstream generation, conversion, and regional electrical solution for the customer site" |
| Backup batteries (UPS) for the GPU racks | Not needed (credited in the conversion line) | DSX facilities reference design: UPS "Not provided for primary GPU compute loads" |
| Site battery storage | Site option, not in the cost | DSX facilities reference design: "BESS applicability and sizing: deployment-specific and evaluated case-by-case" |
| Controls, sensors, telemetry inside the POD | Included in POD (site controls and monitoring stay) | technical blog (power and cabling sections quoted above) |
| Container structure and its airflow | Included in POD (replaces the rack-room shell and air handling) | technical blog: the design covers "structural support, weight distribution, equipment restraint, service clearances, airflow and liquid-cooling access" |
| Fire detection and suppression inside the POD | In development; kept in the site cost | not stated by NVIDIA |
| Pads, foundations, crane and delivery route | Site provides | technical blog: "Site teams can prepare land, foundations, power, and external connectivity" |
| External network, storage and service containers | Site provides | [DSX POD page](https://www.nvidia.com/en-us/data-center/products/dsx/pod/): "Customers still need a prepared site and connections to site power, facility water, cooling, and network infrastructure" |
| Final commissioning of the complete loop | Site provides | technical blog: "commission the complete loop, and verify performance under operating conditions" |

**Bridge, 100 MW Vera Rubin, Northern Virginia, defaults** (`report.dsx_bridge`, rows add up exactly;
`tests/test_dsx_pod.py::test_bridge_adds_up_total_and_per_megawatt`). Amounts include the location factor and
escalation to the middle of construction.

| Step | Type | Amount | Cost per megawatt |
|---|---|---|---|
| Stick-built total (100.000 MW) | Start | $2,402.4M | $24.02M |
| IT load from whole PODs (100.107 MW, same 441 racks) | Unchanged method | +$2.6M | +$0.0003M |
| Building shell for the rack room | Removed (inside the POD) | -$28.0M | -$0.28M |
| Row power distribution (busway, tap-offs) | Removed (inside the POD) | -$50.2M | -$0.50M |
| Row manifolds, valves, leak detection | Removed (inside the POD) | -$14.8M | -$0.15M |
| Rack-room air handling (fan walls) | Removed (inside the POD) | -$39.1M | -$0.39M |
| Rack-to-rack network and power cabling | Removed (inside the POD) | -$20.1M | -$0.20M |
| POD factory integration (same cost as the work above; no public price) | Added | +$152.1M | +$1.52M |
| 63 POD pads | Added | +$1.4M | +$0.01M |
| Oversize freight | Added | +$1.0M | +$0.01M |
| Crane setting | Added | +$0.6M | +$0.01M |
| 800-volt conversion, net of the UPS and low-voltage gear it replaces | Added | +$33.5M | +$0.33M |
| Land and design effects of the POD layout | Recalculated | -$0.04M | -$0.0004M |
| DSX POD total (100.107 MW) | End | $2,441.4M | $24.39M |

Before this review the DSX POD total was $2,441.5M ($24.39M per MW). The $41k change comes from the 100% liquid
design (a slightly smaller land area). Moving scope into the POD does not lower the total until a POD maker
publishes a price. The first screen keeps showing DSX POD total cost as In development.

Flagged, not changed: the design-day dry-cooler check passes at 45 C, but NVIDIA's example schematic (technical
blog, 16 Mar 2026, Figure 5) shows 41 C facility water feeding 45 C coolant, so the check may be a few degrees too
generous. Stick-built Vera Rubin still uses a 95% liquid share (NVIDIA says 100%); left for a separate decision
because stick-built results must not move in this change.

QA/QC fixes found while checking the app screens (5 December 2026):

- 2N or N+2 tier with a DSX POD on 800 VDC: the tier step added extra UPS modules (for 2N, 130 -> 208 modules,
  +$63.5M before location, owner and escalation) while the 800 VDC conversion line already takes the UPS out and
  NVIDIA's DSX facilities design provides no UPS for the GPU racks ("Not provided for primary GPU compute loads").
  That was a double count. It is removed for a DSX POD on 800 VDC only (`dsx_pod.no_rack_ups`). 100 MW Vera Rubin
  DSX POD, Northern Virginia, 2N: $2,847.3M ($28.44M per MW) before, $2,776.5M ($27.74M per MW) after. The N+1
  default and every stick-built case are unchanged (tested).
- The day-one design line (first screen, PDF, report, narrative) said "130 x 1 MW UPS modules" for a DSX POD; it
  now says no UPS for the GPU racks, with the 800 VDC conversion in its place. The design-calculations tab notes
  that its UPS steps are the stick-built basis the conversion line credits.
- The design-calculations rules said "liquid never captures 100%"; for a DSX POD it now says the racks are 100%
  liquid-cooled (NVIDIA).
- The sidebar note showed "Number of PODs: 0" next to "63 PODs"; 0 now reads "worked out from the size".
- Plain-English wording turned "(Div 02-14)" into "(trade group-14)" in the biggest-cost-driver line; ranges and
  lists of divisions are now dropped cleanly.

Flagged, not changed: the on-site schedule reference still orders UPS modules for a DSX POD. The DSX first-computing
date shows In development, so no date in the app depends on it, and the UPS lead time is not on the critical path
for the 100 MW case (large power transformers are).

## 1. GPU platforms (rack level)

| Platform | Value used | Public range / spec | Status | Source |
|---|---|---|---|---|
| H100 / H200 HGX (4 x 8-GPU servers) | 41-42 kW/rack, 32 GPUs | about 10.2 kW per 8-GPU server | Verified | NVIDIA DGX H100/H200 datasheets |
| B200 HGX (4 x 8-GPU servers) | 57 kW/rack | about 14.3 kW per 8-GPU server | Verified | NVIDIA DGX B200 datasheet |
| GB200 NVL72 | 120 kW (132 kW peak) | about 120-132 kW | Verified | NVIDIA / OEM specifications 2025 |
| GB300 NVL72 | 135 kW (155 kW peak), 3,500 lb, 90% liquid | 135 kW TDP, up to 155 kW peak; about 1,580 kg (3,483 lb), 600 x 1,068 mm (3,500 lb used, rounded up: 507 psf); about 90% liquid | Verified | System-maker GB300 NVL72 specifications 2025-26 |
| Vera Rubin NVL72 (earlier called NVL144) | 227 kW (230 kW peak), 4,000 lb, 600 x 1,068 mm (580 psf) | up to 227 kW TDP, four 110 kW power shelves (NVIDIA reference architecture); "roughly 4,000 lbs" single-wide MGX rack (NVIDIA technical blog, Mar 16, 2026); shipping (NVIDIA blog, Dec 1, 2026) | **Verified (power, weight); footprint assumed same as GB300** | NVIDIA |
| Kyber NVL144 rack, Vera Rubin Ultra | 600 kW (660 kW peak), 800 VDC | about 600 kW per rack, 2H 2027; NVL576 now means eight MGX racks (NVIDIA technical blog, Mar 16, 2026) | **Announced; estimate** | NVIDIA GTC 2025 keynote; DatacenterDynamics |
| 1 MW-class racks (15-year horizon) | 1,000 kW | industry direction for 800 VDC | **Speculative** | NVIDIA 800 VDC technical blog 2025 |
| Custom AI accelerator (ASIC) rack (estimated) | 100 kW | no public per-rack figure for a generic ASIC rack | **Estimate** | generic planning value; network fabric $3.5M/MW (about 18% of IT cost) |

Roadmap weights, prices and rental rates for Rubin, Kyber and the ASIC rack are estimates and are labelled so in the app.

## 2. Facility cost per MW of IT

| Item | Value used | Range | Status | Source |
|---|---|---|---|---|
| Air-cooled facility (15 kW/rack) | $12.0M/MW (+15% contingency -> $13.2M) | $10-15M/MW | Verified | 2026 global data center outlook (real-estate advisor): $11.3M/MW average shell & core (air-cooled); 2026 cost guide: US & Canada $17.6M/MW all-in |
| H100 HGX facility | $17.0M/MW | $15-25M+/MW | Verified range | 2026 outlook: AI fit-out up to $25M/MW; 2026 cost index: US AI-ready builds about +10%, advanced AI sites $14-16/W |
| GB300 NVL72 facility | $19.2M/MW basis -> $21.1M/MW at 15% contingency | $15-25M+/MW | Verified range | as above |
| Vera Rubin facility | $19.16M/MW (was $21.63M) | $18.3-28M/MW | Sourced basis | Same as GB300: Bernstein (8 Jun 2026) carries the same $15B per GW of physical infrastructure for Vera Rubin as for Blackwell ($12-15B observed for new top-tier builds), and the GB300 basis already matches that per MW of rack load. No source supports the old density step-up; a possible premium stays in the $28M high end |
| Kyber 600 kW facility | $30.3M/MW | above $25M/MW | **Estimate** | no public cost data yet for 600 kW halls |
| Cost growth | escalation 6%/yr to construction mid-point | 6-13%/yr | Verified (low end of the outlook) | 2026 cost index: North America +13% in 2026, global 6%, 6-10% expected next year; 2026 cost guide (+21% since Q4 2024) |
| Contingency | 15% (planning; was 8%) | 10-25%+ for Class 5-4 | Assumption, referenced | AACE International PGD 02, Guide to Quantitative Risk Analysis (https://library.aacei.org/pgd02/pgd02.shtml, read 2 Dec 2026): "20, 15, and 10 percent for Class 5, 4 and 3" as an example of simple predetermined percentages, which AACE says are generally not recommended over a risk analysis. AACE RP 119R-21 (Rev. 28 Nov 2022, https://web.aacei.org/docs/default-source/toc/toc_119r-21.pdf): a +50/-30% range goes with a contingency of about 25%. The app's ±30-50% label is Class 5-like, so 15% is at the low end; the Monte Carlo tab gives P50/P80. |
| Owner costs | 3% | 2-5% | Assumption | |
| Location factors (N. Virginia = 1.00) | Dallas 0.92, Phoenix 0.90, NY/NJ 1.12, Dublin 0.90, Nordics 1.07, Singapore 1.26, Mumbai 0.58 | ratios of public $/W indices | Derived | 2025-26 cost index ($/W: Singapore 14.5, NJ 12.9, Stockholm 12.3, Dublin 10.0, Phoenix 9.8, Mumbai 6.6); 2026 market ranges |
| Utility interconnection | $80k per MW of service | highly site-specific | Assumption | |
| Land $/acre (powered) | NoVA $2.5M, Dallas $0.5M, Phoenix $0.6M, Singapore $10M, others $0.25-1.5M | NoVA $2.3-3.75M; DFW about $0.5M; Phoenix $0.2-1.0M | Verified (US); assumption (others) | Real-estate advisor land reports 2025 |
| Resilience changes | generators $3.5M per 3 MW (x1.15 N+2, x1.30 2N), UPS $0.6M per MW (x1.2 2N), unit substations $0.45M each, +13% soft cost | | Assumption | unit-rate planning allowances |

**Changed because they were unrealistic:** Dublin was 1.10 (the cost index shows Dublin below N. Virginia, so it is now 0.90);
NY/NJ was 1.25 (now 1.12, from the cost-index ratio); Mumbai was 0.70 (now 0.58). Utility lead time was 24 months and is now 36
months by default (2026 market outlook: grid-connection waits above 4 years in primary markets). The GPU-rental sanity range was
widened for Blackwell (below).

## 3. Energy, water, operations

| Item | Value used | Range | Status | Source |
|---|---|---|---|---|
| PUE, air-cooled | about 1.45 | 1.4-1.55 | Verified | Global data center survey 2025: average 1.54; new builds 1.48; 20 MW+ sites 1.44 |
| PUE, rear-door hybrid | about 1.35 | 1.3-1.4 | Derived | component model |
| PUE, direct-to-chip | about 1.20 | 1.1-1.25 | Verified range | ASHRAE TC 9.9 liquid cooling guidance; vendor-reported liquid sites |
| Power price, US | $0.075-0.12/kWh | $0.06-0.12 | Verified | US government Electric Power Monthly 2026: industrial about 9.0 cents/kWh YTD, 9.8 cents in July |
| Power price, Dublin / Singapore | $0.18 / $0.17 | higher than US | Assumption | regional tariffs |
| WUE, evaporative towers | about 2.3 L/kWh (physics: evaporation = heat / 2,430 kJ/kg, 5 cycles) | 1.8-2.6 | Verified | public operator reports; hyperscale averages 1.8-1.9 |
| WUE, dry/adiabatic (liquid) | 0.20 L/kWh | 0-0.5 | Verified range | operator reports (dry coolers near zero; best fleets about 0.3) |
| Diesel use | 0.070 gal/kWh | 0.068-0.072 at high load | Verified | 2,000 kVA / 1,600 ekW genset at full load about 114 gal/h |
| Maintenance | $120k per MW IT per year | | Sourced | Epoch AI 1 GW AI data center TCO ($120M/yr per GW, 14 May 2026, https://epoch.ai/data-insights/ai-datacenter-cost-breakdown) |
| Staff | $40k per MW IT per year | | Sourced | Epoch AI 1 GW AI data center TCO ($40M/yr per GW, 14 May 2026) |
| Taxes (property and payroll) | $143k per MW IT per year (after typical abatements) | site-specific | Sourced | Epoch AI 1 GW AI data center TCO ($143M/yr per GW, 14 May 2026) |
| Water (operating) | $6k per MW IT per year | | Sourced | Epoch AI 1 GW AI data center TCO ($6M/yr per GW, 14 May 2026) |
| Insurance | Under research (not counted) | site-specific | Under research | Not broken out in the published TCO model |
| Cloud operations overhead | 15.5% of revenue | 10-20% | Sourced | CoreWeave FY2025 results (26 Feb 2026): S&M $144M + G&A $651M on $5,131M revenue |

## 4. GPU rental prices: one basis (re-read 2 Dec 2026)

Every default rate uses ONE basis: the **median 3-year reserved price across providers** on one public tracker,
AM Compute's GPU cloud price pages (https://www.amcompute.com/gpu-cloud-prices/, prices read from each provider's own
pricing page, page "Updated December 1, 2026", re-read 2 Dec 2026; each provider counted once at its lowest 3-year
price). Median, not lowest, so one outlier seller does not set the rate. Where that tracker has no 3-year price the
rate is an **estimate** and the derivation is stated (also shown as a warning in the app).

| Platform | Default $/GPU-hr | Was | Basis / derivation | Status | Public range (lowest spot or reserved to highest on-demand) |
|---|---|---|---|---|---|
| H100 HGX | $2.24 | $2.97 (gpu.gl 3-yr low) | 3-yr median, 3 providers (lowest $2.13); 1-yr median $2.58 | Verified | $1.18-11.06 |
| H200 HGX | $2.37 | $4.65 (gpu.gl 3-yr low, one listing above its own 1-yr price) | 3-yr median, 3 providers (lowest $2.00); 1-yr median $3.01 | Verified | $2.00-10.60 |
| B200 HGX | $3.98 | $7.09 (gpu.gl 3-yr low) | 3-yr median, 5 providers (lowest $3.50); 1-yr median $4.68 | Verified | $3.15-14.24 |
| GB200 NVL72 | $4.73 | $11.90 (one hyperscaler 3-yr list) | **Estimate**: no 3-yr price on the tracker; 1-yr median $6.04 (one provider) x 0.783 = average 3-yr/1-yr ratio of H100, H200, B200, GB300 on the same tracker. Cross-checks: reported 3-yr GB200 NVL72 deal $3.63 (Jun 2026) and Azure West US 3 3-yr list $11.90 (https://computemarketprice.com/contracts/, re-read 2 Dec 2026) | Estimate | $3.63-27.04 (deal to Azure on-demand list, https://gpueconomy.com/providers/azure/gb200, 2 Dec 2026) |
| GB300 NVL72 | $5.10 | $5.90 (mid-market pick) | 3-yr median, 3 providers ($4.62, $5.10, $5.95); 1-yr median $8.17 | Verified | $4.62-18.00 |
| Vera Rubin NVL72 | $7.35 | $10.84 (estimate) | median of two published 3-year reserved prices: Runware $7.25, STN $7.45 (indicative), re-read 21 Dec 2026; short-term context: AWS Capacity Blocks launched 1 Dec 2026 at $28.93/GPU-hr (72-GPU UltraServer, N. Virginia) and $25.834 (8-GPU, Oregon; B300 $16.146) — https://aws.amazon.com/ec2/capacityblocks/pricing/ and https://aws.amazon.com/about-aws/whats-new/2026/12/amazon-ec2-p7-verarubin-rubin-available/ | Sourced, indicative | pre-orders for 2027 capacity (short-term blocks $25.83-$28.93) |
| Kyber NVL144 | $3.35 per die ($6.69 per package) | $3.00 (assumption) | **Estimate**: GB300 $5.10 x ($21M/576 vs $4.0M/72) | Estimate | no market yet |
| ASIC rack | $2.29 | $3.00 (assumption) | **Estimate**: GB300 $5.10 x ($1.6M/64 vs $4.0M/72) | Estimate | no market |

Ordering on this basis is sensible per GPU: H100 < H200 < B200 < GB200 (est.) < GB300 < Vera Rubin (est.); Kyber is
counted per die, so its per-package rate is about $6.69. Ranges: lows from AM Compute (spot / 3-year) and highs from the
gpu.gl market brief dated 2 Dec 2026 (https://gpu.gl/market/). Snapshots of the source pages are kept outside the repo.

The original "$2-4/GPU-hr" sanity range only holds for Hopper (H100/H200). Blackwell rents for more, so the test
checks each platform against its own public range. Rental price change is -8%/yr between hardware refreshes
(**assumption**), with a refresh every 5 years at 70% of the original IT cost (**assumption**).

## 5. Schedule and long-lead equipment

Lead time = released for manufacture (approved submittals) to delivery, incl. factory test and shipping. 2026 values.

| Item | Typical (weeks) | Range (weeks) | Status | Source |
|---|---|---|---|---|
| Large power transformers (>50 MVA) | 162 (planning midpoint) | 128-210 | Verified | Oct 30, 2026 industry note: transformer waitlists about 162 weeks; Q2 2025 supply-chain study average 128 weeks; 2024 published range for large units 80-210 weeks |
| Substation transformers (5-50 MVA) | 88 | 65-110 | Verified | 2026 procurement surveys |
| MV switchgear, 38 kV / 15 kV class | 91 / 66 | 78-104 / 52-80 | Verified | 2026 procurement surveys |
| Unit-substation transformers (2.5-5 MVA) | 52 | 40-65 | Verified | 2026 procurement surveys (pad-mount 0-5 MVA) |
| LV switchgear and switchboards | 36 | 18-54 | Verified | 2026 procurement surveys |
| Standby diesel generators (2.5-3.5 MW) | 82 | 62-110 | Verified | 2026 surveys: 2.5-3.5 MW 62-82 weeks, above 3 MW 90-110 weeks |
| UPS | 44 | 30-60 | Verified | 2026 surveys (500-1,500 kVA 30-48; modular 40-60) |
| Chillers / CDUs / busway | 55 / 40 / 26 | 40-70 / 30-50 / 16-40 | Verified range | 2026 surveys; busway depends on rating |
| Fire pumps and pre-action valves; carrier fiber laterals | 28; 52 | 20-36; 26-78 | Assumption | confirm with suppliers and carriers |
| Gas turbines (bridging / on-site) | aeroderivative about 40 months; heavy-frame waitlist 278 weeks (about early 2032); HV circuit breakers 137 weeks | | Verified (commentary) | https://www.woodmac.com/blogs/the-edge/speed-to-power-solutions-us-data-centres-challenges/ (30 Oct 2026, re-read 1 Dec 2026) |
| Months to utility power (default by location) | N. Virginia 54; Dallas / Texas 36; Phoenix 42; Singapore 48; Mumbai 24; NY/NJ, Dublin, Nordics 54 (placeholder) | 18 to 84 | Virginia verified; Texas published range 2-4 years; Phoenix modelled estimate (cross-check: JLL Jan 2026 chart ~30 mo, kept 42 as more recent/cautious); Singapore (~48 mo) and Mumbai (~24 mo) approximate readings from JLL 2026 Global Data Center Outlook p. 18 bar chart without data labels; Dublin placeholder 54 with note that new connections are paused until 2028; NY/NJ and Nordics flagged placeholders | Virginia 54 months at best, Ohio 84 (WoodMac, Oct 30, 2026); Texas (Nov 2026); Phoenix (DC Hub, 12 Nov 2026); Mumbai ~24 mo, Singapore ~48 mo, Dublin paused until 2028, Phoenix ~30 mo cross-check: JLL 2026 Global Data Center Outlook p. 18 (Jan 5, 2026, https://www.jll.com/content/dam/jllcom/en/global/documents/reports/research-reports/26-research-global-data-center-outlook-new.pdf); Dublin grid constraint: EirGrid May 2026 |

**Procurement chain per item (reverse schedule):** specification and RFQ 6 wk + bids 6 + award/PO 3 + submittal
preparation 5 + review 8 + quoted lead + staging 1.5, plus a 15% buffer on submittals and lead (planning practice:
RFQ to PO 8-16 weeks, submittal review 4-12 weeks, buffer 10-20%). When it is needed (months after start): main and unit transformers 1-2.5 months
before energization starts, MV switchgear 3 months before, generators 1.5 months before, UPS at energization,
chillers 1 month before, CDUs during energization, busway and fire equipment during MEP rough-in, carrier fiber at
commissioning. Send RFQ (months after start) = need - (chain + buffer); "Order it N months before you need it" with
N = need - max(RFQ month, 0); "Order before NTP" when the PO month falls before notice to proceed. No calendar dates
are shown. The ready-for-IT range runs from the short lead times with no weather allowance to the long lead times with
10% more weather allowance (100 MW default with the 54-month N. Virginia utility wait: about 59–62 months from start, typical 60; with a 36-month wait: about 43–62).

**Phase model (assumptions, editable):** auto build = 12 + 12 x sqrt(MW/100) months (greenfield, 12-40):
24 months at 100 MW agrees with the public 18-30 month NTP-to-completion range
for 100 MW-class builds. Pre-construction: site studies (ESA 4-6 wk, geotech 6-10, survey and title 4-8, wetlands
8-16) and utility agreement (3-6 months review + 3-9 months agreement) in parallel with design; permits 4 months from
60% design; contractor selection 3 months. Overtime factor = 40 / (hours x productivity) with productivity 0.965 at
50 h, 0.875 at 60 h, 0.80 at 70 h (published overtime-productivity studies); weather applies to exterior work,
congestion to interior work and commissioning; commissioning does not compress with overtime. Energization starts
when field work is ready, utility power is available and the power-chain equipment has arrived (whichever is
latest). Substantial completion follows the integrated systems test; final completion 2 months later.
Escalation runs to the construction mid-point (NTP + build / 2).

**Estimate accuracy.** The app calls its output an "early budget estimate (±30–50%)". For reference only (this
term is not shown in the app): the closest AACE International Recommended Practice 18R-97 class is Class 5 (0-2% project
definition; typical accuracy -20% to -50% low and +30% to +100% high). Note the label is narrower than Class 5
on the high side: "±30–50%" matches the outer bounds of Class 4 (-15% to -30% low, +20% to +50% high), and a
Class 5 result can land up to about +100%. Read the label as "about -30% to +50%, possibly more on the high side"
(expert review, 2 Dec 2026). Later stage gates use "updated budget estimate
(about ±20–30%)" (18R-97 Class 4/3) and "control budget (about ±10–20%)" (Class 3/2).

## 6. Engineering formulas (checked by tests)

| Formula | Used for | Check |
|---|---|---|
| S (MVA) = P / PF | utility service, PF 0.95 | test: MVA >= MW / PF |
| I = P / (sqrt3 x V x PF) | rack feed, busway, switchboard | 120 kW at 415 V, PF 0.98 = 170 A |
| Busway rating >= 1.25 x I (continuous load) | row busway | NEC continuous-load rule |
| tons = kW / 3.517 | cooling | 1 ton = 12,000 Btu/h |
| Q = P / (rho x cp x dT) | liquid, facility-water and chilled-water flow | 18 MW at 10 K = 431 L/s (6,850 gpm) |
| Airflow = P / (rho x cp x dT) | residual air, rho 1.2, cp 1.006, dT 12 K | 13.5 kW = 0.93 m3/s (1,975 CFM) |
| Q_reject = Q + W_compressor | heat rejection | test: rejection >= cooling load |
| E_fac = E_IT x PUE (annual) | energy cost | PUE is an energy ratio (ISO/IEC 30134-2), not a peak multiplier |
| Battery kWh = P x t / eta / ageing | UPS | 2 MW x 10 min = 333 kWh before losses |
| Floor pressure = W / footprint | slab design | GB300: 3,500 lb on 0.64 m2 = 507 psf (24.3 kPa) |
| Liquid capture 85-95%, never 100% | residual air sizing | D2C platforms |

Cooling rule: air tops out near 30 kW/rack and rear-door heat exchangers near 45 kW/rack, so above 45 kW/rack
the model always uses direct-to-chip liquid cooling. Immersion is a niche option and is not modelled.


### Detailed calculations and the codes they follow

| Calculation | Formula / rule | 100 MW GB300 result | Code / basis |
|---|---|---|---|
| MV current | I = S / (sqrt3 x V); bus >= 1.25 x I_feed, frames 1,200/2,000/3,000/4,000 A | 2,615 A total at 34.5 kV; 1,339 A per 80 MVA lineup -> 2,000 A | IEEE C37.20.2 ratings; fault study for kA |
| A/B rack feed | each side >= P_rack / PF; breaker >= 1.25 x I, standard size | 157 kVA per side; 300 A | NEC 240.6(A); a 2 x 45 kVA design fails a 50 kW rack |
| Busway loading | I / rating <= 80% | 72.6% | NEC 210.19 / 215.2 continuous load |
| Generators | sized on kW (ratings already at 0.8 PF) | 50 x 3 MW (44 + 6, N+1) | ISO 8528-1 ratings; "2N+1" wording corrected to N+1 |
| Airflow (US) | CFM = BTU/h / (1.08 x dT_F) | 2.28 M CFM at 21.6 F | standard air; agrees with SI |
| Chilled water (US) | GPM = tons x 24 / dT_F | 8,823 gpm (SI 8,851) | 500 = 8.33 x 60 |
| Thermal storage | V = Q x t / (rho cp dT x FOM), 10 min, FOM 0.9 | 372 m3 | chiller restart on generator |
| Tower make-up | E = Q / h_fg; M = E x CoC / (CoC - 1) | 708 gpm evaporation (2.3 per 100 tons); 885 gpm make-up at CoC 5 | physics; Legionella plan per ASHRAE 188 |
| Sprinklers | OH-1 0.15 gpm/sf over 1,500 sf, +30% area for double-interlock pre-action; + 250 gpm hose | 292.5 + 250 = 542.5 gpm; 160 heads at 130 sf | NFPA 13 (2025); OH-2 0.20 gpm/sf shown as the range |
| Fire pump and storage | smallest rating >= demand; 60 min (supervised) or 90 min | 750 gpm; 32,550 gal (90 min: 48,825) | NFPA 20 (65% pressure at 150% flow), NFPA 22 |
| Clean agent | W = (V / S) x C / (100 - C), S = 0.9856 + 0.002441 T (FK-5-1-12) | 2,047 lb for 54,000 ft3 at 4.2%, 70 F | NFPA 2001; 10-min hold, door-fan test |
| Domestic water | IPC Table 2902.1 fixtures; WSFU -> Hunter's curve | 9 fixtures, 30.2 WSFU -> 23.4 gpm | IPC Appendix E |
| Stormwater | Q = C i A; detention = (Q_post - Q_pre) x 1 h (first pass) | 54 cfs post vs 24 pre; 2.5 acre-ft | rational method; local ordinance and IDF data govern |
| Fiber | GPUs x 16 (800G class) x 1.25 per rack; backbone racks x GPUs x 16 | 1,440 per rack; 853,632 backbone | planning assumption; 2x pathway fill |
| Entrance diversity | 2 entrance rooms, 2+ carriers, routes >= 20 m apart | 2 | TIA-942-C, BICSI 002-2024 |

### Corrections applied (values found wrong in planning material and fixed)

| Wrong | Correct value used |
|---|---|
| Generators sized as kW / 0.8 | size on kW: genset kW ratings already assume 0.8 PF |
| Clean-agent quantity without the specific-volume term | W = (V/S) x C/(100-C) with S = 0.9856 + 0.002441 T |
| Tower make-up about 1.5 gpm per 100 tons | about 2.3-2.4 evaporation + blowdown, about 3 gpm per 100 tons |
| 2 x 45 kVA feeds for a 50 kW rack called A/B | each side must carry the whole rack: fails |
| Busway at 100% of rating | <= 80% continuous |
| "2N+1" for units plus one spare | N+1 |
| "72 h" of fuel from a tank that holds about 36 h | fuel hours = usable gallons / burn rate, shown per 100,000 gal |
| Next-generation racks 120-130 kW | about 187-227 kW announced; model keeps 230 kW |
| OSHA reporting | fatality 8 h; hospitalization, amputation, eye loss 24 h (29 CFR 1904.39) |
| Hot-work fire watch 30 min | at least 1 h (NFPA 51B 2019+) |
| Humidity as 30-60% / 40-60% RH | dew-point limits (ASHRAE TC 9.9) |
| Substantial completion before integrated testing | substantial completion follows a passed IST |
| Liquid classes W1-W5 | W17, W27, W32, W40, W45, W+ |
| Tier availability percentages as requirements | historical only; Tier is topology |
| "Class B" for data hall fires | Class C (energized electrical) and Class A |
| 4-hour generator acceptance test | NFPA 110: 2-hour full-load test (30% / 50% / 100%) after the cold start |
| OH-2 0.20 gpm/sf over 2,000 sf | 0.20 over 1,500 sf (single-point criterion) |
| Lead times from older tables | 2026 ranges above |
| Workforce counts and bulk quantities | not used (not verifiable as generic values) |

## 7. Future-proof horizon (all assumptions, editable)

| Item | Value | Status |
|---|---|---|
| Targets | 5 years: 230 kW (Vera Rubin class); 10 years: 600 kW (Kyber class); 15 years: 1,000 kW | announced / announced / speculative |
| Year the target arrives | 3 / 5 / 8 years after ready-for-service | Assumption |
| Retrofit later | 1.35x premium for live-building work, 6% demolition of power/cooling, 4 months of lost margin | Assumption |
| Provisions now | pre-install shares: structure, envelope, site 100%; piping 40%; plumbing 50%; electrical pathways, controls, comms 25%; prefab modules 0%. The rest is installed later at 1.10x with 1 month of lost margin | Assumption |
| Full future build | all upgrade work on day one; 2%/yr upkeep on idle capacity | Assumption |
| Probability the target is deployed at this site | 70% | Assumption |
| Discount rate | 8% | Assumption |
| 800 VDC readiness | flagged at 400 kW/rack and above | Verified: NVIDIA 800 VDC blog 2025 |

## 8. Sources

- *2026 Global Data Center Outlook* (commercial real-estate advisor).
- *Data Center Development Cost Guide 2026* (commercial real-estate advisor).
- *Data Centre Construction Cost Index 2025-2026* (cost consultancy).
- *Global Data Center Survey 2025* (industry survey).
- NVIDIA: GTC 2025 keynote; DGX H100/H200/B200 datasheets; technical blog on 800 VDC architecture (2025).
- System-maker GB300 NVL72 specifications (2025-26).
- US government *Electric Power Monthly* (2026).
- Power transformer supply-chain study (Q2 2025) and 2026 procurement surveys.
- ASHRAE TC 9.9, thermal guidelines and liquid cooling guidance for data processing environments.
- NFPA 13, 20, 22, 70 (NEC), 110, 2001, 51B, 855; IPC 2021/2024 (Table 2902.1, Appendix E); NETA ATS; IEEE C37.20.2,
  C37.20.7; TIA-942-C; BICSI 002; ASHRAE 188; OSHA 29 CFR 1904.39 and 1926.652; AACE 18R-97 (estimate-class
  mapping above only). Editions and URLs: section 10.
- 2026 equipment procurement surveys (lead times) and published overtime-productivity studies.
- US EPA Technology Transitions rule (low-GWP refrigerants for IT cooling, 2027).
- Public GPU rental price trackers (updated December 2026; 3-year reserved medians re-read 21 Dec 2026; hourly/short-term increases documented via American Compute 19 Dec 2026 https://www.amcompute.com/insights/why-gpu-rental-prices-rose-in-2026, Platform Monkey 20 Nov 2026 https://platform-monkey.com/articles/gpu-rental-price-inflection-2026, and Mulligan Compute daily index 21 Dec 2026 https://mulligancompute.com/price-index/).
- NVIDIA GTC DC blog (Ian Buck, 1 Dec 2026, https://blogs.nvidia.com/blog/ian-buck-gtc-dc-26/): DSX MaxLPS ~30% less power with dry coolers (near-zero water) and up to 10x tokens/MW vs Grace Blackwell (both per announced reference; model numbers unchanged).

## 9. End-to-end cost lines and the "Include in total" checklist

The total and the cost per MW are always the sum of the ticked lines (tested with random tick sets on every preset). The same total is used in the summary cards, the Costs tab, the Nemotron payload, the
rule-based narrative, the one-page PDF, the Markdown report and the CSV exports.

| # | Line | Default | How it is priced | Status / source type |
|---|---|---|---|---|
| 1 | Facility: shell, power, cooling, fire | ticked | $/MW IT benchmark by division (section 2), net of the lines carved out below | Verified range |
| 2 | Land and site work | ticked | powered land $/acre x acres + site divisions 31-33 | Verified (US land); assumption |
| 3 | Utility interconnect and substation | ticked | $80k per MW of service + 15% of division 26 (on-site substation) | Assumption |
| 4 | On-site or bridging power | **not ticked** | $2,000/kW x 1.1 x facility peak | Verified range: US EIA capital cost assumptions, combustion turbines about $1,522-1,606/kW, reciprocating engines about $2,460/kW |
| 5 | GPU and server hardware | **not ticked** | platform price per rack | Estimate (public system pricing) |
| 6 | AI network fabric | **not ticked** | $/MW by platform; 8.8-18.6% of IT cost ($9,375 per GPU for GB300) | Verified range: networking about 10-15% (6-20%) of AI cluster cost |
| 7 | Fiber and structured cabling | ticked | division 27 of the cost basis | Derived |
| 8 | Racks, rack PDUs, CDUs and manifolds | ticked | carved from the facility; HGX-type platforms add $6,000 per rack + $120/kW rack PDUs (NVL72-type rack prices already include the rack); manifolds $18k (hybrid) / $30k (D2C) per rack | Assumption within trade ranges |
| 9 | Security and controls | ticked | divisions 25 and 28 | Derived |
| 10 | Design, permits and fees | ticked | 2.5% design carve + owner costs | Assumption (below published A/E fee guides) |
| 11 | Commissioning | ticked | 1.5% of construction (0.75-2%) | Trade press: about 1.5% of construction cost for complex data centers |
| 12 | Owner contingency and escalation | ticked | planning contingency + escalation to the construction mid-point | Assumption; cost index |
| 13 | Spares and first fill | ticked | Critical spares Under research (0% counted) + diesel first fill at $5.02/gal (was $5.47) | US EIA on-highway diesel $5.015/gal, week of 14 Dec 2026 (released 15 Dec 2026), https://www.eia.gov/petroleum/gasdiesel/ |

**Greenfield carve.** Lines 1, 2 (site part), 3 (substation part), 7, 8, 9, 10 (design part), 11 and 12 (embedded
contingency) are regrouped from the facility estimate, so they add back exactly to the facility cost (tested). Only
spares, the interconnect allowance, land and (for HGX-type platforms) racks and rack PDUs are new money.

| Preset | Default ticks | Per MW | Every line ticked | Per MW |
|---|---|---|---|---|
| 100 MW GB300 NVL72 greenfield | $2,367.9M | $23.68M | $6,115.9M | $61.16M |
| 10 MW H200 HGX greenfield | $215.1M | $21.51M | $588.6M | $58.86M |

## 10. Codes and standards: editions checked on the publishers' sites (re-checked December 2026)

| Code / standard | Edition used | Publisher page |
|---|---|---|
| NFPA 70 (NEC) | 2026 | https://www.nfpa.org/codes-and-standards/nfpa-70-standard-development/70 |
| NFPA 70E | 2027 | https://www.nfpa.org/codes-and-standards/nfpa-70e-standard-development/70e |
| ASCE/SEI 7 | 7-22 (7-28 scheduled 31 Dec 2027; re-read 2 Dec 2026) | https://www.asce.org/publications-and-news/asce-7 |
| ACI 318 | 318-25 (released 22 Jan 2025; re-read 2 Dec 2026) | https://www.concrete.org/newsandevents/news/newsdetail.aspx?f=51745596 |
| UL 2877 (outline of investigation, MV power supplies) | Ed. 5, 28 Apr 2025; UL certification program for MV solid-state power units 24 Sep 2026 (re-read 2 Dec 2026) | https://webstore.ansi.org/standards/ul/ul2877ed2025 ; https://www.ul.com/news/ul-solutions-launches-certification-program-emerging-power-technology-supporting-ai-data |
| NFPA 110 | 2025 | https://www.nfpa.org/codes-and-standards/nfpa-110-standard-development/110 |
| NFPA 111 | 2025 | https://www.nfpa.org/codes-and-standards/nfpa-111-standard-development/111 |
| NFPA 13 | 2025 | https://www.nfpa.org/codes-and-standards/nfpa-13-standard-development/13 |
| NFPA 20 | 2025 | https://www.nfpa.org/codes-and-standards/nfpa-20-standard-development/20 |
| NFPA 22 | 2023 | https://www.nfpa.org/codes-and-standards/nfpa-22-standard-development/22 |
| NFPA 72 | 2025 | https://www.nfpa.org/codes-and-standards/nfpa-72-standard-development/72 |
| NFPA 75 | 2024 | https://www.nfpa.org/codes-and-standards/nfpa-75-standard-development/75 |
| NFPA 76 | 2024 | https://www.nfpa.org/codes-and-standards/nfpa-76-standard-development/76 |
| NFPA 2001 | 2025 | https://www.nfpa.org/codes-and-standards/nfpa-2001-standard-development/2001 |
| NFPA 855 | 2026 | https://www.nfpa.org/codes-and-standards/nfpa-855-standard-development/855 |
| NFPA 101 | 2027 | https://www.nfpa.org/codes-and-standards/nfpa-101-standard-development/101 |
| NFPA 30 | 2027 | https://www.nfpa.org/codes-and-standards/nfpa-30-standard-development/30 |
| NFPA 37 | 2024 | https://www.nfpa.org/codes-and-standards/nfpa-37-standard-development/37 |
| NFPA 70B | 2026 (issued 19 Nov 2025) | https://www.nfpa.org/codes-and-standards/nfpa-70b-standard-development/70b |
| IEEE 1584 | 2018 (AC only; revision in draft) | https://standards.ieee.org/ieee/1584/5802/ |
| IEEE C57.12.00 | 2021 | https://standards.ieee.org/ieee/C57.12.00/6962/ |
| NESC (IEEE C2) | 2023 | https://standards.ieee.org/ieee/C2/10814/ |
| UL 9540 | 3rd edition (2023, revised 2025) | https://www.shopulstandards.com/ProductDetail.aspx?productId=UL9540_3_S_20230628 |
| UL 9540A | 5th edition (2025) | https://www.shopulstandards.com/ProductDetail.aspx?productId=UL9540A_5_S_20250312 |
| IBC, IFC, IMC, IPC, IECC | 2027 (published 2026) | https://codes-conv.iccsafe.org/content/IBC2027V1.0 ; https://codes-conv.iccsafe.org/content/IFC2027V1.0 |
| ASHRAE 90.4 | 2025 | https://www.ashrae.org/technical-resources/bookstore/datacom-series |
| ASHRAE TC 9.9 Thermal Guidelines | 5th edition, revised and expanded | https://www.ashrae.org/technical-resources/bookstore/datacom-series |
| ASHRAE 188 | 2021 | https://www.ashrae.org/technical-resources/bookstore/ansi-ashrae-standard-188-2021-legionellosis-risk-management-for-building-water-systems |
| TIA-942 | TIA-942-C (2024) | https://tiaonline.org/products-and-services/tia942certification/ansi-tia-942-standard/ |
| BICSI 002 | 2024 | https://www.bicsi.org/standards/available-standards-store/single-purchase/ansi-bicsi-002-the-standard-for-data-center-design |
| OSHA 29 CFR 1926 / 1910 | current eCFR | https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1926 ; https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910 |
| EPA SPCC, 40 CFR 112 | current eCFR (1,320 gal aboveground threshold) | https://www.ecfr.gov/current/title-40/chapter-I/subchapter-D/part-112 |
| FAA 14 CFR Part 77 | current eCFR (Form 7460-1) | https://www.ecfr.gov/current/title-14/chapter-I/subchapter-E/part-77 |
| ADA | 2010 Standards | https://www.ada.gov/law-and-regs/design-standards/2010-stds/ |

The adopted edition is set by each state and city, often one or two cycles behind the latest, so the app's "Confirm
locally" checklist lists what to check with the AHJ. NFPA 780 is not listed (edition not re-verified).

## 11. Delays: public evidence behind the risk register and "How to avoid delays"

| Topic | Public evidence | Source |
|---|---|---|
| Power and grid | 2025 university study: about 76 GW of new load fits on the US grid if it accepts curtailment about 0.25% of the time | https://nicholasinstitute.duke.edu/publications/rethinking-load-growth |
| Community opposition | 2025 tracking report: about $64B of US projects blocked or delayed by local opposition, May 2024 - March 2025 | https://www.datacenterwatch.org/report |
| Equipment supply | US DOE report and 2025 transformer study (US procurement section); lead times in section 5 | see below |
| Capex split (How it works) | 2025 consultancy estimate: about 60% chips and computing hardware, 25% power, cooling and electrical, 15% land, materials and site | https://www.mckinsey.com/industries/technology-media-and-telecommunications/our-insights/the-cost-of-compute-a-7-trillion-dollar-race-to-scale-data-centers |
| Fixes | early utility load study, phased energization, flexible-load agreements, bridging power, factory slot deposits (typically 10-30%), early environmental review, closed-loop or dry cooling, community benefit agreements, labor agreements and prefabrication | 2025-26 trade and industry reporting |

The app's illustrative capex split (50% chips and servers, 15% networking, 20% power, 7.5% cooling, 7.5% facilities)
is consistent with the public 60/25/15 split (chips + networking 65% vs 60%; power + cooling + facilities 35% vs 40%)
and is labelled illustrative.

**Other benchmark URLs.** US EIA weekly retail diesel: https://www.eia.gov/petroleum/gasdiesel/ . US EIA capital cost
and performance assumptions: https://www.eia.gov/outlooks/aeo/assumptions/pdf/elec_cost_perf.pdf . Commissioning about
1.5% of construction: https://www.datacenterknowledge.com/business/getting-the-most-out-of-commissioning-through-best-practices .
AI cluster networking about 10-15% of cluster cost: https://www.amcompute.com/blog/gpu-cluster-networking .

## 12. US procurement: lead times, supply, tariffs and suppliers

This is the only section of the project that names companies. Listed alphabetically for reference; not exhaustive,
not an endorsement; no affiliation. Each supplier has one public source showing it makes that equipment for data
centers or makes it in the US. No rankings, logos or market shares are shown.

**Supply and tariff sources.** US DOE Large Power Transformer Resilience report to Congress (July 2024): 82% of LPTs
imported in 2019 (617 imported vs 137 US-made), US plants about 40% utilized, grain-oriented electrical steel mostly
imported: https://www.energy.gov/sites/default/files/2024-10/EXEC-2022-001242%20-%20Large%20Power%20Transformer%20Resilience%20Report%207-10-24.pdf .
2025 industry study, transformer supply deficits (30% power, 10% distribution):
https://www.woodmac.com/press-releases/power-transformers-and-distribution-transformers-will-face-supply-deficits-of-30-and-10-in-2025 .
Section 232 metals proclamation of 2 Apr 2026 (50% metals, 25% derivatives, temporary 15% for listed industrial
machinery and equipment): https://www.whitehouse.gov/presidential-actions/2026/04/strengthening-actions-taken-to-adjust-imports-of-aluminum-steel-and-copper-into-the-united-states/ ;
amendment of 1 Jun 2026: https://www.whitehouse.gov/presidential-actions/2026/06/further-adjusting-the-tariff-regimes-for-imports-of-aluminum-steel-and-copper-into-the-united-states/ .

| Package | Supplier | What the source shows | Source |
|---|---|---|---|
| Large power transformers | Hitachi Energy | Large power transformer factory, South Boston, Virginia (announced 2025) | https://www.hitachienergy.com/us/en/news-and-events/press-releases/2025/09/hitachi-announces-historic-1-billion-usd-manufacturing-investment-to-power-america-s-energy-future-through-production-of-critical-grid-infrastructure |
| Large power transformers | Hyosung HICO | Large power transformer plant, Memphis, Tennessee; expansions announced 2025 (+50% capacity) | https://www.hyosunghico.com/blog/powering-americas-future-hyosung-hico-expands-memphis-headquarters |
| Large power transformers | Prolec GE | US transformer plant investment, North Carolina | https://www.prolec.energy/news/prolec-ge-invests-an-additional-140-million-in-the-u-s-to-support-north-american-electric-grid-goals/ |
| Large power transformers | Siemens Energy | Large power transformer factory, Charlotte, North Carolina (production from 2027) | https://www.siemens-energy.com/us/en/home/press-releases/siemens_energy_addresses_shortage_US_powertransformers_invests_new_factory.html |
| Large power transformers | Virginia Transformer | Power transformer plant expansion, Rincon, Georgia | https://www.vatransformer.com/expand-georgia-transformer-plant-in-rincon/ |
| MV switchgear | Eaton | UPS made in the Raleigh, North Carolina area; metal-clad MV switchgear; busway | https://www.eaton.com/us/en-us/catalog/medium-voltage-power-distribution-control-systems/vacclad-w-5-15-kv-metal-clad-medium-voltage-switchgear.html |
| MV switchgear | Powell Industries | ANSI metal-clad MV switchgear (Houston, Texas) | https://www.powellind.com/ansi-metal-clad-switchgear |
| MV switchgear | Schneider Electric | US plants for MV equipment (Tennessee) and switchgear (Texas, North Carolina); data center UPS | https://www.se.com/us/en/about-us/newsroom/news/press-releases/Schneider-Electric-Plans-to-Invest-Over-700-million-in-the-U-S-Supporting-Energy-AI-Sectors-and-Job-Growth-67bdeb3ee4475a5955011b6a/ |
| Standby generators | Caterpillar | Lafayette, Indiana large-engine and genset expansion for data center backup power (2024) | https://www.caterpillar.com/en/news/corporate-press-releases/h/lafayette-large-engine-expansion.html |
| Standby generators | Cummins | QSK95 data center generator sets; engines built in Seymour, Indiana | https://www.cummins.com/en-na/news/releases/2020/12/21/cummins-qsk95-diesel-generator-series-reaches-1000th-unit-milestone |
| Standby generators | Rehlko | Diesel generators up to about 4 MW for data centers | https://www.powersystems.rehlko.com/data-center |
| Standby generators | Rolls-Royce (mtu) | Series 4000 data center generator sets, Mankato, Minnesota expansion (2026) | https://www.rolls-royce.com/media/press-releases/2026/09-07-2026-rr-cuts-ribbon-on-new-usd-24m-expansion-in-mankato-minnesota.aspx |
| UPS | Eaton | UPS made in the Raleigh, North Carolina area; metal-clad MV switchgear; busway | https://www.eaton.com/us/en-us/company/news-insights/news-releases/2022/eaton-reinvests-in-north-carolina.html |
| UPS | Mitsubishi Electric Power Products | UPS and switchgear for US data centers (Warrendale, Pennsylvania) | https://www.meppi.com/news/mitsubishi-electric-to-provide-integrated-power-protection-and-it-cooling-solutions-for-us-data-center-applications |
| UPS | Schneider Electric | US plants for MV equipment (Tennessee) and switchgear (Texas, North Carolina); data center UPS | https://www.se.com/us/en/work/products/master-ranges/galaxy/ |
| UPS | Toshiba International | UPS and power electronics made in Houston, Texas | https://toshiba.com/tic/about-us/company-overview/ |
| UPS | Vertiv | Data center UPS and CDUs; US manufacturing sites | https://www.vertiv.com/en-us/products-catalog/critical-power/uninterruptible-power-supplies-ups/liebert-exl-s1/ |
| Busway | Eaton | UPS made in the Raleigh, North Carolina area; metal-clad MV switchgear; busway | https://www.eaton.com/us/en-us/catalog/low-voltage-power-distribution-controls-systems/pow-r-way-III-busway.html |
| Busway | Legrand (Starline) | Track busway for data centers | https://www.legrand.com/datacenter/en/grey-space/busbar-busway/starline-track-busway |
| Chillers and dry coolers | Carrier | Water-cooled centrifugal chiller for data centers | https://www.carrier.com/commercial/en/us/19mv/data-center/ |
| Chillers and dry coolers | Johnson Controls (YORK) | Air-cooled magnetic-bearing chillers for data centers | https://www.york.com/commercial-equipment/chilled-water-systems/air-cooled-chillers/yvam_ch/yvam-air-cooled-magnetic-bearing-centrifugal-chiller |
| Chillers and dry coolers | Modine | US chiller production expansion for data centers (Grenada, Mississippi) | https://investors.modine.com/news/news-details/2025/Modine-Expands-U-S--Chiller-Production-Capacity-to-Serve-Data-Center-Customers/default.aspx |
| Chillers and dry coolers | Munters | Data center cooling factory expansion, Virginia (2025) | https://www.munters.com/en-us/news-media/stories/2025/munters-to-expand-its-data-center-technology-factory-in-virginia/ |
| Chillers and dry coolers | Trane | Data center chillers | https://www.trane.com/commercial/north-america/us/en/products-systems/chillers/data-center-chillers.html |
| CDUs | Flex (JetCool) | Coolant distribution units for AI/HPC; US manufacturing sites | https://investors.flex.com/news/news-details/2025/Flexs-Liquid-Cooling-Business-Expands-Portfolio-with-High-Performance-Coolant-Distribution-Unit-for-AI-and-HPC-Applications/default.aspx |
| CDUs | Motivair (Schneider Electric) | CDUs built in Buffalo, New York | https://www.motivaircorp.com/news/motivair-by-schneider-electric-expands-u-s-manufacturing-footprint/ |
| CDUs | Vertiv | Data center UPS and CDUs; US manufacturing sites | https://www.vertiv.com/en-us/products-catalog/thermal-management/high-density-solutions/vertiv-coolchip-cdu/ |
| Switchboards (LV) | Schneider Electric | US plants for MV equipment (Tennessee) and switchgear (Texas, North Carolina); data center UPS | https://www.se.com/us/en/about-us/newsroom/news/press-releases/Schneider-Electric-Plans-to-Invest-Over-700-million-in-the-U-S-Supporting-Energy-AI-Sectors-and-Job-Growth-67bdeb3ee4475a5955011b6a/ |
| Switchboards (LV) | Siemens | Fort Worth, Texas plant for low-voltage switchboards for AI infrastructure | https://news.siemens.com/en-us/siemens-opens-190m-ft-worth-mfg-hub-ai-infrastructure/ |
| Fiber and optics | AFL | US fiber optic cable manufacturing expansion, South Carolina (2024) | https://www.aflglobal.com/en/company/company-profile/news/2024/afl-announces-a-multi-million-dollar-investment-and-expansion-to-its-us-fiber-optic-cable |
| Fiber and optics | CommScope | US fiber cable manufacturing expansion, Catawba County, North Carolina (2023) | https://www.businesswire.com/news/home/20230726503630/en/CommScope-Announces-Fiber-Cable-Manufacturing-Expansion-in-North-Carolina |
| Fiber and optics | Corning | Optical cable manufacturing expansion, Hickory, North Carolina | https://hickorync.gov/corning-expand-operations-trivium-plans-add-132-jobs-and-invest-170m-2679m |
| Fiber and optics | Prysmian | US optical cable plants (Tennessee, North Carolina) | https://na.prysmian.com/resources/press-releases/prysmian-partners-with-dow-to-advance-production-of-sirocco-microduct-cables |
| Fire pumps | Aurora (Pentair) | UL-listed, FM-approved split-case fire pumps (NFPA 20) | https://www.pentair.com/en-us/flow/aurora-brand-page/aurora-products/aurora-horizontal-split-case-electric-drive-fire-pump-series-912.html |
| Fire pumps | Patterson Pump | UL-listed, FM-approved split-case fire pumps | https://pattersonpumps.com/markets/fire-pumps/horizontal-split-case-fire/ |
| Fire pumps | Peerless Pump | UL/FM split-case fire pumps (NFPA 20) | https://www.peerlesspump.com/products/fire/aef/ |
| Battery energy storage (BESS) | Fluence | Battery storage with US-made cells, modules and enclosures | https://fluenceenergy.com/domestic-content/ |
| Battery energy storage (BESS) | LG Energy Solution Vertech | LFP energy-storage cell production, Holland, Michigan | https://www.canarymedia.com/articles/energy-storage/lg-michigan-lfp-battery-factory |
| Battery energy storage (BESS) | Tesla | Megapack battery storage built in Lathrop, California; data center use | https://www.tesla.com/megapack |

**Left out as unverifiable** (no public source tying the company to the category or to US manufacturing when
checked): a cooling maker whose US production starts only in 2027; a CDU product page that could not be reached; a
multinational with no category-specific US source; two makers whose sources covered other products (for example
1-10 MVA units, not LPTs); US makers of optical transceivers; guessed product URLs that did not resolve.

## 13. Final QA checks (updated December 2026)

| Check | Result | Enforced by |
|---|---|---|
| Every project type x platform (incl. custom) x redundancy x horizon (2 x 9 x 4 x 4 = 288 runs) plus 150 seeded random edge cases (0.5-2,000 MW, 1-50,000 racks, 5-1,500 kW/rack, extreme prices, schedule factors and random ticks) | No exceptions, no NaN or infinite values, no negative cost line, ticked lines = total within $1, schedule range brackets the central case, no negative phase, one-page PDF always 1 page, Markdown, checklist PDF and narrative build | `tests/test_fuzz.py` |
| Tiny sites (1-2 racks) at redundancy N | A redundancy reduction is capped at half of its construction division, so dropping one 3 MW generator from a site that needs one can no longer make a division negative | `tests/test_fuzz.py` |
| Rounding | $M shown to 1 decimal and $M per MW to 2 decimals in the app, PDF and Markdown (e.g. facility 1,397.3 and 13.97), so the per-MW column adds up to the per-MW total | `report._md`, `ui_views._df` |
| Units | Land cost shown as money ($65.5M), not "65,482,510 $"; key design line omits "(0 CDUs)" on air or rear-door designs | `report.val`, `report.key_design_line` |
| One verdict wording | "Verdict" on the first screen, PDF, Markdown and narrative; payback shown once; the narrative uses the price-change input instead of a fixed value | `tests/test_app.py`, `tests/test_dsx_800vdc_coreshell.py` |
| Disclaimer | Once on the first screen, once in the footer, in the Terms of use and in every export; no repeated warnings | `tests/test_app.py::test_first_screen_terms_and_no_nagging` |
| Terms of use | TERMS.md identical to the in-app text and covers every required point | `tests/test_terms.py` |
| Preset totals after QA | 100 MW GB300: $2,367.9M ($23.68M/MW; $6,115.9M all lines) · 10 MW H200: $215.1M ($21.51M/MW; $588.6M; includes the 13% size factor below 20 MW) | `tests/test_round3.py` |
| Future target wording | The horizon is the planning window; the target racks go in earlier, in year 3, 5 or 8 after ready for IT (5, 10, 15-year horizons; editable). Every output says e.g. "a 600 kW/rack target installed in year 5 after ready for IT" | `tests/test_round3.py::test_target_wording_every_horizon` |
| Day-one density vs roadmap | The Future-ready roadmap starts with the selected platform's own day-one density (e.g. GB300 NVL72 about 135 kW/rack, H200 HGX about 42 kW/rack) and labels 40-60 kW as typical enterprise and earlier AI racks | `tests/test_round3.py::test_roadmap_day_one_density` |

## Review fixes (Dec 2026): new methods and their assumptions

| Item | Method | Assumption label | Tests |
|---|---|---|---|
| Phased delivery | Auto phases = ceil(IT MW / 250 MW); each phase scheduled at phase MW; phase k ready for IT = phase 1 + (k - 1) x stagger (default 6 months); escalation mid-point = NTP + phase build / 2 + (N - 1) x stagger / 2 | Phase size and stagger are planning assumptions | `tests/test_review_fixes.py` |
| Monte Carlo risk | 5,000 iterations, fixed seed; base ready-for-IT triangular(low, typical, high); each active risk occurs with an assumed probability, delay triangular(low, low + (high - low)/3, high); pre-construction design/permit/site risks first use the float to the utility date; largest delay in full + 30% of the others; cost = ticked non-IT x triangular(0.90, 1.00, 1.20) + IT x triangular(0.90, 1.00, 1.10) + delay x (0.5% of facility per month + half-year escalation share) | Probabilities, overlap and cost spreads are generic planning assumptions, editable in the app | `tests/test_review_fixes.py` |
| ROI sensitivity | One driver at a time: GPU rate ±20%, utilization ±10 pts, construction ±20%, IT hardware ±20%, power ±25%, rental price change ±6 pts | Ranges are assumptions | `tests/test_review_fixes.py` |
| GB300 rental default | $5.10/GPU-hr, median 3-year reserved price (one basis for every platform, Dec 2026); public contract range $4.62-7.15 | Verified; same basis as every platform | `tests/test_rackready.py`, `tests/test_review_fixes.py` |
| Earned value | PV spread evenly between planned start and finish per ticked cost line; standard SPI, CPI, EAC = BAC / CPI and AC + (BAC - EV) / (CPI x SPI) | Standard formulas | `tests/test_review_fixes.py` |
| Schedule export | MS Project XML and XER; months x 30.4375 days from a user start date; links reproduce the app's months | Check the import in your scheduling tool | `tests/test_review_fixes.py` |

## Round 3 (Dec 2026): delivery method, power architecture, core and shell

| Method | Formula / rule | Basis | Tests |
|---|---|---|---|
| Transformer lead | Planning midpoint 162 weeks; range 128 (Q2 2025 average) to 210 (top of the 2024 published range); RFQ month = need - (chain + buffer) as before | Oct 30, 2026 industry note: waitlists about 162 weeks | `tests/test_dsx_800vdc_coreshell.py` |
| Factory-integrated pods | Pod IT MW = pods x (MW per pod, or racks per pod x kW/rack); clock (a) prepared site = month the power chain is energized (schedule); clock (b) = delivery-to-first-token days / 30.44; first token = (a) + (b). Site-readiness checklist (power, water, cooling plant, network, pads) must be ticked or the result is FAIL. Pod size and price are user inputs only; price is shown on its own, never added to the cost lines | Default 14 days = NVIDIA "as little as 14 days" vendor claim on a prepared site (upper-end) | `tests/test_dsx_800vdc_coreshell.py` |
| Power architecture | AC: I = P_peak / (sqrt3 x V x PF); 800 VDC: I = P_peak / 800 V. Warning when a rack of 500 kW or more stays on AC. No cost adder; optional user $/MW is shown on its own | NVIDIA technical blog, Oct 13, 2025 (800 VDC for 1 MW-class racks, from 2027 with Kyber) | `tests/test_dsx_800vdc_coreshell.py` |
| Core-and-shell check | Full design run at Vera Rubin NVL72 and Kyber NVL144 for the same IT MW; floor q = W / A_footprint, caster = W / 4, CDUs, utility MVA; Pass when the target is within the day-one value. Floor, slab, clear height = must be right now; CDU space and transformer/busway capacity = can be added later if space is reserved. Clear height is not modeled (confirm) | Platform weights and footprints are estimates (see platform table) | `tests/test_dsx_800vdc_coreshell.py` |
| Rack names | Vera Rubin NVL72 (earlier called NVL144); Kyber NVL144 rack with Vera Rubin Ultra (600 kW estimate, 800 VDC); Vera Rubin Ultra NVL576 = eight MGX racks | NVIDIA technical blog, Mar 16, 2026 (Vera Rubin POD). NVIDIA reference architecture: up to 227 kW TDP | `tests/test_dsx_800vdc_coreshell.py` |

## Fact check (Dec 1, 2026)

Primary pages reopened Dec 1, 2026. Corrections made:

| Item | Was | Now | Source |
|---|---|---|---|
| Vera Rubin NVL72 rack | 220 kW, 4,200 lb (609 psf), "announced", "a partner slide shows about 264 kW" | 227 kW TDP, 4,000 lb (580 psf), shipping; 264 kW claim removed (264 kW is the GB300 eight-shelf capacity, 8 x 33 kW) | NVIDIA Vera Rubin NVL72 reference architecture; NVIDIA technical blog, Mar 16, 2026; NVIDIA blog, Dec 1, 2026 |
| 800 VDC citation | Wrong title; "from 2027 with Kyber" | "Building the 800 VDC Ecosystem for Efficient, Scalable AI Factories", Oct 13, 2025; racks beyond 1 MW; Kyber designed for 800 VDC | NVIDIA technical blog |
| DSX POD wording | "delivery to first token" | "delivery to running" in as little as 14 days on a prepared site; seven Vera Rubin racks per container | NVIDIA DSX POD page; NVIDIA blog, Dec 1, 2026 |
| Construction cost index | 7-10% AI premium; 5.5%/yr | US AI-ready about +10%; North America +13% in 2026 (global 6%); 6-10% expected next year | 2026 cost index (Oct 26, 2026) |
| "Liquid cooling adds about 10%" | attributed to the cost outlooks | removed (not in those sources) | - |
| PUE survey | "new large sites 1.44" | 20 MW+ sites 1.44; built in last 5 years 1.48 | 2025 global survey |
| GPU rental trackers | Oct 2026 figures | Dec 1, 2026 index; GB300 on-demand $15-18 | public GPU index, GB300 price page (Nov 30, 2026) |
| LV switchgear lead | 18-54 weeks | 18-50 weeks | maker lead-time guide, Sep 2026 |
| Transformer long end | 180 weeks (assumption) | 210 weeks (top of the published range for large units) | 2024 industry range quoted in the June 2024 national advisory council report |
| IECC 2027 | "2027" | "2027 (ICC release due Dec 2026)" | ICC |
| Utility wait default | 36 months | 54 months for Northern Virginia ("54 months at best") | Oct 30, 2026 industry note |
| Escalation default | 5%/yr | 6%/yr, low end of the 6-10% next-year outlook (North America +13% in 2026) | 2026 cost index |
| Generator lead | 62-110 weeks | 50-110 weeks (1.5-4.5 MW) | 2026 contractor-published slot data |

## Round 4 (Dec 2026): NVIDIA DSX POD delivery option

Off unless the delivery method is "NVIDIA DSX POD". With it off, every preset gives the same totals, schedule,
risks and exports as before (`tests/test_dsx_pod.py` pins the 100 MW and 10 MW totals).

| Method | Formula / rule | Tag and basis | Tests |
|---|---|---|---|
| Sizing | PODs = entered count, or ceil(IT MW / MW per POD) (or ceil(racks / racks per POD)); MW per POD = racks per POD x rack kW unless overridden; racks = PODs x racks per POD | Sourced: 7 Vera Rubin NVL72 racks (504 GPUs) per POD, NVIDIA keynote, Oct 2026; 227 kW TDP, NVIDIA reference architecture | `tests/test_dsx_pod.py` |
| Building shell | - (Div 03-14 excl. 13) x white sf / gross sf | Estimate: the container replaces the white space only; grey space is still built | idem |
| POD pads | PODs x (L + 0.6 m)(W + 0.6 m) x 0.305 m x 1.308 cy/m3 x $1,266/cy, Div 03 | Estimate: ISO 40 ft footprint assumed (not published); $/cy = midpoint of ConcreteToolkit 2026 equipment-pad guide ($2,200-3,800 for 2.37 cy); RSMeans-based state unit cost about $405/cy (older edition) | idem |
| Freight | PODs x miles x $/mile (default 1,400 mi x $10), Div 01 | Estimate: oversize heavy haul $5-15/mile (Logi Transports, 2026); distance assumed | idem |
| Crane | PODs x $8,800 (8 h x $1,100/h, 500 t all-terrain with crew), Div 01 | Estimate: Crane Map rate survey, Nov 2026; one POD set per day assumed | idem |
| Heat rejection | Dry: $0 change (RackReady's liquid-cooled 23 HVAC rate already prices dry/adiabatic coolers; shown: $160/kW x 1.15 x heat). Tower: (tower $/kW - dry $/kW) x heat/IT x IT kW; tower WUE = (3,600 / h_fg) x (1 + 1/(CoC - 1)) x heat/IT | Sourced: Kelvion order >$800M for 5 GW (Oct 7, 2026) = $160/kW; +15% install is the DC Market Insights method (Estimate); towers about $300/ton installed (NREL/ACEEE 2026 cooling study) | idem |
| 800 VDC conversion | Net $/MW IT x IT MW, Div 26. Rectifier power center: $900k delivered - $600k UPS = +$300k/MW. SST: $1.25M + $200k rack storage - $600k UPS - $550k LV = +$300k/MW. Your $/MW replaces it. AC feed: no adder (Confirm) | Estimate from: LP Information (Oct 5, 2026) $600-1,200/kW delivered; SemiAnalysis (May 26, 2026) SST $1.0-1.5M/MW, displaces about $0.55M/MW LV and $0.20M/MW rectifier; Hyper Tech (Oct 30, 2026) rack storage about $200/kW (weakest figure). Conflict: Goldman Sachs via Exencial (Oct 21, 2026) SST $100-350k/MW | idem |
| IT line | Racks x platform rack price + PODs x integration (Input); or PODs x your all-in price; or your $/MW x MW | Sourced range: Morgan Stanley about $7.8M per Vera Rubin NVL72 rack (reported May 21-22, 2026); Bernstein about $9.1M (Jun 2026); RackReady's $8.5M sits inside. Integration: no public price (Input; blank = Incomplete) | idem |
| POD clock | Site ready = max(energization, NTP + conversion lead / 4.345); arrival = NTP + POD lead / 4.345 (Input); start = max(site ready, arrival); first token = start + days / 30.44; last POD = start + (ceil(PODs / per day) - 1 + days) / 30.44 | Claim: NVIDIA "as little as 14 days" delivery to running on a prepared site | idem |
| Ten site checks | 1 site-ready gate; 2 soil bearing q = 28,000 kg x g / pad area + pad self-weight vs allowable (Input); 3 support points (Confirm); 4 cooler yard = heat MW x 17.5 m2/MW vs available (Input); 5 design dry-bulb + approach <= 45 C (Inputs); 6 crane and route >= 28 t (Inputs); 7 800 VDC conversion rating (Confirm); 8 arrival vs site ready (Warn if early); 9 conversion space (Confirm); 10 600 kW next generation per pad (Reserve) | Sourced: 28,000 kg (NVIDIA, via CNBC, Oct 21, 2026); 45 C coolant (NVIDIA). Estimate: 57 kW/m2 plot density (Stefani dry-cooler data) | idem |
| Risks | POD supply (first deliveries early 2027), site-ready interfaces, PODs idle on site (only when they arrive early) | Planning assumptions; default probability 0.25 | idem |


## Benchmark update, QA/QC, regional power waits and spot-checks (1 Dec 2026)

| Item | Old | New | Status | Source (date) |
|---|---|---|---|---|
| Months to utility power | 54 months everywhere | by location: N. Virginia 54; Dallas / Texas 36 (mid-point of 2-4 years); Phoenix 42 (modelled estimate); New York / New Jersey, Dublin, Nordics, Singapore, Mumbai 54 as a flagged placeholder | Virginia verified; Texas secondary; Phoenix estimate; rest unsourced | see section 5 row "Months to utility power" |
| Size factor below 20 MW | flat $/MW from 1 MW to 1 GW | x1.133 below 20 MW (8.5 / 7.5, mid-points of 5-19.9 MW $8-9M/MW vs above 20 MW $7-8M/MW); same ratio below 5 MW (flagged, no public figure); can be switched off | Ratio verified (page re-read 1 Dec 2026); data are 2017-19 projects | https://www.datacenterdynamics.com/en/news/building-scale-hyperscalers-aim-build-6m-mw/ (8 Jul 2020) |
| All-in reconciliation | none | App all-in $/MW (ticked lines, IT excluded) vs the published 2026 average $17.6M/MW (US/Canada, excluding chips/GPUs); tenant items 15% of all-in; Assumptions tab | Average verified; the $8.9-23.3M range is secondary only | https://www.cushmanwakefield.com/en/united-states/insights/data-center-development-cost-guide (3 Sep 2026) |
| Kyber timing | "2H 2027" | "2H 2027; an analyst report (6 Jul 2026) says 2028; NVIDIA: roadmap intact" | Reported, not confirmed | https://www.tomshardware.com/pc-components/gpus/nvidias-kyber-rack-for-rubin-ultra-slips-to-2028 (6 Jul 2026, re-read 1 Dec 2026) |
| Kyber 600 kW | trade press only | NVIDIA's CEO at GTC 2025: "Each rack is 600kW" | Verified as a vendor statement (2025) | https://www.datacenterdynamics.com/en/news/nvidias-rubin-ultra-nvl576-rack-expected-to-be-600kw-coming-second-half-of-2027/ (18 Mar 2025) |
| Diesel | $6.00/gal | $5.02/gal | Verified | EIA, 15 Dec 2026 (see section 9) |
| Codes | IECC "2027 (ICC release due Dec 2026)"; IMC/IPC/IBC/IFC "2027"; IEEE 1584 "2018" | IECC 2027 final Aug 2026, digital 1 Dec 2026, print mid-Jan 2027 (ICC shop); IBC and IFC 2027 first printing Sept 2026; IMC 2027 digital since Aug 2026; IPC 2027 listed in the ICC shop (release date not confirmed); IEEE 1584 AC only; added NFPA 70B-2026, NEC Art. 645, 800 VDC row (Art. 712/480, UL 2877, AHJ), ASHRAE TC 9.9 liquid classes W17-W45 and W+, Tier Standard: Topology (edition year not confirmed) | Re-read 1 Dec 2026: NFPA 70E/30 2027, 101 2027, 855 2026, 75 and 76 2024, 13 2025, 110/111/20/2001 2025, 37 2024, 22 2023, ASHRAE 90.4-2025, TIA-942-C (May 2024), BICSI 002-2024 | https://www.nfpa.org/codes-and-standards/nfpa-70b-standard-development/70b ; https://shop.iccsafe.org/2027-international-energy-conservation-coder.html ; https://www.nfpa.org/product/nfpa-70e-standard-for-electrical-safety-in-the-workplace/p0070ecode/nfpa-70e-2027/70e27 ; publisher pages |
| Disclaimer | in terms and report footer | also in the codes note: early planning reference only, not engineering or code advice | | codes.py |

Still unverified: the 210-week transformer high and the $8.9-23.3M/MW range (secondary sources only); Vera Rubin
price and rental rate; Kyber weight, price and rental rate; POD price; gross sf per MW; Northern Virginia power price
$0.085/kWh; the Texas wait (secondary page for the ASHRAE framework); Phoenix (modelled); five locations without a
sourced wait; Tier Standard edition year; IPC 2027 release date; NFPA 72 2025 (search summary only).

## Round 5 (Dec 2026): corrections

| Item | Before | After | Basis |
|---|---|---|---|
| Monte Carlo contingency | Pricing spread applied to all ticked non-IT lines, including the planning contingency line | Planning contingency removed from the simulated base; spread and delay cost replace it | Method fix (no double count). Deterministic totals are unchanged |
| 5-year rack text | "about 230 kW" | Vera Rubin NVL72 class (earlier NVL144), 227 kW/rack, shipping | NVIDIA naming change, GTC Mar 2026; fact check of Dec 1, 2026 above |
| Kyber / Rubin Ultra timing | "2H 2027" alone in some texts | NVIDIA's announced 2H 2027 always shown next to the reported 2028 slip; NVIDIA says the roadmap is intact | CNBC, Jul 6, 2026, citing an analyst report. NVIDIA blog, Mar 16, 2026: Kyber NVL144 name, NVL576 = eight racks. GPU count still taken as 576 dies, labelled |
| Large generators lead time | "62-110 weeks" in narrative/source text | 50-110 weeks (matches the long-lead table) | Fact check of Dec 1, 2026 |
| Large power transformers | 162 weeks (already) | Basis text cites the Oct 30, 2026 industry note | Industry note "Speed to power", Oct 30, 2026 (full citation in sources_named.py) |
| Dry / adiabatic coolers | Shared chiller range, no note | Same range, labelled as an assumption (no separate public survey) | Assumption, labelled |
| 1 GW preset | none | 1,000 MW IT, GB300 NVL72, N. Virginia, 10-year horizon, 4 phases | New preset |

## Round 6 (Dec 2026): independent review fixes

| Item | Before | After | Basis |
|---|---|---|---|
| Cloud operations overhead | Year-1 amount every year | Same % of each year's revenue | Method fix: the input is defined as % of revenue |
| Bridging-power risks in the Monte Carlo | Always in the run (no float) | In the run only when on-site or bridging power is ticked | Method fix: without bridging, ready for IT already waits for the utility date |
| Invalid engine inputs | Crash or negative cost | Plain ValueError | Validation |
| Sample narrative | Retrofit-later present cost $1.25B | $1.26B (hand edit, disclosed in the file) | Follows the overhead fix |

Open judgement calls (not changed) are listed in docs/EXPERT_REVIEW.md.

## 3D campus view (digital twin, phase 1, Dec 2026)

The 🏙️ 3D campus tab draws the campus from the engine's own outputs (`twin.py`); it sizes and prices nothing.
Label on screen: "Schematic layout, not to scale". Tests: `tests/test_twin.py`.

| Drawn element | Count from | Footprint from | Tag |
| --- | --- | --- | --- |
| Racks | `design.racks` (stick-built) or DSX POD sizing `pods x 7` | Platform rack width x depth (`platforms.py` rack_w_m, rack_d_m; Vera Rubin uses the GB300 footprint, see section 1) | Model count; platform footprint (Vera Rubin assumed equal to GB300) |
| Rows | ceil(racks / 10), the busway row of the design calc (`design.py` racks_per_row) | Rack footprints placed side by side; row spacing stretched so the hall area equals the model's white space | Model |
| Data hall (white space) | 1 zone | `white_sf` = racks x white space per rack (platform figure) | Model; split into separate halls is In development |
| Building | 1 | `gross_sf` (single storey); with DSX POD, gross less white space (the POD replaces that shell, as in the DSX cost build-up) | Model |
| Coolant distribution units | `cdus` | Glyph size illustrative | Model count; placement schematic (DSX: where they sit is not stated by NVIDIA) |
| Medium-to-low voltage transformers | `unit_subs_it + unit_subs_mech` | Glyph size illustrative | Model count |
| Battery backup modules | `ups_modules` (not drawn with a DSX POD on 800 VDC, where the conversion replaces them, matching the cost credit) | Glyph size illustrative | Model count |
| Main transformers, medium-voltage switchgear | `main_tx`; one switchgear lineup per main transformer (design calc note) | Glyph size illustrative | Model count |
| Electrical yard | 1 | utility MVA x 300 sf per MVA (`design.py` yard_sf_per_mva, the land calc allowance) | Model planning allowance, not a published dimension |
| Standby generators, generator yard | `gens` | generators x 1,200 sf (`yard_sf_per_gen`) | Model count; planning allowance |
| Heat-rejection yard | 1 | MW of design-day heat x 300 sf (`yard_sf_per_mw_reject`) | Model planning allowance |
| Dry coolers or cooling towers | Type follows the design (liquid-cooled: dry coolers in the yard; air: towers; DSX tower option) | Number of units not modeled | In development |
| Cooling plant (chillers for the air-side heat) | Not modeled | Not modeled | In development |
| 800-volt DC conversion (DSX POD) | 1 zone | No public footprint (DSX check 9) | In development |
| DSX PODs and pads | DSX sizing `pods` | 12.19 x 2.44 m, ISO 40 ft container (`dsx_pod.POD_L_M, POD_W_M`, estimate, not published); pad overhang 0.3 m | Model count; footprint estimate |
| Site boundary | 1 | `land_acres` (footprint + yards over 35% coverage) | Model |

Schematic only: positions, spacing between rows, PODs and yards, all heights, and equipment glyph sizes.

### OpenUSD download (3D model file)

The **Download 3D model (OpenUSD)** button (`twin_usd.py`) writes the same scene as the 3D view, so nothing new is sized or priced.
Text OpenUSD (`.usda`), Z up, metres. One group per equipment type, one cube per drawn item; the count, the source of each
size and the status ("From the model" or "In development") are stored on each group as custom data, the "Schematic layout,
not to scale" label is in the file notes and the root prim's display name. Library: `usd-core` (Pixar OpenUSD, PyPI,
wheels for Python 3.11 to 3.14 on Linux x86-64; the requirement is skipped on older Python so the app still starts and the
button is hidden). Tests: `tests/test_twin_usd.py` (builds, counts equal the engine and the 3D view, labels present, deterministic).
With DSX POD selected (scope review, 5 Dec 2026) the file also carries the DSX POD scope table as root custom data
(`rackready:dsx_scope`: item | inside the POD or site | NVIDIA basis); each group's status is "In development",
"Per announced reference" (the coolant distribution units kept as site equipment) or "From the model"; there is no
UPS group on an 800 VDC feed, and the racks read 100% liquid-cooled.


## Round 8 (21 Dec 2026): New 2027 technologies, 2027 energy & grid reality, 2027 codes, and QA/QC fixes

### New technologies: verified public capital costs (new_tech.py)
Primary basis for power-generation and storage capital costs: **U.S. Energy Information Administration (EIA), _Assumptions to the Annual Energy Outlook 2026: Electricity Market Module_, Table 3 (April 2026, 2025$/kW overnight capital cost before regional multipliers, financing, or tax credits)** — https://www.eia.gov/outlooks/aeo/assumptions/pdf/EMM_Assumptions.pdf. Note that AEO2026 Table 3 already incorporates ~+40% simple-cycle and ~+20% combined-cycle upward revisions based on the Brattle Group / Sargent & Lundy PJM CONE supply-shortage study. All ballparks in `new_tech.py` are informational only and NEVER added to the project total.

| Technology | Verified public price (2025$/kW) | Fixed / Var O&M | Lead time & status | Source (date) |
|---|---|---|---|---|
| Solid-oxide fuel cells (with 800V DC option) | $8,287/kW overnight ($7,818 base × 1.06 tech optimism, 10 MW ref) | $37.77/kW-yr / $0.72/MWh | Months to ~1 yr modular behind-the-meter (3 yr central-station ref); Commercial 2027 bridge | EIA AEO2026 EMM Table 3 (Apr 2026); Bloom Energy 800V DC press release (2026): https://investor.bloomenergy.com/press-releases/press-release-details/2026/Bloom-Energys-800V-DC-Native-Power-Can-Cut-Billions-from-AI-Data-Center-Costs-Reduce-Power-Use-and-Eliminate-Need-for-Transformers/default.aspx |
| Heavy-frame natural gas turbines (CC / SC) | $1,086/kW combined-cycle single-shaft ($1,032 multi-shaft); $1,158/kW simple-cycle industrial frame | CC $16.23/kW-yr / $3.49/MWh; SC $7.18/kW-yr / $4.17/MWh | 4-5+ yrs from order (2029-2031 factory slots); Backlogged | EIA AEO2026 EMM Table 3 (Apr 2026) |
| Aeroderivative gas turbines | $2,275/kW overnight (211 MW ref) | $9.99/kW-yr / $5.97/MWh | ~18-24 months (2 yr EIA ref); Commercial 2027 bridge | EIA AEO2026 EMM Table 3 (Apr 2026) |
| Utility-scale battery storage (4-hr Li-ion) | $1,521/kW overnight ($380/kWh for 4-hr, 150 MW ref) | $41.84/kW-yr / $0.00/MWh | ~12 months (1 yr EIA ref); Commercial | EIA AEO2026 EMM Table 3 (Apr 2026) |
| Small modular nuclear reactors (SMRs) | $9,831/kW overnight ($8,937 base × 1.10 FOAK factor, 480 MW ref) | $127.62/kW-yr / $3.32/MWh | 6-yr build, earliest ~2031+; Under research (2030s) | EIA AEO2026 EMM Table 3 (Apr 2026); https://research.contrary.com/cutting-edges/2026/small-modular-reactors-wont-be-factor-until-2030s |
| 800-volt DC & solid-state transformers | In development | n/a | Q2 2027 power center target; NEC 2029 expected | Existing app verification (UL 2877 Sep 2026; NVIDIA 800 VDC roadmap) |
| Two-phase liquid & immersion cooling | Under research | n/a | Vendor-specific; >250-600 kW/rack | No consistent public $/MW benchmark; kept Under research |
| NVIDIA DSX POD / Kyber NVL144 | In development / Under research | n/a | Early 2027 POD target (14-day install at prepared site) / 2H 2027 Kyber roadmap | Existing NVIDIA DSX & Kyber verification (Dec 2026) |

### 2027 energy & grid reality + optional +1.5c/kWh stress test
- **PJM capacity auctions:** $333.44/MW-day for 2027/28 (https://www.prnewswire.com/news-releases/pjm-auction-procures-134-479-mw-of-generation-resources-302645185.html) and $325.00/MW-day for 2028/29 with a 6,831 MW shortfall (https://www.prnewswire.com/news-releases/pjm-capacity-auction-procures-138-318-mw-of-generation-resources-as-work-continues-to-address-growing-electricity-demand-302825613.html) -> ~$15.4M-$15.8M/yr (~1.4c/kWh) for 100 MW IT.
- **EIA 2027 industrial electricity forecast:** 9.16c/kWh (8 Dec 2026): https://www.eia.gov/outlooks/steo/report/elec_coal_renew.php
- **2027 large-load tariffs (effective 1 Jan 2027):** Dominion Virginia Schedule GS-5 (14-yr term, 85% minimum demand floor, $1.5M/MVA collateral: https://westhighlandresearch.com/research/dominion-gs5-who-pays-if-load-falls-short/) and AEP Ohio Schedule DCT (https://dam.assets.ohio.gov/image/upload/puco.ohio.gov/empliibrary/files/docketing/tariffs/Electric/Ohio%20Power%20dba%20AEP%20Ohio/PUCO%2022.pdf).
- **Grid reliability & curtailment:** ERCOT Market Notice M-E121826-01 (18 Dec 2026: https://www.ercot.com/services/comm/mkt_notices/M-E121826-01) and NERC Winter Reliability Assessment (18 Nov 2026: https://www.nerc.com/newsroom/increasing-demand-and-el-nino-challenge-winter-grid-reliability).
- **2027 codes:** 2027 IBC/IFC Group F-1 classification (https://www.iccsafe.org/wp-content/uploads/bsj/THE-2027-INTERNATIONAL-CODES_-KEY-UPDATES.pdf) and ANSI/TIA-942 AI Addendum targeted mid-2027 (https://tiaonline.org/news/tia-advances-ai-ready-data-centers-with-new-ansi-tia-942-addendum-global-certification-leadership-and-expanded-industry-quality-initiative/).
- **QA/QC fixes:** Excel Monte Carlo exports renamed from `P50`/`P80` (`Risk P50 P80`) to `Likely`/`Cautious` (`Risk Likely Cautious`), `engine.SOURCES_CHECKED` updated to `21 December 2026`, and line 683 diesel row corrected from `$5.47/gal` to `$5.02/gal`.
