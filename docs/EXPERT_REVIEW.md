# RackReady AI: independent expert review (Round 6, Dec 2, 2026)

Scope: branch `feature/dsx-pod` after merging current `main` (8888118). Method:
- Fresh code reading of engine, design, buildcx, risk_mc, evm, dsx_pod, delivery, platforms, app and ui_views.
- An edge-input sweep (`/workspace/rackready-research/fuzz.py`):
  - every platform × tier × location (256 cases);
  - 0.1 to 5,000 MW across every horizon;
  - zero and negative MW and racks;
  - extreme contingency, escalation, utilisation, years, GPU price and power price;
  - DSX with and without the vendor inputs at 0.5, 10, 100 and 1,000 MW;
  - with full report, PDF, tables and Monte Carlo for each.
- AppTest on every tab: default, 10 MW, 1 GW, DSX incomplete and DSX complete.

Severity: **High** = wrong number or crash a user can reach; **Medium** = misleading result or missing guard;
**Low** = polish; **Judgement** = needs Kosha's call or a source (all resolved in Round 7, see the end).

## 1. Cost estimator
| # | Sev | Finding | Evidence | Fix |
|---|---|---|---|---|
| C1 | OK | Contingency applied once in the estimate | The basis holds 4%; adj = base/1.13 × (cont − 4%); 100 MW carve contingency $135.7M = 8% | none |
| C2 | OK | Escalation | (facility + owner) × ((1+e)^(midpoint/12) − 1); midpoint = NTP + build/2 | none |
| C3 | Judgement | App all-in $23.7M/MW vs published 2026 average $17.6M/MW (+35%) | Reconciliation table; the app prices a liquid-cooled 135 kW design with 8% contingency and escalation | Shown in Assumptions; no change → **Resolved in Round 7 (item 8)** |
| C4 | Judgement | Above 1 GW, $/MW rises ($25.1M at 1 GW, $26.6M at 2 GW, $31.5M at 5 GW) | Sweep; later phases escalate to later midpoints | Correct per method; decide whether to add a scale credit (needs a source) → **Resolved in Round 7 (item 8)** |
| C5 | Judgement | Accuracy shown as ±30–50% with no class label | Tests forbid naming the class; the range sits roughly between the two earliest standard classes | Keep |
| C6 | Low | "MV/LV transformers + switchboards" change priced at a fixed $450k each in code | engine.greenfield_cost | List: needs a cited unit price → **Resolved in Round 7 (item 9)** |

## 2. Scheduler / project controls
| # | Sev | Finding | Evidence | Fix |
|---|---|---|---|---|
| S1 | **High** | Monte Carlo let bridging-power risks (gas supply, turbine availability, p = 0.3 each, 3–18 / 3–12 mo, no float) push ready for IT even when no on-site or bridging power is planned. Without bridging, the date already waits for the utility, so these cannot move it | risk_mc.POWER_DATE_RISKS; on-site line unticked by default | **Fixed**: left out of the run unless on-site power is ticked (still in the register, step text explains). 100 MW RFI P50 76.0 → 73.6 mo |
| S2 | OK | EVM formulas | PV, EV, SV, CV, SPI, CPI, EAC = BAC/CPI, EAC(CPI×SPI), ETC, VAC, TCPI all standard | none |
| S3 | Medium | A negative actual cost was accepted and gave a negative CPI | evm.compute | **Fixed**: clamped at 0, with a test |
| S4 | Judgement | MC P50 ready-for-IT (73.6 mo) is ~14 months past the deterministic 59.8 | Default probabilities (utility 0.4, transmission 0.3 at 6–36 mo) | Generic workshop values, editable in the app; Kosha to confirm → **Resolved in Round 7 (item 5)** |
| S5 | Judgement | Sites from 0.5 to 5 MW in N. Virginia inherit the 54-month regional grid wait | Sweep: 1 MW → ready 57–58 mo | No public small-load figure; the user can type months. Possible future: scale the wait with MW → **Resolved in Round 7 (item 6)** |

