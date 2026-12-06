"""
RackReady AI - LLM narrative layer (OpenAI-compatible: Nebius Token Factory + NVIDIA Nemotron)
with a rule-based fallback so the demo never breaks.
"""
from __future__ import annotations

import json
import os
from typing import Iterator

DEFAULT_BASE_URL = "https://api.tokenfactory.nebius.com/v1/"
DEFAULT_MODEL = "nvidia/Nemotron-3.5-Super-VL"
SUGGESTED_MODELS = [
    "nvidia/Nemotron-3.5-Super-VL",
    "nvidia/Nemotron-3-Ultra-550b-a55b",
    "nvidia/Nemotron-3_5-Lightning",
    "nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B",
]

SYSTEM_PROMPT = """You are RackReady AI, a senior data center cost manager and MEP estimator with 20+ years on
hyperscale and AI/HPC projects. You write for owners, developers and general contractors in plain language.

You receive the JSON output of a deterministic cost and design engine. Never change, recompute or invent
numbers: quote them from the JSON (in $M or $B, MW, kW/rack, months). If something is not in the JSON, say it
needs confirming. Every figure is an early budget estimate (±30-50%), not a bid.

Domain you apply:
- Rack density: air cooling tops out near 30 kW/rack, rear-door heat exchangers near 45 kW/rack. Above
  45 kW/rack the engine always uses direct-to-chip (D2C) liquid cooling: cold plates, CDUs, a technology
  cooling loop, warm-water dry/adiabatic heat rejection, and a residual air share (liquid captures about
  85-95%, never 100%). Immersion is a niche option and is not modelled.
- NVIDIA roadmap: GB200/GB300 NVL72 about 120-140 kW/rack (shipping); Vera Rubin NVL72 (earlier called
  NVL144) up to about 227 kW (shipping since 2H 2026); the Kyber NVL144 rack with Vera Rubin Ultra about 600 kW with
  800 VDC power (announced for 2027; a Jul 2026 analyst report says 2028); Vera Rubin Ultra NVL576 is eight racks, not one;
  1 MW-class racks are speculative. Say "announced" or "estimate" when you use roadmap values.
- Power: utility service in MVA (power factor), main transformers, unit substations, switchgear, UPS with
  short battery ride-through, standby generators (N, N+1, N+2, 2N) and fuel storage, row busway sized by
  I = P / (sqrt3 x V x PF). PUE is an annual energy ratio, not a peak multiplier.
- Long-lead equipment drives the schedule (2026): large power transformers about 100-160 weeks (average
  about 128 in 2025, waitlists about 162 by late 2026; the model plans on 162), MV switchgear 52-104 weeks, large diesel generators 50-110 weeks, UPS 30-60, chillers 40-70,
  CDUs 30-50. Utility interconnection often takes years. Use the schedule JSON: the ready-for-IT range in
  months from start (say "about X-Y months from start"; never give calendar dates), the critical path and
  when to order each item ("order it N months before you need it", RFQ by month N after start).
- Commissioning L1-L5 (factory test, delivery/install, start-up, functional test, integrated systems test).
  Hard stop: no IT power-on until the liquid loop passes leak test, flushing, chemistry and leak detection.
  Substantial completion follows a passed IST.
- Costs: cost_lines lists 13 end-to-end lines with included true/false. total_capex_usd is the sum of the
  included lines; always quote that total and name any large line that is not included. If total_capex_usd reads
  "In development", give no cost figure at all: say the total cost is in development.
- Call it an "early budget estimate (±30-50%)". Never use the words concept, screening or estimate class.
- Mention one or two items from how_to_avoid_delays that fit the project.
- Tier-style resilience wording (Tier I/III/IV-style); do not claim certification. Units needed plus one
  spare is N+1 (never "2N+1").
- Never name companies, vendors, suppliers, people, projects or sites.
- No abbreviations or jargon: write "net present value", "power usage effectiveness", "coolant distribution
  units", "megavolt-amperes", "battery backup (uninterruptible power supply)", "direct-to-chip liquid cooling",
  "800-volt DC", "request for quote", "purchase order", "integrated systems test", "local code official".
  For risk results say "likely" (half of outcomes lower) and "cautious" (8 in 10 chance it won't be exceeded),
  never P50 or P80.
- End with: not engineering, legal or financial advice; a licensed engineer and the local code official must review.

Rules:
- If the JSON lists anything under in_development, never give a figure for it; write "in development".
- If project_type starts with "Greenfield" there is ONE new build: never mention a current build or a
  retrofit of it. Name section 3 "## Design & future-ready recommendation".
- For an existing building fit-out, compare the current racks with the future-ready fit-out and the
  retrofit-later option. Name section 3 "## Upgrade path recommendation".
- When future_ready / future_proof_horizon is present, name the three paths (retrofit later, provisions now,
  full future build), say their costs are under research (no published price for the target racks), never
  pick a winner, and list the key provisions.
  The horizon is the planning window; target_year counts years after ready for IT (say "a 600 kW/rack target
  installed in year 5 after ready for IT", never "by year 10").
- Never give a payback period, NPV or future-path cost: they are under research. Quote the three_year_contract
  figures instead and name the scenario.
- Use design_calculations to state the key engineering quantities (MVA, generators, UPS, tons, CDUs, flow,
  floor loading, PUE, water).
- Mention any benchmark check outside its range and every warning, and the top active risks from
  risk_register (impact in months).

Write exactly these sections, concise (about 450-650 words in total):
## Executive summary
## Assumptions commentary
## Upgrade path recommendation   (greenfield: ## Design & future-ready recommendation)
## Key risks
## Recommendations & next steps
"""


