"""
Auditor: prueft die Aussagen eines Reports Satz fuer Satz gegen die Quellen und macht das Ergebnis nachpruefbar.

Unterschied zum Faktencheck (fact_check.py): Der Faktencheck sucht nur Zahlen. Der Auditor prueft ganze Aussagen,
auch solche ohne Zahl, und muss jedes Urteil mit einem woertlichen Zitat aus der Quelle belegen.

Ablauf je Aussage
1. Python zerlegt den Report in Saetze (claims).
2. Python sucht die passendsten Textstellen in den Quellen (Wortueberschneidung plus Zahlenabgleich, kein Modell).
3. Ein Modellaufruf, getrennt vom Autor des Reports, urteilt: supported / supported_derived / contradicted /
   not_found / opinion, und nennt ein woertliches Zitat aus einer der Textstellen.
4. Python prueft das Zitat: Es muss buchstaeblich in der genannten Textstelle stehen. Ein Urteil "supported" oder
   "contradicted" ohne echtes Zitat wird zu "unproven". Bei "supported" muss ausserdem eine Zahl der Aussage im Zitat
   stehen, und jede Zahl der Aussage muss in einer der Textstellen stehen; fehlt eine, wird das Urteil "partial"
   (bei "supported_derived" braucht es eine Zahl im Zitat und den Rechenweg).

Verlaesslich ist damit die Nachpruefbarkeit (Schritt 4 ist Code). Ob das Zitat die Aussage wirklich stuetzt,
entscheidet das Modell; wie gut, wird gemessen (verfaelschte Aussagen, Vergleich mit Urteilen von Hand).
"""
import json
import math
import random
import re
from pathlib import Path

VERDICTS = ("supported", "supported_derived", "contradicted", "not_found", "opinion")
STOP = set("the a an and or of to in for on at by with from as is are was were be been it its this that these those which "
           "than then but not no into over under per about while also has have had will would should could may might "
           "can more most less least very much many such their there here we our you your they them he she his her "
           "company companys year years quarter fiscal total including include includes due".split())
REPORT_FIELDS = ("investment_summary", "key_takeaways", "business_overview", "market_position", "operating_results",
                 "risk_assessment", "competitors_analysis", "investment_theses")

PROMPT = """ROLE
You are an auditor. You check ONE claim from an equity research report against passages from the company's filings and
financial data. You did not write the report. Judge only from the passages below, never from memory.

CLAIM
{claim}
{context}
PASSAGES
{passages}

VERDICTS
- supported: a passage states the claim, with the same figures (rounding allowed), period and company.
- supported_derived: the claim's figure is not written in a passage, but follows by a simple calculation
  (difference, ratio, growth rate, sum) from figures that are. Give the calculation.
- contradicted: a passage states something that conflicts with the claim (different figure, period or direction).
- not_found: the passages neither state nor contradict the claim.
- opinion: the claim is a judgement, expectation or recommendation of the analyst, not a statement of fact.

RULES
- For supported, supported_derived and contradicted you MUST copy the decisive words from ONE passage into "quote",
  character for character, 15 to 300 characters, without changing numbers, spacing or punctuation. No quote, no verdict.
- Figures in tables may be in units, thousands or millions, or in scientific notation (1.119400e+10 = 11.194 billion).
- contradicted needs the SAME item, period and definition with a different figure or direction. A figure for another
  period (fiscal year vs trailing twelve months), another definition or another data provider is NOT a contradiction:
  choose not_found. If two passages give different figures for the item and the claim matches one of them, it is supported.
- If only part of the claim is covered, judge the part with figures; if in doubt choose not_found.
- Keep the quote short enough to finish the JSON; never end the answer inside the quote.

OUTPUT
One JSON object and nothing else:
{{"verdict": "supported|supported_derived|contradicted|not_found|opinion", "passage": <number of the passage, or 0>,
"quote": "<verbatim words from that passage, or empty>", "calculation": "<for supported_derived, else empty>",
"reason": "<at most 25 words>"}}"""


