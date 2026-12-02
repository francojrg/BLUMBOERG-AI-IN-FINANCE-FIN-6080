"""
Portfolio-Analyse fuer mehrere Zeitfenster (1, 3, 5 Jahre) und mit den eigenen Renditeerwartungen - eigene Erweiterung.

Bisher rechnete der Portfolio-Review Risiko, Optimierung und Backtest nur einmal mit 3 Jahren Historie. Die Kurse
werden ohnehin fuer 8 Jahre geladen; hier werden dieselben Rechnungen (portfolio_engine.analyze und .backtest, reines
Python, kein Sprachmodell) fuer 1 und 5 Jahre wiederholt und als "variants" im Dashboard gespeichert. Die App schaltet
zwischen den Fenstern um, ohne neu zu rechnen.

Eigene Renditeerwartungen: erwartete 12-Monats-Rendite aus dem Prognosemodell (lib/forward_model.py, Kursziel plus
Dividende), sofern nicht aelter als MODEL_DAYS. Damit rechnet analyze() zusaetzlich die Strategie "Max Sharpe (own
targets)" und fuer jede Strategie die erwartete Rendite nach den eigenen Kurszielen.
"""
import json
from datetime import date, datetime, timedelta
from pathlib import Path

from . import portfolio_engine as pe

AIF = Path(__file__).resolve().parents[1]
DASH = AIF / "research" / "portfolio_dashboard.json"
YEARS = (1, 3, 5)
MODEL_DAYS = 60


def model_returns(tickers, build_missing=False):
    """{Ticker: erwartete 12-Monats-Rendite} aus dem Prognosemodell. build_missing: fehlende Modelle ohne KI anlegen
    (Yahoo-Daten, kostenlos; ETFs und Titel ohne Abschluss werden uebersprungen)."""
    from . import forward_model as fm
    out = {}
    cutoff = (date.today() - timedelta(days=MODEL_DAYS)).isoformat()
    for t in tickers:
        o = fm.latest(t)
        if (not o or (o.get("created") or "") < cutoff) and build_missing:
            try:
                o = fm.run(t, trigger="portfolio review", use_ai=False)
            except Exception:
                o = None
        if o and (o.get("created") or "")[:10] >= cutoff and o.get("ret") is not None:
            out[t] = float(o["ret"])
    return out


def _slim(a, bt):
    """Nur die vom Zeitfenster abhaengigen Teile, im Format des Dashboards."""
    from .html_site import _weekly
    tick = list(a.get("tickers") or [])
    d = {"years_hist": a.get("years_hist"), "stats": a.get("stats"), "bench_stats": a.get("bench_stats"),
         "opt_stats": a.get("opt_stats"),
         "opt_weights": {k: dict(zip(tick, [float(x) for x in v])) for k, v in (a.get("opt") or {}).items()},
         "risk": {p["ticker"]: {"vol": p.get("vol"), "risk_contrib": p.get("risk_contrib")} for p in a.get("positions") or []},
         "curve_port": _weekly(a.get("port_curve")), "curve_bench": _weekly(a.get("bench_curve"))}
    if bt:
        d["backtest"] = {"start": bt.get("start"), "end": bt.get("end"), "stats": bt.get("stats"),
                         "lookback_years": bt.get("lookback_years"),
                         "curves": {k: _weekly(v) for k, v in (bt.get("curves") or {}).items()}}
    return d


def variants(a, bt, portfolio, rf=0.02, cap=0.10, sector_cap=0.35, run_backtest=True, mu_model=None, log=print):
    """Analyse und Backtest fuer alle Zeitfenster; das vorhandene Fenster (a, bt) wird uebernommen."""
    out = {}
    sectors = [a["fund"][t]["sector"] for t in a["tickers"]]
    for y in YEARS:
        try:
            if y == a.get("years_hist"):
                ay, by = a, bt
            else:
                ay = pe.analyze(portfolio, years_hist=y, rf=rf, cap=cap, sector_cap=sector_cap, prices=a["prices"],
                                curr=None, fund=a["fund"], mu_model=mu_model)
                by = pe.backtest(a["prices"], a["tickers"], a["weights"][a["tickers"]].values, lookback_years=y, rf=rf,
                                 cap=cap, sectors=sectors, sector_cap=sector_cap) if run_backtest else None
            out[str(y)] = _slim(ay, by)
        except Exception as ex:
            log(f"Zeitfenster {y} Jahre nicht berechnet: {ex}")
    return out


def refresh(path=None, log=print):
    """Zeitfenster und eigene Renditeerwartungen fuer das bestehende Dashboard nachrechnen (Kurse von Yahoo, etwa
    30-60 Sekunden, kein Sprachmodell). Bestand = die Gewichte des letzten Portfolio-Reviews."""
    from .html_site import _clean
    path = Path(path or DASH)
    dash = json.load(open(path, encoding="utf-8"))
    pos = [p for p in dash.get("positions") or [] if p.get("weight")]
    if not pos:
        raise RuntimeError("no positions in the portfolio dashboard – run the portfolio review first")
    portfolio = [{"ticker": p["ticker"], "weight": float(p["weight"])} for p in pos]
    tickers = [p["ticker"] for p in portfolio]
    prices, curr = pe.download_prices(tickers + list(pe.BENCHMARKS.values()))
    fund = pe.fundamentals(tickers)
    mu_model = model_returns(tickers)
    cap, sector_cap, rf = dash.get("cap") or 0.10, dash.get("sector_cap") or 0.35, dash.get("rf") or 0.02
    a = pe.analyze(portfolio, years_hist=dash.get("years_hist") or 3, rf=rf, cap=cap, sector_cap=sector_cap,
                   prices=prices, curr=curr, fund=fund, mu_model=mu_model)
    sectors = [a["fund"][t]["sector"] for t in a["tickers"]]
    bt = pe.backtest(prices, a["tickers"], a["weights"][a["tickers"]].values, lookback_years=a["years_hist"], rf=rf,
                     cap=cap, sectors=sectors, sector_cap=sector_cap)
    dash["variants"] = _clean(variants(a, bt, portfolio, rf=rf, cap=cap, sector_cap=sector_cap, mu_model=mu_model, log=log))
    dash["variants_asof"] = datetime.now().isoformat(timespec="minutes")
    dash["model_returns"] = mu_model
    json.dump(dash, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    return dash["variants"]
