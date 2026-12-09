"""
Alle Pruefungen ohne Modellaufruf und ohne Kosten in einem Schritt: nach jeder Aenderung am Code ausfuehren.

  1. Syntax       jede Python-Datei der App und der angepassten FinRobot-Teile laesst sich uebersetzen
  2. JavaScript   die Oberflaechen-Bausteine (Home, Firma, Portfolio, News, Brief) sind gueltiges JavaScript (node)
  3. Platzhalter  jeder Wert, den der Platzhalter-Modus einsetzt, wird vom Faktencheck wiedergefunden
  4. Periode      Periodenpruefung auf den gespeicherten Annual Reports: Hinweise und Gegenprobe (vertauschte Jahre)
  5. Formeln      Schreibregel fuer selbst gerechnete Zahlen in den Reports der letzten 14 Tage (nur Information)
  6. Seiten       jede Seite der App und (ohne --quick) jede Firma mit jedem Reiter oeffnet ohne Absturz

    python ai_in_finance/scripts/check_all.py            (alles, dauert einige Minuten)
    python ai_in_finance/scripts/check_all.py --quick    (Seitentest nur fuer die Seiten)

Ergebnis auf dem Bildschirm und in eval/check_all.txt. Exit-Code 1, wenn eine Pruefung fehlschlaegt.
Private Portfolio-Reports (reports/portfolio_*) werden nicht gelesen.
"""
import argparse
import copy
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

AIF = Path(__file__).resolve().parents[1]
ROOT = AIF.parent
sys.path.insert(0, str(AIF))
sys.path.insert(0, str(ROOT / "finrobot_autogen"))
DEMO = ["AMZN", "ASML", "AVGO", "FICO", "MA", "MCO", "NVDA", "SPGI", "TSM", "V"]
RESULTS = []


def result(name, status, detail=""):
    RESULTS.append((name, status, detail))
    print(f"{status:5} {name:12} {detail}", flush=True)


