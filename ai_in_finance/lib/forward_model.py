"""
Prognosemodell (Forward Model) je Firma - eigene Erweiterung von BLUMBOERG.

Bisher hat BLUMBOERG nur zurueckgerechnet (Reverse DCF: welches Wachstum steckt im Kurs?) und Kursziel/Rating
vom Analystenkonsens uebernommen. Dieses Modul rechnet vorwaerts und liefert ein eigenes Kursziel:

1. Ist-Zahlen (letztes Geschaeftsjahr, 3 Jahre Historie) und Konsens kommen von Yahoo Finance
   (finrobot/functional/outlook.py, dieselben Helfer wie Reverse DCF und IRR).
2. Treiber je Szenario (Bull/Base/Bear) fuer 5 Jahre: Umsatzwachstum, EBIT-Marge, Abschreibungen und Capex
   in % vom Umsatz, Working Capital, Steuerquote, Aktienzahl, WACC, ewiges Wachstum, RONIC, Ziel-KGV.
   Ohne KI: Startwerte aus Konsens und Historie. Mit KI: ein Modellaufruf schlaegt die Treiber aus dem
   Annual Report und den Quarter Records vor; jede Zahl wird auf plausible Bereiche um die Startwerte begrenzt
   (das Sprachmodell rechnet nichts, es setzt nur Annahmen).
3. Die Rechnung ist deterministisch (diese Datei): GuV -> EPS, freier Cashflow (SBC zaehlt als Kosten, weil
   er im EBIT steckt und nicht zurueckaddiert wird), DCF mit Endwert nach Wertreiberformel
   NOPAT x (1 - g/RONIC) / (WACC - g), Kursziel in 12 Monaten = 50 % DCF + 50 % Ziel-KGV x Forward-EPS.
4. Rating aus der erwarteten Rendite (Kursziel + Dividende): BUY > 15 %, SELL < -10 %, sonst HOLD.
5. Jede Neuberechnung (nach Annual Report, Quarter Records oder per Knopf) wird mit Datum und Anlass in
   <TICKER>_history.jsonl protokolliert - so sieht man, wie sich Kursziel und EPS-Schaetzungen veraendert haben.

Ablage: research/model/<TICKER>.json (letzter Stand) und <TICKER>_history.jsonl (Revisionen).
"""
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

AIF = Path(__file__).resolve().parents[1]
STORE = AIF / "research" / "model"
YEARS = 5
FADE = 5                                   # Jahre 6-10: Abflachen auf das ewige Wachstum
SCENARIOS = ("bear", "base", "bull")
WEIGHTS = {"bear": 0.25, "base": 0.50, "bull": 0.25}
DCF_WEIGHT = 0.5
BUY, SELL = 0.15, -0.10
ERP = 0.05


# --------------------------------------------------------------------------------------------- Helfer
def _num(x):
    try:
        v = float(x)
        return v if v == v and abs(v) != float("inf") else None
    except (TypeError, ValueError):
        return None


def _clip(v, lo, hi):
    return min(max(v, lo), hi)


