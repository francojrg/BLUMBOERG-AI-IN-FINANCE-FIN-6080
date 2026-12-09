"""
Platzhalter fuer Zahlen im Annual Report (seit 8.12. standardmaessig an).

Idee: Das Modell tippt Abschlusszahlen nicht mehr ab. Es schreibt eine Kennung wie {{revenue.FY2025}}, und Python
setzt beim Bau des Reports den Wert aus den Yahoo-Abschluessen ein (mit Waehrung und Einheit). Damit kann eine solche
Zahl nicht mehr falsch abgetippt, gerundet oder aus der Vorjahresspalte genommen werden; uebrig bleibt der Fehler
"falsche Kennung gewaehlt", und den sieht Python, weil die Kennung Groesse und Geschaeftsjahr nennt.

Umfang (v2, 8.12.):
- Abschlusszahlen, die lib/ratios.py kennt (Posten, Margen, Relationen, Wachstum): {{revenue.FY2025}}
- Peer-Kennzahlen aus der Tabelle des Wettbewerbs-Tools, dazu der Umsatz eines Peers als Vielfaches des eigenen:
  {{peer.V.gross_margin.FY2025}}, {{peer.AXP.revenue_vs_MA.FY2025}}
- Konsens, Kurs, Reverse DCF, implizite Rendite, Qualitaetskennzahlen und Liquiditaet aus finrobot/functional/outlook.py:
  {{cons.revenue.FY2026}}, {{market.price}}, {{rdcf.implied_growth}}, {{irr.irr}}, {{quality.altman_z}},
  {{liq.current_ratio.LQ}}
Zahlen aus dem Filing-Text (Segmente, firmeneigene Kennzahlen) schreibt das Modell weiter als Ziffern; fuer sie gilt
der Faktencheck wie bisher.

Ablauf (nur wenn der Schalter "annual.placeholders" auf der Agents-Seite auf 1 steht):
1. id_block():   Die Analyse-Tools bekommen statt der Kennzahlen-Tabelle eine Tabelle mit Kennungen und Werten.
2. TASK_NOTE:    Der Report-Agent wird angewiesen, die Platzhalter unveraendert zu uebernehmen.
3. apply():      build_annual_report ruft diese Funktion zuerst auf. Unbekannte Kennungen fuehren (hoechstens
                 MAX_REJECT-mal) zur Ablehnung mit Liste; danach werden sie als "n/a" eingesetzt. Bekannte werden
                 durch den formatierten Wert ersetzt.
4. Getippt:     Schreibt das Modell eine Zahl als Ziffern, fuer die es eine Kennung gibt, wird der Report einmal
                 (MAX_TYPED_REJECT) mit einer Liste "Zahl -> Kennung" zurueckgegeben.
5. Protokoll:    <Report>_placeholders.json neben dem PDF: eingesetzte Kennungen mit Wert und Quelle (Herkunftsliste),
                 unbekannte Kennungen, getippte Zahlen und Hinweise zum Geschaeftsjahr. Die Herkunftsliste steht
                 ausserdem als Anhang im PDF (appendix_flowables) und dient dem Faktencheck als Quelle (source_values).

Kein Modellaufruf in diesem Modul.
"""
import json
import math
import os
import re
import time
from collections import Counter

from . import ratios as R

VERSION = "v2"
MAX_REJECT = 2
MAX_TYPED_REJECT = 1
SRC_STMT = "[2] Yahoo Finance financial statements"
_REJECTS = {}
_TYPED = {}
_SYM = {}
_FACTS = {}
_EXTRA = {}      # Ticker -> {Kennung: Fakt} aus Peer-Tabelle und Konsens-Tool (beim Aufruf der Tools registriert)
_LAST = {}       # PDF-Pfad ohne Endung -> Protokoll des letzten Baus (fuer den Anhang im PDF)

ALIASES = {"free_cash_flow": "fcf", "freecashflow": "fcf", "operating_cash_flow": "ocf", "cash_from_operations": "ocf",
           "capital_expenditure": "capex", "capital_expenditures": "capex", "research_and_development": "rd",
           "r_and_d": "rd", "rnd": "rd", "diluted_eps": "eps", "earnings_per_share": "eps",
           "shareholders_equity": "equity", "stockholders_equity": "equity", "total_equity": "equity",
           "debt": "total_debt", "tax_provision": "tax", "income_tax": "tax", "cogs": "cost_of_revenue",
           "cost_of_sales": "cost_of_revenue", "sales": "revenue", "total_revenue": "revenue", "net_sales": "revenue",
           "operating_profit": "operating_income", "net_profit": "net_income", "share_repurchases": "buybacks",
           "ppe": "net_ppe", "cash_and_short_term_investments": "cash", "effective_tax_rate": "tax_rate",
           "ebit_margin": "operating_margin", "free_cash_flow_margin": "fcf_margin"}

TASK_NOTE = """

FIGURE PLACEHOLDERS (active in this run)
- The analysis results contain placeholders such as {{revenue.FY2025}} or {{operating_margin.FY2024}}. When the report
  is built, Python replaces each one with the figure from the financial statements, currency and unit included (for
  example "$32.8 billion", "16.4%", "1.03x").
- Copy placeholders unchanged into every text you pass to build_annual_report (sections, investment summary, key
  takeaways, theses). Never turn a placeholder into digits, and never write a figure that has an id in the FIGURE IDS
  tables as digits. Do not put a currency symbol, a unit or a % sign next to a placeholder.
- Use only ids from the FIGURE IDS tables. build_annual_report rejects unknown ids and lists them.
- Growth ids insert the size of the change without a sign; choose the verb (rose, fell) from the sign in the table.
- Ids exist for the company's statements, for the peers (get_competitors_analysis), and for consensus, share price,
  reverse DCF, implied return, quality scores and liquidity (get_consensus_and_liquidity); each tool result lists them.
  For a comparison with a peer's revenue use {{peer.X.revenue_vs_Y.FYyyyy}} instead of computing the ratio.
- If you write a figure as digits although an id exists, build_annual_report returns the list once for correction.
- All other figures (segment revenue and KPIs from the filing text) are written as digits as before. Inside a
  "(derived: ...)" note write digits, not placeholders."""

