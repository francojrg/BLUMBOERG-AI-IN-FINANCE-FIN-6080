"""
Auditor-Lauf ueber fertige Reports: prueft Aussagen Satz fuer Satz gegen die Quellen im Report-Ordner und misst,
wie gut der Auditor selbst ist. Aendert nichts an der App und an den Reports.

Ausfuehren (aus dem FinRobot-Ordner, mit aktivierter Umgebung):
    python ai_in_finance/scripts/audit_reports.py                    # sechs Evaluations-Reports, je 40 Saetze
    python ai_in_finance/scripts/audit_reports.py --per-report 0     # alle Saetze
    python ai_in_finance/scripts/audit_reports.py --labels ai_in_finance/eval/manual_review_50.xlsx
    python ai_in_finance/scripts/audit_reports.py --dry-run          # ohne Modell: zeigt Saetze und gefundene Textstellen

Ergebnis: ai_in_finance/eval/audit/<Report>_audit.json, summary.json und summary.md (anderer Ordner: --out NAME)
Quellen: nur die Dateien im Report-Ordner (10-K-Abschnitte, Finanztabellen). Was der Report aus Yahoo-Kursen,
Konsens oder dem Reverse DCF hat, kann der Auditor hier nicht finden; diese Saetze enden als not_found.
"""
import argparse
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

AIF = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AIF))
from lib import auditor as au  # noqa: E402

