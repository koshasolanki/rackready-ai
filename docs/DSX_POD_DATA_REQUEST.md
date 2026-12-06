# NVIDIA DSX POD: information still needed (2 December 2026)

RackReady AI prices a DSX POD option, but several numbers have no public figure yet. Until a real figure comes in,
the app shows **"In development"** for DSX POD total cost, payback, value and first-computing date (with default
inputs), and leaves those items out of totals and headlines. This list is what to ask for. Each answer goes straight
into the app's DSX POD inputs or replaces a constant in `dsx_pod.py`.

Status: **Verified** = read on NVIDIA's own material. **Sourced** = a public figure from a press or analyst report.
**Estimate** = worked out with the method shown in the app. **In development** = no figure; not counted.

"Who to ask" is a best guess. Ask NVIDIA which partner builds and integrates your PODs. Schneider Electric publishes a
DSX-ready modular reference design. Other power and cooling makers (for example Vertiv or Eaton) may also have
designs, but this has not been checked.

## Top priority (these unlock the headline numbers)

| # | What is needed (units) | Why it matters (what it unlocks) | Who to ask | Status now |
|---|---|---|---|---|
| 1 | **POD price**: all-in $ per POD, or factory integration $ per POD on top of the racks. Say what is included: racks, container, in-POD power, liquid loop, cabling, controls, freight | DSX POD total cost, cost per megawatt, payback and value (currently In development). Today integration is assumed to cost the same as the site work it replaces | NVIDIA or the POD integrator | In development (assumption) |
| 2 | **Lead time** from order to delivery (weeks), and 2027 slot availability for your quantity | First-computing date and the POD schedule (currently In development) | NVIDIA or the POD integrator | In development |
| 3 | **Scope split, network**: are scale-out switches, network cards and optics inside the POD price, or only rack-to-rack cabling? ($ per POD if separate) | Stops the network being counted twice or missed. The app adds $1.2M per rack for networking | NVIDIA or the integrator | Rack-to-rack cabling Verified; switches not stated |
| 4 | **Fire detection and suppression inside the POD**: included yes/no, system type, and what the site must connect (alarm, release, water) | A fire-system credit in the site cost. It is currently kept in the site cost with no credit | NVIDIA or the integrator | In development |
| 5 | **Coolant distribution units**: inside the POD or on site? Number per POD, kW each | Cooling cost. They are currently kept in the site cost (NVIDIA does not say; its DSX building design puts them in a mechanical gallery) | NVIDIA, the integrator or the coolant-unit maker | Estimate (not stated by NVIDIA) |

## Site design and cost (these firm up the site numbers)

| # | What is needed (units) | Why it matters | Who to ask | Status now |
|---|---|---|---|---|
| 6 | POD dimensions, length x width x height (m), and service clearances (m) | Pad size, yard layout, land | Integrator drawings | Estimate (12.19 x 2.44 m, a 40 ft container assumed) |
| 7 | POD mass, shipping and operating (kg), plus support points and point loads (kN) | Pad and foundation design, crane size, route limits | Integrator datasheet | Per announced reference (about 28,000 kg, as reported by business press); not on NVIDIA's own pages or a datasheet |
| 8 | Pad and foundation requirements: bearing (kPa), flatness, anchorage, seismic restraint | Pad cost (now 0.305 m thick at $1,266 per cubic yard) | Integrator, then the site structural engineer | Estimate |
| 9 | Electrical interface per POD: 800 V DC input power (kW, including fans, pumps and controls), current (A), number of feeds, fault rating (kA), grounding | Sizing the 800 V DC conversion and the cables to each POD | NVIDIA or the integrator | 800 V DC input Verified; details not published |
| 10 | 800 V DC conversion equipment: net price ($ per MW of IT) and lead time (weeks), for rectifier power centers or solid-state transformers | Power-yard cost (now $300k per MW net for a rectifier power center; $100k per MW net for a solid-state transformer, rack storage not added because it comes inside each Vera Rubin rack) and schedule | Power-equipment makers | Estimate (published figures disagree) |
| 11 | Liquid interface: supply and return temperature (C), flow per POD (L/s), pressure drop (kPa), water quality, pipe connection size | Dry-cooler sizing, pumps and yard area | NVIDIA or the integrator | Coolant "up to 45 C" Verified as a maximum (NVIDIA newsroom, 21 Oct 2026); supply and return set points, flow and pressure not published (Estimate) |
| 12 | Air handling inside the POD: does the container need outside air or site air for anything besides the racks (the racks are 100% liquid-cooled) | Whether any rack-room air handling stays on site (now all moved into the POD) | Integrator | Rack heat to liquid Verified (100%); container air In development |
| 13 | Dry coolers at your site: price ($ per kW of heat, installed), plot area (m2 per MW), approach temperature (K) at your design dry-bulb (C) | Heat-rejection cost and yard size (now $160 per kW + 15% install; 17.5 m2 per MW) | Dry-cooler makers | Price Sourced (a large published order); area and install Estimate |
| 14 | External network: fiber uplinks per POD (count, type) and any network or storage containers | Site network cost | NVIDIA or the integrator | Estimate |

## Schedule and logistics

| # | What is needed (units) | Why it matters | Who to ask | Status now |
|---|---|---|---|---|
| 15 | Delivery-to-running time per POD at your scale (days), and how many PODs can be set per day | POD clock and the last-POD date | NVIDIA or the integrator | Claim ("as little as 14 days" on a prepared site) |
| 16 | Freight: origin, distance (miles), heavy-haul rate ($ per mile), permits and escorts | Freight cost (now 1,400 miles at $10 per mile) | Integrator or logistics firm | Estimate |
| 17 | Crane: capacity at radius (t), $ per POD | Setting cost (now $8,800 per POD) | Crane contractor | Estimate |
| 18 | Which tests run at the factory and which run on site; time for the on-site loop test under load (days) | Commissioning cost and time | Integrator | In development |
| 19 | Firm utility megawatts and energization date in writing | Ready date for any build, POD or not | Utility | Input (published wait used: 54 months in Northern Virginia) |

## Running the PODs (not yet in the model)

| # | What is needed (units) | Why it matters | Who to ask | Status now |
|---|---|---|---|---|
| 20 | Warranty term (years), service model, maintenance $ per POD per year, spares kit $ | POD running cost. The app uses the facility maintenance rate today | NVIDIA or the integrator | In development |

## Already verified (no need to ask)

7 Vera Rubin NVL72 racks per POD (504 GPUs). 227 kW per rack. 800 V DC input. Coolant up to 45 C (a maximum). First deliveries announced for early 2027 (no fixed date). Inside the POD:
power distribution, controls, liquid loop with leak detection, rack-to-rack cabling and the container. The site
provides heat rejection (**dry coolers are not on the POD**; closed-loop dry coolers, with extra mechanical cooling only where the local climate needs it in the hottest periods), water, foundations, upstream power, the external network
and final commissioning. Source: NVIDIA DSX POD technical blog and press releases, 21 Oct 2026; NVIDIA GTC Washington blog, 1 Dec 2026 (seven racks); read 2 and 5 Dec 2026.

When an answer comes in, enter it in the app (Delivery method: NVIDIA DSX POD; the DSX POD inputs) or send it over to
update `dsx_pod.py`. Items 1 and 2 alone move DSX POD cost, payback and first-computing date from "In development" to
numbers.
