"""Token economics units, 'In development' outputs, payback drivers, one-page PDF and the plain disclaimer."""
import io
import os

import pytest

import dsx_pod as DX
import engine as E
import llm
import platforms as PL
import report as R
import token_econ as TK

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KYBER = "Kyber NVL144 (Vera Rubin Ultra)"


def _run(**kw):
    i = dict(E.PRESETS[list(E.PRESETS)[0]])
    i.update(kw)
    return E.run_model(i)


def _pdf_text(b):
    import re
    raw = b.decode("latin-1")
    pages = len(re.findall(r"/Type /Page\b", raw))
    txt = " ".join(m.replace("\\(", "(").replace("\\)", ")") for m in re.findall(r"\(((?:\\.|[^\\)])*)\) ?Tj", raw))
    return pages, txt


# ---------------------------------------------------------------- token economics
def test_token_price_mix_and_units():
    assert abs(TK.PRICE_MIX - (8 * 0.50 + 2.18) / 9) < 1e-12
    for k, (tps, _slug, _d) in TK.THROUGHPUT.items():
        g = TK.per_gpu(k)
        assert abs(g["usd_per_gpu_hr"] - tps * 3600 * TK.PRICE_MIX / 1e6) < 1e-9     # tokens/s -> $/GPU-hour
        p = PL.PLATFORMS[k]
        v = TK.view(k, 100, p["gpus"], p["kw"])
        assert abs(v["tokens_per_mw_s"] - tps * p["gpus"] / (p["kw"] / 1000)) < 1e-6   # per MW of IT load


@pytest.mark.parametrize("plat", list(TK.THROUGHPUT))
def test_token_revenue_same_basis_as_rental(plat):
    d = _run(platform=plat)["design"]
    t, u = d["token"], d.get("utilization", None)
    util = _run(platform=plat)["inputs"]["utilization"]
    assert abs(t["revenue"] - d["gpus"] * t["usd_per_gpu_hr"] * util * 8760) < 1
    assert abs(d["revenue"] - d["gpus"] * d["gpu_price"] * util * 8760) < 1        # same GPUs, same share sold
    assert t["cash_flows"][0] == d["cash_flows"][0]                                 # same investment


@pytest.mark.parametrize("plat", ["Vera Rubin NVL72", KYBER, "ASIC rack (estimated)"])
def test_token_view_in_development_without_measurement(plat):
    t = _run(platform=plat)["design"]["token"]
    assert t["status"] == TK.IN_DEVELOPMENT and "revenue" not in t and t["why"]


# ---------------------------------------------------------------- In development
def test_kyber_outputs_in_development_everywhere():
    r = _run(platform=KYBER)
    dev = R.in_development(r)
    assert dev["cost"] and dev["returns"]
    n, txt = _pdf_text(R.pdf_report(r))
    assert n == 1 and txt.count("In development") >= 4
    assert R.money(R.headline(r)["total"]) not in txt


def test_dsx_defaults_in_development_until_quotes_entered():
    r = _run(delivery_method=DX.DSX)
    dev = R.in_development(r)
    assert dev["cost"] and dev["returns"] and dev["first"]
    assert any("Fire detection" in a for a, _b in dev["items"])
    q = R.in_development(_run(delivery_method=DX.DSX, dsx_integration_per_pod=2_000_000, dsx_lead_weeks=26))
    assert not q["cost"] and not q["returns"] and not q["first"]


def test_shipping_platform_has_verified_headlines():
    dev = R.in_development(_run(platform="GB300 NVL72"))
    assert not dev["cost"] and not dev["returns"] and not dev["items"]


def test_app_shows_in_development_for_kyber():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=120).run()
    at.sidebar.selectbox(key="w_platform").set_value(KYBER).run()
    assert not at.exception, [e.message for e in at.exception]
    vals = {m.label: m.value for m in at.main.metric}
    assert vals.get("Total cost to build") == "In development"
    assert vals.get("Earned back in a 3-year contract") == "In development"
    assert "Pays back in" not in vals


# ---------------------------------------------------------------- payback drivers
def test_payback_drivers_ranked_with_stated_ranges():
    rows = E.contract_drivers(_run())
    assert [r["driver"] for r in rows] and len(rows) >= 3
    assert {"Rental price per GPU-hour", "Power price", "Facility cost"} <= {r["driver"] for r in rows}
    assert all(r["range"] for r in rows)
    assert [r["swing"] for r in rows] == sorted((r["swing"] for r in rows), reverse=True)
    assert all(min(r["worse"], r["better"]) <= r["base"] + 1e-12 <= max(r["worse"], r["better"]) + 2e-12 for r in rows)


