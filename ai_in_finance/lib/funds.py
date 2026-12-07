"""
Funds: Fonds, denen man folgt.

1. 13F-Meldungen direkt von SEC EDGAR (kostenlos, kein Sprachmodell): Positionen des letzten Quartals je Fonds,
   Veraenderung zum Vorquartal (neu, aufgestockt, reduziert, verkauft) und der Abgleich mit Depot und Watchlist.
   Grenzen: nur quartalsweise, bis zu 45 Tage verspaetet, nur US-gelistete Long-Positionen (keine Shorts, keine
   europaeischen Aktien, Optionen werden nicht mitgezaehlt).
2. Investor Letters: neue Briefe auf den Seiten der Fonds finden (PDF oder Artikel), lokal ablegen, einmal vom
   Sprachmodell zusammenfassen lassen (eigene Worte, keine Zitate) und pruefen, welche genannten Firmen wirklich im
   Text stehen. Briefe lassen sich auch per Link oder Datei von Hand hinzufuegen.

Alles liegt lokal unter research/funds (nicht in git): Die Briefe sind urheberrechtlich geschuetzt, die App zeigt
nur die eigene Zusammenfassung und den Link.
"""
import hashlib
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

AIF = Path(__file__).resolve().parents[1]
STORE = AIF / "research" / "funds"
F13 = STORE / "13f"
LETTERS = STORE / "letters"
LIST = STORE / "funds.json"
LINDEX = STORE / "letters.json"
SEC_TICKERS = STORE / "sec_tickers.json"
CUSIPS = STORE / "cusip_map.json"
KEEP_Q = 5                      # Quartale je Fonds im Zwischenspeicher
CHECK_H = 12                    # SEC hoechstens alle 12 Stunden je Fonds neu fragen

# Startliste: konzentrierte, bekannte Fonds. "match" muss im SEC-Namen zur CIK vorkommen (Schutz vor falscher CIK).
NO_PAGE = "no public letters page (letters go to the fund’s investors); add a letter by link or file below"
DEFAULTS = [
    {"id": "valleyforge", "name": "Valley Forge Capital", "manager": "Dev Kantesaria", "cik": 1697868, "match": "VALLEY FORGE",
     "letters_note": NO_PAGE},
    {"id": "tci", "name": "TCI Fund Management", "manager": "Chris Hohn", "cik": 1647251, "match": "TCI",
     "letters_note": NO_PAGE},
    {"id": "pershing", "name": "Pershing Square", "manager": "Bill Ackman", "cik": 1336528, "match": "PERSHING",
     "letters_url": "https://pershingsquareholdings.com/materials/", "reports": True,
     "seeds": [{"title": "Pershing Square Holdings 2025 Annual Report",
                "url": "https://assets.pershingsquareholdings.com/wp-content/uploads/2026/02/18175039/Pershing-Square-Holdings-Ltd.-2025-Annual-Report.pdf"}]},
    {"id": "fundsmith", "name": "Fundsmith", "manager": "Terry Smith", "cik": 1569205, "match": "FUNDSMITH",
     "letters_url": "https://www.fundsmith.eu/documents?r=1",
     "seeds": [{"title": "Fundsmith Equity Fund annual letter 2025",
                "url": "https://www.fundsmith.co.uk/media/4hcfd1pg/2025-fef-annual-letter-web.pdf"},
               {"title": "Fundsmith Equity Fund semi-annual letter 2025",
                "url": "https://www.fundsmith.co.uk/media/bvgden5v/2025-fef-semi-annual-letter-to-shareholders.pdf"}]},
    {"id": "giverny", "name": "Giverny Capital", "manager": "François Rochon", "cik": 1641864, "match": "GIVERNY",
     "letters_url": "https://givernycapital.com/en/letters-to-our-partners/"},
    {"id": "berkshire", "name": "Berkshire Hathaway", "manager": "Warren Buffett, Greg Abel", "cik": 1067983,
     "match": "BERKSHIRE", "letters_url": "https://www.berkshirehathaway.com/letters/letters.html"},
    {"id": "akre", "name": "Akre Capital", "manager": "Akre Capital Management", "cik": 1112520, "match": "AKRE",
     "letters_url": "https://www.akrefund.com/documents-and-forms/"},
    {"id": "greenlight", "name": "Greenlight Capital", "manager": "David Einhorn", "cik": 1489933, "match": "DME",
     "letters_note": NO_PAGE},
    {"id": "thirdpoint", "name": "Third Point", "manager": "Dan Loeb", "cik": 1040273, "match": "THIRD POINT",
     "letters_note": NO_PAGE},
    {"id": "vltava", "name": "Vltava Fund", "manager": "Daniel Gladiš", "cik": None,
     "letters_url": "https://www.vltavafund.com/dopisy-akcionarum"},
    {"id": "oaktree", "name": "Oaktree (memos)", "manager": "Howard Marks", "cik": None,
     "letters_url": "https://www.oaktreecapital.com/insights/memos"},
]

# CUSIP -> Ticker, wo der Namensabgleich mit der SEC-Liste falsch traefe (ADRs, umbenannte Firmen)
FIXED = {"N07059210": "ASML", "874039100": "TSM", "30303M102": "META", "461202103": "INTU", "294429105": "EFX",
         "02079K305": "GOOGL", "02079K107": "GOOG", "084670702": "BRK-B", "084670108": "BRK-A",
         # vom Namensabgleich falsch zugeordnet (Pruefung vom 4.12.2026): GE Aerospace -> GEV, Bank of America -> BBD,
         # Seaport Entertainment -> SPTX
         "369604301": "GE", "060505104": "BAC", "812215200": "SEG",
         # vom Namensabgleich nicht gefunden (abgekuerzte Namen im 13F)
         "674599105": "OXY", "55616P104": "M", "23331A109": "DHI", "48251W104": "KKR", "67103H107": "ORLY",
         "N20944109": "CNH", "571903202": "MAR", "872540109": "TJX", "45168D104": "IDXX", "45780R101": "IBP",
         "254687106": "DIS", "06417N103": "OZK", "866966104": "SUNB", "46090E103": "QQQ", "N3168P101": "FER",
         "136375102": "CNI", "071705107": "BLCO"}
DROP_WORDS = {"INC", "INCORPORATED", "CORP", "CORPORATION", "CO", "COM", "LTD", "LIMITED", "PLC", "NV", "N.V.", "SA",
              "HLDG", "HLDGS", "HOLDING", "HOLDINGS", "GROUP", "THE", "CL", "A", "B", "C", "NEW", "DEL", "&", "AND"}
