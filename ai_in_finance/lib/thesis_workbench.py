"""
Thesis Workbench: Thesen mit Status (intact / strengthened / weakened / broken) bearbeiten und mit einem Agenten
klaeren - eigene Erweiterung von BLUMBOERG.

Ablauf
- Karten je These: Text, Status je Quartal (Earnings Review / Thesen-Log), Beleg, Signpost, Meilensteine
  (Thesis Book) und die letzte Entscheidung aus dem Journal. Offen ist eine These, wenn sie weakened oder broken ist
  und seit der letzten Earnings Review noch keine Entscheidung dazu im Journal steht.
- Der Agent bekommt These und Kontext, holt sich weitere Daten selbst ueber Werkzeuge (KPI-Historie, Quarter
  Records, Earnings Review, Annual Report, News, Bewertung, Prognosemodell, Suche im eigenen Research,
  Positionsgewicht) und schlaegt am Ende Aktionen vor.
- Aktionen: These beibehalten, ueberarbeiten, streichen, neue These, Positionsentscheidung, Prognosemodell anpassen,
  Analyse neu starten. Standard: der Nutzer bestaetigt per Klick; mit "auto" wendet der Agent sie selbst an.
  Jede Aktion landet im Journal; ueberarbeitete und gestrichene Thesen bekommt die naechste Earnings Review mit
  (baseline_note, in earnings_reviewer.get_annual_report_baseline eingehaengt).
- Sind alle offenen Thesen einer Firma entschieden, wird der Handlungsbedarf im Brief als erledigt markiert
  (action_state, mit Notiz fuer den Brief-Agenten).

Ablage: research/thesis_workbench/<TICKER>.json (Chats je These, Journal, Einstellung "auto");
Aenderungen an Thesen direkt im Thesis Book (reports/thesis_books/<TICKER>.json, alte Fassung bleibt in "history").
"""
import json
import re
from datetime import date, datetime
from pathlib import Path

from . import agent_settings as _AS

AIF = Path(__file__).resolve().parents[1]
STORE = AIF / "research" / "thesis_workbench"
OPEN = ("weakened", "broken")
MAX_TOOL_ROUNDS = 5
ACTION_TYPES = ("keep", "revise", "retire", "add", "decision", "model", "rerun")


# --------------------------------------------------------------------------------------------- Ablage
def _path(t):
    return STORE / f"{t.upper()}.json"


def load(t):
    try:
        d = json.load(open(_path(t), encoding="utf-8"))
    except Exception:
        d = {}
    d.setdefault("chats", {})
    d.setdefault("journal", [])
    d.setdefault("auto", False)
    return d


