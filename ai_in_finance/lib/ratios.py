"""
Kennzahlen aus den Jahresabschluessen, in Python gerechnet, und Periodenpruefung der Zahlen im Annual Report.

1. Kennzahlen (block, source_values): Margen, Wachstumsraten und Bilanzrelationen der letzten Geschaeftsjahre aus den
   Yahoo-Abschluessen. Die Analyse-Tools des Annual Report bekommen sie als fertige Tabelle, damit das Modell sie
   abschreibt statt selbst zu rechnen; der Faktencheck bekommt dieselben Werte als Quelle [2].
2. Periodenpruefung (period_check): Nennt ein Satz eine Abschlussgroesse (z. B. "operating income") mit einem Betrag,
   der im Abschluss bei dieser Groesse steht, aber in einem anderen Geschaeftsjahr als dem, von dem der Satz spricht,
   wird die Zahl markiert. Das ist der Fehler, den der Zahlenabgleich nicht sieht (Vorjahresspalte derselben Zeile).
   Geprueft wird nur, was eindeutig ist; alles andere bleibt ungeprueft (lieber wenige, dafuer berechtigte Hinweise).

Kein Modellaufruf. Die Pruefung aendert den Report nicht; sie ergaenzt die Faktencheck-Datei.
"""
import json
import re
from pathlib import Path

# id: (Anzeige, Abschluss, Zeilen bei Yahoo in Rangfolge, Umschreibungen im Fliesstext)
ROWS = {
    "revenue": ("Revenue", "income", ["Total Revenue", "Operating Revenue"], r"net sales|net revenues?|total revenues?|revenues?|sales"),
    "cost_of_revenue": ("Cost of revenue", "income", ["Cost Of Revenue", "Reconciled Cost Of Revenue"],
                        r"cost of (?:sales|revenues?|goods sold)|cogs"),
    "gross_profit": ("Gross profit", "income", ["Gross Profit"], r"gross profit"),
    "operating_income": ("Operating income", "income", ["Total Operating Income As Reported", "Operating Income"],
                         r"operating (?:income|profit)|income from operations"),
    "net_income": ("Net income", "income", ["Net Income", "Net Income Common Stockholders"], r"net (?:income|profit|earnings)"),
    "ebitda": ("EBITDA", "income", ["EBITDA"], r"ebitda"),
    "pretax_income": ("Pretax income", "income", ["Pretax Income"], r"pre-?tax income|income before (?:income )?taxes"),
    "tax": ("Tax provision", "income", ["Tax Provision"], r"tax (?:provision|expense)|income taxes"),
    "rd": ("R&D expense", "income", ["Research And Development"], r"r&d(?: expenses?| spending)?|research and development"),
    "eps": ("Diluted EPS", "income", ["Diluted EPS"], r"diluted eps|diluted earnings per share|eps|earnings per share"),
    "total_assets": ("Total assets", "balance", ["Total Assets"], r"total assets"),
    "equity": ("Shareholders' equity", "balance", ["Stockholders Equity", "Common Stock Equity"],
               r"(?:shareholders'?|stockholders'?|total) equity|equity"),
    "total_debt": ("Total debt", "balance", ["Total Debt"], r"total debt|debt"),
    "cash": ("Cash and short-term investments", "balance",
             ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"],
             r"cash and (?:cash )?equivalents|cash and (?:short-term|marketable) (?:investments|securities)|cash"),
    "current_assets": ("Current assets", "balance", ["Current Assets"], r"current assets"),
    "current_liabilities": ("Current liabilities", "balance", ["Current Liabilities"], r"current liabilities"),
    "net_ppe": ("Net PP&E", "balance", ["Net PPE"], r"property(?:, plant)? and equipment|pp&e|net ppe"),
    "ocf": ("Operating cash flow", "cash", ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"],
            r"operating cash flow|cash (?:flow )?from operati(?:ons|ng activities)|cash provided by operating activities"),
    "capex": ("Capital expenditure", "cash", ["Capital Expenditure"],
              r"capex|capital expenditures?|capital spending|purchases of property and equipment"),
    "fcf": ("Free cash flow", "cash", ["Free Cash Flow"], r"free cash flow|fcf"),
    "buybacks": ("Share repurchases", "cash", ["Repurchase Of Capital Stock"], r"buybacks?|share repurchases?"),
    "dividends": ("Dividends paid", "cash", ["Cash Dividends Paid", "Common Stock Dividend Paid"], r"dividends? paid|dividends?"),
}
# Kennzahl: (Anzeige, Block, Art, Umschreibung im Fliesstext oder None)
GROWTH = [("revenue", "income"), ("cost_of_revenue", "income"), ("gross_profit", "income"), ("operating_income", "income"),
          ("net_income", "income"), ("ebitda", "income"), ("eps", "income"), ("total_assets", "balance"),
          ("equity", "balance"), ("total_debt", "balance"), ("net_ppe", "balance"), ("ocf", "cash"), ("capex", "cash"),
          ("fcf", "cash")]
