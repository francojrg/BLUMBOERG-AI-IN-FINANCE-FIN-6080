"""
Interesting Reads: Entdeckungen fuer den Nutzer - Lese-, Hoer- und Seh-Tipps aus Quellen, denen er noch nicht folgt.

Ablauf (einmal pro Woche oder auf Knopfdruck):
  1. Python sammelt Kandidaten per Google-News-Suche nach laengeren Formaten (Interviews, Podcasts, Analysen,
     Fondsbriefe, Essays) zu den groessten Depotpositionen, zur Watchlist, zu den Depot-Themen des News-Trackers
     und zu den Interessen aus den Einstellungen. Die eigenen Insights-Quellen (Banken, Blogs, Podcasts, YouTube)
     bleiben draussen: die zeigt die App schon unter "Bank research, podcasts and videos".
  2. Ein Modell waehlt daraus 5-7 Empfehlungen und begruendet jede in einem Satz. Es darf nur Kandidaten aus der
     Liste waehlen (Pruefung ueber die Kandidaten-ID), erfindet also keine Links; je Herausgeber hoechstens ein Tipp.
Speicher: research/reads.json (lokal). Kosten: ein Modellaufruf, typischerweise 1-3 Cent.
"""
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from . import agent_settings as _AS  # Prompts/Parameter aus der App (research/agent_settings.json)
from urllib.parse import quote_plus

AIF = Path(__file__).resolve().parents[1]
STORE = AIF / "research" / "reads.json"
MAX_AGE_DAYS = 7
LONGFORM = '(interview OR podcast OR "deep dive" OR analysis OR "investor letter" OR "shareholder letter" OR essay)'
ROUTINE = re.compile(r"(?i)\b(stock (rises|falls|jumps|drops|slips|gains)|shares? (rise|fall|jump|drop|slip)|price target|"
                     r"top (gainers|losers)|stocks to (buy|watch)|trading volume|52-week|premarket|options activity)\b")

PROMPT = """You curate a short weekly discovery list for one private investor: things to read, listen to or watch from
sources they do NOT already follow.

INVESTOR PROFILE
- Interests (in their own words): {interests}
- Portfolio (largest positions first): {holdings}
- Watchlist: {watchlist}
- Sources they already follow and see elsewhere in the app (never pick these): {own}

CANDIDATES (id | type | source | date | title):
{cands}

Pick the {n} candidates this investor would most likely want to spend 10-60 minutes on. Prefer long-form and
original thinking (interviews with management or investors, podcasts, investor letters, industry deep dives, essays)
over routine news, price-move stories and listicles. Cover several of their positions and interests rather than one
topic, pick each publisher at most once, and include at least one podcast or video if a fitting one exists. Use only
ids from the list.

Answer with JSON only:
{{"picks": [{{"id": <id>, "why": "<one sentence in English: why this is worth their time, tied to a position or
interest>", "topic": "<ticker or interest it relates to>"}}]}}"""
DEEP = '(substack OR "write-up" OR "investment thesis" OR "long read")'
SRC_STOP = {"research", "insights", "capital", "markets", "institute", "podcast", "pod", "the", "wealth", "management",
            "global", "bank", "group", "asset", "investment", "investments"}


def _load():
    try:
        return json.load(open(STORE, encoding="utf-8"))
    except Exception:
        return {}


def latest():
    return _load()


def is_due(max_age_days=MAX_AGE_DAYS):
    d = _load()
    return not d.get("created") or d["created"][:10] < (datetime.now() - timedelta(days=max_age_days)).date().isoformat()