def _load(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return None


def _vec(v, n=YEARS):
    """Zahl oder Liste -> Liste mit n Werten (letzter Wert wird fortgeschrieben)."""
    if isinstance(v, (list, tuple)):
        xs = [_num(x) for x in v if _num(x) is not None]
        if not xs:
            return None
        return (xs + [xs[-1]] * n)[:n]
    x = _num(v)
    return None if x is None else [x] * n


# ------------------------------------------------------------------------------------ Ist-Zahlen laden
def actuals(t):
    """Ist-Zahlen von Yahoo Finance (Mio. in Berichtswaehrung), Kurs in Handelswaehrung."""
    from .valuation_data import _outlook
    ol = _outlook()
    tk = ol._ticker(t)
    inc, cf, bs = ol._get(tk, "income_stmt"), ol._get(tk, "cashflow"), ol._get(tk, "balance_sheet")
    try:
        info = tk.info or {}
    except Exception:
        info = {}
    if inc is None or "Total Revenue" not in inc.index:
        raise RuntimeError("no income statement from Yahoo Finance (no internet connection?)")
    cols = [c for c in sorted(inc.columns) if _num(inc.loc["Total Revenue", c])][-4:]
    r = lambda df, names, c: ol._row(df, names, c) if df is not None and c in getattr(df, "columns", []) else None
    hist = []
    for c in cols:
        rev = _num(inc.loc["Total Revenue", c])
        ebit = r(inc, ["Operating Income", "Total Operating Income As Reported", "EBIT"], c)
        da = r(cf, ["Depreciation And Amortization", "Depreciation Amortization Depletion"], c) or \
            r(inc, ["Reconciled Depreciation"], c)
        capex = r(cf, ["Capital Expenditure"], c)
        gp = r(inc, ["Gross Profit"], c)
        hist.append({
            "fy": c.year, "end": c.date().isoformat(), "rev": rev / 1e6,
            "gp": gp / 1e6 if gp is not None else None,
            "ebit": ebit / 1e6 if ebit is not None else None,
            "da": abs(da) / 1e6 if da is not None else None,
            "capex": abs(capex) / 1e6 if capex is not None else None,
            "sbc": (r(cf, ["Stock Based Compensation"], c) or 0) / 1e6,
            "ni": (r(inc, ["Net Income Common Stockholders", "Net Income"], c) or 0) / 1e6,
            "eps": r(inc, ["Diluted EPS"], c),
            "shares": (r(inc, ["Diluted Average Shares"], c) or 0) / 1e6 or None,
            "tax": r(inc, ["Tax Rate For Calcs"], c),
        })
    c = cols[-1]
    debt = r(bs, ["Total Debt"], c) or 0.0
    cash = r(bs, ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"], c) or 0.0
    fx = ol._fx_to_fin(info) or 1.0                       # Handelswaehrung -> Berichtswaehrung
    rf, _ = ol._risk_free()
    beta = _num(info.get("beta"))
    try:
        cons = ol.get_consensus(t, last_fy=c.year)
    except Exception:
        cons = {}
    return {
        "t": t.upper(), "name": info.get("shortName") or t, "cur": info.get("currency"),
        "fin_cur": info.get("financialCurrency"), "fx": fx,
        "price": _num(info.get("currentPrice") or info.get("regularMarketPrice")),
        "shares_now": (_num(info.get("sharesOutstanding")) or 0) / 1e6 or None,
        "net_cash": (cash - debt) / 1e6, "hist": hist,
        "beta": beta, "rf": rf, "fwd_pe": _num(info.get("forwardPE")),
        "div_yield": _num(info.get("dividendYield")), "cons_pt": _num(info.get("targetMeanPrice")),
        "cons": [{"fy": y.get("fy"), "rev": _num(y.get("rev")), "eps": _num(y.get("eps")),
                  "growth": _num(y.get("growth"))} for y in (cons or {}).get("years") or []],
        "asof": datetime.now().isoformat(timespec="minutes"),
    }


# ------------------------------------------------------------------------------------- Startwerte
def _avg(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def default_drivers(a):
    """Basisfall ohne KI: Konsens fuer zwei Jahre, danach Abflachen; Kostenquoten aus der Historie."""
    h = a["hist"]
    last = h[-1]
    pct = lambda k: [x[k] / x["rev"] for x in h[-2:] if x.get(k) is not None and x["rev"]]
    tax = _clip(_num(last.get("tax")) or 0.21, 0.10, 0.30)
    beta = _clip(a.get("beta") or 1.1, 0.6, 2.5)
    wacc = _clip((a.get("rf") or 0.0425) + beta * ERP, 0.07, 0.15)
    tg = 0.025
    # Wachstum: Konsens Jahr 1-2, sonst historischer 3-Jahres-Schnitt
    hg = None
    if len(h) >= 2 and h[0]["rev"]:
        hg = (last["rev"] / h[0]["rev"]) ** (1 / (len(h) - 1)) - 1
    cons = [c for c in a.get("cons") or [] if c.get("rev")]
    g = []
    prev = last["rev"]
    for c in cons[:2]:
        g.append(c["rev"] / prev - 1)
        prev = c["rev"]
    while len(g) < 2:
        g.append(_clip(hg if hg is not None else 0.05, -0.05, 0.30))
    g = [_clip(x, -0.20, 0.60) for x in g]
    g_end = max(tg + 0.01, min(g[1], 0.30) * 0.5)
    g += [g[1] + (g_end - g[1]) * (i / 3) for i in (1, 2, 3)]
    # Marge: zuletzt, Jahr 1-2 aus Konsens-EPS abgeleitet (wenn vorhanden)
    m0 = (last["ebit"] or 0) / last["rev"]
    sh = last.get("shares") or a.get("shares_now") or 1
    m = []
    prev = last["rev"]
    shs = [x["shares"] for x in h if x.get("shares")]
    sh_chg = _clip((shs[-1] / shs[0]) ** (1 / (len(shs) - 1)) - 1, -0.04, 0.03) if len(shs) >= 2 and shs[0] else 0.0
    for i, c in enumerate(cons[:2]):
        if c.get("eps") and c.get("rev"):
            ebit = c["eps"] * sh * (1 + sh_chg) ** (i + 1) / (1 - tax) - _interest(a, wacc)
            m.append(_clip(ebit / c["rev"], m0 - 0.08, m0 + 0.08))
    while len(m) < 2:
        m.append(m[-1] if m else m0)
    gm = (last.get("gp") or 0) / last["rev"] if last.get("gp") else None
    m_tgt = _clip(0.35 * gm, 0.10, 0.30) if gm else 0.12  # Zielmarge fuer Verlust-/Niedrigmargenfirmen aus der Bruttomarge
    if m[1] < m_tgt:                                         # Marge steigt bis Jahr 5 linear auf das Ziel
        m += [m[1] + (m_tgt - m[1]) * i / 3 for i in (1, 2, 3)]
    else:
        m += [m[1]] * 3
    da = _avg(pct("da")) or 0.04
    capex = _avg(pct("capex")) or da
    pe = _clip(a.get("fwd_pe") or 18.0, 8.0, 40.0)
    return {"growth": [round(x, 4) for x in g], "margin": [round(x, 4) for x in m], "da_pct": [round(da, 4)] * YEARS,
            "capex_pct": [round(capex, 4)] * YEARS, "nwc_pct": 0.05, "tax": round(tax, 4), "share_chg": round(sh_chg, 4),
            "wacc": round(wacc, 4), "tg": tg, "ronic": round(max(wacc + 0.05, min(0.25, 2 * wacc)), 4), "exit_pe": round(pe, 1)}


def scenario_drivers(base, bull=None, bear=None):
    """Bull/Bear aus dem Basisfall mit Abschlaegen/Aufschlaegen (oder den von der KI gesetzten Abweichungen)."""
    dflt = {"bull": {"growth": 0.03, "margin": 0.02, "exit_pe": 0.15, "wacc": -0.005},
            "bear": {"growth": -0.04, "margin": -0.03, "exit_pe": -0.20, "wacc": 0.005}}
    out = {"base": base}
    for s, given in (("bull", bull), ("bear", bear)):
        d = {**dflt[s], **{k: v for k, v in (given or {}).items() if _num(v) is not None}}
        x = dict(base)
        fade = [1.0, 1.0, 0.8, 0.6, 0.5]                    # Abweichung wirkt am staerksten in den ersten Jahren
        x["growth"] = [round(g + d["growth"] * f, 4) for g, f in zip(base["growth"], fade)]
        x["margin"] = [round(m + d["margin"] * min(1, (i + 1) / 2), 4) for i, m in enumerate(base["margin"])]
        x["exit_pe"] = round(base["exit_pe"] * (1 + d["exit_pe"]), 1)
        x["wacc"] = round(base["wacc"] + d["wacc"], 4)
        out[s] = x
    return out


def _interest(a, wacc):
    """Zinsergebnis grob aus Nettokasse: Guthaben zum risikofreien Satz x 0,8, Schulden zu rf + 2 %."""
    nc = a.get("net_cash") or 0.0
    rf = a.get("rf") or 0.0425
    return nc * rf * 0.8 if nc > 0 else nc * (rf + 0.02)


# ----------------------------------------------------------------------------------------- Rechnung
def project(a, d):
    """Deterministische 5-Jahres-Rechnung eines Szenarios. Rueckgabe: Jahreszeilen und Werte je Aktie."""
    last = a["hist"][-1]
    g, m = _vec(d["growth"]), _vec(d["margin"])
    da, cx = _vec(d["da_pct"]), _vec(d["capex_pct"])
    tax, wacc, tg = d["tax"], d["wacc"], d["tg"]
    ronic = max(d.get("ronic") or wacc + 0.05, wacc + 0.005)
    rev_p = last["rev"]
    sh = last.get("shares") or a.get("shares_now")
    intr = _interest(a, wacc)
    rows = []
    for i in range(YEARS):
        rev = rev_p * (1 + g[i])
        ebit = rev * m[i]
        nopat = ebit * (1 - tax)
        dnwc = (rev - rev_p) * d.get("nwc_pct", 0.05)
        ufcf = nopat + rev * da[i] - rev * cx[i] - dnwc
        sh = sh * (1 + d.get("share_chg", 0.0))
        ni = (ebit + intr) * (1 - tax)
        rows.append({"fy": last["fy"] + i + 1, "rev": rev, "growth": g[i], "ebit": ebit, "margin": m[i],
                     "da": rev * da[i], "capex": rev * cx[i], "dnwc": dnwc, "nopat": nopat, "ufcf": ufcf,
                     "ni": ni, "shares": sh, "eps": ni / sh if sh else None})
        rev_p = rev
    # Jahre 6-10: Wachstum laeuft linear auf das ewige Wachstum zu, Marge bleibt; Reinvestition aus RONIC
    # (FCF = NOPAT x (1 - g / RONIC)), damit es keinen Sprung vom letzten Planjahr auf den Endwert gibt.
    fade = []
    nopat_p, g5 = rows[-1]["nopat"], g[-1]
    for j in range(1, FADE + 1):
        gj = g5 + (tg - g5) * j / FADE
        nopat_p *= 1 + gj
        rev_p *= 1 + gj
        fade.append({"fy": last["fy"] + YEARS + j, "rev": rev_p, "growth": gj, "nopat": nopat_p,
                     "ufcf": nopat_p * (1 - gj / ronic), "fade": True})
    flows = rows + fade
    n = len(flows)
    pv = sum(r["ufcf"] / (1 + wacc) ** (i + 1) for i, r in enumerate(flows))
    tv = flows[-1]["nopat"] * (1 + tg) * (1 - tg / ronic) / (wacc - tg)
    pv_tv = tv / (1 + wacc) ** n
    ev = pv + pv_tv
    equity = ev + (a.get("net_cash") or 0.0)
    sh0 = a.get("shares_now") or last.get("shares")
    fx = a.get("fx") or 1.0
    dcf_now = equity / sh0 / fx                               # je Aktie in Handelswaehrung
    dy = _dy(a)                                               # Yahoo liefert teils Prozentpunkte
    price = a.get("price")
    dcf_12m = dcf_now * (1 + wacc) - (price or dcf_now) * dy
    # Forward-EPS zum Zieltermin (heute + 12 Monate), zeitgewichtet ueber zwei Geschaeftsjahre
    k, w = _fwd_index(a)
    e1, e2 = rows[k]["eps"], rows[min(k + 1, YEARS - 1)]["eps"]
    fwd_eps = (w * e1 + (1 - w) * e2) / fx if e1 is not None and e2 is not None else None
    pe_val = d["exit_pe"] * fwd_eps if fwd_eps and fwd_eps > 0 and d.get("exit_pe") else None
    pt = DCF_WEIGHT * dcf_12m + (1 - DCF_WEIGHT) * pe_val if pe_val else dcf_12m
    pt = max(pt, 0.0)                                         # negatives Eigenkapital -> Kursziel 0
    return {"rows": rows, "fade": fade, "pv_fcf": pv, "tv": tv, "pv_tv": pv_tv, "tv_share": pv_tv / ev if ev else None, "ev": ev,
            "equity": equity, "dcf_now": dcf_now, "dcf_12m": dcf_12m, "fwd_eps": fwd_eps, "pe_val": pe_val, "pt": pt,
            "ret": (pt / price - 1 + dy) if price else None}


def _shift(d0, years):
    try:
        return d0.replace(year=d0.year + years)
    except ValueError:                                        # 29. Februar
        return d0.replace(year=d0.year + years, day=28)


def rating(ret):
    if ret is None:
        return "n/a"
    return "BUY" if ret > BUY else ("SELL" if ret < SELL else "HOLD")


def sensitivity(a, d):
    """DCF-Wert je Aktie heute fuer WACC +-1 % und ewiges Wachstum +-0,5 % (Basisfall)."""
    ws = [d["wacc"] + x for x in (-0.01, -0.005, 0.0, 0.005, 0.01)]
    gs = [d["tg"] + x for x in (-0.005, 0.0, 0.005)]
    return {"wacc": ws, "tg": gs, "grid": [[round(project(a, {**d, "wacc": w, "tg": t})["dcf_now"], 2) for w in ws]
                                            for t in gs]}


def fx_problem(a):
    """Grund, warum kein eigenes Kursziel ausgewiesen wird, oder None.
    Abschluss in anderer Waehrung als der Kurs (z. B. TSM: TWD gegen USD-ADR, ASML: EUR gegen USD): ohne Wechselkurs
    und ADR-Verhaeltnis waere das Kursziel falsch (TSM stand bei +1.849 %). Bis das sauber geloest ist: keins zeigen."""
    cur, fin = (a or {}).get("cur"), (a or {}).get("fin_cur")
    if cur and fin and cur != fin:
        return (f"Reported in {fin}, traded in {cur}: currency and ADR ratio are not handled yet, "
                "so no own price target is shown.")
    return None


def _guard(o):
    """Kursziel, Rendite und Rating entfernen, wenn die Waehrung nicht passt (Modellwerte bleiben unter pt_model)."""
    why = fx_problem(o.get("actuals") or o.get("_a"))
    if why and o.get("pt") is not None:
        o.update({"pt_model": o.get("pt"), "pt": None, "ret": None, "rating": None, "warn": why})
    elif why:
        o["warn"] = why
    return o


def evaluate(a, drivers):
    """Alle Szenarien rechnen, gewichtetes Kursziel und Rating."""
    res = {s: project(a, drivers[s]) for s in SCENARIOS}
    pt = sum(WEIGHTS[s] * res[s]["pt"] for s in SCENARIOS)
    dy = _dy(a)
    ret = (pt / a["price"] - 1 + dy) if a.get("price") else None
    out = {"scen": res, "pt": pt, "ret": ret, "rating": rating(ret), "sens": sensitivity(a, drivers["base"]), "_a": a}
    out = _guard(out)
    out.pop("_a", None)
    return out


# -------------------------------------------------------------------------------------- KI-Treiber
DRIVER_PROMPT = """You are the equity analyst covering {t} ({name}). Set the assumptions of a 5-year forecast model.
You do NOT calculate anything - a Python engine computes EPS, free cash flow, DCF and the price target from your
assumptions. Ground every assumption in the research below; stay close to the starting values unless the research
gives a concrete reason (guidance, segment trends, capex plans, margin drivers).
Your values are capped around the starting values: growth +-15 pp, EBIT margin +-10 pp, D&A +-6 pp, capex +-12 pp,
target P/E 0.6x-1.4x; stay inside these ranges.

[[INVESTOR_PROFILE]]

Last fiscal year FY{fy}: revenue {rev:,.0f} m {cur}, EBIT margin {m0:.1%}, D&A {da0:.1%} and capex {cx0:.1%} of revenue,
diluted shares {sh:,.0f} m. Analyst consensus: {cons}.
Starting values (years FY{fy1}-FY{fy5}): revenue growth {g}, EBIT margin {m}, D&A % revenue {da}, capex % revenue {cx},
target P/E {pe}, WACC {wacc:.1%}.

Research:
{research}

Return JSON only:
{{"growth": [5 decimals], "margin": [5 decimals], "da_pct": [5 decimals], "capex_pct": [5 decimals],
"exit_pe": <number>, "share_chg": <annual change in diluted shares, decimal>,
"bull": {{"growth": <extra growth in years 1-2, decimal>, "margin": <extra margin, decimal>, "exit_pe": <relative change, decimal>}},
"bear": {{"growth": <decimal, negative>, "margin": <decimal, negative>, "exit_pe": <decimal, negative>}},
"base_case": "<2 sentences: what has to happen>", "bull_case": "<1-2 sentences>", "bear_case": "<1-2 sentences>",
"key_driver": "<the one assumption the price target is most sensitive to>"}}"""


def _bounded(ai, base):
    """KI-Vorschlag auf Bereiche um die Startwerte begrenzen."""
    out = dict(base)
    lim = {"growth": (0.15, -0.20, 0.60), "margin": (0.10, -0.30, 0.70), "da_pct": (0.06, 0.0, 0.40),
           "capex_pct": (0.12, 0.0, 0.60)}
    for k, (band, lo, hi) in lim.items():
        v = _vec(ai.get(k))
        if v:
            out[k] = [round(_clip(_clip(x, b - band, b + band), lo, hi), 4) for x, b in zip(v, base[k])]
    pe = _num(ai.get("exit_pe"))
    if pe:
        out["exit_pe"] = round(_clip(pe, base["exit_pe"] * 0.6, base["exit_pe"] * 1.4), 1)
    sc = _num(ai.get("share_chg"))
    if sc is not None:
        out["share_chg"] = round(_clip(sc, -0.05, 0.05), 4)
    return out


def _research(t):
    from .valuation_data import _annual_args
    args = _annual_args(t)
    parts = [f"{k.replace('_', ' ').title()}: {str(args.get(k))[:1400]}" for k in
             ("investment_summary", "operating_results", "investment_theses", "risk_assessment") if args.get(k)]
    try:                                                      # Quarter Records (Thesenbuch), falls vorhanden
        from . import thesis_tracker as tt
        b = tt.load_book(t) if hasattr(tt, "load_book") else None
        if b:
            parts.append("Thesis milestones: " + json.dumps(b, ensure_ascii=False, default=str)[:1500])
    except Exception:
        pass
    return "\n\n".join(parts) or "(no research available)"


def suggest(t, a, base, model=None, llm=None):
    from .chat import call_llm
    from . import agent_settings as _AS
    h = a["hist"][-1]
    pc = lambda xs: ", ".join(f"{x:.1%}" for x in xs)
    cons = ", ".join(f"FY{c['fy']}: revenue {c['rev']:,.0f} m" + (f", EPS {c['eps']:.2f}" if c.get("eps") else "")
                     for c in a.get("cons") or [] if c.get("rev")) or "n/a"
    model = model or _AS.model("model")
    prompt = _AS.get("model.drivers", DRIVER_PROMPT).format(
        t=t, name=a.get("name") or t, fy=h["fy"], rev=h["rev"], cur=a.get("fin_cur") or "", m0=(h["ebit"] or 0) / h["rev"],
        da0=(h["da"] or 0) / h["rev"], cx0=(h["capex"] or 0) / h["rev"], sh=h.get("shares") or 0, cons=cons,
        fy1=h["fy"] + 1, fy5=h["fy"] + YEARS, g=pc(base["growth"]), m=pc(base["margin"]), da=pc(base["da_pct"]),
        cx=pc(base["capex_pct"]), pe=base["exit_pe"], wacc=base["wacc"], research=_research(t))
    raw, cost = (llm or call_llm)([{"role": "user", "content": prompt}], model=model, max_tokens=900)
    m = re.search(r"\{.*\}", raw or "", re.S)
    j = json.loads(m.group(0)) if m else {}
    lim = lambda dct, k, lo, hi: _clip(_num((dct or {}).get(k)) or 0.0, lo, hi)
    bull = {"growth": lim(j.get("bull"), "growth", 0.0, 0.10), "margin": lim(j.get("bull"), "margin", 0.0, 0.06),
            "exit_pe": lim(j.get("bull"), "exit_pe", 0.0, 0.35)}
    bear = {"growth": lim(j.get("bear"), "growth", -0.15, 0.0), "margin": lim(j.get("bear"), "margin", -0.08, 0.0),
            "exit_pe": lim(j.get("bear"), "exit_pe", -0.45, 0.0)}
    bull = {k: v for k, v in bull.items() if v} or None
    bear = {k: v for k, v in bear.items() if v} or None
    text = {k: str(j.get(k) or "")[:500] for k in ("base_case", "bull_case", "bear_case", "key_driver")}
    return _bounded(j, base), bull, bear, text, {"model": model, "cost": cost}


# ---------------------------------------------------------------------------------- Lauf und Ablage
def run(t, trigger="manual", use_ai=True, llm=None, a=None, model=None):
    """Ist-Zahlen holen, Treiber setzen, rechnen, speichern, Revision protokollieren."""
    t = t.upper()
    a = a or actuals(t)
    base = default_drivers(a)
    meta, text, bull, bear = {}, {}, None, None
    if use_ai:
        try:
            base, bull, bear, text, meta = suggest(t, a, base, model=model, llm=llm)
        except Exception as ex:
            meta = {"ai_error": str(ex)[:200]}
    drivers = scenario_drivers(base, bull, bear)
    ev = evaluate(a, drivers)
    prev = latest(t)
    out = {"t": t, "created": datetime.now().isoformat(timespec="minutes"), "trigger": trigger, "actuals": a,
           "drivers": drivers, "text": text, "meta": meta, "weights": WEIGHTS, "dcf_weight": DCF_WEIGHT,
           **ev, "prev": _summary(prev) if prev else None}
    STORE.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(STORE / f"{t}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    with open(STORE / f"{t}_history.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(_summary(out), ensure_ascii=False, default=str) + "\n")
    return out


def _summary(o):
    base = (o.get("scen") or {}).get("base") or {}
    rows = base.get("rows") or []
    return {"date": (o.get("created") or "")[:10], "trigger": o.get("trigger"), "price": (o.get("actuals") or {}).get("price"),
            "pt": o.get("pt"), "pt_base": base.get("pt"), "rating": o.get("rating"), "ret": o.get("ret"),
            "eps": {str(r["fy"]): round(r["eps"], 3) for r in rows[:3] if r.get("eps") is not None},
            "rev": {str(r["fy"]): round(r["rev"]) for r in rows[:3]}}


def latest(t):
    o = _load(STORE / f"{t.upper()}.json")
    return _guard(o) if o else o


def history(t):
    p = STORE / f"{t.upper()}_history.jsonl"
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def rebase(drivers, new_base):
    """Bull/Bear behalten ihren Abstand zum Basisfall, wenn der Basisfall von Hand geaendert wird."""
    old = drivers["base"]
    out = {"base": new_base}
    for s in ("bull", "bear"):
        x = dict(new_base)
        for k in ("growth", "margin", "da_pct", "capex_pct"):
            x[k] = [round(n + (o_s - o_b), 4) for n, o_s, o_b in zip(_vec(new_base[k]), _vec(drivers[s][k]), _vec(old[k]))]
        for k in ("wacc",):
            x[k] = round(new_base[k] + drivers[s][k] - old[k], 4)
        x["exit_pe"] = round(new_base["exit_pe"] * drivers[s]["exit_pe"] / old["exit_pe"], 1) if old.get("exit_pe") else new_base["exit_pe"]
        out[s] = x
    return out


def recalc(t, drivers, trigger="manual edit"):
    """Neu rechnen mit von Hand geaenderten Treibern (ohne neue Daten, ohne KI) und speichern."""
    o = latest(t)
    if not o:
        raise RuntimeError("no model yet")
    o.update(evaluate(o["actuals"], drivers))
    o.update({"drivers": drivers, "created": datetime.now().isoformat(timespec="minutes"), "trigger": trigger})
    json.dump(o, open(STORE / f"{t.upper()}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    with open(STORE / f"{t.upper()}_history.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(_summary(o), ensure_ascii=False, default=str) + "\n")
    return o


# ------------------------------------------------------------------------------------- Excel-Export
def export_xlsx(t, path=None):
    """Modell als Excel mit Formeln (Szenario-Wahl in Model!B2: 1 Bear, 2 Base, 3 Bull). Rueckgabe: Bytes."""
    import io
    from openpyxl import Workbook
    from openpyxl.comments import Comment
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter as L
    from openpyxl.worksheet.datavalidation import DataValidation
    o = latest(t)
    if not o:
        raise RuntimeError("no model yet")
    a, drv = o["actuals"], o["drivers"]
    h0 = a["hist"][-1]
    f = "Arial"
    BLUE, GREEN, BOLD = Font(name=f, color="0000FF"), Font(name=f, color="008000"), Font(name=f, bold=True)
    NORM, HEAD = Font(name=f), Font(name=f, bold=True, color="FFFFFF")
    FILL, KEY = PatternFill("solid", fgColor="1F3A5F"), PatternFill("solid", fgColor="FFFF00")
    line = Border(top=Side(style="thin"))
    PCT, MN, X, EPS = '0.0%;(0.0%);"-"', '#,##0;(#,##0);"-"', '0.0"x"', '0.00;(0.00);"-"'
    cur = a.get("fin_cur") or ""
    wb = Workbook()
    # ---------------------------------------------------------------- Treiber
    dr = wb.active
    dr.title = "Drivers"
    dr["A1"] = f"{t} forecast model - drivers (blue = input, change freely)"
    dr["A1"].font = Font(name=f, bold=True, size=12)
    years = [h0["fy"] + i + 1 for i in range(YEARS)]
    rowmap = {}
    r = 3
    for s in SCENARIOS:
        d = drv[s]
        dr.cell(r, 1, s.capitalize() + " case").font = HEAD
        for j, y in enumerate(years):
            c = dr.cell(r, 2 + j, f"FY{y}E")
            c.font, c.alignment = HEAD, Alignment(horizontal="right")
        for col in range(1, 2 + YEARS):
            dr.cell(r, col).fill = FILL
        rows = {}
        for i, (key, lab) in enumerate((("growth", "Revenue growth"), ("margin", "EBIT margin"),
                                        ("da_pct", "D&A % of revenue"), ("capex_pct", "Capex % of revenue"))):
            rr = r + 1 + i
            dr.cell(rr, 1, lab).font = NORM
            for j, v in enumerate(_vec(d[key])):
                c = dr.cell(rr, 2 + j, v)
                c.font, c.number_format = BLUE, PCT
            rows[key] = rr
        for i, (key, lab, fmt) in enumerate((("exit_pe", "Target P/E (x forward EPS)", X), ("wacc", "WACC", PCT))):
            rr = r + 5 + i
            dr.cell(rr, 1, lab).font = NORM
            c = dr.cell(rr, 2, d[key])
            c.font, c.number_format = BLUE, fmt
            rows[key] = rr
        rowmap[s] = rows
        r += 8
    base = drv["base"]
    k_idx, w_eps = _fwd_index(a)
    commons = [("tax", "Tax rate", base["tax"], PCT), ("nwc", "Change in working capital % of revenue change", base.get("nwc_pct", 0.05), PCT),
               ("shchg", "Annual change in diluted shares", base.get("share_chg", 0.0), PCT),
               ("tg", "Perpetual growth", base["tg"], PCT), ("ronic", "Return on new invested capital (RONIC)", base["ronic"], PCT),
               ("rf", "Risk-free rate", a.get("rf") or 0.0425, PCT), ("nc", f"Net cash ({cur} m)", a.get("net_cash") or 0.0, MN),
               ("rev0", f"Revenue FY{h0['fy']} ({cur} m)", h0["rev"], MN),
               ("sh0", f"Diluted shares FY{h0['fy']} (m)", h0.get("shares") or a.get("shares_now"), MN),
               ("shnow", "Shares outstanding today (m)", a.get("shares_now") or h0.get("shares"), MN),
               ("fx", "FX: reporting currency per trading currency", a.get("fx") or 1.0, "0.0000"),
               ("price", f"Share price ({a.get('cur') or ''})", a.get("price"), EPS),
               ("dy", "Dividend yield", _dy(a), PCT), ("dcfw", "Weight of DCF in price target", DCF_WEIGHT, PCT),
               ("k", "Forward EPS: first fiscal year (1-5)", k_idx + 1, "0"),
               ("w", "Forward EPS: weight of that year", w_eps, PCT)]
    dr.cell(r, 1, "Common inputs").font = HEAD
    for col in range(1, 2 + YEARS):
        dr.cell(r, col).fill = FILL
    C = {}
    for i, (key, lab, v, fmt) in enumerate(commons):
        rr = r + 1 + i
        dr.cell(rr, 1, lab).font = NORM
        c = dr.cell(rr, 2, v)
        c.font, c.number_format = BLUE, fmt
        C[key] = f"Drivers!$B${rr}"
    dr.cell(rr + 2, 1, f"Source: Yahoo Finance actuals and consensus as of {a.get('asof', '')[:10]}; drivers set by "
                       f"BLUMBOERG ({'AI proposal, bounded' if o.get('meta', {}).get('model') else 'defaults from consensus and history'}) "
                       f"on {o.get('created', '')[:10]}.").font = Font(name=f, italic=True, size=9)
    dr.cell(rr + 3, 1, "Forward EPS at the target date (today + 12 months) blends two fiscal years by time; "
                       "both inputs were computed from today's date.").font = Font(name=f, italic=True, size=9)
    dr.column_dimensions["A"].width = 46
    for j in range(YEARS):
        dr.column_dimensions[L(2 + j)].width = 11
    # ---------------------------------------------------------------- Modell
    m = wb.create_sheet("Model")
    m["A1"] = f"{t} forecast model ({cur} m, per share in {a.get('cur') or ''})"
    m["A1"].font = Font(name=f, bold=True, size=12)
    m["A2"], m["B2"] = "Scenario (1 Bear, 2 Base, 3 Bull)", 2
    m["A2"].font, m["B2"].font, m["B2"].fill = BOLD, BLUE, KEY
    m["C2"] = '=CHOOSE(B2,"Bear","Base","Bull")'
    dv = DataValidation(type="whole", operator="between", formula1="1", formula2="3")
    m.add_data_validation(dv)
    dv.add("B2")
    sel = lambda key, col: (f"CHOOSE($B$2,Drivers!{col}{rowmap['bear'][key]},Drivers!{col}{rowmap['base'][key]},"
                            f"Drivers!{col}{rowmap['bull'][key]})")
    selb = lambda key: sel(key, "$B$").replace("Drivers!$B$", "Drivers!$B$")
    m["A4"] = "Fiscal year"
    labels = {6: "Revenue growth", 7: "Revenue", 8: "EBIT margin", 9: "EBIT", 10: "Net interest", 11: "Pre-tax income",
              12: "Net income", 13: "Diluted shares (m)", 14: "EPS", 15: "NOPAT", 16: "D&A", 17: "Capex",
              18: "Change in working capital", 19: "Unlevered free cash flow (SBC counted as cost)", 21: "Discount factor",
              22: "PV of free cash flow"}
    for rr, lab in labels.items():
        m.cell(rr, 1, lab).font = BOLD if rr in (7, 14, 19) else NORM
    m.cell(4, 2, f"FY{h0['fy']}A").font = BOLD
    m["B7"], m["B13"] = f"={C['rev0']}", f"={C['sh0']}"
    m["B7"].font = m["B13"].font = GREEN
    m["B7"].number_format, m["B13"].number_format = MN, MN
    wacc = selb("wacc")
    ronic = f"MAX({C['ronic']},{wacc}+0.005)"
    for j in range(YEARS):
        col, prv, dcol = L(3 + j), L(2 + j), L(2 + j)
        m[f"{col}4"] = f"FY{years[j]}E"
        m[f"{col}4"].font = BOLD
        m[f"{col}6"] = "=" + sel("growth", dcol)
        m[f"{col}7"] = f"={prv}7*(1+{col}6)"
        m[f"{col}8"] = "=" + sel("margin", dcol)
        m[f"{col}9"] = f"={col}7*{col}8"
        m[f"{col}10"] = f"=IF({C['nc']}>0,{C['nc']}*{C['rf']}*0.8,{C['nc']}*({C['rf']}+0.02))"
        m[f"{col}11"] = f"={col}9+{col}10"
        m[f"{col}12"] = f"={col}11*(1-{C['tax']})"
        m[f"{col}13"] = f"={prv}13*(1+{C['shchg']})"
        m[f"{col}14"] = f"=IF({col}13>0,{col}12/{col}13,0)"
        m[f"{col}15"] = f"={col}9*(1-{C['tax']})"
        m[f"{col}16"] = f"={col}7*" + sel("da_pct", dcol)
        m[f"{col}17"] = f"={col}7*" + sel("capex_pct", dcol)
        m[f"{col}18"] = f"=({col}7-{prv}7)*{C['nwc']}"
        m[f"{col}19"] = f"={col}15+{col}16-{col}17-{col}18"
    last = L(2 + YEARS)
    for j in range(1, FADE + 1):
        col, prv = L(2 + YEARS + j), L(1 + YEARS + j)
        m[f"{col}4"] = f"FY{years[-1] + j}E*"
        m[f"{col}4"].font = BOLD
        m[f"{col}6"] = f"=${last}$6+({C['tg']}-${last}$6)*{j}/{FADE}"
        m[f"{col}7"] = f"={prv}7*(1+{col}6)"
        m[f"{col}15"] = f"={prv}15*(1+{col}6)"
        m[f"{col}19"] = f"={col}15*(1-{col}6/{ronic})"
    n = YEARS + FADE
    endc = L(2 + n)
    for i in range(n):
        col = L(3 + i)
        m[f"{col}21"] = f"=1/(1+{wacc})^{i + 1}"
        m[f"{col}22"] = f"={col}19*{col}21"
    for rr in range(6, 23):
        for col in range(2, 3 + n):
            c = m.cell(rr, col)
            if c.value is None:
                continue
            if c.font != GREEN:
                c.font = NORM
            c.number_format = PCT if rr in (6, 8) else (EPS if rr == 14 else ("0.000" if rr == 21 else MN))
    for col in range(1, 3 + n):
        m.cell(19, col).border = line
    m.cell(23, 1, f"* FY{years[-1] + 1}-{years[-1] + FADE}: growth fades linearly to perpetual growth, margin held; "
                  "free cash flow = NOPAT x (1 - growth / RONIC).").font = Font(name=f, italic=True, size=9)
    v = [("Sum of PV of free cash flow", f"=SUM(C22:{endc}22)", MN),
         ("Terminal value", f"={endc}15*(1+{C['tg']})*(1-{C['tg']}/{ronic})/({wacc}-{C['tg']})", MN),
         ("PV of terminal value", f"=B26*{endc}21", MN),
         ("Enterprise value", "=B25+B27", MN),
         ("Net cash", f"={C['nc']}", MN),
         ("Equity value", "=B28+B29", MN),
         ("DCF value per share today", f"=B30/{C['shnow']}/{C['fx']}", EPS),
         ("DCF value in 12 months", f"=B31*(1+{wacc})-{C['price']}*{C['dy']}", EPS),
         ("Forward EPS at target date", f"=({C['w']}*INDEX(C14:{last}14,{C['k']})+(1-{C['w']})*INDEX(C14:{last}14,MIN({C['k']}+1,{YEARS})))/{C['fx']}", EPS),
         ("Target P/E", "=" + selb("exit_pe"), X),
         ("P/E-based value", '=IF(B33>0,B34*B33,"n/a")', EPS),
         ("Price target (12 months)", f"=MAX(0,IF(ISNUMBER(B35),{C['dcfw']}*B32+(1-{C['dcfw']})*B35,B32))", EPS),
         ("Share price today", f"={C['price']}", EPS),
         ("Expected return incl. dividend", f"=B36/B37-1+{C['dy']}", PCT),
         ("Rating (BUY > 15%, SELL < -10%)", f'=IF(B38>{BUY},"BUY",IF(B38<{SELL},"SELL","HOLD"))', None),
         ("Terminal value share of EV", "=B27/B28", PCT)]
    m["A24"] = "Valuation"
    m["A24"].font = HEAD
    m["A24"].fill = m["B24"].fill = FILL
    for i, (lab, frm, fmt) in enumerate(v):
        rr = 25 + i
        m.cell(rr, 1, lab).font = BOLD if rr in (36, 39) else NORM
        c = m.cell(rr, 2, frm)
        c.font = GREEN if frm.startswith("=Drivers") else (BOLD if rr in (36, 39) else NORM)
        if fmt:
            c.number_format = fmt
    m["B36"].fill = KEY
    m["B36"].comment = Comment("50% DCF value in 12 months + 50% target P/E x forward EPS (DCF only if EPS is negative).", "BLUMBOERG")
    m.column_dimensions["A"].width = 44
    for col in range(2, 3 + n):
        m.column_dimensions[L(col)].width = 11
    m.freeze_panes = "B5"
    # ---------------------------------------------------------------- Zusammenfassung (Werte aus der App)
    s = wb.create_sheet("Summary", 0)
    s["A1"] = f"{t} - forecast model summary ({o.get('created', '')[:10]}, trigger: {o.get('trigger')})"
    s["A1"].font = Font(name=f, bold=True, size=12)
    s["A3"], s["B3"], s["C3"], s["D3"], s["E3"] = "Scenario", "Weight", "Price target", "DCF in 12m", "P/E value"
    for col in "ABCDE":
        s[f"{col}3"].font, s[f"{col}3"].fill = HEAD, FILL
    for i, sc in enumerate(SCENARIOS):
        res = o["scen"][sc]
        s.cell(4 + i, 1, sc.capitalize()).font = NORM
        for j, (val, fmt) in enumerate(((WEIGHTS[sc], PCT), (res["pt"], EPS), (res["dcf_12m"], EPS), (res.get("pe_val"), EPS))):
            c = s.cell(4 + i, 2 + j, val)
            c.font, c.number_format = NORM, fmt
    s["A8"], s["C8"] = "Probability-weighted price target", "=SUMPRODUCT(B4:B6,C4:C6)"
    s["A9"], s["C9"] = "Share price", a.get("price")
    s["A10"], s["C10"] = "Expected return incl. dividend", f"=C8/C9-1+{_dy(a)}"
    s["A11"], s["C11"] = "Rating", f'=IF(C10>{BUY},"BUY",IF(C10<{SELL},"SELL","HOLD"))'
    for rr, fmt in ((8, EPS), (9, EPS), (10, PCT)):
        s[f"C{rr}"].number_format = fmt
    for rr in range(8, 12):
        s[f"A{rr}"].font = s[f"C{rr}"].font = BOLD
    s["A13"] = ("Values in rows 4-6 were computed by BLUMBOERG; the Model sheet recomputes any one scenario with "
                "live formulas (choose it in Model!B2) and should match.")
    s["A13"].font = Font(name=f, italic=True, size=9)
    txt = o.get("text") or {}
    rr = 15
    for key, lab in (("base_case", "Base case"), ("bull_case", "Bull case"), ("bear_case", "Bear case"), ("key_driver", "Key driver")):
        if txt.get(key):
            s.cell(rr, 1, lab).font = BOLD
            s.cell(rr, 2, txt[key]).font = NORM
            rr += 1
    hist = history(t)
    if hist:
        rr += 1
        s.cell(rr, 1, "Revision history").font = HEAD
        s.cell(rr, 1).fill = FILL
        rr += 1
        for j, hd in enumerate(("Date", "Trigger", "Price", "Price target", "Rating")):
            s.cell(rr, 1 + j, hd).font = BOLD
        for x in hist[-20:]:
            rr += 1
            for j, (val, fmt) in enumerate(((x.get("date"), None), (x.get("trigger"), None), (x.get("price"), EPS),
                                            (x.get("pt"), EPS), (x.get("rating"), None))):
                c = s.cell(rr, 1 + j, val)
                c.font = NORM
                if fmt:
                    c.number_format = fmt
    s.column_dimensions["A"].width = 34
    for col in "BCDE":
        s.column_dimensions[col].width = 14
    bio = io.BytesIO()
    wb.save(path or bio)
    return None if path else bio.getvalue()


def _dy(a):
    dy = a.get("div_yield") or 0.0
    return dy / 100 if dy > 0.3 else dy


def _fwd_index(a):
    """Index (0-4) des ersten Geschaeftsjahres fuer das Forward-EPS zum Zieltermin und dessen Zeitgewicht."""
    last = a["hist"][-1]
    target = date.today() + timedelta(days=365)
    end0 = date.fromisoformat(last["end"])
    k = next((i for i in range(YEARS) if _shift(end0, i + 1) > target), YEARS - 1)
    w = min(max((_shift(end0, k + 1) - target).days / 365, 0), 1)
    return k, w