RATIOS = [("gross_margin", "Gross margin", "income", "pct", r"gross margin", ("gross_profit", "revenue")),
          ("operating_margin", "Operating margin", "income", "pct", r"operating margin", ("operating_income", "revenue")),
          ("net_margin", "Net margin", "income", "pct", r"net (?:profit |income )?margin", ("net_income", "revenue")),
          ("ebitda_margin", "EBITDA margin", "income", "pct", r"ebitda margin", ("ebitda", "revenue")),
          ("rd_to_revenue", "R&D to revenue", "income", "pct", None, ("rd", "revenue")),
          ("tax_rate", "Effective tax rate", "income", "pct", r"(?:effective )?tax rate", ("tax", "pretax_income")),
          ("equity_ratio", "Equity ratio (equity / total assets)", "balance", "pct", r"equity ratio", ("equity", "total_assets")),
          ("current_ratio", "Current ratio", "balance", "x", r"current ratio", ("current_assets", "current_liabilities")),
          ("debt_to_equity", "Debt to equity", "balance", "x", r"debt[- ]to[- ]equity", ("total_debt", "equity")),
          ("fcf_margin", "Free cash flow margin", "cash", "pct", r"(?:free cash flow|fcf) margin", ("fcf", "revenue")),
          ("capex_to_revenue", "Capital expenditure to revenue", "cash", "pct", None, ("capex", "revenue"))]
HEAD = ("KEY RATIOS for {t}, computed in Python from the Yahoo Finance statements. Copy these figures as given and cite them "
        "as [2]. Do not recompute them and do not add a \"(derived: ...)\" note to them; a figure that is not in this table "
        "and not in the statements still needs its calculation.")
_CACHE = {}


def frames(ticker):
    """Die drei Jahresabschluesse von Yahoo (wie die Analyse-Tools sie laden), je Lauf einmal."""
    t = str(ticker).upper()
    if t not in _CACHE:
        from finrobot.data_source import YFinanceUtils
        _CACHE[t] = {"income": YFinanceUtils.get_income_stmt(t), "balance": YFinanceUtils.get_balance_sheet(t),
                     "cash": YFinanceUtils.get_cash_flow(t)}
    return _CACHE[t]


def frames_from_folder(folder):
    """Abschluesse aus den Auftragsdateien eines Report-Ordners (income_stmt.txt usw.) zuruecklesen: fuer Pruefungen
    bestehender Reports ohne Netz."""
    import pandas as pd
    out = {}
    for kind, name in (("income", "income_stmt.txt"), ("balance", "balance_sheet.txt"), ("cash", "cash_flow.txt")):
        p = Path(folder) / name
        if not p.exists():
            continue
        lines = p.read_text(encoding="utf-8", errors="ignore").split("\n\nResource:")[0].splitlines()[1:]
        cols = [pd.Timestamp(x) for x in lines[0].split()]
        idx, rows = [], []
        for ln in lines[1:]:
            tok = ln.split()
            if len(tok) <= len(cols):
                continue
            try:
                vals = [float(x) for x in tok[-len(cols):]]
            except ValueError:
                continue
            idx.append(" ".join(tok[:-len(cols)]))
            rows.append(vals)
        out[kind] = pd.DataFrame(rows, index=idx, columns=cols)
    return out


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if v != v else v