STATUS = STORE / "status.json"
STALE_DAYS = 120                # 13F aelter als das juengste Quartal der Liste plus diese Tage gilt als veraltet
STATUS_LABEL = {"new": "new position", "added": "added", "reduced": "reduced", "sold": "sold out",
                "unchanged": "unchanged", "held": "held"}


# =============================================================== Ablage
def _load(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return default


def _save(p, d):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "", str(s).lower())[:24] or "fund"


def funds():
    """Startliste plus eigene Fonds, ohne die entfernten; eigene Angaben (z. B. Brief-Seite) ueberschreiben."""
    st = _load(LIST, {}) or {}
    removed, edits = set(st.get("removed") or []), st.get("edits") or {}
    out = [{**f, **edits.get(f["id"], {})} for f in DEFAULTS if f["id"] not in removed]
    out += [{**f, **edits.get(f["id"], {}), "own": True} for f in st.get("own") or []]
    return out


def get(fid):
    return next((f for f in funds() if f["id"] == fid), None)


def add_fund(name, cik=None, letters_url=None, manager=""):
    st = _load(LIST, {}) or {}
    fid = _slug(name)
    if any(f["id"] == fid for f in funds()):
        raise ValueError(f"{name} is already on the list")
    st.setdefault("own", []).append({"id": fid, "name": str(name).strip()[:60], "manager": str(manager).strip()[:60],
                                     "cik": int(cik) if cik else None, "letters_url": (letters_url or "").strip() or None})
    _save(LIST, st)
    return fid


def remove_fund(fid):
    st = _load(LIST, {}) or {}
    if any(f["id"] == fid for f in st.get("own") or []):
        st["own"] = [f for f in st["own"] if f["id"] != fid]
    else:
        st["removed"] = sorted(set(st.get("removed") or []) | {fid})
    _save(LIST, st)


def edit_fund(fid, **kw):
    st = _load(LIST, {}) or {}
    st.setdefault("edits", {}).setdefault(fid, {}).update({k: (v or None) for k, v in kw.items()})
    _save(LIST, st)


def restore_defaults():
    st = _load(LIST, {}) or {}
    st["removed"] = []
    _save(LIST, st)


# =============================================================== SEC EDGAR
def _headers():
    import os
    from .app_backend import register_keys
    register_keys()
    ua = os.environ.get("SEC_USER_AGENT")
    if not ua:
        raise RuntimeError("SEC user agent missing – enter it under Settings")
    return {"User-Agent": ua}


def _sec(url, h, tries=3):
    import requests
    last = None
    for i in range(tries):
        r = requests.get(url, headers=h, timeout=40)
        if r.status_code == 200:
            time.sleep(0.12)                              # SEC erlaubt 10 Abrufe je Sekunde
            return r
        last = r.status_code
        if r.status_code == 404:
            break
        time.sleep(0.8 + i)
    raise RuntimeError(f"SEC answered {last} for {url.rsplit('/', 1)[-1][:60]}")


def filings(cik, h):
    """(Name laut SEC, 13F-HR je Quartal – jeweils die zuletzt eingereichte Fassung), neueste zuletzt."""
    rec = _sec(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json", h).json()
    r = rec["filings"]["recent"]
    best = {}
    rows = [{"form": a, "filed": b, "period": c, "acc": d} for a, b, c, d in
            zip(r["form"], r["filingDate"], r["reportDate"], r["accessionNumber"]) if a in ("13F-HR", "13F-HR/A") and c]
    for f in sorted(rows, key=lambda x: x["filed"]):
        best[f["period"]] = f
    return rec.get("name") or "", [best[k] for k in sorted(best)]


def infotable(cik, acc, h):
    """Zeilen der Infotabelle: je CUSIP Stueck und Wert (nur Aktien; Optionen werden gezaehlt, nicht gefuehrt)."""
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}"
    idx = _sec(f"{base}/index.json", h).json()
    names = [i["name"] for i in idx["directory"]["item"]]
    xmls = [n for n in names if n.lower().endswith(".xml") and "primary_doc" not in n.lower()]
    if not xmls:
        raise RuntimeError(f"no information table in filing {acc}")
    return parse_infotable(_sec(f"{base}/{xmls[0]}", h).content)


def parse_infotable(xml_bytes):
    root = ET.fromstring(xml_bytes)
    agg, n_opt = {}, 0
    for it in root.iter():
        if not it.tag.endswith("infoTable"):
            continue
        g = lambda tag: next((c.text for c in it.iter() if c.tag.endswith(tag)), None)
        if (g("putCall") or "").strip():
            n_opt += 1
            continue
        if (g("sshPrnamtType") or "SH").strip() != "SH":
            continue
        cusip = (g("cusip") or "").strip().upper()
        a = agg.setdefault(cusip, {"cusip": cusip, "name": (g("nameOfIssuer") or "").strip(), "value": 0.0, "shares": 0.0})
        a["value"] += float(g("value") or 0)
        a["shares"] += float(g("sshPrnamt") or 0)
    rows = [r for r in agg.values() if r["shares"] > 0]
    tot = sum(r["value"] for r in rows) or 1.0
    for r in rows:
        r["w"] = r["value"] / tot
    rows.sort(key=lambda r: -r["value"])
    return rows, n_opt


def _norm(name):
    w = re.sub(r"[^A-Z0-9& ]", " ", str(name).upper()).split()
    return [x for x in w if x not in DROP_WORDS]


def _ticker_table(h):
    c = _load(SEC_TICKERS)
    if c and time.time() - c.get("ts", 0) < 7 * 86400:
        return c["rows"]
    sec = _sec("https://www.sec.gov/files/company_tickers.json", h).json().values()
    rows = [[v["ticker"].upper(), v["title"]] for v in sec]
    _save(SEC_TICKERS, {"ts": time.time(), "rows": rows})
    return rows


