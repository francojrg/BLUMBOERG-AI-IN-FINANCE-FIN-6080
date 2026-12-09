"""
Pruefe selbst, ob der Datenfluss eines Annual Reports wirklich so ablaeuft wie beschrieben (Appendix A):
Quellen geladen -> Python rechnet -> Modell schreibt -> Python prueft. Kein Modellaufruf, kein Netz.

    python ai_in_finance/scripts/verify_flow.py MA

Liest nur die Dateien, die der letzte Lauf im Ordner reports/<TICKER>_..._pipeline hinterlassen hat, und
rechnet unabhaengig von der App nach:
  1. welche Quelldateien wann geladen wurden (Zeitstempel vor dem Text des Modells),
  2. Umsatz und Wachstum direkt aus der Yahoo-Tabelle, verglichen mit dem, was Python eingesetzt hat,
  3. wo das Modell diese Zahl verwendet und ob es Zahlen selbst getippt hat,
  4. einen eigenen Faktencheck nur gegen die Quelldateien, einen Faelschungstest (Zahlen absichtlich
     veraendert -> muessen durchfallen) und das Nachrechnen der Formeln.
"""
import glob
import json
import os
import re
import sys
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "finrobot_autogen"))
sys.modules.setdefault("finrobot.functional.rag", types.SimpleNamespace(get_rag_function=None))
from finrobot.functional.fact_check import (CONTEXT_KINDS, SourceIndex, check_claim, extract_claims,  # noqa: E402
                                            find_derivations)

SECTIONS = ["investment_summary", "key_takeaways", "business_overview", "market_position", "operating_results",
            "risk_assessment", "competitors_analysis", "investment_theses"]


def hhmm(p):
    return time.strftime("%d.%m. %H:%M:%S", time.localtime(os.path.getmtime(p)))


def flat(v):
    if isinstance(v, str):
        return v
    if isinstance(v, list):
        return "\n".join(flat(x) for x in v)
    if isinstance(v, dict):
        return "\n".join(flat(x) for x in v.values() if isinstance(x, (str, list, dict)))
    return ""


