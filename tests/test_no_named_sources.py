"""Dec 2026 (Kosha): every user-facing surface names no outside source, publisher or company except NVIDIA,
links only to NVIDIA, and carries the legal notice. Private records (docs/VERIFICATION.md, code comments,
tests) keep the sources."""
import io
import os
import re
import sys
import zipfile
import zlib

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import dsx_pod as DX  # noqa: E402
import engine as E  # noqa: E402
import guide as G  # noqa: E402
import llm  # noqa: E402
import report as R  # noqa: E402
import twin_usd as TU  # noqa: E402

REMOVED = re.compile(
    r"\b(Cushman|Wakefield|JLL|CBRE|Turner\s*&\s*Townsend|Wood\s*Mackenzie|woodmac|Epoch\s*AI|epoch\.ai|CoreWeave|"
    r"amcompute|computemarketprice|Uptime|AACE|Bernstein|Morgan\s+Stanley|SemiAnalysis|InferenceX|MLPerf|"
    r"OpenRouter|Runware|Nebius|Azure|EirGrid|dchub|DC\s*Hub|Data\s+Center\s+Development\s+Cost\s+Guide|"
    r"docs/VERIFICATION\.md)\b", re.I)
URL = re.compile(r"https?://[^\s\"'<>)\]]+")
NVIDIA_HOSTS = ("nvidia.com", "schemas.openxmlformats.org", "purl.org", "www.w3.org")   # file-format namespaces

CASES = {"stick": None, "dsx": {"delivery_method": DX.DSX}}


def _bad_urls(text):
    return [u for u in URL.findall(text) if not any(h in u.split("/")[2] for h in NVIDIA_HOSTS)]


def _check(text, where):
    m = REMOVED.search(text)
    assert m is None, f"{where}: {text[max(0, m.start() - 80): m.end() + 80]}"
    assert not _bad_urls(text), f"{where}: {_bad_urls(text)}"


def _pdf_text(b):
    out = [b.decode("latin-1")]
    for s in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", b, re.S):
        try:
            out.append(zlib.decompress(s).decode("latin-1"))
        except zlib.error:
            pass
    # join drawn-text operators so a sentence split across lines stays one string
    shown = [m for m in re.findall(r"\((.*?)\)\s*Tj", "\n".join(out[1:]), re.S)]
    return "\n".join(out) + "\n" + " ".join(shown)


@pytest.mark.parametrize("case", list(CASES))
def test_downloads_name_no_removed_source_and_carry_notice(case):
    res = E.run_model(CASES[case])
    md = R.markdown_report(res)
    _check(md, "markdown")
    assert G.LEGAL_NOTICE in md
    _check(llm.fallback_narrative(res), "narrative")
    _check(str(E.summary_for_llm(res)), "summary")
    for name, df in R.all_tables(res).items():
        _check(df.to_csv(index=False), f"table {name}")
    with zipfile.ZipFile(io.BytesIO(R.excel_bytes(res))) as z:
        for n in z.namelist():
            _check(z.read(n).decode("utf-8", "replace"), f"xlsx {n}")
    for label, fn in (("pdf", R.pdf_report), ("checklists", R.checklist_pdf)):
        t = _pdf_text(fn(res))
        _check(t, label)
        assert "without warranty" in t, label
    usd = TU.build(res)
    if usd:
        _check(usd, "openusd")
        assert G.LEGAL_NOTICE in usd


def test_notice_says_what_it_must():
    t = G.LEGAL_NOTICE.lower()
    for phrase in ("planning aid", "not engineering, legal, financial or investment advice",
                   "publicly available information", "author's own assumptions", "site-specific design",
                   "permits", "local codes", "not affiliated with, sponsored by or endorsed by nvidia",
                   "trademarks of their respective owners", "as is", "without warranty", "own risk"):
        assert phrase in t, phrase
    assert any(h == "Legal notice" for h, _ in G.TERMS)
    assert G.LEGAL_NOTICE in open(os.path.join(ROOT, "TERMS.md")).read()


def _texts(node, out):
    for c in getattr(node, "children", {}).values():
        for attr in ("value", "label", "help", "body"):
            v = getattr(c, attr, None)
            if isinstance(v, str):
                out.append(v)
            elif hasattr(v, "to_csv"):
                out.append(v.to_csv(index=False))
        for o in getattr(c, "options", None) or []:
            out.append(str(o))
        _texts(c, out)
    return out


@pytest.mark.parametrize("case", list(CASES))
def test_screen_names_no_removed_source_and_shows_notice(case):
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=240).run()
    if case == "dsx":
        for w in list(at.radio) + list(at.selectbox):
            hit = [o for o in (w.options or []) if "dsx" in str(o).lower()]
            if hit:
                w.set_value(hit[0]).run()
                break
    assert not at.exception
    text = "\n".join(_texts(at.main, []) + _texts(at.sidebar, []))
    _check(text, f"screen {case}")
    assert G.NOTICE_SHORT in text                       # one line near the results
    assert G.LEGAL_NOTICE in text                       # footer and terms
    if case == "dsx":
        assert "DSX POD" in text
