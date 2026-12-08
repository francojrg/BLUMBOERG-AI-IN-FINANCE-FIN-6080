"""
Quarter Record als einseitiges PDF (eigene Erweiterung).

Der Thesis Tracker legt je Quartal einen Quarter Record als JSON ab (lib/thesis_tracker.py). Dieses Modul setzt
daraus ohne Modellaufruf eine Seite: Schlagzeile, Zusammenfassung, Kennzahlen gegen das Vorjahresquartal, Status und
Beleg je These mit Meilensteinen, Guidance, Aussagen des Managements, neue Risiken, Quellen und Faktencheck.
Ablage neben dem Record: reports/quarter_records/<T>/<T>_Q3_FY2026.pdf

    from lib import quarter_pdf
    quarter_pdf.ensure("MA")            # fehlende oder veraltete PDFs bauen, Rueckgabe: Liste der Eintraege
    quarter_pdf.build_file(path_json)   # ein Record
"""
import html
import json
import os
import re
from datetime import date
from pathlib import Path

AIF = Path(__file__).resolve().parents[1]
QREC = AIF / "reports" / "quarter_records"
NAMES = QREC / "_names.json"
SCALES = (1.0, 0.94, 0.88, 0.82, 0.76)    # Schrift so lange verkleinern, bis alles auf eine Seite passt

ROWS = [("Revenue", "up"), ("Revenue growth y/y", "up"), ("Gross margin", "up"), ("Operating margin", "up"),
        ("Net margin", "up"), ("Free cash flow margin", "up"), ("Diluted EPS", "up"), ("Net cash (debt)", "up"),
        ("Share count", "down")]


