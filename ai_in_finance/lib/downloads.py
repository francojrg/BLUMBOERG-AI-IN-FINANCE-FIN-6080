"""
Downloads aller Agent-Ergebnisse je Firma (Firmenseite) plus ZIP mit allem.

Jeder Eintrag: {"group", "label", "fmt", "name", "mime", "get"} - "get" liefert die Bytes erst beim Abruf,
damit die Seite nicht bei jedem Neuladen alle Dateien liest. Quellen:
- Annual Report / Earnings Review: Archiv (PDF und Faktencheck-HTML)
- Investment Committee: reports/committee/<T>_<Datum>_committee.md und _transcript.md
- Quarter Records / Thesis Book: reports/thesis_books/<T>.json und reports/quarter_records/<T>/*.json -> Markdown
- Earnings Preview: research/previews/<T>_<Datum>.json -> Markdown
- Weekly Forecast: forecasts/<T>_*_forecast.md
- Bewertung (Reverse DCF, KI-Basisfall, Peers): research/valuation/<T>.json -> Excel
- KPI-Historie: aus den Earnings Reviews -> Excel
- Prognosemodell: research/model/<T>.json -> Excel mit Formeln
"""
import glob
import io
import json
import zipfile
from pathlib import Path

AIF = Path(__file__).resolve().parents[1]
MIME = {"pdf": "application/pdf", "html": "text/html", "md": "text/markdown", "json": "application/json",
        "csv": "text/csv", "zip": "application/zip",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}


def _item(group, label, fmt, name, get):
    return {"group": group, "label": label, "fmt": fmt.upper(), "name": name, "mime": MIME[fmt], "get": get}


def _read(p):
    return lambda: Path(p).read_bytes()


def _load(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return None


def _xlsx(sheets):
    """{Blattname: pandas.DataFrame} -> Excel-Bytes."""
    import pandas as pd
    bio = io.BytesIO()
    with pd.ExcelWriter(bio, engine="openpyxl") as xw:
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name[:31], index=False)
    return bio.getvalue()


# ------------------------------------------------------------------------------------ Umwandlungen
def thesis_md(t):
    from . import thesis_tracker as tt
    b = tt.load_book(t) or {}
    recs = tt.load_records(t)
    out = [f"# {t} - Thesis Book and Quarter Records", "",
           f"Thesis book from the FY{b.get('fyear', '')} annual report, created {str(b.get('created', ''))[:10]}.", ""]
    for th in b.get("theses") or []:
        out += [f"## {th.get('id', '')} {th.get('short') or ''}".strip(), "", th.get("thesis", ""), ""]
        if th.get("signpost"):
            out += [f"Signpost: {th['signpost']}", ""]
        for m in th.get("milestones") or []:
            out.append(f"- Milestone: {m.get('text') or m.get('kpi')}")
        out.append("")
    if recs:
        out += ["## Quarter records", ""]
        for r in recs:
            out += [f"### {r.get('label') or r.get('end')}", ""]
            for k, v in r.items():
                if k in ("label", "end", "ticker"):
                    continue
                if isinstance(v, (dict, list)):
                    v = json.dumps(v, ensure_ascii=False, indent=1)
                    out += [f"**{k}**", "", "```", v, "```", ""]
                else:
                    out.append(f"- **{k}**: {v}")
            out.append("")
    return "\n".join(out).encode("utf-8")


def preview_md(p):
    pv = _load(p) or {}
    out = [f"# {pv.get('ticker', '')} - Earnings Preview ({pv.get('earnings_date', '')})", "",
           f"Created {str(pv.get('created', ''))[:10]}", "", f"## {pv.get('headline') or ''}", "",
           pv.get("consensus_note") or "", "", "## What to watch", ""]
    for w in pv.get("watch") or []:
        out.append(f"- **{w.get('item', '')}** - {w.get('why', '')} (threshold: {w.get('threshold', '')})")
    out += ["", "## Scenarios", ""]
    for s in pv.get("scenarios") or []:
        out += [f"### {str(s.get('case', '')).capitalize()}", "", f"What would have to be reported: {s.get('what', '')}",
                f"Effect on the theses: {s.get('thesis_impact', '')}", f"Signal: {s.get('signal', '')}", ""]
    if pv.get("kpis"):
        out += ["Check first: " + ", ".join(map(str, pv["kpis"])), ""]
    return "\n".join(out).encode("utf-8")


def valuation_xlsx(t):
    import pandas as pd
    from . import valuation_data as vd
    d = vd.payload(t) or {}
    rd = d.get("rdcf") or {}
    case = d.get("case") or {}
    keys = [("Enterprise value (m)", rd.get("ev")), ("Revenue last FY (m)", rd.get("rev0")), ("FCF margin last FY", rd.get("m0")),
            ("Target FCF margin", rd.get("m_target")), ("WACC", rd.get("wacc")), ("Perpetual growth", rd.get("tg")),
            ("Implied 10-year revenue growth", rd.get("implied_g")), ("3-year historical revenue CAGR", rd.get("hist_cagr3")),
            ("AI base case: growth", case.get("growth")), ("AI base case: margin", case.get("margin")),
            ("AI base case: WACC", case.get("wacc")), ("AI base case: terminal growth", case.get("terminal")),
            ("AI base case: rationale", case.get("rationale"))]
    sheets = {"Reverse DCF": pd.DataFrame(keys, columns=["Item", "Value"])}
    irr = d.get("irr") or {}
    if irr:
        sheets["Implied return"] = pd.DataFrame([(k, v) for k, v in irr.items() if not isinstance(v, (dict, list))],
                                                columns=["Item", "Value"])
    q = d.get("quality") or {}
    if q:
        sheets["Quality"] = pd.DataFrame([(k, v) for k, v in q.items() if not isinstance(v, (dict, list))],
                                         columns=["Item", "Value"])
    if d.get("peers"):
        sheets["Peers"] = pd.DataFrame(d["peers"])
    cons = (d.get("consensus") or {}).get("years")
    if cons:
        sheets["Consensus"] = pd.DataFrame(cons)
    sheets["Source"] = pd.DataFrame([("As of", d.get("asof")), ("Source", "Yahoo Finance; reverse DCF and quality scores "
                                      "from finrobot/functional/outlook.py")], columns=["Item", "Value"])
    return _xlsx(sheets)