## 3. Electrical
| # | Sev | Finding | Evidence | Fix |
|---|---|---|---|---|
| E1 | OK | Service sizing | 100 MW: P_fac 129.1 MW × 1.15 = 148.5 MW / 0.95 = 156 MVA | none |
| E2 | OK | Generators | 129.1 MW / 3 MW = 44 running + 6 (one per 8) = 50; 3.75 MVA at 0.8 pf | none |
| E3 | OK | Rack current and busway | 155 kW / (√3 × 415 × 0.99) = 218 A; ×1.25 continuous | none |
| E4 | OK | 54 V busbar and 800 VDC | 155 kW / 54 V = 2,870 A; 10 × 155 kW / 800 V = 1,938 A per row | none |
| E5 | Judgement | UPS N+1 = one spare per 4 modules (129 modules for 103 MW) is conservative versus one per block | design.DEFAULTS["ups_group"] = 4 | Keep (labelled); engineer's call → **Resolved in Round 7 (item 11)** |

## 4. Mechanical / cooling
| # | Sev | Finding | Evidence | Fix |
|---|---|---|---|---|
| M1 | OK | Flows | TCS 90 MW / (1017 × 3.93 × 10) = 2.25 m³/s; facility water 2.16 m³/s; 30,024 tons = 105.6 MW / 3.517 | none |
| M2 | OK | PUE 1.20 for direct-to-chip | 1 + 0.13 cooling + 0.015 distribution + 0.025 house + UPS losses | none |
| M3 | Judgement | Dry coolers and the same PUE are used in every location, including hot climates (Phoenix, Singapore, Mumbai) | cool_avg has no climate input | Needs sourced design dry-bulb data; DSX check 5 already asks for it → **Resolved in Round 7 (item 4)** |
| M4 | Judgement | Heat-rejection yard 300 sf/MW (≈28 m²/MW) in the generic design vs 17.5 m²/MW in the DSX check | design.DEFAULTS vs dsx_pod | Both are labelled assumptions; pick one basis → **Resolved in Round 7 (item 7)** |

## 5. Structural / civil / core and shell
| # | Sev | Finding | Evidence | Fix |
|---|---|---|---|---|
| T1 | OK | GB300 rack footprint pressure 507 psf exceeds the 250 psf rating and is flagged (slab on grade or heavy slab) | design.rack_psf note | none |
| T2 | OK | Future targets fail floor and caster checks (Vera Rubin 580 psf, Kyber 8.9 kN) and are tagged "must be right now" | delivery.core_shell | none |
| T3 | Judgement | Clear height and seismic are not modelled ("Confirm") | core_shell rows | Needs rack heights / site seismic data → **Resolved in Round 7 (item 10)** |
| T4 | Judgement | Site 26 acres for 100 MW (35% coverage, single storey) is tight against many campuses | design site_coverage | Assumption, editable in code only → **Resolved in Round 7 (item 10)** |

## 6. Operations and commissioning
| # | Sev | Finding | Evidence | Fix |
|---|---|---|---|---|
| O1 | OK | L1–L5 sequence, IST, load banks, hard stop before IT | Build tab | none |
| O2 | Judgement | Commissioning at 100 MW takes ~3.8 months (cx start 55.9 → ready 59.8) | schedule | Plausible for a single phase; confirm with a CxA |
| O3 | OK | Staffing 58 FTE at 100 MW | base + per-MW rule | none |

## 7. Finance
| # | Sev | Finding | Evidence | Fix |
|---|---|---|---|---|
| F1 | **High** | Cloud operations overhead is labelled "% of revenue" but was held at its year-1 amount while rental prices fall each year, overstating cost in later years (also in the future-path margin) | engine._revenue_flows / _margin_in_year | **Fixed**: overhead follows each year's revenue. 100 MW NPV $2.166B → $2.469B, payback 3.90 → 3.79 yr; 1 GW payback 5.76 → 3.90 yr (it now pays back before the year-5 refresh) |
| F2 | Low | Home "Payback" did not say where it counts from | ui_views.summary | **Fixed**: "after ready for IT" |
| F3 | Judgement | Cash flows start at ready for IT: year 0 = all capex, so the 4–5 years of construction spend carry no time cost; pre-tax; no depreciation; no IRR | engine._economics; method caption states it | Decide whether to add a construction-period S-curve and tax → **Resolved in Round 7 (item 3)** |
| F4 | Judgement | Rental price resets to the year-1 level at each 5-year refresh | _revenue_flows | Assumption; labelled |