# --------------------------------------------------------------------------- Text und Zahlen
def _clean(s):
    s = re.sub(r"\s*\[\d+(?:\]\[\d+)*\]", "", str(s or ""))          # Quellenmarken [1][2]
    return re.sub(r"\s+", " ", s).strip()


def split_sentences(text):
    """Saetze eines Abschnitts; Dezimalpunkte und gaengige Abkuerzungen trennen nicht."""
    paras = [x for x in re.split(r"(?:\\n|\n)+", str(text or "")) if x.strip()]
    if len(paras) > 1:
        return [s for x in paras for s in split_sentences(x)]
    t = _clean(text)
    t = re.sub(r"\b(U\.S|Inc|Corp|Co|Ltd|vs|approx|No|e\.g|i\.e)\.", lambda m: m.group(0).replace(".", "§"), t)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"“$(])", t)
    return [p.replace("§", ".").strip() for p in parts if len(p.strip()) >= 45]


def report_claims(args):
    """Alle pruefbaren Saetze eines Annual Reports aus seinen build_args, mit Abschnitt."""
    out = []

    def add(section, text):                                          # der Satz davor geht als Kontext mit
        prev = ""
        for s in split_sentences(text):
            out.append({"section": section, "claim": s, "context": prev})
            prev = s

    for f in REPORT_FIELDS:
        v = args.get(f)
        if isinstance(v, str):
            add(f, v)
        elif isinstance(v, list):
            for x in v:
                if isinstance(x, dict):                              # Thesen: nur thesis und evidence sind Aussagen
                    for k in ("thesis", "evidence"):
                        add(f"{f}.{k}", x.get(k) or "")
                else:
                    add(f, x)
    return out


_NUM = re.compile(r"(?<![\w.])(\(?-?\$?\d[\d,]*\.?\d*(?:e[+-]?\d+)?\)?)\s*(%|percent|trillion|billion|bn|million|mn|thousand|x\b)?", re.I)
_SCALE = {"trillion": 1e12, "billion": 1e9, "bn": 1e9, "million": 1e6, "mn": 1e6, "thousand": 1e3}


def numbers(text):
    """Zahlen eines Textes als (Wert, ist_prozent); Jahreszahlen und einstellige Zaehler bleiben draussen."""
    out = []
    for m in _NUM.finditer(str(text or "")):
        raw, unit = m.group(1), (m.group(2) or "").lower()
        neg = raw.startswith("(") or raw.lstrip("($").startswith("-")
        try:
            v = float(raw.strip("()").replace("$", "").replace(",", "").lstrip("-"))
        except ValueError:
            continue
        if not unit and 1900 <= v <= 2100 and float(v).is_integer():   # Jahreszahl
            continue
        if not unit and v < 10 and float(v).is_integer() and "." not in raw:
            continue
        pct = unit in ("%", "percent")
        out.append((-v if neg else v) * _SCALE.get(unit, 1.0) if not pct else (-v if neg else v))
        out[-1] = (out[-1], pct)
    return out


def _close(a, b, tol=0.012):
    return a != 0 and b != 0 and abs(abs(a) - abs(b)) <= tol * max(abs(a), abs(b))


def numbers_missing(claim_nums, text):
    """Zahlen der Aussage, die in text nicht stehen (als lesbare Liste)."""
    return [(f"{v:g}%" if pct else f"{v:,.10g}") for v, pct in claim_nums if not number_match([(v, pct)], text)]


def number_match(claim_nums, text):
    """Steht eine Zahl der Aussage in text? Geldbetraege duerfen in Einheiten, Tausend oder Millionen stehen;
    Prozentwerte auch als Anteil (0.196 fuer 19.6 %)."""
    src = [v for v, _ in numbers(text)]
    for v, pct in claim_nums:
        cands = [v, v * 100, v / 100] if pct else [v, v / 1e3, v / 1e6, v / 1e9, v * 1e3, v * 1e6]
        tol = 0.006 if pct else 0.012
        if any(_close(c, s, tol) for c in cands for s in src):
            return True
    return False