def _google(q, days=30, n=12):
    import requests
    url = f"https://news.google.com/rss/search?q={quote_plus(q + f' when:{days}d')}&hl=en-US&gl=US&ceid=US:en"
    try:
        root = ET.fromstring(requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"}).content)
    except Exception:
        return []
    out = []
    for it in root.iter("item"):
        t = (it.findtext("title") or "").strip()
        src = it.find("source")
        pub = src.text if src is not None else ""
        if pub and t.endswith(" - " + pub):
            t = t[: -len(pub) - 3]
        try:
            d = datetime.strptime(it.findtext("pubDate")[:25], "%a, %d %b %Y %H:%M:%S").date().isoformat()
        except Exception:
            d = None
        if t and not ROUTINE.search(t):
            out.append({"title": t, "url": it.findtext("link") or "", "source": pub or "Google News", "date": d,
                        "type": "listen" if re.search(r"(?i)podcast|episode", t) else
                        "watch" if re.search(r"(?i)video|watch", t) else "read"})
    return out[:n]


def _yahoo_name(t):
    """Firmenname zu einem Watchlist-Symbol (die Watchlist speichert nur das Symbol); ohne Netz das Symbol."""
    try:
        import yfinance as yf
        i = yf.Ticker(t).info or {}
        return i.get("longName") or i.get("shortName") or t
    except Exception:
        return t


def _profile():
    from .app_backend import load_ui
    from .pipeline import portfolio_positions
    from . import watchlist as wl
    pos = sorted(portfolio_positions(), key=lambda p: -(p.get("weight") or 0))
    hold = [(p["ticker"], p.get("name") or p["ticker"], p.get("weight")) for p in pos if (p.get("weight") or 0) > 0]
    watch = [(w["ticker"], w.get("name") or _yahoo_name(w["ticker"])) for w in wl.load()[:6]]
    return load_ui().get("interests") or "", hold, watch


def _own():
    """Quellen, denen der Nutzer schon folgt (Insights: Banken, Blogs, Podcasts, YouTube): (Namen, Kennwoerter)."""
    from urllib.parse import urlparse
    from . import insights as ins
    names, keys = [], set()
    for src in ins.sources():
        nm = str(src.get("name") or "")
        if nm:
            names.append(nm)
            w = [x for x in re.sub(r"[^a-z0-9 ]", "", nm.lower().replace("-", " ")).split() if x not in SRC_STOP]
            if w:
                keys.add("".join(w[:2]))
        host = re.sub(r"^www\.", "", urlparse(str(src.get("url") or "")).netloc.lower()).split(".")[0]
        if host and host not in ("youtube", "open", "podcasts", "feeds"):
            keys.add(host)
    return names, {k for k in keys if len(k) >= 3}


def _is_own(pub, keys):
    """True, wenn der Herausgeber eine der eigenen Quellen ist (z. B. 'Goldman Sachs' bei 'Goldman Sachs Insights')."""
    flat = re.sub(r"[^a-z0-9]", "", str(pub or "").lower())
    words = re.sub(r"[^a-z0-9 ]", " ", str(pub or "").lower()).split()
    return any((k in flat) if len(k) >= 6 else any(w.startswith(k) for w in words) for k in keys)


def _clean_name(n):
    n = str(n or "")
    if len(n) >= 30 and " " in n:                      # Yahoo schneidet Kurznamen nach 31 Zeichen ab: letztes Wort weg
        n = n.rsplit(" ", 1)[0]
    n = re.split(r"\s+-\s+", n)[0]
    for _ in range(3):
        n = re.sub(r"(?i)[,.]?\s+(inc|incorporated|corp|corporation|company|co|holdings?|limited|ltd|plc|ag|se|n\.?v\.?|"
                   r"s\.?a\.?|class [a-c])\.?$", "", n).strip()
    return re.sub(r"(?i)\.com$", "", n).strip()


def _themes(tickers, n=3):
    """Themen des letzten News-Laufs, die Positionen dieses Depots betreffen (z. B. 'AI capex financing')."""
    try:
        from . import news_tracker as nt
        d = json.load(open(Path(nt.NEWS_DIR) / "signals_latest.json", encoding="utf-8"))
        own = {str(t).upper() for t in tickers}
        return [str(t.get("theme"))[:60] for t in d.get("themes") or []
                if t.get("theme") and own & {str(x).upper() for x in t.get("tickers") or []}][:n]
    except Exception:
        return []


def candidates(max_queries=20):
    """Kandidaten nur aus der Suche: laengere Formate zu Depot, Watchlist, Depot-Themen und Interessen. Quellen, denen
    der Nutzer schon folgt, bleiben draussen (die stehen unter 'Bank research, podcasts and videos'). Nur wenn die
    Suche fast nichts liefert, fuellen deren neueste Beitraege auf."""
    from . import insights as ins
    interests, hold, watch = _profile()
    names, keys = _own()
    top = [x for x in dict.fromkeys(_clean_name(n) for _, n, _ in hold[:8]) if x]
    queries = [f'"{n}" {LONGFORM}' for n in top]
    queries += [f'"{n}" {DEEP}' for n in top[:4]]
    queries += [f'"{_clean_name(n)}" {LONGFORM}' for t, n in watch[:3] if _clean_name(n) and n != t]   # nur mit Firmennamen
    queries += [f'{t} {LONGFORM}' for t in _themes([t for t, _, _ in hold])]
    queries += [f'{t.strip()} {LONGFORM}' for t in re.split(r"[,;\n]", interests) if 0 < len(t.split()) <= 6][:4]
    lists = [[{**x, "origin": "search"} for x in _google(q) if not _is_own(x.get("source"), keys)] for q in queries[:max_queries]]
    out = [l[i] for i in range(max((len(l) for l in lists), default=0)) for l in lists if i < len(l)]   # reihum je Suche
    seen, uniq = set(), []
    for x in out:
        key = re.sub(r"\W+", "", x["title"].lower())[:80]
        if key and key not in seen:
            seen.add(key)
            uniq.append(x)
    if len(uniq) < 8:                                  # Suche nicht erreichbar oder leer: eigene Quellen als Ersatz
        since = (datetime.now(timezone.utc) - timedelta(days=30)).date().isoformat()
        for x in ins.payload(limit=400)["items"]:
            if (x.get("date") or x.get("first_seen") or "") >= since:
                uniq.append({"title": x["title"], "url": x["url"], "source": x["source"],
                             "date": (x.get("date") or "")[:10] or None, "origin": "source",
                             "type": "listen" if x.get("cat") == "media" and "youtube" not in x["url"] else
                             "watch" if "youtube" in x["url"] else "read"})
    return uniq[:160], (interests, hold, watch, names)


def run(model=None, llm=None, n=6):
    """Auswahl erstellen und speichern. Rueckgabe: das gespeicherte Dict."""
    from .chat import call_llm
    cands, (interests, hold, watch, own) = candidates()
    if not cands:
        raise RuntimeError("no candidates found (insight sources and search returned nothing)")
    lines = "\n".join(f"{i} | {c['type']} | {c['source'][:40]} | {c['date'] or '-'} | {c['title'][:160]}"
                      for i, c in enumerate(cands))
    model = model or _AS.model("reads")
    prompt = _AS.get("reads.prompt", PROMPT).format(interests=interests or "(not given)", n=n,
                           holdings=", ".join(f"{t} ({nm}, {w:.0%})" for t, nm, w in hold[:15]) or "(none)",
                           watchlist=", ".join(f"{t} ({nm})" for t, nm in watch[:15]) or "(none)", cands=lines,
                           own=", ".join(own) or "(none)")
    raw, cost = (llm or call_llm)([{"role": "user", "content": prompt}], model=model, max_tokens=1200)
    m = re.search(r"\{.*\}", raw, re.S)
    picks = []
    for p in (json.loads(m.group(0)).get("picks") if m else []) or []:
        try:
            c = cands[int(p.get("id"))]
        except (TypeError, ValueError, IndexError):
            continue                                  # nur echte Kandidaten, keine erfundenen Eintraege
        if c["url"] in {x["url"] for x in picks}:
            continue
        if c.get("origin") == "search" and c["source"] in {x["source"] for x in picks}:
            continue                                  # je Herausgeber hoechstens ein Tipp
        picks.append({**c, "why": str(p.get("why") or "")[:300], "topic": str(p.get("topic") or "")[:40]})
    out = {"created": datetime.now().isoformat(timespec="minutes"), "picks": picks[:n + 1], "n_candidates": len(cands),
           "n_search": sum(1 for c in cands if c.get("origin") == "search"),
           "cost": cost, "model": model}
    STORE.parent.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(STORE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return out
