"""
Watchlist der App: Titel, die man beobachtet, ohne sie im Depot zu haben (research/app_watchlist.json, bleibt lokal).

- Bearbeiten im Portfolio-Reiter (hinzufuegen, Notiz, entfernen).
- Die Automatik nimmt die Watchlist mit (News, auf Wunsch Annual Report und Earnings Review), die News-Seite zeigt ihre
  Meldungen. Portfolio Review und Brief bleiben beim Depot.
"""
import json
import re
from datetime import date
from pathlib import Path

AIF = Path(__file__).resolve().parents[1]
PATH = AIF / "research" / "app_watchlist.json"
TICKER_RE = re.compile(r"^[A-Z0-9][A-Z0-9.\-]{0,11}$")


def load():
    try:
        return json.load(open(PATH, encoding="utf-8"))
    except Exception:
        return []


def tickers():
    return [w["ticker"] for w in load()]


def _save(items):
    PATH.parent.mkdir(parents=True, exist_ok=True)
    json.dump(items, open(PATH, "w", encoding="utf-8"), indent=2, ensure_ascii=False)


def check_symbol(t):
    """Kennt Yahoo Finance das Symbol? Rueckgabe (gefunden, Vorschlaege). Ohne Netz: (None, []), dann wird nicht
    blockiert. Vorschlaege: [(Symbol, Name, Boerse)] aus der Yahoo-Suche, z. B. TSMC -> TSM, 2GB -> 2GB.DE."""
    try:
        import yfinance as yf
    except Exception:
        return None, []
    try:
        h = yf.Ticker(t).history(period="5d")
        if h is not None and len(h) > 0:
            return True, []
    except Exception:
        pass
    home = {"NYQ": 0, "NMS": 0, "NGM": 0, "NCM": 0, "ASE": 0, "PCX": 0, "GER": 1, "LSE": 1, "PAR": 1, "AMS": 1, "EBS": 1,
            "MIL": 1, "CPH": 1, "TOR": 1}                      # Hauptboersen zuerst, Zweitnotierungen danach

    def _search(q, base=0):
        out = []
        for i, x in enumerate(yf.Search(q, max_results=15, news_count=0, lists_count=0).quotes or []):
            if x.get("symbol") and str(x.get("quoteType", "")).upper() in ("EQUITY", "ETF"):
                out.append((home.get(str(x.get("exchange") or ""), 2), base + i, str(x["symbol"]).upper(),
                            str(x.get("shortname") or x.get("longname") or ""),
                            str(x.get("exchDisp") or x.get("exchange") or "")))
        return out

    try:
        sug = _search(t)
    except Exception:
        return None, []
    # Die Symbolsuche findet oft nur Zweitnotierungen (TSMC -> TSMC34.SA). Deshalb mit den Firmennamen der Treffer
    # noch einmal suchen; so kommt die Hauptnotierung dazu (Taiwan Semiconductor -> TSM).
    names = []
    for x in sug[:4]:
        w = _re_words(x[3])
        if len(w) >= 2 and " ".join(w[:2]) not in names:
            names.append(" ".join(w[:2]))
    for n in names[:2]:
        try:
            sug += _search(n, base=100)
        except Exception:
            break
    seen, out = set(), []
    for x in sorted(sug):
        if x[2] not in seen:
            seen.add(x[2])
            out.append(x[2:])
    return (False, out[:4]) if out else (None, [])


def _re_words(name):
    """Die ersten ausgeschriebenen Woerter eines Firmennamens (mindestens vier Buchstaben), fuer die Namenssuche."""
    w = []
    for x in str(name or "").split():
        if x.isalpha() and len(x) >= 4:
            w.append(x.title())
        else:
            break
    return w


def add(ticker, note=""):
    """Rueckgabe (ok, Meldung). Ein Symbol, das Yahoo nicht kennt, wird mit Vorschlaegen abgelehnt (sonst steht es
    ohne Kurs, Termine und News in der Liste)."""
    t = str(ticker or "").strip().upper().replace(" ", "")
    if not TICKER_RE.match(t):
        return False, "Enter a ticker in Yahoo format, e.g. NVDA, ASML.AS or SAP.DE"
    items = load()
    if any(w["ticker"] == t for w in items):
        return False, f"{t} is already on the watchlist"
    found, sug = check_symbol(t)
    if found is False and not any(x[0] == t for x in sug):
        opts = "; ".join(f"{x[0]} ({x[1]}{', ' + x[2] if x[2] else ''})" for x in sug)
        return False, f"Yahoo Finance has no symbol {t}. Did you mean: {opts}?"
    items.append({"ticker": t, "note": str(note or "").strip()[:200], "added": date.today().isoformat()})
    _save(items)
    return True, f"{t} added" + ("" if found else " (could not check the symbol with Yahoo Finance)")