## 8. NVIDIA platform accuracy
| # | Sev | Finding | Evidence | Fix |
|---|---|---|---|---|
| N1 | OK | Names: GB300 NVL72, Vera Rubin NVL72 (earlier NVL144), Kyber NVL144, NVL576 = 8 racks, DSX POD = 7 racks | platforms, dsx_pod, VERIFICATION | none |
| N2 | Judgement | GB200 rate $11.90/GPU-hr (large-cloud list) is double GB300 $5.90 (contract range $4.62–7.15), so the older rack looks more profitable | platforms gpu_hr; sourced to different price types | Use one price type across platforms (needs a sourced GB200 contract rate) → **Resolved in Round 7 (item 1)** |
| N3 | Judgement | Vera Rubin $9.00/GPU-hr and $8.5M/rack are estimates; 100 MW VR NPV is negative ($−182M, DSX) | platforms | Labelled estimates; confirm with market data → **Resolved in Round 7 (item 2)** |
| N4 | Judgement | Kyber counted as 576 dies at $3.00/die (VR works out to $4.50/die) | platforms | Labelled; align per-die rates when sourced → **Resolved in Round 7 (item 1-2)** |

## 9. UX / product
| # | Sev | Finding | Evidence | Fix |
|---|---|---|---|---|
| U1 | OK | Each tab has a headline, 3–4 metrics, one callout and one main view; the detail is collapsed | AppTest, screenshots | none |
| U2 | OK | DSX incomplete state is friendly and names the 2 missing inputs; the complete state renders | new AppTest | none |
| U3 | Low | Reruns rebuild the PDF, Excel and markdown each time (~0.55 s of a ~0.9 s rerun) | timing | Judgement: cache or build on click → **Resolved in Round 7 (item 12)** |
| U4 | OK | Widgets bound inputs (MW ≥ 0.5, racks ≥ 1) | app.py | none |

## 10. Software / security / reliability
| # | Sev | Finding | Evidence | Fix |
|---|---|---|---|---|
| W1 | Medium | The engine API accepted 0 or negative MW, 0 racks, out-of-range utilisation/contingency or years < 1, which crashed (ZeroDivisionError) or gave a negative cost | fuzz: mw0, racks0, mw-5 | **Fixed**: `validate()` raises plain ValueErrors, which the app shows as a clear error; 6 tests |
| W2 | Low | `numpy>=1.26` had no upper bound | requirements.txt | **Fixed**: `<3` |
| W3 | OK | Secrets: `.streamlit/secrets.toml` is gitignored and not tracked; the key field is type=password; the key is never printed | git ls-files, grep | none |
| W4 | Info | Fit-out code path (feature-flagged off) fails in Monte Carlo (`KeyError: 'design'`) | fuzz | Not reachable in the app; fix before re-enabling fit-out → **Resolved in Round 7 (item 13)** |
| W5 | Judgement | No st.cache_data; CI Python 3.12 vs local 3.13; no pinned runtime for Streamlit Cloud | app.py, workflow | Optional → **Resolved in Round 7 (item 12)** |

## Edge sweep result
- 0 crashes across 256 platform × tier × location cases, 52 size × horizon cases and 20 DSX cases.
- The only failures were invalid inputs, which now raise clear errors, and the disabled fit-out path.

## Headline numbers (before = 8888118, after = this round)
**Before**

| Case | Total | $/MW | Ready for IT | Payback | NPV | MC cost P50 / P80 | MC RFI P50 / P80 |
|---|---|---|---|---|---|---|---|
| 10 MW | $215.1M | $21.51M | 25–38 months | 3.15 yr | $379M | $221M / $235M | 38.7 / 46.9 mo |
| 100 MW | $2,367.9M | $23.68M | 59–62 months | 3.90 yr | $2,166M | $2,533M / $2,711M | 76.0 / 83.9 mo |
| 1 GW | $25,100.4M | $25.10M | 61–64 months | 5.76 yr | $20,285M | $26,809M / $28,640M | 77.7 / 85.6 mo |
| DSX 100 MW (no vendor inputs) | $2,661.1M | $26.58M | 59–62 months | 7.62 yr | $-457M | $2,857M / $3,057M | 76.3 / 84.3 mo |