def map_tickers(rows, table):
    """Ticker je Zeile: feste Zuordnung, gemerkte Zuordnung, sonst bester Namens-Treffer in der SEC-Tickerliste."""
    known = _load(CUSIPS, {}) or {}
    cands = None
    changed = False
    for r in rows:
        c = r["cusip"]
        if c in FIXED:
            r["t"] = FIXED[c]
            continue
        if c in known:
            r["t"] = known[c] or None
            continue
        if cands is None:
            cands = [(t, _norm(title)) for t, title in table or []]
        words = _norm(r["name"])
        best, score = None, 0
        for tic, tw in cands:
            if not tw or not words:
                continue
            k, m = 0, 0.0
            while k < min(len(tw), len(words)) and (tw[k] == words[k] or tw[k].startswith(words[k]) or words[k].startswith(tw[k])):
                m += 1.0 if tw[k] == words[k] else 0.5
                k += 1
            s = (m / max(len(words), 1) - 0.02 * max(0, len(tw) - len(words))
                 + (0.01 if "-" not in tic and "." not in tic else 0))
            if k and s > score:
                best, score = tic, s
        r["t"] = best if best and score >= 0.5 else None
        known[c] = r["t"] or ""
        changed = True
    if changed:
        _save(CUSIPS, known)
    return rows


def refresh_13f(fund, h=None, force=False):
    """13F-Stand eines Fonds aktualisieren (nur neue Quartale werden geladen). Rueckgabe: Zwischenspeicher-Dict."""
    if not fund.get("cik"):
        return None
    p = F13 / f"{int(fund['cik'])}.json"
    c = _load(p, {}) or {}
    if not force and c.get("quarters") and time.time() - c.get("checked", 0) < CHECK_H * 3600:
        return c
    h = h or _headers()
    try:
        name, fs = filings(fund["cik"], h)
        if fund.get("match") and fund["match"].upper() not in name.upper():
            raise RuntimeError(f"CIK {fund['cik']} belongs to “{name}”, not to {fund['name']} – correct it under Manage")
        if not fs:
            raise RuntimeError("no 13F-HR filings found for this CIK")
        table = _ticker_table(h)
        have = {q["acc"]: q for q in c.get("quarters") or []}
        qs = []
        for f in fs[-KEEP_Q:]:
            if f["acc"] in have:
                qs.append(have[f["acc"]])
                continue
            rows, n_opt = infotable(fund["cik"], f["acc"], h)
            qs.append({**f, "rows": map_tickers(rows, table), "n_options": n_opt})
        c = {"cik": int(fund["cik"]), "sec_name": name, "quarters": qs, "checked": time.time(),
             "updated": datetime.now().isoformat(timespec="minutes"), "error": None}
    except Exception as ex:
        c = {**c, "error": str(ex)[:240], "checked": time.time()}
    _save(p, c)
    return c


def find_cik(name, h=None):
    """Fonds per Name bei der SEC suchen (nur 13F-Melder). Rueckgabe: [(cik, name)]."""
    from urllib.parse import quote
    h = h or _headers()
    xml = _sec("https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&type=13F-HR&dateb=&owner=include&count=20"
               f"&output=atom&company={quote(str(name))}", h).text
    out = []
    for e in re.findall(r"<entry>(.*?)</entry>", xml, re.S) or [xml]:
        c = re.search(r"<cik>(\d+)</cik>", e)
        n = re.search(r"<(?:conformed-)?name>([^<]+)<", e) or re.search(r"<title[^>]*>([^<]+)<", e)
        if c and (int(c.group(1)), (n.group(1) if n else "").strip()) not in out:
            out.append((int(c.group(1)), (n.group(1) if n else "").strip()))
    return out[:10]


# =============================================================== Auswertung 13F (ohne Netz)
def _base(t):
    return str(t or "").upper().split(".")[0].replace("-", "")


def _diff(cur, prev):
    P = {r["cusip"]: r for r in (prev or {}).get("rows", [])}
    out = []
    for r in cur["rows"]:
        p = P.pop(r["cusip"], None)
        st, chg, note = ("new", None, "") if prev else ("held", None, "")
        if p:
            ratio = r["shares"] / p["shares"] if p["shares"] else 1.0
            px = (r["value"] / r["shares"]) / (p["value"] / p["shares"]) if p["value"] and r["shares"] and p["shares"] else 1.0
            n = round(ratio) if ratio >= 1 else (round(1 / ratio) if ratio > 0 else 0)
            split = n >= 2 and (abs(ratio - n) < 0.03 * n and abs(px * n - 1) < 0.4 if ratio >= 1
                                else abs(1 / ratio - n) < 0.03 * n and abs(px / n - 1) < 0.4)
            if split:                                        # Aktiensplit, kein Kauf oder Verkauf
                chg, st, note = 0.0, "unchanged", f"share count changed by a {n}:1 split"
            else:
                chg = ratio - 1
                st = "added" if chg > 0.02 else "reduced" if chg < -0.02 else "unchanged"
        out.append({"t": r.get("t"), "name": r["name"], "cusip": r["cusip"], "w": r["w"], "value": r["value"],
                    "shares": r["shares"], "status": st, "chg": chg, "w_prev": p["w"] if p else 0.0, "note": note})
    if prev:
        out += [{"t": p.get("t"), "name": p["name"], "cusip": p["cusip"], "w": 0.0, "value": 0.0, "shares": 0.0,
                 "status": "sold", "chg": -1.0, "w_prev": p["w"], "note": ""} for p in P.values()]
    return out


def snapshot(fund):
    """Letztes Quartal eines Fonds mit Veraenderung zum Vorquartal, aus dem Zwischenspeicher."""
    if not fund.get("cik"):
        return None
    c = _load(F13 / f"{int(fund['cik'])}.json")
    if not c or not c.get("quarters"):
        return {"error": (c or {}).get("error"), "rows": [], "period": None} if c else None
    cur = c["quarters"][-1]
    prev = c["quarters"][-2] if len(c["quarters"]) > 1 else None
    for q in (cur, prev):                                 # feste Zuordnungen auch auf frueher abgelegte Zeilen anwenden
        for r in (q or {}).get("rows") or []:
            if r.get("cusip") in FIXED:
                r["t"] = FIXED[r["cusip"]]
    rows = _diff(cur, prev)
    held = [r for r in rows if r["status"] != "sold"]
    scale = 1000.0 if cur["period"] < "2022-10-01" else 1.0             # frueher in Tausend USD gemeldet
    return {"period": cur["period"], "filed": cur["filed"], "prev_period": prev["period"] if prev else None,
            "acc": cur["acc"], "sec_name": c.get("sec_name"), "updated": c.get("updated"), "error": c.get("error"),
            "rows": rows, "n": len(held), "top5": sum(r["w"] for r in held[:5]), "top10": sum(r["w"] for r in held[:10]),
            "total_usd": sum(r["value"] for r in held) * scale, "scale": scale, "n_options": cur.get("n_options", 0),
            "url": f"https://www.sec.gov/Archives/edgar/data/{c['cik']}/{cur['acc'].replace('-', '')}/"}


