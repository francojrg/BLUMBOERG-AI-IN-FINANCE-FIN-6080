"""
Platzhalter fuer Abschlusszahlen im Annual Report (Versuch; standardmaessig aus).

Idee: Das Modell tippt Abschlusszahlen nicht mehr ab. Es schreibt eine Kennung wie {{revenue.FY2025}}, und Python
setzt beim Bau des Reports den Wert aus den Yahoo-Abschluessen ein (mit Waehrung und Einheit). Damit kann eine solche
Zahl nicht mehr falsch abgetippt, gerundet oder aus der Vorjahresspalte genommen werden; uebrig bleibt der Fehler
"falsche Kennung gewaehlt", und den sieht Python, weil die Kennung Groesse und Geschaeftsjahr nennt.

Umfang: nur die Zahlen, die lib/ratios.py aus den drei Abschluessen kennt (Posten, Margen, Relationen, Wachstum).
Zahlen aus dem Filing-Text (Segmente, firmeneigene Kennzahlen), Konsens, Peers und Kurse schreibt das Modell weiter
als Ziffern; fuer sie gilt der Faktencheck wie bisher.

Ablauf (nur wenn der Schalter "annual.placeholders" auf der Agents-Seite auf 1 steht):
1. id_block():   Die Analyse-Tools bekommen statt der Kennzahlen-Tabelle eine Tabelle mit Kennungen und Werten.
2. TASK_NOTE:    Der Report-Agent wird angewiesen, die Platzhalter unveraendert zu uebernehmen.
3. apply():      build_annual_report ruft diese Funktion zuerst auf. Unbekannte Kennungen fuehren (hoechstens
                 MAX_REJECT-mal) zur Ablehnung mit Liste; danach werden sie als "n/a" eingesetzt. Bekannte werden
                 durch den formatierten Wert ersetzt.
4. Protokoll:    <Report>_placeholders.json neben dem PDF: eingesetzte Kennungen, unbekannte Kennungen, Zahlen, die
                 das Modell als Ziffern getippt hat, obwohl es eine Kennung gab, und Hinweise zum Geschaeftsjahr.

Kein Modellaufruf in diesem Modul.
"""
import json
import os
import re
import time

from . import ratios as R

VERSION = "v1"
MAX_REJECT = 2
_REJECTS = {}
_SYM = {}
_FACTS = {}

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
- All other figures (segment revenue and KPIs from the filing text, consensus, peers, share price, valuation) are
  written as digits as before. Inside a "(derived: ...)" note write digits, not placeholders."""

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
        return int(AS.param("annual.placeholders", 0) or 0) >= 1
    except Exception:
        return False


def reset():
    _REJECTS.clear()
    _FACTS.clear()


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
        return _FACTS[t]
    tb = R.table(fr or R.frames(t))
    out = {}
    if not tb:
        return out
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
    if fr is None:
        _FACTS[t] = out
    return out


def fmt(f, sym="$"):
    """Wert, wie er im Report steht: "$32.8 billion", "$845 million", "$16.52", "57.6%", "16.4%", "1.03x"."""
    u, v = f["unit"], f["value"]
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
        left = bare[max(0, start - 90):start]
        left = re.split(r"[.;!?]\s+|\(|,\s+(?:and|while|but)\s+", left)[-1]
        pat = _item_pattern(k)
        return bool(pat and re.search(r"(?<![a-z])(?:" + pat + r")(?![a-z])", left, re.I))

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
    try:
        sp = str(fields.get("save_path") or "")
        pdf = os.path.join(sp, f"{t}_Equity_Research_report.pdf") if os.path.isdir(sp) else sp
        if pdf:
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
    return (f"{d.get('filled_n', 0)} statement figures inserted by Python, {d.get('typed_with_id_n', 0)} typed by the "
            f"model although an id exists, {d.get('unknown_n', 0)} unknown ids"
            + (" (inserted as n/a)" if d.get("unknown_filled_as_na") else "")
            + (f", {len(d.get('year_notes') or [])} ids whose fiscal year differs from the sentence" if d.get("year_notes") else ""))