# --------------------------------------------------------------------------- Quellen und Suche
def load_sources(folder):
    """Quellen eines Report-Ordners: 10-K-Abschnitte und Finanztabellen, ohne vom Modell geschriebene Dateien."""
    out = {}
    names = {p.name for p in Path(folder).glob("*.txt")}
    for p in sorted(Path(folder).glob("*.txt")):
        if p.name == "run_log.txt":
            continue
        # Vom Modell geschrieben ist X_analysis.txt nur, wenn es die Quelle X.txt gibt. In manchen Ordnern heissen
        # die Quellen selbst competitors_analysis.txt / segment_analysis.txt (Modelltext: ..._analysis_analysis.txt).
        if p.name.endswith("_analysis.txt") and p.name[:-len("_analysis.txt")] + ".txt" in names:
            continue
        out[p.name] = p.read_text(encoding="utf-8", errors="replace")
    return out


_DATES = re.compile(r"(?:\d{4}-\d{2}-\d{2}\s+){2,}")


def chunk_sources(sources, size=900, overlap=200):
    """Textstellen an Zeilengrenzen. Faengt eine Stelle mitten in einer Tabelle an, wird die Kopfzeile mit den
    Spalten (Stichtage) und die Ueberschrift davor vorangestellt; sonst waeren die Zahlen ohne Jahr. Derselbe Text
    steht oft in mehreren Dateien und kommt nur einmal in den Index."""
    chunks, seen = [], set()
    for name, text in sources.items():
        units = []
        for line in re.sub(r"[ \t]+", " ", text).split("\n"):
            line = line.strip()
            while len(line) > size:                                 # lange Absaetze an Leerzeichen teilen
                k = line.rfind(" ", size - 150, size)
                k = k if k > 0 else size
                units.append(line[:k])
                line = line[k:].strip()
            if line:
                units.append(line)
        head, title, i = "", "", 0
        while i < len(units):
            j, n = i, 0
            while j < len(units) and (n + len(units[j]) <= size or j == i):
                n += len(units[j]) + 1
                j += 1
            body = "\n".join(units[i:j])
            pre = [x for x in (title, head) if x and x not in body] if re.search(r"\d\.\d+e[+-]\d\d|\bNaN\b", body) else []
            piece = "\n".join(pre + [body])
            key = re.sub(r"\W+", "", body.lower())
            if len(body) > 60 and key not in seen:
                seen.add(key)
                chunks.append({"file": name, "text": piece})
            for u in units[i:j]:                                    # letzte Ueberschrift und Kopfzeile merken
                if _DATES.search(u + " "):
                    head = u
                elif u.endswith(":") and len(u) < 80:
                    title, head = u, ""
            if j >= len(units):
                break
            back, n = j, 0                                          # Ueberlappung: letzte Zeilen wiederholen
            while back - 1 > i and n + len(units[back - 1]) <= overlap:
                back -= 1
                n += len(units[back]) + 1
            i = back
    return chunks


def _words(s):
    return [w for w in re.findall(r"[a-z][a-z&'-]{2,}", str(s).lower()) if w not in STOP]