def overview(my=(), watch=()):
    """Alles fuer die Seite Funds: Fonds mit Stand, Bewegungen des letzten Quartals, gemeinsame Positionen, Abgleich."""
    mine, wl_ = {_base(t) for t in my}, {_base(t) for t in watch}
    L = letters()
    fl, moves, held = [], [], {}
    snaps = {f["id"]: (snapshot(f) if f.get("cik") else None) for f in funds()}
    latest = max([s["period"] for s in snaps.values() if s and s.get("period")] or [None], key=lambda x: x or "")
    st_let = (_load(STATUS, {}) or {}).get("letters") or {}
    for f in funds():
        s = snaps[f["id"]]
        if s and s.get("period") and latest:
            s["stale"] = (date.fromisoformat(latest) - date.fromisoformat(s["period"])).days > STALE_DAYS
        nl = [x for x in L if x["fund"] == f["id"]]
        fl.append({"id": f["id"], "name": f["name"], "manager": f.get("manager") or "", "cik": f.get("cik"),
                   "letters_url": f.get("letters_url"), "own": bool(f.get("own")), "snap": s,
                   "n_letters": len(nl), "last_letter": nl[0]["date"] if nl else None,
                   "letter_status": st_let.get(f["id"])})
        if not s or not s.get("rows") or s.get("stale"):
            continue
        for r in s["rows"]:
            key = r["t"] or r["name"]
            tag = {"mine": _base(r["t"]) in mine if r["t"] else False, "watch": _base(r["t"]) in wl_ if r["t"] else False}
            if r["status"] in ("new", "sold") or (r["chg"] is not None and abs(r["chg"]) >= 0.10):
                moves.append({"fund": f["name"], "fund_id": f["id"], "period": s["period"], **r, **tag})
            if r["status"] != "sold":
                h_ = held.setdefault(key, {"t": r["t"], "name": r["name"], "funds": [], **tag})
                h_["funds"].append({"fund": f["name"], "w": r["w"], "status": r["status"], "chg": r["chg"]})
    rank = {"new": 0, "added": 1, "reduced": 2, "sold": 3}
    order = {f["name"]: i for i, f in enumerate(fl)}
    moves.sort(key=lambda m: (order.get(m["fund"], 99), rank.get(m["status"], 9), -max(m["w"], m["w_prev"])))
    shared = sorted(held.values(), key=lambda x: (-len(x["funds"]), -sum(y["w"] for y in x["funds"])))
    for x in shared:
        x["n"] = len(x["funds"])
        x["avg_w"] = sum(y["w"] for y in x["funds"]) / x["n"]
        x["max_w"] = max(y["w"] for y in x["funds"])
    periods = [f["snap"]["period"] for f in fl if f["snap"] and f["snap"].get("period")]
    return {"funds": fl, "moves": moves, "shared": shared, "overlap": [x for x in shared if x["mine"]],
            "period": max(periods) if periods else None, "letters": L}


def holders(ticker):
    """Welche der Fonds halten die Aktie (letztes Quartal) und was haben sie getan; dazu Erwaehnungen in Briefen."""
    b = _base(ticker)
    out = []
    snaps = {f["id"]: (snapshot(f) if f.get("cik") else None) for f in funds()}
    latest = max([s["period"] for s in snaps.values() if s and s.get("period")] or [""])
    for f in funds():
        s = snaps[f["id"]]
        if s and s.get("period") and latest and (date.fromisoformat(latest) - date.fromisoformat(s["period"])).days > STALE_DAYS:
            continue
        for r in (s or {}).get("rows") or []:
            if r["t"] and _base(r["t"]) == b:
                out.append({"fund": f["name"], "fund_id": f["id"], "period": s["period"], "filed": s["filed"], **r})
    out.sort(key=lambda r: (-r["w"], -r["w_prev"]))
    ment = []
    for x in letters():
        for p in x.get("positions") or []:
            if p.get("ticker") and _base(p["ticker"]) == b:
                ment.append({"fund": x["fund_name"], "title": x["title"], "date": x["date"], "url": x["url"],
                             "action": p.get("action"), "view": p.get("view")})
    return {"holders": out, "mentions": ment}


def describe(r):
    """Kurztext zu einer Position, z. B. '12.3% of the fund, added +15%'."""
    if r["status"] == "sold":
        return f"sold out (was {r['w_prev'] * 100:.1f}%)"
    s = f"{r['w'] * 100:.1f}% of the fund"
    if r["status"] == "new":
        return s + ", new position"
    if r["status"] in ("added", "reduced") and r["chg"] is not None:
        return s + f", {r['status']} {r['chg'] * 100:+.0f}% shares"
    return s


def research_line(ticker):
    """Eine Zeile fuer die Research-Sicht der Agenten (Portfolio Manager, Brief); leer, wenn nichts bekannt ist."""
    try:
        h = holders(ticker)
    except Exception:
        return ""
    parts = [f"{r['fund']} ({describe(r)}, 13F {r['period']})" for r in h["holders"][:4]]
    txt = "funds followed: " + "; ".join(parts) if parts else ""
    if h["mentions"]:
        m = h["mentions"][0]
        txt += (" | " if txt else "") + f"letter {m['fund']} {m['date']}: {m.get('action') or 'mentioned'} – {str(m.get('view') or '')[:140]}"
    return txt


# =============================================================== Investor Letters
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
# Als Brief gilt nur, was sich so nennt (Linktext, Dateiname oder Pfad). Berichte nur bei Fonds mit "reports".
LET_RE = re.compile(r"letter|(?<![a-z])ltr(?![a-z])|\bmemos?\b|commentar|dopis|portfolio review|"
                    r"to (?:our |the )?(?:shareholders|partners|co-investors|clients|investors|unitholders)", re.I)
REPORT_RE = re.compile(r"annual report|interim report|semi[- ]annual report|half[- ]year(?:ly)? report|"
                       r"interim financial statements", re.I)
