"""
Analystenkonsens und Ergebnishistorie je Firma (Yahoo Finance ueber yfinance, eigene Erweiterung).

payload(t) liefert:
- rec:  Empfehlungen der Analysten (bullish = Strong Buy + Buy, neutral = Hold, bearish = Sell + Strong Sell) und ein
        Gesamturteil aus dem Durchschnitt (1 = Strong Buy ... 5 = Strong Sell)
- pt:   Kursziele (niedrigstes, Durchschnitt, hoechstes) und der aktuelle Kurs
- eps:  Gewinn je Aktie je Quartal: Schaetzung und tatsaechlicher Wert, Beat / Miss / Match; das naechste Quartal nur
        mit Schaetzung
- rev:  Umsatz je Quartal (tatsaechlich) und die Konsensschaetzung fuer das laufende Quartal. Fruehere
        Umsatzschaetzungen liefert Yahoo nicht, deshalb gibt es fuer den Umsatz kein Beat / Miss.
Zwischengespeichert in research/consensus/<T>.json (12 Stunden). Keine Modellaufrufe.
"""
import json
import time
from datetime import timedelta
from pathlib import Path

AIF = Path(__file__).resolve().parents[1]
STORE = AIF / "research" / "consensus"
MAX_AGE_H = 12


def _num(x):
    try:
        v = float(x)
        return None if v != v else v
    except (TypeError, ValueError):
        return None


def _qlabel(report_date):
    """Quartal, das mit dieser Veroeffentlichung berichtet wird: das letzte Quartalsende mindestens zehn Tage vor dem
    Berichtstag (Kalenderquartal, nicht Geschaeftsjahr), z. B. Q3 '26."""
    import pandas as pd
    d = pd.Timestamp(report_date)
    if d.tzinfo is not None:
        d = d.tz_localize(None)
    e = d - timedelta(days=10)
    q = (e.month - 1) // 3                     # laufendes Quartal (0-3); berichtet wird das davor
    y = e.year if q else e.year - 1
    q = q if q else 4
    return f"Q{q} '{str(y)[2:]}"


def _rating(score):
    if score is None:
        return None
    for lim, lab in ((1.5, "Strong Buy"), (2.5, "Buy"), (3.5, "Hold"), (4.5, "Sell")):
        if score <= lim:
            return lab
    return "Strong Sell"


def _rec(tk):
    try:
        df = tk.recommendations_summary
    except Exception:
        df = None
    if df is None or len(df) == 0:
        return None
    row = df[df["period"] == "0m"].iloc[0] if "period" in df and (df["period"] == "0m").any() else df.iloc[0]
    sb, b, h, s, ss = (int(_num(row.get(k)) or 0) for k in ("strongBuy", "buy", "hold", "sell", "strongSell"))
    n = sb + b + h + s + ss
    if not n:
        return None
    score = (1 * sb + 2 * b + 3 * h + 4 * s + 5 * ss) / n
    return {"bull": sb + b, "neutral": h, "bear": s + ss, "n": n, "score": round(score, 2), "label": _rating(score),
            "detail": {"Strong Buy": sb, "Buy": b, "Hold": h, "Sell": s, "Strong Sell": ss}}


def _pt(tk, info):
    try:
        d = tk.analyst_price_targets or {}
    except Exception:
        d = {}
    out = {"low": _num(d.get("low")) or _num(info.get("targetLowPrice")),
           "mean": _num(d.get("mean")) or _num(info.get("targetMeanPrice")),
           "high": _num(d.get("high")) or _num(info.get("targetHighPrice")),
           "current": _num(d.get("current")) or _num(info.get("currentPrice")) or _num(info.get("regularMarketPrice")),
           "cur": info.get("currency")}
    return out if out["mean"] and out["current"] else None