class Index:
    """Einfache Suche ohne Modell: seltene gemeinsame Woerter zaehlen mehr, ein Zahlentreffer gibt einen Aufschlag."""

    def __init__(self, chunks):
        self.chunks = chunks
        self.sets = [set(_words(c["text"])) for c in chunks]
        df = {}
        for s in self.sets:
            for w in s:
                df[w] = df.get(w, 0) + 1
        n = max(len(chunks), 1)
        self.idf = {w: math.log(1 + n / d) for w, d in df.items()}

    def top(self, claim, k=6, context=""):
        cw, cn = set(_words(claim)), numbers(claim)
        xw = set(_words(context)) - cw
        scored = []
        for i, c in enumerate(self.chunks):
            s = sum(self.idf.get(w, 0) for w in cw & self.sets[i])
            s += 0.3 * sum(self.idf.get(w, 0) for w in xw & self.sets[i])
            if cn and number_match(cn, c["text"]):
                s = s * 1.6 + 4.0
            if s > 0:
                scored.append((s, i))
        scored.sort(reverse=True)
        out, picked = [], []
        for s, i in scored:                                        # derselbe Text steht oft in mehreren Dateien
            a = self.sets[i]
            if any(len(a & self.sets[j]) > 0.7 * min(len(a), len(self.sets[j])) for j in picked):
                continue
            picked.append(i)
            out.append(self.chunks[i])
            if len(out) == k:
                break
        return out


# --------------------------------------------------------------------------- Urteil und Pruefung des Zitats
def _norm(s):
    s = str(s or "").replace("’", "'").replace("“", '"').replace("”", '"').replace("–", "-")
    return re.sub(r"\s+", " ", s).strip().lower()


def verify(claim, answer, passages):
    """Pruefung per Code: Zitat woertlich in der genannten Textstelle? Zahl der Aussage im Zitat?"""
    v = str(answer.get("verdict") or "").lower().strip()
    v = v if v in VERDICTS else "not_found"
    quote = str(answer.get("quote") or "").strip().strip('"').strip("…. ")
    try:
        pi = int(answer.get("passage") or 0)
    except (TypeError, ValueError):
        pi = 0
    res = {"model_verdict": v, "verdict": v, "quote": quote, "passage": pi, "file": None, "quote_ok": None,
           "number_ok": None, "reason": str(answer.get("reason") or "")[:200],
           "calculation": str(answer.get("calculation") or "")[:200]}
    if v in ("not_found", "opinion"):
        return res
    hit = None
    if len(quote) >= 15:
        order = ([pi - 1] if 1 <= pi <= len(passages) else []) + [i for i in range(len(passages)) if i != pi - 1]
        for i in order:
            if _norm(quote) in _norm(passages[i]["text"]):
                hit = i
                break
    res["quote_ok"] = hit is not None
    if hit is None:
        res["verdict"] = "unproven"                                  # Urteil ohne echtes Zitat zaehlt nicht
        return res
    res["passage"], res["file"] = hit + 1, passages[hit]["file"]
    if len(set(_words(claim)) & set(_words(quote))) < 2 and not numbers(quote):
        res["verdict"] = "unproven"                                  # Zitat echt, hat aber nichts mit der Aussage zu tun
        return res
    cn = numbers(claim)
    if v == "supported" and cn:
        res["number_ok"] = number_match(cn, quote)
        if not res["number_ok"]:
            res["verdict"] = "unproven"                              # Zitat echt, enthaelt aber die Zahl nicht
        else:                                                        # jede Zahl der Aussage muss in den Textstellen stehen
            miss = numbers_missing(cn, " ".join(p["text"] for p in passages))
            if miss:
                res["verdict"], res["missing"] = "partial", miss
    elif v == "supported_derived":
        res["number_ok"] = len(numbers(quote)) >= 1 and bool(res["calculation"])
        if not res["number_ok"]:
            res["verdict"] = "unproven"
    return res