LANG_RE = re.compile(r"lettre|lettera|carta\b|brief\b|jaarlijkse|halfjaar|semestr|annuale|anual\b|aktion", re.I)
SKIP_RE = re.compile(r"factsheet|fact-sheet|kiid|kid\b|prospectus|proxy|privacy|terms (?:of|and|&)|application|\bform\b|"
                     r"notice of|presentation|\bpress\b|cookie|notice to|unaudited|general meeting|\bagm\b|circular|result of|voting|"
                     r"audited|financial statements|stewardship|sustainab|\btax\b|manual|morningstar|sfdr|newsletter|"
                     r"subscribe|sign[- ]?up|mailing list|replay|webcast|transcript|podcast|video", re.I)
ASSET_RE = re.compile(r"\.(?:jpe?g|png|gif|svg|css|js|xml|zip|mp[34]|docx?|xlsx?|pptx?)$", re.I)


def is_letter(blob, fund=None):
    """Nennt sich das Dokument Brief, Memo oder Kommentar? Jahres- und Halbjahresberichte nur, wo der Brief darin steht."""
    blob = str(blob)
    if LANG_RE.search(blob):
        return False
    if (fund or {}).get("reports") and REPORT_RE.search(blob) and not re.search(r"(?<!un)audited", blob, re.I):
        return True
    return bool(LET_RE.search(blob)) and not SKIP_RE.search(blob)


def letters(fund=None):
    L = (_load(LINDEX, {}) or {}).get("letters") or []
    L = [x for x in L if not fund or x["fund"] == fund]
    for x in L:
        if not isinstance(x.get("date"), str) or not x["date"]:
            x["date"], x["dated"] = str(x.get("added") or date.today().isoformat())[:10], False
    return sorted(L, key=lambda x: (x["date"], str(x.get("added") or "")), reverse=True)


def _put(letter):
    d = _load(LINDEX, {}) or {}
    L = [x for x in d.get("letters") or [] if x["id"] != letter["id"]]
    L.append(letter)
    d["letters"] = L
    _save(LINDEX, d)


def remove_letter(lid):
    d = _load(LINDEX, {}) or {}
    d["letters"] = [x for x in d.get("letters") or [] if x["id"] != lid]
    d["hidden"] = sorted(set(d.get("hidden") or []) | {lid})
    _save(LINDEX, d)


def _lid(url):
    return hashlib.sha1(str(url).encode("utf-8")).hexdigest()[:12]


