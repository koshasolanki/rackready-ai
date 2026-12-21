"""Token economics: a second revenue view, from serving one named open model at a published speed and price.

Basis (one benchmark, one model, one price for every platform; read 2 Dec 2026):
  * Throughput: SemiAnalysis InferenceX, DeepSeek R1, single-turn chat (8,000 input / 1,000 output tokens),
    measured tokens per second per GPU (input + output) at 50 tokens per second per user, the best engine and
    precision at that point. Run pages: https://inferencex.semianalysis.com/run/deepseek-r1-on-<platform>.
  * Price: OpenRouter, DeepSeek R1 (0528), median of the providers' listed prices: $0.50 per million input tokens and
    $2.18 per million output tokens (https://openrouter.ai/api/v1/models/deepseek/deepseek-r1-0528/endpoints).
    Blended for the same 8:1 mix as the benchmark: (8 x 0.50 + 1 x 2.18) / 9 = $0.687 per million tokens.
  * Platforms with no InferenceX DeepSeek R1 run (Vera Rubin NVL72, Kyber, custom accelerators) are shown as
    "In development": Vera Rubin's only published DeepSeek R1 figure is an MLPerf Inference v6.1 preview submission,
    a different benchmark, so mixing it in would not compare like with like.
Everything else (costs, refresh, overhead, share sold, price change) is the same as the GPU rental view.
"""
from __future__ import annotations

HOURS = 8760
WORKLOAD = "DeepSeek R1, 8,000 input / 1,000 output tokens, 50 tokens per second per user"
PRICE_IN, PRICE_OUT = 0.50, 2.18
PRICE_MIX = (8 * PRICE_IN + 1 * PRICE_OUT) / 9          # $ per million tokens, input + output
PRICE_URL = "https://openrouter.ai/api/v1/models/deepseek/deepseek-r1-0528/endpoints"
# Price source: OpenRouter, DeepSeek R1 (0528) provider listings (see docs/VERIFICATION.md)
PRICE_NOTE = (f"DeepSeek R1, median listed price across public providers: ${PRICE_IN:.2f} per million input and ${PRICE_OUT:.2f} "
              f"per million output tokens (read 2 Dec 2026); ${PRICE_MIX:.3f} per million for the 8:1 mix")
IX = "https://inferencex.semianalysis.com/run/deepseek-r1-on-"
# platform key -> (tokens per second per GPU, run page slug, run dates)
THROUGHPUT = {
    "H100 HGX": (148, "h100", "8-13 Feb 2026"),
    "H200 HGX": (1_196, "h200", "15 Dec 2025 - 22 Oct 2026"),
    "B200 HGX": (7_343, "b200", "29 Jan - 16 Sep 2026"),
    "GB200 NVL72": (6_069, "gb200-nvl72", "5 Feb - 23 Mar 2026"),
    "GB300 NVL72": (6_079, "gb300-nvl72", "3 Feb - 17 Jun 2026"),
}
IN_DEVELOPMENT = "In development"
WHY_NOT = {
    # Throughput sources: SemiAnalysis InferenceX; MLPerf Inference v6.1 preview (see docs/VERIFICATION.md)
    "Vera Rubin NVL72": "No published DeepSeek R1 throughput run yet; the available DeepSeek R1 figure is a preview on a "
                        "different benchmark (vendor-submitted). NVIDIA's GTC DC blog (1 Dec 2026) cites up to 10x tokens "
                        "per megawatt versus Grace Blackwell (per announced reference; not yet independently measured on "
                        "the shared benchmark).",
    "Kyber NVL144 (Vera Rubin Ultra)": "Not shipping; no measured throughput.",
    "ASIC rack (estimated)": "No public measurement for a generic custom accelerator.",
}


def per_gpu(platform: str) -> dict | None:
    t = THROUGHPUT.get(platform)
    if not t:
        return None
    tps, slug, dates = t
    usd_hr = tps * 3600 * PRICE_MIX / 1e6
    return {"tps": tps, "usd_per_gpu_hr": usd_hr, "source": IX + slug, "dates": dates}


def view(platform: str, gpus: int, gpus_per_rack: int, rack_kw: float) -> dict:
    """Per-platform token figures. Returns status 'In development' when there is no like-for-like measurement."""
    g = per_gpu(platform)
    if not g:
        return {"status": IN_DEVELOPMENT, "why": WHY_NOT.get(platform, "No like-for-like measurement.")}
    tokens_per_mw_s = g["tps"] * gpus_per_rack / (rack_kw / 1000)
    return {"status": "Sourced", **g, "tokens_per_mw_s": tokens_per_mw_s, "gpus": gpus,
            "method": (f"{g['tps']:,} tokens/s per GPU x 3,600 s x ${PRICE_MIX:.3f} per million tokens = "
                       f"${g['usd_per_gpu_hr']:.2f} per GPU-hour")}
