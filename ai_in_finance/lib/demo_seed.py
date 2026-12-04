"""
Demo-Datenpaket (eigene Erweiterung): Das Repository enthaelt unter ai_in_finance/demo_data/ den Stand des DEMO-Depots
(Valley Forge) – Dashboard, Briefs, News, Fondsdaten und die Berichtsteile, die sonst nicht in Git liegen. Bei einer
frischen Installation (noch kein Portfolio-Verzeichnis, kein Dashboard) legt seed_if_fresh() die Dateien an ihre
gewohnten Stellen. Vorhandene Dateien werden nie ueberschrieben; auf einem Rechner mit eigenen Daten passiert nichts.
Das Paket baut scripts/build_demo_data.py aus dem aktuellen Stand (nur wenn das DEMO-Depot aktiv ist).
"""
import json
import shutil
from datetime import datetime
from pathlib import Path

AIF = Path(__file__).resolve().parents[1]
PACK = AIF / "demo_data"
MARK = AIF / "research" / "demo_seeded.json"
SKIP = {"MANIFEST.json", "README.md"}


def manifest():
    try:
        return json.load(open(PACK / "MANIFEST.json", encoding="utf-8"))
    except Exception:
        return {}


def is_fresh():
    """Frische Installation: weder Portfolio-Verzeichnis noch Dashboard, und noch nicht eingespielt."""
    r = AIF / "research"
    return PACK.is_dir() and not MARK.exists() and not (r / "portfolios" / "index.json").exists() \
        and not (r / "portfolio_dashboard.json").exists()


def seed_if_fresh():
    """Demo-Daten einspielen, falls frisch. Rueckgabe: Zahl der kopierten Dateien (0 = nichts getan)."""
    if not is_fresh():
        return 0
    n = 0
    for src in PACK.rglob("*"):
        if not src.is_file() or (src.parent == PACK and src.name in SKIP):
            continue
        dst = AIF / src.relative_to(PACK)
        if dst.exists():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        n += 1
    MARK.parent.mkdir(parents=True, exist_ok=True)
    json.dump({"seeded": datetime.now().isoformat(timespec="minutes"), "files": n, "as_of": manifest().get("as_of")},
              open(MARK, "w", encoding="utf-8"), indent=1)
    return n


def seeded_as_of():
    """Stand der eingespielten Demo-Daten (ISO-Datum) oder None, wenn nichts eingespielt wurde."""
    try:
        return json.load(open(MARK, encoding="utf-8")).get("as_of") or "?"
    except Exception:
        return None