# ---------------------------------------------------------------- PDF and disclaimer
def test_one_page_pdf_has_headlines_sources_and_date():
    r = _run()
    n, txt = _pdf_text(R.pdf_report(r))
    assert n == 1
    for s in ("Total cost to build", "Cost per megawatt", "Ready to run", "Earned back in 3 years", "What moves the return most",
              "Key inputs and their sources", "Under research", "Sources (last checked " + E.SOURCES_CHECKED, "not a bid", R.money(R.headline(r)["total"])):
        assert s in txt, s
    for jargon in ("NPV", "PUE", "AHJ", "P80"):
        assert jargon not in txt, jargon


def test_disclaimer_plain_and_on_first_screen():
    for s in ("Early planning estimate", "30% lower", "50% higher", "Not an engineering deliverable", E.SOURCES_CHECKED):
        assert s in E.DISCLAIMER
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=120).run()
    caps = [c.value for c in at.main.caption]
    assert any("Sources last checked" in c for c in caps)


# ---------------------------------------------------------------- stick-built default; DSX optional, in development
def test_stick_built_is_the_default_everywhere():
    import delivery as DV
    assert E.DEFAULT_INPUTS["delivery_method"] == DV.STICK
    for name, p in E.PRESETS.items():
        assert p.get("delivery_method", DV.STICK) == DV.STICK, name
        assert E.run_model(p)["inputs"]["delivery_method"] == DV.STICK, name
    _n, txt = _pdf_text(R.pdf_report(_run()))
    assert DV.STICK.split(" (")[0] in txt and "DSX" not in txt


def test_dsx_optional_no_prompts_no_blocking():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=120).run()
    sb = at.sidebar.selectbox(key="w_delivery")
    assert sb.value != DX.DSX
    assert "in development, no public pricing yet" in sb.format_func(DX.DSX)
    sb.set_value(DX.DSX).run()
    assert not at.exception, [e.message for e in at.exception]
    vals = {m.label: m.value for m in at.main.metric}
    assert vals.get("Total cost to build") == "In development"
    keys = {w.key for w in at.number_input}
    assert not keys & {"w_dsx_int", "w_dsx_lead", "w_dsx_pp", "w_dsx_pmw"}        # no quote fields unless asked
    msgs = " ".join(x.value for x in list(at.info) + list(at.warning) + list(at.error))
    for prompt in ("almost there", "enter the POD maker", "Enter the POD maker", "required"):
        assert prompt not in msgs, prompt
    n, txt = _pdf_text(R.pdf_report(_run(delivery_method=DX.DSX)))
    assert n == 1 and "no public pricing yet" in txt and "In development" in txt


# ---------------------------------------------------------------- Dec 2 sourcing pass: sourced or Under research
def test_contract_view_is_sourced_arithmetic():
    r = _run()
    c = R.headline(r)["contract"]
    assert c["recovered_3yr"] == pytest.approx(3 * c["net"] / c["invest"], rel=1e-9)
    assert c["net"] == pytest.approx(c["revenue"] - c["energy"] - c["fixed"] - c["overhead"], rel=1e-9)
    assert c["overhead"] == pytest.approx(c["revenue"] * E.OVERHEAD_PCT, rel=1e-9)
    assert E.OVERHEAD_PCT == 0.155 and E.OPEX_PER_MW == {"Maintenance": 120_000, "Staff": 40_000,
                                                          "Taxes (property and payroll)": 143_000, "Water": 6_000}
    assert c["fixed"] == pytest.approx(sum(E.OPEX_PER_MW.values()) * R.headline(r)["it_mw"], rel=1e-9)


def test_no_payback_npv_or_path_cost_in_any_output():
    r = _run()
    _n, pdf = _pdf_text(R.pdf_report(r))
    for txt in (pdf, R.markdown_report(r), llm.fallback_narrative(r), llm.sample_narrative()):
        assert "Pays back" not in txt and "NPV" not in txt and "present value" not in txt.lower().replace(
            "the payback, present-value", "")
        assert "Under research" in txt or "under research" in txt


def test_unsourced_lines_not_counted():
    r = _run()
    assert r["design"]["cost"]["owner"] == 0
    names = [a for a, _b in R.in_development(r)["research"]]
    for k in ("Owner costs", "Insurance", "Critical spares", "Payback and value over 10 years"):
        assert any(n.startswith(k) for n in names), k


def test_app_first_screen_matches_the_model_exactly():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=120).run()
    assert not at.exception
    vals = {m.label: m.value.replace("\\$", "$") for m in at.main.metric}
    h = R.headline(_run())
    assert vals["Total cost to build"] == R.money(h["total"])
    assert vals["Earned back in a 3-year contract"] == f"{h['contract']['recovered_3yr']:.0%} of the cost"
    assert any(f"${h['contract']['rate_3yr']:.2f} per GPU-hour" in s.value for s in at.success)