**After**

| Case | Total | $/MW | Ready for IT | Payback | NPV | MC cost P50 / P80 | MC RFI P50 / P80 |
|---|---|---|---|---|---|---|---|
| 10 MW | $215.1M | $21.51M | 25–38 months | 3.08 yr | $413M | $221M / $235M | 38.7 / 46.9 mo |
| 100 MW | $2,367.9M | $23.68M | 59–62 months | 3.79 yr | $2,469M | $2,498M / $2,675M | 73.6 / 82.3 mo |
| 1 GW | $25,100.4M | $25.10M | 61–64 months | 3.90 yr | $23,321M | $26,446M / $28,272M | 75.3 / 84.0 mo |
| DSX 100 MW (no vendor inputs) | $2,661.1M | $26.58M | 59–62 months | 7.41 yr | $-182M | $2,816M / $3,021M | 74.0 / 82.6 mo |

Tests: 237 passed (11 new in tests/test_expert_review.py).


## Round 7 (Dec 2, 2026): judgement calls resolved

Each item below is fixed with a cited source, or turned into a labelled input or documented assumption where no
source exists. Full citations and links: docs/VERIFICATION.md, "Round 7". Tests: tests/test_round7.py.

| # | Review ids | What changed | Source / basis |
|---|---|---|---|
| 1 | N2, N4 | One GPU rate basis: 3-year contract / reserved $ per GPU package-hour for every platform; Kyber counted as 144 packages (not 576 dies); optional on-demand list toggle; your own rate still overrides | GPU price trackers (Dec 2026) and one seller's reserved GB200/GB300 list; GB200 $5.45 is derived (Estimate) |
| 2 | N3 | Kyber rack $41.6M (was $21M); Vera Rubin $8.5M kept inside the $7.8-9.1M analyst range; Vera Rubin, Kyber and ASIC rates by capex parity with GB300 ($12.54, $30.68, $2.66) | Analyst estimates (Aug 2026 and earlier); parity method labelled Estimate |
| 3 | F3 | Construction-period draws from construction start, 21% federal tax, straight-line depreciation (non-IT 39 years, IT 5 years), losses carried forward, after-tax NPV, IRR (after and pre tax), payback from construction start. Headline pre-tax NPV and payback kept so earlier numbers stay comparable | 26 U.S.C. 11(b) and 172; IRS Publication 946. Draw shape and timing: Assumption |
| 4 | M3 | Heat rejection by location: ASHRAE 2021 design dry-bulb (n=20-year extreme default, 0.4% option), 45 C supply less 9 K approach = 36 C dry limit, adiabatic (70% effective) then trim chillers; WUE from adiabatic water on hours above the limit; DSX check 5 now defaults to the same data | ASHRAE 2021; 45 C chiller-hours analysis (4 K CDU + 5 K cooler); adiabatic pad test (74% at 600 fpm); dry-cooler datasheet airflow |
| 5 | S4 | Probabilities scaled by 0.232 so the 100 MW reference is more than 3 months late in 40% of runs; P50 gap vs the deterministic date shown and split into schedule-range skew and risk delay | Satellite-imagery study (nearly 40% of 2026 projects > 3 months late); pipeline outlook (30-50% delayed) |
| 6 | S5 | Under 20 MW, months to power use distribution-service bands (6.5 / 13 / 22 months) +75% in constrained markets, capped at the regional figure | 2026 interconnection planning ranges by service size |
| 7 | M4 | One cooler-yard basis (17.5 m2/MW = 188 sf/MW) in every design and the DSX check | Cooler maker's 57 kW/m2 (Estimate) |
| 8 | C3, C4 | Reconciliation bridge from the platform base rate to the app $/MW, line by line; >1 GW rise traced to escalation at later phase mid-points (checked correct, not changed) | Method |
| 9 | C6 | Unit substation priced at $254k (equipment midpoint of 2026 transformer and switchboard list prices) and made an input | New-equipment listings (Dec 2026) |
| 10 | T3, T4 | Core and shell: clear height vs 4.5 m, seismic design category (ASCE 7-16 Table 11.6-1), site area vs land needed; each is "Enter" until typed | Engineering guide for 100 kW+ racks; ASCE 7-16 |
| 11 | E5 | N+1 defined as one spare per paralleled UPS system; block size (default 4) is an input | UPS configuration white paper (parallel redundant) |
| 12 | U3, W5 | Streamlit cache on the model run and Monte Carlo; Python pinned to 3.12 (runtime.txt, .python-version), same as CI | Engineering |
| 13 | W4 | Fit-out risk run fixed (uses the future-ready case); fit-out stays hidden behind the feature flag | Fix |