def _load(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return None


def _norm(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


def _day(s):
    try:
        d = date.fromisoformat(str(s)[:10])
        return f"{d.day} {d.strftime('%b %Y')}"
    except Exception:
        return str(s or "n/a")


def _name(t, rec):
    """Firmenname: aus dem Record, sonst aus reports/quarter_records/_names.json, sonst von Yahoo (wird dort
    abgelegt), sonst aus den Daten der Firmenseite."""
    if rec.get("name"):
        return rec["name"]
    cache = _load(NAMES) or {}
    if cache.get(t):
        return cache[t]
    n = t
    try:
        from finrobot.functional.reportlab import _company_name
        n = _company_name(t) or t
    except Exception:
        pass
    if n != t:
        try:
            cache[t] = n
            json.dump(cache, open(NAMES, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception:
            pass
        return n
    try:
        from .company_data import companies
        return next((c["name"] for c in companies() if c["t"] == t and c.get("name")), t)
    except Exception:
        return t


# --------------------------------------------------------------- Thesen, gegen die der Record geschrieben wurde
def thesis_set(t, rec):
    """({id: {"thesis", "short", "milestones"}}, Hinweis). Ein Record nennt nur die Nummern (T1 ...). Gilt das
    Thesis Book schon seit vor dem Record, sind es dessen Thesen. Ist das Book juenger (neuer Annual Report),
    gehoeren die Nummern zum Annual Report, der beim Schreiben des Records galt (aus dem Archiv)."""
    if rec.get("thesis_texts"):                            # neue Records speichern die Thesen selbst
        return ({x["id"]: {"thesis": x.get("thesis") or "", "short": x.get("short") or "",
                           "milestones": x.get("milestones") or []} for x in rec["thesis_texts"]}, "")
    from . import thesis_tracker as tt
    book = tt.load_book(t) or {}
    if book.get("theses") and str(rec.get("created") or "9") >= str(book.get("created") or "") \
            and str(rec.get("book_fy")) in ("None", str(book.get("fyear"))):
        return ({x["id"]: {"thesis": x.get("thesis") or "", "short": x.get("short") or "",
                           "milestones": x.get("milestones") or []} for x in book["theses"]}, "")
    try:
        from .company_data import load_index
        day = str(rec.get("created") or "")[:10]
        old = sorted([e for e in load_index() if e.get("ticker") == t and e.get("kind") == "annual"
                      and str(e.get("date")) <= day], key=lambda e: e["date"])
        if old and old[-1].get("theses"):
            ths = {f"T{i + 1}": {"thesis": x.get("thesis") or "", "short": "", "milestones": []}
                   for i, x in enumerate(old[-1]["theses"])}
            return ths, (f"Judged against the theses of the annual report of {_day(old[-1]['date'])}. "
                         "The annual report has been rebuilt since; the current theses differ.")
    except Exception:
        pass
    return {}, "Judged against an earlier set of theses; the annual report has been rebuilt since."


def is_stale(t, rec):
    """True, wenn der Record aelter ist als das aktuelle Thesis Book (dessen Thesen-Nummern meinen dann andere Thesen)."""
    from . import thesis_tracker as tt
    book = tt.load_book(t) or {}
    if not book.get("theses"):
        return False
    return str(rec.get("created") or "9") < str(book.get("created") or "") or \
        str(rec.get("book_fy")) not in ("None", str(book.get("fyear")))


# --------------------------------------------------------------- Zahlen
def _fmt(v, unit):
    if v is None:
        return "-"
    if unit == "pct":
        return f"{v * 100:.1f}%"
    if unit == "mn":
        return f"{v:,.0f}" if abs(v) >= 100 else f"{v:,.1f}"
    if unit == "usd":
        return f"{v:,.2f}"
    if unit == "x":
        return f"{v:.2f}x"
    if unit == "days":
        return f"{v:.0f}"
    return f"{v:,.1f}"


def _change(v, p, unit):
    """(Text, Richtung) der Veraenderung zum Vorjahresquartal: Prozentpunkte bei Quoten, sonst Prozent."""
    if v is None or p is None:
        return "-", 0
    if unit == "pct":
        d = (v - p) * 100
        return f"{d:+.1f} pp", (d > 0.05) - (d < -0.05)
    if p == 0:
        return "-", 0
    d = (v / abs(p) - 1) * 100 if p > 0 else None
    if d is None:
        return "-", 0
    return f"{d:+.1f}%", (d > 0.05) - (d < -0.05)


def _marker(rec):
    """Kennzeichnet die im Faktencheck nicht gefundenen Zahlen je Abschnitt mit einem roten Stern (in Textfolge)."""
    from finrobot.functional.reportlab import UNVERIFIED_MARK
    queue = {}
    for u in (rec.get("fc") or {}).get("unmatched") or []:
        queue.setdefault(str(u.get("section") or ""), []).append(str(u.get("text") or ""))
    used = [0]

    def mark(section, raw):
        raw = str(raw or "")
        q = queue.get(section) or []
        spots, pos = [], 0
        while q:
            tok = q[0]
            hit = None
            for m in re.finditer(re.escape(tok), raw[pos:]) if tok else []:
                j, e = pos + m.start(), pos + m.end()
                if (j and raw[j - 1].isdigit()) or raw[e:e + 1].isdigit():
                    continue
                if j > 1 and raw[j - 1] in ".," and raw[j - 2].isdigit():
                    continue
                hit = (j, e)
                break
            if not hit:
                break
            spots.append(hit)
            pos = hit[1]
            q.pop(0)
        out, last = [], 0
        for j, e in spots:
            out += [html.escape(raw[last:e], quote=False), UNVERIFIED_MARK]
            last = e
        out.append(html.escape(raw[last:], quote=False))
        used[0] += len(spots)
        return "".join(out)

    return mark, used


# --------------------------------------------------------------- PDF
def _flowables(t, rec, s, usable):
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import HRFlowable, Paragraph, Spacer, Table, TableStyle
    from finrobot.functional.reportlab import REPORT_BRAND, REPORT_COLOR, UNVERIFIED_NOTE, _heading_font, _tint
    from . import thesis_tracker as tt

    NAVY, GREY = colors.HexColor(REPORT_COLOR), colors.HexColor("#5A6472")
    GREEN, RED, AMBER = "#2D8A4E", "#B42318", "#B7791F"
    SC = {"intact": REPORT_COLOR, "strengthened": GREEN, "weakened": AMBER, "broken": RED}
    ss = getSampleStyleSheet()
    hf = _heading_font()
    body = ParagraphStyle("QB", parent=ss["Normal"], fontName="Helvetica", fontSize=9.2 * s, leading=12.4 * s, spaceAfter=3 * s)
    small = ParagraphStyle("QS", parent=body, fontSize=6.9 * s, leading=8.6 * s, textColor=GREY, spaceAfter=0)
    cell = ParagraphStyle("QC", parent=body, fontSize=7.9 * s, leading=9.9 * s, spaceAfter=0)
    cell_r = ParagraphStyle("QCR", parent=cell, alignment=2)
    cell_w = ParagraphStyle("QCW", parent=cell, textColor=colors.white, fontName="Helvetica-Bold")
    cell_wr = ParagraphStyle("QCWR", parent=cell_w, alignment=2)
    h1 = ParagraphStyle("QH1", parent=body, fontName=hf, fontSize=18 * s, leading=21.5 * s, textColor=NAVY)
    h2 = ParagraphStyle("QH2", parent=body, fontName=hf, fontSize=11.2 * s, leading=13.6 * s, textColor=NAVY,
                        spaceBefore=5 * s, spaceAfter=1)
    head = ParagraphStyle("QHd", parent=body, fontName="Helvetica-Bold", fontSize=10.8 * s, leading=13.6 * s)
    bullet = ParagraphStyle("QBu", parent=cell, leftIndent=8 * s, bulletIndent=0, spaceAfter=2 * s)
    line = TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("LINEBELOW", (0, -1), (-1, -1), 0.8, NAVY),
                       ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(_tint(REPORT_COLOR, 0.96))]),
                       ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2.2 * s),
                       ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2 * s)])
    mark, used = _marker(rec)
    esc = lambda x: html.escape(str(x or ""), quote=False)  # noqa: E731

    def heading(txt):
        return [Paragraph(txt, h2), HRFlowable(width="100%", thickness=1.0, color=NAVY, spaceBefore=1, spaceAfter=3 * s)]

    src = rec.get("sources") or {}
    refs = []
    if src.get("release"):
        refs.append(f"earnings release filed {_day(src.get('release_filed') or rec.get('release_date'))} [1]")
    if src.get("tenq"):
        refs.append("Form 10-Q [2]")
    out = [Paragraph(f"{esc(_name(t, rec))} <font size={11 * s:.1f} color='#5A6472'>({t})</font>", h1), Spacer(1, 2 * s),
           Paragraph(mark("Headline", rec.get("headline")), head),
           Paragraph(f"{esc(rec.get('label'))}, quarter ended {_day(rec.get('end'))} | " + (", ".join(refs) or "sources n/a")
                     + f" | written {_day(rec.get('created'))} | Generated by {REPORT_BRAND}", small), Spacer(1, 6 * s)]

    # Zusammenfassung links, Kennzahlen rechts
    left_w, right_w = usable * 0.53, usable * 0.44
    met = rec.get("metrics") or {}
    rows = [[Paragraph("Key figures", cell_w), Paragraph("Quarter", cell_wr), Paragraph("Year ago", cell_wr),
             Paragraph("Change", cell_wr)]]
    have = set()
    for nm, good in ROWS:
        x = met.get(nm) or {}
        if x.get("value") is None:
            continue
        have.add(_norm(nm))
        u = x.get("unit")
        txt, d = _change(x.get("value"), x.get("year_ago"), u)
        col = "#5A6472" if d == 0 or nm == "Net cash (debt)" else (GREEN if (d > 0) == (good == "up") else RED)
        lab = nm + (" (mn)" if u == "mn" else "")
        rows.append([Paragraph(esc(lab), cell), Paragraph(_fmt(x.get("value"), u), cell_r),
                     Paragraph(_fmt(x.get("year_ago"), u), cell_r),
                     Paragraph(f"<font color='{col}'>{txt}</font>", cell_r)])
    for k in rec.get("kpis") or []:                        # firmenspezifische KPIs des Thesis Books
        if _norm(k.get("name")) in have or k.get("value") is None:
            continue
        u = str(k.get("unit") or "")
        f = (lambda v: "-" if v is None else (f"{v:,.1f}%" if u == "%" else f"{v:,.1f}" + (f" {u}" if u else "")))  # noqa: E731
        v, p = k.get("value"), k.get("prior")
        if p is None:
            txt, d = "-", 0
        elif u == "%":
            txt, d = f"{v - p:+.1f} pp", (v > p) - (v < p)
        else:
            txt, d = (f"{(v / abs(p) - 1) * 100:+.1f}%", (v > p) - (v < p)) if p else ("-", 0)
        col = "#5A6472" if d == 0 else (GREEN if (d > 0) == (k.get("good_direction", "up") == "up") else RED)
        star = "" if k.get("verified") in (None, "yes") else " <font color='#B03A2E'><b>*</b></font>"
        rows.append([Paragraph(esc(k.get("name")), cell), Paragraph(f(v) + star, cell_r), Paragraph(f(p), cell_r),
                     Paragraph(f"<font color='{col}'>{txt}</font>", cell_r)])
    inner = right_w
    kt = Table(rows, colWidths=[inner * 0.41, inner * 0.19, inner * 0.21, inner * 0.19], hAlign="LEFT")
    kt.setStyle(line)
    left = heading("Summary") + [Paragraph(mark("Summary", rec.get("summary")), body)]
    if rec.get("guidance"):
        left += [Paragraph(f"<b>Guidance.</b> {mark('Guidance', rec.get('guidance'))}", body)]
    right = [Spacer(1, 6 * s), kt, Spacer(1, 2),
             Paragraph("Source: quarterly statements (Yahoo Finance, SEC XBRL); company KPIs from the release. "
                       "Change in percentage points for ratios.", small)]
    top = Table([[left, right]], colWidths=[left_w, usable - left_w], hAlign="LEFT")
    top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (0, 0), 0),
                             ("RIGHTPADDING", (0, 0), (0, 0), usable * 0.03), ("LEFTPADDING", (1, 0), (1, 0), 0),
                             ("RIGHTPADDING", (1, 0), (1, 0), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    out.append(top)

    # Thesen
    ths, note = thesis_set(t, rec)
    out += heading("Thesis check")
    if note:
        out.append(Paragraph(esc(note), small))
        out.append(Spacer(1, 2 * s))
    trow = [[Paragraph("Thesis and milestones", cell_w), Paragraph("Status", cell_w), Paragraph("Evidence this quarter", cell_w)]]
    for y in rec.get("theses") or []:
        th = ths.get(y.get("id")) or {}
        txt = f"<b>{esc(y.get('id'))}</b> {esc(th.get('thesis') or '')}"
        for m in th.get("milestones") or []:
            try:
                v, u = tt._value(rec, m)
            except Exception:
                v, u = None, ""
            if v is None:
                res = "<font color='#5A6472'>not reported</font>"
            else:
                ok = v >= m["threshold"] if m.get("op") == ">=" else v <= m["threshold"]
                res = (f"<font color='{GREEN if ok else RED}'>{v:,.1f}{'%' if u == '%' else ' ' + u if u else ''} "
                       f"{'met' if ok else 'missed'}</font>")
            txt += f"<br/><font size={6.9 * s:.1f} color='#5A6472'>Milestone: {esc(m.get('text'))} |</font> <font size={6.9 * s:.1f}>{res}</font>"
        stt = str(y.get("status") or "-").lower()
        trow.append([Paragraph(txt, cell), Paragraph(f"<font color='{SC.get(stt, '#5A6472')}'><b>{esc(stt.capitalize())}</b></font>", cell),
                     Paragraph(mark("Theses", y.get("evidence")), cell)])
    if len(trow) == 1:
        trow.append([Paragraph("No thesis status in this record.", cell), "", ""])
    tb = Table(trow, colWidths=[usable * 0.32, usable * 0.14, usable * 0.54], hAlign="LEFT")
    tb.setStyle(line)
    out.append(tb)

    # Management und Risiken
    nar, risks = rec.get("narrative") or [], rec.get("risks") or []
    if nar or risks:
        out.append(Spacer(1, 3 * s))
        lcol = heading("Management's points") + [Paragraph(mark("Management", x), bullet, bulletText="•") for x in nar] if nar else []
        rcol = heading("New risks") + [Paragraph(mark("Risks", x), bullet, bulletText="•") for x in risks] if risks else []
        if lcol and rcol:
            two = Table([[lcol, rcol]], colWidths=[usable * 0.5, usable * 0.5], hAlign="LEFT")
            two.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (0, 0), 0),
                                     ("RIGHTPADDING", (0, 0), (0, 0), usable * 0.025), ("LEFTPADDING", (1, 0), (1, 0), usable * 0.005),
                                     ("RIGHTPADDING", (1, 0), (1, 0), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                                     ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
            out.append(two)
        else:
            out += lcol or rcol

    # Quellen und Faktencheck
    out.append(Spacer(1, 5 * s))
    out.append(HRFlowable(width="100%", thickness=0.5, color=GREY, spaceBefore=0, spaceAfter=3 * s))
    fc = rec.get("fc") or {}
    parts = []
    if fc.get("total"):
        n_un = (fc.get("total") or 0) - (fc.get("matched") or 0)
        parts.append(f"<b>Fact check:</b> {fc.get('matched')} of {fc.get('total')} figures in the text found in the release, "
                     "the 10-Q or the statements.")
        if n_un > 0:
            parts.append(UNVERIFIED_NOTE + (f" Marked here: {used[0]} of {n_un}." if used[0] < n_un else ""))
    lk = []
    if src.get("release"):
        lk.append(f"[1] <link href=\"{esc(src['release'])}\" color=\"#7A5F2C\"><u>Earnings release (SEC EDGAR)</u></link>")
    if src.get("tenq"):
        lk.append(f"[2] <link href=\"{esc(src['tenq'])}\" color=\"#7A5F2C\"><u>Form 10-Q (SEC EDGAR)</u></link>")
    if lk:
        parts.append("<b>Sources:</b> " + " | ".join(lk))
    parts.append(f"Written by the thesis tracker from this quarter's own filings (model {esc(str(rec.get('model') or 'n/a').split('/')[-1])}); "
                 "this page was set from the stored record without a further model call.")
    out.append(Paragraph(" ".join(parts), small))
    return out


def build(t, rec, pdf_path):
    """Setzt einen Quarter Record als PDF. Rueckgabe: Seitenzahl (1, wenn es auf eine Seite passt)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate
    from finrobot.functional.reportlab import REPORT_BRAND, REPORT_COLOR, REPORT_GOLD, report_band

    t = t.upper()
    page_w, page_h = A4
    m = 1.5 * cm
    usable = page_w - 2 * m
    NAVY = colors.HexColor(REPORT_COLOR)
    gen = f"Generated {date.today().strftime('%d %b %Y')}"

    def _page(canv, d):
        canv.saveState()
        bx = report_band(canv, page_w, page_h, m)
        canv.setFillColor(colors.HexColor(REPORT_GOLD))
        canv.setFont("Helvetica-Bold", 9)
        canv.drawString(bx, page_h - 0.72 * cm, f"QUARTER RECORD  |  {str(rec.get('label') or '').upper()}")
        canv.setFont("Helvetica", 9)
        canv.drawRightString(page_w - m, page_h - 0.72 * cm, gen)
        canv.setFillColor(colors.HexColor("#5A6472"))
        canv.setFont("Helvetica", 7)
        canv.drawString(m, 0.8 * cm, f"Generated by {REPORT_BRAND} - for academic purposes only, not investment advice")
        canv.drawRightString(page_w - m, 0.8 * cm, f"Page {d.page}")
        canv.setFillColor(NAVY)
        canv.restoreState()

    pages = 0
    tmp = str(pdf_path) + ".tmp"
    for s in SCALES:
        doc = SimpleDocTemplate(tmp, pagesize=A4, leftMargin=m - 6, rightMargin=m - 6, topMargin=1.75 * cm, bottomMargin=1.25 * cm,
                                title=f"{t} {rec.get('label')} quarter record", author=REPORT_BRAND)
        doc.build(_flowables(t, rec, s, usable), onFirstPage=_page, onLaterPages=_page)
        pages = doc.page
        if pages <= 1:
            break
    os.replace(tmp, pdf_path)
    return pages


def pdf_path(json_path):
    return Path(str(json_path)[:-5] + ".pdf")


def build_file(json_path):
    rec = _load(json_path)
    if not rec or not rec.get("label"):
        return None
    out = pdf_path(json_path)
    build(rec.get("ticker") or Path(json_path).parent.name, rec, out)
    return out


def _fresh(js, pdf, t):
    """PDF ist aktuell, wenn es juenger ist als der Record, als dieses Modul (Layout) und als das Thesis Book."""
    if not pdf.exists():
        return False
    from . import thesis_tracker as tt
    deps = [js, Path(__file__)] + ([tt.book_path(t)] if Path(tt.book_path(t)).exists() else [])
    return all(os.path.getmtime(pdf) >= os.path.getmtime(d) for d in deps)


def ensure(t):
    """Baut fehlende oder veraltete PDFs einer Firma. Rueckgabe: [{label, end, pdf, stale}] nach Quartal sortiert."""
    t = t.upper()
    out = []
    for js in sorted((QREC / t).glob(f"{t}_*.json")):
        rec = _load(js)
        if not rec or not rec.get("end"):
            continue
        pdf = pdf_path(js)
        if not _fresh(js, pdf, t):
            try:
                build_file(js)
            except Exception as e:                         # z. B. Datei gerade geoeffnet: vorhandenes PDF weiter anbieten
                if not pdf.exists():
                    out.append({"label": rec.get("label"), "end": rec["end"], "pdf": None, "error": str(e)[:200]})
                    continue
        fc = rec.get("fc") or {}
        out.append({"label": rec.get("label"), "end": rec["end"], "pdf": str(pdf), "stale": is_stale(t, rec),
                    "release": rec.get("release_date"), "fc_matched": fc.get("matched"), "fc_total": fc.get("total"),
                    "headline": rec.get("headline")})
    return sorted(out, key=lambda x: x["end"])