def audit_claim(claim, index, ask, k=6, context=""):
    """Eine Aussage pruefen. ask(prompt) -> (dict, Kosten). Rueckgabe: Ergebnis-dict."""
    ps = index.top(claim, k=k, context=context)
    if not ps:
        return {"claim": claim, "verdict": "not_found", "model_verdict": None, "quote": "", "passage": 0, "file": None,
                "quote_ok": None, "number_ok": None, "reason": "no passage shares words or figures with the claim",
                "calculation": "", "cost": 0.0, "passages": []}
    block = "\n\n".join(f"[{i}] ({p['file']})\n{p['text']}" for i, p in enumerate(ps, 1))
    try:
        ctx = (f"\nSENTENCE BEFORE IT IN THE REPORT (only to resolve what the claim refers to; do not judge it)\n"
               f"{context}\n") if context else ""
        ans, cost = ask(PROMPT.format(claim=claim, context=ctx, passages=block))
    except Exception as ex:
        return {"claim": claim, "verdict": "error", "model_verdict": None, "quote": "", "passage": 0, "file": None,
                "quote_ok": None, "number_ok": None, "reason": str(ex)[:160], "calculation": "", "cost": 0.0,
                "passages": [p["file"] for p in ps]}
    res = verify(claim, ans if isinstance(ans, dict) else {}, ps)
    res.update({"claim": claim, "cost": cost or 0.0, "passages": [p["file"] for p in ps]})
    return res


# --------------------------------------------------------------------------- Pruefung des Auditors
def falsify(claim, rng):
    """Eine Zahl der Aussage um 10 bis 50 % veraendern (gleiche Schreibweise). None, wenn keine geeignete Zahl."""
    ms = [m for m in re.finditer(r"\d[\d,]*\.?\d*", claim)
          if not re.fullmatch(r"(19|20)\d\d", m.group(0)) and float(m.group(0).replace(",", "") or 0) >= 2
          and not re.match(r"-[KQ]\b", claim[m.end():])            # 10-K, 10-Q, 8-K sind keine Zahlen
          and not re.search(r"(?:\bQ|\bFY)$", claim[:m.start()])]   # Q3, FY2026
    if not ms:
        return None
    m = rng.choice(ms)
    raw = m.group(0)
    val = float(raw.replace(",", ""))
    dec = len(raw.split(".")[1]) if "." in raw else 0
    for _ in range(20):
        f = rng.uniform(0.5, 0.9) if rng.random() < 0.5 else rng.uniform(1.1, 1.5)
        new = f"{val * f:,.{dec}f}" if "," in raw else f"{val * f:.{dec}f}"
        if new != raw:
            return claim[:m.start()] + new + claim[m.end():]
    return None


def summarize(rows):
    n = len(rows)
    c = {}
    for r in rows:
        c[r["verdict"]] = c.get(r["verdict"], 0) + 1
    facts = n - c.get("opinion", 0) - c.get("error", 0)
    sup = c.get("supported", 0) + c.get("supported_derived", 0)
    by = {}
    for r in rows:                                                 # je Abschnitt: belegt von pruefbaren Aussagen
        sec = str(r.get("section") or "-").split(".")[0]
        b = by.setdefault(sec, [0, 0])
        if r["verdict"] not in ("opinion", "error"):
            b[1] += 1
            b[0] += r["verdict"] in ("supported", "supported_derived")
    return {"by_section": {k: f"{v[0]}/{v[1]}" for k, v in by.items()},
            "claims": n, **{k: c.get(k, 0) for k in ("supported", "supported_derived", "partial", "contradicted",
                                                    "not_found", "unproven", "opinion", "error")},
            "factual_claims": facts, "supported_share": round(sup / facts, 4) if facts else None,
            "cost": round(sum(r.get("cost") or 0 for r in rows), 4)}


# =============================================================== Audit aus der App (Report Archive, 9.12.)
SEC_PER_CALL = 8.0          # gemessen: 289 Aufrufe in etwa 10 Minuten mit 4 parallelen Aufrufen
USD_PER_CALL = 0.0008       # gemessen: USD 0.20 fuer 240 Saetze
DEFAULT_MODEL = "anthropic/claude-haiku-5.5"