def main(t):
    t = t.upper()
    folders = sorted(glob.glob(str(ROOT / "ai_in_finance" / "reports" / f"{t}_*_pipeline")), key=os.path.getmtime)
    if not folders:
        sys.exit(f"No pipeline folder for {t}")
    D = Path(folders[-1])
    args_p = next(D.glob("*_annual_report_build_args.json"))
    base = str(args_p)[: -len("_build_args.json")]
    args = json.load(open(args_p, encoding="utf-8"))
    print(f"Report folder: {D.name}\n")

    # 1. Quellen
    print("STEP 1  Sources downloaded (files written by the tools, before the model's text)")
    srcs = [p for p in sorted(D.glob("*.txt")) if not p.name.endswith("_analysis.txt") and "retry" not in p.name]
    for p in srcs:
        first = next((ln.strip() for ln in open(p, encoding="utf-8", errors="ignore") if ln.strip()), "")[:70]
        print(f"  {hhmm(p)}  {p.stat().st_size // 1000:5d} KB  {p.name:28s} {first}")
    newest_src = max(os.path.getmtime(p) for p in srcs)
    print(f"  -> model's final text saved {hhmm(args_p)}; newest source {time.strftime('%H:%M:%S', time.localtime(newest_src))}"
          f" ({'after' if os.path.getmtime(args_p) > newest_src else 'BEFORE'} the sources)\n")

    # 2. Python rechnet
    print("STEP 2  Python computes: revenue recomputed here from the raw Yahoo table")
    inc = (D / "income_stmt.txt").read_text(encoding="utf-8", errors="ignore")
    row = next((ln for ln in inc.splitlines() if ln.startswith(("Total Revenue", "Operating Revenue"))), None)
    years = re.findall(r"(\d{4})-\d{2}-\d{2}", inc.splitlines()[1])
    vals = [float(x) for x in re.findall(r"-?\d\.\d+e[+-]\d+", row or "")]
    ph = json.load(open(base + "_placeholders.json", encoding="utf-8")) if os.path.exists(base + "_placeholders.json") else {}
    prov = {p["id"]: p for p in ph.get("provenance") or []}
    if len(vals) >= 2:
        fy = years[0]
        own_rev, own_g = vals[0] / 1e9, (vals[0] / vals[1] - 1) * 100
        print(f"  raw line : {row[:80]}")
        print(f"  computed here: revenue FY{fy} = {own_rev:.1f} bn, growth = {own_g:.1f}%")
        for k in (f"revenue.FY{fy}", f"revenue.growth.FY{fy}"):
            if k in prov:
                print(f"  inserted by Python in the report: {k} = {prov[k]['inserted']} ({prov[k]['times']}x), source {prov[k]['source']}")
    print(f"  placeholders filled: {ph.get('filled_n')}, unknown ids: {ph.get('unknown_n')}, "
          f"figures typed although an id existed: {ph.get('typed_with_id_n')}\n")

    # 3. Modell schreibt
    print("STEP 3  The model writes (sentences in the final report text that use an inserted figure)")
    text = {s: flat(args.get(s)) for s in SECTIONS if args.get(s)}
    shown = 0
    for k, p in list(prov.items())[:6]:
        for s, tx in text.items():
            sent = next((x for x in re.split(r"(?<=[.!?])\s+(?=[A-Z])|\n", tx) if p["inserted"] in x), None)
            if sent and shown < 3:
                print(f"  [{s}] {sent.strip()[:170]}\n      <- {k} = {p['inserted']}")
                shown += 1
                break
    print()

    # 4. Python prueft
    print("STEP 4  Python checks: an independent fact check against the source files only")
    idx = SourceIndex("source files")
    for p in srcs:
        idx.add_text(p.read_text(encoding="utf-8", errors="ignore"))
    claims = [c for tx in text.values() for c in extract_claims(tx)]
    found = [c for c in claims if check_claim(c, [idx], CONTEXT_KINDS)]
    stored = json.load(open(base + "_factcheck.json", encoding="utf-8"))
    print(f"  numbers in the text: {len(claims)}; found here in the source files (number + fitting words): {len(found)}")
    print(f"  stored fact check of the run: {stored['matched']} of {stored['total_claims']} "
          f"(it also uses consensus, Python's ratio tables and the inserted values, which this offline check leaves out)")
    # Faelschungstest wie in Table 1: jede gefundene Zahl 10-mal um 10 bis 50 % veraendert
    import random
    random.seed(1)
    res, shown = {}, 0
    for c in [c for c in found if c["kind"] in ("money", "pct") and c.get("context")]:
        num = re.search(r"\d[\d,]*\.?\d*", c["text"])
        if not num:
            continue
        v = float(num.group(0).replace(",", ""))
        dec = len(num.group(0).split(".")[1]) if "." in num.group(0) else 0
        for _ in range(10):
            f = 1 + random.uniform(0.1, 0.5) * random.choice([-1, 1])
            fake = f"{v * f:,.{dec}f}" if "," in num.group(0) else f"{v * f:.{dec}f}"
            if fake == num.group(0):
                continue
            ftext = c["text"].replace(num.group(0), fake, 1)
            fc = next((x for x in extract_claims(c["context"].replace(c["text"], ftext, 1)) if x["text"] == ftext), None)
            if fc is None:
                continue
            acc = check_claim(fc, [idx], CONTEXT_KINDS) is not None
            r = res.setdefault(c["kind"], [0, 0])
            r[0] += 1
            r[1] += acc
            if shown < 4:
                print(f"  falsified: '{c['text']}' -> '{ftext}'  {'STILL ACCEPTED' if acc else 'rejected'}")
                shown += 1
    for k, (n, acc) in res.items():
        print(f"  falsification test, {k}: {acc} of {n} false values still accepted ({acc / n:.0%})")
    print("  An accepted false value happens to stand somewhere in the sources: found means traceable, not correct.")
    ders = [d for tx in text.values() for d in find_derivations(tx)]
    print(f"  formulas written by the model: {len(ders)}; recomputed here and correct: {sum(d['ok'] is True for d in ders)}")
    for d in ders[:2]:
        print(f"    {d['claim']} = {d['formula'][:70]}  -> {'correct' if d['ok'] else d['note']}")
    print("\nTimeline of the run:")
    for p in sorted(list(srcs) + [Path(x) for x in glob.glob(base + "_*.json")] + [Path(base + ".pdf")],
                    key=os.path.getmtime):
        if p.exists():
            print(f"  {hhmm(p)}  {p.name}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "MA")