def _eps(tk):
    """Quartale mit Schaetzung und Ist-Wert (aelteste zuerst), das naechste mit Schaetzung allein."""
    import pandas as pd
    rows = []
    try:
        df = tk.get_earnings_dates(limit=16)
    except Exception:
        df = None
    if df is not None and len(df):
        est_c = next((c for c in df.columns if "estimate" in c.lower()), None)
        act_c = next((c for c in df.columns if "reported" in c.lower() or "actual" in c.lower()), None)
        for ts, r in df.sort_index().iterrows():
            est, act = _num(r.get(est_c)) if est_c else None, _num(r.get(act_c)) if act_c else None
            if est is None and act is None:
                continue
            rows.append({"date": str(ts)[:10], "q": _qlabel(ts), "est": est, "act": act})
    if not rows:                                   # Ersatz: die letzten vier Quartale aus earnings_history
        try:
            eh = tk.earnings_history
        except Exception:
            eh = None
        if eh is not None and len(eh):
            for ts, r in eh.sort_index().iterrows():
                qe = pd.Timestamp(ts)                    # hier ist der Index das Quartalsende selbst
                rows.append({"date": str(ts)[:10], "q": f"Q{(qe.month - 1) // 3 + 1} '{str(qe.year)[2:]}",
                             "est": _num(r.get("epsEstimate")),
                             "act": _num(r.get("epsActual"))})
    seen, out = set(), []
    for r in rows:                                 # doppelte Termine (verschobene Daten) zusammenfassen
        if r["q"] in seen:
            out = [x for x in out if x["q"] != r["q"]]
        seen.add(r["q"])
        out.append(r)
    future = [r for r in out if r["act"] is None]
    past = [r for r in out if r["act"] is not None][-12:]
    for r in past:
        if r["est"] is None:
            r["res"] = None
            continue
        tol = max(0.005, abs(r["est"]) * 0.01)
        r["res"] = "match" if abs(r["act"] - r["est"]) <= tol else ("beat" if r["act"] > r["est"] else "miss")
        r["surprise"] = (r["act"] - r["est"]) / abs(r["est"]) if r["est"] else None
    return past + future[:1]


def _rev(tk):
    out = []
    try:
        q = tk.quarterly_income_stmt
        row = next((q.loc[k] for k in ("Total Revenue", "Operating Revenue") if k in q.index), None)
    except Exception:
        row = None
    if row is not None:
        for ts, v in sorted(row.items()):
            v = _num(v)
            if v is not None:
                e = ts.tz_localize(None) if getattr(ts, "tzinfo", None) else ts
                out.append({"date": str(ts)[:10], "q": f"Q{(e.month - 1) // 3 + 1} '{str(e.year)[2:]}", "act": v / 1e9})
    out = out[-8:]
    try:
        re_ = tk.revenue_estimate
        avg = _num(re_.loc["0q", "avg"]) if re_ is not None and "0q" in re_.index else None
    except Exception:
        avg = None
    if avg and out:
        import pandas as pd
        last = pd.Timestamp(out[-1]["date"]) + pd.DateOffset(months=3)
        out.append({"date": str(last.date()), "q": f"Q{(last.month - 1) // 3 + 1} '{str(last.year)[2:]}",
                    "act": None, "est": avg / 1e9})
    return out


def fetch(t):
    import yfinance as yf
    tk = yf.Ticker(t)
    try:
        info = tk.info or {}
    except Exception:
        info = {}
    return {"t": t.upper(), "ts": time.time(), "rec": _rec(tk), "pt": _pt(tk, info), "eps": _eps(tk), "rev": _rev(tk),
            "cur": info.get("currency"), "fin_cur": info.get("financialCurrency")}


def payload(t, refresh=False):
    """Zwischengespeicherte Daten; bei Bedarf (aelter als MAX_AGE_H oder refresh) neu von Yahoo."""
    t = t.upper()
    p = STORE / f"{t}.json"
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception:
        d = None
    if d and not refresh and time.time() - d.get("ts", 0) < MAX_AGE_H * 3600:
        return d
    try:
        new = fetch(t)
    except Exception:
        return d
    if not (new.get("rec") or new.get("pt") or new.get("eps")):
        return d or new                            # Yahoo antwortet gerade nicht: alten Stand behalten
    STORE.mkdir(parents=True, exist_ok=True)
    _rev_log(t, new)
    json.dump(new, open(p, "w", encoding="utf-8"), default=str)
    return new


def _rev_log(t, d):
    """Yahoo liefert keine alten Umsatzschaetzungen. Deshalb wird der Konsens fuer das laufende Quartal bei jedem
    Abruf festgehalten (der letzte Stand vor den Zahlen gilt) und spaeter mit dem gemeldeten Umsatz verglichen."""
    f = STORE / f"{t}_rev_estimates.json"
    try:
        log = json.load(open(f, encoding="utf-8"))
    except Exception:
        log = {}
    rows = d.get("rev") or []
    for r in rows:
        if r.get("act") is None and r.get("est"):
            log[r["q"]] = {"est": r["est"], "seen": time.strftime("%Y-%m-%d")}
    for r in rows:
        e = (log.get(r["q"]) or {}).get("est")
        if r.get("act") is not None and e:
            r["est"] = e
            diff = r["act"] / e - 1
            r["res"] = "match" if abs(diff) < 0.005 else ("beat" if diff > 0 else "miss")
            r["surprise"] = diff
    try:
        json.dump(log, open(f, "w", encoding="utf-8"), indent=1)
    except Exception:
        pass