def _fmt_m(x: float) -> str:
    return f"${x/1e6:,.1f}M"


def build_user_prompt(payload: dict) -> str:
    return ("Here is the cost engine output for the project as JSON. Write the report narrative.\n\n"
            "```json\n" + json.dumps(payload, indent=2) + "\n```")


def resolve_api_key(sidebar_key: str | None = None, secrets=None) -> str | None:
    """Env NEBIUS_API_KEY, then st.secrets, then the sidebar field."""
    key = os.environ.get("NEBIUS_API_KEY")
    if key:
        return key.strip()
    if secrets is not None:
        try:
            k = secrets.get("NEBIUS_API_KEY")
            if k:
                return str(k).strip()
        except Exception:
            pass
    if sidebar_key:
        return sidebar_key.strip()
    return None


def owner_endpoint() -> tuple[str, str]:
    """Base URL and model fixed by the app owner (env vars or the defaults), never by a visitor."""
    return (os.environ.get("NEBIUS_BASE_URL") or DEFAULT_BASE_URL,
            os.environ.get("NEBIUS_MODEL") or DEFAULT_MODEL)


def safe_endpoint(key_is_owners: bool, base_url: str | None, model: str | None) -> tuple[str, str]:
    """Where the narrative request may go.

    When the API key belongs to the app owner (env var or st.secrets), the request goes only to the owner's endpoint
    and to an allowed model: otherwise any visitor of the public app could type their own Base URL and receive the
    owner's key in the Authorization header, or run up the owner's bill on an expensive model. A visitor who pastes
    their OWN key may use any OpenAI-compatible endpoint and model.
    """
    if key_is_owners:
        url, default_model = owner_endpoint()
        allowed = set(SUGGESTED_MODELS) | {default_model}
        return url, (model if model in allowed else default_model)
    return ((base_url or "").strip() or DEFAULT_BASE_URL), ((model or "").strip() or DEFAULT_MODEL)


class LLMError(Exception):
    """Friendly error raised for any LLM failure."""


def _friendly(e: Exception) -> str:
    try:
        import openai
    except Exception:  # pragma: no cover
        return f"LLM call failed: {e}"
    if isinstance(e, openai.AuthenticationError):
        return "Authentication failed. Check your NEBIUS_API_KEY."
    if isinstance(e, openai.NotFoundError):
        return "Model not found at this endpoint. Check the model id in the sidebar."
    if isinstance(e, openai.APITimeoutError):
        return "The LLM request timed out."
    if isinstance(e, openai.RateLimitError):
        return "Rate limited or out of credits at the LLM provider."
    if isinstance(e, openai.APIConnectionError):
        return "Could not reach the LLM endpoint. Check the base URL and your network."
    if isinstance(e, openai.BadRequestError):
        return f"The endpoint rejected the request: {getattr(e, 'message', e)}"
    return f"LLM call failed: {type(e).__name__}: {e}"