def save(t, d):
    STORE.mkdir(parents=True, exist_ok=True)
    json.dump(d, open(_path(t), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)


def set_auto(t, on):
    d = load(t)
    d["auto"] = bool(on)
    save(t, d)


def _norm(s):
    return re.sub(r"\s+", " ", re.sub(r"^T\d+:\s*", "", str(s or ""))).strip()[:60].lower()


# ----------------------------------------------------------------------------------------------- Karten
def _last_review_date(t):
    from .company_data import load_index
    es = [e for e in load_index() if e["ticker"] == t and e["kind"] == "earnings"]
    return max((e["date"] for e in es), default=None)


def cards(t, payload=None):
    """Thesen-Karten fuer die Firmenseite (Reihenfolge wie im Thesis Book)."""
    from . import thesis_tracker as tt
    t = t.upper()
    if payload is None:
        from .company_data import company_payload
        payload = company_payload(t)
    rows = payload.get("theses") or []
    book = tt.load_book(t) or {}
    wb = load(t)
    rev_date = _last_review_date(t)
    bk = book.get("theses") or []
    match = _match(rows, bk)                                  # Zeile -> Index im Thesis Book
    inv = {bi: ri for ri, bi in match.items()}
    out = []
    for i, th in enumerate(bk):
        tid = th.get("id") or f"T{i + 1}"
        out.append(_card(tid, th, rows[inv[i]] if i in inv else None, wb, rev_date))
    for j, r in enumerate(rows):                              # Thesen ohne Gegenstueck im Thesis Book
        if j in match:
            continue
        tid = f"T{len(out) + 1}"
        out.append(_card(tid, {"id": tid, "thesis": re.sub(r"^T\d+:\s*", "", r.get("thesis") or "")}, r, wb, rev_date))
    return out


def _words(s):
    stop = {"that", "this", "with", "from", "than", "into", "over", "under", "above", "below", "while", "will", "stays",
            "keeps", "remain", "remains", "fy2025", "fy2026", "fy2027", "2025", "2026", "2027", "their", "which"}
    return {w[:5] for w in re.findall(r"[a-z]{4,}", str(s or "").lower()) if w not in stop}


def _match(rows, bk):
    """Thesen aus der Earnings Review den Thesen im Thesis Book zuordnen: erst nach Wortaehnlichkeit (auch mit
    frueheren Fassungen), dann nach Nummer (T1, T2 ...). Die Review formuliert Thesen oft neu."""
    texts = [[_words(th.get("thesis"))] + [_words(h.get("thesis")) for h in th.get("history") or []] for th in bk]
    pairs = []
    for ri, r in enumerate(rows):
        w = _words(re.sub(r"^T\d+:\s*", "", r.get("thesis") or ""))
        for bi, ws in enumerate(texts):
            sc = max((len(w & x) / len(w | x) if w | x else 0) for x in ws)
            if _norm(r.get("thesis")) in [_norm(bk[bi].get("thesis"))] + [_norm(h.get("thesis")) for h in bk[bi].get("history") or []]:
                sc = 1.0
            pairs.append((sc, ri, bi))
    out, used = {}, set()
    for sc, ri, bi in sorted(pairs, reverse=True):
        if sc < 0.12 or ri in out or bi in used:
            continue
        out[ri] = bi
        used.add(bi)
    for ri, r in enumerate(rows):                             # Rest nach Nummer
        if ri in out:
            continue
        m = re.match(r"^T(\d+)", str(r.get("thesis") or ""))
        bi = int(m.group(1)) - 1 if m else ri
        if 0 <= bi < len(bk) and bi not in used:
            out[ri] = bi
            used.add(bi)
    free = [bi for bi in range(len(bk)) if bi not in used]   # uebrige Zeilen den uebrigen Thesen zuordnen
    for ri in [ri for ri in range(len(rows)) if ri not in out]:
        if free:
            out[ri] = free.pop(0)
    return out


def _card(tid, th, r, wb, rev_date):
    r = r or {}
    status = "retired" if th.get("retired") else (r.get("status") or "baseline")
    if th.get("revised") and status in OPEN and (not rev_date or th["revised"] >= rev_date):
        status = "revised"                                    # Status bezog sich auf die alte Fassung
    jr = [j for j in wb["journal"] if j.get("tid") == tid]
    last = jr[-1] if jr else None
    decided = bool(last and (not rev_date or last.get("date", "") >= rev_date))
    return {"id": tid, "thesis": th.get("thesis") or "", "short": th.get("short") or "", "status": status,
            "statuses": r.get("statuses") or {}, "evidence": r.get("evidence") or "", "baseline": r.get("baseline") or "",
            "signpost": th.get("signpost") or r.get("signpost") or "", "milestones": th.get("milestones") or [],
            "history": th.get("history") or [], "revised": th.get("revised"), "retired": th.get("retired"),
            "added": th.get("added"), "last": last, "open": status in OPEN and not decided,
            "messages": len(wb["chats"].get(tid) or [])}


def open_issues(t, payload=None):
    return [c for c in cards(t, payload) if c["open"]]


# -------------------------------------------------------------------------------------------- Werkzeuge
def _cut(s, n=3500):
    s = str(s or "")
    return s if len(s) <= n else s[:n] + " …(cut)"


def tool_kpi_history(t, **_):
    from . import kpi_history as kh
    rows = []
    for k in kh.history(t, min_points=2)[:14]:
        pts = "; ".join(f"{lab} {v:,.4g}" for lab, v in k["points"][-8:])
        yoy = f" (latest YoY {k['latest_yoy']:+.1%})" if k.get("latest_yoy") is not None else ""
        rows.append(f"- {k['name']} [{k['unit']}]{yoy}: {pts}")
    return "\n".join(rows) or "no KPI history stored"


def tool_quarter_records(t, **_):
    from . import thesis_tracker as tt
    recs = tt.load_records(t)
    try:
        tr = tt.tracker(t)
    except Exception as ex:
        tr = {"error": str(ex)[:120]}
    return _cut(json.dumps({"tracker": tr, "records": recs[-3:]}, ensure_ascii=False, default=str), 4500)


def tool_earnings_review(t, **_):
    from .company_data import load_index
    es = sorted([e for e in load_index() if e["ticker"] == t and e["kind"] == "earnings"], key=lambda e: e["date"])
    if not es:
        return "no earnings review yet"
    e = es[-1]
    try:
        a = json.load(open(AIF / e["args"], encoding="utf-8"))
    except Exception:
        a = {}
    keep = {k: a.get(k) for k in ("headline", "summary", "outlook", "risk_update", "guidance", "theses", "thesis_updates",
                                  "company_kpis", "quarters") if a.get(k)}
    return _cut(f"Earnings review {e['title']} ({e['date']}):\n" + json.dumps(keep, ensure_ascii=False, default=str), 5000)


def tool_annual_report(t, section="investment_theses", **_):
    from .valuation_data import _annual_args
    a = _annual_args(t)
    sec = section if section in a else "investment_theses"
    return _cut(f"Annual report, section {sec}:\n{a.get(sec)}", 4000) if a else "no annual report"


def tool_news(t, days=60, **_):
    from .company_data import company_payload
    p = company_payload(t)
    news = [f"- {n['date']} [{n['dir']}] {n['title']}" for n in (p.get("news") or [])[:20]]
    stories = [f"- {s.get('title')} ({s.get('status')}, since {s.get('since')})" for s in (p.get("stories") or [])[:8]]
    return "News:\n" + ("\n".join(news) or "none") + "\nStories:\n" + ("\n".join(stories) or "none")


def tool_valuation(t, **_):
    from .valuation_data import payload
    d = payload(t) or {}
    rd, irr, cons = d.get("rdcf") or {}, d.get("irr") or {}, d.get("consensus") or {}
    return _cut(json.dumps({"reverse_dcf": {k: rd.get(k) for k in ("ev", "rev0", "m0", "m_target", "wacc", "implied_g",
                                                                   "hist_cagr3")},
                            "implied_irr": {k: v for k, v in irr.items() if not isinstance(v, (list, dict))},
                            "consensus": cons.get("years"), "ai_case": d.get("case")}, default=str))


def tool_model(t, **_):
    from . import forward_model as fm
    o = fm.latest(t)
    if not o:
        return "no forecast model yet (action 'model' would build one with defaults)"
    base = o["scen"]["base"]["rows"]
    return _cut(json.dumps({
        "price": o["actuals"].get("price"), "price_target": o.get("pt"), "rating": o.get("rating"),
        "expected_return": o.get("ret"), "scenario_targets": {s: o["scen"][s]["pt"] for s in o["scen"]},
        "base_drivers": o["drivers"]["base"], "bear_drivers": o["drivers"]["bear"],
        "base_rows": [{k: r[k] for k in ("fy", "rev", "growth", "margin", "eps", "ufcf")} for r in base],
        "consensus": o["actuals"].get("cons")}, default=str))


def tool_search(t, query="", **_):
    from . import chat
    hits = chat.retrieve(f"{query} {t}", k=6, focus=[t], max_chars=5000)
    return "\n\n".join(f"[{h['label']}]\n{h['text'][:900]}" for h in hits) or "nothing found"


def tool_position(t, **_):
    try:
        from .pipeline import portfolio_positions
        pos = portfolio_positions() or []
    except Exception:
        pos = []
    tot = sum(float(p.get("value_eur") or 0) for p in pos) or None
    p = next((x for x in pos if str(x.get("ticker", "")).upper() == t), None)
    if not p:
        return f"{t} is not in the active portfolio (watchlist or not held)"
    w = p.get("weight") or (float(p.get("value_eur") or 0) / tot if tot else None)
    return f"{t} weight in the portfolio: {w:.1%}" if w is not None else f"{t} is held; weight unknown"


TOOLS = {"kpi_history": (tool_kpi_history, "company KPIs by quarter from the earnings reviews"),
         "quarter_records": (tool_quarter_records, "milestone tracker and the latest quarter records"),
         "earnings_review": (tool_earnings_review, "latest earnings review: headline, outlook, thesis statuses, KPIs"),
         "annual_report": (tool_annual_report, "one section of the annual report; args: section = investment_theses | "
                           "investment_summary | operating_results | market_position | risk_assessment | "
                           "competitors_analysis"),
         "news": (tool_news, "company news and news stories of the last weeks"),
         "valuation": (tool_valuation, "reverse DCF (growth implied by the price), implied return, consensus"),
         "model": (tool_model, "own forecast model: price target, scenarios, drivers, EPS"),
         "search": (tool_search, "full-text search in all own research (reports, briefs, news); args: query"),
         "position": (tool_position, "weight of the stock in the active portfolio")}


# ---------------------------------------------------------------------------------------------- Agent
PROMPT = """ROLE
You are the analyst who owns the investment theses on {t} ({name}) in a private investor's research app. The
investor wants to work through thesis {tid}, currently "{status}". Diagnose what happened, discuss it honestly and
help resolve it. Be direct: say when a thesis is dead, and when a scare is only noise. Answer in the language the
investor writes in (default English).

[[INVESTOR_PROFILE]]

INPUTS
THESIS {tid}: {thesis}
Signpost: {signpost}
Milestones: {milestones}
Status by quarter: {statuses}
Evidence from the latest earnings review: {evidence}
Evidence at the annual report: {baseline}
Earlier decisions on this thesis: {journal}
Other theses on {t}: {others}

JUDGEMENT
[[STATUS_SCALE]]
- First answer: a diagnosis - what exactly broke or weakened, is it temporary or structural, what the numbers say,
  what it means for the position.
- Propose actions only when they follow from the discussion. Prefer revising a thesis over keeping a wording that
  can no longer be met; retire a thesis only when its core claim is gone.

RULES
[[COMMON_RULES]]
- Base every number on the inputs or on tool results; never invent figures.
- Plain text, short paragraphs, no headings."""

# Werkzeug- und Aktionsprotokoll (gesperrt: der Code liest genau dieses Format)
PROTOCOL = """TOOLS - you decide which data you need. To call tools, reply with ONLY tool lines, one per line, e.g.
TOOL: {"name": "kpi_history"}
TOOL: {"name": "search", "args": {"query": "capex guidance 2027"}}
You then get the results and can call more tools or answer. Available:
<<TOOLS>>

ACTIONS - when a resolution is clear, add as the LAST line of your answer: ACTIONS: followed by a JSON list (1-4
items) from:
- {"type": "keep", "note": "<why the thesis still holds>", "review_after": "<event, e.g. Q4 results>"}
- {"type": "revise", "text": "<new thesis>", "signpost": "<what would confirm it>", "milestones": [{"kpi": "<KPI name as in the KPI history>", "op": ">=|<=|>|<", "threshold": <number>, "unit": "<% or USD mn ...>", "text": "<short>"}], "note": "<why>"}
- {"type": "retire", "note": "<why the thesis is dropped>"}
- {"type": "add", "text": "<new thesis>", "signpost": "...", "milestones": [...], "note": "<why>"}
- {"type": "decision", "action": "hold|add|reduce|sell", "note": "<reason and size, e.g. reduce to 3%>"}
- {"type": "model", "changes": {"growth": [5 decimals], "margin": [5 decimals], "capex_pct": [5 decimals], "exit_pe": <number>}, "use_bear_as_base": false, "note": "<why>"}  (only the keys you want to change)
- {"type": "rerun", "step": "quarter_review|earnings_review|annual_report", "note": "<why fresh analysis is needed>"}
The investor confirms actions (or they are applied directly if the investor allowed it). Never claim an action was
carried out - the app reports that."""


def _context(t, tid, cs):
    c = next(x for x in cs if x["id"] == tid)
    wb = load(t)
    jr = [f"{j['date']}: {j['type']} - {j.get('summary', '')}" for j in wb["journal"] if j.get("tid") == tid][-5:]
    ms = "; ".join(m.get("text") or f"{m.get('kpi')} {m.get('op')} {m.get('threshold')}" for m in c["milestones"]) or "none"
    others = "; ".join(f"{x['id']} [{x['status']}] {x['thesis'][:110]}" for x in cs if x["id"] != tid) or "none"
    try:
        from .company_data import companies
        name = next((c.get("name") for c in companies() if c["t"] == t and c.get("name")), t)
    except Exception:
        name = t
    tools = "\n".join(f"- {k}: {v[1]}" for k, v in TOOLS.items())
    st = ", ".join(f"{q}: {s}" for q, s in (c["statuses"] or {}).items()) or c["status"]
    return _AS.get("workbench.prompt", PROMPT).format(
        t=t, name=name, tid=tid, status=c["status"], thesis=c["thesis"], signpost=c["signpost"] or "n/a",
        milestones=ms, statuses=st, evidence=c["evidence"] or "n/a", baseline=c["baseline"] or "n/a",
        journal="; ".join(jr) or "none", others=others) + "\n\n" + PROTOCOL.replace("<<TOOLS>>", tools)


def _tool_calls(text):
    out = []
    for line in (text or "").splitlines():
        m = re.match(r"^\s*\**TOOL:?\**\s*(\{.*\})\s*$", line)
        if m:
            try:
                j = json.loads(m.group(1))
                if j.get("name") in TOOLS:
                    out.append(j)
            except Exception:
                pass
    return out


def _actions(text):
    keep, acts = [], []
    for line in (text or "").splitlines():
        m = re.match(r"^\s*\**ACTIONS:?\**\s*(\[.*\])\s*$", line)
        if m:
            try:
                acts = [a for a in json.loads(m.group(1)) if isinstance(a, dict) and a.get("type") in ACTION_TYPES]
            except Exception:
                pass
            continue
        if not re.match(r"^\s*\**TOOL:", line):
            keep.append(line)
    return "\n".join(keep).strip(), acts[:4]


def ask(t, tid, message=None, model=None, llm=None, payload=None):
    """Eine Runde im Gespraech zu These tid. message=None startet mit der Diagnose. Rueckgabe: neue Agent-Nachricht."""
    from .chat import call_llm
    t = t.upper()
    cs = cards(t, payload)
    if not any(c["id"] == tid for c in cs):
        raise RuntimeError(f"thesis {tid} not found")
    wb = load(t)
    hist = wb["chats"].setdefault(tid, [])
    if message:
        hist.append({"role": "user", "content": message, "ts": datetime.now().isoformat(timespec="minutes")})
    msgs = [{"role": "system", "content": _context(t, tid, cs)}]
    for m in hist[-14:]:
        msgs.append({"role": m["role"], "content": m["content"] + (
            "\n[actions proposed: " + json.dumps(m["actions"], ensure_ascii=False) + "]" if m.get("actions") else "")})
    if not message and not hist:
        msgs.append({"role": "user", "content": "Diagnose this thesis. Pull the data you need first."})
    model = model or _AS.model("workbench")
    used, cost = [], 0.0
    text = ""
    for _ in range(MAX_TOOL_ROUNDS + 1):
        text, c = (llm or call_llm)(msgs, model=model, max_tokens=1400)
        cost += c or 0.0
        calls = _tool_calls(text)
        if not calls or len(used) >= 12:
            break
        res = []
        for call in calls[:4]:
            name = call["name"]
            try:
                r = TOOLS[name][0](t, **(call.get("args") or {}))
            except Exception as ex:
                r = f"tool error: {ex}"
            used.append(name + (f" ({call['args'].get('query') or call['args'].get('section')})" if call.get("args") else ""))
            res.append(f"RESULT {name}:\n{r}")
        msgs.append({"role": "assistant", "content": text})
        msgs.append({"role": "user", "content": "\n\n".join(res) + "\n\nContinue: call more tools or answer."})
    answer, acts = _actions(text)
    if not answer and calls:
        answer = "I could not finish the analysis within the tool budget. Ask again or narrow the question."
    msg = {"role": "assistant", "content": answer, "actions": acts, "tools": used,
           "ts": datetime.now().isoformat(timespec="minutes"), "cost": round(cost, 5)}
    wb = load(t)                                              # erneut laden (parallel geaenderte Journale)
    wb["chats"].setdefault(tid, [])
    if message:
        wb["chats"][tid].append(hist[-1])
    wb["chats"][tid].append(msg)
    save(t, wb)
    _log_cost(t, cost, model)
    if wb.get("auto"):
        msg["applied"] = [apply(t, tid, a, by="agent") for a in acts]
        wb = load(t)
        wb["chats"][tid][-1]["applied"] = msg["applied"]
        save(t, wb)
    return msg


def _log_cost(t, cost, model):
    try:
        from .thesis_tracker import _log_cost as lc
        lc(f"thesis workbench {t}", cost, model)
    except Exception:
        pass


def reset_chat(t, tid):
    wb = load(t)
    wb["chats"].pop(tid, None)
    save(t, wb)


# --------------------------------------------------------------------------------------------- Aktionen
def _milestones(ms):
    out = []
    for m in ms or []:
        if not isinstance(m, dict) or not m.get("kpi"):
            continue
        try:
            thr = float(m.get("threshold"))
        except (TypeError, ValueError):
            continue
        op = m.get("op") if m.get("op") in (">=", "<=", ">", "<") else ">="
        out.append({"kpi": str(m["kpi"])[:80], "measure": m.get("measure") or "level", "op": op, "threshold": thr,
                    "unit": str(m.get("unit") or "")[:20],
                    "text": str(m.get("text") or f"{m['kpi']} {op} {thr:g}{m.get('unit') or ''}")[:140]})
    return out


def describe(a):
    """Kurztext einer Aktion fuer Karte und Journal."""
    ty = a.get("type")
    if ty == "keep":
        return "Keep thesis" + (f" – review after {a['review_after']}" if a.get("review_after") else "")
    if ty == "revise":
        return f"Revise thesis: “{str(a.get('text', ''))[:160]}”" + (f" · {len(a.get('milestones') or [])} milestones" if a.get("milestones") else "")
    if ty == "retire":
        return "Retire thesis"
    if ty == "add":
        return f"New thesis: “{str(a.get('text', ''))[:160]}”"
    if ty == "decision":
        return f"Position decision: {str(a.get('action', 'hold')).upper()}"
    if ty == "model":
        ch = a.get("changes") or {}
        return "Update forecast model: " + ("bear case becomes base case" if a.get("use_bear_as_base") else
                                           ", ".join(ch) or "recalculate")
    if ty == "rerun":
        return f"Run {str(a.get('step', '')).replace('_', ' ')} again"
    return ty


def apply(t, tid, a, by="user"):
    """Aktion ausfuehren und im Journal festhalten. Rueckgabe {"ok", "summary", "run"?}."""
    from . import thesis_tracker as tt
    t = t.upper()
    ty = a.get("type")
    today = date.today().isoformat()
    res = {"ok": True, "summary": describe(a)}
    book = tt.load_book(t)
    bp = tt.book_path(t)
    th = next((x for x in (book or {}).get("theses") or [] if x.get("id") == tid), None)
    if ty in ("revise", "retire") and th is None:
        if book is None or not str(a.get("text") or "") and ty == "revise":
            return {"ok": False, "summary": "no thesis book for this company yet – build it first (Quarter Records)"}
        book.setdefault("theses", []).append({"id": tid, "thesis": next((c["thesis"] for c in cards(t) if c["id"] == tid), "")})
        th = book["theses"][-1]
    if ty == "revise":
        th.setdefault("history", []).append({k: th.get(k) for k in ("thesis", "signpost", "milestones", "short")} | {"until": today})
        th["thesis"] = str(a.get("text") or th.get("thesis"))[:600]
        th["signpost"] = str(a.get("signpost") or th.get("signpost") or "")[:400]
        ms = _milestones(a.get("milestones"))
        if ms:
            th["milestones"] = ms
        th["short"] = th["thesis"][:70]
        th["revised"] = today
        th.pop("retired", None)
        json.dump(book, open(bp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    elif ty == "retire":
        th["retired"] = today
        th["retired_note"] = str(a.get("note") or "")[:400]
        json.dump(book, open(bp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    elif ty == "add":
        if book is None:
            return {"ok": False, "summary": "no thesis book for this company yet – build it first (Quarter Records)"}
        ids = [int(re.sub(r"\D", "", x.get("id") or "0") or 0) for x in book.get("theses") or []]
        new = {"id": f"T{max(ids, default=0) + 1}", "thesis": str(a.get("text") or "")[:600],
               "signpost": str(a.get("signpost") or "")[:400], "milestones": _milestones(a.get("milestones")),
               "short": str(a.get("text") or "")[:70], "added": today}
        book.setdefault("theses", []).append(new)
        json.dump(book, open(bp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        res["summary"] += f" ({new['id']})"
    elif ty == "model":
        from . import forward_model as fm
        o = fm.latest(t)
        if not o:
            try:
                o = fm.run(t, trigger=f"thesis workbench {tid}", use_ai=False)
            except Exception as ex:
                return {"ok": False, "summary": f"model not built: {ex}"}
        old_pt = o.get("pt")
        drv = o["drivers"]
        nb = dict(drv["bear"] if a.get("use_bear_as_base") else drv["base"])
        ch = a.get("changes") or {}
        for k, lo, hi in (("growth", -0.3, 0.8), ("margin", -0.5, 0.8), ("capex_pct", 0.0, 0.7), ("da_pct", 0.0, 0.5)):
            v = fm._vec(ch.get(k))
            if v:
                nb[k] = [round(min(max(x, lo), hi), 4) for x in v]
        if fm._num(ch.get("exit_pe")):
            nb["exit_pe"] = round(min(max(float(ch["exit_pe"]), 4.0), 80.0), 1)
        if fm._num(ch.get("wacc")):
            nb["wacc"] = round(min(max(float(ch["wacc"]), 0.05), 0.16), 4)
        new = fm.recalc(t, fm.rebase(drv, nb), trigger=f"thesis workbench {tid}")
        res["summary"] += f" – price target {old_pt:,.0f} → {new['pt']:,.0f}, rating {new['rating']}"
    elif ty == "rerun":
        step = a.get("step") if a.get("step") in ("quarter_review", "earnings_review", "annual_report") else "quarter_review"
        res["run"] = step
    entry = {"date": today, "ts": datetime.now().isoformat(timespec="minutes"), "tid": tid, "type": ty, "by": by,
             "summary": res["summary"], "note": str(a.get("note") or "")[:500], "action": a,
             "status": next((c["status"] for c in cards(t) if c["id"] == tid), None) if ty != "add" else "new"}
    if ty == "decision":
        entry["decision"] = str(a.get("action") or "hold").lower()
    wb = load(t)
    wb["journal"].append(entry)
    save(t, wb)
    _sync_brief(t)
    return res


def _sync_brief(t):
    """Keine offenen Thesen mehr -> Handlungsbedarf im Brief als erledigt markieren (mit Notiz fuer den Brief-Agenten)."""
    try:
        if open_issues(t):
            return
        from . import action_state as acs
        from .app_backend import latest_brief
        data, _ = latest_brief()
        trig = next((p.get("triggers") for p in (data or {}).get("positions", []) if p["ticker"].upper() == t), None)
        if not trig or not any("thesis" in str(x.get("code") or x.get("text") or "").lower() for x in trig):
            return
        last = [j for j in load(t)["journal"] if j["date"] == date.today().isoformat()]
        note = "; ".join(f"{j['tid']}: {j['summary']}" for j in last)[:280]
        acs.set_state(t, trig, "done", f"Thesis workbench: {note}")
    except Exception:
        pass


def baseline_note(t):
    """Fuer die naechste Earnings Review: Entscheidungen des Investors zu den Thesen (Text, leer wenn keine)."""
    from . import thesis_tracker as tt
    book = tt.load_book(t.upper()) or {}
    lines = []
    for th in book.get("theses") or []:
        if th.get("retired"):
            lines.append(f"- {th.get('id')} RETIRED by the investor on {th['retired']}: {th.get('thesis', '')[:200]} "
                         f"(reason: {th.get('retired_note', '')[:200]}) - do not check it any more.")
        elif th.get("revised"):
            lines.append(f"- {th.get('id')} REVISED on {th['revised']}; check this wording instead of the original: "
                         f"{th['thesis']} | signpost: {th.get('signpost', '')}")
        elif th.get("added"):
            lines.append(f"- {th.get('id')} ADDED on {th['added']}: {th['thesis']} | signpost: {th.get('signpost', '')}")
    for j in load(t)["journal"][-8:]:
        if j["type"] in ("keep", "decision"):
            lines.append(f"- {j['date']} {j['tid']}: {j['summary']}" + (f" - {j['note'][:200]}" if j.get("note") else ""))
    if not lines:
        return ""
    return ("\n\nINVESTOR DECISIONS FROM THE THESIS WORKBENCH (these override the annual report wording where they "
            "differ; report the status of revised and added theses, skip retired ones):\n" + "\n".join(lines))