def table(fr):
    """{"cols": [Stichtage, neuester zuerst], "labels": ["FY2025", ...], "values": {id: [..]}, "ratios": {id: [..]},
    "growth": {id: [..]}}; Geldwerte in der Waehrung des Abschlusses, unskaliert."""
    inc = fr.get("income")
    if inc is None or not len(inc.columns):
        return None
    cols = sorted(inc.columns, reverse=True)[:4]
    vals = {}
    for k, (_, kind, names, _) in ROWS.items():
        df = fr.get(kind)
        row = next((df.loc[n] for n in names if df is not None and n in df.index), None)
        if row is not None and getattr(row, "ndim", 1) > 1:
            row = row.iloc[0]
        vals[k] = [_num(row.get(c)) if row is not None else None for c in cols]
    if all(v is None for v in vals["capex"]) is False:
        vals["capex"] = [abs(v) if v is not None else None for v in vals["capex"]]     # Yahoo fuehrt Auszahlungen negativ
    for k in ("buybacks", "dividends"):
        vals[k] = [abs(v) if v is not None else None for v in vals[k]]
    n = len(cols)
    ratios = {}
    for rid, _, _, unit, _, (a, b) in RATIOS:
        ratios[rid] = [(vals[a][i] / vals[b][i] * (100 if unit == "pct" else 1))
                       if vals[a][i] is not None and vals[b][i] not in (None, 0) and (unit == "pct" or vals[b][i] > 0)
                       else None for i in range(n)]
    growth = {k: [((vals[k][i] / vals[k][i + 1] - 1) * 100) if i + 1 < n and vals[k][i] is not None
                  and vals[k][i + 1] is not None and vals[k][i + 1] > 0 else None for i in range(n)] for k, _ in GROWTH}
    vals["net_debt"] = [(vals["total_debt"][i] - vals["cash"][i]) if vals["total_debt"][i] is not None
                        and vals["cash"][i] is not None else None for i in range(n)]
    return {"cols": [str(c)[:10] for c in cols], "labels": [f"FY{c.year}" for c in cols], "values": vals,
            "ratios": ratios, "growth": growth}


def _fmt(v, unit):
    if v is None:
        return "n/a"
    return f"{v:+.1f}%" if unit == "g" else f"{v:.1f}%" if unit == "pct" else f"{v:.2f}x" if unit == "x" else f"{v / 1e6:,.0f}"


def block(kind, ticker, fr=None):
    """Kennzahlen-Tabelle fuer den Auftrag eines Analyse-Tools (kind: income | balance | cash). Leer, wenn keine Daten."""
    tb = table(fr or frames(ticker))
    if not tb:
        return ""
    n = min(3, len(tb["cols"]))
    rows = [("Fiscal year ended", tb["cols"][:n])]
    for k, kd in GROWTH:
        if kd == kind:
            rows.append((f"{ROWS[k][0]} growth vs prior year", [_fmt(v, "g") for v in tb["growth"][k][:n]]))
    if kind == "cash":
        rows.append(("Free cash flow in millions (Yahoo: operating cash flow less capital expenditure)",
                     [_fmt(v, "mn") for v in tb["values"]["fcf"][:n]]))
    for rid, label, kd, unit, _, _ in RATIOS:
        if kd == kind:
            rows.append((label, [_fmt(v, unit) for v in tb["ratios"][rid][:n]]))
    if kind == "balance":
        rows.append(("Net debt in millions (total debt less cash and short-term investments)",
                     [_fmt(v, "mn") for v in tb["values"]["net_debt"][:n]]))
    rows = [r for r in rows if any(x != "n/a" for x in r[1])]
    if len(rows) < 2:
        return ""
    w = max(len(r[0]) for r in rows) + 2
    return HEAD.format(t=str(ticker).upper()) + "\n" + "\n".join(r[0].ljust(w) + "".join(x.rjust(14) for x in r[1]) for r in rows)


