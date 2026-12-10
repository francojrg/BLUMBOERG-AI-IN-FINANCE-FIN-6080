"""
XBRL-Zweitpruefung nachtraeglich fuer alle gespeicherten Annual Reports (eigene Erweiterung, ohne Modell, ohne Kosten).

    .venv\\Scripts\\python ai_in_finance\\scripts\\xbrl_recheck_all.py          (alle aktuellen Annual Reports)
    .venv\\Scripts\\python ai_in_finance\\scripts\\xbrl_recheck_all.py MA NVDA  (nur diese Firmen)

Seit dem 9. Dezember laeuft die Pruefung nach jedem neuen Annual Report (lib/pipeline.py). Dieses Skript holt sie fuer
die aelteren Reports nach: rote Betraege des Faktenchecks werden in den XBRL-Daten der SEC gesucht (Internet noetig,
SEC user agent aus den Einstellungen). Ergebnis je Report: <Report>_xbrlcheck.json neben dem PDF und eine Kopie im
Archiv-Eintrag desselben Laufs; dessen Faktencheck-Seite wird neu erzeugt (Fund = hellgruen). Das PDF bleibt, wie es ist.
"""
import sys
from pathlib import Path

AIF = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AIF))
sys.path.insert(0, str(AIF.parent / "finrobot_autogen"))

from lib import company_data as cd  # noqa: E402
from lib import xbrl_check  # noqa: E402


def main(only=None):
    idx = cd.load_index()
    total_checked = total_found = 0
    for t, kind, args, fy in cd.current_reports():
        if kind != "annual" or (only and t not in only):
            continue
        pdf = cd._pdf_path(args)
        base = args[: -len("_build_args.json")]
        if not pdf or not Path(base + "_factcheck.json").exists():
            print(f"{t:6} skipped (no PDF or fact check)")
            continue
        try:
            res = xbrl_check.recheck_file(t, base + ".pdf" if Path(base + ".pdf").exists() else pdf, fy)
        except Exception as e:
            print(f"{t:6} skipped: {type(e).__name__}: {e}")
            continue
        total_checked += res["checked"]
        total_found += res["found"]
        xb = Path(base + "_xbrlcheck.json")
        hits = [e for e in idx if e.get("ticker") == t and e.get("kind") == "annual" and e.get("md5") in cd.md5_variants(args)]
        for e in hits:                               # Kopie in den Archiv-Eintrag desselben Laufs, Seite neu erzeugen
            dest = (AIF / e["args"]).parent
            stem = Path(e["args"]).name[: -len("_build_args.json")]
            (dest / (stem + "_xbrlcheck.json")).write_bytes(xb.read_bytes())
            page = AIF / "reports" / "site" / f"archive_{e['id']}.html"
            if page.exists():
                page.unlink()
            cd.archive_pages([e])
        print(f"{t:6} FY{fy}: {res['found']} of {res['checked']} red amounts found in the SEC's XBRL data"
              + ("" if hits else " (no archive entry of this run)"))
    print(f"\nTotal: {total_found} of {total_checked} red amounts found in XBRL (now pale green on the fact-check pages).")


if __name__ == "__main__":
    main({a.upper() for a in sys.argv[1:]} or None)