def _fetch(url, timeout=30):
    """(Bytes, Content-Type)"""
    import requests
    r = requests.get(url, timeout=timeout, headers={
        "User-Agent": UA, "Accept-Language": "en,de;q=0.8",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8"})
    r.raise_for_status()
    return r.content, (r.headers.get("Content-Type") or "").lower()


def _period(text):
    """(Jahr, Quartal) aus Titel oder Adresse, soweit erkennbar."""
    s = str(text)
    y = [int(x) for x in re.findall(r"(?<!\d)(199\d|20[0-3]\d)(?!\d)", s)]
    yy = re.search(r"(?<![0-9a-z])([1-4])q(\d\d)(?!\d)|(?<![0-9a-z])q([1-4])[ _-]?'?(\d\d)(?!\d)", s, re.I)
    if not y and yy:
        y = [2000 + int(yy.group(2) or yy.group(4))]
    sl = re.search(r"(?<![\d/.])([1-4])/(20[0-3]\d)(?!\d)", s)        # "3/2026" = drittes Quartal 2026
    if sl:
        return int(sl.group(2)), int(sl.group(1))
    q = re.search(r"(?<![0-9a-z])q([1-4])(?!\d)|(?<![0-9a-z])([1-4])q|\b(first|second|third|fourth) quarter", s, re.I)
    qn = 0
    if q:
        qn = int(q.group(1) or q.group(2) or 0) or {"first": 1, "second": 2, "third": 3, "fourth": 4}[q.group(3).lower()]
    elif re.search(r"semi|half|interim|h1", s, re.I):
        qn = 2
    elif re.search(r"annual", s, re.I):
        qn = 4
    return (max(y) if y else 0), qn


def _url_date(url):
    """Datum aus der Adresse, z. B. .../uploads/2026/11/03160731/... -> 2026-11-03."""
    m = re.search(r"/(20[12]\d)/(0[1-9]|1[0-2])/(?:([0-3]\d))?", str(url))
    if not m:
        return None
    d = m.group(3) if m.group(3) and 1 <= int(m.group(3)) <= 31 else "15"
    return f"{m.group(1)}-{m.group(2)}-{d}"


def _guess_date(y, q):
    """Geschaetztes Erscheinungsdatum: Quartalsbrief etwa einen Monat nach Quartalsende, Jahresbrief Anfang des Folgejahrs."""
    if not y:
        return None
    return {1: f"{y}-04-30", 2: f"{y}-07-31", 3: f"{y}-10-31", 4: f"{y + 1}-01-31", 0: f"{y}-12-31"}[q]


def _host(u):
    return re.sub(r"^www\.", "", (urlparse(u).netloc or "").lower())


def _letter_page(href, text, page_url):
    """Verweist der Link auf eine Brief-Seite desselben Fonds (Brief als Webseite statt als PDF)?"""
    u, p = urlparse(href), urlparse(page_url)
    segs, psegs = [x for x in u.path.split("/") if x], [x for x in p.path.split("/") if x]
    if _host(href) != _host(page_url) or not segs or ASSET_RE.search(u.path) or len(text) < 8:
        return False
    if segs == psegs or (psegs and segs[-1].lower() == psegs[-1].lower()):       # die Uebersicht selbst, andere Sprache
        return False
    words = lambda x: re.sub(r"[-_+]+", " ", unquote(x))
    if SKIP_RE.search(f"{text} {words(segs[-1])}") or LANG_RE.search(text):
        return False
    key = LET_RE.search(words(p.path))                    # nennt die Uebersicht ihre Art (memos, letters, dopisy)?
    if key and key.group(0).lower().rstrip("s")[:5] not in f"{words(u.path)} {text}".lower():
        return False                                      # dann nur Links derselben Art, nicht alles andere der Seite
    child = bool(psegs) and bool(key) and u.path.lower().startswith(p.path.lower().rstrip("/") + "/")
    named = bool(LET_RE.search(words(" ".join(segs[:-1]))))
    dated = bool(LET_RE.search(f"{text} {words(segs[-1])}")) and bool(_period(f"{text} {words(segs[-1])}")[0])
    return child or named or dated


def _nice_title(fund, text, fname):
    if len(text) >= 8 and not re.fullmatch(r"(?:download|read more|view|open|click here|english)(?: (?:the )?(?:pdf|letter))?",
                                           text.strip(), re.I):
        return text[:140]
    f = re.sub(r"\s+\d$", "", fname).strip()
    first = re.findall(r"[a-z]+", fund["name"].lower())[:1]
    if first and first[0] in f.lower():
        return (f.title() if f == f.lower() else f)[:140]
    return f"{fund['name']} {f}".strip()[:140]


def letter_candidates(fund, page=None):
    """Briefe von der Uebersichtsseite des Fonds, neueste zuerst: PDF-Links, PDF-Adressen im Seitenquelltext und
    Briefe, die der Fonds als eigene Webseite veroeffentlicht. Nichts von fremden Seiten, keine Nachrichten."""
    url = fund.get("letters_url")
    if not url:
        return []
    import html as _h
    if page is None:
        b, _ = _fetch(url, timeout=20)
        page = b.decode("utf-8", errors="replace")
    out, seen = [], set()

    def add(href, text, i, article=False):
        key = href.split("#")[0].rstrip("/")
        if key in seen:
            return
        fname = re.sub(r"[-_+ ]+", " ", unquote(Path(urlparse(href).path.rstrip("/")).stem))
        blob = f"{text} {fname}"
        if article:
            if not _letter_page(href, text, url):
                return
        elif not is_letter(blob, fund):
            return
        y, q = _period(text)                              # Jahr zuerst aus dem Linktext, dann aus dem Dateinamen
        if not y:
            y, q = _period(fname)
        if article and y and any(not c["article"] and (c["year"], c["q"]) == (y, q) for c in out):
            return                                        # derselbe Brief liegt schon als PDF vor
        seen.add(key)
        out.append({"url": href, "title": _nice_title(fund, text, fname), "year": y, "q": q, "pos": i,
                    "date": _url_date(href) or _guess_date(y, q), "article": article})

    links = []
    for i, m in enumerate(re.finditer(r"<a\b[^>]*href=[\"']([^\"'#]+)[\"'][^>]*>(.*?)</a>", page, re.I | re.S)):
        href = urljoin(url, _h.unescape(m.group(1)).strip())
        text = _h.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(2)))).strip()
        text = re.sub(r"\s+", " ", re.sub(r"\[/?[a-z][\w-]*[^\]]*\]", " ", text)).strip()   # Platzhalter wie [wpml-string …]
        links.append((href, text, i))
    for href, text, i in links:                           # 1. PDF-Links
        if urlparse(href).path.lower().endswith(".pdf"):
            add(href, text, i)
    raw = page.replace("\\/", "/").replace("\\u002F", "/")  # 2. PDF-Adressen im Quelltext (eingebettete Listen)
    for j, m in enumerate(re.finditer(r"https?://[^\s\"'<>\\)]+?\.pdf", raw, re.I)):
        add(_h.unescape(m.group(0)), "", 5000 + j)
    for href, text, i in links:                           # 3. Briefe als Webseite des Fonds
        if href.lower().startswith("http") and not urlparse(href).path.lower().endswith(".pdf"):
            add(href, text, i, article=True)
    if not out:                                           # 4. Artikel-Liste ohne einfache Links (z. B. Memos)
        try:
            from .insights import parse_page
            for i, x in enumerate(parse_page(page, url)[:12]):
                if not _letter_page(x["url"], x["title"], url):
                    continue
                y, q = _period(x["title"] + " " + x["url"])
                out.append({"url": x["url"], "title": x["title"][:140], "year": y or int((x.get("date") or "0000")[:4] or 0),
                            "q": q, "pos": i, "date": (x.get("date") or "")[:10] or _url_date(x["url"]) or None,
                            "article": True, "page_date": bool(x.get("date"))})
        except Exception:
            pass
    # Neueste zuerst. Briefe ohne erkennbares Datum bleiben in der Reihenfolge der Seite (bei Brief-Seiten immer,
    # bei PDFs nur, wenn keiner ein Datum hat); aeltere als das Vorjahr nur, wenn es sonst nichts gibt.
    dated = sorted([c for c in out if c.get("date")], key=lambda c: (c["date"], -c["pos"]), reverse=True)
    undated = sorted([c for c in out if not c.get("date") and (c["article"] or not dated)], key=lambda c: c["pos"])
    recent = [c for c in dated if c["date"][:4] >= str(date.today().year - 1)]
    return recent + undated if recent or undated else dated[:1]


def _pdf_text(data):
    import io
    from pypdf import PdfReader
    rd = PdfReader(io.BytesIO(data))
    pages = []
    for pg in rd.pages:
        try:
            pages.append(pg.extract_text() or "")
        except Exception:
            pages.append("")
    when = None
    try:
        m = re.search(r"(20\d\d)(\d\d)(\d\d)", str((rd.metadata or {}).get("/CreationDate") or ""))
        if m and 1 <= int(m.group(2)) <= 12 and 1 <= int(m.group(3)) <= 31:
            when = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    except Exception:
        pass
    return "\n\n".join(pages), len(pages), when


def _page_date(data):
    """Veroeffentlichungsdatum aus dem Quelltext einer Brief-Seite (time/pubdate/datePublished), sonst None."""
    s = data[:400_000].decode("utf-8", errors="replace") if isinstance(data, bytes) else str(data)[:400_000]
    m = (re.search(r"(?:datePublished|article:published_time)[^0-9]{1,40}(20[0-3]\d-[01]\d-[0-3]\d)", s)
         or re.search(r"(20[0-3]\d-[01]\d-[0-3]\d)T[0-9:.]+Z?\"?\s*pubdate", s)
         or re.search(r"<time[^>]*datetime=[\"'](20[0-3]\d-[01]\d-[0-3]\d)", s))
    return m.group(1) if m and m.group(1) <= date.today().isoformat() else None


def _html_text(data):
    import html as _h
    s = data.decode("utf-8", errors="replace")
    s = re.sub(r"(?is)<(script|style|nav|header|footer|noscript|svg|select)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?is)<form[^>]*>(.*?)</form>", lambda m: " " if len(m.group(1)) < 20000 else m.group(1), s)  # Anmeldeformulare
    m = re.search(r"(?is)<(article|main)[^>]*>(.*?)</\1>", s)
    s = m.group(2) if m else s
    s = re.sub(r"(?i)<(br|/p|/div|/h[1-6]|/li)[^>]*>", "\n", s)
    s = _h.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", s)).strip()