def source_values(ticker, fr=None):
    """Dieselben Kennzahlen als Quelle fuer den Faktencheck: [(Wert, Notiz)], Notiz mit Kennzahl und Geschaeftsjahr."""
    try:
        tb = table(fr or frames(ticker))
    except Exception:
        tb = None
    out = []
    if not tb:
        return out
    for i, lab in enumerate(tb["labels"]):
        for k, _ in GROWTH:
            v = tb["growth"][k][i]
            if v is not None and i + 1 < len(tb["labels"]):
                out.append((f"{abs(v):.2f}%", f"{ROWS[k][0]} growth {lab} vs {tb['labels'][i + 1]} (computed from the "
                                              f"statements): {v:+.1f}%"))
        for rid, label, _, unit, _, _ in RATIOS:
            v = tb["ratios"][rid][i]
            if v is not None:
                out.append((f"{abs(v):.2f}%" if unit == "pct" else f"{v:.3f}",
                            f"{label} {lab} (computed from the statements): {_fmt(v, unit)}"))
        v = tb["values"]["net_debt"][i]
        if v is not None:
            out.append((f"{abs(v) / 1e6:.1f}", f"Net debt {lab} (computed from the statements): {v / 1e6:,.0f} million"))
    return out


# =============================================================== Periodenpruefung
_NUMTOK = re.compile(r"\d[\d,]*(?:\.\d+)?")
_YEAR = re.compile(r"(?<![\d.,$])(?:FY\s?|fiscal(?: year)? )?(20[0-3]\d)(?!\d|,\d|\.\d)")
_PRIOR_L = re.compile(r"(?:\bfrom|\bagainst|\bversus|\bvs\.?|\bcompared (?:with|to)|\bprior[- ]year(?: (?:figure|level|period))?"
                      r"(?: of)?|\bprevious(?:ly)?|\byear[- ]ago(?: level)?(?: of)?)\s*(?:about |around |roughly |approximately "
                      r"|nearly |just |only )?(?:USD |US\$|NT\$|\$|EUR |€)?$", re.I)
_PRIOR_R = re.compile(r"^(?:\s*(?:billion|million|bn|mn|trillion))?[^.;\d]{0,14}?\b(?:a year earlier|a year ago|in the prior year|"
                      r"in the previous year|the year before|last year|year[- ]ago|the prior year)\b", re.I)
_PRIOR_ANY = re.compile(r"\bfrom\b|\bagainst\b|\bversus\b|\bvs\b|compared (?:with|to)|prior|previous|year[- ]ago|a year earlier|"
                        r"last year|year before|earlier", re.I)
_SKIP = re.compile(r"\b(?:quarter(?:ly)?|q[1-4]|ttm|trailing|average|cumulative|combined|peak|guidance|guide[sd]?|consensus|"
                   r"expect(?:s|ed)?|forecast|target|estimate[sd]?|years ago|over the (?:past|last)|since 20|per share of|compound(?:ed|s)?|cagr|"
                   r"segment|segments|peer|peers)\b", re.I)


_THRESH = re.compile(r"(?:\bbelow|\babove|\bat least|\bat most|\bat or (?:above|below)|\bunder|\bover|\bexceed(?:s|ing)?|"
                     r"\bno (?:better|worse|more|less) than|\b(?:less|more|greater|lower|higher) than|\bremains? at|"
                     r"\bstays? at|\bminimum of|\bmaximum of)\s*(?:about |around |roughly )?(?:USD |US\$|NT\$|\$|EUR |€|-)?$", re.I)
_BOUND = re.compile(r";|,\s*(?:or|and|but|while|whereas)\b|\b(?:or|and|while|whereas)\b", re.I)


