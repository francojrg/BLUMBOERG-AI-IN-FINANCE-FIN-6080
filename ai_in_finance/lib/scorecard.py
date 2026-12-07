"""
Financial Scorecard je Firma (eigene Erweiterung): die Standardkennzahlen Quartal fuer Quartal, damit man Trends bei
Wachstum und Margen verfolgen kann. Kein Sprachmodell.

Quellen
1. Yahoo Finance (Quartalsabschluesse ueber yfinance, meist die letzten fuenf Quartale): Umsatz, Margen, Free Cash Flow,
   EPS, Bilanzkennzahlen. Dieselbe Rechnung wie im Earnings Review (quarterly_data._period_metrics).
2. SEC EDGAR (XBRL "company facts", kostenlos): aeltere Quartale fuer Umsatz, Brutto-, operative und Nettomarge und EPS.
   Nur fuer Firmen mit 10-Q/10-K (US-GAAP). Das vierte Quartal steht nicht in den Meldungen und wird als Jahr minus
   drei Quartale berechnet. Auslaendische Emittenten mit 20-F (z. B. ASML, TSMC) haben keine Quartalsdaten bei der SEC.
Jeder Abruf wird in research/scorecard/<TICKER>.json abgelegt und mit dem Bestand zusammengefuehrt (Yahoo geht vor
SEC, neu geht vor alt); die Reihe waechst also mit jedem Quartal weiter.
"""
import json
import time
from datetime import date, datetime
from pathlib import Path

AIF = Path(__file__).resolve().parents[1]
STORE = AIF / "research" / "scorecard"

# (Kennzahl, Einheit, gute Richtung, Schwelle fuer "stabil", Gruppe)
ROWS = [
    ("Revenue", "mn", "up", 0.02, "Growth and margins"),
    ("Revenue growth y/y", "pct", "up", 0.02, "Growth and margins"),
    ("Gross margin", "pct", "up", 0.005, "Growth and margins"),
    ("Operating margin", "pct", "up", 0.01, "Growth and margins"),
    ("Opex in % of revenue", "pct", "down", 0.01, "Growth and margins"),
    ("Net margin", "pct", "up", 0.01, "Growth and margins"),
    ("Free cash flow margin", "pct", "up", 0.02, "Growth and margins"),
    ("Diluted EPS", "usd", "up", 0.005, "Growth and margins"),
    ("Cash and short-term investments", "mn", "up", 0.03, "Balance sheet"),
    ("Net cash (debt)", "mn", "up", 0.03, "Balance sheet"),
    ("Current ratio", "x", "up", 0.05, "Balance sheet"),
    ("Days sales outstanding", "days", "down", 2.0, "Balance sheet"),
    ("Share count", "mn", "down", 0.005, "Balance sheet"),
]


def _path(t):
    return STORE / f"{str(t).upper()}.json"


def load(t):
    try:
        return json.load(open(_path(t), encoding="utf-8"))
    except Exception:
        return {}


def _save(t, d):
    STORE.mkdir(parents=True, exist_ok=True)
    json.dump(d, open(_path(t), "w", encoding="utf-8"), indent=1)


def _label(end, fy_month):
    """Geschaeftsquartal aus Stichtag und Monat des Geschaeftsjahresendes, z. B. 2026-09-30 mit FY-Ende Dezember -> Q3 FY2026."""
    d = date.fromisoformat(end)
    delta = (d.month - fy_month) % 12
    q = 4 if delta == 0 else max(1, min(4, round(delta / 3)))
    return f"Q{q} FY{d.year if d.month <= fy_month else d.year + 1}"


def _clean(m):
    out = {}
    for k, v in (m or {}).items():
        try:
            f = float(v)
            if f == f and abs(f) != float("inf"):
                out[k] = f
        except (TypeError, ValueError):
            pass
    return out


# =============================================================== Yahoo
def fetch_yahoo(t):
    """Alle Quartale, die Yahoo liefert. Rueckgabe: {"quarters": {end: {...}}, "currency", "fy_month"} oder {"error"}."""
    import pandas as pd
    from . import quarterly_data as qd
    tk = qd._ticker(t)
    qi, qb, qc = qd._get(tk, "quarterly_income_stmt"), qd._get(tk, "quarterly_balance_sheet"), qd._get(tk, "quarterly_cashflow")
    ai = qd._get(tk, "income_stmt")
    if qi is None:
        return {"error": "no quarterly statements on Yahoo Finance"}
    cols = sorted(c for c in qi.columns if qd._row(qi, qd.REV, c))
    if not cols:
        return {"error": "no quarterly revenue on Yahoo Finance"}
    fy_month = 12
    if ai is not None:
        ac = sorted(c for c in ai.columns if qd._row(ai, qd.REV, c))
        if ac:
            fy_month = pd.Timestamp(ac[-1]).month
    out = {}
    for c in cols:
        ya = qd._year_ago(cols, c)
        m = qd._period_metrics(qi, qb, qc, c, prev_rev=qd._row(qi, qd.REV, ya) if ya is not None else None)
        end = str(pd.Timestamp(c).date())
        out[end] = {"end": end, "label": _label(end, fy_month), "src": "Yahoo", "m": _clean(m)}
    cur = None
    try:
        cur = (tk.info or {}).get("financialCurrency")
    except Exception:
        pass
    return {"quarters": out, "currency": cur, "fy_month": fy_month}