RESULT_NOTE = ("\n\nPLACEHOLDERS: the text above contains placeholders such as {{revenue.FY2025}}. Copy them unchanged "
               "into your report texts; Python inserts the figures when the report is built. The values behind them:\n\n")

_PH = re.compile(r"\{\{\s*([^{}]{1,60}?)\s*\}\}")
_FYTAIL = re.compile(r"[._\s-]*(?:fy)?[._\s-]*(20[0-3]\d)$", re.I)
_YEAR = re.compile(r"(?<![\d.,$])(?:FY\s?)?(20[0-3]\d)(?!\d|,\d|\.\d)")
_PRIOR = re.compile(r"(?:from|against|versus|vs\.?|compared (?:with|to)|prior|previous|year[- ]ago|a year earlier|"
                    r"earlier|up from|down from)", re.I)
_DERIVED = re.compile(r"\(\s*derived\s*:(?:[^()]|\([^()]*\))*\)", re.I)
_MONEY = re.compile(r"(?<![\w.])-?(?:US\$|NT\$|\$|€|£|¥|CHF\s?|EUR\s?|USD\s?|TWD\s?)\s?(\d[\d,]*(?:\.\d+)?)\s?"
                    r"(trillion|billion|million|bn|mn|tn)(?![a-z])", re.I)
_PCT = re.compile(r"(?<![\w.])-?(\d[\d,]*\.\d+)\s?%")
_SCALE = {"trillion": 1e12, "tn": 1e12, "billion": 1e9, "bn": 1e9, "million": 1e6, "mn": 1e6}


def enabled():
    try:
        from . import agent_settings as AS
        return int(AS.param("annual.placeholders", 1) or 0) >= 1
    except Exception:
        return False


def reset():
    _REJECTS.clear()
    _TYPED.clear()
    _FACTS.clear()
    _EXTRA.clear()
    _LAST.clear()


def symbol(ticker):
    """Waehrungssymbol der Abschluesse (Yahoo: financialCurrency); '$', wenn unbekannt."""
    t = str(ticker).upper()
    if t not in _SYM:
        sym = "$"
        try:
            import yfinance as yf
            fin = (yf.Ticker(t).info or {}).get("financialCurrency")
            sym = {"EUR": "€", "TWD": "NT$", "USD": "$", "GBP": "£", "JPY": "¥", "CHF": "CHF "}.get(fin, "$" if not fin else fin + " ")
        except Exception:
            pass
        _SYM[t] = sym
    return _SYM[t]


def facts(ticker, fr=None, sym=None):
    """{Kennung: {"unit", "value", "label", "fy", "item"}} aus den Abschluessen (lib/ratios.table)."""
    t = str(ticker).upper()
    if fr is None and t in _FACTS:
        return {**_FACTS[t], **_EXTRA.get(t, {})}
    tb = R.table(fr or R.frames(t))
    out = {}
    if not tb:
        return dict(_EXTRA.get(t, {}))
    labels = tb["labels"]
    ratio_meta = {rid: (label, unit) for rid, label, _, unit, _, _ in R.RATIOS}
    for i, lab in enumerate(labels):
        for k, v in tb["values"].items():
            if v[i] is None:
                continue
            name = R.ROWS[k][0] if k in R.ROWS else "Net debt"
            out[f"{k}.{lab}"] = {"unit": "eps" if k == "eps" else "money", "value": v[i], "label": name, "fy": lab, "item": k}
        for rid, v in tb["ratios"].items():
            if v[i] is not None:
                out[f"{rid}.{lab}"] = {"unit": ratio_meta[rid][1], "value": v[i], "label": ratio_meta[rid][0], "fy": lab,
                                       "item": rid}
        for k, v in tb["growth"].items():
            if v[i] is not None and i + 1 < len(labels):
                out[f"{k}.growth.{lab}"] = {"unit": "growth", "value": v[i], "label": f"{R.ROWS[k][0]} growth vs prior year",
                                            "fy": lab, "item": f"{k}.growth"}
    for f in out.values():
        f.setdefault("source", SRC_STMT)
    if fr is None:
        _FACTS[t] = out
    return {**out, **_EXTRA.get(t, {})}


def fmt(f, sym="$"):
    """Wert, wie er im Report steht: "$32.8 billion", "$845 million", "$16.52", "57.6%", "16.4%", "1.03x"."""
    u, v = f["unit"], f["value"]
    sym = f.get("sym") or sym
    if u == "num":
        return f"{v:.2f}"
    if u == "int":
        return f"{int(round(v))}"
    if u == "pp":
        return f"{v:+.1f} percentage points"
    if u == "pct":
        return f"{v:.1f}%"
    if u == "growth":
        return f"{abs(v):.1f}%"
    if u == "x":
        return f"{v:.2f}x"
    neg = "-" if v < 0 else ""
    a = abs(v)
    if u == "eps":
        return f"{neg}{sym}{a:,.2f}"
    if a >= 1e12:
        s = f"{a / 1e12:.2f} trillion"
    elif a >= 1e10:
        s = f"{a / 1e9:.1f} billion"
    elif a >= 1e9:
        s = f"{a / 1e9:.2f} billion"
    elif a >= 1e8:
        s = f"{a / 1e6:,.0f} million"
    elif a >= 1e6:
        s = f"{a / 1e6:,.1f} million"
    else:
        s = f"{a:,.0f}"
    return f"{neg}{sym}{s}"


def _table_cell(f):
    u, v = f["unit"], f["value"]
    return (f"{v:+.1f}%" if u == "growth" else f"{v:.1f}%" if u == "pct" else f"{v:.2f}x" if u == "x"
            else f"{v:,.2f}" if u == "eps" else f"{v / 1e6:,.0f}")