def kpi_xlsx(t):
    import pandas as pd
    from . import kpi_history as kh
    rows = []
    for k in kh.history(t, min_points=1):
        for lab, v in k["points"]:
            rows.append({"KPI": k["name"], "Unit": k["unit"], "Quarter": lab, "Value": v})
    return _xlsx({"KPI history": pd.DataFrame(rows)})


# --------------------------------------------------------------------------------------- Sammlung
def company_items(t):
    """Alle verfuegbaren Downloads einer Firma (neueste zuerst je Gruppe)."""
    t = t.upper()
    items = []
    try:
        from . import company_data as cd
        site = AIF / "reports" / "site"
        es = sorted([e for e in cd.load_index() if e["ticker"] == t], key=lambda e: e["date"], reverse=True)
        seen = set()
        for e in es:
            if e["title"] in seen:                           # aeltere Fassungen desselben Reports: nur in der Report-Liste
                continue
            seen.add(e["title"])
            grp = "Annual Report" if e["kind"] == "annual" else "Earnings Review"
            if e.get("pdf") and (AIF / e["pdf"]).exists():
                items.append(_item(grp, f"{e['title']} ({e['date']})", "pdf", f"{e['id']}.pdf", _read(AIF / e["pdf"])))
            html = site / f"archive_{e['id']}.html"
            if html.exists():
                items.append(_item(grp, f"{e['title']} with fact check ({e['date']})", "html",
                                   f"{e['id']}_fact_check.html", _read(html)))
    except Exception:
        pass
    for p in sorted(glob.glob(str(AIF / "reports" / "committee" / f"{t}_*_committee.md")), reverse=True):
        d = Path(p).name.split("_")[1]
        items.append(_item("Investment Committee", f"Vote and minutes ({d})", "md", Path(p).name, _read(p)))
        tr = Path(p.replace("_committee.md", "_transcript.md"))
        if tr.exists():
            items.append(_item("Investment Committee", f"Full debate transcript ({d})", "md", tr.name, _read(tr)))
    if (AIF / "reports" / "thesis_books" / f"{t}.json").exists():
        items.append(_item("Quarter Records", "Thesis book and quarter records", "md", f"{t}_thesis_book.md",
                           lambda: thesis_md(t)))
    try:                                                   # je Quartal eine Seite als PDF (lib/quarter_pdf.py)
        from . import quarter_pdf as qp
        for x in reversed(qp.ensure(t)):
            if x.get("pdf"):
                items.append(_item("Quarter Records", f"Quarter record {x['label']}", "pdf", Path(x["pdf"]).name,
                                   _read(x["pdf"])))
    except Exception:
        pass
    try:
        from . import earnings_preview as ep
        for p in sorted(glob.glob(str(ep.DIR / f"{t}_*.json")), reverse=True)[:2]:
            items.append(_item("Earnings Preview", f"Preview {Path(p).stem.split('_', 1)[1]}", "md",
                               Path(p).stem + "_preview.md", lambda p=p: preview_md(p)))
    except Exception:
        pass
    for p in sorted(glob.glob(str(AIF / "forecasts" / f"{t}_*_forecast.md")), reverse=True)[:3]:
        items.append(_item("Weekly Forecast", f"Forecast {Path(p).name.split('_')[1]}", "md", Path(p).name, _read(p)))
    if (AIF / "research" / "valuation" / f"{t}.json").exists():
        items.append(_item("Valuation", "Reverse DCF, AI base case, quality, peers", "xlsx", f"{t}_valuation.xlsx",
                           lambda: valuation_xlsx(t)))
    try:
        from . import kpi_history as kh
        if kh.history(t, min_points=1):
            items.append(_item("KPI history", "Company KPIs by quarter", "xlsx", f"{t}_kpi_history.xlsx", lambda: kpi_xlsx(t)))
    except Exception:
        pass
    if (AIF / "research" / "model" / f"{t}.json").exists():
        from . import forward_model as fm
        items.append(_item("Forecast model", "5-year model with formulas and scenarios", "xlsx", f"{t}_forecast_model.xlsx",
                           lambda: fm.export_xlsx(t)))
    return items


def zip_bytes(items, folder):
    """Alle Eintraege in ein ZIP (Unterordner je Gruppe); fehlerhafte werden uebersprungen und notiert."""
    bio = io.BytesIO()
    errors = []
    with zipfile.ZipFile(bio, "w", zipfile.ZIP_DEFLATED) as z:
        for it in items:
            try:
                z.writestr(f"{folder}/{it['group']}/{it['name']}", it["get"]())
            except Exception as ex:
                errors.append(f"{it['name']}: {ex}")
        if errors:
            z.writestr(f"{folder}/_skipped.txt", "\n".join(errors))
    return bio.getvalue()


def df_xlsx(df, sheet="Data"):
    return _xlsx({sheet: df})