# =============================================================== SEC (XBRL company facts)
REV_TAGS = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
            "RevenueFromContractWithCustomerIncludingAssessedTax", "RevenuesNetOfInterestExpense"]
TAGS = {"gp": ["GrossProfit"], "cost": ["CostOfRevenue", "CostOfGoodsAndServicesSold"], "op": ["OperatingIncomeLoss"],
        "ni": ["NetIncomeLoss"], "eps": ["EarningsPerShareDiluted"]}


def _cik(t, h):
    f = STORE / "_cik.json"
    try:
        m = json.load(open(f, encoding="utf-8"))
    except Exception:
        m = {}
    if not m or time.time() - m.get("_ts", 0) > 30 * 86400:
        from .funds import _sec
        rows = _sec("https://www.sec.gov/files/company_tickers.json", h).json().values()
        m = {str(r["ticker"]).upper(): int(r["cik_str"]) for r in rows}
        m["_ts"] = time.time()
        STORE.mkdir(parents=True, exist_ok=True)
        json.dump(m, open(f, "w", encoding="utf-8"))
    return m.get(str(t).upper().replace(".", "-"))


def _series(facts, tags):
    """({end: Quartalswert}, {end: Jahreswert}) ueber alle Tags der Liste zusammen: Firmen wechseln das Tag im Lauf der
    Jahre (z. B. Revenues -> RevenueFromContractWithCustomer...). Je Zeitraum gilt die juengste Meldung; steht derselbe
    Zeitraum unter mehreren Tags, gilt das Tag, das weiter vorn in der Liste steht."""
    q, y = {}, {}
    for tag in reversed(tags):
        node = (facts.get(tag) or {}).get("units") or {}
        rows = next((v for k, v in node.items() if k.startswith("USD")), None)
        if not rows:
            continue
        for r in sorted(rows, key=lambda r: str(r.get("filed") or "")):
            try:
                days = (date.fromisoformat(r["end"]) - date.fromisoformat(r["start"])).days
                val = float(r["val"])
            except Exception:
                continue
            if 80 <= days <= 100:
                q[r["end"]] = val
            elif 350 <= days <= 380:
                y[r["end"]] = val
    return q, y


def _with_q4(q, y):
    """Viertes Quartal = Jahr minus die drei Quartale, die in diesem Geschaeftsjahr liegen."""
    out = dict(q)
    for end, val in y.items():
        if end in out:
            continue
        e = date.fromisoformat(end)
        inside = [v for k, v in q.items() if 0 < (e - date.fromisoformat(k)).days < 300]
        if len(inside) == 3:
            out[end] = val - sum(inside)
    return out


def parse_sec(facts, fy_month=12):
    """Quartale aus den XBRL-Daten einer Firma (dict 'us-gaap'). Rueckgabe: {end: {...}}."""
    rq, ry = _series(facts, REV_TAGS)
    rev = _with_q4(rq, ry)
    if not rev:
        return {}
    ser = {k: _with_q4(*_series(facts, v)) for k, v in TAGS.items()}
    ends = sorted(rev)
    out = {}
    for end in ends:
        r = rev[end]
        if not r:
            continue
        m = {"Revenue": r / 1e6}
        e = date.fromisoformat(end)
        ya = next((k for k in ends if abs((e - date.fromisoformat(k)).days - 365) <= 20), None)
        if ya and rev.get(ya):
            m["Revenue growth y/y"] = r / rev[ya] - 1
        gp = ser["gp"].get(end)
        if gp is None and ser["cost"].get(end) is not None:
            gp = r - ser["cost"][end]
        if gp is not None:
            m["Gross margin"] = gp / r
        if ser["op"].get(end) is not None:
            m["Operating margin"] = ser["op"][end] / r
        if ser["ni"].get(end) is not None:
            m["Net margin"] = ser["ni"][end] / r
        if ser["eps"].get(end) is not None:
            m["Diluted EPS"] = ser["eps"][end]
        out[end] = {"end": end, "label": _label(end, fy_month), "src": "SEC", "m": _clean(m)}
    return out


def fetch_sec(t, fy_month=12):
    from .funds import _headers, _sec
    h = _headers()
    cik = _cik(t, h)
    if not cik:
        return {}
    try:
        facts = _sec(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", h).json().get("facts") or {}
    except Exception:
        return {}
    return parse_sec(facts.get("us-gaap") or {}, fy_month)


# =============================================================== Zusammenfuehren, Ausgabe
def _same(a, b):
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days) <= 20