def id_block(kind, ticker, fr=None, sym=None):
    """Tabelle mit Kennungen und Werten fuer den Auftrag eines Analyse-Tools (kind: income | balance | cash | all)."""
    F = facts(ticker, fr)
    if not F:
        return ""
    tb = R.table(fr or R.frames(ticker))
    labels = tb["labels"]
    sym = sym or symbol(ticker)
    items = []
    for k, (name, kd, _, _) in R.ROWS.items():
        if kind in (kd, "all"):
            items.append((k, name + (" (per share)" if k == "eps" else " (millions)")))
            if any(g == k for g, _ in R.GROWTH):
                items.append((f"{k}.growth", f"{name}, change vs prior year"))
    if kind in ("balance", "all"):
        items.append(("net_debt", "Net debt = total debt less cash and short-term investments (millions)"))
    for rid, label, kd, _, _, _ in R.RATIOS:
        if kind in (kd, "all"):
            items.append((rid, label))
    rows = []
    for item, name in items:
        cells = [(_table_cell(F[f"{item}.{lab}"]) if f"{item}.{lab}" in F else "n/a") for lab in labels]
        if any(c != "n/a" for c in cells):
            rows.append((item, cells, name))
    if not rows:
        return ""
    w = max(len(r[0]) for r in rows) + 2
    head = (f"FIGURE IDS for {str(ticker).upper()} (from the Yahoo Finance statements, source [2]; amounts in {sym.strip()} "
            f"millions, fiscal years ended {', '.join(tb['cols'])}).\n"
            "For every figure in this table, do NOT write the number. Write its id and fiscal year in double curly "
            "brackets, for example {{revenue." + labels[0] + "}} or {{revenue.growth." + labels[0] + "}}, and cite it as "
            "[2]. Python inserts the figure with currency and unit (for example \"" + sym + "32.8 billion\", \"16.4%\"), "
            "so put no currency symbol, unit or % sign next to a placeholder. Growth ids insert the size of the change "
            "without a sign: choose the verb (rose, fell) from the sign shown here. Use only the ids listed here. "
            "Figures that are not in this table are written as digits as before, and inside a \"(derived: ...)\" note "
            "you write digits.\n")
    lines = ["id".ljust(w) + "".join(lab.rjust(12) for lab in labels) + "   meaning"]
    lines += [r[0].ljust(w) + "".join(c.rjust(12) for c in r[1]) + "   " + r[2] for r in rows]
    return head + "\n".join(lines)


def _norm(raw, F):
    """Schreibweise des Modells auf eine Kennung abbilden: (Kennung oder None, True wenn ueber Alias/Normalisierung)."""
    k = raw.strip().strip("`'\"")
    if k in F:
        return k, False
    low = {kk.lower(): kk for kk in F}
    if k.lower() in low:
        return low[k.lower()], True
    p = _PEER_ID.match(k)
    if p:
        met = re.sub(r"[\s/-]+", "_", p.group(2).strip(" ._").lower())
        met = PEER_ALIASES.get(met, met)
        cand = f"peer.{p.group(1).upper()}.{met}.FY{p.group(3)}"
        return (cand, True) if cand in F else (None, False)
    m = _FYTAIL.search(k)
    if not m:
        return None, False
    base = re.sub(r"[\s-]+", "_", k[:m.start()].strip(" ._").lower())
    growth = False
    g = re.search(r"[._](?:growth|yoy|change)$", base)
    if g:
        base, growth = base[:g.start()], True
    base = ALIASES.get(base, base)
    cand = f"{base}{'.growth' if growth else ''}.FY{m.group(1)}"
    return (cand, True) if cand in F else (None, False)


def _suggest(raw, F):
    import difflib
    items = sorted({f["item"] for f in F.values()})
    base = re.sub(r"[\s-]+", "_", _FYTAIL.sub("", raw).strip(" ._").lower())
    hit = difflib.get_close_matches(ALIASES.get(base, base), items, n=1, cutoff=0.8)
    return hit[0] if hit else None


def resolve(text, F, sym="$", fill_unknown=None):
    """Platzhalter in einem Text ersetzen. Rueckgabe: (Text, {"filled": [ids], "alias": [...], "unknown": [roh]}).
    fill_unknown: Ersatztext fuer unbekannte Kennungen (None = stehen lassen)."""
    info = {"filled": [], "alias": [], "unknown": []}
    text = str(text or "")
    if "{{" not in text:
        return text, info
    out, pos = [], 0
    for m in _PH.finditer(text):
        k, via = _norm(m.group(1), F)
        if k is None:
            info["unknown"].append(m.group(1).strip())
            if fill_unknown is None:
                continue
            rep, a, b = fill_unknown, m.start(), m.end()
        else:
            f = F[k]
            rep, a, b = fmt(f, sym), m.start(), m.end()
            info["filled"].append(k)
            if via:
                info["alias"].append(f"{m.group(1).strip()} -> {k}")
            before, after = text[max(pos, a - 4):a], text[b:b + 12]
            if f["unit"] in ("money", "eps"):          # "${{revenue.FY2025}} billion" -> nur der eingesetzte Wert
                cut = re.search(r"(?:US\$|NT\$|\$|€|£|¥)\s?$", before)
                if cut:
                    a -= len(cut.group(0))
                cut = re.match(r"\s?(?:trillion|billion|million|bn|mn)\b", after, re.I)
                if cut and f["unit"] == "money":
                    b += len(cut.group(0))
            elif f["unit"] in ("pct", "growth"):
                cut = re.match(r"\s?%", after)
                if cut:
                    b += len(cut.group(0))
            elif f["unit"] == "x":
                cut = re.match(r"\s?x\b", after)
                if cut:
                    b += len(cut.group(0))
        out.append(text[pos:a])
        out.append(rep)
        pos = b
    out.append(text[pos:])
    return "".join(out), info


def _item_pattern(item):
    """Umschreibung einer Kennung im Fliesstext (aus lib/ratios.py), z. B. revenue -> "net sales|revenues?..."."""
    base = item.split(".")[0]
    if base in R.ROWS:
        return R.ROWS[base][3]
    for rid, label, _, _, pat, _ in R.RATIOS:
        if rid == base:
            return pat or re.escape(label.lower())
    return {"net_debt": r"net debt"}.get(base)