def source_folder(entry):
    """Report-Ordner mit den Quellen eines Archiv-Eintrags, falls sie zu genau diesem Lauf gehoeren (md5 der
    build_args gleich); sonst None, denn ein neuer Lauf ueberschreibt die Quelldateien."""
    from .company_data import current_reports, md5_variants
    for t, kind, args, _ in current_reports():
        if t == entry.get("ticker") and kind == entry.get("kind"):
            try:
                if entry.get("md5") in md5_variants(args):
                    return Path(args).parent
            except OSError:
                pass
    return None


def audit_path(entry, aif):
    """Ergebnisdatei neben der archivierten Kopie des Reports."""
    args = Path(aif) / entry["args"]
    return args.parent / (args.name[: -len("_build_args.json")] + "_audit.json")


def estimate(entry, aif):
    args = Path(aif) / entry["args"]
    n = len(report_claims(json.load(open(args, encoding="utf-8"))))
    return {"sentences": n, "usd": round(n * USD_PER_CALL, 2), "minutes": max(1, round(n * SEC_PER_CALL / 4 / 60))}


def audit_report(entry, aif, ask=None, model=None, workers=4, progress=None):
    """Alle Saetze eines archivierten Annual Reports pruefen und das Ergebnis speichern. ask(prompt)->(dict, Kosten);
    ohne ask wird chat.ask_json mit dem Auditor-Modell benutzt. progress(i, n) wird nach jedem Satz aufgerufen."""
    from concurrent.futures import ThreadPoolExecutor
    folder = source_folder(entry)
    if folder is None:
        raise RuntimeError("The sources of this run are no longer stored; audit works for the latest annual report.")
    src = load_sources(folder)
    if not src:
        raise RuntimeError("No source files in the report folder.")
    idx = Index(chunk_sources(src))
    claims = report_claims(json.load(open(Path(aif) / entry["args"], encoding="utf-8")))
    if ask is None:
        from . import chat
        from . import agent_settings as AS
        model = model or AS.model("auditor", DEFAULT_MODEL)

        def ask(prompt):
            return chat.ask_json([{"role": "user", "content": prompt}], model=model, max_tokens=700, tag="auditor",
                                 require=("verdict",))
    rows, done = [None] * len(claims), [0]

    def one(i):
        c = claims[i]
        r = audit_claim(c["claim"], idx, ask, context=c["context"])
        r["section"] = c["section"]
        rows[i] = r
        done[0] += 1
        if progress:
            try:
                progress(done[0], len(claims))
            except Exception:
                pass

    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        list(ex.map(one, range(len(claims))))
    import time as _t
    out = {"entry": entry.get("id"), "ticker": entry.get("ticker"), "model": model, "run": _t.strftime("%Y-%m-%d %H:%M"),
           "source_folder": folder.name, "summary": summarize(rows), "rows": rows, "labels": {}}
    json.dump(out, open(audit_path(entry, aif), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return out


def load_audit(entry, aif):
    p = audit_path(entry, aif)
    return json.load(open(p, encoding="utf-8")) if p.exists() else None


def save_labels(entry, aif, labels):
    """Urteile von Hand zu den Auditor-Urteilen: {Zeilennummer: 'right'|'wrong'}."""
    d = load_audit(entry, aif)
    if d is None:
        return None
    d["labels"] = {str(k): v for k, v in labels.items() if v in ("right", "wrong")}
    json.dump(d, open(audit_path(entry, aif), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return d


def label_stats(d):
    """Wie oft das Auditor-Urteil von Hand bestaetigt wurde, gesamt und je Urteil."""
    lab = (d or {}).get("labels") or {}
    rows = (d or {}).get("rows") or []
    by = {}
    for k, v in lab.items():
        try:
            verdict = rows[int(k)]["verdict"]
        except (ValueError, IndexError, KeyError):
            continue
        b = by.setdefault(verdict, [0, 0])
        b[1] += 1
        b[0] += v == "right"
    right = sum(b[0] for b in by.values())
    total = sum(b[1] for b in by.values())
    return {"right": right, "total": total, "by_verdict": by}