def refresh(t, sec=True, force_sec=False):
    """Yahoo (und einmal im Monat SEC) abrufen und mit dem Bestand zusammenfuehren. Rueckgabe: gespeicherter Stand."""
    d = load(t)
    old = {q["end"]: q for q in d.get("quarters") or []}
    y = fetch_yahoo(t)
    if y.get("error") and not old:
        d.update({"ticker": str(t).upper(), "error": y["error"], "updated": datetime.now().isoformat(timespec="minutes")})
        _save(t, d)
        return d
    fy_month = y.get("fy_month") or d.get("fy_month") or 12
    merged = dict(old)
    if sec and (force_sec or time.time() - d.get("sec_ts", 0) > 25 * 86400):
        try:
            got = fetch_sec(t, fy_month)
            merged = {k: v for k, v in merged.items() if v.get("src") != "SEC"}      # SEC-Teil immer frisch
            for end, q in sorted(got.items())[-20:]:
                hit = next((k for k in merged if _same(k, end)), None)
                if hit is None or merged[hit].get("src") == "SEC":
                    merged.pop(hit, None)
                    merged[end] = q
            d["sec_ts"] = time.time()
        except Exception as ex:
            d["sec_note"] = str(ex)[:120]
    for end, q in (y.get("quarters") or {}).items():       # Yahoo geht vor: vollstaendiger (Cashflow, Bilanz)
        hit = next((k for k in merged if _same(k, end)), None)
        prev = merged.pop(hit, None) if hit else None
        if prev:                                           # Werte behalten, die Yahoo nicht (mehr) liefert, z. B. Wachstum
            q = {**q, "m": {**prev.get("m", {}), **q["m"]}}
        merged[end] = q
    qs = [merged[k] for k in sorted(merged)]
    for i, q in enumerate(qs):                             # Wachstum aus dem Bestand nachtragen, wo es fehlt
        if "Revenue growth y/y" not in q["m"] and q["m"].get("Revenue"):
            ya = next((p for p in qs[:i] if abs((date.fromisoformat(q["end"]) - date.fromisoformat(p["end"])).days - 365) <= 20), None)
            if ya and ya["m"].get("Revenue"):
                q["m"]["Revenue growth y/y"] = q["m"]["Revenue"] / ya["m"]["Revenue"] - 1
    d.update({"ticker": str(t).upper(), "quarters": qs, "fy_month": fy_month, "error": None,
              "currency": y.get("currency") or d.get("currency"), "updated": datetime.now().isoformat(timespec="minutes")})
    _save(t, d)
    return d


def refresh_all(tickers, log=None):
    out = {}
    for t in tickers:
        try:
            d = refresh(t)
            out[t] = d.get("error") or f"{len(d.get('quarters') or [])} quarters"
        except Exception as ex:
            out[t] = str(ex)[:120]
        if log:
            log(f"{t}: {out[t]}")
    return out


def _verdict(unit, good, thr, now, before):
    if now is None or before is None:
        return "n/a"
    diff = now - before
    rel = diff if unit in ("pct", "usd", "days", "x") else (diff / abs(before) if before else 0)
    if abs(rel) < thr:
        return "stable"
    return "better" if (diff > 0) == (good == "up") else "worse"


def fmt(v, unit):
    if v is None:
        return "–"
    if unit == "pct":
        return f"{v * 100:.1f}%"
    if unit == "usd":
        return f"{v:.2f}"
    if unit == "x":
        return f"{v:.2f}x"
    if unit == "days":
        return f"{v:.0f}"
    return f"({abs(v):,.0f})" if v < 0 else f"{v:,.0f}"


def payload(t, n=8):
    """Fuer die Anzeige: die letzten n Quartale, je Kennzahl Wert, Vergleich mit dem Vorjahresquartal und Trend."""
    d = load(t)
    qs = d.get("quarters") or []
    if not qs:
        return {"ticker": str(t).upper(), "quarters": [], "rows": [], "error": d.get("error"), "updated": d.get("updated")}
    show = qs[-n:]

    def year_ago(q):
        return next((p for p in qs if abs((date.fromisoformat(q["end"]) - date.fromisoformat(p["end"])).days - 365) <= 20), None)

    rows = []
    for name, unit, good, thr, group in ROWS:
        cells, any_val = [], False
        for q in show:
            v = q["m"].get(name)
            ya = year_ago(q)
            b = ya["m"].get(name) if ya else None
            any_val = any_val or v is not None
            cells.append({"v": v, "txt": fmt(v, unit), "ya": fmt(b, unit) if b is not None else None,
                          "verdict": _verdict(unit, good, thr, v, b)})
        if not any_val:
            continue
        series = [q["m"].get(name) for q in qs[-12:]]
        vals = [c["v"] for c in cells if c["v"] is not None]
        tv = _verdict(unit, good, thr, vals[-1], vals[0]) if len(vals) >= 3 else "n/a"
        rows.append({"name": name, "unit": unit, "group": group, "cells": cells, "series": series,
                     "trend": {"better": "improving", "worse": "deteriorating", "stable": "stable"}.get(tv, "n/a")})
    return {"ticker": str(t).upper(), "currency": d.get("currency"), "updated": d.get("updated"),
            "quarters": [{"label": q["label"], "end": q["end"], "src": q.get("src")} for q in show],
            "rows": rows, "n_all": len(qs), "sources": sorted({q.get("src") or "?" for q in qs}), "error": None}