def remove(ticker):
    _save([w for w in load() if w["ticker"] != str(ticker).upper()])


def set_note(ticker, note):
    items = load()
    for w in items:
        if w["ticker"] == str(ticker).upper():
            w["note"] = str(note or "").strip()[:200]
    _save(items)


def payload(portfolio=(), refresh=False):
    """Zeilen fuer das Widget: Kurs, Tagesveraenderung, naechste Zahlen, News der letzten 7 Tage, Research vorhanden."""
    items = load()
    if not items:
        return []
    ts = [w["ticker"] for w in items]
    quotes, events, news, reports = {}, {}, {}, set()
    try:
        from .home_data import quotes as _q
        quotes = (_q(ts, refresh=refresh, cache_path=AIF / "research" / "watchlist_quotes.json") or {}).get("data") or {}
    except Exception:
        pass
    try:
        from .events import events as _ev
        for e in (_ev(ts, cache_path=AIF / "research" / "watchlist_events.json") or {}).get("upcoming", []):
            if e.get("type") == "Quarterly results" and e["ticker"] not in events:
                events[e["ticker"]] = e["date"]
    except Exception:
        pass
    try:
        from .news_tracker import load_store
        since = date.fromordinal(date.today().toordinal() - 7).isoformat()
        for s in load_store():
            t = str(s.get("ticker", "")).upper()
            if t in ts and s.get("date", "")[:10] >= since and s.get("relevant", True):
                news[t] = news.get(t, 0) + 1
    except Exception:
        pass
    try:
        from .company_data import companies
        reports = {c["t"] for c in companies()}
    except Exception:
        pass
    port = {p.upper() for p in portfolio}
    return [{"t": w["ticker"], "note": w.get("note", ""), "added": w.get("added"),
             "price": (quotes.get(w["ticker"]) or {}).get("price"), "chg": (quotes.get(w["ticker"]) or {}).get("chg"),
             "earn": events.get(w["ticker"]), "news7": news.get(w["ticker"], 0), "report": w["ticker"] in reports,
             "in_portfolio": w["ticker"] in port} for w in items]


FCF_CACHE = AIF / "research" / "watchlist_fcf.json"


def fcf_yields(ts, max_age_days=3):
    """Free-Cashflow-Rendite (FCF der letzten 12 Monate / Marktkapitalisierung) von Yahoo Finance, je Ticker
    hoechstens alle max_age_days neu geholt. Rueckgabe {ticker: Rendite oder None}."""
    import time
    try:
        cache = json.load(open(FCF_CACHE, encoding="utf-8"))
    except Exception:
        cache = {}
    now, out, changed = time.time(), {}, False
    for t in ts:
        c = cache.get(t)
        if c and now - c.get("ts", 0) < max_age_days * 86400:
            out[t] = c.get("y")
            continue
        y = None
        try:
            import yfinance as yf
            i = yf.Ticker(t).info or {}
            fcf, mcap = i.get("freeCashflow"), i.get("marketCap")
            y = float(fcf) / float(mcap) if fcf is not None and mcap else None
        except Exception:
            y = (c or {}).get("y")
        cache[t], out[t], changed = {"y": y, "ts": now}, y, True
    if changed:
        try:
            FCF_CACHE.write_text(json.dumps(cache), encoding="utf-8")
        except OSError:
            pass
    return out


def compact(portfolio=()):
    """Kurze Watchlist fuer die Portfolio-Seite: Ticker, Kurs, Tagesveraenderung, FCF-Rendite."""
    rows = payload(portfolio)
    fy = fcf_yields([r["t"] for r in rows]) if rows else {}
    return [{"t": r["t"], "price": r["price"], "chg": r["chg"], "fcfy": fy.get(r["t"]), "note": r["note"]} for r in rows]
