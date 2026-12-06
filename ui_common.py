"""Shared UI helpers for RackReady AI."""
from __future__ import annotations

import pandas as pd
import streamlit as st

GREEN = "#76B900"
GREY = "#8A8F98"
AMBER = "#F2A900"


def money(x) -> str:
    if x is None:
        return "n/a"
    a = abs(x)
    if a >= 1e9:
        return f"${x/1e9:,.2f}B"
    if a >= 1e6:
        return f"${x/1e6:,.1f}M"
    if a >= 1e3:
        return f"${x/1e3:,.0f}K"
    return f"${x:,.0f}"


def yrs(x):
    return "n/a" if x is None else f"{x:.1f} yrs"


def usd_table(df: pd.DataFrame, cols: list[str]):
    return df.style.format({c: "${:,.0f}" for c in cols})


def metric(col, label, value, delta=None, delta_color="off"):
    esc = lambda t: None if t is None else plain(str(t)).replace("$", "\\$")
    label = plain(label)
    kw = dict(delta=esc(delta), delta_color=delta_color)
    if delta_color == "off":
        kw["delta_arrow"] = "off"
    try:
        col.metric(label, esc(value), **kw)
    except TypeError:
        kw.pop("delta_arrow", None)
        col.metric(label, esc(value), **kw)


def esc_md(t: str) -> str:
    return plain(str(t)).replace("\\$", "$").replace("$", "\\$")


def df_md(df: pd.DataFrame, money_cols=()) -> str:
    d = df.copy()
    for c in money_cols:
        d[c] = d[c].map(lambda v: f"${v:,.0f}")
    return d.to_markdown(index=False)


def dark(fig, height=360, **kw):
    if "title" in kw and isinstance(kw["title"], str):
        kw["title"] = plain(kw["title"])
    for tr in fig.data:
        if getattr(tr, "name", None):
            tr.name = plain(tr.name)
    fig.update_layout(template="plotly_dark", height=height, margin=dict(l=10, r=10, t=30, b=10),
                      legend=dict(orientation="h", y=1.12), paper_bgcolor="rgba(0,0,0,0)", **kw)
    return fig


# ------------------------------------------------------------------ plain language for every screen
# Kosha: "don't use P80 and stuff that doesn't make sense; don't use abbreviations". Every user-facing string passes
# through plain(): jargon and abbreviations become plain words. Internal variable names are unchanged.
import re as _re

_PAREN = _re.compile(r"\s\((?:D2C|PUE|WUE|NPV|IRR|CDUs?|MVA|UPS|EV|PV|AC|CPI|SPI|EAC|BAC|NTP|RFQ|AHJ|MEP|SST|LV|MV|"
                     r"TDP|VDC|PE|GC|OFCI|HVAC|ROI|EVM|BESS|P50|P80|IST|HV|FAT)\)")