DEFAULT = [f"{t}_2025_claude-haiku-5.5{v}" for t in ("AMZN", "GOOG", "MA") for v in ("_eval", "_eval_nosc")]
VARIANT = {"with self-correction": "_eval", "without self-correction": "_eval_nosc"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reports", nargs="*", default=DEFAULT, help="Ordnernamen unter ai_in_finance/reports")
    ap.add_argument("--per-report", type=int, default=40, help="Saetze je Report (0 = alle)")
    ap.add_argument("--falsify", type=int, default=10, help="je Report so viele belegte Saetze verfaelscht nachpruefen")
    ap.add_argument("--labels", default=None, help="manual_review_50.xlsx mit Urteilen von Hand")
    ap.add_argument("--model", default=None)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=612)
    ap.add_argument("--out", default="audit", help="Ergebnisordner unter ai_in_finance/eval")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if a.dry_run:
        ask = None
    else:
        from lib import chat
        from lib import agent_settings as AS
        model = a.model or AS.model("auditor", "anthropic/claude-haiku-5.5")
        print("Modell:", model)

        def ask(prompt):
            return chat.ask_json([{"role": "user", "content": prompt}], model=model, max_tokens=700, tag="auditor",
                                 require=("verdict",))

    out_dir = AIF / "eval" / a.out
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(a.seed)
    indexes, summary, all_rows, fals_rows = {}, {}, [], []

    def index_for(name):
        if name not in indexes:
            src = au.load_sources(AIF / "reports" / name)
            indexes[name] = au.Index(au.chunk_sources(src)) if src else None
        return indexes[name]

    def run(claims, idx, contexts=None):
        contexts = contexts or [""] * len(claims)
        with ThreadPoolExecutor(max_workers=max(1, a.workers)) as ex:
            return list(ex.map(lambda cc: au.audit_claim(cc[0], idx, ask, context=cc[1]), zip(claims, contexts)))

    for name in a.reports:
        folder = AIF / "reports" / name
        args_files = sorted(folder.glob("*_build_args.json"))
        idx = index_for(name)
        if not args_files or idx is None:
            print(f"{name}: uebersprungen (kein build_args oder keine Quellen im Ordner)")
            continue
        claims = au.report_claims(json.load(open(args_files[0], encoding="utf-8")))
        if a.per_report and len(claims) > a.per_report:
            claims = rng.sample(claims, a.per_report)
        if a.dry_run:
            hit = 0
            for c in claims:
                ps = idx.top(c["claim"], context=c["context"])
                nm = bool(au.numbers(c["claim"])) and any(au.number_match(au.numbers(c["claim"]), p["text"]) for p in ps)
                hit += nm
            n_num = sum(bool(au.numbers(c["claim"])) for c in claims)
            print(f"{name}: {len(claims)} Saetze, {n_num} mit Zahl, bei {hit} davon steht eine der Zahlen in den "
                  f"gefundenen Textstellen; {len(idx.chunks)} Textstellen im Index")
            continue
        rows = run([c["claim"] for c in claims], idx, [c["context"] for c in claims])
        for r, c in zip(rows, claims):
            r["section"], r["report"], r["context"] = c["section"], name, c["context"]
        json.dump(rows, open(out_dir / f"{name}_audit.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        summary[name] = au.summarize(rows)
        all_rows += rows
        print(name, summary[name])
        # Pruefung des Auditors: belegte Saetze mit Zahl verfaelschen und erneut pruefen
        pool = [r for r in rows if r["verdict"] == "supported" and au.numbers(r["claim"])]
        fx = []
        for r in rng.sample(pool, min(a.falsify, len(pool))):
            f = au.falsify(r["claim"], rng)
            if f:
                fx.append((r["claim"], f, r.get("context") or ""))
        if fx:
            res = run([f for _, f, _ in fx], idx, [c for _, _, c in fx])
            for (orig, f, _), r in zip(fx, res):
                r.update({"original": orig, "report": name,
                          "caught": r["verdict"] not in ("supported", "supported_derived"),
                          "caught_by_model": r.get("model_verdict") not in ("supported", "supported_derived")})
            fals_rows += res

    if a.dry_run:
        return
    total = au.summarize(all_rows)
    result = {"model": model, "per_report": a.per_report, "seed": a.seed, "reports": summary, "total": total}
    if fals_rows:
        ok = [r for r in fals_rows if r["verdict"] != "error"]
        result["falsified"] = {"n": len(ok), "caught": sum(r["caught"] for r in ok),
                               "caught_share": round(sum(r["caught"] for r in ok) / len(ok), 4) if ok else None,
                               "caught_by_model_alone": sum(r["caught_by_model"] for r in ok),
                               "by_verdict": {v: sum(r["verdict"] == v for r in ok) for v in sorted({r["verdict"] for r in ok})}}
        json.dump(fals_rows, open(out_dir / "falsified_audit.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    if a.labels:                                                   # Vergleich mit den Urteilen von Hand
        try:
            from openpyxl import load_workbook
            ws = load_workbook(a.labels, data_only=True)["Sample"]
            lab = []
            for row in ws.iter_rows(min_row=3, values_only=True):
                no, comp, var, sec, num, sent, chk, src, passage, verdict = (list(row) + [None] * 10)[:10]
                if verdict in ("correct", "correct (derived)", "wrong") and comp and var in VARIANT:
                    lab.append({"no": no, "report": f"{comp}_2025_claude-haiku-5.5{VARIANT[var]}", "number": str(num),
                                "claim": str(sent).strip(". …"), "human": verdict, "factcheck": chk})
            res = []
            for name in sorted({x["report"] for x in lab}):
                part = [x for x in lab if x["report"] == name]
                rows = run([f"{x['claim']} (check the figure {x['number']})" for x in part], index_for(name))
                for x, r in zip(part, rows):
                    x.update({"auditor": r["verdict"], "quote": r["quote"], "file": r["file"]})
                    x["agree"] = (x["human"] != "wrong") == (r["verdict"] in ("supported", "supported_derived"))
                res += part
            ok = [x for x in res if x["auditor"] != "error"]
            result["labels"] = {"n": len(ok), "agree": sum(x["agree"] for x in ok),
                                "agree_share": round(sum(x["agree"] for x in ok) / len(ok), 4) if ok else None,
                                "human_right_auditor_supported": sum(x["human"] != "wrong" and x["agree"] for x in ok),
                                "human_right_auditor_not": sum(x["human"] != "wrong" and not x["agree"] for x in ok),
                                "human_wrong_auditor_not": sum(x["human"] == "wrong" and x["agree"] for x in ok),
                                "human_wrong_auditor_supported": sum(x["human"] == "wrong" and not x["agree"] for x in ok)}
            json.dump(res, open(out_dir / "labels_audit.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception as ex:
            result["labels"] = {"error": str(ex)[:200]}

    json.dump(result, open(out_dir / "summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    cols = ("claims", "supported", "supported_derived", "partial", "contradicted", "not_found", "unproven", "opinion", "error",
            "supported_share", "cost")
    md = ["# Auditor run", "", f"Model: {model} · sentences per report: {a.per_report or 'all'} · seed {a.seed}", "",
          "| Report | " + " | ".join(cols) + " |", "|" + " --- |" * (len(cols) + 1)]
    for name, s in list(summary.items()) + [("**Total**", total)]:
        md.append(f"| {name} | " + " | ".join(str(s.get(c)) for c in cols) + " |")
    if result.get("falsified"):
        f = result["falsified"]
        md += ["", f"Falsified sentences: {f['caught']} of {f['n']} caught ({f['caught_share']:.0%}), of which "
                   f"{f['caught_by_model_alone']} by the model's own verdict and the rest by the code check. "
                   f"Verdicts: {f['by_verdict']}"]
    if result.get("labels"):
        md += ["", f"Against manual labels: {result['labels']}"]
    (out_dir / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
