"""
Baut das Demo-Datenpaket ai_in_finance/demo_data/ aus dem aktuellen Stand der App (eigene Erweiterung).

    python ai_in_finance/scripts/build_demo_data.py
    python ai_in_finance/scripts/build_demo_data.py --allow Microsoft,GOOG     (nach eigener Pruefung der Treffer)

Bedingung: In der App ist das DEMO-Depot (Valley Forge) aktiv – sonst wuerden Daten eines eigenen Depots ins Paket
geraten; das Skript bricht dann ab. Ins Paket kommt nur, was zum DEMO-Depot gehoert und nicht ohnehin in Git liegt:
- research/: Dashboard, Snapshot, Dividenden, Termine, Kurse, Briefs, Lesetipps, Bewertung, Prognosemodell und
  Analystendaten der DEMO-Titel, 13F-Daten der Fonds. Nicht: eigene Portfolios, Watchlist, Kosten, Protokolle,
  Einstellungen, Fondsbriefe.
- news/: Signale, Stories und der News-Speicher, gefiltert auf die DEMO-Titel.
- reports/: der juengste Weekly Brief und News-Digest, der Portfolio Review (ohne Gespraechsprotokolle der Agenten);
  fuer die DEMO-Titel Thesis Books, Quarter Records, Committee und die Dateien der Berichtsordner, die Git nicht
  fuehrt (Grafiken).
Schutz: Aeltere Briefs und Digests koennen aus der Zeit vor der Portfolio-Trennung stammen und Titel eines eigenen Depots
nennen. Deshalb kommt nur der juengste Stand ins Paket, und am Ende prueft das Skript alle depotbezogenen Dateien auf
Titel, die die App kennt, die aber nie im DEMO-Depot waren. Bei einem Treffer bricht es ab und loescht das Paket.
Ein Treffer kann harmlos sein (ein Wettbewerber im Text zu einem DEMO-Titel): dann die Stelle ansehen und das Skript
mit --allow <Begriff,...> erneut starten. Nicht geprueft werden Firmennachrichten zu DEMO-Titeln (Stories, Signale; nach
Titel gefiltert) und die Bestandteile des Vergleichsindex.
lib/demo_seed.py spielt das Paket bei einer frischen Installation ein.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

AIF = Path(__file__).resolve().parents[1]
PACK = AIF / "demo_data"


def tick(name):
    m = re.match(r"(?:archive_)?([A-Z0-9.]+?)(?:_|\.json|$)", name)
    return m.group(1) if m else None


ALLOW = {"MSCI", "BTC", "ETH", "BITCOIN", "ETHER", "ETHEREUM"}        # Benchmark und Marktleiste, kein Depotbezug
DATED = re.compile(r"(?:brief|news)_(\d{4}-\d{2}-\d{2})")


def base(t):
    return re.split(r"[.\-]", str(t).upper())[0]


def universe(T):
    """Alle Titel, die je im DEMO-Depot waren (aus der Musterdatei der Transaktionen)."""
    import csv
    u = set(T)
    try:
        f = AIF / "portfolios" / "sample_transactions_vfc_filed.csv"
        for row in csv.DictReader(open(f, encoding="utf-8-sig"), delimiter=";" if ";" in open(f, encoding="utf-8-sig").readline() else ","):
            u.add(str(row.get("ticker") or "").upper())
    except Exception as e:
        print("Hinweis: Musterdatei nicht gelesen:", e)
    return u - {""}


def foreign(U):
    """Titel und Firmennamen, die die App kennt (News-Speicher, Berichtsordner), die aber nie im DEMO-Depot waren."""
    tick_, names = set(), set()
    try:
        for ln in open(AIF / "news" / "news_store.jsonl", encoding="utf-8"):
            try:
                x = json.loads(ln)
            except Exception:
                continue
            t = str(x.get("ticker") or "").upper()
            if t and t not in U and base(t) not in U:
                tick_.add(base(t))
                if len(str(x.get("name") or "")) >= 5:
                    names.add(str(x["name"]).strip())
    except Exception:
        pass
    for e in os.listdir(AIF / "reports"):
        t = tick(e)
        if (AIF / "reports" / e).is_dir() and t and re.fullmatch(r"[A-Z0-9]{1,6}", t) and re.search(r"_20\d\d_|_earnings_", e) and t not in U:
            tick_.add(t)
    tick_ = {t for t in tick_ if len(t) >= 3 and t not in ALLOW}
    names = {n for n in names if n.upper() not in ALLOW}
    return tick_, names


def main():
    try:
        active = json.load(open(AIF / "research" / "portfolios" / "index.json", encoding="utf-8")).get("active")
    except Exception:
        active = None
    if active != "demo":
        sys.exit(f"Abbruch: aktives Portfolio ist '{active}', nicht das DEMO-Depot. In der App auf DEMO wechseln und erneut starten.")
    dash = json.load(open(AIF / "research" / "portfolio_dashboard.json", encoding="utf-8"))
    T = {str(p.get("ticker") or "").upper() for p in dash.get("positions") or []} - {""}
    if not T:
        sys.exit("Abbruch: keine Positionen im Dashboard.")
    U = universe(T)
    F_T, F_N = foreign(U)
    allow = set()
    if "--allow" in sys.argv:
        allow = {x.strip().upper() for x in sys.argv[sys.argv.index("--allow") + 1].split(",") if x.strip()}
    F_T, F_N = {t for t in F_T if t.upper() not in allow}, {n for n in F_N if n.upper() not in allow}
    pat = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(sorted(map(re.escape, F_T | F_N), key=len, reverse=True)) + r")(?![A-Za-z0-9])") \
        if (F_T | F_N) else None
    hit = lambda text: sorted(set(pat.findall(text))) if pat else []
    try:
        out = subprocess.run(["git", "ls-files", "."], cwd=AIF, capture_output=True, text=True).stdout
        tracked = {x for x in out.splitlines() if not x.startswith("demo_data/")}
    except Exception:
        tracked = set()
    sel = []

    def add(rel):
        rel = str(rel).replace("\\", "/")
        if (AIF / rel).is_file() and rel not in tracked:
            sel.append(rel)

    def walk(rel, ok=lambda r: True):
        base = AIF / rel
        if not base.is_dir():
            return
        for p in sorted(base.rglob("*")):
            r = p.relative_to(base).as_posix()
            if p.is_file() and "__pycache__" not in r and ok(r):
                add(f"{rel}/{r}")

    for f in ("portfolio_dashboard.json", "portfolio_snapshot.json", "dividends.json", "etf_lookthrough.json", "events.json",
              "insights_items.json", "insights_sources.json", "market_strip.json", "quotes.json", "reads.json"):
        add(f"research/{f}")
    briefs = sorted((AIF / "research" / "briefs").glob("brief_*.json"))
    if briefs:                                                    # nur der juengste Brief
        add(f"research/briefs/{briefs[-1].name}")
    for d in ("valuation", "model", "consensus", "scorecard"):
        walk(f"research/{d}", lambda r: tick(r) in T)
    walk("research/funds/13f")
    add("research/funds/sec_tickers.json")
    add("research/funds/cusip_map.json")
    for e in sorted(os.listdir(AIF / "reports")):
        if e in ("thesis_logs", "thesis_books", "quarter_records", "committee"):
            walk(f"reports/{e}", lambda r: tick(r.split("/")[0]) in T)
        elif e.startswith("portfolio_app_"):
            walk(f"reports/{e}", lambda r: not r.endswith("_transcript.md"))
        elif (AIF / "reports" / e).is_dir() and tick(e) in T and "_eval" not in e:
            walk(f"reports/{e}")

    for kind in ("brief", "news"):                                # Brief und Digest: nur der juengste Stand, ohne Protokolle
        files = [p for d in (AIF / "reports").glob(f"{kind}_*") if d.is_dir() for p in d.iterdir()
                 if p.is_file() and DATED.search(p.name) and not p.name.endswith("_transcript.md")]
        if files:
            last = max(DATED.search(p.name).group(1) for p in files)
            for p in files:
                if DATED.search(p.name).group(1) == last:
                    add(p.relative_to(AIF).as_posix())

    shutil.rmtree(PACK, ignore_errors=True)
    size = 0
    for rel in sel:
        dst = PACK / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(AIF / rel, dst)
        size += dst.stat().st_size
    n_news = 0
    for f in ("news_store.jsonl", "analyst_actions.jsonl"):          # nur Zeilen zu DEMO-Titeln
        src = AIF / "news" / f
        if not src.exists():
            continue
        keep = []
        for ln in open(src, encoding="utf-8"):
            try:
                if str(json.loads(ln).get("ticker") or "").upper() in T:
                    keep.append(ln if ln.endswith("\n") else ln + "\n")
            except Exception:
                pass
        (PACK / "news").mkdir(parents=True, exist_ok=True)
        open(PACK / "news" / f, "w", encoding="utf-8", newline="").writelines(keep)
        size += (PACK / "news" / f).stat().st_size
        n_news += len(keep)
    # Signale und Stories: nur DEMO-Titel; Themen nur, wenn sie ausschliesslich DEMO-Titel betreffen
    try:
        sg = json.load(open(AIF / "news" / "signals_latest.json", encoding="utf-8"))
        for k in ("signals", "stories"):
            if isinstance(sg.get(k), dict):
                sg[k] = {t: v for t, v in sg[k].items() if str(t).upper() in T}
        sg["themes"] = [th for th in sg.get("themes") or [] if th.get("tickers") and set(map(str.upper, th["tickers"])) <= T]
        json.dump(sg, open(PACK / "news" / "signals_latest.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        stz = json.load(open(AIF / "news" / "stories.json", encoding="utf-8"))
        stz = [x for x in stz if str(x.get("ticker") or "").upper() in T]
        json.dump(stz, open(PACK / "news" / "stories.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception as e:
        print("Hinweis: Signale/Stories nicht uebernommen:", e)
    # Lesetipps: nur Tipps ohne Bezug zu Titeln ausserhalb des DEMO-Depots (z. B. aus der Watchlist)
    rp = PACK / "research" / "reads.json"
    if rp.exists():
        rd = json.load(open(rp, encoding="utf-8"))
        rd["picks"] = [x for x in rd.get("picks") or [] if not hit(json.dumps(x, ensure_ascii=False))]
        json.dump(rd, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # Schutzpruefung: depotbezogene Dateien duerfen keinen Titel nennen, der nie im DEMO-Depot war
    bad = {}
    for p in PACK.rglob("*"):
        rel = p.relative_to(PACK).as_posix()
        scoped = (rel.startswith("research/") and rel.count("/") == 1 and not rel.startswith("research/insights_")) or \
            rel.startswith(("research/briefs/", "reports/brief_", "reports/news_", "reports/portfolio_app_"))
        if p.is_file() and scoped and p.suffix in (".json", ".jsonl", ".md", ".txt", ".html"):
            text = open(p, encoding="utf-8", errors="ignore").read()
            if rel == "research/etf_lookthrough.json":            # Bestandteile des Vergleichsindex ('world') sind kein Depotbezug
                try:
                    e = json.loads(text)
                    text = json.dumps({k: v for k, v in e.items() if k != "world"}, ensure_ascii=False)
                except Exception:
                    pass
            h = hit(text)
            if h:
                bad[rel] = h
    if bad:
        shutil.rmtree(PACK, ignore_errors=True)
        print("ABBRUCH – Titel ausserhalb des DEMO-Depots gefunden, Paket verworfen:")
        for rel, h in bad.items():
            print("  ", rel, h[:8])
        sys.exit(1)
    json.dump({"as_of": str(dash.get("date") or date.today().isoformat()), "built": date.today().isoformat(),
               "portfolio": "DEMO · Valley Forge (13F)", "tickers": sorted(T), "files": sum(1 for p in PACK.rglob("*") if p.is_file()) + 2, "news_lines": n_news},
              open(PACK / "MANIFEST.json", "w", encoding="utf-8"), indent=1)
    open(PACK / "README.md", "w", encoding="utf-8").write(
        "# Demo data\n\nState of the demo portfolio (Valley Forge, rebuilt from 13F filings) so that the app can be explored "
        "without API keys. `lib/demo_seed.py` copies these files into place on a fresh installation and never overwrites "
        "existing files. Rebuild with `python ai_in_finance/scripts/build_demo_data.py` while the DEMO portfolio is active.\n\n"
        "Contents: dashboard and briefs, rated news on the demo holdings, analyst data, forecast models, 13F data of the "
        "funds, and the report files that are not tracked elsewhere. No own portfolios, no watchlist, no costs, no keys, "
        "no investor letters.\n")
    size = sum(p.stat().st_size for p in PACK.rglob("*") if p.is_file())
    print(f"checked against {len(F_T)} other tickers and {len(F_N)} company names known to the app: no hit")
    print(f"ok: {sum(1 for p in PACK.rglob('*') if p.is_file())} files, {size / 1e6:.1f} MB, {n_news} news lines, tickers {sorted(T)}, as of {dash.get('date')}")


if __name__ == "__main__":
    main()