def store_letter(fund, title, url=None, data=None, ctype="", filename=None, when=None):
    """Brief ablegen (herunterladen oder aus hochgeladenen Bytes) und Text herausziehen; noch ohne Zusammenfassung."""
    lid = _lid(url or f"{fund['id']}:{filename}:{len(data or b'')}")
    if any(x["id"] == lid for x in letters()):
        return lid, False
    if data is None:
        data, ctype = _fetch(url)
    if len(data) > 40_000_000:
        raise RuntimeError("file larger than 40 MB")
    is_pdf = data[:5] == b"%PDF-" or "pdf" in ctype
    d = LETTERS / fund["id"]
    d.mkdir(parents=True, exist_ok=True)
    pages = None
    if is_pdf:
        (d / f"{lid}.pdf").write_bytes(data)
        text, pages, pdf_when = _pdf_text(data)
        when = when or _url_date(url) or pdf_when
        if when and when > date.today().isoformat():
            when = pdf_when if pdf_when and pdf_when <= date.today().isoformat() else None
    else:
        text = _html_text(data)
    text = re.sub(r"[ \t]+\n", "\n", text).strip()
    if len(text) < 600:
        raise RuntimeError("no readable text (scanned PDF)" if is_pdf else
                           "the page shows the letter in a viewer or behind a form; download the PDF there and add it below")
    (d / f"{lid}.txt").write_text(text, encoding="utf-8")
    y, q = _period(title)
    if not y:
        y, q = _period(str(url or filename or ""))
    guess = _guess_date(y, q)
    if guess and guess > date.today().isoformat():
        guess = None
    if when and guess and not _url_date(url) and abs((date.fromisoformat(when) - date.fromisoformat(guess)).days) > 200:
        when = guess                                      # PDF-Angabe passt nicht zum Zeitraum im Titel (neu erzeugte Datei)
    when = when or _url_date(url)
    if not when and not is_pdf:                           # Brief als Webseite: Datum im Quelltext, sonst auf der Seite
        when = _page_date(data)
    if not when and not is_pdf and url:
        try:
            from .insights import article_date
            when = str((article_date(url) or (None,))[0] or "")[:10] or None
        except Exception:
            when = None
        if when and (when > date.today().isoformat() or (guess and abs(
                (date.fromisoformat(when) - date.fromisoformat(guess)).days) > 200)):
            when = None                                   # Datum der Seite passt nicht zum Zeitraum im Titel
    when = when or guess
    dated = bool(when)
    when = when or date.today().isoformat()
    _put({"id": lid, "fund": fund["id"], "fund_name": fund["name"], "title": str(title).strip()[:140], "url": url,
          "date": when, "added": datetime.now().isoformat(timespec="minutes"), "pdf": is_pdf, "pages": pages,
          "chars": len(text), "summary": None, "positions": [], "themes": [], "dated": dated})
    return lid, True


def _fix_dates():
    """Frueher abgelegte Briefe mit geschaetztem oder fehlendem Datum einmalig korrigieren."""
    d = _load(LINDEX, {}) or {}
    ch = False
    today = date.today().isoformat()
    for x in d.get("letters") or []:
        if not isinstance(x.get("date"), str) or not x["date"]:      # fehlerhaft abgelegtes Datum
            x["date"], x["dated"], ch = str(x.get("added") or today)[:10], False, True
        if x["date"] > today:                             # geschaetztes Datum in der Zukunft
            when = None
            try:
                if x.get("pdf"):
                    when = _pdf_text((LETTERS / x["fund"] / f"{x['id']}.pdf").read_bytes())[2]
            except Exception:
                when = None
            x["date"], x["dated"], ch = (when if when and when <= today else str(x.get("added") or today)[:10]), bool(when), True
        if not x.get("dated") and not x.get("pdf"):       # Brief-Seite ohne Datum: im abgelegten Text nachsehen
            try:
                when = _page_date((LETTERS / x["fund"] / f"{x['id']}.txt").read_text(encoding="utf-8")[:1500])
            except Exception:
                when = None
            if when:
                x["date"], x["dated"], ch = when, True, True
        if x.get("dated") or not x.get("url") or (x.get("date_tries") or 0) >= 3:
            continue
        when = _url_date(x["url"])
        if not when and not x.get("pdf"):
            try:
                from .insights import article_date
                when = str((article_date(x["url"]) or (None,))[0] or "")[:10] or None
            except Exception:
                when = None
        if not when and x.get("pdf") and x["date"] > date.today().isoformat():
            when = _guess_date(*_period(x["title"]))
        if when or x.get("pdf"):
            x["dated"] = True
        else:                                             # Seite nicht erreichbar oder ohne Datum: spaeter noch einmal versuchen
            x["dated"] = False
            x["date_tries"] = (x.get("date_tries") or 0) + 1
        if when:
            x["date"] = min(when, date.today().isoformat())
        ch = True
    if ch:
        _save(LINDEX, d)


def refresh_letters(only=None, per_fund=4, log=None):
    """Neue Briefe auf den Seiten der Fonds suchen und ablegen (kein Sprachmodell, keine Nachrichtensuche).
    Rueckgabe: {fund_id: Meldung}."""
    try:
        _fix_dates()
    except Exception:
        pass
    hidden = set((_load(LINDEX, {}) or {}).get("hidden") or [])
    res = {}
    for f in funds():
        if only and f["id"] not in only:
            continue
        cands, msg = list(f.get("seeds") or []), []
        if f.get("letters_url"):
            try:
                found = letter_candidates(f)[:per_fund]
                cands = found + [s for s in cands if s["url"] not in {c["url"] for c in found}]
                msg.append(f"{len(found)} on the fund’s letters page" if found else
                           "the fund’s page lists no letter the app can read (add one by link or file below)")
            except Exception as ex:
                e = str(ex)
                msg.append("the fund’s site refuses automated requests (403); open the page yourself and add the "
                           "letter by link or file below" if "403" in e else f"letters page not readable ({e[:80]})")
        elif not cands:
            res[f["id"]] = f.get("letters_note") or "no letters page set; enter one on the right or add a letter below"
            continue
        new = 0
        for c in cands[:per_fund + 2]:
            if _lid(c["url"]) in hidden:
                continue
            try:
                _, added = store_letter(f, c["title"], url=c["url"],
                                        when=c.get("date") if c.get("page_date") or _url_date(c["url"]) else None)
                new += int(added)
            except Exception as ex:
                msg.append(f"{c['title'][:40]}: {str(ex)[:130]}")
        res[f["id"]] = f"{new} new" + (" · " + "; ".join(msg) if msg else "")
        if log:
            log(f"{f['name']}: {res[f['id']]}")
    st = _load(STATUS, {}) or {}
    st["letters"] = res if not only else {**(st.get("letters") or {}), **res}
    st["ts"] = datetime.now().isoformat(timespec="minutes")
    _save(STATUS, st)
    return res