def _find_metric(left, right, pct):
    """Naechstgelegene Kennzahl vor der Zahl im selben Satzteil (sonst direkt danach): (id, Anzeige) oder None."""
    best = None
    cands = ([(rid, label, rx) for rid, label, _, unit, rx, _ in RATIOS if rx and unit == "pct"] if pct
             else [(k, v[0], v[3]) for k, v in ROWS.items()])
    for mid, label, rx in cands:
        for m in re.finditer(rf"(?<![A-Za-z])(?:{rx})(?![A-Za-z])", left, re.I):
            key = (m.end(), m.end() - m.start())
            if best is None or key > best[0]:
                best = (key, mid, label)
    if best and not pct:                      # "operating margin of 11.2% on revenue of $716.9 billion": Margen sind keine Betraege
        tail = left[best[0][0]:best[0][0] + 12].lower()
        if re.match(r"\s*(?:margin|growth|ratio|rate)\b", tail):
            best = None
    if pct:                                   # "19.4% tax rate": die Kennzahl steht direkt hinter der Zahl
        for mid, label, rx in cands:
            if re.match(rf"\s*(?:{rx})(?![A-Za-z])", right, re.I):
                return mid, label
    if best:
        between = [m.group(0) for m in _NUMTOK.finditer(left[best[0][0]:])]
        if pct and any(not re.fullmatch(r"20[0-3]\d", x) for x in between) and not _PRIOR_L.search(left):
            return None                       # "19.4% tax rate and 16% rebate growth": die Kennzahl gehoert zur anderen Zahl
        return best[1], best[2]
    for mid, label, rx in cands:
        m = re.match(rf"\s*(?:billion|million|bn|mn|trillion)?\s*(?:of|in)\s+(?:{rx})(?![A-Za-z])", right, re.I)
        if m and not pct:
            return mid, label
    return None