_PLAIN = [
    (r"\bP50\s*/\s*P80\b", "Likely / Cautious"),
    (r"\bP10\b", "Optimistic (1 in 10)"), (r"\bP90\b", "Very cautious (9 in 10)"),
    (r"\bP50\b", "Likely"), (r"\bP80\b", "Cautious"),
    (r"\bMonte Carlo\b", "risk simulation"),
    (r"\bD2C liquid\b", "direct-to-chip liquid"), (r"\bD2C\b", "direct-to-chip liquid"),
    (r"\b(\d[\d,\.]*)\s?VDC\b", r"\1-volt DC"), (r"\bVDC\b", "volts DC"),
    (r"\b(\d[\d,\.]*)\s?VAC\b", r"\1-volt AC"), (r"\s*\(Div \d+(?:\s?[-,]\s?\d+)*\)", ""), (r"\bDiv \d+(?:-\d+)?\b", "trade group"),
    (r"\bNPV\b", "net present value"), (r"\bIRR\b", "internal rate of return"),
    (r"\bPUE\b", "power usage effectiveness"), (r"\bWUE\b", "water usage effectiveness"),
    (r"\bCDUs\b", "coolant distribution units"), (r"\bCDU\b", "coolant distribution unit"),
    (r"\bMVA\b", "megavolt-amperes"), (r"\bUPS\b", "battery backup"), (r"\bBESS\b", "battery storage"),
    (r"\bSPI\b", "schedule efficiency"), (r"\bCPI\b", "cost efficiency"),
    (r"\bEAC\b", "estimate at completion"), (r"\bBAC\b", "budget at completion"),
    (r"\bEVM\b", "earned value"), (r"\bEV\b", "earned value"), (r"\bPV\b", "planned value"),
    (r"\bSV\b", "schedule variance"), (r"\bCV\b", "cost variance"),
    (r"\bNTP\b", "notice to proceed"), (r"\bRFQ\b", "request for quote"), (r"\bPO\b", "purchase order"),
    (r"\bAHJ\b", "local code official"), (r"\bMEP\b", "mechanical, electrical and plumbing"),
    (r"\bSSTs\b", "solid-state transformers"), (r"\bSST\b", "solid-state transformer"),
    (r"\bTDP\b", "rated power"), (r"\bLV\b", "low-voltage"), (r"\bMV\b", "medium-voltage"),
    (r"\bCx\b", "commissioning"), (r"\bHVAC\b", "heating and cooling"), (r"\bOFCI\b", "owner-furnished equipment"),
    (r"\bGC\b", "general contractor"), (r"\bIST\b", "integrated systems test"), (r"\bHV\b", "high-voltage"),
    (r"\bFAT\b", "factory test"), (r"\bPDUs\b", "power distribution units"), (r"\bPDU\b", "power distribution unit"),
    (r"\bNICs\b", "network cards"), (r"\bOEMs?\b", "equipment maker"), (r"\bYTD\b", "year to date"),
    (r"\bAC distribution\b", "AC (alternating current) distribution"), (r"\bQA checklists\b", "Quality checklists"), (r"\bSOW\b", "scope of work"), (r"\bROI\b", "return on investment"),
    (r"\bCapex\b", "Build cost"), (r"\bcapex\b", "build cost"), (r"\bOpex\b", "Operating cost"),
    (r"\bopex\b", "operating cost"), (r"\bdT\b", "temperature rise"),
]
_PLAIN = [(_re.compile(a), b) for a, b in _PLAIN]
_CAP_BEFORE = set(".:!?\n*-|#·")


def plain(t):
    """Plain words for jargon and abbreviations in any user-facing text (non-strings are returned unchanged)."""
    if not isinstance(t, str) or not t:
        return t
    s = _PAREN.sub("", t)
    for rx, rep in _PLAIN:
        def sub(m, rep=rep):
            out = m.expand(rep)
            before = s_[:m.start()].rstrip()
            if (not before or before[-1] in _CAP_BEFORE) and out[:1].islower():
                out = out[0].upper() + out[1:]
            return out
        s_ = s
        s = rx.sub(sub, s_)
    return s


def plain_df(df: pd.DataFrame) -> pd.DataFrame:
    d = df.rename(columns={c: plain(c) for c in df.columns})
    for c in d.columns:
        if not (pd.api.types.is_numeric_dtype(d[c]) or pd.api.types.is_bool_dtype(d[c])):
            d[c] = d[c].map(plain)
    return d


def install_plain_widgets():
    """Every widget label, help text and option label passes through plain(); option VALUES are unchanged."""
    from streamlit.delta_generator import DeltaGenerator as DG
    if getattr(DG, "_rr_plain", False):
        return
    names = ("number_input", "selectbox", "slider", "checkbox", "toggle", "text_input", "radio", "select_slider",
             "multiselect", "expander", "button", "download_button", "tabs")

    def wrap(fn, name):
        def inner(self, *a, **kw):
            a = list(a)
            if name == "tabs":
                if a:
                    a[0] = [plain(t) for t in a[0]]
            elif a and isinstance(a[0], str):
                a[0] = plain(a[0])
            elif isinstance(kw.get("label"), str):
                kw["label"] = plain(kw["label"])
            if isinstance(kw.get("help"), str):
                kw["help"] = plain(kw["help"])
            if name in ("selectbox", "radio", "select_slider", "multiselect"):
                ff = kw.get("format_func")
                kw["format_func"] = (lambda v, ff=ff: plain(str(ff(v)))) if ff else (lambda v: plain(str(v)))
            return fn(self, *a, **kw)
        inner.__wrapped__ = fn
        return inner
    for n in names:
        if hasattr(DG, n):
            setattr(DG, n, wrap(getattr(DG, n), n))
    for n in names:                      # module-level st.<widget> are bound to the main DeltaGenerator
        if hasattr(st, n):
            setattr(st, n, getattr(st._main, n))
    DG._rr_plain = True
