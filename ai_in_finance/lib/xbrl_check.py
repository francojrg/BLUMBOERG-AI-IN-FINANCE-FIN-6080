"""
Zweitpruefung roter Zahlen gegen die XBRL-Daten der SEC (eigene Erweiterung, 9.12.; kein Sprachmodell).

Eine Zahl, die der Faktencheck in den Quellen des Agenten nicht findet, wird in den XBRL "company facts" der Firma
gesucht: die Abschlusswerte, so wie die Firma sie bei der SEC eingereicht hat (US-GAAP oder IFRS). Gezaehlt wird nur,
wenn (1) der Betrag innerhalb der Rundung des Textes einem Jahreswert des Geschaeftsjahrs oder des Vorjahrs entspricht
und (2) die Kennzahl des Tags (z. B. "Revenues", "OperatingIncomeLoss") ein Wort mit dem Satz teilt (Umsatz, Ergebnis,
Cash, Schulden ...). Damit sind Zufallstreffer seltener, aber nicht ausgeschlossen; die Seite nennt deshalb das Tag.
Prozentwerte stehen nicht in XBRL und bleiben rot. Ergebnis: <Report>_xbrlcheck.json neben dem PDF.
Eine Websuche ist bewusst nicht vorgesehen: Sie faende fast jede Zahl irgendwo, auch auf abgeschriebenen Seiten.
"""
import json
import os
import re
import time
from pathlib import Path

AIF = Path(__file__).resolve().parents[1]
STORE = AIF / "research" / "scorecard"
CANON = {"revenue": "revenue", "revenues": "revenue", "sales": "revenue", "income": "income", "profit": "income",
         "earnings": "income", "loss": "income", "cash": "cash", "debt": "debt", "borrowings": "debt", "notes": "debt",
         "assets": "assets", "liabilities": "liabilities", "equity": "equity", "expenses": "expense",
         "expense": "expense", "costs": "cost", "cost": "cost", "dividends": "dividend", "dividend": "dividend",
         "repurchase": "repurchase", "repurchases": "repurchase", "buybacks": "repurchase", "buyback": "repurchase",
         "capital": "capex", "capex": "capex", "expenditure": "capex", "expenditures": "capex", "tax": "tax",
         "taxes": "tax", "operating": "operating", "gross": "gross", "net": "net", "eps": "eps", "share": "share",
         "research": "research", "development": "research", "goodwill": "goodwill", "inventory": "inventory",
         "receivable": "receivable", "receivables": "receivable", "depreciation": "depreciation",
         "amortization": "depreciation", "interest": "interest", "marketing": "marketing", "payments": "payment"}
STRONG = {"revenue", "cash", "debt", "assets", "liabilities", "equity", "dividend", "repurchase", "capex", "tax",
          "research", "goodwill", "inventory", "receivable", "depreciation", "interest", "marketing", "eps",
          "operating", "gross", "income", "expense", "cost"}


def _words(s):
    return {CANON[w] for w in re.findall(r"[a-z]+", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s).lower()) if w in CANON}


def facts_for(ticker):
    """XBRL company facts (us-gaap und ifrs-full) der Firma, 7 Tage zwischengespeichert."""
    t = str(ticker).upper()
    cache = STORE / f"_xbrl_{t}.json"
    if cache.exists() and time.time() - cache.stat().st_mtime < 7 * 86400:
        return json.load(open(cache, encoding="utf-8"))
    from .funds import _headers, _sec
    from .scorecard import _cik
    h = _headers()
    cik = _cik(t, h)
    if not cik:
        return {}
    f = _sec(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", h).json().get("facts") or {}
    out = {k: f[k] for k in ("us-gaap", "ifrs-full") if k in f}
    STORE.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(cache, "w", encoding="utf-8"))
    return out


def annual_values(facts, fyear):
    """[(Tag, Einheit, Wert, Periodenende)] fuer Jahreswerte (FY) mit Ende im Geschaeftsjahr oder im Vorjahr."""
    years = {str(int(fyear)), str(int(fyear) - 1)}
    out = []
    for tax in facts.values():
        for tag, d in tax.items():
            for unit, rows in (d.get("units") or {}).items():
                for r in rows:
                    if r.get("fp") != "FY" or str(r.get("end", ""))[:4] not in years:
                        continue
                    if r.get("form") not in ("10-K", "10-K/A", "20-F", "20-F/A", "40-F"):
                        continue
                    out.append((tag, unit, float(r["val"]), r["end"]))
    return out


def recheck(fc, facts, fyear):
    """Rote Zahlen eines Faktenchecks gegen XBRL pruefen. Rueckgabe: {"checked", "found", "items": [...]}."""
    vals = annual_values(facts, fyear)
    items, checked = [], 0
    for c in fc.get("unmatched") or []:
        if c.get("kind") not in ("money", "plain") or c.get("value") is None:
            continue
        checked += 1
        cw = _words(c.get("context") or "") & STRONG
        if not cw:
            continue
        dec = c.get("decimals") or 0
        hit = None
        for tag, unit, v, end in vals:
            tw = _words(tag)
            if not (tw & cw):
                continue
            if c.get("money_mn") is not None and "/" not in unit and unit != "shares":
                scale = c["money_mn"] / c["value"] if c["value"] else 1
                tol = max(0.5 * 10 ** (-dec) * scale, 0.002 * abs(c["money_mn"]))
                ok = abs(abs(v) / 1e6 - abs(c["money_mn"])) <= tol + 1e-9
            elif "/" in unit:                                  # EPS: USD/shares
                ok = abs(abs(v) - abs(c["value"])) <= 0.5 * 10 ** (-dec) + 1e-9
            else:
                continue
            if ok:
                hit = {"tag": tag, "unit": unit, "value": v, "end": end}
                break
        if hit:
            items.append({"text": c["text"], "context": c.get("context", ""), "section": c.get("section"), **hit})
    return {"checked": checked, "found": len(items), "items": items}


def recheck_file(ticker, pdf_path, fyear, facts=None):
    """Faktencheck-Datei eines Reports lesen, rote Zahlen pruefen, <Report>_xbrlcheck.json schreiben."""
    base = os.path.splitext(str(pdf_path))[0]
    fc = json.load(open(base + "_factcheck.json", encoding="utf-8"))
    res = recheck(fc, facts if facts is not None else facts_for(ticker), fyear)
    res.update({"ticker": str(ticker).upper(), "fyear": str(fyear), "created": time.strftime("%Y-%m-%dT%H:%M:%S")})
    json.dump(res, open(base + "_xbrlcheck.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return res