def typed_with_id(text, F):
    """Zahlen, die als Ziffern im Text stehen, obwohl es fuer denselben Wert eine Kennung gibt. Gezaehlt wird nur,
    wenn der Wert auf einen Tabellenwert rundet UND die Groesse im selben Satzteil davor genannt ist (sonst waere
    z. B. eine Konsens-Wachstumsrate von 14.3% als Eigenkapitalquote gezaehlt). Rechnungen in "(derived: ...)"
    zaehlen nicht."""
    bare = _DERIVED.sub(" ", _PH.sub(" ", str(text or "")))
    hits = []
    money = [(k, f["value"]) for k, f in F.items() if f["unit"] == "money"]
    pcts = [(k, f["value"]) for k, f in F.items() if f["unit"] in ("pct", "growth")]

    def named(k, start):
        f = F[k]
        if f.get("pat"):                              # Peers, Konsens, Reverse DCF ...: eigenes Muster
            left = re.split(r"[.;!?]\s+", bare[max(0, start - 120):start])[-1]
            if not re.search(r"(?<![a-z])(?:" + f["pat"] + r")", left, re.I):
                return False
            who = f.get("who")
            near = bare[max(0, start - 45):start]
            return not who or any(re.search(r"(?<![A-Za-z])" + re.escape(w) + r"(?![a-z])", near) for w in who)
        left = bare[max(0, start - 90):start]
        left = re.split(r"[.;!?]\s+|\(|,\s+(?:and|while|but)\s+", left)[-1]
        pat = _item_pattern(k)
        return bool(pat and re.search(r"(?<![a-z])(?:" + pat + r")(?![a-z])", left, re.I))

    def near_fact(v, dec, units, start):
        tol = 0.5 * 10 ** (-dec) * 1.02
        return next((k for k, f in F.items() if f["unit"] in units and abs(abs(f["value"]) - abs(v)) <= tol
                     and named(k, start)), None)

    for m in _MULT.finditer(bare):
        num = m.group(1)
        k = near_fact(float(num), len(num.split(".")[1]) if "." in num else 0, ("x",), m.start())
        if k:
            hits.append({"text": m.group(0).strip(), "id": k})
    for m in _PRICE.finditer(bare):
        num = m.group(1).replace(",", "")
        k = near_fact(float(num), 2, ("eps",), m.start())
        if k:
            hits.append({"text": m.group(0).strip(), "id": k})
    for m in _DEC2.finditer(bare):
        k = near_fact(float(m.group(1)), 2, ("num", "x"), m.start())
        if k:
            hits.append({"text": m.group(0).strip(), "id": k})

    for m in _MONEY.finditer(bare):
        num = m.group(1).replace(",", "")
        dec = len(num.split(".")[1]) if "." in num else 0
        v = float(num) * _SCALE[m.group(2).lower()]
        tol = 0.5 * 10 ** (-dec) * _SCALE[m.group(2).lower()] * 1.02
        k = next((k for k, fv in money if abs(abs(fv) - v) <= tol and named(k, m.start())), None)
        if k:
            hits.append({"text": m.group(0).strip(), "id": k})
    for m in _PCT.finditer(bare):
        num = m.group(1).replace(",", "")
        dec = len(num.split(".")[1])
        v = float(num)
        k = next((k for k, fv in pcts if abs(abs(fv) - v) <= 0.5 * 10 ** (-dec) * 1.02 and named(k, m.start())), None)
        if k:
            hits.append({"text": m.group(0).strip(), "id": k})
    return hits


_YEAR_RIGHT = re.compile(r"^\s*(?:in|for|during|\()\s*(?:FY\s?|fiscal(?: year)? )?(20[0-3]\d)\b", re.I)
_YEAR_LEFT = re.compile(r"^\s*(?:In|During|For)\s+(?:FY\s?|fiscal(?: year)? )?(20[0-3]\d)\b,?")


def year_notes(text, F):
    """Kennung eines Geschaeftsjahrs, wenn der Satz direkt daneben ein anderes Jahr nennt: "{{x.FY2024}} in 2025" oder
    "In 2025, ... {{x.FY2024}}" (ohne Vergleichswort wie "from" davor). Nur eindeutige Faelle."""
    notes = []
    for s in re.split(r"(?<=[.!?])\s+", str(text or "")):
        lead = _YEAR_LEFT.match(s)
        for m in _PH.finditer(s):
            k, _ = _norm(m.group(1), F)
            if not k:
                continue
            y, named = k[-4:], None
            r = _YEAR_RIGHT.match(s[m.end():m.end() + 30])
            if r:
                named = r.group(1)
            elif lead and not _PRIOR.search(s[lead.end():m.start()]) and not _PH.search(s[lead.end():m.start()]):
                named = lead.group(1)
            if named and named != y:
                notes.append({"id": k, "sentence_years": [named], "sentence": s.strip()[:220]})
    return notes


def _each_text(fields):
    for k in ("investment_summary", "business_overview", "market_position", "operating_results", "risk_assessment",
              "competitors_analysis"):
        if isinstance(fields.get(k), str):
            yield k, None, None
    kt = fields.get("key_takeaways")
    if isinstance(kt, list):
        for i, _ in enumerate(kt):
            yield "key_takeaways", i, None
    elif isinstance(kt, str):
        yield "key_takeaways", None, None
    th = fields.get("investment_theses")
    if isinstance(th, list):
        for i, x in enumerate(th):
            if isinstance(x, dict):
                for kk in x:
                    if isinstance(x[kk], str):
                        yield "investment_theses", i, kk
    elif isinstance(th, str):
        yield "investment_theses", None, None


def _get(fields, k, i, kk):
    v = fields[k]
    return v if i is None else (v[i] if kk is None else v[i][kk])


def _set(fields, k, i, kk, val):
    if i is None:
        fields[k] = val
    elif kk is None:
        fields[k][i] = val
    else:
        fields[k][i][kk] = val