def _load(path, name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ 1. Syntax
def check_syntax():
    files = [p for d in ("lib", "app", "scripts") for p in (AIF / d).glob("*.py")]
    files += list((ROOT / "finrobot_autogen" / "finrobot" / "functional").glob("*.py"))
    files += list((ROOT / "finrobot_autogen" / "finrobot" / "data_source").glob("*.py"))
    bad = []
    for f in files:
        try:
            compile(f.read_text(encoding="utf-8"), str(f), "exec")
        except SyntaxError as e:
            bad.append(f"{f.name} line {e.lineno}: {e.msg}")
    result("Syntax", "FAIL" if bad else "OK", f"{len(files)} files" + ("; " + "; ".join(bad) if bad else ""))


# ------------------------------------------------------------------ 2. JavaScript
def check_js():
    node = shutil.which("node")
    if not node:
        result("JavaScript", "SKIP", "node not installed")
        return
    from unittest import mock
    saved = {k: sys.modules.get(k) for k in ("streamlit", "streamlit.components", "streamlit.components.v1")}
    for k in saved:
        sys.modules[k] = mock.MagicMock()
    sys.path.insert(0, str(AIF / "app"))
    tmp = AIF / "research" / "_tmp" / "check_js"
    tmp.mkdir(parents=True, exist_ok=True)
    n, bad = 0, []
    try:
        for name in ("home_view", "company_view", "portfolio_view", "news_view", "brief_view"):
            try:
                mod = _load(AIF / "app" / f"{name}.py", f"_chk_{name}")
            except Exception as e:
                bad.append(f"{name}: import failed ({str(e)[:80]})")
                continue
            for attr, val in vars(mod).items():
                if attr.endswith("JS") and isinstance(val, str) and attr != "COMMON_JS":
                    p = tmp / f"{name}_{attr}.js"
                    p.write_text(val, encoding="utf-8")
                    r = subprocess.run([node, "--check", str(p)], capture_output=True, text=True)
                    n += 1
                    if r.returncode:
                        bad.append(f"{name}.{attr}: {(r.stderr.strip().splitlines() or [''])[-1][:120]}")
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    result("JavaScript", "FAIL" if bad else "OK", f"{n} scripts" + ("; " + "; ".join(bad) if bad else ""))


# ------------------------------------------------------------------ 3. Platzhalter
def check_placeholders():
    from lib import placeholders as P, ratios as R
    FC = _load(ROOT / "finrobot_autogen" / "finrobot" / "functional" / "fact_check.py", "_chk_fc")
    sym = {"ASML": "€", "TSM": "NT$"}
    n = miss = firms = 0
    examples = []
    for t in DEMO:
        fol = sorted(glob.glob(str(AIF / "reports" / f"{t}_20*_pipeline")))
        if not fol:
            continue
        fr = R.frames_from_folder(fol[-1])
        if "income" not in fr:
            continue
        firms += 1
        src = FC.SourceIndex("[2]")
        for df in fr.values():
            for row in df.index:
                for col in df.columns:
                    try:
                        src.add_raw_usd(df.at[row, col], note="x")
                    except (TypeError, ValueError):
                        pass
        for row in ("Diluted EPS", "Basic EPS"):
            if row in fr["income"].index:
                for v in fr["income"].loc[row].values:
                    src.add_value(v)
        for v, note in R.source_values(t, fr):
            src.add_value(v, note=note)
        for k, f in P.facts(t, fr).items():
            s = P.fmt(f, sym.get(t, "$"))
            cl = FC.extract_claims(f"The figure was {s} in the year.")
            n += 1
            if len(cl) != 1 or FC._check_number(cl[0], [src]) is None:
                miss += 1
                examples.append(f"{t} {k} -> {s}")
    if not firms:
        result("Placeholder", "SKIP", "no demo report with statement files")
        return
    result("Placeholder", "FAIL" if miss else "OK",
           f"{n} values in {firms} companies, {miss} not found by the fact check" + (": " + ", ".join(examples[:5]) if miss else ""))


# ------------------------------------------------------------------ 4. Periode
def check_period():
    from lib import ratios as R
    folders = sorted({os.path.dirname(p) for p in glob.glob(str(AIF / "reports" / "*" / "income_stmt.txt"))
                      + glob.glob(str(AIF / "eval" / "*" / "*" / "income_stmt.txt"))})
    folders = [f for f in folders if not Path(f).name.startswith("portfolio_")]
    reps = checked = ok = inj = det = 0
    issues = []
    for fo in folders:
        fcs = [p for p in glob.glob(fo + "/*_factcheck.json") if "round1" not in p]
        if not fcs:
            continue
        d = json.load(open(fcs[0], encoding="utf-8"))
        tb = R.table(R.frames_from_folder(fo))
        if not tb:
            continue
        m = re.search(r"_(20\d\d)_", Path(fo).name)
        fy = m.group(1) if m else None
        cl = copy.deepcopy(d.get("claims") or [])
        res = R.period_check(cl, tb, fy)
        reps += 1
        checked += res["checked"]
        ok += res["ok"]
        issues += [f"{Path(fo).name[:22]}: {i['text']} ({i['metric']})" for i in res["issues"]]
        for c in cl:                                   # Gegenprobe: Betrag durch das Nachbarjahr derselben Zeile ersetzen
            if c.get("period_ok") is not True or c["kind"] != "money" or c.get("money_mn") is None or not c.get("value"):
                continue
            scale = c["money_mn"] / c["value"]
            for row in tb["values"].values():
                ser = [v / 1e6 if v is not None else None for v in row]
                tol = max(0.002 * abs(c["money_mn"]), 0.5 * 10 ** (-c["decimals"]) * abs(scale))
                hit = [i for i, v in enumerate(ser) if v is not None and abs(abs(v) - abs(c["money_mn"])) <= tol]
                if not hit:
                    continue
                j = hit[0] + 1 if hit[0] + 1 < len(ser) and ser[hit[0] + 1] is not None else hit[0] - 1
                if j < 0 or ser[j] is None:
                    break
                nv = abs(ser[j]) / scale
                ntext = re.sub(r"\d[\d,]*(?:\.\d+)?", f"{nv:,.{c['decimals']}f}", c["text"], count=1)
                if ntext == c["text"] or c["context"].count(c["text"]) != 1:
                    break
                x = dict(c, text=ntext, value=nv, money_mn=abs(ser[j]), context=c["context"].replace(c["text"], ntext, 1))
                x.pop("period_ok", None)
                inj += 1
                det += bool(R.period_check([x], tb, fy)["issues"])
                break
    if not reps:
        result("Period", "SKIP", "no stored annual report")
        return
    rate = det / inj if inj else 0
    status = "FAIL" if inj and rate < 0.9 else ("WARN" if issues else "OK")
    result("Period", status, f"{reps} reports, {checked} figures checked, {ok} in the right year, {len(issues)} flagged; "
                             f"swap test {det} of {inj} detected ({rate:.0%})" + ("; flagged: " + "; ".join(issues[:4]) if issues else ""))


# ------------------------------------------------------------------ 5. Formeln
def check_formulas():
    since = (date.today() - timedelta(days=14)).isoformat()
    r = subprocess.run([sys.executable, str(AIF / "scripts" / "check_derived_rule.py"), "--since", since],
                       capture_output=True, text=True, cwd=str(ROOT), env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    out = r.stdout.strip().splitlines()
    total = next((l for l in reversed(out) if l.startswith("Total")), "")
    wrong = 0
    for line in out:
        m = re.match(r"\S+\s+\d+\s+\d+\s+\d+\s+(\d+)\s+(\d+)\s+\d+", line)
        if m:
            wrong += int(m.group(1))
    result("Formulas", "INFO" if not r.returncode else "WARN",
           (total or (r.stderr.strip().splitlines() or ["no output"])[-1])[:200] + (f"; {wrong} wrong formulas left in reports" if wrong else ""))


# ------------------------------------------------------------------ 6. Seiten
def check_pages(quick):
    args = [sys.executable, str(AIF / "scripts" / "test_app.py")] + (["--quick"] if quick else [])
    r = subprocess.run(args, capture_output=True, text=True, cwd=str(ROOT), env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    out = r.stdout
    m = re.search(r"(\d+) von (\d+) Seiten ohne Absturz", out)
    fails = [l.strip() for l in out.splitlines() if l.startswith("FAIL")]
    if not m:
        result("Pages", "FAIL", "test did not finish: " + ((r.stderr or out).strip().splitlines() or ["?"])[-1][:200])
        return
    a, b = int(m.group(1)), int(m.group(2))
    result("Pages", "OK" if a == b else "FAIL", f"{a} of {b} views without crash" + ("; " + "; ".join(fails[:5]) if fails else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a, _ = ap.parse_known_args()
    t0 = time.time()
    print(f"BLUMBOERG checks {date.today()} ({'quick' if a.quick else 'full'})\n")
    def check_pages_():
        check_pages(a.quick)
    for fn in (check_syntax, check_js, check_placeholders, check_period, check_formulas, check_pages_):
        try:
            fn()
        except Exception as e:
            result(fn.__name__.replace("check_", "").strip("_").title(), "FAIL", f"check aborted: {type(e).__name__}: {str(e)[:200]}")
    bad = [r for r in RESULTS if r[1] == "FAIL"]
    print(f"\n{len(RESULTS) - len(bad)} of {len(RESULTS)} checks without failure ({time.time() - t0:.0f} s).")
    try:
        (AIF / "eval" / "check_all.txt").write_text(
            f"BLUMBOERG checks {date.today()} ({'quick' if a.quick else 'full'})\n\n"
            + "\n".join(f"{s:5} {n:12} {d}" for n, s, d in RESULTS)
            + f"\n\n{len(RESULTS) - len(bad)} of {len(RESULTS)} checks without failure.\n", encoding="utf-8")
    except Exception:
        pass
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