### Headline numbers, before (c2f167e) and after Round 7

Payback and NPV columns keep the earlier basis (pre-tax, investment at ready for IT). "IRR pre-tax (old basis)" is
computed on those same yearly flows for comparison; the after-tax columns are new.

**Before**

| Case | Total | $/MW | Ready for IT | Payback (pre-tax, from RFI) | NPV (pre-tax, at RFI) | IRR pre-tax (old basis) | After-tax NPV @NTP | After-tax IRR | Payback from NTP | MC cost P50/P80 | MC RFI P50/P80 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 MW | $215.1M | $21.51M | 25–38 months | 3.08 yr | $413M | 23.9% | n/a | n/a | n/a | $221M / $235M | 38.7 / 46.9 mo |
| 100 MW | $2,367.9M | $23.68M | 59–62 months | 3.79 yr | $2,469M | 17.4% | n/a | n/a | n/a | $2,498M / $2,675M | 73.6 / 82.3 mo |
| 1 GW | $25,100.4M | $25.10M | 61–64 months | 3.90 yr | $23,321M | 16.7% | n/a | n/a | n/a | $26,446M / $28,272M | 75.3 / 84.0 mo |
| DSX 100 MW (no vendor inputs) | $2,661.1M | $26.58M | 59–62 months | 7.41 yr | $-182M | 7.4% | n/a | n/a | n/a | $2,816M / $3,021M | 74.0 / 82.6 mo |

**After**

| Case | Total | $/MW | Ready for IT | Payback (pre-tax, from RFI) | NPV (pre-tax, at RFI) | IRR pre-tax (old basis) | After-tax NPV @NTP | After-tax IRR | Payback from NTP | MC cost P50/P80 | MC RFI P50/P80 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 MW | $215.0M | $21.50M | 25–38 months | 3.08 yr | $413M | 23.9% | $212M | 16.2% | 5.46 yr | $211M / $225M | 32.9 / 36.2 mo |
| 100 MW | $2,365.9M | $23.66M | 59–62 months | 3.79 yr | $2,473M | 17.4% | $474M | 9.7% | 10.26 yr | $2,345M / $2,506M | 62.1 / 65.0 mo |
| 1 GW | $25,080.7M | $25.08M | 61–64 months | 3.90 yr | $23,360M | 16.7% | $4,743M | 9.8% | 10.50 yr | $24,914M / $26,605M | 63.8 / 66.7 mo |
| DSX 100 MW (no vendor inputs) | $2,659.2M | $26.56M | 59–62 months | 3.51 yr | $3,700M | 19.5% | $1,044M | 11.1% | 9.98 yr | $2,638M / $2,822M | 62.4 / 65.4 mo |

Why they moved:
- Totals: the single cooler-yard basis trims land (100 MW -$2.0M).
- DSX (Vera Rubin): payback and NPV swing because the rate moved from an unsourced $9.00 to the capex-parity $12.54
  (same return per dollar of rack as GB300).
- Monte Carlo: calibrated probabilities bring P50 ready for IT to about 2-3 months after the deterministic date
  (was about 14 months).
- After-tax NPV from construction start is far below the pre-tax NPV at ready for IT. This is because:
  - about 4 years of waiting for power are now discounted;
  - tax is now included;
  - pre-tax at ready for IT is the old comparable basis.

Not sourced (labelled assumptions):
- draw shape and timing;
- the 5 K cooler approach;
- climate-dependent fan energy (so PUE moves only with trim chillers);
- pad bleed-off;
- per-risk probabilities (only their aggregate is calibrated);
- UPS block size;
- capex-parity rates where no rental market exists;
- state income tax.
