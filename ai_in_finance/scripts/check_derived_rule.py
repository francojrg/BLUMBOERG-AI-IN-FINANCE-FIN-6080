"""
Wird die Schreibregel fuer berechnete Zahlen befolgt? Liest die Faktencheck-Dateien der Reports (kein Modellaufruf).

Regel (lib/style.py): Eine Zahl, die das Modell selbst gerechnet hat, bekommt ihre Rechnung direkt dahinter,
z. B. "67.9% (derived: operating income 20,095 / revenue 29,591)". Python rechnet jede Formel nach.

Je Report:
  figures     Zahlen im Text
  sourced     direkt in einer Quelle gefunden
  by formula  nicht in der Quelle, aber Formel richtig und Eingaben belegt (gilt als belegt)
  wrong       Formel ergibt eine andere Zahl (geht in die Selbstkorrektur, Stern im PDF)
  unreadable  Formel nicht lesbar
  no formula  weder in der Quelle noch mit Formel (Stern im PDF) -> hier wurde die Regel nicht befolgt
compliance = by formula / (by formula + wrong + unreadable + no formula)

Ausfuehren (aus dem FinRobot-Ordner):
    python ai_in_finance/scripts/check_derived_rule.py                 # Reports seit heute
    python ai_in_finance/scripts/check_derived_rule.py --since 2026-12-07
"""
import argparse
import glob
import json
import os
import time
from pathlib import Path

AIF = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default=time.strftime("%Y-%m-%d"), help="nur Reports, die seit diesem Tag gebaut wurden")
    a = ap.parse_args()
    t0 = time.mktime(time.strptime(a.since, "%Y-%m-%d"))
    rows = []
    for p in sorted(glob.glob(str(AIF / "reports" / "*" / "*_factcheck.json"))):
        name = Path(p).parent.name
        if name.startswith(("portfolio_tr", "portfolio_SC")) or os.path.getmtime(p) < t0:
            continue
        try:
            fc = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        s = fc.get("derived_summary")
        if s is None:
            continue                                   # vor Einfuehrung der Regel gebaut
        tot = fc.get("total_claims") or 0
        byf = s.get("accepted_by_formula", 0)
        rest = s.get("wrong", 0) + s.get("unreadable", 0) + s.get("unsourced_without_formula", 0)
        rows.append((Path(p).name.replace("_factcheck.json", "")[:44], tot, (fc.get("matched") or 0) - byf, byf, s.get("wrong", 0),
                     s.get("unreadable", 0), s.get("unsourced_without_formula", 0),
                     f"{byf / (byf + rest):.0%}" if byf + rest else "-", fc.get("build_round")))
    if not rows:
        print(f"No report built since {a.since} with the new fact check.")
        return
    hdr = ("report", "figures", "sourced", "by formula", "wrong", "unreadable", "no formula", "compliance", "round")
    print(("{:44} " + "{:>10} " * 8).format(*hdr))
    for r in rows:
        print(("{:44} " + "{:>10} " * 8).format(*[str(x) for x in r]))
    byf, rest = sum(r[3] for r in rows), sum(r[4] + r[5] + r[6] for r in rows)
    print(f"\nTotal: {byf} figures accepted by a checked formula, {rest} calculated or unverified figures without a "
          f"correct formula" + (f" -> compliance {byf / (byf + rest):.0%}" if byf + rest else "") + ".")


if __name__ == "__main__":
    main()