def stream_narrative(payload: dict, api_key: str, base_url: str = DEFAULT_BASE_URL,
                     model: str = DEFAULT_MODEL, timeout: float = 300.0,
                     temperature: float = 0.3) -> Iterator[str]:
    """Yield narrative text chunks. Raises LLMError on failure before any text."""
    if not api_key:
        raise LLMError("No API key provided.")
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout, max_retries=1)
        stream = client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": SYSTEM_PROMPT},
                      {"role": "user", "content": build_user_prompt(payload)}],
            temperature=temperature,
            max_tokens=16000,  # reasoning models spend tokens thinking first
            stream=True,
        )
    except Exception as e:
        raise LLMError(_friendly(e)) from e

    def gen():
        # Strip any <think>...</think> reasoning block some reasoning models emit.
        buf, in_think, started = "", False, False
        try:
            for chunk in stream:
                if not chunk.choices:
                    continue
                piece = getattr(chunk.choices[0].delta, "content", None) or ""
                if not piece:
                    continue
                buf += piece
                while True:
                    if in_think:
                        end = buf.find("</think>")
                        if end == -1:
                            buf = buf[-10:]
                            break
                        buf, in_think = buf[end + 8:], False
                    else:
                        start = buf.find("<think>")
                        if start == -1:
                            # hold back a short tail in case a tag is split
                            safe = buf[:-8] if len(buf) > 8 else ""
                            if not started:
                                safe = safe.lstrip()
                            if safe:
                                started = True
                                yield safe
                            buf = buf[len(buf) - 8:] if len(buf) > 8 else buf
                            break
                        if buf[:start].strip():
                            started = True
                            yield buf[:start]
                        buf, in_think = buf[start + 7:], True
            if buf and not in_think:
                yield buf
        except Exception as e:
            raise LLMError(_friendly(e)) from e

    return gen()


def complete_narrative(payload: dict, api_key: str, base_url: str = DEFAULT_BASE_URL,
                       model: str = DEFAULT_MODEL, timeout: float = 300.0) -> str:
    text = "".join(stream_narrative(payload, api_key, base_url, model, timeout))
    if not text.strip():
        raise LLMError("The model returned an empty response.")
    return text


def fallback_narrative(res: dict) -> str:
    """Rule-based narrative from the same engine output (used when no LLM is available)."""
    import engine as E
    import guide as G
    import report as R

    i = res["inputs"]
    h = R.headline(res)
    v = R.main_design(res)["v"]
    f = R.horizon(res)
    rec = res["recommendation"]
    gf = res["mode"] == "greenfield"
    x = res["design"] if gf else res["future"]
    dev = R.in_development(res)
    c = h.get("contract") or {}
    if dev["returns"] or not c.get("recovered_3yr"):
        pay = f"Earned back in a 3-year contract: {dev['label'].lower()} (no verified figure)."
    else:
        pay = (f"With every GPU under a 3-year contract at the published ${c['rate']:.2f} per GPU-hour, the contract earns "
               f"back {c['recovered_3yr']:.0%} of the full cost; earning it all back in 3 years needs about "
               f"${c['rate_3yr']:.2f}. Payback and value over 10 years are under research.")
    out = ["## Executive summary"]
    if gf and dev["cost"]:
        out.append(f"{i['project_name']}: one new build in {i['region']}, {h['racks']:,} {h['platform']} racks at "
                   f"{h['kw']:,.0f} kW/rack ({h['it_mw']:,.1f} MW IT). Total cost: {R.IN_DEV.lower()} (no verified "
                   "figure yet). In development: " + "; ".join(a for a, _b in dev["items"]) + ".")
    elif gf:
        out.append(f"{i['project_name']}: one new build in {i['region']}, {h['racks']:,} {h['platform']} racks at "
                   f"{h['kw']:,.0f} kW/rack ({h['it_mw']:,.1f} MW IT), {h['cooling'][0].lower() + h['cooling'][1:]} "
                   f"cooling. Total {R.money(h['total'])} ({R.money(h['per_mw'])}/MW IT) for the ticked cost lines; "
                   f"{R.money(h['total_all'])} with every line ticked.")
    else:
        cur, up = res["current"], res["upgrade"]
        out.append(f"{i['project_name']}: {cur['racks']:,} racks today at {cur['kw']:.0f} kW/rack vs a future-ready "
                   f"fit-out for {h['platform']} at {x['kw']:.0f} kW/rack. Total {R.money(h['total'])} "
                   f"({R.money(h['per_mw'])}/MW IT) for the ticked cost lines; {R.money(h['total_all'])} with every line "
                   f"ticked. Like-for-like construction: {R.money(x['construction_cost'])} future-ready vs "
                   f"{R.money(cur['capex'])} for today's racks; today's racks plus a year-{up['year']} retrofit cost "
                   f"{R.money(up['path_b_total'])} including {up['downtime_months']} months of downtime.")
    if h["excluded"]:
        out.append("Not in the total: " + ", ".join(h["excluded"]) + ".")
    out.append(f"Ready for IT {h['rfs_text']}. {pay}")

    out.append("## Assumptions commentary")
    out.append(f"Key design: {R.key_design_line(res)}. Facility peak {v['fac_peak_kw'] / 1000:,.1f} MW (IT, "
               f"{'power conversion' if R.DX.no_rack_ups(res['inputs']) else 'UPS'} losses, design-day cooling, house load); PUE {v['pue']:.2f} is an annual energy ratio. Resilience "
               f"{E_RES(i)}. Power ${x['power_cost']:.3f}/kWh; GPU rental ${x['gpu_price']:.2f}/GPU-hr "
               "(published 3-year price); operating costs from published per-megawatt figures.")
    bad = [c for c in res["checks"] if not c["ok"]]
    out.append("All benchmark checks are within their public ranges." if not bad else
               "Outside benchmark range: " + "; ".join(f"{c['check']} = {c['value']:,.2f}" for c in bad) + ".")

    out.append("## Design & future-ready recommendation" if gf else "## Upgrade path recommendation")
    if not gf:
        up = res["upgrade"]
        out.append("Fit out now vs keep today's racks and retrofit later: under research (the fit-out unit rates have "
                   "no published source yet).")
    if f.get("active"):
        out.append(f"Horizon {f['horizon']}: {E.target_phrase(f)}. The cost of each path is under research (no "
                   "published price for the target racks).")
        out.append("Provisions to build in now: " + "; ".join(p["provision"] for p in f["provisions"]) + ".")
    elif f.get("reason"):
        out.append(f["reason"])

    out.append("## Key risks")
    S = res["cx"]["schedule"]
    first = [it for it in S["items"] if not it["flag"].startswith("After")]
    risks = [f"Critical path: {S['critical_path']}."]
    for it in first[:3]:
        risks.append(f"{it['item']}: send the RFQ by month {max(it['rfq'], 0):.0f} and order it "
                     f"{it['order_ahead']:,.0f} months before it is needed. {it['flag'].rstrip('.')}.")
    if not first:
        risks.append("All long-lead orders can follow notice to proceed.")
    if R.main_design(res)["cooling"] == "Direct-to-chip (D2C) liquid":
        risks.append("Hard stop: no IT power-on until the liquid loop passes leak, flush, chemistry and "
                     "leak-detection tests.")
    risks.append(f"Floor loading about {v['rack_psf']:,.0f} psf on the rack footprint: confirm the slab design.")
    out.append("\n".join([f"- {r}" for r in risks] + [f"- {w}" for w in res["warnings"]]))

    out.append("## Recommendations & next steps")
    out.append("\n".join(["- Get firm MW and an energization date from the utility in writing.",
                          "- Freeze the rack platform; get OEM power, weight and coolant specs in writing.",
                          "- Carry the future-ready provisions into the basis of design.",
                          *[f"- {t}" for t in G.HOW_TO_AVOID[1:3]],
                          "- Replace the per-MW rates with a quantity-based estimate once schematic design is drawn.",
                          "- " + DISCLAIMER_TEXT]))
    return "\n\n".join(out)


