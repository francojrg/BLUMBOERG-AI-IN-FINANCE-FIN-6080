"""
Deep Dive: alle Reports an einem Ort und Fragen zu genau einem Report (eigene Erweiterung, ersetzt die Seite "Ask").

- library(): Annual Reports und Earnings Reviews aus dem Archiv (je Firma und Titel die neueste Fassung), dazu Weekly
  Brief, News Digest, Portfolio Review (je die letzten Laeufe) und Investment-Committee-Protokolle.
- chunks(item): der Text des Reports in Abschnitten (aus den build_args der Agenten bzw. dem Protokoll) - genau das,
  was im PDF steht, ohne PDF-Parsing.
- ask(): dieselbe Antwortlogik wie der Chat (Suche, Sprachmodell, Faktencheck), aber die Quellen sind nur die
  Abschnitte dieses Reports.
"""
import glob
import json
import os
import re
import time
from pathlib import Path

AIF = Path(__file__).resolve().parents[1]
REPORTS = AIF / "reports"
KINDS = {"annual": "Annual report", "earnings": "Earnings review", "brief": "Weekly brief", "news": "News digest",
         "portfolio": "Portfolio review", "committee": "Committee",
         "letter": "Investor letter", "quarter": "Quarter record"}


def _load(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return None


def library():
    """Alle Reports, Portfolio-Reports zuerst, dann Firmen alphabetisch; je Gruppe die neuesten zuerst."""
    items = []
    try:
        from .company_data import load_index
        latest = {}
        for e in sorted(load_index(), key=lambda e: e["date"]):
            latest[(e["ticker"], e["kind"], e["title"])] = e
        for e in latest.values():
            pdf = AIF / e["pdf"] if e.get("pdf") else None
            items.append({"id": e["id"], "group": e["ticker"], "kind": e["kind"], "title": e["title"], "date": e["date"],
                          "pdf": str(pdf) if pdf and pdf.exists() else None, "entry": e,
                          "html": f"archive_{e['id']}.html",
                          "fc": f"{e['fc_matched']}/{e['fc_total']}" if e.get("fc_total") else None})
    except Exception:
        pass
    for kind, pat, title in (("brief", "brief_*/brief_*.pdf", "Weekly brief"),
                             ("news", "news_*/*_news_digest.pdf", "News digest"),
                             ("portfolio", "portfolio_app_*/*_portfolio_review.pdf", "Portfolio review")):   # nur aktives Portfolio
        for p in sorted(glob.glob(str(REPORTS / pat)), key=os.path.getmtime, reverse=True)[:4]:
            args = p[:-4] + "_build_args.json"
            fcj = _load(p[:-4] + "_factcheck.json") or {}
            items.append({"id": f"{kind}:{Path(p).parent.name}/{Path(p).stem}", "group": "Portfolio", "kind": kind,
                          "title": title, "date": (re.search(r"\d{4}-\d{2}-\d{2}", Path(p).stem) or [None])[0]
                          or time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(p))),
                          "input": kind != "brief",        # News digest und Portfolio review sind Vorarbeit des Briefs
                          "pdf": p, "args": args if os.path.exists(args) else None,
                          "fc": f"{fcj['matched']}/{fcj['total_claims']}" if fcj.get("total_claims") else None})
    for js in sorted(glob.glob(str(REPORTS / "quarter_records" / "*" / "*_*.json"))):   # Quarter Records (je Quartal eine Seite)
        rec = _load(js) or {}
        pdf = js[:-5] + ".pdf"
        if not rec.get("label") or not os.path.exists(pdf):
            continue                                # PDF fehlt: wird auf der Firmenseite gebaut, hier nur vorhandene
        fc = rec.get("fc") or {}
        t = str(rec.get("ticker") or Path(js).parent.name).upper()
        items.append({"id": f"quarter:{t}/{Path(js).stem}", "group": t, "kind": "quarter",
                      "title": f"Quarter record {rec['label']}", "date": rec.get("release_date") or rec.get("end") or "",
                      "pdf": pdf, "args": js,
                      "fc": f"{fc['matched']}/{fc['total']}" if fc.get("total") else None})
    for p in sorted(glob.glob(str(REPORTS / "committee" / "*_committee.md")), reverse=True):
        n = Path(p).stem.split("_")
        items.append({"id": f"committee:{Path(p).stem}", "group": n[0], "kind": "committee", "title": "Investment committee",
                      "date": n[1] if len(n) > 1 else "", "md": p})
    try:
        from .funds import library_items
        items += library_items()
    except Exception:
        pass
    items.sort(key=lambda x: x["date"], reverse=True)
    items.sort(key=lambda x: (x["group"] != "Portfolio", x["group"]))
    return items


def _args_chunks(a, head):
    from .chat import SKIP, _clean, _split
    out = []
    for k, v in (a or {}).items():
        if k in SKIP or k.endswith("_path") or not v:
            continue
        lab = f"{head} · {k.replace('_', ' ')}"
        if isinstance(v, str):
            for part in _split(_clean(v)):
                out.append((lab, part, None))
        elif isinstance(v, list):
            for x in v:
                if isinstance(x, dict):
                    t = str(x.get("ticker", "")).upper() or None
                    txt = _clean(" ".join(f"{kk}: {vv}" for kk, vv in x.items() if isinstance(vv, (str, int, float))))
                    if txt:
                        out.append((lab + (f" · {t}" if t else ""), txt, t))
                elif isinstance(x, str):
                    out.append((lab, _clean(x), None))
    return out


def chunks(item):
    """[(label, text, ticker)] - die Abschnitte des Reports."""
    head = f"{item['group']} {item['title']} ({item['date']})"
    if item.get("entry"):
        from .chat import _report_chunks
        return [c for c in _report_chunks(item["entry"]) if c[1]]
    if item.get("args"):
        return _args_chunks(_load(item["args"]), head)
    if item.get("md"):
        txt = Path(item["md"]).read_text(encoding="utf-8", errors="replace")
        out = []
        for part in re.split(r"\n(?=#{1,3} )", txt):
            title = part.strip().splitlines()[0].lstrip("# ").strip()[:80] if part.strip() else ""
            for i in range(0, len(part), 1400):
                out.append((f"{head} · {title}", part[i:i + 1400], item["group"]))
        return out
    return []


def ask(item, question, history=None, model=None, llm=None):
    """Frage zu genau diesem Report (Quellen = seine Abschnitte); Rueckgabe wie chat.answer."""
    from .chat import answer
    return answer(question, history=history, model=model, llm=llm, corpus=chunks(item),
                  scope=f"{item['group']} {item['title']} ({item['date']})")