def refresh_all(force=False, log=None):
    """13F aller Fonds und neue Briefe. Kein Sprachmodell."""
    h = None
    out = {}
    for f in funds():
        if f.get("cik"):
            try:
                h = h or _headers()
                c = refresh_13f(f, h, force=force)
                out[f["id"]] = c.get("error") or f"13F {c['quarters'][-1]['period']}"
            except Exception as ex:
                out[f["id"]] = str(ex)[:160]
            if log:
                log(f"{f['name']}: {out[f['id']]}")
    out["letters"] = refresh_letters(log=log)
    return out


LETTER_PROMPT = """ROLE
You read an investor letter of the fund "{fund}" for a private investor who follows this fund for investment ideas.

LETTER ("{title}", {date})
{text}

TASK
Summarise in your own words. Do not quote the letter; paraphrase everything and keep every sentence short.
- "period": the period the letter covers, e.g. "Q3 2026" or "FY 2025".
- "summary": 4-6 sentences: performance versus the benchmark with figures if given, what the manager did and why,
  the outlook.
- "positions": every listed company the letter discusses as an investment (max 15). "action" is one of new, added,
  reduced, sold, held, mentioned. "view": one sentence with the manager's reasoning, with figures if given. Use the
  US ticker if you are sure of it, otherwise null. Only companies that are named in the letter.
- "themes": 2-4 short topics of the letter (e.g. "AI capex", "valuation discipline")."""

LETTER_SCHEMA = """OUTPUT
Return JSON only:
{"period": "<text>", "summary": ["<sentence>", "..."],
"positions": [{"company": "<name as in the letter>", "ticker": "<ticker or null>", "action": "new|added|reduced|sold|held|mentioned", "view": "<one sentence>"}],
"themes": ["<topic>", "..."]}"""
MAX_CHARS = 60000


def _in_text(company, ticker, low):
    words = [w for w in re.findall(r"[a-z0-9&]+", str(company).lower()) if len(w) >= 4 and w.upper() not in DROP_WORDS]
    if words and words[0] in low:
        return True
    if not words and str(company).strip() and str(company).lower().strip() in low:
        return True
    return bool(ticker) and re.search(rf"(?<![a-z0-9]){re.escape(str(ticker).lower())}(?![a-z0-9])", low) is not None


def summarise(lid, model=None, llm=None):
    """Einen Brief zusammenfassen (ein Modellaufruf). Genannte Firmen, die nicht im Text stehen, werden verworfen."""
    from .chat import ask_json
    from . import agent_settings as _AS
    x = next((l for l in letters() if l["id"] == lid), None)
    if not x:
        raise ValueError("letter not found")
    text = (LETTERS / x["fund"] / f"{lid}.txt").read_text(encoding="utf-8")
    cut = len(text) > MAX_CHARS
    model = model or _AS.model("reads")
    prompt = LETTER_PROMPT.format(fund=x["fund_name"], title=x["title"], date=x["date"], text=text[:MAX_CHARS])
    j, cost = ask_json([{"role": "user", "content": prompt + "\n\n" + LETTER_SCHEMA}], model=model, max_tokens=2600,
                       llm=llm, tag=f"letter_{x['fund']}")
    low = text.lower()
    pos, dropped = [], 0
    acts = {"new", "added", "reduced", "sold", "held", "mentioned"}
    for p in j.get("positions") or []:
        if not isinstance(p, dict) or not p.get("company"):
            continue
        tk = str(p.get("ticker") or "").upper().strip() or None
        if tk and not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,6}", tk):
            tk = None
        if not _in_text(p["company"], tk, low):
            dropped += 1
            continue
        a = str(p.get("action") or "").lower()
        pos.append({"company": str(p["company"])[:60], "ticker": tk, "action": a if a in acts else "mentioned",
                    "view": str(p.get("view") or "")[:320]})
    summ = j.get("summary")
    summ = [str(s)[:400] for s in (summ if isinstance(summ, list) else [summ]) if s][:6]
    x.update({"summary": summ, "positions": pos[:15], "themes": [str(t)[:40] for t in (j.get("themes") or [])][:4],
              "period": str(j.get("period") or "")[:20], "dropped": dropped, "truncated": cut, "model": model,
              "cost": cost, "summarised": datetime.now().isoformat(timespec="minutes")})
    _put(x)
    _write_md(x, text)
    try:
        from .thesis_tracker import _log_cost
        _log_cost(f"investor letter {x['fund_name']}", cost, model)
    except Exception:
        pass
    return x


def _write_md(x, text):
    """Markdown fuer das Report archive (Fragen zum Brief): Zusammenfassung, Positionen, danach der Text in Teilen."""
    L = [f"# {x['fund_name']}: {x['title']}", f"Source: {x.get('url') or 'uploaded file'} · {x['date']}", "",
         "## Summary (BLUMBÖRG, paraphrased)"] + [f"- {s}" for s in x.get("summary") or []]
    if x.get("positions"):
        L += ["", "## Positions discussed"] + [f"- {p['company']}{' (' + p['ticker'] + ')' if p.get('ticker') else ''}: "
                                               f"{p['action']} – {p['view']}" for p in x["positions"]]
    for i in range(0, len(text), 6000):
        L += ["", f"## Letter text, part {i // 6000 + 1}", text[i:i + 6000]]
    (LETTERS / x["fund"] / f"{x['id']}.md").write_text("\n".join(L), encoding="utf-8")


def pending():
    return [x for x in letters() if not x.get("summary")]


def library_items():
    """Zusammengefasste Briefe fuer das Report archive."""
    out = []
    for x in letters():
        md = LETTERS / x["fund"] / f"{x['id']}.md"
        if x.get("summary") and md.exists():
            pdf = LETTERS / x["fund"] / f"{x['id']}.pdf"
            out.append({"id": f"letter:{x['id']}", "group": x["fund_name"], "kind": "letter", "title": x["title"],
                        "date": x["date"], "md": str(md), "pdf": str(pdf) if pdf.exists() else None})
    return out