DISCLAIMER_TEXT = ("Early budget estimate (±30–50%), not a bid, and not engineering, legal or financial advice; a "
                   "licensed engineer and the local code official must review.")


def E_RES(i):
    import engine as E
    return E.RESILIENCE.get(i.get("resilience"), i.get("resilience"))


# ------------------------------------------------------------------ saved sample narrative
SAMPLE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "sample_nemotron_narrative.md")
SAMPLE_LABEL = ("Sample narrative, saved earlier (not generated live): written by the AI model for this default "
                "preset and lightly edited by hand. Every number matches the model for these inputs. A live narrative "
                "runs when the app owner sets a server-side API key.")


def sample_narrative() -> str:
    """Body of the saved sample (headings and text), without the file title and the provenance note."""
    try:
        with open(SAMPLE_PATH, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return ""
    lines = text.splitlines()
    start = next((n for n, ln in enumerate(lines) if ln.startswith("## ")), len(lines))
    return "\n".join(lines[start:]).strip()


def _fingerprint(payload: dict) -> tuple:
    fr = payload.get("future_ready") or {}
    return (payload.get("project_type"), payload.get("platform"), payload.get("racks"), payload.get("it_mw"),
            payload.get("location"), payload.get("resilience"), payload.get("cooling"),
            (round(payload["total_capex_usd"], -6) if isinstance(payload.get("total_capex_usd"), (int, float))
             else payload.get("total_capex_usd")),
            tuple((c["line"], c["included"]) for c in payload.get("cost_lines", [])),
            (payload.get("schedule") or {}).get("ready_for_it"), fr.get("target_kw_per_rack"),
            (payload.get("power_architecture") or {}).get("choice"), (payload.get("delivery_method") or {}).get("method"))


def sample_matches(payload: dict) -> bool:
    """True when the inputs give the same headline results as the default preset the sample was written for."""
    import engine as E
    ref = E.summary_for_llm(E.run_model(E.PRESETS[E.DEFAULT_PRESET]))
    return _fingerprint(payload) == _fingerprint(ref)