def apply(ticker, fields, fr=None, sym=None, force=False):
    """Filter fuer build_annual_report. fields: Textargumente des Reports. Rueckgabe: neue fields (dict) oder ein
    Ablehnungstext (str), wenn unbekannte Kennungen im Text stehen. Schreibt <Report>_placeholders.json."""
    import copy
    if not (force or enabled()):
        return fields
    has = any("{{" in str(_get(fields, k, i, kk)) for k, i, kk in _each_text(fields))
    t = str(ticker).upper()
    try:
        F = facts(t, fr)
    except Exception as e:
        F = {}
        print(f"Placeholders: statement figures for {t} not available ({e})")
    if not F and not has:
        return fields
    sym = sym or symbol(t)
    new = copy.deepcopy(fields)
    stats = {"mode": f"placeholders {VERSION}", "ticker": t, "stamp": time.strftime("%Y-%m-%d %H:%M"), "facts": len(F),
             "filled": [], "alias": [], "unknown": [], "typed_with_id": [], "year_notes": []}
    rejects = _REJECTS.get(t, 0)
    final = rejects >= MAX_REJECT
    for k, i, kk in _each_text(new):
        raw = _get(new, k, i, kk)
        stats["typed_with_id"] += [dict(h, field=k) for h in typed_with_id(raw, F)]
        stats["year_notes"] += [dict(n, field=k) for n in year_notes(raw, F)]
        txt, info = resolve(raw, F, sym, fill_unknown="n/a" if final else None)
        for key in ("filled", "alias", "unknown"):
            stats[key] += info[key]
        _set(new, k, i, kk, txt)
    if stats["typed_with_id"] and not stats["unknown"] and _TYPED.get(t, 0) < MAX_TYPED_REJECT:
        _TYPED[t] = _TYPED.get(t, 0) + 1
        seen, items = set(), []
        for h in stats["typed_with_id"]:
            if (h["text"], h["id"]) not in seen:
                seen.add((h["text"], h["id"]))
                items.append(f"'{h['text']}' in {h['field']} -> " + "{{" + h["id"] + "}}")
        return ("PDF NOT generated. These figures are written as digits although the FIGURE IDS tables have a "
                "placeholder for them: " + "; ".join(items[:25]) + ". Replace each one with its placeholder (no currency "
                "symbol, unit or % sign next to it), keep everything else unchanged and call build_annual_report again. "
                "If a figure means something else (another period, metric or company), leave it as digits.")
    n_f, n_t = len(stats["filled"]), len(stats["typed_with_id"])
    stats.update({"filled_n": n_f, "typed_with_id_n": n_t, "unknown_n": len(stats["unknown"]), "rejections": rejects,
                  "share_by_placeholder": round(n_f / (n_f + n_t), 3) if n_f + n_t else None,
                  "unknown_filled_as_na": bool(final and stats["unknown"])})
    if stats["unknown"] and not final:
        _REJECTS[t] = rejects + 1
        uniq = list(dict.fromkeys(stats["unknown"]))
        hints = []
        for u in uniq[:15]:
            s = _suggest(u, F)
            hints.append("{{" + u + "}}" + (f" (closest id: {s})" if s else " (no such figure in the statements: write "
                                                                              "the number as digits with its source)"))
        return ("PDF NOT generated. These placeholders are not in the FIGURE IDS tables: " + "; ".join(hints)
                + ". Valid placeholders have the form {{id.FYyyyy}} with an id from the tables, e.g. {{"
                + next(iter(F), "revenue.FY2025") + "}}. Correct them (or write the figure as digits if it is not a "
                "statement figure), keep all other placeholders unchanged, and call build_annual_report again.")
    cnt = Counter(stats["filled"])
    stats["provenance"] = [{"id": k, "inserted": fmt(F[k], sym), "meaning": F[k]["label"]
                            + (f", {F[k]['fy']}" if F[k].get("fy") and F[k]["fy"] not in F[k]["label"] else ""),
                            "source": F[k].get("source", SRC_STMT), "times": n} for k, n in cnt.items()]
    stats["by_family"] = dict(Counter(family(k) for k in stats["filled"]))
    stats["typed_rejections"] = _TYPED.get(t, 0)
    try:
        sp = str(fields.get("save_path") or "")
        pdf = os.path.join(sp, f"{t}_Equity_Research_report.pdf") if os.path.isdir(sp) else sp
        if pdf:
            _LAST[os.path.abspath(os.path.splitext(pdf)[0])] = stats
            os.makedirs(os.path.dirname(pdf) or ".", exist_ok=True)
            with open(os.path.splitext(pdf)[0] + "_placeholders.json", "w", encoding="utf-8") as fh:
                json.dump(stats, fh, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Placeholders: log not written ({e})")
    new["_placeholder_stats"] = stats
    return new


def summary_line(pdf_path):
    """Eine Zeile fuers Laufprotokoll aus <Report>_placeholders.json (None, wenn es die Datei nicht gibt)."""
    p = os.path.splitext(str(pdf_path))[0] + "_placeholders.json"
    if not os.path.exists(p):
        return None
    d = json.load(open(p, encoding="utf-8"))
    fam = d.get("by_family") or {}
    return (f"{d.get('filled_n', 0)} figures inserted by Python"
            + (f" ({', '.join(f'{k} {v}' for k, v in fam.items())})" if fam else "")
            + f", {d.get('typed_with_id_n', 0)} typed by the model although an id exists, {d.get('unknown_n', 0)} unknown ids"
            + (" (inserted as n/a)" if d.get("unknown_filled_as_na") else "")
            + (f", {len(d.get('year_notes') or [])} ids whose fiscal year differs from the sentence" if d.get("year_notes") else ""))


# =============================================================== v2: weitere Kennungen (8.12.)
_PEER_ID = re.compile(r"^peers?[._]([A-Za-z0-9.^-]+?)[._]([A-Za-z_/ -]+?)[._\s]*(?:fy)?[._\s]*(20[0-3]\d)$", re.I)
_MULT = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s?x(?![a-z])", re.I)
_PRICE = re.compile(r"(?<![\w.])(?:US\$|NT\$|\$|€|£|¥)\s?(\d[\d,]*\.\d{2})(?!\d|\s?(?:trillion|billion|million|bn|mn|tn)\b)")
_DEC2 = re.compile(r"(?<![\w.$€£¥-])(-?\d{1,3}\.\d{2})(?![\d%x.])")
FAMILIES = ("peer", "cons", "market", "rdcf", "irr", "quality", "liq")

# Kennzahl in der Peer-Tabelle -> (Kennung, Einheit, Umschreibung im Fliesstext)
PEER_METRICS = {
    "Revenue": ("revenue", "money", r"revenue|sales|top line"),
    "Revenue Growth": ("revenue_growth", "pct", r"grow|growth|revenue|sales"),
    "Gross Profit": ("gross_profit", "money", r"gross profit"),
    "Gross Margin": ("gross_margin", "pct", r"gross margin"),
    "EBITDA": ("ebitda", "money", r"ebitda"),
    "EBITDA Margin": ("ebitda_margin", "pct", r"ebitda margin|ebitda"),
    "FCF": ("fcf", "money", r"free cash flow|fcf"),
    "FCF Conversion": ("fcf_conversion", "x", r"conversion"),
    "ROIC": ("roic", "pct", r"roic|return on invested capital"),
    "EV/EBITDA": ("ev_ebitda", "x", r"ev/ebitda|ebitda multiple|enterprise value to ebitda"),
    "EV/Sales": ("ev_sales", "x", r"ev/sales|sales multiple|enterprise value to sales"),
    "PE Ratio": ("pe", "x", r"p/e|pe ratio|price.to.earnings|earnings multiple"),
    "PB Ratio": ("pb", "x", r"p/b|pb ratio|price.to.book"),
}
PEER_ALIASES = {"ev_to_ebitda": "ev_ebitda", "evebitda": "ev_ebitda", "ev_to_sales": "ev_sales", "pe_ratio": "pe",
                "p_e": "pe", "pb_ratio": "pb", "p_b": "pb", "growth": "revenue_growth", "sales": "revenue",
                "sales_growth": "revenue_growth", "fcf_margin": "fcf_conversion"}
_SUFFIX = re.compile(r",?\s+(?:Inc\.?|Incorporated|Corporation|Corp\.?|Company|Co\.|Holdings|Group|plc|PLC|Ltd\.?|"
                     r"Limited|N\.V\.|S\.A\.|SE|AG|Platforms)\b.*$")


def family(k):
    f = str(k).split(".")[0]
    return f if f in FAMILIES else "statements"


def _pval(s):
    s = str(s).strip().replace(",", "")
    if s.lower() in ("n/a", "n/m", "nan", "none", "-", ""):
        return None
    try:
        return float(s.rstrip("%x"))
    except ValueError:
        return None


def parse_peer_table(text):
    """Peer-Tabelle aus dem Auftrag von get_competitors_analysis (pandas-Ausgabe je Kennzahl und Ticker) lesen.
    Rueckgabe: ({Ticker: Name}, {Ticker: {Kennzahl: {Jahr: Wert}}}); Betraege in Mio., Prozente als Zahl."""
    names, data, metric, sym = {}, {}, None, None
    m = re.search(r"Company names \(use exactly these names\):\s*(.+)", str(text))
    if m:
        for part in m.group(1).split(";"):
            if "=" in part:
                a, b = part.split("=", 1)
                names[a.strip().upper()] = b.strip()
    for line in str(text).splitlines():
        s = line.strip()
        if not s:
            continue
        mm = re.match(r"^([A-Za-z][A-Za-z /&]+):$", s)
        if mm:
            metric = mm.group(1) if mm.group(1) in PEER_METRICS else None
            sym = None
            continue
        if metric is None:
            continue
        if s.startswith("Name:"):
            sym = None
            continue
        ms = re.match(r"^([A-Z0-9][A-Z0-9.^=-]*):\s+(\d{4})\s+(\S+)$", s)
        if ms:
            sym, year, val = ms.group(1).upper(), ms.group(2), ms.group(3)
        else:
            my = re.match(r"^(\d{4})\s+(\S+)$", s)
            if not (my and sym):
                continue
            year, val = my.group(1), my.group(2)
        v = _pval(val)
        if v is not None:
            data.setdefault(sym, {}).setdefault(metric, {})[year] = v
    return names, data


def _who(sym, name):
    out = [sym]
    short = _SUFFIX.sub("", name or "").strip()
    if short and short != sym:
        out.append(short)
    first = short.split()[0] if short else ""
    if len(first) >= 3 and first not in out:
        out.append(first)
    return out


def peer_facts(ticker, text, sym_of=None):
    """Kennungen fuer die Peer-Tabelle. sym_of(Ticker) -> Waehrungssymbol (Standard: symbol())."""
    t = str(ticker).upper()
    sym_of = sym_of or symbol
    names, data = parse_peer_table(text)
    out = {}
    syms = {}
    for p, metrics in data.items():
        nm = names.get(p, p)
        for metric, years in metrics.items():
            slug, unit, pat = PEER_METRICS[metric]
            for y, v in years.items():
                f = {"unit": unit, "value": v * 1e6 if unit == "money" else v, "label": f"{nm}: {metric}", "fy": f"FY{y}",
                     "item": f"peer.{slug}", "source": "[4] Yahoo Finance, peer metrics", "pat": pat, "who": _who(p, nm)}
                if unit == "money":
                    if p not in syms:
                        try:
                            syms[p] = sym_of(p)
                        except Exception:
                            syms[p] = "$"
                    f["sym"] = syms[p]
                out[f"peer.{p}.{slug}.FY{y}"] = f
    own = (data.get(t) or {}).get("Revenue") or {}
    for p, metrics in data.items():
        if p == t or syms.get(p, "$") != syms.get(t, "$"):
            continue
        rev = metrics.get("Revenue") or {}
        for y in sorted(set(rev) & set(own)):
            if own[y]:
                out[f"peer.{p}.revenue_vs_{t}.FY{y}"] = {
                    "unit": "x", "value": rev[y] / own[y], "fy": f"FY{y}", "item": f"peer.revenue_vs_{t}",
                    "label": f"{names.get(p, p)}: revenue as a multiple of {names.get(t, t)}'s revenue",
                    "source": "Own calculation from [4] Yahoo Finance peer revenue", "who": _who(p, names.get(p, p)),
                    "pat": r"revenue|sales|scale|size|times|larger|smaller"}
    return out


def _cell(f):
    u, v = f["unit"], f["value"]
    return (f"{v / 1e6:,.0f}" if u == "money" else f"{v:.1f}%" if u in ("pct", "growth") else f"{v:+.1f}pp" if u == "pp"
            else f"{v:.2f}x" if u == "x" else f"{v:,.2f}" if u in ("eps", "num") else f"{v:,.0f}")


def peer_block(ticker, text, sym_of=None):
    """Kennungen der Peer-Tabelle registrieren und als Tabelle fuer den Auftrag zurueckgeben ('' ohne Daten)."""
    t = str(ticker).upper()
    F = peer_facts(t, text, sym_of)
    if not F:
        return ""
    _EXTRA.setdefault(t, {}).update(F)
    rows = {}
    for k, f in F.items():
        base = k.rsplit(".FY", 1)[0]
        rows.setdefault(base, [f["label"], []])[1].append(f"{f['fy']}={_cell(f)}")
    w = max(len(b) for b in rows) + 2
    head = (f"FIGURE IDS for the peer comparison of {t} (Yahoo Finance peer metrics, source [4]; amounts in millions of "
            "each company's reporting currency).\n"
            "For every figure in this table, do NOT write the number. Write its id with the fiscal year in double curly "
            "brackets, for example {{" + next(iter(F)) + "}}, and cite it as [4]. Python inserts the figure with currency "
            "and unit, so put no currency symbol, unit, x or % sign next to a placeholder. revenue_vs_" + t + " is the "
            "company's revenue as a multiple of " + t + "'s revenue in the same fiscal year: use it instead of computing "
            "the ratio yourself. Figures that are not in this table are written as digits.\n")
    lines = ["id".ljust(w) + "values by fiscal year (append .FYyyyy to the id)   meaning"]
    lines += [b.ljust(w) + "  ".join(v[1]) + "   " + v[0] for b, v in rows.items()]
    return head + "\n".join(lines)


def outlook_facts(ticker, fyear, O=None):
    """Kennungen fuer Konsens, Kurs, Reverse DCF, implizite Rendite, Qualitaet und Liquiditaet (dieselben Funktionen wie
    das Konsens-Tool, finrobot/functional/outlook.py). O: Modul (fuer Tests austauschbar)."""
    if O is None:
        from finrobot.functional import outlook as O
    t, fy = str(ticker).upper(), int(fyear)
    try:
        info = O._ticker(t).info or {}
    except Exception:
        info = {}
    fin, trd = info.get("financialCurrency") or "USD", info.get("currency") or "USD"
    fs, ts = O._sym(fin), O._sym(trd)
    today = time.strftime("%Y-%m-%d")
    out = {}

    def add(i, unit, value, label, source, pat, fy_=None, sym=None):
        if not isinstance(value, (int, float)) or isinstance(value, bool) or (isinstance(value, float) and math.isnan(value)):
            return
        out[i] = {"unit": unit, "value": float(value), "label": label, "fy": fy_, "item": i.rsplit(".FY", 1)[0],
                  "source": source, "pat": pat, "sym": sym}

    mul = lambda v, k: None if v is None else v * k
    con_pat = r"consensus|estimate|analysts?|expect|forecast|street"
    try:
        con = O.get_consensus(t, last_fy=fy)
    except Exception:
        con = {"years": []}
    src3 = f"[3] Yahoo Finance consensus, retrieved {today}"
    for y in con.get("years") or []:
        F_ = f"FY{y['fy']}"
        rs = O._sym(con.get("rev_currency") or fin)
        add(f"cons.revenue.{F_}", "money", mul(y.get("rev"), 1e6), f"Consensus revenue {F_}E", src3, con_pat, F_, rs)
        add(f"cons.revenue_growth.{F_}", "pct", mul(y.get("growth"), 100), f"Consensus revenue growth {F_}E", src3,
            con_pat + "|grow", F_)
        if fin == trd:
            add(f"cons.eps.{F_}", "eps", y.get("eps"), f"Consensus EPS {F_}E", src3, con_pat + "|eps|earnings per share",
                F_, ts)
        add(f"cons.pe.{F_}", "x", y.get("pe"), f"Forward P/E on consensus EPS {F_}E", src3,
            r"p/e|price.to.earnings|forward earnings|earnings multiple", F_)
        add(f"cons.ev_sales.{F_}", "x", y.get("ev_sales"), f"EV/Sales on consensus revenue {F_}E", src3,
            r"ev/sales|sales multiple|enterprise value to sales", F_)
        add(f"cons.analysts.{F_}", "int", y.get("rev_n"), f"Number of analysts (revenue estimate {F_}E)", src3,
            r"analysts", F_)
    add("market.price", "eps", con.get("price"), "Current share price", f"[3] Yahoo Finance quote, retrieved {today}",
        r"share price|stock price|trades? at|price of|shares at", None, ts)
    try:
        r = O.reverse_dcf(t, fy=fy)
    except Exception:
        r = {"error": "failed"}
    src_r = "Own calculation (reverse DCF) from Yahoo Finance data [2][3]"
    if not r.get("error"):
        add("rdcf.ev", "money", mul(r.get("ev"), 1e6), "Current enterprise value",
            f"[2][3] Yahoo Finance, enterprise value retrieved {today}", r"enterprise value|\\bev\\b|valuation", None, fs)
        add("rdcf.implied_growth", "pct", mul(r.get("implied_g"), 100),
            f"Revenue growth per year implied by the current enterprise value ({r.get('years')} years)", src_r,
            r"impl|reverse dcf|priced in|requires|needs|bak")
        add("rdcf.wacc", "pct", mul(r.get("wacc"), 100), "WACC used in the reverse DCF", src_r,
            r"wacc|cost of capital|discount rate")
        add("rdcf.hist_cagr3", "pct", mul(r.get("hist_cagr3"), 100), "Historical 3-year revenue CAGR", src_r,
            r"cagr|three-year|3-year|historical|history")
        add("rdcf.fcf_margin", "pct", mul(r.get("m0"), 100), "Free cash flow margin in the last fiscal year", src_r,
            r"free cash flow margin|fcf margin")
        add("rdcf.target_margin", "pct", mul(r.get("m_target"), 100), "Target free cash flow margin in the reverse DCF",
            src_r, r"target")
    try:
        ir = O.implied_irr(t, fy=fy)
    except Exception:
        ir = {"error": "failed"}
    if not ir.get("error"):
        add("irr.irr", "pct", mul(ir.get("irr"), 100), "Implied return (IRR) on the consensus path", src_r,
            r"irr|implied return|return of|annual return")
        add("irr.spread", "pp", mul(ir.get("spread"), 100), "Implied return minus WACC", src_r,
            r"spread|percentage points|above|below")
    try:
        q = O.quality_scores(t, fy=fy)
    except Exception:
        q = {"error": "failed"}
    src_q = "Own calculation from Yahoo Finance statements [2]"
    if not q.get("error"):
        pi = q.get("piotroski") or {}
        add("quality.piotroski", "int", pi.get("score"), f"Piotroski F-Score (of {pi.get('available')} available criteria)",
            src_q, r"piotroski|f-score")
        if q.get("altman"):
            add("quality.altman_z", "num", q["altman"].get("z"), "Altman Z-Score", src_q, r"altman|z-score")
        if q.get("beneish"):
            add("quality.beneish_m", "num", q["beneish"].get("m"), "Beneish M-Score", src_q, r"beneish|m-score")
    try:
        liq = O.get_liquidity(t, fy=fy)
    except Exception:
        liq = {"columns": []}
    for label, d in liq.get("columns") or []:
        ym = re.search(r"(20\d\d)", str(label))
        key = "LQ" if str(label).startswith("Latest") else (f"FY{ym.group(1)}" if ym else None)
        if not key:
            continue
        src2 = f"[2] Yahoo Finance balance sheet and cash flow, {label}"
        add(f"liq.cash.{key}", "money", mul(d.get("cash"), 1e6), f"Cash and short-term investments, {label}", src2,
            r"cash", key, fs)
        add(f"liq.net_cash.{key}", "money", mul(d.get("net_cash"), 1e6), f"Net cash (cash less total debt), {label}", src2,
            r"net cash|net debt", key, fs)
        add(f"liq.fcf.{key}", "money", mul(d.get("fcf"), 1e6),
            f"{'TTM free cash flow' if key == 'LQ' else 'Free cash flow'}, {label}", src2, r"free cash flow|fcf", key, fs)
        add(f"liq.current_ratio.{key}", "x", d.get("current_ratio"), f"Current ratio, {label}", src2, r"current ratio", key)
        add(f"liq.share_change.{key}", "pct", mul(d.get("share_change"), 100), f"Change in share count y/y, {label}", src2,
            r"share count|shares outstanding|dilution|buyback", key)
    return out


def outlook_block(ticker, fyear, O=None):
    """Kennungen des Konsens-Tools registrieren und als Liste fuer das Tool-Ergebnis zurueckgeben ('' ohne Daten)."""
    t = str(ticker).upper()
    F = outlook_facts(t, fyear, O)
    if not F:
        return ""
    _EXTRA.setdefault(t, {}).update(F)
    w = max(len(k) for k in F) + 2
    head = ("FIGURE IDS for the figures above (consensus [3], share price [3], reverse DCF and implied return [2][3], "
            "quality scores and liquidity [2]).\n"
            "For every figure in this list, do NOT write the number. Write its id in double curly brackets, for example "
            "{{" + next(iter(F)) + "}}, and cite the source in brackets. Python inserts the figure with currency and "
            "unit, so put no currency symbol, unit, x or % sign next to a placeholder. Say that consensus, price and "
            "the latest-quarter (LQ) figures are dated after the 10-K.\n")
    lines = ["id".ljust(w) + "value".rjust(14) + "   meaning"]
    lines += [k.ljust(w) + _cell(f).rjust(14) + "   " + f["label"] for k, f in F.items()]
    return head + "\n".join(lines)


def source_values(ticker):
    """Zusatzkennungen als Quelle fuer den Faktencheck (wie lib/ratios.source_values): [(Wert, Notiz)]."""
    out = []
    for k, f in (_EXTRA.get(str(ticker).upper()) or {}).items():
        u, v = f["unit"], f["value"]
        val = (f"{abs(v):.2f}%" if u in ("pct", "growth") else f"{abs(v) / 1e6:.1f}" if u == "money"
               else f"{abs(v):.1f}" if u == "pp" else f"{abs(v):.3f}")
        out.append((val, f"Inserted by Python from {f.get('source')}: {k} = {fmt(f)}"))
    return out


def appendix_flowables(pdf_path, styles, usable, heading=None):
    """Anhang im PDF: jede von Python eingesetzte Zahl mit Kennung und Quelle (nur fuer den aktuellen Bau)."""
    from xml.sax.saxutils import escape
    from reportlab.platypus import Paragraph, Spacer, Table, TableStyle
    st = _LAST.get(os.path.abspath(os.path.splitext(str(pdf_path))[0]))
    if not st or not st.get("provenance"):
        return []
    h2, body, small, cell, cell_r, line = styles
    H = heading or (lambda t_, space_before=10: [Spacer(1, space_before), Paragraph(t_, h2)])
    prov = sorted(st["provenance"], key=lambda p: (family(p["id"]) != "statements", p["id"]))
    rows = [[Paragraph(f"<font color='white'><b>{h}</b></font>", cell) for h in ("Figure", "Id", "Meaning", "Source")]]
    for p in prov[:120]:
        rows.append([Paragraph(escape(p["inserted"]), cell), Paragraph(escape(p["id"]), cell),
                     Paragraph(escape(p["meaning"]), cell), Paragraph(escape(str(p["source"])), cell)])
    t = Table(rows, colWidths=[usable * 0.15, usable * 0.27, usable * 0.33, usable * 0.25], repeatRows=1)
    t.setStyle(TableStyle(line.getCommands() + [("VALIGN", (0, 0), (-1, -1), "TOP")]))
    n_t = st.get("typed_with_id_n", 0)
    return H("Appendix: Figures inserted by Python", 14) + [
        Paragraph(f"The language model wrote these {st.get('filled_n', 0)} figures as placeholders; Python inserted each "
                  "value from the named source when the report was built, so their origin is known by construction, not "
                  f"found by searching. {n_t} figure(s) with an id were still typed by the model"
                  + (" after one correction round" if st.get("typed_rejections") else "")
                  + "; these and all other figures in the text are covered by the fact check above.", small),
        Spacer(1, 4), t]