def period_check(claims, tb, fyear=None):
    """Setzt an geprueften Behauptungen period_ok (True/False) und period_note. Rueckgabe: Zusammenfassung."""
    if not tb:
        return {"checked": 0, "ok": 0, "issues": []}
    labels = tb["labels"]
    years = [int(x[2:]) for x in labels]
    cur = years.index(int(fyear)) if fyear and str(fyear).isdigit() and int(fyear) in years else 0
    checked, ok, issues = 0, 0, []
    for c in claims:
        c.pop("period_ok", None), c.pop("period_note", None)
        pct = c.get("kind") == "pct"
        if not (pct or c.get("kind") == "money"):
            continue
        ctx = str(c.get("context") or "").strip(". ")
        txt = str(c.get("text") or "")
        hits = [m.start() for m in re.finditer(re.escape(txt), ctx)]
        if not hits:
            continue
        pos = min(hits, key=lambda p: abs(p + len(txt) / 2 - len(ctx) / 2))
        left_all, right_all = ctx[:pos], ctx[pos + len(txt):]
        cut = max((m.end() for m in re.finditer(r"[.;!?]\s+(?=[A-Z(])", left_all)), default=0)
        left = left_all[cut:]
        m_end = re.search(r"[.;!?](?:\s|$)", right_all)
        right = right_all[:m_end.start()] if m_end else right_all
        sent = left + txt + right
        if _SKIP.search(sent) or "derived:" in sent or _THRESH.search(left):
            continue
        if any(int(m.group(1)) > years[cur] for m in _YEAR.finditer(sent)):
            continue                                  # Satz nennt ein Jahr nach dem Berichtsjahr: Prognose, kein Ist-Wert
        if pct and not int(c.get("decimals") or 0):
            continue                                  # ganze Prozentzahlen treffen zu leicht zufaellig ein anderes Jahr
        found = _find_metric(left, right, pct)
        if not found:
            continue
        mid, label = found
        if pct:
            series = tb["ratios"].get(mid) or []
            val, tol = abs(float(c.get("value") or 0)), 0.5 * 10 ** (-int(c.get("decimals") or 0)) + 0.05
        elif mid == "eps":
            if c.get("money_mn") is not None:
                continue
            series = tb["values"]["eps"]
            val, tol = abs(float(c.get("value") or 0)), 0.5 * 10 ** (-int(c.get("decimals") or 0)) + 0.005
        else:
            if c.get("money_mn") is None or not c.get("value"):
                continue
            series = [v / 1e6 if v is not None else None for v in tb["values"].get(mid) or []]
            val = abs(float(c["money_mn"]))
            tol = max(0.5 * 10 ** (-int(c.get("decimals") or 0)) * abs(val / float(c["value"])), 0.002 * val)
        match = [i for i, v in enumerate(series) if v is not None and abs(abs(v) - val) <= tol]
        if not match:
            continue
        # Welches Geschaeftsjahr meint der Satz fuer diese Zahl?
        exp, why = None, ""
        yr = re.match(r"\s*(?:billion|million|bn|mn|trillion)?\s*(?:\(|in |for |during |at (?:the )?end of )?(?:FY\s?|fiscal(?: year)? )?"
                      r"(20[0-3]\d)\b", right)
        if yr and int(yr.group(1)) in years:
            exp, why = years.index(int(yr.group(1))), f"the sentence names {yr.group(1)}"
        elif yr:
            continue
        if exp is None:
            toks = list(_NUMTOK.finditer(left))
            last = toks[-1] if toks else None
            ym = [m for m in _YEAR.finditer(left)]
            if last is not None and ym and ym[-1].start(1) == last.start() and not _PRIOR_ANY.search(left[ym[-1].end():]) \
                    and not _BOUND.search(left[ym[-1].end():]):
                y = int(ym[-1].group(1))
                if y not in years:
                    continue
                exp, why = years.index(y), f"the sentence names {y}"
        if exp is None and (_PRIOR_L.search(left) or _PRIOR_R.search(right)):
            if any(int(m.group(1)) not in years[cur:cur + 2] for m in _YEAR.finditer(sent)):
                continue                              # "from ... in 2022": Bezug auf ein anderes Jahr als das Vorjahr
            exp, why = cur + 1, "the sentence refers to the prior year"
        if exp is None:
            others = [int(m.group(1)) for m in _YEAR.finditer(sent) if int(m.group(1)) != years[cur]]
            if others or _PRIOR_ANY.search(sent):
                continue                              # Satz spricht (auch) von einer anderen Periode: nicht eindeutig
            exp, why = cur, f"the sentence speaks of {labels[cur]} without naming another year"
        if exp >= len(labels):
            continue
        if exp not in match and min(abs(i - exp) for i in match) != 1:
            continue                                  # nur das Nachbarjahr zaehlt als Verwechslung, nicht ein Zufallstreffer
        checked += 1
        if exp in match:
            ok += 1
            c["period_ok"] = True
            continue
        got = min(match, key=lambda i: abs(i - exp))
        ev = series[exp]
        shown = (f"{ev:.1f}%" if pct else f"{ev:,.2f}" if mid == "eps" else f"{ev:,.0f} million") if ev is not None else "n/a"
        note = (f"{label}: {txt} is the {labels[got]} figure in the statements, but {why} ({labels[exp]}: {shown}). "
                "Check the period.")
        c["period_ok"], c["period_note"] = False, note
        issues.append({"text": txt, "section": c.get("section"), "metric": label, "found": labels[got],
                       "expected": labels[exp], "note": note, "context": ctx[:220], "claim_context": c.get("context")})
    return {"checked": checked, "ok": ok, "issues": issues}


def period_check_file(ticker, pdf_path, fyear=None, fr=None):
    """Faktencheck-Datei eines Annual Report um die Periodenpruefung ergaenzen (kein Modellaufruf)."""
    base = str(pdf_path)[:-4]
    p = Path(base + "_factcheck.json")
    if not p.exists():
        return None
    from datetime import datetime
    fc = json.load(open(p, encoding="utf-8"))
    tb = table(fr or frames(ticker))
    res = period_check(fc.get("claims") or [], tb, fyear)       # aendert nur die geladene Kopie
    res.update({"ticker": str(ticker).upper(), "fyear": str(fyear or ""), "labels": (tb or {}).get("labels"),
                "created": datetime.now().isoformat(timespec="seconds")})
    json.dump(res, open(base + "_periodcheck.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return res
