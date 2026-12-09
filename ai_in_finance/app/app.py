"""
BLUMBÖRG - App von Franci's FINRobot (Streamlit). Start: start.bat (Windows) oder `streamlit run ai_in_finance/app/app.py`.
Portfolio-Datei hochladen -> Plan und Kosten ansehen -> kompletter Lauf aller Agenten -> Dashboard mit Reitern.
"""
import json
import os
import sys
import time
from datetime import date
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

AIF = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AIF))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import app_backend as ab  # noqa: E402
try:                                   # frische Installation: Demo-Daten (Valley Forge) an ihre Stellen legen
    from lib import demo_seed as _demo_seed  # noqa: E402
    _demo_seed.seed_if_fresh()
except Exception:
    _demo_seed = None


def _reload_changed_libs():
    """Geaenderte Dateien aus lib/ und die Ansichten (app/*_view.py) neu laden (Streamlit behaelt importierte Module sonst
    bis zum Neustart im Speicher; sonst passen z. B. neue Ausloeser einer Komponente nicht zur alten Ansicht)."""
    import importlib
    import os
    import lib
    seen = getattr(lib, "_loaded_mtimes", {})
    views = ["home_view", "company_view", "portfolio_view", "news_view", "brief_view"]   # home_view zuerst (CSS)
    mods = sorted(sys.modules.items(), key=lambda kv: (kv[0] not in views, views.index(kv[0]) if kv[0] in views else 0))
    for name, mod in mods:
        f = getattr(mod, "__file__", None)
        if not (name.startswith("lib.") or name in views) or not f:
            continue
        try:
            m = os.path.getmtime(f)
        except OSError:
            continue
        if name in seen and m > seen[name]:
            try:
                importlib.reload(mod)
            except Exception as ex:  # neue Datei fehlerhaft: alte Version behalten, Hinweis zeigen
                st.toast(f"{name} could not be reloaded: {ex}")
        seen[name] = m
    lib._loaded_mtimes = seen


_reload_changed_libs()
ab.register_keys()                                   # SEC User-Agent usw. auch fuer Abrufe direkt in der App

_ICON = Path(__file__).parent / "assets" / "blumboerg.png"
st.set_page_config(page_title="BLUMBÖRG", page_icon=str(_ICON) if _ICON.exists() else "📈", layout="wide", initial_sidebar_state="expanded")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@600&family=IBM+Plex+Sans:wght@400;500&display=swap');
.lvl-decide{color:#B03A2E;font-weight:700}.lvl-read{color:#B9770E;font-weight:700}.lvl-none{color:#2D8A4E;font-weight:700}
table.fr{border-collapse:collapse;width:100%;font-size:calc(16.5px*var(--bfs,1))}table.fr th{color:rgba(128,128,128,1);font-weight:500;text-align:left;
padding:7px 8px;border-bottom:1px solid rgba(128,128,128,.3)}table.fr td{padding:7px 8px;border-bottom:1px solid rgba(128,128,128,.15);vertical-align:top}
.small{color:rgba(128,128,128,1);font-size:calc(16px*var(--bfs,1))}
.block-container{padding-top:2.6rem;max-width:none;padding-left:2.2rem;padding-right:2.2rem}
@keyframes rvIn{0%{max-height:0;opacity:0;clip-path:inset(0 0 100% 0 round 14px);transform:perspective(1400px) rotateX(-14deg) translateY(-10px)}
 30%{opacity:1}100%{max-height:1300px;opacity:1;clip-path:inset(0 0 0 0 round 14px);transform:none}}
@keyframes rvOut{0%{max-height:1300px;opacity:1;clip-path:inset(0 0 0 0 round 14px);transform:none}
 60%{opacity:.9}100%{max-height:0;opacity:0;clip-path:inset(0 0 100% 0 round 14px);transform:perspective(1400px) rotateX(-14deg) translateY(-10px)}}
[class*="st-key-rv_"]{animation:rvIn .85s cubic-bezier(.45,0,.2,1) backwards;transform-origin:top center;overflow:hidden;will-change:max-height,clip-path,transform}
[class*="st-key-rvx_"]{animation:rvOut .55s cubic-bezier(.55,0,.75,.3) forwards;transform-origin:top center;overflow:hidden;will-change:max-height,clip-path,transform}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:14px}
.ui-h{margin:0 0 4px}.ui-h h1{font-size:calc(25px*var(--bfs,1));font-weight:600;margin:0;padding:0;letter-spacing:-.01em}
.ui-sub{color:rgba(128,128,128,1);font-size:calc(16px*var(--bfs,1));margin:2px 0 14px}
.ui-step{display:flex;gap:10px;align-items:center;margin:0 0 6px}.ui-step b{font-size:calc(18px*var(--bfs,1));font-weight:600}
.ui-num{width:24px;height:24px;border-radius:50%;background:rgba(184,154,90,.14);color:light-dark(#8A6D32,#D9BF84);font-weight:600;display:flex;
align-items:center;justify-content:center;font-size:calc(15.5px*var(--bfs,1));flex:none}
.ui-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:6px 0 10px}
.ui-kpi{background:rgba(128,128,128,.08);border-radius:12px;padding:11px 14px}.ui-kpi .l{font-size:calc(15.5px*var(--bfs,1));color:rgba(128,128,128,1)}
.ui-kpi .v{font-size:calc(24px*var(--bfs,1));font-weight:600;margin-top:2px}.ui-kpi .s{font-size:calc(15px*var(--bfs,1));color:rgba(128,128,128,1)}
.ui-pill{display:inline-block;font-size:calc(14.5px*var(--bfs,1));padding:2px 9px;border-radius:999px;background:rgba(128,128,128,.12);margin:0 4px 4px 0}
.ui-pill.ok{background:rgba(29,158,117,.14);color:#1D9E75}.ui-pill.no{background:rgba(226,75,74,.14);color:#E24B4A}
.ui-pill.run{background:rgba(184,154,90,.14);color:light-dark(#8A6D32,#D9BF84)}.ui-pill.wait{background:rgba(239,159,39,.16);color:#BA7517}
.ui-plan{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px;margin:6px 0 10px}
.ui-pcard{border:1px solid rgba(128,128,128,.25);border-radius:12px;padding:11px 13px}
.ui-pcard .t{font-weight:600}.ui-pcard .m{font-size:calc(15.5px*var(--bfs,1));color:rgba(128,128,128,1);margin-top:3px}
.ui-tl{border-left:2px solid rgba(128,128,128,.25);margin:6px 0 6px 8px;padding-left:16px}
.ui-tli{position:relative;padding:6px 0}.ui-tli:before{content:"";position:absolute;left:-23px;top:11px;width:12px;height:12px;
border-radius:50%;background:rgba(128,128,128,.35);border:2px solid var(--background-color,#fff)}
.ui-tli.ok:before{background:#1D9E75}.ui-tli.no:before{background:#E24B4A}.ui-tli.run:before{background:#B89A5A}
.ui-tli .m{font-size:calc(15.5px*var(--bfs,1));color:rgba(128,128,128,1)}
.ui-bar{display:flex;flex-direction:column;gap:8px;font-size:calc(15.5px*var(--bfs,1));color:rgba(128,128,128,1);padding:4px 2px}
[data-testid="stSidebarNav"]::before{content:"";display:block;width:112px;height:112px;margin:0 auto 1.4rem;background:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><rect width='64' height='64' rx='9' fill='%230e2238'/><rect x='6.5' y='6.5' width='51' height='51' fill='none' stroke='%23b89a5a' stroke-width='1.8'/><rect x='11' y='11' width='42' height='42' fill='none' stroke='%23b89a5a' stroke-width='.8'/><text x='32' y='44' text-anchor='middle' font-family='Cormorant Garamond,Georgia,serif' font-weight='600' font-size='37' fill='%23d8c08a'>B</text></svg>") center/contain no-repeat}
[data-testid="stMainBlockContainer"]{padding-top:0 !important}
[data-testid="stElementContainer"]:has([data-testid="stMarkdownContainer"] > style:only-child){display:none}
[data-testid="stHeader"]{background:transparent !important;height:62px;z-index:5}
[data-testid="stAppDeployButton"]{display:none !important}
[data-testid="stToolbar"] button,[data-testid="stToolbar"] [data-testid="stMainMenu"] *{color:#e9e1cf !important}
[data-testid="stStatusWidget"]{color:#e9e1cf}
.bh{margin:0 -2.2rem 1.4rem;background:#1E1B16;color:#f3ecdc;font-family:"IBM Plex Sans",system-ui,sans-serif}
.bh-top{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;min-height:62px;box-sizing:border-box;padding:8px calc(2.2rem + 48px) 8px 2.2rem;border-bottom:1px solid light-dark(#b89a5a,#8f7a4c)}
.bh-wm{font-family:"Cormorant Garamond",Georgia,serif;font-weight:600;font-size:calc(34px*var(--bfs,1));letter-spacing:.34em;line-height:1;padding-left:.34em;color:#f3ecdc;text-align:center;white-space:nowrap}
.bh-l,.bh-r{font-size:calc(12px*var(--bfs,1));letter-spacing:.16em;text-transform:uppercase;color:#b89a5a}.bh-r{text-align:right}
.bt{display:flex;flex-wrap:wrap;gap:4px 22px;align-items:center;padding:7px 2.2rem;background:#15130F;font-size:calc(13.5px*var(--bfs,1));color:#C9BFAA;font-variant-numeric:tabular-nums}
.bh-demo{border:1px solid #b89a5a;color:#e2c98f;padding:2px 8px;border-radius:4px;letter-spacing:.18em}
.bt-l{color:#b89a5a;letter-spacing:.06em;margin-right:3px}.bt .up{color:#4cc38a}.bt .dn{color:#f07a7a}
.bt-a{margin-left:auto;color:#8d877c;font-size:calc(12px*var(--bfs,1))}
@media (max-width:900px){.bh-l{display:none}.bh-wm{font-size:calc(24px*var(--bfs,1))}}
.st-key-ag_sel [role="radiogroup"]{gap:6px;display:flex;flex-direction:column;align-items:stretch}
.st-key-ag_sel [role="radiogroup"] label{border:1px solid rgba(128,128,128,.28);border-radius:10px;padding:10px 12px;margin:0;width:100% !important;max-width:none;box-sizing:border-box}
.st-key-ag_sel [role="radiogroup"] label:has(input:checked){border-color:#b89a5a;background:rgba(184,154,90,.10)}
.st-key-ag_sel [role="radiogroup"] label p{font-size:calc(17px*var(--bfs,1)) !important;font-weight:500}
.ag-info{border:1px solid rgba(128,128,128,.25);border-radius:12px;padding:6px 16px;margin:4px 0 14px}
.ag-info .r{display:grid;grid-template-columns:130px minmax(0,1fr);gap:14px;padding:9px 0;border-top:1px solid rgba(128,128,128,.18);font-size:calc(16px*var(--bfs,1));line-height:1.5}
.ag-info .r:first-child{border-top:0}.ag-info .r b{font-weight:600}
.ii{display:inline-flex;align-items:center;justify-content:center;width:16px;height:16px;border-radius:50%;border:1px solid rgba(128,128,128,.45);
color:rgba(128,128,128,1);font:italic 600 11px/1 Georgia,serif;margin-left:7px;cursor:help;position:relative;vertical-align:2px}
.ii:hover::after{content:attr(data-tip);position:absolute;left:50%;top:calc(100% + 7px);transform:translateX(-50%);width:max-content;max-width:320px;
white-space:normal;background:#1E1B16;color:#fff;font:400 calc(14px*var(--bfs,1))/1.45 system-ui,sans-serif;padding:8px 11px;border-radius:8px;z-index:999;
box-shadow:0 6px 20px rgba(0,0,0,.2);text-align:left}
.fm-k{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:6px 0 12px}.fm-k>div{background:rgba(128,128,128,.08);border-radius:8px;padding:9px 12px}.fm-k .l{font-size:calc(13px*var(--bfs,1));opacity:.75}.fm-k .v{font-size:calc(22px*var(--bfs,1));font-weight:600;line-height:1.3}.dl-g{font-weight:600;font-size:calc(14px*var(--bfs,1));margin:8px 0 2px;color:light-dark(#8A6D32,#D9BF84)}
.wb-chip{display:inline-block;font-size:calc(12.5px*var(--bfs,1));border:1px solid rgba(128,128,128,.3);border-radius:6px;padding:0 6px;margin:0 4px 2px 0;opacity:.8}.wb-act{border:1px solid #B89A5A;border-radius:8px;padding:6px 10px;margin:2px 0}.pill-s{font-size:calc(13px*var(--bfs,1));border-radius:6px;padding:1px 8px;margin-left:6px;font-weight:600}.pill-s.s-broken{background:rgba(226,75,74,.15);color:light-dark(#A32D2D,#F7A1A1)}.pill-s.s-weakened{background:rgba(239,159,39,.18);color:light-dark(#8a5208,#FAC775)}.pill-s.s-intact,.pill-s.s-strengthened{background:rgba(29,158,117,.14);color:light-dark(#0F6E56,#7FD9B8)}.pill-s.s-revised,.pill-s.s-baseline,.pill-s.s-retired,.pill-s.s-new{background:rgba(184,154,90,.16);color:light-dark(#7A5F2C,#D9BF84)}
.dd-g{font-weight:600;font-size:calc(13px*var(--bfs,1));letter-spacing:.06em;text-transform:uppercase;color:light-dark(#8A6D32,#D9BF84);margin:10px 0 4px}
.beta-b{display:inline-block;font-size:calc(14px*var(--bfs,1));font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:#B9770E;
background:rgba(239,159,39,.15);border:1px solid rgba(239,159,39,.35);border-radius:6px;padding:0 6px;margin-left:10px;
vertical-align:5px;line-height:18px;cursor:help}
[data-testid="stStatusWidgetRunningManIcon"]{display:none !important}
[data-testid="stStatusWidgetRunningIcon"]::before{content:"💶";font-size:calc(25px*var(--bfs,1));line-height:1;display:inline-block;
animation:blumb-run 3s steps(1,end) infinite}
@keyframes blumb-run{0%{content:"💶"}16.6%{content:"📈"}33.3%{content:"💰"}50%{content:"🏦"}66.6%{content:"💹"}83.3%{content:"🚀"}}
[data-testid="stSidebarNavItems"]{padding-top:0;max-height:none}
[data-testid="stSidebarNavLink"]{padding:.62rem .95rem !important;border-radius:10px !important;margin:3px 0 !important;min-height:46px;gap:.75rem}
[data-testid="stSidebarNavLink"] span[label],[data-testid="stSidebarNavLink"] p,[data-testid="stSidebarNavLink"] div{font-size:calc(19.5px*var(--bfs,1)) !important;line-height:1.3}
[data-testid="stSidebarNavLink"] [data-testid="stIconMaterial"]{font-size:calc(27px*var(--bfs,1)) !important}
[data-testid="stSidebarNavLink"]:hover{background:rgba(128,128,128,.12) !important}
[data-testid="stSidebar"]{min-width:305px}
[data-testid="stNavSectionHeader"]{font-size:calc(15.5px*var(--bfs,1)) !important;font-weight:500 !important;color:rgba(128,128,128,1) !important;
text-transform:none !important;letter-spacing:0 !important;padding:.9rem .95rem .2rem !important}
.ui-ckh{display:flex;justify-content:space-between;align-items:center;margin:0 0 4px}.ui-ckh b{font-size:calc(18px*var(--bfs,1));font-weight:600}
.ui-ck{display:flex;gap:12px;align-items:flex-start;padding:9px 0;border-top:1px solid rgba(128,128,128,.15)}
.ui-ck .ico{width:20px;height:20px;border-radius:50%;border:1.5px solid rgba(128,128,128,.5);flex:none;margin-top:1px;
display:flex;align-items:center;justify-content:center;font-size:calc(15px*var(--bfs,1))}
.ui-ck.ok .ico{background:#1D9E75;border-color:#1D9E75;color:#fff}.ui-ck .m{font-size:calc(15.5px*var(--bfs,1));color:rgba(128,128,128,1)}
.ui-ck.ok b{font-weight:500}
</style>""", unsafe_allow_html=True)
_UI = ab.load_ui()
_FS = ab.FONT_SCALES.get(_UI["font"], 1.0)          # Schriftgroesse aus den Einstellungen (Normal = 18 px Grundschrift)
st.markdown(f"<style>:root{{--bfs:{_FS}}} html{{font-size:{18 * _FS:.2f}px !important}}</style>", unsafe_allow_html=True)

LEVEL = {"decide": "Decision needed", "read": "Read up", "none": "No action needed"}
STEP_ICON = {"annual_report": "Annual Report", "quarter_review": "Quarter Records", "earnings_review": "Earnings Review", "committee": "Investment Committee",
             "forecast": "Forecast (Beta)", "preview": "Earnings Preview (Beta)", "news": "News Tracker", "portfolio": "Portfolio Manager", "brief": "Weekly Brief"}


def model_options():
    """Modelle fuer die Auswahlfelder: die unter Settings gespeicherten, Claude Haiku immer dabei (Standard der Evaluation)."""
    return list(dict.fromkeys([m for m in ab.load_settings()["models"] if m] + ["anthropic/claude-haiku-5.5"]))


def _arrow_ok():
    """Tabellen-Editor und Charts von Streamlit brauchen pyarrow. Passt es nicht zur NumPy-Version, weicht die App aus."""
    if "_arrow_ok" not in st.session_state:
        try:
            import pyarrow  # noqa: F401
            st.session_state["_arrow_ok"] = True
        except Exception:
            st.session_state["_arrow_ok"] = False
    return st.session_state["_arrow_ok"]


def html_table(head, rows):
    h = "".join(f"<th>{c}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    st.markdown(f"<table class='fr'><tr>{h}</tr>{b}</table>", unsafe_allow_html=True)


def current_tickers():
    data, _ = ab.latest_brief()
    if data:
        return [p["ticker"] for p in data.get("positions", [])]
    lr = ab.latest_run()
    if lr:
        return json.load(open(ab.RUNS / f"{lr}.json", encoding="utf-8")).get("tickers", [])
    return []


def go(key):
    """Seite wechseln (Navigation oben)."""
    st.switch_page(PAGE_OBJ[key])


BETA_BADGE = ("<span class='beta-b' title='Beta: results not yet systematically validated'>Beta</span>")


def ui_header(title, sub="", beta=False):
    st.markdown(f"<div class='ui-h'><h1>{escape(title)}{BETA_BADGE if beta else ''}</h1></div>"
                + (f"<div class='ui-sub'>{sub}</div>" if sub else ""), unsafe_allow_html=True)


def ui_kpis(items):
    st.markdown("<div class='ui-kpis'>" + "".join(
        f"<div class='ui-kpi'><div class='l'>{escape(l)}</div><div class='v'>{v}</div><div class='s'>{s_}</div></div>"
        for l, v, s_ in items) + "</div>", unsafe_allow_html=True)


def brand_header():
    """Kopfzeile auf jeder Seite: Wortmarke mittig, Datum, darunter die Index-Leiste (Yahoo, 15 Min. Cache)."""
    from lib import market_strip as ms
    try:
        items, asof = ms.quotes()
    except Exception:
        items, asof = [], None
    today = date.today().strftime("%a %d %b %Y")
    left = "Research · Portfolio"
    try:
        from lib import portfolios as pf
        a = pf.active()
        if a and a["kind"] == "demo":
            left = "<span class='bh-demo'>DEMO PORTFOLIO</span>"
        elif a:
            left = escape(a["name"])
    except Exception:
        pass
    st.markdown(f"<div class='bh'><div class='bh-top'><span class='bh-l'>{left}</span>"
                f"<span class='bh-wm'>BLUMBÖRG</span><span class='bh-r'>{today}</span></div>"
                f"{ms.html(items, asof) if items else ''}</div>", unsafe_allow_html=True)


def market_refresh_button():
    """Knopf unter der Kopfzeile: alle Yahoo-Daten und Quellen neu laden, die nichts kosten (kein Sprachmodell)."""
    st.markdown("<style>.st-key-mkt_ref{margin:-1.15rem 0 .3rem;align-items:flex-end}.st-key-mkt_ref button{min-height:30px;"
                "padding:2px 12px}.st-key-mkt_ref p{font-size:calc(14px*var(--bfs,1))}</style>", unsafe_allow_html=True)
    msg = st.session_state.pop("mkt_ref_msg", None)
    if msg:
        st.toast(msg, icon=":material/sync:")
    with st.container(key="mkt_ref"):
        last = st.session_state.get("mkt_ref_at")
        go_ = st.button("Update market data" + (f" · {last}" if last else ""), key="mkt_ref_go", icon=":material/sync:",
                        help="Reloads prices, indices, watchlist (price, FCF yield), analyst data, calendar, bank research, "
                             "podcasts and fund filings, and recalculates the portfolio (performance, risk, optimisation). Yahoo Finance "
                             "and public feeds only, no AI costs; takes about 1–3 minutes.")
    if go_:
        _refresh_market_data()


def _refresh_market_data():
    import time as _t
    from lib import market_strip as ms, watchlist as wl, insights as ins, consensus as cs, portfolios as pfs
    from lib.events import events as _events
    tick = current_tickers()
    wt = wl.tickers()

    def _strip():                                    # Cache als veraltet markieren (bei Fehler bleibt der alte Stand)
        try:
            c = json.loads(ms.CACHE.read_text(encoding="utf-8"))
            c["ts"] = 0
            ms.CACHE.write_text(json.dumps(c), encoding="utf-8")
        except Exception:
            pass
        ms.quotes()

    def _consensus():                                # Analystendaten: beim naechsten Aufruf frisch von Yahoo
        for f in cs.STORE.glob("*.json"):
            if f.name.endswith("_rev_estimates.json"):
                continue
            try:
                d = json.load(open(f, encoding="utf-8"))
                d["ts"] = 0
                json.dump(d, open(f, "w", encoding="utf-8"), default=str)
            except Exception:
                pass

    steps = [("Indices, rates, currencies", _strip),
             ("Prices of your holdings", lambda: hd_quotes(tick)),
             ("Watchlist prices and FCF yields", lambda: (wl.payload(tick, refresh=True), wl.fcf_yields(wt, max_age_days=0))),
             ("Analyst ratings, price targets, earnings history", _consensus),
             ("Earnings and dividend calendar", lambda: _events(tick + [t for t in wt if t not in tick], refresh=True)),
             ("Quarterly scorecards (statements from Yahoo, older quarters from SEC)",
              lambda: __import__("lib.scorecard", fromlist=["x"]).refresh_all(tick)),
             ("Bank research, podcasts and videos", lambda: ins.refresh(force=True)),
             ("13F filings and letters of your funds", lambda: __import__("lib.funds", fromlist=["x"]).refresh_all()),
             ("Portfolio performance, risk and optimisation", lambda: pfs.prepare())]
    with st.status("Updating market data (Yahoo Finance and public feeds, no AI costs) …", expanded=True) as box:
        failed = []
        for lab, fn in steps:
            box.write(f"{lab} …")
            try:
                fn()
            except Exception as ex:
                failed.append(lab)
                box.write(f"{lab}: not updated ({str(ex)[:120]})")
        box.update(label="Market data updated" + (f" – {len(failed)} step(s) failed" if failed else ""),
                   state="error" if failed else "complete")
    st.session_state["mkt_ref_at"] = _t.strftime("%H:%M")
    st.session_state["mkt_ref_msg"] = ("Market data updated" if not failed else
                                       "Market data updated, not updated: " + ", ".join(failed))
    st.rerun()


def hd_quotes(tickers):
    from lib import home_data as hd
    return hd.quotes(tickers, refresh=True)


def portfolio_switcher():
    """Aktives Portfolio in der Seitenleiste waehlen. Wechsel ohne neuen Lauf: Firmen-Reports werden geteilt,
    Brief/Review/Dashboard je Portfolio gesichert; fehlt ein Dashboard, rechnet Python es neu (kein Modellaufruf)."""
    from lib import portfolios as pf
    try:
        d = pf.load()
    except Exception as ex:
        st.sidebar.caption(f"Portfolios not available: {ex}")
        return
    ids = [x["id"] for x in d["items"]]
    names = {x["id"]: x["name"] for x in d["items"]}
    cur = d.get("active") if d.get("active") in ids else None
    with st.sidebar:
        if st.session_state.get("pf_err"):
            st.error(st.session_state.pop("pf_err"))
        sel = st.selectbox("Portfolio", ids, index=ids.index(cur) if cur else 0, format_func=lambda i: names[i],
                           key=f"pf_switch_{cur}_{st.session_state.get('pf_v', 0)}",
                           help="Switch between your portfolios and the DEMO portfolio. Company reports are shared; "
                                "brief, review and dashboard are kept per portfolio.")
    try:                                              # laufende Analyse: Wechsel ist gesperrt, das soll man sehen
        if pf.run_active():
            lr = ab.latest_run() or ""
            st.sidebar.caption(f"An analysis is running (started {lr[11:13]}:{lr[13:15]}). You can switch portfolios when "
                               "it has finished, or after “Stop run” under Setup and automation.")
    except Exception:
        pass
    if sel == cur:
        return
    try:
        with st.spinner(f"Switching to {names[sel]} …"):
            restored = pf.switch(sel)
        if not restored:
            with st.spinner("Calculating value, risk and structure for this portfolio (about a minute, no model call) …"):
                pf.prepare(sel)
    except Exception as ex:
        st.session_state["pf_err"] = f"Switch failed: {ex}"
        st.session_state["pf_v"] = st.session_state.get("pf_v", 0) + 1
    st.cache_data.clear()
    st.rerun()


def portfolios_section():
    """Gespeicherte Portfolios verwalten: umbenennen, entfernen, zusammenfassen."""
    from lib import portfolios as pf
    d = pf.load()
    ui_header("Portfolios", "Your saved portfolios and the DEMO portfolio. Company reports are shared between portfolios, "
                            "so switching or combining never re-runs them – only brief, portfolio review and news digest "
                            "are per portfolio.")
    for x in d["items"]:
        files = [Path(f).name for f in (x.get("transaction_files") or []) + (x.get("holdings_files") or [])] + \
            ([Path(x["portfolio_file"]).name] if x.get("portfolio_file") else [])
        with st.container(border=True):
            c1, c2, c3 = st.columns([3, 1.2, 1])
            tag = {"demo": "<span class='ui-pill run'>DEMO</span>", "combined": "<span class='ui-pill'>combined</span>"}.get(x["kind"], "")
            act = " <span class='ui-pill ok'>active</span>" if x["id"] == d.get("active") else ""
            c1.markdown(f"**{escape(x['name'])}** {tag}{act}<br><span class='small'>{escape(', '.join(files) or '–')}"
                        f"{' · last run ' + escape(str(x.get('last_run'))[:16].replace('T', ' ')) if x.get('last_run') else ''}"
                        f"{' · ' + escape(x['note']) if x.get('note') else ''}</span>", unsafe_allow_html=True)
            if x["kind"] != "demo":
                nn = c2.text_input("Name", x["name"], key=f"pf_name_{x['id']}", label_visibility="collapsed")
                if nn != x["name"] and c2.button("Rename", key=f"pf_ren_{x['id']}"):
                    pf.rename(x["id"], nn)
                    st.rerun()
                if x["id"] != d.get("active") and c3.button("Remove", key=f"pf_del_{x['id']}", icon=":material/delete:",
                                                             help="Removes it from the list; files and company reports stay."):
                    pf.delete(x["id"])
                    st.rerun()
    own = [x for x in d["items"] if x["kind"] != "demo" and (x.get("transaction_files") or x.get("holdings_files"))]
    with st.container(border=True):
        st.markdown("**Combine portfolios** <span class='small'>· e.g. Trade Republic + Scalable as one portfolio; "
                    "transactions are merged, the same holding is added up, deposits and withdrawals are counted together</span>",
                    unsafe_allow_html=True)
        if len(own) < 2:
            st.caption("You need at least two of your own portfolios with transactions or share counts. Upload them under "
                       "Analysis first (each run saves its portfolio here).")
            return
        pick = st.multiselect("Portfolios", [x["id"] for x in own], format_func=lambda i: next(x["name"] for x in own if x["id"] == i),
                              label_visibility="collapsed", placeholder="Choose two or more portfolios")
        name = st.text_input("Name of the combined portfolio", " + ".join(next(x["name"] for x in own if x["id"] == i) for i in pick))
        if st.button("Create combined portfolio", type="primary", disabled=len(pick) < 2):
            try:
                pid = pf.combine(pick, name)
                st.success(f"Created “{pf.get(pid)['name']}”. Choose it in the sidebar to see it, or start an analysis for it "
                           "(only brief, review and missing companies run).")
            except Exception as ex:
                st.error(str(ex))


def status_bar():
    """Kleine Statuszeile oben rechts: laufende Analyse, fehlender Schluessel, Hinweis."""
    parts = []
    lr = ab.latest_run()
    if lr:
        stt = ab.run_status(lr)
        if stt["alive"]:
            parts.append(f"<span class='ui-pill run'>Analysis running since {stt['cfg']['started'][11:16]}</span>")
    if not ab.load_settings()["openrouter"]:
        parts.append("<span class='ui-pill wait'>No OpenRouter key – see Settings</span>")
    parts.append("<span>For academic purposes only, not investment advice</span>")
    with st.sidebar:
        st.markdown("<div class='ui-bar'>" + "".join(parts) + "</div>", unsafe_allow_html=True)


# =============================================================== Einrichtung und Automatik
def page_run():
    if "setup_tab_next" in st.session_state:          # von anderen Seiten gewuenschter Bereich
        st.session_state["setup_tab"] = st.session_state.pop("setup_tab_next")
    if not st.session_state.get("setup_tab"):
        st.session_state["setup_tab"] = "Analysis"
    tab = st.segmented_control("Section", ["Analysis", "Portfolios", "Automation"], key="setup_tab",
                               label_visibility="collapsed")
    if tab == "Automation":
        page_automation()
    elif tab == "Portfolios":
        portfolios_section()
    else:
        _page_analysis()


AUTO_DAYS = {1: "daily", 2: "every 2 days", 7: "weekly", 14: "every 2 weeks", 30: "monthly"}
RESULT_DE = {"gestartet": "run started", "nichts": "nothing due", "aus": "off",
             "uebersprungen": "skipped", "fehler": "error"}


def _last_portfolio_run():
    """Letzter App-Lauf mit dem ganzen Portfolio (keine Einzelfirma, keine Automatik)."""
    files = sorted(ab.RUNS.glob("*.json"), reverse=True) if ab.RUNS.exists() else []
    for f in files:
        if f.name.endswith("_done.json"):
            continue
        try:
            c = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        if not c.get("label") and not c.get("automation") and c.get("tickers"):
            return f.stem
    return None


def page_automation():
    from datetime import time as dtime
    from lib import automation as au
    ui_header("Automation", "The agents run by themselves as soon as something is due: news and forecasts on a schedule, annual report "
              "and earnings review as soon as new results are filed with the SEC. A Windows task checks daily and after "
              "login; Windows catches up on missed checks. The monthly budget caps the costs.")
    cfg = au.load_config()
    on = bool(cfg.get("enabled"))
    inst = au.task_installed() if on else False
    spent, hist = au.month_spend(), au.history(20)
    last = hist[0] if hist else None
    nxt = au.next_check(cfg["time"]) if on else None
    ui_kpis([("Status", "on" if inst else ("on, task missing" if on else "off"), "Windows Task Scheduler"),
             ("Next check", nxt.strftime("%d %b %H:%M") if nxt else "–", "and after every login"),
             (f"Budget {date.today().strftime('%b %Y')}", f"${spent:.2f} / ${float(cfg['budget_usd'] or 0):.0f}",
              "app runs and chat"),
             ("Last check", RESULT_DE.get(last["result"], last["result"]) if last else "–",
              last["ts"][:16].replace("T", " ") if last else "none yet")])
    with st.container(border=True):
        st.markdown("<div class='ui-step'><span class='ui-num'>1</span><b>Portfolio</b></div>", unsafe_allow_html=True)
        src = cfg.get("source") or {}
        lr = _last_portfolio_run()
        if src.get("tickers"):
            st.markdown("".join(f"<span class='ui-pill'>{escape(t)}</span>" for t in src["tickers"]) +
                        f"<div class='small'>{len(src['tickers'])} holdings · taken from the run of "
                        f"{escape('.'.join(reversed(str(src.get('from_run', ''))[:10].split('-'))))}</div>", unsafe_allow_html=True)
        else:
            st.caption("No portfolio yet – start a run under Analysis once, then take it over here.")
        wt = au.watch_tickers(cfg, src.get("tickers") or [])
        if wt:
            st.markdown("<div class='small'>Watchlist: " + "".join(f"<span class='ui-pill'>{escape(t)}</span>" for t in wt)
                        + "</div>", unsafe_allow_html=True)
        if lr and lr != src.get("from_run") and st.button("Take over portfolio from last run", icon=":material/sync:"):
            cfg["source"] = au.source_from_run(lr)
            au.save_config(cfg)
            st.rerun()
    with st.form("auto_form"):
        st.markdown("<div class='ui-step'><span class='ui-num'>2</span><b>Agents and schedule</b></div>", unsafe_allow_html=True)
        n_t = len(src.get("tickers") or []) or 1
        agents = {}
        for k, name, kind, _, d in au.AGENTS:
            a = cfg["agents"].get(k, {})
            c1, c2, c3 = st.columns([1.3, 1.2, 2])
            a_on = c1.toggle(name, value=bool(a.get("on")), key=f"au_on_{k}")
            days = None
            if kind == "takt":
                cur = int(a.get("days") or d)
                opts = sorted(set(AUTO_DAYS) | {cur})
                days = c2.selectbox("Schedule", opts, index=opts.index(cur), key=f"au_d_{k}", label_visibility="collapsed",
                                    format_func=lambda x: AUTO_DAYS.get(x, f"every {x} days"))
            else:
                c2.markdown(f"<div class='small' style='padding-top:9px'>{escape(au.EVENT_TEXT[k])}</div>",
                            unsafe_allow_html=True)
            per = au.est_usd(k, n_t) * (n_t if k in ("forecast", "annual_report", "earnings_review", "committee") else 1)
            note = (f"approx. ${au.est_usd(k, n_t):.2f} per holding" if k in ("annual_report", "earnings_review", "committee")
                    else f"approx. ${per:.2f} per run")
            if k == "committee":
                note += " · up to 60 min per holding; runs after new results or when the last vote is older than the schedule"
            c3.markdown(f"<div class='small' style='padding-top:9px'>{note}</div>", unsafe_allow_html=True)
            agents[k] = {"on": a_on, "days": days}
        bon = st.checkbox("Also run Weekly Brief and Portfolio Review after new quarterly results or an annual report",
                          value=bool(cfg.get("brief_on_new_numbers", True)))
        w1, w2 = st.columns(2)
        wl_on = w1.checkbox("Include watchlist (news and calendar)", value=bool(cfg.get("watchlist", True)),
                            help="Stocks from the watchlist on the Portfolio page")
        wl_res = w2.checkbox("Also annual report and earnings review for the watchlist", value=bool(cfg.get("watchlist_research")),
                             help="About $0.13 per stock and new 10-K or quarterly filing")
        st.markdown("<div class='ui-step' style='margin-top:10px'><span class='ui-num'>3</span><b>Time, budget, model</b></div>",
                    unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        hh, mm = (int(x) for x in cfg["time"].split(":"))
        tm = c1.time_input("Daily check at", value=dtime(hh, mm), step=900)
        bud = c2.number_input("Monthly budget (USD)", min_value=0.0, value=float(cfg["budget_usd"] or 0), step=1.0,
                              help="0 = no limit. Counts all app runs and chat questions of the current month.")
        models = model_options()
        if cfg.get("model") and cfg["model"] not in models:
            models.append(cfg["model"])
        mdl = c3.selectbox("Model", models, index=models.index(cfg["model"]) if cfg.get("model") in models else 0,
                           accept_new_options=True)
        b1, b2, _ = st.columns([1.3, 1, 3])
        save = b1.form_submit_button("Save" if on else "Save and switch on", type="primary")
        off = b2.form_submit_button("Switch off") if on else False
    if save or off:
        cfg.update(agents=agents, brief_on_new_numbers=bon, time=tm.strftime("%H:%M"), budget_usd=bud, model=mdl,
                   watchlist=wl_on, watchlist_research=wl_res)
        if off:
            ok, msg = au.remove_task()
            cfg["enabled"] = False
            au.save_config(cfg)
            st.toast("Automation switched off")
            st.rerun()
        if not (cfg.get("source") or {}).get("tickers"):
            au.save_config(cfg)
            st.error("First take over a portfolio under 1.")
        else:
            ok, msg = au.install_task(cfg["time"])
            cfg["enabled"] = ok
            au.save_config(cfg)
            if ok:
                st.toast("Automation switched on")
                st.rerun()
            st.error(f"Windows task not created: {msg}")
    with st.container(border=True):
        st.markdown("<div class='ui-step'><span class='ui-num'>4</span><b>Preview and test</b></div>", unsafe_allow_html=True)
        c1, c2, _ = st.columns([1.2, 1.2, 3])
        if c1.button("What would be due now?", icon=":material/visibility:"):
            with st.spinner("Checking SEC filings and last runs …"):
                try:
                    st.session_state["auto_due"] = au.due()
                except Exception as ex:
                    st.error(f"Preview failed: {ex}")
        if c2.button("Check and start now", icon=":material/play_arrow:"):
            with st.spinner("Checking what is due …"):
                r = au.tick(force=True)
            if r.get("result") == "gestartet":
                st.session_state["setup_tab_next"] = "Analysis"
                st.session_state.pop("auto_due", None)
                st.rerun()
            st.info(f"No run started: {RESULT_DE.get(r.get('result'), r.get('result'))}"
                    + (f" ({r['why']})" if r.get("why") else "")
                    + ". Automation only starts what is due on its schedule. For an immediate analysis choose "
                      "“Analysis” above; single companies under Company research → “Rebuild reports”.")
        d = st.session_state.get("auto_due")
        if d:
            if not d["steps"]:
                st.caption("Nothing is due right now." + (f" Reason: {d['reason']}" if d.get("reason") else ""))
            else:
                ui_kpis([("Due", str(len(d["steps"])), "Steps"), ("Cost", f"approx. ${d['usd']:.2f}", "estimate"),
                         ("Budget left", f"{d['left']:.2f} USD" if d.get("left") is not None else "no limit", "this month")])
                st.markdown("<div class='ui-plan'>" + "".join(
                    f"<div class='ui-pcard'><div class='t'>{escape(STEP_ICON.get(x['step'], x['step']))}</div>"
                    f"<div class='m'>{escape(x['ticker'])}</div><div class='m'>{escape(str(x['reason']))[:140]}</div></div>"
                    for x in d["steps"]) + "</div>", unsafe_allow_html=True)
            if d.get("dropped"):
                st.caption("Deferred because of the budget: " + ", ".join(f"{STEP_ICON.get(x['step'], x['step'])} {x['ticker']}"
                                                                         for x in d["dropped"]))
    if hist:
        with st.expander(f"Last checks ({len(hist)})"):
            html_table(["Time", "Result", "Steps", "Note"], [
                [escape(h["ts"][:16].replace("T", " ")), escape(RESULT_DE.get(h["result"], h["result"])),
                 escape(", ".join(h.get("steps") or [])[:160]),
                 escape((h.get("why") or "") + (f" · deferred: {', '.join(h['dropped'])}" if h.get("dropped") else ""))[:160]]
                for h in hist])


def _page_analysis():
    lr = ab.latest_run()
    if lr and ab.run_status(lr)["alive"]:
        ui_header("Analysis running", "The agents keep working in the background, even if you switch or close the page.")
        progress(lr)
        return
    ui_header("Start analysis", "Choose a portfolio, check the plan, start – annual reports, earnings reviews, "
                                 "news, portfolio review and weekly brief run one after another in the background.")
    with st.container(border=True):
        st.markdown("<div class='ui-step'><span class='ui-num'>1</span><b>Choose portfolio</b></div>", unsafe_allow_html=True)
        c1, c2 = st.columns([1.2, 1])
        with c1:
            from lib import portfolios as pf
            src = st.segmented_control("Source", ["Saved portfolio", "Existing file", "Upload file"],
                                       default="Saved portfolio", label_visibility="collapsed")
            path, saved = None, None
            if src == "Saved portfolio":
                its = pf.items()
                act = pf.active()
                ids = [x["id"] for x in its]
                sid = st.selectbox("Portfolio", ids, index=ids.index(act["id"]) if act and act["id"] in ids else 0,
                                   format_func=lambda i: next(x["name"] for x in its if x["id"] == i),
                                   label_visibility="collapsed")
                saved = pf.get(sid)
            elif src == "Upload file":
                up = st.file_uploader("Upload CSV", type=["csv"], label_visibility="collapsed")
                if up:
                    path = ab.save_upload(up.name, up.getvalue())
            else:
                files = ab.sample_files()
                if files:
                    nice = {"sample_transactions_vfc_filed.csv": "Model portfolio Valley Forge, rebuilt from 13F filings (transactions)",
                            "sample_transactions_vfc_quarter.csv": "Model portfolio Valley Forge, quarter-end (transactions)",
                            "sample_portfolio_vfc.csv": "Model portfolio Valley Forge (13F Q3 2026, weights only)",
                            "sample_portfolio.csv": "Model portfolio Big Tech and Europe (14 stocks)",
                            "sample_transactions.csv": "Model transactions (with portfolio history)"}
                    path = st.selectbox("File", files, label_visibility="collapsed",
                                        format_func=lambda p: nice.get(p.name, p.name))
        with c2:
            st.markdown("<div class='small'><b>Formats</b><br>Weights <code>ticker,weight</code> · share counts "
                        "<code>ticker,shares</code> (also with semicolons, German number format, columns such as Gewicht or "
                        "Stück, ISIN instead of ticker) · broker exports (Trade Republic, Scalable, Smartbroker). With "
                        "transactions the app also shows portfolio value, return vs. the MSCI ACWI, contributions and "
                        "your decisions.</div>", unsafe_allow_html=True)
        if not path and not saved:
            return
        try:
            if saved:
                info = saved_info_cached(saved["id"], json.dumps(saved, sort_keys=True))
                path = saved["id"]
            else:
                info = inspect_cached(str(path), Path(path).stat().st_mtime)
        except Exception as e:
            st.error(f"File not readable: {e}")
            return
        kind = {"weights": "Weights", "shares": "Share counts", "transactions": "Transactions"}[info["kind"]]
        ui_kpis([("Detected as", kind, saved["name"] if saved else Path(path).name), ("Positions", str(len(info["positions"])), "in the file")]
                + ([("Bookings", str(info.get("n_bookings")), "buys, sells, dividends")] if info.get("n_bookings") else []))
        for x in info["issues"][:5]:
            st.caption(f"Note: {x}")
        pos = info["positions"]
        if pos:
            with st.expander("View positions"):
                cols = list(pos[0].keys())
                fmt = lambda v: "" if v is None else (f"{v:,.4g}" if isinstance(v, float) else escape(str(v)))
                html_table([escape(str(c)) for c in cols], [[fmt(r.get(c)) for c in cols] for r in pos])
    with st.container(border=True):
        st.markdown("<div class='ui-step'><span class='ui-num'>2</span><b>Scope</b></div>", unsafe_allow_html=True)
        tickers = st.multiselect("Stocks for the research agents", info["tickers"], default=info["tickers"][:15])
        o1, o2 = st.columns([1, 1.4])
        with o1:
            models = model_options()
            model = st.selectbox("Model", models, key="run_model", accept_new_options=True,
                                 help="Pick a model or type any OpenRouter model ID. The list comes from Settings → "
                                      "Advanced; the cost estimate below is based on Claude Haiku.")
        with o2:
            st.write("")
            comm = st.toggle("Include Investment Committee", value=False,
                             help="Slow and expensive: up to 90 minutes and about $1–2 per stock, often no price target.")
        all_agents = [k for k in ab.DEFAULT_STEPS if k != "forecast"]
        agents = st.multiselect("Agents to run", all_agents, default=all_agents, format_func=lambda k: STEP_ICON.get(k, k),
                                help="Deselect agents you do not need: they are left out of the plan and cost nothing. "
                                     "Agents whose results are still current are skipped anyway. The Weekly Brief uses "
                                     "the latest news digest and portfolio review it finds.")
        only = None if set(agents) == set(all_agents) else list(agents)
    with st.container(border=True):
        st.markdown("<div class='ui-step'><span class='ui-num'>3</span><b>Check plan and start</b></div>",
                    unsafe_allow_html=True)
        if st.button("Create plan", icon=":material/checklist:"):
            with st.spinner("Checking SEC filings and existing reports …"):
                st.session_state["plan"] = ab.make_plan(tickers, include_committee=comm, only=only)
                st.session_state["plan_for"] = (str(path), tuple(tickers), comm, tuple(agents))
        plan = st.session_state.get("plan")
        if plan and st.session_state.get("plan_for") == (str(path), tuple(tickers), comm, tuple(agents)):
            groups = {}
            for x in plan["steps"]:
                groups.setdefault(x["step"], []).append(x)
            cards = []
            for step, xs in groups.items():
                m, u = ab.EST.get(step, (ab.NEWS_PER_TICKER[0] * len(tickers), ab.NEWS_PER_TICKER[1] * len(tickers))) \
                    if step != "news" else (ab.NEWS_PER_TICKER[0] * len(tickers), ab.NEWS_PER_TICKER[1] * len(tickers))
                n = len(xs)
                who = ", ".join(sorted({x["ticker"] for x in xs}))
                why = escape(xs[0]["reason"])[:140]
                cards.append(f"<div class='ui-pcard' title='{why}'><div class='t'>{escape(STEP_ICON.get(step, step))}</div>"
                             f"<div class='m'>{escape(who)}</div><div class='m'>approx. {m * (n if step not in ('news', 'portfolio', 'brief') else 1):.0f} min · "
                             f"{u * (n if step not in ('news', 'portfolio', 'brief') else 1):.2f} USD</div><div class='m'>{why}</div></div>")
            ui_kpis([("Steps", str(len(plan["steps"])), "will run"), ("Duration", f"approx. {plan['minutes']} min", "from past runs"),
                     ("Cost", f"approx. ${plan['usd']:.2f}", "OpenRouter"),
                     ("Without SEC report", str(len(plan["skipped"])), "news and portfolio only")])
            st.markdown("<div class='ui-plan'>" + "".join(cards) + "</div>", unsafe_allow_html=True)
            if plan.get("no_prices"):
                st.warning("For " + ", ".join(plan["no_prices"]) + " Yahoo finds no current quotes. Usually the "
                           "ticker is wrong (Yahoo format: SAP.DE, BRK-B, 7203.T) or the stock is delisted. These "
                           "stocks are missing from value and metrics – please correct them in the CSV.",
                           icon=":material/warning:")
            if plan["skipped"]:
                why = {"no SEC filings - covered by news tracker and portfolio view":
                       "not an SEC filer (e.g. listed only in Europe)",
                       "no CIK (not an SEC filer)": "not found at the SEC"}
                st.markdown("<div class='small'>Without SEC report (no research reports, but news, portfolio review "
                            "and brief): " + "".join(
                                f"<span class='ui-pill' title='{escape(why.get(x['reason'], x['reason']))}'>"
                                f"{escape(x['ticker'])}</span>" for x in plan["skipped"]) + "</div>",
                            unsafe_allow_html=True)
            if plan["committee_held"]:
                st.caption(f"Committee would be due for {len(plan['committee_held'])} stocks but is switched off.")
            if not ab.load_settings()["openrouter"]:
                st.error("First enter the OpenRouter key under Settings.")
            elif st.button("Start analysis", type="primary", icon=":material/play_arrow:"):
                from lib import portfolios as pf
                pid = saved["id"] if saved else pf.ensure(info)
                try:
                    if pf.load().get("active") != pid:      # Ergebnisse landen im Arbeitsbereich dieses Portfolios
                        pf.switch(pid)
                except Exception as ex:
                    st.error(f"Could not switch to this portfolio: {ex}")
                    return
                stamp = ab.start_run(info, tickers, include_committee=comm, model=model, extra={"portfolio_id": pid},
                                     steps=(only + (["committee"] if comm else [])) if only is not None else None)
                pf.mark_run(pid, stamp)
                st.session_state.pop("plan", None)
                st.toast(f"Analysis started ({stamp})")
                time.sleep(1)
                st.rerun()
    if lr:
        stt = ab.run_status(lr)
        if stt["done"]:
            with st.expander(f"Last run {lr.replace('_', ' ')}: " + ("completed" if stt["done"].get("ok") else "with errors")):
                show_steps(stt)


@st.cache_data(show_spinner="Reading portfolio …")
def inspect_cached(path, mtime):
    return ab.inspect_portfolio(path)


@st.cache_data(show_spinner="Reading portfolio …")
def saved_info_cached(pid, signature):
    from lib import portfolios as pf
    return pf.info(json.loads(signature))


def show_steps(stt, running=False):
    """Schritte als Zeitleiste: erledigt (gruen/rot), laufend (blau)."""
    items = []
    for x in stt["steps"]:
        ok = x.get("ok")
        cost = f" · {x['cost_usd']:.3f} USD" if isinstance(x.get("cost_usd"), (int, float)) else ""
        note = escape(str(x.get("error") or ""))[:160]
        items.append(f"<div class='ui-tli {'ok' if ok else 'no'}'><b>{escape(STEP_ICON.get(x['step'], x['step']))}</b> "
                     f"<span class='ui-pill'>{escape(x['ticker'])}</span><div class='m'>{x.get('seconds', '–')} s{cost}"
                     f"{' · ' + note if note else ''}</div></div>")
    if running:
        items.append("<div class='ui-tli run'><b>Next step running …</b><div class='m'>Details in the live log</div></div>")
    if items:
        st.markdown("<div class='ui-tl'>" + "".join(items) + "</div>", unsafe_allow_html=True)
    if stt["done"] and stt["done"].get("error"):
        st.error(stt["done"]["error"])


def progress(stamp):
    @st.fragment(run_every=5)
    def _box():
        stt = ab.run_status(stamp)
        n, tot = len(stt["steps"]), stt["total"] or max(len(stt["steps"]), 1)
        cost = sum(x.get("cost_usd") or 0 for x in stt["steps"])
        mins = sum(x.get("seconds") or 0 for x in stt["steps"]) / 60
        state = ("completed" if stt["done"].get("ok") else "finished with errors") if stt["done"] else \
            ("running" if stt["alive"] else "interrupted")
        ui_kpis([("Status", state, f"started {stt['cfg']['started'][11:16]}"), ("Steps", f"{n} of {tot}", "done"),
                 ("Runtime", f"{mins:.0f} min", "so far"), ("Cost", f"{cost:.2f} USD", "so far")])
        st.progress(min(n / tot, 1.0))
        show_steps(stt, running=stt["alive"] and not stt["done"])
        with st.expander("Live log"):
            st.code("\n".join(stt["tail"]) or "…", language=None)
        if stt["alive"] and not stt["done"]:
            if st.session_state.get("confirm_stop") == stamp:
                st.warning("Really stop the run? Finished steps are kept, the running step is lost.")
                b1, b2, _ = st.columns([1, 1, 4])
                if b1.button("Yes, stop", type="primary", key="stop_yes"):
                    ab.stop_run(stamp)
                    st.session_state.pop("confirm_stop", None)
                    st.rerun(scope="app")
                if b2.button("Keep running", key="stop_no"):
                    st.session_state.pop("confirm_stop", None)
                    st.rerun(scope="fragment")
            elif st.button("Stop run", icon=":material/stop_circle:", key="stop_ask"):
                st.session_state["confirm_stop"] = stamp
                st.rerun(scope="fragment")
        if stt["done"] or not stt["alive"]:
            c1, c2 = st.columns([1, 4])
            c1.page_link(PAGE_OBJ["home"], label="To overview", icon=":material/space_dashboard:")
            if c2.button("New analysis"):
                st.rerun(scope="app")
    _box()


# =============================================================== Home
def setup_items():
    """Einrichtungs-Checkliste fuer das Cockpit: (erledigt, Titel, Hinweis, Ziel)."""
    from lib import automation as au
    s = ab.load_settings()
    acfg = au.load_config()
    keys = s["openrouter"] and s["SEC_USER_AGENT"]
    tick = current_tickers()
    brief = ab.latest_brief()[0] is not None
    n = len((acfg.get("source") or {}).get("tickers") or tick)
    return [(keys, "API keys and monthly budget",
             f"OpenRouter and SEC set · budget ${float(acfg.get('budget_usd') or 0):.0f} per month" if keys
             else "Enter OpenRouter key and SEC user agent", "settings"),
            (bool(tick), "Portfolio and watchlist", f"{n} holdings" if tick else "Choose or upload a file", "Analysis"),
            (brief, "First run of all agents", "Weekly brief available" if brief else "run all agents once",
             "Analysis"),
            (bool(acfg.get("enabled")), "Switch on automation",
             f"checks daily at {acfg.get('time')}" if acfg.get("enabled") else "then the agents run by themselves",
             "Automation")]


def setup_card():
    items = setup_items()
    done = sum(1 for x in items if x[0])
    if done == len(items):
        return
    rows = "".join(f"<div class='ui-ck {'ok' if ok else ''}'><span class='ico'>{'✓' if ok else ''}</span><div>"
                   f"<b>{escape(t)}</b><div class='m'>{escape(m)}</div></div></div>" for ok, t, m, _ in items)
    with st.container(border=True):
        st.markdown(f"<div class='ui-ckh'><b>Setup · {done} of {len(items)} done</b>"
                    f"<span class='ui-pill run'>{round(done / len(items) * 100)} %</span></div>{rows}", unsafe_allow_html=True)
        nxt = next(x for x in items if not x[0])
        if st.button(f"Next: {nxt[1]}", icon=":material/arrow_forward:", key="setup_next"):
            if nxt[3] == "settings":
                go("settings")
            st.session_state["setup_tab_next"] = nxt[3]
            go("run")


def automation_strip():
    """Kleine Zeile im Cockpit, wenn die Automatik an ist: naechste Pruefung, Budget, letzte Pruefung."""
    from lib import automation as au
    cfg = au.load_config()
    if not cfg.get("enabled"):
        return
    last = (au.history(1) or [None])[0]
    nxt = au.next_check(cfg.get("time", "07:00"))
    bud = float(cfg.get("budget_usd") or 0)
    tip = (", ".join(last.get("steps") or []) or last.get("why") or "") if last else ""
    st.markdown("<div class='ui-bar' style='flex-direction:row;flex-wrap:wrap;gap:8px;padding:0 0 8px'>"
                f"<span class='ui-pill run'>Automation on · next check {nxt.strftime('%d %b %H:%M')}</span>"
                f"<span class='ui-pill'>Budget ${au.month_spend():.2f} / ${bud:.0f}</span>"
                + (f"<span class='ui-pill' title='{escape(tip)}'>Last check {escape(last['ts'][5:10] + ' ' + last['ts'][11:16])}: "
                   f"{escape(RESULT_DE.get(last['result'], last['result']))}</span>" if last else "")
                + "</div>", unsafe_allow_html=True)


def page_home():
    """Ueberblick: Kennzahlen und Brief oben, Handlungsbedarf mit Buttons links, Termine und Meldungen rechts."""
    from lib import home_data as hd
    from brief_view import render_brief
    from home_view import render_home
    setup_card()
    automation_strip()
    refresh = st.session_state.pop("home_refresh", False)
    payload = hd.home_payload(current_tickers() or None, refresh=refresh)
    if not payload["positions"]:
        ui_header("Agent brief")
        st.info("No results yet – first start a run under Setup and automation.")
        return
    res = render_home({**payload, "part": "top"}, key="home_top")
    if res.refresh:
        st.session_state["home_refresh"] = True
        st.rerun()
    if res.pdf:
        st.session_state["home_pdf"] = not st.session_state.get("home_pdf", False)
        st.session_state["home_doc"] = False
    if res.doc:
        st.session_state["home_doc"] = not st.session_state.get("home_doc", False)
        st.session_state["home_pdf"] = False
    _home_open(res.open)
    if st.session_state.get("home_pdf"):
        pdfs = sorted((ab.AIF / "reports").glob("brief_*/brief_*.pdf"), key=lambda p: p.stat().st_mtime)
        with st.container(border=True):
            c1, c2, c3 = st.columns([5, 1.4, 1])
            c1.markdown("**Weekly brief (PDF)**")
            if pdfs:
                c2.download_button("Download", pdfs[-1].read_bytes(), file_name=pdfs[-1].name, mime="application/pdf",
                                   icon=":material/download:")
            if c3.button("Close", key="home_pdf_close"):
                st.session_state["home_pdf"] = False
                st.rerun()
            if pdfs:
                for img in pdf_pages(str(pdfs[-1]), pdfs[-1].stat().st_mtime):
                    st.image(img, width="stretch")
            else:
                st.info("No brief PDF yet.")
    if st.session_state.get("home_doc"):
        with st.container(border=True):
            c1, c3 = st.columns([6, 1])
            c1.markdown("**Weekly brief with fact check** – hover over a number to see source and passage.")
            if c3.button("Close", key="home_doc_close"):
                st.session_state["home_doc"] = False
                st.rerun()
            embed("weekly_brief.html", 2400)
    bp = hd.brief_payload()
    left, right = st.columns([1.7, 1])
    with left:
        if bp:
            rb = render_brief({**bp, "mode": "overview"}, key="ov_brief")
            if rb.act:
                _set_action(rb.act)
            if rb.open:
                _home_open({"page": rb.open.get("page") or "research", "t": rb.open.get("t")})
            if rb.news:
                go("news")
        else:
            st.info("No brief yet – actions appear after the next run.")
    with right:
        rs = render_home({**payload, "part": "side"}, key="home_side")
        _home_open(rs.open)
        insights_section(compact=True)


def _home_open(o):
    if not o:
        return
    target = o.get("page")
    if target == "research_wb" and o.get("t"):         # Thesen-Ausloeser: direkt in die Thesis Workbench
        try:
            from lib import thesis_workbench as tw
            iss = tw.open_issues(o["t"].upper())
            if iss:
                st.session_state[f"wb_tid_{o['t'].upper()}"] = iss[0]["id"]
            st.session_state[f"co_tab_next_{o['t']}"] = "theses"
        except Exception:
            pass
        target = "research"
    if target == "research" and o.get("t"):
        st.session_state["company"] = o["t"]
        st.session_state.pop("report_id", None)
    go(target if target in PAGE_OBJ else "home")


def _set_action(a):
    """Button im Handlungsbedarf: Status mit dem aktuellen Ausloeser-Fingerabdruck speichern."""
    from lib import action_state as acs
    t = str(a.get("t") or "").upper()
    data, _ = ab.latest_brief()
    trig = next((p.get("triggers") for p in (data or {}).get("positions", []) if p["ticker"].upper() == t), [])
    acs.set_state(t, trig, a.get("state"), a.get("note", ""))
    st.rerun()


def page_brief():
    from lib import home_data as hd
    from brief_view import render_brief
    payload = hd.brief_payload()
    if not payload:
        ui_header("Weekly Brief")
        st.info("No brief yet – first start a run under Setup and automation.")
        return
    res = render_brief(payload)
    if res.open:
        st.session_state["company"] = res.open["t"]
        st.session_state.pop("report_id", None)
        go("research")
    if res.news:
        go("news")
    if res.doc:
        st.session_state["brief_doc"] = not st.session_state.get("brief_doc", False)
    pdfs = sorted((ab.AIF / "reports").glob("brief_*/brief_*.pdf"))
    if pdfs:
        st.download_button("Download brief as PDF", pdfs[-1].read_bytes(), file_name=pdfs[-1].name,
                           mime="application/pdf", icon=":material/download:")
    if st.session_state.get("brief_doc"):
        st.divider()
        st.caption("The brief as a document, as written by the Brief agent – every number with its fact-check marking.")
        embed("weekly_brief.html", 2400)


def embed(name, height):
    html = ab.site_page(name)
    if not html:
        st.info("Not available yet – start a run first or rebuild the dashboard under Log.")
        return
    components.html(html, height=height, scrolling=True)


def _eur(v, d=0):
    return "–" if v is None else ("−€" if v < 0 else "€") + f"{abs(v):,.{d}f}"


def _pct(v, d=1):
    return "–" if v is None else f"{v * 100:.{d}f}%"


def _ddmm(s_):
    return f"{int(s_[8:10])} {MON_DE[int(s_[5:7]) - 1]} {s_[2:4]}" if s_ and len(s_) >= 10 else "–"


CH_PAL = ["#A87B1F", "#2E6FC0", "#B4472F", "#008F8C", "#7B4FA0", "#3E8E4E", "#C25E9A", "#A0522D", "#888780"]
CH_CSS = """<style>
.hbx{display:flex;flex-direction:column;gap:7px}.hbr{display:flex;align-items:center;gap:10px;font-size:calc(15.5px*var(--bfs,1))}
.hbl{width:9.5em;flex:none;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.hbt{flex:1;display:flex;flex-direction:column;gap:2px}
.hbb{height:8px;border-radius:3px;min-width:1px}.hbv{width:8.5em;flex:none;text-align:right;white-space:nowrap}
.mcx{display:flex;align-items:flex-end;gap:6px;height:190px;padding-top:18px}.mcc{flex:1;display:flex;flex-direction:column;align-items:center;gap:4px;min-width:0}
.mcs{width:100%;max-width:46px;display:flex;flex-direction:column-reverse;border-radius:4px;overflow:hidden}.mcs i{display:block}
.mcl{font-size:calc(13.5px*var(--bfs,1));color:rgba(128,128,128,1)}.mct{font-size:calc(13px*var(--bfs,1));color:rgba(128,128,128,1);white-space:nowrap}
.chl{display:flex;flex-wrap:wrap;gap:4px 14px;margin-top:8px;font-size:calc(14.5px*var(--bfs,1));color:rgba(128,128,128,1)}
.chl i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px;vertical-align:-1px}
</style>"""
MON_DE = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _hbars(rows, labels, colors=("#B89A5A", "#B4B2A9"), fmt=None):
    """Horizontale Balkenpaare als HTML (ohne pyarrow): rows = [(Beschriftung, Wert A, Wert B)]."""
    fmt = fmt or (lambda v: _pct(v, 1))
    mx = max([max(a or 0, b or 0) for _, a, b in rows] + [1e-9])
    out = [CH_CSS, "<div class='hbx'>"]
    for lab, a, b in rows:
        bars = "".join(f"<div class='hbb' style='width:{(v or 0) / mx * 100:.1f}%;background:{c}' "
                       f"title='{escape(l)}: {fmt(v)}'></div>" for v, c, l in ((a, colors[0], labels[0]), (b, colors[1], labels[1])))
        out.append(f"<div class='hbr'><span class='hbl' title='{escape(lab)}'>{escape(lab)}</span><div class='hbt'>{bars}</div>"
                   f"<span class='hbv'>{fmt(a)} <span class='small'>/ {fmt(b)}</span></span></div>")
    out.append("</div><div class='chl'>" + "".join(f"<span><i style='background:{c}'></i>{escape(l)}</span>"
                                                   for c, l in zip(colors, labels)) + "</div>")
    return "".join(out)


def _month_bars(months):
    """Gestapelte Monatssaeulen (EUR je Titel) als HTML."""
    tot = {}
    for m in months:
        for t, v in m["items"].items():
            tot[t] = tot.get(t, 0) + v
    ticks = sorted(tot, key=lambda t: -tot[t])
    col = {t: CH_PAL[i % len(CH_PAL)] for i, t in enumerate(ticks)}
    mx = max([sum(m["items"].values()) for m in months] + [1e-9])
    cols = []
    for m in months:
        s = sum(m["items"].values())
        segs = "".join(f"<i style='height:{v / mx * 150:.1f}px;background:{col[t]}' title='{escape(t)}: {_eur(v, 2)}'></i>"
                       for t, v in sorted(m["items"].items(), key=lambda x: -tot[x[0]]) if v > 0)
        mm = int(m["m"][5:7])
        cols.append(f"<div class='mcc'><span class='mct'>{_eur(s) if s else ''}</span><div class='mcs'>{segs}</div>"
                    f"<span class='mcl'>{MON_DE[mm - 1]}</span></div>")
    legend = "".join(f"<span><i style='background:{col[t]}'></i>{escape(t)}</span>" for t in ticks)
    return CH_CSS + f"<div class='mcx'>{''.join(cols)}</div><div class='chl'>{legend}</div>"


def _received_dividends(days=365):
    """Tatsaechlich erhaltene Dividenden (brutto laut Export) der letzten 12 Monate aus der Buchungsliste."""
    from datetime import date as _d, timedelta as _td
    from lib import home_data as hd
    try:
        dash = json.load(open(ab.AIF / "research" / "portfolio_dashboard.json", encoding="utf-8"))
        tx = ((dash.get("performance") or {}).get("transactions")) or hd._transactions_fallback()
    except Exception:
        return None
    if not tx:
        return None
    since = (_d.today() - _td(days=days)).isoformat()
    return sum(x.get("amount") or 0 for x in tx if x.get("type") == "dividend" and x.get("date", "") >= since)


def _xlsx_ready():
    """Excel-Dateien brauchen openpyxl. Fehlt das Paket, scheitert der Download erst beim Klick ohne Erklaerung."""
    import importlib.util
    return importlib.util.find_spec("openpyxl") is not None


XLSX_HINT = "Excel export needs the package openpyxl. Install it with: pip install openpyxl, then restart the app."


def _xl_dl(sheets_fn, name, key, label="Excel"):
    """Kleiner Download-Knopf (rechtsbuendig); die Tabelle wird erst beim Klick gebaut."""
    from lib import downloads as dl

    def _build():
        return dl._xlsx({k: (v if isinstance(v, pd.DataFrame) else pd.DataFrame(v)) for k, v in sheets_fn().items()})
    _, c = st.columns([6, 1.2])
    c.download_button(label, _build, file_name=name, key=key, icon=":material/download:", width="stretch",
                      mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                      disabled=not _xlsx_ready(), help=None if _xlsx_ready() else XLSX_HINT)


def _flat(rows):
    """Listen in Zellen als Text (z. B. 'via' bei der ETF-Durchschau)."""
    return [{k: (", ".join(map(str, v)) if isinstance(v, (list, tuple)) else v) for k, v in r.items()
             if not isinstance(v, dict)} for r in rows or []]


def dividends_section():
    """Dividendenkalender: erwartete Zahlungen der naechsten 12 Monate, Rendite je Position, naechste Ex-Tage."""
    from lib import dividends as dv
    from lib.pipeline import portfolio_positions
    pos = portfolio_positions()
    if not pos:
        return
    with st.container(border=True):
        h1, h2 = st.columns([5, 1])
        h1.markdown("**Dividends** <span class='ii' data-tip='Expected payments for the next 12 months, projected from each holding’s last 12 months of dividends (announced ex-dates from Yahoo first), gross before tax, converted to EUR via your position value. Received = dividend bookings in your exports.'>i</span> <span class='small'>· expected for the next 12 months (gross, from the pattern of the "
                    "last 12 months; announced ex-dates from Yahoo first) and actually received</span>",
                    unsafe_allow_html=True)
        refresh = h2.button("", key="div_rf", icon=":material/refresh:", help="Reload dividend data")
        try:
            with st.spinner("Loading dividend data …"):
                d = dv.payload(pos, refresh=refresh)
        except Exception as ex:
            st.caption(f"Dividend data not available: {ex}")
            return
        nxt = d["upcoming"][0] if d["upcoming"] else None
        got = _received_dividends()
        ui_kpis([("Expected, next 12 months", _eur(d["total_eur"]), f"for your portfolio · {d['payers']} of {len(d['rows'])} holdings pay"),
                 ("Received, last 12 months", _eur(got) if got is not None else "–", "from your bookings"),
                 ("Dividend yield", _pct(d["yield"], 2), "expected, on portfolio value"),
                 ("Next ex-date", escape(nxt["t"]) if nxt else "–",
                  (_ddmm(nxt["next_ex"]) + (" announced" if nxt["announced"] else " estimated")) if nxt else "no date")])
        if d["total_eur"]:
            st.markdown("<div class='small' style='margin-top:6px'>Expected payments per month (ex-date), in €</div>"
                        + _month_bars(d["months"]), unsafe_allow_html=True)
        rows = [r for r in d["rows"] if r["income"]]
        if rows:
            html_table(["Holding", "Yield", "Dividend per share (12 m)", "Expected for you p.a.", "Frequency", "Next ex-date"],
                       [[escape(r["t"]), _pct(r["yield"], 2),
                         f"{r['dps']:.2f} {escape(r['currency'] or '')}" if r["dps"] else "–", _eur(r["income"]),
                         escape(r["freq"] or "–"),
                         _ddmm(r["next_ex"]) + ("" if r["announced"] else " (estimated)") if r["next_ex"] else "–"] for r in rows])
        nopay = [r["t"] for r in d["rows"] if not r["income"]]
        if nopay:
            st.caption("No dividend in the last 12 months: " + ", ".join(nopay))
        _xl_dl(lambda: {"Dividends": _flat(d["rows"]), "Upcoming": _flat(d.get("upcoming"))},
               f"dividends_{date.today()}.xlsx", "div_xl")


def etf_section():
    """ETF-Durchschau und Vergleich mit einem Welt-ETF (FTSE All-World, MSCI ACWI, MSCI World)."""
    from lib import etf_lookthrough as el
    from lib.pipeline import portfolio_positions
    pos = portfolio_positions()
    if not pos:
        return
    with st.container(border=True):
        h1, h2 = st.columns([3.2, 2])
        h1.markdown("**Comparison with a world ETF** <span class='ii' data-tip='Compares your weights with a global index ETF: its top 10 holdings with index weight vs. your weight, the largest over- and underweights, and sector weights. Data from Yahoo via US-listed proxies with the same index (VT, ACWI, URTH).'>i</span> <span class='small'>· where your portfolio deviates from the world market (Yahoo: "
                    "top 10 and sectors of the ETF)</span>", unsafe_allow_html=True)
        ui = ab.load_ui()
        idx = h2.segmented_control("World ETF", list(el.WORLD), default=ui.get("world_etf") or "FTSE All-World",
                                   key="world_etf", label_visibility="collapsed") or "FTSE All-World"
        if idx != (ui.get("world_etf") or "FTSE All-World"):
            ab.save_ui(world_etf=idx)
        try:
            with st.spinner("Loading ETF data …"):
                w = el.world_compare(pos, idx)
        except Exception as ex:
            st.caption(f"ETF data not available: {ex}")
            w = None
        if w and w["has_data"]:
            over = max(w["rows"] + w["extra"], key=lambda r: r.get("diff", r.get("mine", 0)), default=None)
            under = min(w["rows"], key=lambda r: r["diff"], default=None)
            ui_kpis([("Overlap", _pct(w["overlap"], 1), f"with the top 10 of the {escape(idx)}"),
                     ("Your share in the top 10", _pct(w["mine_in_top"], 0), f"Index: {_pct(w['top10_share'], 0)}"),
                     ("Largest overweight", escape(over["t"]) if over else "–",
                      ("+" + _pct(over.get("diff", over.get("mine")), 1).lstrip("+")) if over else ""),
                     ("Largest underweight", escape(under["t"]) if under else "–", _pct(under["diff"], 1) if under else "")])
            c1, c2 = st.columns([1.3, 1])
            with c1:
                html_table(["Top 10 in the index", "Index", "Your portfolio", "Difference"],
                           [[f"<b>{escape(r['t'])}</b> <span class='small'>{escape(str(r['name'])[:28])}</span>",
                             _pct(r["index"], 1), _pct(r["mine"], 1) if r["mine"] else "–",
                             f"<span style='color:{'#1a7f4b' if r['diff'] > 0 else '#b42318'}'>{'+' if r['diff'] > 0 else ''}"
                             f"{_pct(r['diff'], 1).lstrip('+')}</span>"] for r in w["rows"]])
                if w["extra"]:
                    st.caption("Your largest positions outside the index top 10: "
                               + ", ".join(f"{escape(r['t'])} {_pct(r['mine'], 1)}" for r in w["extra"][:6]))
            with c2:
                st.markdown("<div class='small' style='margin-bottom:6px'>Sectors: your portfolio vs. the index</div>"
                            + _hbars([(x["s"], x["mine"], x["index"]) for x in w["sectors"][:11]], ("Your portfolio", idx)),
                            unsafe_allow_html=True)
            st.caption(f"Data source: {escape(w['proxy'])} ({escape(w['name'] or '')}) as US proxy with the "
                       f"same index, because Yahoo has no holdings data for the European UCITS versions"
                       + (" (VT tracks the FTSE Global All Cap, i.e. FTSE All-World plus small caps)." if w["proxy"] == "VT" else "."))
            _xl_dl(lambda: {"Top 10 vs index": _flat(w["rows"]), "Outside top 10": _flat(w["extra"]),
                            "Sectors": _flat(w["sectors"])}, f"world_etf_comparison_{date.today()}.xlsx", "wetf_xl")
        elif w is not None:
            st.caption("Yahoo currently has no holdings data for this ETF.")
    try:
        d = el.payload(pos)
    except Exception:
        return
    if not d["etfs"]:
        return
    with st.container(border=True):
        st.markdown("**ETF look-through** <span class='ii' data-tip='What your ETFs hold (top 10 and sectors from Yahoo) and where they overlap with stocks you hold directly; total weight = direct weight plus ETF weight times the share in the ETF.'>i</span> <span class='small'>· what your ETFs hold and where it doubles up with single "
                    "stocks (Yahoo: top 10 positions and sectors per ETF)</span>", unsafe_allow_html=True)
        top = d["rows"][0] if d["rows"] else None
        ui_kpis([("ETF share", _pct(d["etf_weight"]), f"{len(d['etfs'])} ETFs/Fonds"),
                 ("Looked through", _pct(d["covered_share"], 0), "of the ETF share (top 10)"),
                 ("Overlaps", str(len(d["overlaps"])), "held directly and in an ETF"),
                 ("Largest total position", escape(top["t"]) if top else "–", _pct(top["total"]) if top else "")])
        nodata = [e["t"] for e in d["etfs"] if not e["has_data"]]
        if nodata:
            st.caption("No holdings data at Yahoo (common for European UCITS ETFs): " + ", ".join(nodata))
        c1, c2 = st.columns([1.4, 1])
        with c1:
            html_table(["Holding", "Direct", "Via ETFs", "Total", "Held in"],
                       [[("<b>" if r["overlap"] else "") + escape(r["t"]) + ("</b>" if r["overlap"] else ""),
                         _pct(r["direct"]), _pct(r["etf"], 2), _pct(r["total"]), escape(", ".join(r["via"]) or "–")]
                        for r in d["rows"][:15]])
            st.caption("Bold = stock you hold directly that is also inside an ETF.")
            _xl_dl(lambda: {"Look-through": _flat(d["rows"]), "ETFs": _flat(d["etfs"]), "Sectors": _flat(d.get("sectors"))},
                   f"etf_lookthrough_{date.today()}.xlsx", "etf_xl")
        with c2:
            if d["sectors"]:
                st.markdown(_hbars([(x["s"], x["direct"], x["etf"]) for x in d["sectors"]], ("Direct", "Via ETFs")),
                            unsafe_allow_html=True)


def _portfolio_page(view, title):
    from lib import home_data as hd
    from portfolio_view import render_portfolio
    if view in ("analysis", "depot"):               # Zeitraeume je Karte; fehlen sie noch, einmal nachrechnen
        dash = hd._load(hd.RESEARCH / "portfolio_dashboard.json") or {}
        perf_ = dash.get("performance") or {}
        miss = (not dash.get("variants") or not perf_.get("attribution_periods")
                or not any(p_.get("rets") for p_ in dash.get("positions") or [])
                or (perf_.get("final_value") is not None
                    and not any(x.get("p") == "1 month" for x in perf_.get("attribution_periods") or [])))
        if dash and miss:
            c1, c2 = st.columns([5, 1.6])
            c1.caption("All periods (1M, YTD, 1Y, 3Y, 5Y, Max for the heatmap and contributions; 1, 3 and 5 years for "
                       "risk and optimisation) appear after one recalculation: prices from Yahoo, 1–2 minutes, no AI costs.")
            if c2.button("Recalculate", key="pf_prepare", icon=":material/refresh:"):
                from lib import portfolios as pfs
                with st.spinner("Recalculating performance, risk, optimisation and backtest …"):
                    try:
                        pfs.prepare()
                        st.rerun()
                    except Exception as ex:
                        st.error(f"Not recalculated: {ex}")
    payload = hd.portfolio_payload()
    if not payload:
        ui_header(title)
        st.info("No portfolio data yet – first start a run under Setup and automation.")
        return False
    watch = []
    if view == "depot":
        try:
            from lib import watchlist as wl
            watch = wl.compact(current_tickers())
        except Exception:
            watch = []
    res = render_portfolio({**payload, "view": view, "title": title, "watch": watch}, key=f"portfolio_{view}")
    _xl_dl(lambda: {k: _flat(v) for k, v in payload.items()
                    if isinstance(v, list) and v and isinstance(v[0], dict)} or {"Data": []},
           f"{view}_{date.today()}.xlsx", f"pf_xl_{view}", label="Data as Excel")
    if res.open:
        st.session_state["company"] = res.open["t"]
        st.session_state.pop("report_id", None)
        go("research")
    return True


def page_portfolio():
    """Depot: Wert, Wertentwicklung, Positionen, Dividenden, Transaktionen, Watchlist."""
    if _portfolio_page("depot", "Portfolio"):
        dividends_section()
    watchlist_widget()


def page_analysis():
    """Portfolio-Analyse: Performance gegen Benchmark, Risiko, Struktur, ETF-Durchschau, Optimierung, Entscheidungen."""
    if _portfolio_page("analysis", "Portfolio analysis"):
        etf_section()
        review_section()


def review_section():
    """Kurzfassung des letzten Portfolio Reviews (Portfolio-Manager-Agent) mit PDF."""
    import glob
    pdfs = sorted(glob.glob(str(ab.AIF / "reports" / "portfolio_*" / "*_portfolio_review.pdf")), key=os.path.getmtime)
    if not pdfs:
        return
    pdf = Path(pdfs[-1])
    args = {}
    try:
        args = json.load(open(str(pdf).replace(".pdf", "_build_args.json"), encoding="utf-8"))
    except Exception:
        pass
    with st.container(border=True):
        c1, c2 = st.columns([5, 1.3])
        c1.markdown(f"**Portfolio review by the agent** <span class='ii' data-tip='Written by the Portfolio Manager agent from the calculated performance, risk, optimisation and backtest; every number is fact-checked.'>i</span> <span class='small'>· "
                    f"{time.strftime('%d %b %Y', time.localtime(pdf.stat().st_mtime))}</span>", unsafe_allow_html=True)
        c2.download_button("Download PDF", pdf.read_bytes(), file_name=pdf.name, mime="application/pdf",
                           key="pr_dl")
        if args.get("headline"):
            st.markdown(f"<div style='font-weight:600;margin:2px 0 4px'>{escape(str(args['headline']))}</div>"
                        f"<div class='small'>{escape(str(args.get('summary') or ''))[:900]}</div>", unsafe_allow_html=True)
        with st.expander("Read review"):
            for img in pdf_pages(str(pdf), pdf.stat().st_mtime):
                st.image(img, width="stretch")


def _de(x, d=2):
    return f"{x:,.{d}f}"


def watchlist_widget():
    """Bearbeitbare Watchlist: Titel beobachten, ohne sie zu halten (News, Termine, Research, Automatik)."""
    from lib import watchlist as wl
    with st.container(border=True):
        st.markdown("<div class='ui-ckh'><b>Watchlist</b><span class='small'>follow stocks without holding them · "
                    "feeds into news and automation</span></div>", unsafe_allow_html=True)
        with st.form("wl_add", clear_on_submit=True, border=False):
            c1, c2, c3 = st.columns([1, 2.6, 0.9])
            t = c1.text_input("Ticker", placeholder="Ticker, e.g. NVDA", label_visibility="collapsed")
            n = c2.text_input("Note", placeholder="Why follow? e.g. entry below $120, wait for Q4 results",
                              label_visibility="collapsed")
            add = c3.form_submit_button("Add", icon=":material/add:", use_container_width=True)
        if add:
            ok, msg = wl.add(t, n)
            if ok:
                st.toast(msg)
                st.rerun()
            st.warning(msg)
        rows = wl.payload(current_tickers())
        if not rows:
            st.caption("Empty. Enter tickers in Yahoo format (NVDA, ASML.AS, SAP.DE). Automation then collects "
                       "news for them and creates reports on request.")
            return
        widths = [0.9, 2.4, 0.9, 0.8, 1.0, 0.7, 2.0]
        for col, lab in zip(st.columns(widths), ["Holding", "Note", "Price", "Today", "Next results", "News 7 d", ""]):
            col.markdown(f"<span class='small'>{lab}</span>", unsafe_allow_html=True)
        for r in rows:
            c = st.columns(widths, vertical_alignment="center")
            c[0].markdown(f"**{escape(r['t'])}**" + (" <span class='ui-pill ok'>in portfolio</span>" if r["in_portfolio"] else ""),
                          unsafe_allow_html=True)
            lab = (r["note"][:38] + "…") if len(r["note"]) > 40 else (r["note"] or "Add note")
            with c[1].popover(lab, use_container_width=True):
                nn = st.text_area("Note", value=r["note"], key=f"wl_note_{r['t']}", label_visibility="collapsed")
                if st.button("Save", key=f"wl_ns_{r['t']}"):
                    wl.set_note(r["t"], nn)
                    st.rerun()
            c[2].markdown(_de(r["price"]) if r["price"] is not None else
                          "<span class='small' title='Yahoo Finance returned no price. Check the symbol: Yahoo format, "
                          "e.g. TSM for TSMC or 2GB.DE for 2G Energy.'>no price</span>", unsafe_allow_html=True)
            chg = r["chg"]
            c[3].markdown("–" if chg is None else (f":green[+{_de(chg * 100, 1)} %]" if chg >= 0 else f":red[{_de(chg * 100, 1)} %]"))
            c[4].markdown(".".join(reversed(r["earn"].split("-"))) if r["earn"] else "–")
            c[5].markdown(str(r["news7"]) if r["news7"] else "–")
            a1, a2 = c[6].columns([1.6, 0.5])
            if r["report"]:
                if a1.button("Dashboard", key=f"wl_o_{r['t']}", icon=":material/domain:", use_container_width=True):
                    st.session_state["company"] = r["t"]
                    st.session_state.pop("report_id", None)
                    go("research")
            elif a1.button("Create reports", key=f"wl_m_{r['t']}", use_container_width=True,
                           help="Annual report and earnings review in the background (approx. $0.13, 5–10 min; SEC filers only)"):
                _start_company_run(r["t"])
            if a2.button("", key=f"wl_x_{r['t']}", icon=":material/close:", help=f"Remove {r['t']} from the watchlist"):
                wl.remove(r["t"])
                st.rerun()


def _start_company_run(t, steps=("annual_report", "quarter_review", "earnings_review"), label=None, extra=None):
    """Annual Report und Earnings Review (oder Committee) fuer eine einzelne Firma starten (laeuft im Hintergrund)."""
    lr = ab.latest_run()
    if lr and ab.run_status(lr)["alive"]:
        st.warning("An analysis is already running – please wait until it has finished.")
        return
    if not ab.load_settings()["openrouter"]:
        st.error("No OpenRouter key – enter it under Settings first.")
        return
    ab.start_run({}, [t], steps=list(steps), label=label or f"{t}: check for new results", extra=extra)
    st.session_state["setup_tab_next"] = "Analysis"
    go("run")


def kpi_history_section(t):
    """KPI-Verlauf: firmenspezifische Kennzahlen aus allen Earnings Reviews als Zeitreihe."""
    from lib import kpi_history as kh
    try:
        hist = kh.history(t)
    except Exception:
        hist = []
    if not hist:
        return
    import pandas as pd
    with st.container(border=True):
        st.markdown(f"**KPI history** <span class='ii' data-tip='Company-specific KPIs extracted from every earnings review, as a time series; it grows with each review.'>i</span> <span class='small'>· {len(hist)} company-specific KPIs from the earnings "
                    "reviews (quarters since the annual report and prior-year quarters; grows with every review)</span>",
                    unsafe_allow_html=True)
        for i in range(0, min(len(hist), 6), 3):
            cols = st.columns(3)
            for c, k in zip(cols, hist[i:i + 3]):
                yoy = k["latest_yoy"]
                good = yoy is not None and ((yoy > 0) == (k["good"] != "down"))
                col = "#1a7f4b" if good else "#b42318"
                c.markdown(f"<div style='font-size:calc(16.5px*var(--bfs,1));font-weight:600'>{escape(k['name'])}</div><div class='small'>"
                           f"{escape(k['unit'])}" + (f" · latest <span style='color:{col}'>{yoy * 100:+.1f}%</span> vs. prior year"
                                                    if yoy is not None else "") + "</div>", unsafe_allow_html=True)
                df = pd.DataFrame({"Value": [v for _, v in k["points"]]},
                                  index=[f"{lab[-4:]} {lab[:2]}" for lab, _ in k["points"]])   # '2026 Q3' sortiert richtig
                c.line_chart(df, height=150)
        if len(hist) > 6:
            st.caption("More KPIs: " + ", ".join(escape(k["name"]) for k in hist[6:]))


def preview_section(t):
    """Earnings Preview (Beta) vor anstehenden Quartalszahlen, sofern vorhanden und der Termin nicht vorbei ist."""
    from datetime import date as _date, timedelta as _td
    from lib import earnings_preview as ep
    pv = ep.latest(t)
    if not pv or (pv.get("earnings_date") or "") < (_date.today() - _td(days=1)).isoformat():
        return
    with st.container(border=True):
        fc = pv.get("fc") or {}
        st.markdown(f"**Earnings preview** {BETA_BADGE} <span class='ii' data-tip='Written 14 days before results from consensus, revisions, your theses and the KPI history: what to watch and bull/base/bear scenarios. Numbers are checked against these inputs.'>i</span> <span class='small'>· results on {_ddmm(pv['earnings_date'])} · "
                    f"created {escape(str(pv.get('created', ''))[:10])} · fact check {fc.get('matched', '–')}/{fc.get('total', '–')} "
                    "numbers found in the inputs</span>", unsafe_allow_html=True)
        st.markdown(f"<div style='font-size:calc(18px*var(--bfs,1));font-weight:600;margin:4px 0'>{escape(pv.get('headline') or '')}</div>"
                    f"<div class='small'>{escape(pv.get('consensus_note') or '')}</div>", unsafe_allow_html=True)
        c1, c2 = st.columns([1, 1.2])
        with c1:
            st.markdown("**What to watch**")
            html_table(["Item", "Why", "Threshold"], [[escape(str(w.get("item", ""))), escape(str(w.get("why", ""))),
                                                        escape(str(w.get("threshold", "")))] for w in pv.get("watch") or []])
        with c2:
            st.markdown("**Scenarios**")
            lab = {"bull": "Bull", "base": "Base", "bear": "Bear"}
            html_table(["Case", "What would have to be reported", "Effect on the theses", "Signal"],
                       [[lab.get(str(x.get("case")), escape(str(x.get("case")))), escape(str(x.get("what", ""))),
                         escape(str(x.get("thesis_impact", ""))), escape(str(x.get("signal", "")))] for x in pv.get("scenarios") or []])
        if fc.get("unmatched"):
            st.caption("Not found in the inputs: " + ", ".join(escape(str(x)) for x in fc["unmatched"]))
        if pv.get("kpis"):
            st.caption("Check first: " + ", ".join(escape(str(k)) for k in pv["kpis"]))


def page_research():
    from lib import company_data as cd
    from company_view import render_companies, render_company
    try:
        cd.archive_reports()  # neue Reports mit Datum ablegen (schnell, erkennt bereits archivierte)
    except Exception as ex:
        st.caption(f"Archive not updated: {ex}")
    t = st.session_state.get("company")
    if not t:
        res = render_companies(cd.companies())
        if res.open:
            st.session_state["company"] = res.open["t"]
            st.session_state.pop("report_id", None)
            st.rerun()
        if res.make:
            _start_company_run(res.make["t"])
        return
    if st.session_state.get("confirm_committee") == t:
        from lib import automation as au
        acfg = au.load_config()
        with st.container(border=True):
            st.markdown(f"**Start investment committee for {escape(t)}?** {BETA_BADGE} A CIO and three analyst groups debate on the "
                        "basis of the annual report, earnings reviews and news, then vote. Takes up to 60 minutes, costs "
                        f"about $1–2. This month so far ${au.month_spend():.2f} of "
                        f"${float(acfg.get('budget_usd') or 0):.0f} budget.", unsafe_allow_html=True)
            c1, c2, _ = st.columns([1, 1, 5])
            if c1.button("Start", type="primary", key="com_go"):
                st.session_state.pop("confirm_committee", None)
                _start_company_run(t, steps=["committee"], label=f"{t}: Investment Committee",
                                   extra={"plan_args": {"committee_days": 0}})
            if c2.button("Cancel", key="com_no"):
                st.session_state.pop("confirm_committee", None)
                st.rerun()
    payload = cd.company_payload(t)
    payload, wb_cards = _wb_enrich(t, payload)
    payload = {**payload, "reports": list(payload.get("reports") or []) + _quarter_reports(t)}
    tab_key = f"co_tab_{t}"
    nxt = st.session_state.pop(f"co_tab_next_{t}", None)        # Sprungziel aus dem letzten Durchlauf
    if nxt in CO_TABS:
        st.session_state[tab_key] = nxt
    res = render_company({**payload, "part": "top"}, key=f"company_{t}")
    _co_triggers(t, res)
    n_open = sum(1 for c in wb_cards if c["open"])
    if st.session_state.get(tab_key) not in CO_TABS:
        st.session_state[tab_key] = "overview"
    lab = {**CO_TAB_LABEL, "theses": CO_TAB_LABEL["theses"] + (f" · {n_open} open" if n_open else "")}
    tab = tile_tabs("co_tabs", CO_TABS, lab, CO_TAB_SUB, key=tab_key) or "overview"
    if tab == "overview":
        rid = st.session_state.get("report_id")
        if rid:
            report_viewer(t, rid)
        preview_section(t)
        _co_triggers(t, render_company({**payload, "part": "overview"}, key=f"company_ov_{t}"))
    elif tab == "theses":
        thesis_workbench_section(t, wb_cards)
        _co_triggers(t, render_company({**payload, "part": "theses"}, key=f"company_th_{t}"))
        quarter_pdf_row(t)
    elif tab == "earnings":
        earnings_history_section(t)
    elif tab == "kpis":
        scorecard_section(t)
        _co_triggers(t, render_company({**payload, "part": "numbers"}, key=f"company_num_{t}"))
    elif tab == "news":
        news_section(t)
    elif tab == "ratings":
        consensus_section(t)
        funds_section(t)
        committee_section(t)
        forecast_model_section(t)
        short_term_section(t)
    elif tab == "valuation":
        valuation_section(t)
    else:
        downloads_section(t)
        with st.expander("Rebuild reports"):
            st.caption("Rewrite the annual report and earnings review with the current agents, even if no "
                       "new filing exists (e.g. after a fix). Takes about 12 minutes, costs about $0.15. "
                       "A new annual report sets new theses: the quarter records are then reviewed again, and the "
                       "earnings review should be rebuilt as well (Both).")
            what = st.segmented_control("Scope", ["Both", "Annual Report", "Earnings Review"], default="Both",
                                        key=f"rebuild_{t}", label_visibility="collapsed")
            if st.button("Rebuild", key=f"rebuild_go_{t}", icon=":material/refresh:"):
                force = {"Annual Report": ["annual_report"], "Earnings Review": ["earnings_review"]}.get(
                    what or "Both", ["annual_report", "earnings_review"])
                # Quarter Records gehoeren dazu: ein neuer Annual Report setzt neue Thesen, gegen die jedes Quartal
                # neu geprueft wird; die Earnings Review uebernimmt deren Status.
                steps = [s for s in ("annual_report", "quarter_review", "earnings_review")
                         if s in force or s == "quarter_review"]
                _start_company_run(t, steps=steps, label=f"{t}: rebuild reports",
                                   extra={"plan_args": {"force": force}})


CO_TABS = ["overview", "theses", "earnings", "kpis", "news", "ratings", "valuation", "downloads"]
CO_TAB_LABEL = {"overview": ":material/dashboard: Overview", "theses": ":material/fact_check: Theses",
                "earnings": ":material/scatter_plot: Earnings",
                "kpis": ":material/monitoring: KPIs", "news": ":material/newspaper: News", "ratings": ":material/query_stats: Ratings & Forecast",
                "valuation": ":material/balance: Valuation & Peers",
                "downloads": ":material/download: Downloads"}
CO_TAB_SUB = {"overview": "Report, key data, summary", "theses": "Status per quarter, workbench",
              "earnings": "EPS and revenue vs estimates", "kpis": "Scorecard and company KPIs",
              "news": "Stories on this company", "ratings": "Consensus, funds, model, next week",
              "valuation": "Reverse DCF and peers", "downloads": "PDF, Excel, rebuild"}


def tile_css(box, subs, cols):
    """Tab-Kacheln (Karten mit Icon, Name und Untertitel) fuer ein st.segmented_control im Container `box`.
    Der Untertitel kommt per CSS (::after) an die Schaltflaeche; die Auswahl bleibt ein normales segmented_control."""
    k = f".st-key-{box}"
    esc = lambda s: str(s).replace("\\", "").replace('"', "'")
    rules = [
        f"{k}{{margin:8px 0 14px;container-type:inline-size}}",
        f'{k} [data-testid="stElementContainer"],{k} [data-testid="stButtonGroup"]{{width:100%!important}}',
        f'{k} [role="radiogroup"]{{width:100%!important;max-width:none!important;display:grid;'
        f"grid-template-columns:repeat({cols},minmax(0,1fr));gap:8px}}",
        f"{k} button{{min-height:64px;height:auto!important;padding:10px 12px;max-width:none;width:100%;justify-content:flex-start;"
        f"text-align:left;border:1px solid rgba(128,128,128,.35)!important;border-radius:12px!important;"
        f"background:light-dark(#FFFFFF,rgba(255,255,255,.03))!important;box-shadow:none!important;transition:border-color .12s}}",
        f"{k} button:hover{{border-color:#B89A5A!important}}",
        f'{k} button[aria-checked="true"]{{border:2px solid #B89A5A!important;padding:9px 11px;'
        f"background:rgba(184,154,90,.13)!important}}",
        f"{k} button>div{{align-items:flex-start!important;justify-content:flex-start!important;width:100%}}",
        f"{k} button *{{max-width:none!important;overflow:visible!important;text-overflow:clip!important;"
        f"color:light-dark(#2B2620,#EDE4D3)!important}}",
        f"{k} button p{{font-size:calc(15.5px*var(--bfs,1));font-weight:600;text-align:left;white-space:nowrap;margin:0;"
        f"line-height:1.25}}",
        f"{k} button p::after{{display:block;font-size:calc(12.5px*var(--bfs,1));font-weight:400;opacity:.7;"
        f"white-space:normal;margin-top:2px;line-height:1.3}}",
        f'{k} button [data-testid="stIconMaterial"]{{font-size:calc(20px*var(--bfs,1));color:#B89A5A!important;'
        f"margin:1px 6px 0 0}}",
        f"@container (max-width:{190 * cols}px){{{k} button p::after{{display:none}}{k} button{{min-height:50px}}"
        f"{k} button p{{font-size:calc(14.5px*var(--bfs,1))}}}}",
        f'@container (max-width:{110 * cols}px){{{k} [role="radiogroup"]{{grid-template-columns:repeat({min(cols, 2)},minmax(0,1fr))!important}}}}',
    ]
    rules += [f'{k} button:nth-child({i + 1}) p::after{{content:"{esc(s)}"}}' for i, s in enumerate(subs)]
    return "<style>" + "\n".join(rules) + "</style>"


def tile_tabs(box, options, labels, subs, key, default=None):
    """Tabs als Kacheln (Variante B): Icon, Name, Untertitel; hoechstens vier je Reihe."""
    st.markdown(tile_css(box, [subs.get(o, "") for o in options], min(len(options), 4)), unsafe_allow_html=True)
    with st.container(key=box):
        kw = {"default": default} if default is not None and key not in st.session_state else {}
        return st.segmented_control("Section", options, key=key, label_visibility="collapsed",
                                    format_func=lambda x: labels.get(x, x), **kw)


FD_TABS = ["Ideas", "Holdings", "Letters", "Manage"]
FD_TAB_LABEL = {"Ideas": ":material/lightbulb: Ideas", "Holdings": ":material/list_alt: Holdings",
                "Letters": ":material/mail: Letters", "Manage": ":material/settings: Manage"}
FD_TAB_SUB = {"Ideas": "New and closed positions from 13F", "Holdings": "13F holdings per fund",
              "Letters": "Investor letters, summarised", "Manage": "Add or remove funds"}


CO_TAB_CSS = """<style>
.st-key-co_tabs{margin:8px 0 14px}
.st-key-co_tabs [data-testid="stElementContainer"],.st-key-co_tabs [data-testid="stButtonGroup"]{width:100%!important}
.st-key-co_tabs [role="radiogroup"]{width:100%!important;max-width:none!important;display:flex;gap:6px;padding:5px;
 border-radius:16px;background:light-dark(rgba(120,100,60,.07),rgba(255,255,255,.05));border:1px solid rgba(128,128,128,.2)}
.st-key-co_tabs button{flex:1 1 auto;min-height:50px;padding:8px 10px;max-width:none;border:0!important;border-radius:12px!important;
 background:transparent!important;box-shadow:none!important;transition:background .12s}
.st-key-co_tabs button:hover{background:light-dark(rgba(120,100,60,.12),rgba(255,255,255,.09))!important}
.st-key-co_tabs button[aria-checked="true"]{background:light-dark(#2B2620,#EDE4D3)!important}
.st-key-co_tabs button[aria-checked="true"] *{color:light-dark(#F5EFE4,#2B2620)!important}
.st-key-co_tabs button *{max-width:none!important;overflow:visible!important;text-overflow:clip!important;white-space:nowrap}
.st-key-co_tabs button p{font-size:calc(16px*var(--bfs,1));font-weight:600;letter-spacing:.2px}
.st-key-co_tabs button [data-testid="stIconMaterial"]{font-size:calc(20px*var(--bfs,1));opacity:.8;margin-right:2px}
</style>"""


def _co_triggers(t, res):
    """Ausloeser der Firmenseite (aus jedem Teil): zurueck, neue Zahlen, Committee, Thesenbuch, Report, These."""
    if res is None:
        return
    if getattr(res, "committee", None):
        st.session_state["confirm_committee"] = t
        st.rerun()
    if getattr(res, "back", None):
        st.session_state.pop("company", None)
        st.session_state.pop("report_id", None)
        st.rerun()
    if getattr(res, "check", None):
        _start_company_run(t)
    trk = getattr(res, "tracker", None)
    if trk:
        if not ab.load_settings()["openrouter"]:
            st.warning("No OpenRouter key – enter it under Settings first.")
        elif trk["v"] == "book":
            from lib import thesis_tracker as tt
            with st.spinner("Turning the annual report theses into measurable milestones (about 10 seconds) …"):
                try:
                    b = tt.build_book(t)
                    tt._log_cost(f"thesis book {t}", b.get("cost"), b.get("model"))
                except Exception as ex:
                    b = None
                    st.error(f"Thesis book not created: {ex}")
            if b:
                st.rerun()
        else:
            _start_company_run(t, steps=["quarter_review"], label=f"{t}: quarter records")
    if getattr(res, "report", None):
        st.session_state["report_id"] = res.report["v"]
        st.session_state.pop("report_closing", None)
        st.session_state[f"co_tab_next_{t}"] = "overview"
        st.rerun()
    if getattr(res, "thesis", None):
        st.session_state[f"wb_tid_{t}"] = res.thesis["v"]
        st.session_state[f"co_tab_next_{t}"] = "theses"
        st.rerun()


def _co_money(v, cur=None, d=2):
    if v is None:
        return "–"
    sym = {"USD": "$", "EUR": "€", "GBP": "£"}.get(cur or "USD", "")
    return f"{sym}{v:,.{d}f}" if sym else f"{v:,.{d}f} {cur}"


SC_CSS = """<style>
.sc-wrap{overflow-x:auto}
table.sc{border-collapse:collapse;width:100%;font-size:calc(15px*var(--bfs,1));font-variant-numeric:tabular-nums}
table.sc th{font-weight:500;color:rgba(128,128,128,1);text-align:right;padding:6px 10px;border-bottom:1px solid rgba(128,128,128,.3);white-space:nowrap}
table.sc th:first-child,table.sc td:first-child{text-align:left}
table.sc th small{display:block;font-size:calc(11.5px*var(--bfs,1));opacity:.75;font-weight:400}
table.sc td{padding:6px 10px;border-bottom:1px solid rgba(128,128,128,.13);text-align:right;white-space:nowrap}
table.sc td:first-child{white-space:normal;min-width:170px}
table.sc tr.g td{padding-top:14px;font-weight:600;font-size:calc(13px*var(--bfs,1));letter-spacing:.06em;text-transform:uppercase;
 color:light-dark(#8A6D32,#D9BF84);border-bottom:1px solid rgba(128,128,128,.3)}
table.sc td.last,table.sc th.last{background:rgba(184,154,90,.09)}
table.sc td.last{font-weight:600}
table.sc .up{color:light-dark(#0F6E56,#7FD9B8)}table.sc .dn{color:light-dark(#A32D2D,#F7A1A1)}
table.sc td.tr{text-align:left}
.sc-t{display:inline-block;font-size:calc(12.5px*var(--bfs,1));border-radius:6px;padding:1px 7px;margin-left:6px;vertical-align:3px}
.sc-t.improving{background:rgba(29,158,117,.14);color:light-dark(#0F6E56,#7FD9B8)}
.sc-t.deteriorating{background:rgba(226,75,74,.15);color:light-dark(#A32D2D,#F7A1A1)}
.sc-t.stable{background:rgba(128,128,128,.14);color:rgba(128,128,128,1)}
</style>"""


def _sc_spark(series, w=92, h=24):
    pts = [(i, v) for i, v in enumerate(series) if v is not None]
    if len(pts) < 2:
        return ""
    lo, hi = min(v for _, v in pts), max(v for _, v in pts)
    n = max(1, len(series) - 1)
    xy = [(3 + i / n * (w - 6), h - 4 - ((v - lo) / (hi - lo) if hi > lo else .5) * (h - 8)) for i, v in pts]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    return (f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}' style='vertical-align:middle'><polyline points='{line}' fill='none' "
            f"stroke='#B89A5A' stroke-width='1.6' stroke-linejoin='round' stroke-linecap='round'/>"
            f"<circle cx='{xy[-1][0]:.1f}' cy='{xy[-1][1]:.1f}' r='2.6' fill='#B89A5A'/></svg>")


def scorecard_section(t):
    """Financial Scorecard: Standardkennzahlen je Quartal mit Trend (Yahoo Finance, aeltere Quartale aus SEC-Meldungen)."""
    from lib import scorecard as sc
    p = sc.payload(t)
    with st.container(border=True):
        a, b = st.columns([6, 1.2])
        cur = f" · {escape(p['currency'])} mn" if p.get("currency") else ""
        src = " and ".join({"Yahoo": "Yahoo Finance", "SEC": "SEC filings"}.get(s, s) for s in p.get("sources") or [])
        a.markdown("**Financial scorecard** <span class='small'>· growth, margins and balance sheet by quarter"
                   + (f" · {escape(src)}{cur} · updated {escape(str(p.get('updated') or '')[:16].replace('T', ' '))}" if p["rows"] else "")
                   + "</span>", unsafe_allow_html=True)
        if b.button("Refresh" if p["rows"] else "Load", key=f"sc_ref_{t}", icon=":material/sync:",
                    help="Loads the quarterly statements from Yahoo Finance and, once a month, older quarters from SEC "
                         "filings. No AI costs."):
            try:
                with st.spinner("Loading quarterly statements …"):
                    d = sc.refresh(t)
                if d.get("error"):
                    st.session_state[f"sc_msg_{t}"] = d["error"]
            except Exception as ex:
                st.session_state[f"sc_msg_{t}"] = str(ex)[:160]
            st.rerun()
        msg = st.session_state.pop(f"sc_msg_{t}", None)
        if msg:
            st.warning(f"Scorecard not updated: {msg}")
        if not p["rows"]:
            st.caption(p.get("error") or "Not loaded yet. Press “Load”, or “Update market data” at the top to load it for all holdings.")
            return
        qs, last = p["quarters"], len(p["quarters"]) - 1
        h = "<div class='sc-wrap'><table class='sc'><tr><th>Metric</th><th style='text-align:left'>Trend</th>" + "".join(
            f"<th class='{'last' if i == last else ''}'>{escape(q['label'].split(' ')[0])}<small>{escape(q['label'].split(' ')[-1])}</small></th>"
            for i, q in enumerate(qs)) + "</tr>"
        group = None
        for r in p["rows"]:
            if r["group"] != group:
                group = r["group"]
                h += f"<tr class='g'><td colspan='{len(qs) + 2}'>{escape(group)}</td></tr>"
            unit = {"mn": " (mn)", "usd": "", "days": " (days)"}.get(r["unit"], "")
            pill = f"<span class='sc-t {r['trend']}'>{r['trend']}</span>" if r["trend"] != "n/a" else ""
            h += f"<tr><td>{escape(r['name'])}<span class='small'>{unit}</span></td><td class='tr'>{_sc_spark(r['series'])}{pill}</td>"
            for i, c in enumerate(r["cells"]):
                cls = ("last " if i == last else "") + {"better": "up", "worse": "dn"}.get(c["verdict"], "")
                tip = f" title='same quarter a year earlier: {escape(c['ya'])}'" if c.get("ya") else ""
                h += f"<td class='{cls.strip()}'{tip}>{escape(c['txt'])}</td>"
            h += "</tr>"
        h += "</table></div>"
        st.markdown(SC_CSS + h, unsafe_allow_html=True)
        note = ("Green or red: better or worse than the same quarter a year earlier (hover for that value). Trend: first against "
                "last quarter shown; the line covers up to twelve quarters.")
        if "SEC" in (p.get("sources") or []):
            note += (" Older quarters come from SEC filings and carry revenue, margins and EPS only; a fourth quarter is the "
                     "fiscal year minus three quarters.")
        elif p.get("n_all", 0) <= 6:
            note += " Yahoo Finance provides about five quarters; the series grows with every update."
        st.caption(note)


def consensus_section(t):
    """Analystenkonsens: Empfehlungen und Kursziele (Yahoo Finance), dazu das eigene Kursziel, falls vorhanden."""
    from lib import consensus as cs
    d = None
    try:
        with st.spinner("Loading analyst data (Yahoo Finance) …"):
            d = cs.payload(t)
    except Exception as ex:
        st.caption(f"Analyst data not available: {ex}")
    rec, pt = (d or {}).get("rec"), (d or {}).get("pt")
    if not rec and not pt:
        with st.container(border=True):
            st.markdown("**Analyst consensus** <span class='small'>· Yahoo Finance</span>", unsafe_allow_html=True)
            st.caption("No analyst data for this stock on Yahoo Finance right now.")
        return
    own = None
    try:
        from lib import forward_model as fm
        o = fm.latest(t)
        own = o.get("pt") if o else None
    except Exception:
        pass
    green, red, grey = "#1D9E75", "#E24B4A", "rgba(128,128,128,.55)"
    h = ["<div class='cs-card'><div class='cs-h'><b>Analyst consensus</b><span class='small'>Yahoo Finance"
         + (f" · {rec['n']} analysts" if rec else "") + "</span></div>"]
    if rec:
        col = green if rec["score"] <= 2.5 else (red if rec["score"] > 3.5 else grey)
        h.append(f"<span class='cs-pill' style='color:{col};border-color:{col}'>{escape(rec['label'])}</span>"
                 f"<div class='cs-cnt'><span><b style='color:{red}'>{rec['bear']}</b> Bearish</span>"
                 f"<span><b>{rec['neutral']}</b> Neutral</span><span><b style='color:{green}'>{rec['bull']}</b> Bullish</span></div>")
        n = rec["n"]
        k = min(n, 40)                                   # hoechstens 40 Felder, sonst anteilig
        nb, nn = round(rec["bear"] / n * k), round(rec["neutral"] / n * k)
        segs = [red] * nb + [grey] * nn + [green] * max(0, k - nb - nn)
        h.append("<div class='cs-bar'>" + "".join(f"<i style='background:{c}'></i>" for c in segs) + "</div>")
        h.append("<div class='small' style='margin-top:4px'>"
                 + " · ".join(f"{k_} {v}" for k_, v in rec["detail"].items() if v) + "</div>")
    if pt and pt.get("low") is not None and pt.get("high") is not None and pt["high"] > pt["low"]:
        cur, lo, hi = pt.get("cur"), pt["low"], pt["high"]

        def pos(v):
            return max(0.0, min(1.0, (v - lo) / (hi - lo))) * 100
        pc, pm = pos(pt["current"]), pos(pt["mean"])
        up = pt["mean"] / pt["current"] - 1
        mid = sorted([(pt["mean"], f"Average ({up * 100:+.0f}%)", f"border:2px solid {red}"),
                      (pt["current"], "Current", "border:2px solid currentColor")], key=lambda c: c[0])
        cells = [(lo, "Low", f"background:{red}"), *mid, (hi, "High", f"background:{green}")]
        h.append("<div class='cs-pt'>" + "".join(
            f"<div><div class='v'>{_co_money(v, cur)}</div><div class='small'><span class='dot' style='{sty}'></span>{lb}</div></div>"
            for v, lb, sty in cells) + "</div>")
        own_m = (f"<span class='cs-own' style='left:{pos(own)}%' title='Own target {_co_money(own, cur)}'></span>"
                 if own and lo <= own <= hi else "")
        h.append(f"<div class='cs-track'><span class='l' style='width:{pc}%;background:{red}'></span>"
                 f"<span class='l' style='left:{pc}%;width:{100 - pc}%;background:{green}'></span>"
                 f"<span class='m' style='left:{pm}%;border-color:{red}' title='Average target'></span>"
                 f"<span class='m c' style='left:{pc}%' title='Current price'></span>{own_m}</div>")
        if own:
            note = "" if lo <= own <= hi else " – outside the analyst range"
            h.append(f"<div class='small' style='margin-top:6px'>Own target (forecast model, gold diamond): "
                     f"<b>{_co_money(own, cur)}</b> ({own / pt['current'] - 1:+.0%} vs. current){note}</div>")
    h.append("</div>")
    st.markdown(CS_CSS + "".join(h), unsafe_allow_html=True)


def earnings_history_section(t):
    """Gewinn je Aktie (Schaetzung gegen Ist, Beat / Miss) und Umsatz je Quartal (Yahoo Finance)."""
    from lib import consensus as cs
    try:
        d = cs.payload(t) or {}
    except Exception:
        d = {}
    eps, rev = d.get("eps") or [], d.get("rev") or []
    with st.container(border=True):
        c1, c2 = st.columns([3, 1.3])
        c1.markdown("**Earnings history** <span class='small'>· Yahoo Finance</span>", unsafe_allow_html=True)
        view = c2.segmented_control("View", ["EPS", "Revenue"], default="EPS", key=f"eh_{t}",
                                    label_visibility="collapsed") or "EPS"
        if view == "EPS":
            if not eps:
                st.caption("No EPS history on Yahoo Finance for this stock.")
                return
            st.markdown(_eps_svg(eps), unsafe_allow_html=True)
            past = [r for r in eps if r.get("res")]
            nb = sum(1 for r in past if r["res"] == "beat")
            sur = [r["surprise"] for r in past if r.get("surprise") is not None]
            st.caption(f"Beat in {nb} of the last {len(past)} quarters"
                       + (f" · average surprise {sum(sur) / len(sur):+.1%}" if sur else "")
                       + " · open circle = analyst estimate, filled = reported EPS; quarter labels approximated "
                         "from the report date")
        else:
            if not rev:
                st.caption("No quarterly revenue on Yahoo Finance for this stock.")
                return
            st.markdown(_rev_svg(rev), unsafe_allow_html=True)
            past = [r for r in rev if r.get("res")]
            nb = sum(1 for r in past if r["res"] == "beat")
            st.caption((f"Revenue beat in {nb} of {len(past)} quarters with a saved estimate · " if past else "")
                       + "Revenue per quarter in billions (reporting currency); dashed = analyst estimate. Yahoo does "
                         "not keep past revenue estimates, so BLUMBÖRG saves the consensus for the running quarter "
                         "itself – beat or miss appears from the next report on.")


def _axis(lo, hi, n=4):
    import math
    if hi == lo:
        hi = lo + 1
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    a = math.floor(lo / step) * step
    ticks = []
    while True:
        ticks.append(round(a, 10))
        if a >= hi - step * 0.01:
            return ticks
        a += step


def _eps_svg(rows):
    W, H, pl, pr, pt_, pb = 720, 250, 60, 16, 14, 34
    vals = [v for r in rows for v in (r.get("est"), r.get("act")) if v is not None]
    vlo, vhi = min(vals), max(vals)
    pad = (vhi - vlo) * 0.15 or abs(vhi) * 0.1 or 1
    ticks = _axis(min(vlo - pad, 0) if vlo < 0 else vlo - pad, vhi + pad * 0.5)
    lo, hi = ticks[0], ticks[-1]
    n = len(rows)

    def X(i):
        return pl + (W - pl - pr) * (i + 0.5) / n

    def Y(v):
        return pt_ + (H - pt_ - pb) * (1 - (v - lo) / ((hi - lo) or 1))
    col = {"beat": "#1D9E75", "miss": "#E24B4A", "match": "#888780"}
    g = []
    for v in ticks:
        op, dash = (".45", "") if v == 0 else (".18", " stroke-dasharray='4 4'")
        sign = "" if v >= 0 else "-"
        g.append(f"<line x1='{pl}' x2='{W - pr}' y1='{Y(v):.1f}' y2='{Y(v):.1f}' stroke='rgba(128,128,128,{op})'{dash}/>"
                 f"<text x='{pl - 8}' y='{Y(v) + 4:.1f}' text-anchor='end'>{sign}${abs(v):.2f}</text>")
    pts, lab = [], []
    step = max(1, n // 8)
    for i, r in enumerate(rows):
        e, a = r.get("est"), r.get("act")
        tip = f"{r['q']} ({r['date']}) · estimate {e if e is not None else '–'}"
        if a is not None:
            sp = f", {r['surprise']:+.1%}" if r.get("surprise") is not None else ""
            tip += f" · reported {a} ({r.get('res') or '–'}{sp})"
        else:
            tip += " · not reported yet"
        if e is not None and a is not None:
            pts.append(f"<line x1='{X(i):.1f}' x2='{X(i):.1f}' y1='{Y(e):.1f}' y2='{Y(a):.1f}' "
                       f"stroke='rgba(128,128,128,.35)' stroke-dasharray='2 3'/>")
        if e is not None:
            pts.append(f"<circle cx='{X(i):.1f}' cy='{Y(e):.1f}' r='7' fill='none' stroke='#888780' stroke-width='2'>"
                       f"<title>{escape(tip)}</title></circle>")
        if a is not None:
            pts.append(f"<circle cx='{X(i):.1f}' cy='{Y(a):.1f}' r='6.5' fill='{col.get(r.get('res'), '#888780')}'>"
                       f"<title>{escape(tip)}</title></circle>")
        if i % step == 0 or i == n - 1:
            lab.append(f"<text x='{X(i):.1f}' y='{H - 10}' text-anchor='middle'>{escape(r['q'])}</text>")
    leg = ("<div class='eh-leg'><span><i style='border:2px solid #888780;background:none'></i>Estimate</span>"
           "<span><i style='background:#1D9E75'></i>Beat</span><span><i style='background:#E24B4A'></i>Miss</span>"
           "<span><i style='background:#888780'></i>Match</span></div>")
    return (EH_CSS + leg + f"<svg class='eh' viewBox='0 0 {W} {H}' width='100%'>"
            + "".join(g) + "".join(pts) + "".join(lab) + "</svg>")


def _rev_svg(rows):
    W, H, pl, pr, pt_, pb = 720, 250, 60, 16, 14, 34
    vals = [v for r in rows for v in (r.get("act"), r.get("est")) if v]
    ticks = _axis(0, max(vals or [1]))
    hi = ticks[-1]
    n = len(rows)
    bw = (W - pl - pr) / n * 0.3

    def X(i):
        return pl + (W - pl - pr) * (i + 0.5) / n

    def Y(v):
        return pt_ + (H - pt_ - pb) * (1 - v / (hi or 1))
    col = {"beat": "#1D9E75", "miss": "#E24B4A", "match": "#888780"}
    g = "".join(f"<line x1='{pl}' x2='{W - pr}' y1='{Y(v):.1f}' y2='{Y(v):.1f}' stroke='rgba(128,128,128,.18)'/>"
                f"<text x='{pl - 8}' y='{Y(v) + 4:.1f}' text-anchor='end'>{v:g}bn</text>" for v in ticks)
    bars = []
    for i, r in enumerate(rows):
        v, est = r.get("act"), r.get("est")
        prev = rows[i - 4].get("act") if i >= 4 else None
        tip = f"{r['q']}: " + (f"reported {v:.2f}bn" if v is not None else "not reported yet") + (
            f" · estimate {est:.2f}bn" if est else "") + (f" ({r['res']}, {r['surprise']:+.1%})" if r.get("res") else "") + (
            f" · {v / prev - 1:+.1%} vs. a year ago" if v and prev else "")
        if est:
            bars.append(f"<rect x='{X(i) - bw - 1:.1f}' y='{Y(est):.1f}' width='{bw:.1f}' height='{Y(0) - Y(est):.1f}' rx='3' "
                        f"fill='none' stroke='#888780' stroke-width='2' stroke-dasharray='5 4'><title>{escape(tip)}</title></rect>")
        if v is not None:
            x0 = X(i) + 1 if est else X(i) - bw / 2
            bars.append(f"<rect x='{x0:.1f}' y='{Y(v):.1f}' width='{bw:.1f}' height='{Y(0) - Y(v):.1f}' rx='3' "
                        f"fill='{col.get(r.get('res'), '#B89A5A')}'><title>{escape(tip)}</title></rect>")
        bars.append(f"<text x='{X(i):.1f}' y='{H - 10}' text-anchor='middle'>{escape(r['q'])}</text>")
    leg = ("<div class='eh-leg'><span><i style='border:2px dashed #888780;background:none;border-radius:2px'></i>Estimate</span>"
           "<span><i style='background:#1D9E75;border-radius:2px'></i>Beat</span><span><i style='background:#E24B4A;border-radius:2px'>"
           "</i>Miss</span><span><i style='background:#B89A5A;border-radius:2px'></i>Reported (no estimate saved)</span></div>")
    return EH_CSS + leg + f"<svg class='eh' viewBox='0 0 {W} {H}' width='100%'>{g}{''.join(bars)}</svg>"


CS_CSS = """<style>
.cs-card{border:1px solid rgba(128,128,128,.25);border-radius:14px;padding:14px 16px;margin-bottom:12px}
.cs-h{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:10px}
.cs-pill{display:inline-block;border:1px solid;border-radius:8px;padding:3px 10px;font-weight:600;font-size:calc(15px*var(--bfs,1))}
.cs-cnt{display:flex;justify-content:space-between;margin:12px 0 6px}
.cs-bar{display:flex;gap:3px}.cs-bar i{flex:1;height:8px;border-radius:2px}
.cs-pt{display:flex;justify-content:space-between;margin:18px 0 8px}.cs-pt .v{font-weight:600;font-size:calc(18px*var(--bfs,1))}
.cs-pt .dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px;vertical-align:0}
.cs-track{position:relative;height:16px;margin:4px 6px 2px}
.cs-track .l{position:absolute;top:7px;height:3px;border-radius:2px}
.cs-track .m{position:absolute;top:1px;width:14px;height:14px;margin-left:-7px;border-radius:50%;border:3px solid;background:transparent}
.cs-track .m.c{border-color:currentColor;width:16px;height:16px;margin-left:-8px;top:0}
.cs-track .cs-own{position:absolute;top:1px;width:12px;height:12px;margin-left:-6px;transform:rotate(45deg);background:#B89A5A}
</style>"""
EH_CSS = """<style>
svg.eh text{font-size:12px;fill:currentColor;opacity:.7}
.eh-leg{display:flex;gap:16px;font-size:calc(14px*var(--bfs,1));margin:2px 0 4px;opacity:.85}
.eh-leg i{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:6px;vertical-align:-1px}
</style>"""


CO_NEWS_CSS = """<style>
.cn-h{display:flex;justify-content:space-between;align-items:baseline;gap:12px;margin-bottom:4px}
.cn-h b{font-size:calc(17px*var(--bfs,1))}
.cn-row{display:grid;grid-template-columns:62px minmax(0,1fr) auto;gap:14px;padding:10px 0;align-items:start;
 border-top:1px solid rgba(128,128,128,.18)}
.cn-h + .cn-row{border-top:0}
.cn-d,.cn-m,.cn-r{color:rgba(128,128,128,1);font-size:calc(14px*var(--bfs,1))}
.cn-d,.cn-r{white-space:nowrap;padding-top:3px}.cn-r{text-align:right}
.cn-t{font-size:calc(16px*var(--bfs,1));line-height:1.45}.cn-m{margin-top:2px}
.cn-m a{color:inherit;text-decoration:underline;text-decoration-color:rgba(128,128,128,.5)}
.cn-t .ui-pill{margin:0 8px 0 0}
</style>"""
CO_NEWS_VIEWS = ["All", "Touches a thesis", "Analysts", "Legal and regulatory", "Business"]


def news_section(t):
    """Meldungen zu dieser Firma aus dem News-Speicher: zuerst je These, dann Analysten, dann der Rest. Gezeigt wird
    der Ein-Satz-Befund der App mit Link zur Quelle, nicht die Ueberschrift. Kein Modellaufruf."""
    import re as _re
    from lib import news_tracker as nt
    sym = t.upper()
    try:
        items = [x for x in nt.load_store() if str(x.get("ticker", "")).upper() in (sym, )
                 or str(x.get("ticker", "")).upper().split(".")[0] == sym]
    except Exception:
        items = []
    if not items:
        with st.container(border=True):
            st.markdown(f"**News** <span class='small'>· nothing collected for {escape(t)} yet</span>",
                        unsafe_allow_html=True)
            st.caption("The news desk collects and rates news for the holdings and the watchlist. Add the stock to "
                       "the watchlist; the next news run fills this tab.")
        return

    def _i(v, d=0):
        try:
            return int(float(v))
        except (TypeError, ValueError):
            return d

    def _f(v):
        try:
            x = float(v)
            return x if x == x else None
        except (TypeError, ValueError):
            return None

    def _an(x):
        return x.get("analyst") if isinstance(x.get("analyst"), dict) and x["analyst"].get("firm") else None

    def _th(x):                                   # Index der beruehrten These, nur mit Wirkung
        v = x.get("thesis")
        if v in (None, "", "None", "null") or x.get("thesis_effect") not in ("supports", "challenges"):
            return None
        i = _i(v, -1)
        return i if i >= 0 else None

    rated = [x for x in items if x.get("category")]
    rel = [x for x in rated if x.get("relevant", True) not in (False, "False")]
    rel.sort(key=lambda x: (x["date"][:10], _i(x.get("materiality"), 1), x["date"]), reverse=True)
    rows, seen = [], {}
    for x in rel:                                 # dieselbe Meldung aus mehreren Quellen nur einmal
        a = _an(x)
        key = ("a", str(a["firm"]).lower(), a.get("action"), a.get("price_target")) if a else \
            ("n", x["date"][:10], _re.sub(r"\W+", "", str(x.get("reason") or x.get("title") or "").lower())[:48])
        if key in seen:
            seen[key]["_more"] += 1
            continue
        y = dict(x, _more=0)
        seen[key] = y
        rows.append(y)
    theses = []
    try:
        theses = nt._theses(t) or []
    except Exception:
        pass
    n_sup = sum(1 for x in rel if _th(x) is not None and x.get("thesis_effect") == "supports")
    n_ch = sum(1 for x in rel if _th(x) is not None and x.get("thesis_effect") == "challenges")
    analysts = [x for x in rows if x.get("category") == "analyst rating"]
    d0, d1 = min(x["date"][:10] for x in items), max(x["date"][:10] for x in items)
    fmt = lambda d: date.fromisoformat(d).strftime("%d %b").lstrip("0")  # noqa: E731
    st.markdown(CO_NEWS_CSS, unsafe_allow_html=True)
    ui_kpis([("Relevant news", str(len(rel)), f"of {len(items)} collected, {len(rated)} rated"),
             ("Touch a thesis", str(n_sup + n_ch), f"{n_sup} support, {n_ch} challenge"),
             ("Analyst actions", str(len(analysts)), "rating and target changes"),
             ("Period", f"{fmt(d0)} – {fmt(d1)}", "news desk, per holding")])
    c1, c2 = st.columns([5, 1.3])
    view = c1.segmented_control("Show", CO_NEWS_VIEWS, default="All", key=f"cn_view_{t}",
                                label_visibility="collapsed") or "All"
    mat = c2.toggle("Material only", value=False, key=f"cn_mat_{t}",
                    help="Only news rated as new company-specific information (materiality 2) or as able to "
                         "change the investment case (3).")
    cat = {"Legal and regulatory": "legal/regulatory", "Business": "product/business"}.get(view)
    shown = [x for x in rows if (not mat or _i(x.get("materiality"), 1) >= 2) and (not cat or x.get("category") == cat)]

    def _row(x, analyst=False):
        m = _i(x.get("materiality"), 1)
        ti, eff = _th(x), x.get("thesis_effect")
        pill = ""
        if ti is not None:
            pill = (f"<span class='ui-pill {'ok' if eff == 'supports' else 'no'}'>{escape(eff)}"
                    f"{' T' + str(ti + 1) if analyst else ''}</span>")
        a = _an(x)
        if analyst and a:
            cur = "$" if str(a.get("currency") or "USD").upper() in ("USD", "$") else escape(str(a.get("currency"))) + " "
            pt, pr = _f(a.get("price_target")), _f(a.get("prior_target"))
            bits = [str(a.get("firm")), str(a.get("rating") or ""), str(a.get("action") or "")]
            txt = " · ".join(escape(b) for b in bits if b and b != "None")
            if pt:
                txt += f" · target {cur}{pt:,.0f}" + (f" from {cur}{pr:,.0f}" if pr else "")
        else:
            txt = escape(str(x.get("reason") or x.get("title") or ""))
        url, pub = str(x.get("url") or ""), escape(str(x.get("publisher") or "source"))
        meta = [f"<a href='{escape(url, quote=True)}' target='_blank' rel='noopener'>{pub} ↗</a>"
                if url.startswith(("http://", "https://")) else pub]
        if not analyst:
            meta.append(escape(str(x.get("category") or "")))
        if m >= 3:
            meta.append("could change the investment case")
        if x.get("_more"):
            meta.append(f"{x['_more']} more report{'s' if x['_more'] > 1 else ''} on this")
        ar = _f(x.get("ar0"))
        react = (f"<span title='Share price move on that day minus the market. It does not prove that this news "
                 f"caused the move.'>{ar * 100:+.1f}% vs market</span>") if ar is not None and m >= 2 else ""
        return (f"<div class='cn-row'><div class='cn-d'>{fmt(x['date'][:10])}</div><div><div class='cn-t'>{pill}{txt}</div>"
                f"<div class='cn-m'>{' · '.join(b for b in meta if b)}</div></div><div class='cn-r'>{react}</div></div>")

    def _card(title, note, body, extra=None):
        with st.container(border=True):
            st.markdown(f"<div class='cn-h'><b>{title}</b><span class='small'>{note}</span></div>" + "".join(body),
                        unsafe_allow_html=True)
            if extra:
                with st.expander(f"Show {len(extra)} more"):
                    st.markdown("".join(extra), unsafe_allow_html=True)

    any_card = False
    if view != "Analysts":                        # je These
        groups = {}
        for x in shown:
            if x.get("category") != "analyst rating" and _th(x) is not None:
                groups.setdefault(_th(x), []).append(x)
        for ti in sorted(groups):
            th = theses[ti] if ti < len(theses) else {}
            stt = str(th.get("status") or "").lower()
            pill = f"<span class='ui-pill {({'intact': 'ok', 'broken': 'no'}).get(stt, 'wait')}'>{escape(stt)}</span>" if stt else \
                f"{len(groups[ti])} item{'s' if len(groups[ti]) > 1 else ''}"
            full = str(th.get("thesis") or "thesis no longer in the list")
            name = escape(full if len(full) <= 110 else full[:110].rsplit(" ", 1)[0] + " …")
            body = [_row(x) for x in groups[ti]]
            _card(f"T{ti + 1} · {name}", pill, body[:6], body[6:])
            any_card = True
    if view in ("All", "Analysts", "Touches a thesis"):
        an = [x for x in shown if x.get("category") == "analyst rating" and (view != "Touches a thesis" or _th(x) is not None)]
        if an:
            body = [_row(x, analyst=True) for x in an]
            _card("Analysts", "rating and price target changes by named firms", body[:8], body[8:])
            any_card = True
    if view != "Analysts" and view != "Touches a thesis":
        rest = [x for x in shown if x.get("category") != "analyst rating" and _th(x) is None]
        if rest:
            body = [_row(x) for x in rest]
            _card("Other news", "no thesis affected", body[:10], body[10:])
            any_card = True
    if not any_card:
        st.caption("No news for this filter.")
    st.caption("Each line is the app's own one-sentence finding from the rating step, not the headline; the link opens "
               "the source. News is tied to a thesis when it is rated, so after a new annual report the thesis numbers "
               "of older items can be off.")


def valuation_section(t):
    """Reverse DCF mit Reglern, Financial Quality und Peer-Vergleich (Yahoo, 24 h zwischengespeichert)."""
    from lib import valuation_data as vd
    from company_view import render_valuation
    d = vd.payload(t)
    if d is None and not st.session_state.get(f"val_failed_{t}"):
        with st.spinner(f"Loading valuation data for {t} (Yahoo Finance, about 15 seconds) …"):
            try:
                d = vd.payload(t, refresh=True)
            except Exception as ex:
                st.session_state[f"val_failed_{t}"] = str(ex)[:200]
    res = render_valuation(d or {"t": t, "missing": True, "error": st.session_state.get(f"val_failed_{t}")},
                           key=f"valuation_{t}")
    if getattr(res, "refresh", None):
        st.session_state.pop(f"val_failed_{t}", None)
        with st.spinner("Refreshing valuation data …"):
            try:
                vd.payload(t, refresh=True)
            except Exception as ex:
                st.error(f"Refresh failed: {ex}")
                return
        st.rerun()
    if getattr(res, "suggest", None):
        if not ab.load_settings()["openrouter"]:
            st.warning("No OpenRouter key – enter it under Settings first.")
            return
        with st.spinner("The model proposes a base case from the annual report (about 10 seconds) …"):
            try:
                vd.suggest_case(t)
            except Exception as ex:
                st.error(f"No AI case: {ex}")
                return
        st.rerun()


def _money(v, cur="USD", d=0):
    if v is None:
        return "–"
    sym = {"USD": "$", "EUR": "€", "GBP": "£"}.get(cur or "USD", "")
    return f"{'−' if v < 0 else ''}{sym}{abs(v):,.{d}f}" + ("" if sym else f" {cur}")


def _p1(v):
    return "–" if v is None else f"{v * 100:+.1f}%"


def forecast_model_section(t):
    """Eigenes Prognosemodell: Kursziel, Rating, Szenarien, Schaetzungen, Revisionen (lib/forward_model.py)."""
    from lib import forward_model as fm
    o = fm.latest(t)
    with st.container(border=True, key=f"fm_box_{t}"):
        c1, c2, c3 = st.columns([5, 1.3, 1.1])
        sub = ("No model yet – builds a 5-year forecast with bull, base and bear case and an own price target "
               "(about 20 seconds, AI drivers cost about $0.002).") if not o else (
            f"updated {escape(o.get('created', '')[:10])} after {escape(str(o.get('trigger') or ''))} · drivers "
            f"{'proposed by AI, bounded' if (o.get('meta') or {}).get('model') else 'from consensus and history'} · "
            "Python computes EPS, DCF and price target")
        c1.markdown(f"**Forecast model** {BETA_BADGE} <span class='ii' data-tip='Revenue growth, EBIT margin, D&A and "
                    "capex per year are the drivers. Price target in 12 months = 50% DCF (5 plan years, 5 fade years, "
                    "terminal value via NOPAT × (1 − g/RONIC)) + 50% target P/E × forward EPS; scenarios weighted "
                    "25/50/25. BUY above +15% expected return, SELL below −10%.'>i</span><br>"
                    f"<span class='small'>{sub}</span>", unsafe_allow_html=True)
        if c2.button("Recalculate" if o else "Build model", key=f"fm_run_{t}", icon=":material/refresh:"):
            ai = bool(ab.load_settings()["openrouter"])
            with st.spinner("Loading actuals from Yahoo Finance and setting the drivers …"):
                try:
                    fm.run(t, trigger="manual", use_ai=ai)
                    st.rerun()
                except Exception as ex:
                    st.error(f"Model not built: {ex}")
        if not o:
            return
        c3.download_button("Excel", lambda: fm.export_xlsx(t), file_name=f"{t}_forecast_model.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           key=f"fm_xl_{t}", icon=":material/download:",
                           disabled=not _xlsx_ready(), help=None if _xlsx_ready() else XLSX_HINT)
        a = o["actuals"]
        cur = a.get("cur") or "USD"
        if o.get("warn"):
            st.info(o["warn"], icon=":material/currency_exchange:")
        hist = fm.history(t)
        prev = hist[-2] if len(hist) >= 2 else None
        rcol = {"BUY": "#1D9E75", "SELL": "#E24B4A"}.get(o.get("rating"), "var(--fm-acc,#B89A5A)")
        tiles = [("Own price target (12m)", _money(o.get("pt"), cur), f"price {_money(a.get('price'), cur, 2)}"),
                 ("Rating", f"<span style='color:{rcol}'>{escape(o.get('rating') or '–')}</span>",
                  f"{_p1(o.get('ret'))} incl. dividend"),
                 ("vs consensus target", _money(a.get("cons_pt"), cur) if a.get("cons_pt") else "–",
                  (f"own target {abs(o['pt'] / a['cons_pt'] - 1) * 100:.0f}% "
                   f"{'below' if o['pt'] < a['cons_pt'] else 'above'}") if a.get("cons_pt") and o.get("pt") else "no consensus"),
                 ("Last revision", (_money(o["pt"] - prev["pt"], cur) if prev and prev.get("pt") is not None
                                    and o.get("pt") is not None else "–"),
                  f"from {_money(prev['pt'], cur)} ({escape(str(prev.get('trigger') or ''))}, {prev.get('date')})" if prev else "first version")]
        st.markdown("<div class='fm-k'>" + "".join(f"<div><div class='l'>{l}</div><div class='v'>{v}</div><div class='l'>{s}</div></div>"
                                                   for l, v, s in tiles) + "</div>", unsafe_allow_html=True)
        txt = o.get("text") or {}
        story = {"bull": txt.get("bull_case"), "base": txt.get("base_case"), "bear": txt.get("bear_case")}
        rows = []
        for s in ("bull", "base", "bear"):
            r = o["scen"][s]
            rows.append([f"<b>{s.capitalize()}</b>" if s == "base" else s.capitalize(), f"{o['weights'][s]:.0%}",
                         _money(r["pt"], cur), _money(r["dcf_12m"], cur), _money(r.get("pe_val"), cur),
                         f"{r['tv_share']:.0%}" if r.get("tv_share") else "–", escape(story[s] or "")])
        html_table(["Scenario", "Weight", "Target", "DCF in 12m", "P/E value", "TV share", "What has to happen"], rows)
        base = o["scen"]["base"]["rows"]
        cons = {str(c.get("fy")): c for c in a.get("cons") or []}
        fin = a.get("fin_cur") or cur
        line = lambda lab, f: [lab] + [f(r) for r in base]
        html_table(["Base case"] + [f"FY{r['fy']}E" for r in base], [
            line(f"Revenue ({fin} bn)", lambda r: f"{r['rev'] / 1000:,.1f}"),
            line("Growth", lambda r: f"{r['growth']:.1%}"),
            line("EBIT margin", lambda r: f"{r['margin']:.1%}"),
            line("<b>EPS (own)</b>", lambda r: f"<b>{r['eps']:.2f}</b>" if r.get("eps") is not None else "–"),
            line("<span class='small'>EPS consensus</span>",
                 lambda r: f"<span class='small'>{cons[str(r['fy'])]['eps']:.2f}</span>" if cons.get(str(r["fy"]), {}).get("eps") else "–"),
            line(f"Free cash flow ({fin} bn)", lambda r: f"{r['ufcf'] / 1000:,.1f}"),
            line("Capex % revenue", lambda r: f"{r['capex'] / r['rev']:.1%}")])
        notes = []
        if txt.get("key_driver"):
            notes.append(f"Key driver: {escape(txt['key_driver'])}")
        if (o.get("meta") or {}).get("ai_error"):
            notes.append(f"AI drivers failed ({escape(o['meta']['ai_error'][:80])}) – defaults used")
        d0 = o["drivers"]["base"]
        notes.append(f"WACC {d0['wacc']:.1%} · perpetual growth {d0['tg']:.1%} · target P/E {d0['exit_pe']:.1f}x · "
                     f"actuals as of {escape(str(a.get('asof', ''))[:10])} (Yahoo Finance)")
        st.caption(" · ".join(notes))
        with st.expander(f"Revisions ({len(hist)})"):
            if len(hist) >= 2:
                df = pd.DataFrame([{"date": h["date"], "Price target": h.get("pt"), "Share price": h.get("price")} for h in hist])
                if _arrow_ok():
                    st.line_chart(df.groupby("date").last(), height=220, color=["#B89A5A", "#888780"])
            yrs = sorted({y for h in hist for y in (h.get("eps") or {})})[:3]
            html_table(["Date", "Trigger", "Price", "Target", "Rating"] + [f"EPS FY{y}" for y in yrs],
                       [[h.get("date"), escape(str(h.get("trigger") or "")), _money(h.get("price"), cur, 2), _money(h.get("pt"), cur),
                         h.get("rating") or "–"] + [f"{h['eps'][y]:.2f}" if (h.get("eps") or {}).get(y) is not None else "–" for y in yrs]
                        for h in reversed(hist[-15:])])
        with st.expander("Sensitivity of the DCF value per share (base case)"):
            sg = o.get("sens") or {}
            if sg.get("grid"):
                html_table(["Perpetual growth \\ WACC"] + [f"{w:.1%}" for w in sg["wacc"]],
                           [[f"{g:.1%}"] + [_money(v, cur) for v in row] for g, row in zip(sg["tg"], sg["grid"])])
        with st.expander("Adjust drivers (base case)"):
            st.caption("Change the base case; bull and bear keep their distance to it. Recalculates without new data "
                       "or AI and is logged as a revision.")
            yrs = [f"FY{r['fy']}E" for r in base]
            ed = pd.DataFrame({"Driver": ["Revenue growth %", "EBIT margin %", "D&A % revenue", "Capex % revenue"],
                               **{y: [round(d0[k][i] * 100, 2) for k in ("growth", "margin", "da_pct", "capex_pct")]
                                  for i, y in enumerate(yrs)}})
            if _arrow_ok():
                new = st.data_editor(ed, hide_index=True, disabled=["Driver"], key=f"fm_ed_{t}", width="stretch")
            else:                                         # ohne pyarrow: Zahlenfelder statt Tabellen-Editor
                hc = st.columns([1.7] + [1] * len(yrs))
                for i_, y_ in enumerate(yrs):
                    hc[i_ + 1].caption(y_)
                vals = {y_: [] for y_ in yrs}
                for j_, drv_ in enumerate(ed["Driver"]):
                    cc = st.columns([1.7] + [1] * len(yrs))
                    cc[0].markdown(f"<span class='small'>{escape(drv_)}</span>", unsafe_allow_html=True)
                    for i_, y_ in enumerate(yrs):
                        vals[y_].append(cc[i_ + 1].number_input(f"{drv_} {y_}", value=float(ed[y_][j_]), step=0.25,
                                                                 key=f"fm_n_{t}_{j_}_{i_}", label_visibility="collapsed"))
                new = pd.DataFrame({"Driver": list(ed["Driver"]), **vals})
            e1, e2, e3, e4 = st.columns(4)
            pe = e1.number_input("Target P/E", 4.0, 80.0, float(d0["exit_pe"]), 0.5, key=f"fm_pe_{t}")
            wacc = e2.number_input("WACC %", 5.0, 16.0, round(d0["wacc"] * 100, 2), 0.25, key=f"fm_w_{t}")
            tg = e3.number_input("Perpetual growth %", 0.0, 4.0, round(d0["tg"] * 100, 2), 0.25, key=f"fm_tg_{t}")
            if e4.button("Recalculate", key=f"fm_re_{t}", type="primary"):
                nb = dict(d0)
                for j, k in enumerate(("growth", "margin", "da_pct", "capex_pct")):
                    nb[k] = [round(float(new.iloc[j][y]) / 100, 4) for y in yrs]
                nb.update({"exit_pe": float(pe), "wacc": float(wacc) / 100, "tg": float(tg) / 100})
                drv = fm.rebase(o["drivers"], nb)
                for s in ("bull", "bear"):
                    drv[s]["tg"] = nb["tg"]
                fm.recalc(t, drv)
                st.rerun()


def short_term_section(t):
    """Short-term view (Beta): Analyse des Forecasters fuer die naechste Woche. Die Begruendung steht vorn, die
    Richtung nur als Zeile darunter. Ein Lauf startet nur ueber den Knopf (nicht in der Automatik)."""
    from lib import forecaster as fcr

    def num(x):
        try:
            return f"{float(x):g}"
        except Exception:
            return ""
    try:
        o = fcr.latest(t)
    except Exception:
        o = None
    with st.container(border=True, key=f"stv_box_{t}"):
        c1, c2 = st.columns([5, 1.4])
        if o:
            fc = o.get("fc") or {}
            chk = (f"fact check {fc.get('matched')}/{fc.get('total')} numbers found in the agent's inputs"
                   if fc.get("total") is not None else "not fact-checked")
            sub_ = f"next week · written {escape(o['date'])} from news, key figures and prices · {chk}"
        else:
            sub_ = ("No view yet – one agent run reads the latest news, key figures and prices and writes what speaks for "
                    "and against the stock next week (about 40 seconds, about $0.01).")
        c1.markdown(f"**Short-term view** {BETA_BADGE} <span class='ii' data-tip='Written by the forecaster agent from "
                    "FinRobot with our changes: latest news without duplicates, fixed sections, a fact check against the "
                    "data the agent fetched. Read it for the reasons. The direction for next week is a rough guess whose "
                    "hit rate has never been evaluated.'>i</span><br>"
                    f"<span class='small'>{sub_}</span>", unsafe_allow_html=True)
        if c2.button("Update view" if o else "Write view", key=f"stv_run_{t}", icon=":material/refresh:",
                     help="One agent run for this company: about 40 seconds, about $0.01. Runs in the background."):
            _start_company_run(t, steps=["forecast"], label=f"{t}: short-term view",
                               extra={"plan_args": {"include_forecast": True, "forecast_days": -1}})
        if not o:
            return
        v = o["view"]
        if v.get("ok"):
            def box(title, items, col, bg):
                rows = "".join(
                    "<div style='margin-bottom:6px'>" + (f"<b>{escape(i['title'])}.</b> " if i.get("title") else "")
                    + f"{escape(i.get('text') or '')}</div>" for i in items)
                return (f"<div style='flex:1 1 280px;background:{bg};border-radius:10px;padding:12px 14px'>"
                        f"<div style='font-weight:600;color:{col};margin-bottom:6px;font-size:calc(15px*var(--bfs,1))'>{title}</div>"
                        f"<div style='font-size:calc(15px*var(--bfs,1));line-height:1.5'>{rows}</div></div>")
            st.markdown("<div style='display:flex;flex-wrap:wrap;gap:12px;margin-top:6px'>"
                        + box("What speaks for the stock", v["positives"], "#1D9E75", "rgba(29,158,117,.10)")
                        + box("What speaks against it", v["concerns"], "#E24B4A", "rgba(226,75,74,.10)") + "</div>",
                        unsafe_allow_html=True)
            if v.get("summary"):
                st.markdown(f"<div style='margin-top:12px;font-size:calc(15px*var(--bfs,1));line-height:1.55'><b>Why.</b> "
                            f"{escape(v['summary'])}</div>", unsafe_allow_html=True)
            if v.get("intro"):
                st.caption(v["intro"].replace("$", "\\$"))
        else:
            st.markdown(o["answer"].replace("TERMINATE", "").replace("$", "\\$"))
        pr = o.get("pred") or {}
        if pr.get("direction"):
            rng = (f" {num(pr.get('low'))}–{num(pr.get('high'))}%" if pr.get("low") is not None
                   and pr.get("high") not in (None, pr.get("low")) else
                   (f" {num(pr.get('low'))}%" if pr.get("low") is not None else ""))
            line = f"Direction for next week: <b>{escape(str(pr['direction']).lower())}{rng}</b>"
        else:
            line = "No direction given"
        try:
            ls = fcr.log_stats()
        except Exception:
            ls = {"n": 0}
        note = "Hit rate not evaluated."
        if ls.get("n", 0) >= 5 and ls.get("top"):
            d_, lo_, hi_ = ls["top"]
            note += (f" Of {ls['n']} runs so far, {ls['top_n']} gave {str(d_).lower()} {num(lo_)}–{num(hi_)}%, "
                     "so read the reasons, not the number.")
        if (o.get("fc") or {}).get("unmatched"):
            note += " Not found in the inputs: " + ", ".join(escape(str(x)) for x in o["fc"]["unmatched"]) + "."
        st.markdown(f"<div class='small' style='margin-top:10px;padding-top:8px;border-top:1px solid rgba(128,128,128,.25)'>"
                    f"{line} · {note}</div>", unsafe_allow_html=True)


def committee_section(t):
    """Letztes Votum des Investment Committee (bisher nur als Datei vorhanden)."""
    from lib import pipeline as pl
    c = pl.last_committee(t)
    if not c:
        return
    with st.container(border=True):
        rec = (c.get("recommendation") or "no vote").upper()
        col = {"BUY": "#1D9E75", "SELL": "#E24B4A"}.get(rec, "#B89A5A")
        tp = f" · target {_money(c['target'])}" if c.get("target") else ""
        st.markdown(f"**Investment Committee** {BETA_BADGE} <span class='small'>· vote of {escape(c.get('date') or '')}</span><br>"
                    f"<span style='font-size:calc(18px*var(--bfs,1));font-weight:600;color:{col}'>{escape(rec)}</span>"
                    f"<span class='small'>{escape(tp)}</span>", unsafe_allow_html=True)
        with st.expander("Read the vote and minutes"):
            try:
                st.markdown(Path(c["path"]).read_text(encoding="utf-8"))
            except Exception as ex:
                st.caption(f"File not readable: {ex}")


def quarter_pdf_row(t):
    """Quarter Records als einseitige PDFs: lib/quarter_pdf.py setzt sie ohne Modellaufruf aus den gespeicherten Records."""
    try:
        from lib import quarter_pdf as qp
        items = [x for x in qp.ensure(t) if x.get("pdf")]
    except Exception:
        items = []
    if not items:
        return
    with st.container(border=True, key=f"qpdf_box_{t}"):
        st.markdown("**Quarter records as PDF** <span class='small'>· one page per quarter: results, guidance, status "
                    "and evidence per thesis · set from the stored record without a model call</span>",
                    unsafe_allow_html=True)
        cols = st.columns(max(4, len(items)))
        for c, x in zip(cols, reversed(items)):
            c.download_button(x["label"], lambda p=x["pdf"]: Path(p).read_bytes(), file_name=Path(x["pdf"]).name,
                              mime="application/pdf", key=f"qpdf_{t}_{x['label']}", icon=":material/picture_as_pdf:",
                              width="stretch", help=("Judged against earlier theses - review the quarter again. "
                                                     if x.get("stale") else "") + str(x.get("headline") or ""))


def downloads_section(t):
    """Alle Agent-Ergebnisse dieser Firma einzeln und als ZIP (lib/downloads.py)."""
    from lib import downloads as dl
    items = dl.company_items(t)
    with st.container(border=True, key=f"dl_box_{t}"):
        h1, h2 = st.columns([5, 1.6])
        h1.markdown(f"**Downloads** <span class='small'>· {len(items)} files from all agents for {escape(t)}</span>",
                    unsafe_allow_html=True)
        if not items:
            st.caption("No agent results yet.")
            return
        h2.download_button("All as ZIP", lambda: dl.zip_bytes(items, t), file_name=f"{t}_BLUMBOERG_{date.today()}.zip",
                           mime="application/zip", key=f"dl_zip_{t}", icon=":material/folder_zip:", type="primary")
        groups = {}
        for it in items:
            groups.setdefault(it["group"], []).append(it)
        for g, its in groups.items():
            st.markdown(f"<div class='dl-g'>{escape(g)}</div>", unsafe_allow_html=True)
            for i, it in enumerate(its[:6]):
                c1, c2 = st.columns([5, 1.6])
                c1.markdown(f"<span class='small'>{escape(it['label'].replace(' bis ', ' to '))}</span>", unsafe_allow_html=True)
                c2.download_button(it["fmt"], it["get"], file_name=it["name"], mime=it["mime"],
                                   key=f"dl_{t}_{g}_{i}_{it['fmt']}", icon=":material/download:", width="stretch",
                                   disabled=it["fmt"] == "XLSX" and not _xlsx_ready(),
                                   help=XLSX_HINT if it["fmt"] == "XLSX" and not _xlsx_ready() else None)


def _wb_enrich(t, payload):
    """Thesen der Firmenseite mit Workbench-Daten (ID, offen, letzte Entscheidung) ergaenzen; neue Thesen anhaengen.
    Massgeblich sind die Thesen des Thesis Books. Bewertet die letzte Earnings Review noch andere Thesen (aelterer
    Annual Report), stehen diese in payload["theses_old"] und nicht mehr zwischen den aktuellen."""
    from lib import thesis_tracker as tt
    from lib import thesis_workbench as tw
    rows, old = list(payload.get("theses") or []), []
    try:
        book = tt.load_book(t) or {}
        if book.get("theses") and tt.book_is_current(t, book):
            ids = [tt.thesis_id(r.get("thesis"), book) for r in rows]
            old = [r for r, i in zip(rows, ids) if not i]
            rows = [{**r, "_tid": i} for r, i in zip(rows, ids) if i]
    except Exception:
        rows, old = list(payload.get("theses") or []), []
    payload = {**payload, "theses": rows, "theses_old": old}
    try:                                       # Quarter Records juenger als die letzte Earnings Review? Dann Hinweis
        from lib.pipeline import last_review
        rev = last_review(t)
        why = tt.review_outdated(t, rev.get("date")) if rev else ""
        if why.startswith("quarter records"):
            payload["review_note"] = {"date": rev.get("date"), "why": why}
    except Exception:
        pass
    try:
        cs = tw.cards(t, payload)
    except Exception:
        return payload, []
    for r in rows:
        k = tw._norm(r.get("thesis"))
        c = next((c for c in cs if r.get("_tid") and c["id"] == r["_tid"]), None) or \
            next((c for c in cs if k in [tw._norm(c["thesis"])] + [tw._norm(h.get("thesis")) for h in c["history"]]), None)
        if c:
            r.update({"wb_id": c["id"], "wb_open": c["open"], "status": c["status"], "thesis": c["thesis"],
                      "signpost": c["signpost"] or r.get("signpost"),
                      "wb_last": f"{c['last']['date']}: {c['last']['summary']}" if c.get("last") else ""})
    have = {r.get("wb_id") for r in rows}
    for c in cs:
        if c["id"] not in have:
            rows.append({"thesis": c["thesis"], "status": c["status"] if c["status"] != "baseline" else "new",
                         "statuses": {}, "evidence": "", "baseline": "", "signpost": c["signpost"], "wb_id": c["id"],
                         "wb_open": c["open"],
                         "wb_last": f"{c['last']['date']}: {c['last']['summary']}" if c.get("last") else ""})
    return {**payload, "theses": rows}, cs


def thesis_workbench_section(t, cs):
    """Offene Thesen-Fragen und das Gespraech mit dem Thesen-Agenten (lib/thesis_workbench.py)."""
    from lib import thesis_workbench as tw
    opn = [c for c in cs if c["open"]]
    tid = st.session_state.get(f"wb_tid_{t}")
    if not opn and not tid:
        return
    with st.container(border=True, key=f"wb_box_{t}"):
        if opn and not tid:
            c1, c2 = st.columns([5, 1.6])
            c1.markdown(f"**Thesis workbench** {BETA_BADGE} <span class='small'>· {len(opn)} "
                        f"{'thesis needs' if len(opn) == 1 else 'theses need'} a decision: "
                        + ", ".join(f"{escape(c['id'])} {escape(c['status'])}" for c in opn) + "</span>",
                        unsafe_allow_html=True)
            if c2.button("Resolve with agent", key=f"wb_go_{t}", type="primary", width="stretch"):
                st.session_state[f"wb_tid_{t}"] = opn[0]["id"]
                st.rerun()
            return
        c = next((x for x in cs if x["id"] == tid), None)
        if not c:
            st.session_state.pop(f"wb_tid_{t}", None)
            return
        wb = tw.load(t)
        h1, h2, h3 = st.columns([4.6, 1.8, 0.9])
        h1.markdown(f"**Thesis workbench · {escape(c['id'])}** <span class='pill-s s-{escape(c['status'])}'>{escape(c['status'])}</span>"
                    f"<br><span class='small'>{escape(c['thesis'])}</span>", unsafe_allow_html=True)
        auto = h2.toggle("Agent may apply changes itself", value=bool(wb.get("auto")), key=f"wb_auto_{t}")
        if auto != bool(wb.get("auto")):
            tw.set_auto(t, auto)
        if h3.button("Close", key=f"wb_close_{t}", icon=":material/close:"):
            st.session_state.pop(f"wb_tid_{t}", None)
            st.rerun()
        others = [x for x in cs if x["id"] != tid]
        if others:
            pick = st.segmented_control("Thesis", [x["id"] for x in cs], default=tid, key=f"wb_pick_{t}_{tid}",
                                        label_visibility="collapsed",
                                        format_func=lambda i: next(f"{x['id']} · {x['status']}" for x in cs if x["id"] == i))
            if pick and pick != tid:
                st.session_state[f"wb_tid_{t}"] = pick
                st.rerun()
        hist = wb["chats"].get(tid) or []
        has_key = bool(ab.load_settings()["openrouter"])
        err = st.session_state.pop(f"wb_err_{t}", None)
        if err:
            st.error("The agent got no answer from the model. " + (
                "Your OpenRouter budget is used up – raise it on openrouter.ai, then try again. " if
                any(w in err.lower() for w in ("budget", "limit exceeded", "credits", " 402")) else "") + f"Details: {err[:300]}")
        if not hist:
            st.caption("The agent pulls the data it needs (KPI history, quarter records, earnings review, news, model, "
                       "your research) and starts with a diagnosis. About 20–40 seconds, a few cents at most.")
            if st.button("Start diagnosis", key=f"wb_diag_{t}_{tid}", type="primary", disabled=not has_key):
                with st.spinner("The agent is pulling data and diagnosing the thesis …"):
                    try:
                        tw.ask(t, tid)
                    except Exception as ex:                 # Fehler ueber den Neustart der Seite retten
                        st.session_state[f"wb_err_{t}"] = str(ex)
                st.rerun()
            if not has_key:
                st.warning("No OpenRouter key – enter it under Settings first.")
        for mi, m in enumerate(hist):
            with st.chat_message("user" if m["role"] == "user" else "assistant"):
                if m.get("tools"):
                    st.markdown(" ".join(f"<span class='wb-chip'>{escape(x)}</span>" for x in m["tools"]), unsafe_allow_html=True)
                st.markdown(m["content"])
                applied = m.get("applied") or []
                for ai, a in enumerate(m.get("actions") or []):
                    done = ai < len(applied) and applied[ai]
                    ca, cb = st.columns([5, 1.2])
                    ca.markdown(f"<div class='wb-act'><b>{escape(tw.describe(a))}</b>"
                                + (f"<br><span class='small'>{escape(str(a.get('note') or ''))}</span>" if a.get("note") else "")
                                + "</div>", unsafe_allow_html=True)
                    if done:
                        cb.markdown(f"<span class='small'>{'✓ applied' if done.get('ok') else '✗ ' + escape(done.get('summary', ''))}</span>",
                                    unsafe_allow_html=True)
                    elif cb.button("Apply", key=f"wb_ap_{t}_{tid}_{mi}_{ai}", width="stretch"):
                        r = tw.apply(t, tid, a)
                        wb2 = tw.load(t)
                        msg = wb2["chats"][tid][mi]
                        msg["applied"] = (msg.get("applied") or []) + [None] * (len(msg.get("actions") or []) - len(msg.get("applied") or []))
                        msg["applied"][ai] = r
                        tw.save(t, wb2)
                        if r.get("run"):
                            _start_company_run(t, steps=[r["run"]], label=f"{t}: {r['run'].replace('_', ' ')} (thesis workbench)",
                                               extra={"plan_args": {"force": [r["run"]]}} if r["run"] != "quarter_review" else None)
                        st.rerun()
                for a in applied:
                    if a and a.get("run") and m.get("role") == "assistant" and wb.get("auto"):
                        st.caption(f"Started: {a['run'].replace('_', ' ')} – results appear under Runs.")
        if hist:
            q = st.chat_input(f"Ask about {tid} …", key=f"wb_in_{t}_{tid}", disabled=not has_key)
            if q:
                with st.spinner("The agent is thinking …"):
                    try:
                        m = tw.ask(t, tid, q)
                        for a in m.get("applied") or []:
                            if a and a.get("run"):
                                _start_company_run(t, steps=[a["run"]], label=f"{t}: {a['run'].replace('_', ' ')} (thesis workbench)")
                    except Exception as ex:
                        st.session_state[f"wb_err_{t}"] = str(ex)
                st.rerun()
            b1, _ = st.columns([1.3, 5])
            if b1.button("New conversation", key=f"wb_reset_{t}_{tid}", icon=":material/restart_alt:"):
                tw.reset_chat(t, tid)
                st.rerun()
        jr = list(reversed(wb["journal"]))[:8]
        if jr:
            st.markdown("<div class='small' style='margin-top:6px;font-weight:600'>Journal</div>"
                        + "".join(f"<div class='small'>{escape(j['date'])} · {escape(j['tid'])} · {escape(j['summary'])}"
                                  + (" <i>(agent)</i>" if j.get("by") == "agent" else "")
                                  + (f" – {escape(j['note'][:160])}" if j.get("note") else "") + "</div>" for j in jr),
                        unsafe_allow_html=True)


def _quarter_reports(t):
    """Quarter Records als Eintraege der Report-Liste auf der Firmenseite (je Quartal eine Seite, lib/quarter_pdf.py)."""
    try:
        from lib import quarter_pdf as qp
        return [{"id": f"qr_{t}_{x['label'].replace(' ', '_')}", "kind": "quarter", "date": x.get("release") or x["end"],
                 "title": f"Quarter Record {x['label']}", "headline": x.get("headline") or "",
                 "fc_matched": x.get("fc_matched"), "fc_total": x.get("fc_total"), "stale": bool(x.get("stale")),
                 "pdf": os.path.relpath(x["pdf"], ab.AIF).replace("\\", "/")}
                for x in reversed(qp.ensure(t)) if x.get("pdf")]
    except Exception:
        return []


def report_viewer(t, rid):
    """Geoeffneter Report direkt unter der Report-Liste; klappt animiert auf und beim Schliessen wieder zu."""
    from lib import company_data as cd
    closing = st.session_state.get("report_closing") == rid
    e = next((x for x in cd.load_index() if x["id"] == rid), None)
    if e is None and str(rid).startswith("qr_"):          # Quarter Record (einseitiges PDF, nicht im Archiv-Index)
        e = next((x for x in _quarter_reports(t) if x["id"] == rid), None)
    box = st.container(border=True, key=f"rv{'x' if closing else ''}_{rid}")
    with box:
        c1, c2, c3 = st.columns([6, 1.4, 1])
        c1.markdown(f"**{escape(t)} {escape(e['title'] if e else '')}** <span class='small'>· "
                    f"{escape(e['date'] if e else '')}</span>", unsafe_allow_html=True)
        has_pdf = bool(e and e.get("pdf") and (ab.AIF / e["pdf"]).exists())
        if has_pdf:
            c2.download_button("Download PDF", (ab.AIF / e["pdf"]).read_bytes(), file_name=Path(e["pdf"]).name,
                               mime="application/pdf")
        if c3.button("Close", key=f"rv_close_{rid}", icon=":material/close:"):
            st.session_state["report_closing"] = rid
            st.rerun()
        view = st.segmented_control("View", ["PDF"] if has_pdf and (e or {}).get("kind") == "quarter" else
                                    ["PDF", "With fact check"] if has_pdf else ["With fact check"],
                                    default="PDF" if has_pdf else "With fact check", key=f"rview_{rid}",
                                    label_visibility="collapsed")
        if view == "PDF" and has_pdf:
            pdf_path = ab.AIF / e["pdf"]
            for img in pdf_pages(str(pdf_path), pdf_path.stat().st_mtime):
                st.image(img, width="stretch")
        else:
            st.caption("Report text with fact check: green = number and context found in the sources (hover "
                       "to see source and passage, the number is highlighted), yellow = number is in the sources but in a "
                       "different context, red = not found.")
            if not (ab.site_dir() / f"archive_{rid}.html").exists():
                cd.archive_pages()
            embed(f"archive_{rid}.html", 3200)
    if closing:                                       # Zuklapp-Animation abspielen lassen, dann entfernen
        time.sleep(0.6)
        st.session_state.pop("report_id", None)
        st.session_state.pop("report_closing", None)
        st.rerun()


@st.cache_data(show_spinner="Loading PDF …", max_entries=20)
def pdf_pages(path, mtime, zoom=1.7):
    """PDF-Seiten als PNG-Bilder (PyMuPDF), damit der Report direkt in der App angezeigt wird."""
    import fitz
    with fitz.open(path) as doc:
        return [pg.get_pixmap(matrix=fitz.Matrix(zoom, zoom)).tobytes("png") for pg in doc]


CHAT_CSS = """<style>
.ans p{margin:0 0 .55rem}.ans ul{margin:.1rem 0 .6rem 1.1rem;padding:0}.ans li{margin:.15rem 0}
.ans .num{border-radius:3px;padding:0 2px;position:relative;cursor:help}
.ans .num.ok{background:rgba(29,158,117,.13);border-bottom:2px solid #1D9E75}
.ans .num.no{background:rgba(226,75,74,.13);border-bottom:2px solid #E24B4A}
.ans .num.un{background:rgba(127,127,127,.12)}
.ans .num.ctx{background:rgba(239,159,39,.16);border-bottom:2px dashed #BA7517}
.ans .num[data-tip]:hover::after{content:attr(data-tip);position:absolute;left:0;top:calc(100% + 6px);z-index:50;width:max-content;
max-width:420px;white-space:pre-line;background:#1E1B16;color:#fff;font-size:calc(15.5px*var(--bfs,1));line-height:1.45;padding:8px 10px;border-radius:8px;
box-shadow:0 6px 20px rgba(0,0,0,.18);pointer-events:none}
.ans .cite{display:inline-block;font-size:calc(14px*var(--bfs,1));line-height:16px;min-width:17px;text-align:center;border-radius:8px;
background:rgba(184,154,90,.15);color:light-dark(#8A6D32,#D9BF84);margin:0 1px;padding:0 4px;cursor:help;vertical-align:1px}
.srcs{font-size:calc(16px*var(--bfs,1))}.srcs .cited{font-weight:600}
</style>"""


def _chat_actions(res, i):
    for j, a in enumerate(res.get("actions") or []):
        label = {"check": f"Re-run annual report and earnings review for {a['ticker']}",
                 "add": f"Create reports for {a['ticker']}",
                 "open": f"Open company dashboard {a['ticker']}"}[a["type"]]
        if st.button(("✓ Confirm: " if a["type"] != "open" else "") + label, key=f"act_{i}_{j}"):
            if a["type"] == "open":
                st.session_state["company"] = a["ticker"]
                st.session_state.pop("report_id", None)
                go("research")
            else:
                _start_company_run(a["ticker"])


def _chat_message(m, i):
    from lib import chat
    if m["role"] == "user":
        with st.chat_message("user"):
            st.markdown(escape(m["content"]))
        return
    res = m["res"]
    with st.chat_message("assistant"):
        st.markdown(f"<div class='ans'>{chat.render_html(res)}</div>", unsafe_allow_html=True)
        fc = res["fc"]
        parts = [f"Fact check: {fc['matched']} of {fc['total']} numbers found in the sources" if fc["total"] else "no numbers",
                 f"{len(res['cited'])} sources cited"]
        if res.get("cost") is not None:
            parts.append(f"{res['cost']:.4f} $")
        parts.append(f"{res.get('seconds', 0)} s")
        st.caption(" · ".join(parts))
        with st.expander(f"Sources ({len(res['sources'])})"):
            rows = []
            for n, h in enumerate(res["sources"], 1):
                cls_ = "cited" if n in res["cited"] else ""
                rows.append(f"<div class='srcs'><span class='{cls_}'>[{n}] {escape(h['label'])}</span><br>"
                            f"<span class='small'>{escape(h['text'][:320])}{'…' if len(h['text']) > 320 else ''}</span></div>")
            st.markdown("<br>".join(rows), unsafe_allow_html=True)
        _chat_actions(res, i)


AUDIT_LABEL = {"supported": "✓ supported", "supported_derived": "✓ supported (calculated)", "partial": "◐ partly supported",
               "contradicted": "✗ contradicted", "not_found": "? not found", "unproven": "– verdict discarded",
               "opinion": "· opinion", "error": "! error"}


def audit_view(entry, has_key):
    """Auditor fuer einen archivierten Annual Report: Satz fuer Satz gegen die Quellen, mit woertlichem Zitat als Beleg."""
    from lib import auditor as au
    d = au.load_audit(entry, ab.AIF)
    folder = au.source_folder(entry)
    st.caption("The auditor checks every sentence of the report against the sources the agent received. For "
               "\"supported\" and \"contradicted\" it must quote the decisive words, and Python discards any verdict "
               "whose quote is not in the source word for word. A second model call by the same model; how often its "
               "verdicts are right is what your own judgement below measures.")
    if folder is not None and not d:
        try:
            est = au.estimate(entry, ab.AIF)
        except Exception as ex:
            st.error(f"Report text not readable ({ex})")
            return
        st.markdown(f"**{est['sentences']} sentences** · about USD {est['usd']:.2f} · about {est['minutes']} min")
    if folder is None:
        st.info("The sources of this run are no longer stored (a newer run of this company replaced them), so this "
                "report cannot be audited. The audit works for the latest annual report of each company."
                + (" The result of an earlier audit is shown below." if d else ""))
    elif st.button("Audit this report" if not d else "Run the audit again", key=f"aud_{entry['id']}",
                   icon=":material/fact_check:", disabled=not has_key,
                   help=None if has_key else "Enter the OpenRouter key under Settings first."):
        bar = st.progress(0.0, text="Auditing sentences …")
        try:
            d = au.audit_report(entry, ab.AIF, progress=lambda i, n: bar.progress(i / n, text=f"Auditing sentences … {i} of {n}"))
        except Exception as ex:
            st.error(f"Audit failed: {ex}")
            return
        bar.empty()
    if not d:
        return
    s = d["summary"]
    sup = s.get("supported", 0) + s.get("supported_derived", 0)
    st.markdown(f"**{sup} of {s.get('factual_claims', 0)} factual sentences supported"
                + (f" ({s['supported_share'] * 100:.0f}%)" if s.get("supported_share") is not None else "")
                + f"** · {s.get('contradicted', 0)} contradicted · {s.get('not_found', 0)} not found · "
                f"{s.get('opinion', 0)} opinions · USD {s.get('cost', 0):.2f} · run {escape(str(d.get('run', '')))} "
                f"· {escape(str(d.get('model') or ''))}", unsafe_allow_html=True)
    lst = au.label_stats(d)
    if lst["total"]:
        st.markdown(f"Your judgement so far: the auditor was right in **{lst['right']} of {lst['total']}** verdicts you "
                    "checked (" + ", ".join(f"{AUDIT_LABEL.get(k, k)} {v[0]}/{v[1]}" for k, v in lst["by_verdict"].items())
                    + ").")
    flt = st.segmented_control("Show", ["Problems first", "Contradicted", "Not found", "Supported", "All"],
                               default="Problems first", key=f"audf_{entry['id']}", label_visibility="collapsed") or "All"
    order = {"contradicted": 0, "partial": 1, "unproven": 2, "not_found": 3, "error": 4, "supported_derived": 5,
             "supported": 6, "opinion": 7}
    want = {"Contradicted": {"contradicted"}, "Not found": {"not_found", "unproven", "partial"},
            "Supported": {"supported", "supported_derived"}}.get(flt)
    labels = d.get("labels") or {}
    recs = []
    for i, r in enumerate(d["rows"]):
        if want and r["verdict"] not in want:
            continue
        ev = r.get("quote") or ""
        if r.get("calculation"):
            ev = (ev + " · " if ev else "") + "calculation: " + r["calculation"]
        recs.append({"#": i, "Verdict": AUDIT_LABEL.get(r["verdict"], r["verdict"]), "Sentence": r["claim"],
                     "Evidence (quote or reason)": ev or r.get("reason") or "", "Source file": r.get("file") or "",
                     "Section": str(r.get("section") or "").replace("_", " "),
                     "Your judgement": {"right": "right", "wrong": "wrong"}.get(labels.get(str(i)), ""),
                     "_o": order.get(r["verdict"], 9)})
    if not recs:
        st.caption("No sentences in this group.")
        return
    if flt == "Problems first":
        recs.sort(key=lambda x: (x["_o"], x["#"]))
    # Karten statt Tabelle: st.data_editor braucht pyarrow, das je nach numpy-Version nicht laedt
    PER = 15
    n_pages = (len(recs) + PER - 1) // PER
    pg = 1
    if n_pages > 1:
        pg = st.selectbox("Page", list(range(1, n_pages + 1)), key=f"audp_{entry['id']}_{flt}",
                          format_func=lambda k: f"Sentences {(k - 1) * PER + 1}-{min(k * PER, len(recs))} of {len(recs)}")
    shown = recs[(pg - 1) * PER:pg * PER]
    col = {"Contradicted": "no", "Supported": "ok", "Supported (calculated)": "ok"}
    for x in shown:
        with st.container(border=True):
            c1, c2 = st.columns([5, 1.25])
            c1.markdown(f"<span class='ui-pill {col.get(x['Verdict'], 'wait')}'>{escape(x['Verdict'])}</span>"
                        f"<span class='small'>#{x['#']} · {escape(x['Section'])} · {escape(x['Source file'])}</span><br>"
                        f"{escape(x['Sentence'])}<div class='small' style='margin-top:4px'>"
                        f"{escape(x['Evidence (quote or reason)'])}</div>", unsafe_allow_html=True)
            c2.segmented_control("Your judgement", ["right", "wrong"], default=x["Your judgement"] or None,
                                 key=f"audj_{entry['id']}_{x['#']}", help="Is the auditor's verdict right?")
    if st.button("Save my judgements", key=f"auds_{entry['id']}", icon=":material/save:"):
        new = dict(labels)
        for x in shown:
            v = st.session_state.get(f"audj_{entry['id']}_{x['#']}")
            if v in ("right", "wrong"):
                new[str(x["#"])] = v
            else:
                new.pop(str(x["#"]), None)
        au.save_labels(entry, ab.AIF, new)
        st.rerun()


def page_chat():
    """Deep Dive: links alle Reports, in der Mitte der geoeffnete Report, rechts Fragen zu diesem Report oder zu allem."""
    from lib import chat, deep_dive as dd
    ui_header("Report archive", beta=True, sub="All reports in one place. Open one and ask about it, or ask across all your "
              "research. Every number in an answer is checked against the sources: green found, red not found.")
    st.markdown(CHAT_CSS, unsafe_allow_html=True)
    lib_ = dd.library()
    s = ab.load_settings()
    has_key = bool(s["openrouter"])
    left, mid = st.columns([1.1, 3.4])
    with left:
        q_ = st.text_input("Search", key="dd_q", placeholder="Search reports", label_visibility="collapsed")
        kinds = ["All"] + [v for k, v in dd.KINDS.items() if any(i["kind"] == k for i in lib_)]
        kind = st.selectbox("Kind", kinds, key="dd_kind", label_visibility="collapsed",
                            format_func=lambda k: "All report types" if k == "All" else k) or "All"
        held = {str(x).upper() for x in current_tickers()}
        scope_ = st.segmented_control("Companies", ["All companies", "In my portfolio"], default="All companies",
                                      key="dd_held", label_visibility="collapsed") or "All companies"
        _ttl = lambda x: str(x).replace(" bis ", " to ")
        sel = [i for i in lib_ if (kind == "All" or dd.KINDS.get(i["kind"]) == kind)
               and (scope_ == "All companies" or i["group"] == "Portfolio" or str(i["group"]).upper() in held)
               and (not q_ or q_.lower() in f"{i['group']} {i['title']} {i['date']}".lower())]
        cur = st.session_state.get("dd_id")
        with st.container(height=820, border=False):
            def _dd_btn(it):
                if st.button(f"{_ttl(it['title'])} · {it['date']}", key=f"dd_{it['id']}", width="stretch",
                             type="primary" if it["id"] == cur else "secondary"):
                    st.session_state["dd_id"] = it["id"]
                    st.session_state["dd_scope"] = "This report"
                    st.rerun()
            inputs = [i for i in sel if i.get("input")]
            main = [i for i in sel if not i.get("input")]
            pf_main = [i for i in main if i["group"] == "Portfolio"]
            if pf_main or inputs:
                st.markdown("<div class='dd-g'>Portfolio</div>", unsafe_allow_html=True)
                for it in pf_main:
                    _dd_btn(it)
                if inputs:                           # News digest und Portfolio review: Vorarbeit des Briefs
                    with st.expander(f"Brief inputs ({len(inputs)})", expanded=any(i["id"] == cur for i in inputs)):
                        for it in inputs:
                            _dd_btn(it)
            last = "Portfolio"
            for it in [i for i in main if i["group"] != "Portfolio"]:
                if it["group"] != last:
                    st.markdown(f"<div class='dd-g'>{escape(it['group'])}</div>", unsafe_allow_html=True)
                    last = it["group"]
                _dd_btn(it)
            if not sel:
                st.caption("No reports match.")
    item = next((i for i in lib_ if i["id"] == st.session_state.get("dd_id")), None)
    with mid:
        if not item:
            st.info("Pick a report on the left to read it and ask about it – or ask across all your research on the right.")
        else:
            st.markdown(f"**{escape(item['group'])} · {escape(_ttl(item['title']))}** <span class='small'>· {escape(item['date'])}"
                        + (f" · fact check {escape(item['fc'])}" if item.get("fc") else "") + "</span>", unsafe_allow_html=True)
            # Faktencheck-Ansicht: Firmenreports (Archivseite) und der neueste Weekly Brief (wie auf der Startseite)
            fc_html = item.get("html")
            if not fc_html and item["kind"] == "brief" and (ab.site_dir() / "weekly_brief.html").exists() \
                    and item["id"] == next((i["id"] for i in lib_ if i["kind"] == "brief"), None):
                fc_html = "weekly_brief.html"
            opts = (["PDF"] if item.get("pdf") else []) + (["With fact check"] if fc_html else []) \
                + (["Audit (beta)"] if item["kind"] == "annual" and item.get("entry") else [])
            view = opts[0] if opts else ("Text" if item.get("md") else None)
            if len(opts) > 1:
                view = st.segmented_control("View", opts, default="PDF", key=f"dd_view_{item['id']}",
                                            label_visibility="collapsed") or "PDF"
            with st.container(height=860, border=True):
                if view == "PDF":
                    for img in pdf_pages(item["pdf"], os.path.getmtime(item["pdf"])):
                        st.image(img, width="stretch")
                elif view == "With fact check":
                    st.caption("Green = number and context found in the sources (hover to see source and passage), "
                               "yellow = number found in a different context, red = not found.")
                    if item.get("html") and not (ab.site_dir() / item["html"]).exists():
                        from lib import company_data as cd
                        cd.archive_pages()
                    embed(fc_html, 3200)
                elif view == "Audit (beta)":
                    audit_view(item["entry"], has_key)
                elif view == "Text":
                    st.markdown(Path(item["md"]).read_text(encoding="utf-8", errors="replace"))
                else:
                    st.caption("No readable file for this report.")
    _hk = f"dd_chat_{item['id']}" if item else "chat"
    right = st.expander("Ask about this report" if item else "Ask across all research",
                        expanded=bool(st.session_state.get(_hk)), icon=":material/forum:")
    with right:
        opts = ["This report", "All research"] if item else ["All research"]
        if st.session_state.get("dd_scope") not in opts:
            st.session_state["dd_scope"] = opts[0]
        scope = st.segmented_control("Scope", opts, key="dd_scope", label_visibility="collapsed") or opts[0]
        scoped = scope == "This report" and item is not None
        hkey = f"dd_chat_{item['id']}" if scoped else "chat"
        hist = st.session_state.setdefault(hkey, [])
        if not has_key:
            st.warning("No OpenRouter key – enter it under Settings.")
        q = None
        with st.container(height=560, border=False):
            for n, m in enumerate(hist):
                _chat_message(m, n)
            if not hist:
                sugg = (["Summarise the key points", "What are the main risks?", "Which figures matter most for the theses?"]
                        if scoped else chat.suggestions()[:4])
                st.caption("For example:")
                for j, sg in enumerate(sugg):
                    if st.button(sg, key=f"dd_sug_{hkey}_{j}", width="stretch"):
                        q = sg
        q = st.chat_input("Ask about this report" if scoped else "Ask across all research", key="dd_in") or q
        if q and has_key:
            past = [{"q": hist[k]["content"], "a": hist[k + 1]["res"]["answer"]} for k in range(len(hist) - 1)
                    if hist[k]["role"] == "user" and hist[k + 1]["role"] == "assistant"]
            hist.append({"role": "user", "content": q})
            with st.spinner("Reading the report and writing the answer …" if scoped else "Searching your research …"):
                try:
                    res = (dd.ask(item, q, history=past[-2:], model=(s["models"] or [None])[0]) if scoped else
                           chat.answer(q, history=past[-2:], model=(s["models"] or [None])[0]))
                    hist.append({"role": "assistant", "res": res})
                except Exception as ex:
                    hist.pop()
                    st.error(f"No answer: {ex}")
                    return
            st.rerun()
        if hist and st.button("Clear conversation", key=f"dd_clear_{hkey}"):
            st.session_state[hkey] = []
            st.rerun()

def _insight_rows(items):
    """Eine Zeile je Beitrag wie bei Interesting reads: Symbol, Titel (Link), darunter Quelle und Datum."""
    rows = []
    for x in items:
        d = (x.get("date") or "")[:10]          # nur das Datum des Beitrags, nicht das des Abrufs
        month = x.get("date_prec") == "month" or (not x.get("date_prec") and d.endswith("-01") and "/20" in x.get("url", ""))
        dd = (f"{d[5:7]}/{d[2:4]}" if month else f"{d[8:10]}.{d[5:7]}.{d[2:4]}") if len(d) == 10 else ""
        url = x.get("url", "")
        safe = url if url.startswith(("http://", "https://")) else "#"
        ico = "📄" if x.get("cat") != "media" else ("▶️" if "youtu" in url else "🎧")
        meta = " · ".join(v for v in (x.get("source"), dd) if v)
        rows.append(f"<div class='ins-r'><span class='ins-i'>{ico}</span><div class='ins-b'>"
                    f"<a href='{escape(safe)}' target='_blank' rel='noopener'>{escape(x.get('title', ''))}</a>"
                    f"<div class='small'>{escape(meta)}" + (" <span class='ins-new'>new</span>" if x.get("new") else "")
                    + "</div></div></div>")
    return "".join(rows) or "<div class='small'>No posts yet – sources are read on the first fetch.</div>"


INS_CSS = """<style>.ins-r{display:flex;gap:10px;padding:8px 0;border-top:1px solid rgba(128,128,128,.18)}
.ins-r:first-of-type{border-top:0}.ins-i{font-size:calc(17px*var(--bfs,1));line-height:1.4;flex:none}.ins-b{min-width:0}
.ins-r a{text-decoration:none;font-weight:600;line-height:1.35;overflow-wrap:anywhere}.ins-r a:hover{text-decoration:underline}
.ins-new{font-size:calc(13px*var(--bfs,1));font-weight:700;color:light-dark(#7A5F2C,#D9BF84);background:rgba(184,154,90,.13);
border-radius:6px;padding:0 6px;margin-left:4px}</style>"""
NEWS_BOX_H = 660                                  # gleiche Hoehe fuer die drei Kaesten oben auf der News-Seite


def reads_section():
    """Interesting Reads: von der KI ausgewaehlte Beitraege, Podcasts und Videos zu Interessen, Depot und Watchlist."""
    from lib import reads as rd
    d = rd.latest()
    with st.container(border=True, height=NEWS_BOX_H):
        c1, c2 = st.columns([5, 1])
        when = f" · picked on {d['created'][:10]}" if d.get("created") else ""
        c1.markdown(f"**Interesting reads** <span class='ii' data-tip='Discovery list: once a week (or on request) the app searches Google News for interviews, podcasts, investor letters and deep dives on your holdings, watchlist, portfolio themes and interests. Sources you already follow under Bank research, podcasts and videos are left out. The model picks 5–7, at most one per publisher, and says why in one sentence. It can only pick real candidates. Under 1 cent per list.'>i</span> {BETA_BADGE}<br><span class='small'>picked by AI for your "
                    f"interests, portfolio and watchlist{when}</span>", unsafe_allow_html=True)
        if c2.button("", icon=":material/autorenew:", key="reads_go",
                     help="Searches for new candidates outside your own sources; one model call, under 1 cent"):
            with st.spinner("Collecting candidates and picking (about 20–40 seconds) …"):
                try:
                    d = rd.run()
                except Exception as ex:
                    st.error(f"Picking not possible: {ex}")
        if not d.get("picks"):
            st.markdown("<div class='small'>No picks yet. They are created automatically with the next run (once a "
                        "week) or right away with the button.</div>", unsafe_allow_html=True)
        ico = {"read": "📄", "listen": "🎧", "watch": "▶️"}
        rows = []
        for x in d.get("picks") or []:
            url = x.get("url", "")
            safe = url if url.startswith(("http://", "https://")) else "#"
            dd = x.get("date") or ""
            meta = " · ".join(v for v in (x.get("source"), f"{dd[8:10]}.{dd[5:7]}." if len(dd) >= 10 else "", x.get("topic")) if v)
            rows.append(f"<div class='rd-r'><span class='rd-i'>{ico.get(x.get('type'), '📄')}</span><div>"
                        f"<a href='{escape(safe)}' target='_blank' rel='noopener'>{escape(x.get('title', ''))}</a>"
                        f"<div class='small'>{escape(meta)}</div><div class='rd-w'>{escape(x.get('why', ''))}</div></div></div>")
        if rows:
            st.markdown(RD_CSS + "".join(rows), unsafe_allow_html=True)
        if not ab.load_ui().get("interests"):
            st.caption("Tip: enter your interests under Settings to make the picks more targeted.")


RD_CSS = """<style>.rd-r{display:flex;gap:10px;padding:8px 0;border-top:1px solid rgba(128,128,128,.18)}
.rd-r:first-of-type{border-top:0}.rd-i{font-size:calc(17px*var(--bfs,1));line-height:1.4}.rd-r a{text-decoration:none;font-weight:600}
.rd-r a:hover{text-decoration:underline}.rd-w{font-size:calc(15.5px*var(--bfs,1));margin-top:2px;font-style:italic;opacity:.85}</style>"""


def insights_section(compact=False, cols=None):
    """Insights-Watchlist in zwei Boxen: Research der Banken (neuester Beitrag je Quelle) und Podcasts/Videos
    (neueste Folgen der abonnierten Kanaele)."""
    from lib import insights as ins
    try:
        if compact:
            ins.refresh(max_age_h=6)
        else:
            with st.spinner("Checking insight sources …"):
                ins.refresh(max_age_h=6)
    except Exception:
        pass
    p = ins.payload(limit=200)
    st.markdown(INS_CSS, unsafe_allow_html=True)
    res = [x for x in p.get("latest") or [] if x.get("cat") == "research"]
    media = [x for x in p["items"] if x.get("cat") == "media"]
    media.sort(key=lambda x: x.get("date") or "", reverse=True)
    newc = lambda L: sum(1 for x in L if x.get("new"))
    head = lambda title, L: f"**{title}**" + (f" <span class='ins-new'>{newc(L)} new</span>" if newc(L) else "")
    if compact:                                   # Overview: nur Podcasts und Videos (Bank-Research steht auf der News-Seite)
        if media:
            with st.container(border=True):
                st.markdown(head("Podcasts and videos", media[:4]) + _insight_rows(media[:4]), unsafe_allow_html=True)
                if st.button("All insights", key="ins_all", type="tertiary", icon=":material/arrow_forward:"):
                    go("news")
        return
    all_res = [x for x in p["items"] if x.get("cat") == "research"]
    from contextlib import nullcontext
    col_r, col_m = cols if cols else (nullcontext(), nullcontext())
    with col_r, st.container(border=True, height=NEWS_BOX_H):
        c1, c2 = st.columns([4, 1])
        c1.markdown(head("Bank research", res) + "<span class='ii' data-tip='Research pages of the banks you follow (and blogs): the app reads each page every few hours and shows the newest post per source with its publication date, looked up on the article page or in the PDF.'>i</span><br><span class='small'>newest post per source</span>",
                    unsafe_allow_html=True)
        if c2.button("", key="ins_refresh", icon=":material/refresh:", help="Check all sources now"):
            with st.spinner("Fetching all sources …"):
                ins.refresh(force=True)
            st.rerun()
        st.markdown(_insight_rows(res), unsafe_allow_html=True)
        with st.expander(f"All posts ({len(all_res)})"):
            st.markdown(_insight_rows(all_res), unsafe_allow_html=True)
    with col_m, st.container(border=True, height=NEWS_BOX_H):
        st.markdown(head("Podcasts and videos", media[:8]) + "<span class='ii' data-tip='New episodes and videos of the YouTube channels and podcast feeds you follow, newest first (official RSS feeds).'>i</span><br><span class='small'>new episodes of your channels</span>",
                    unsafe_allow_html=True)
        st.markdown(_insight_rows(media[:8]) if media else "<div class='small'>No channels yet – add a YouTube channel or podcast feed under "
                    "“Manage sources” below.</div>", unsafe_allow_html=True)
        if len(media) > 8:
            with st.expander(f"Older episodes ({len(media) - 8})"):
                st.markdown(_insight_rows(media[8:]), unsafe_allow_html=True)
    with st.expander(f"Manage sources ({len(p['sources'])})"):
        with st.form("ins_add", clear_on_submit=True, border=False):
            url = st.text_input("Address", placeholder="Research page, blog, youtube.com/@channel or podcast feed",
                                label_visibility="collapsed")
            f1, f2, f3 = st.columns([1.4, 1.2, 1])
            name = f1.text_input("Name", placeholder="Name (optional)", label_visibility="collapsed")
            catl = f2.selectbox("Type", ["Detect automatically", "Research", "Podcast or video"], label_visibility="collapsed")
            if f3.form_submit_button("Add", icon=":material/add:", use_container_width=True) and url:
                try:
                    sid = ins.add_source(url, name, cat={"Research": "research", "Podcast or video": "media"}.get(catl))
                    with st.spinner("Reading the new source …"):
                        ins.refresh(force=True, only=[sid])
                    st.rerun()
                except Exception as ex:
                    st.error(str(ex))
        kind_de = {"youtube": "YouTube-Feed", "rss": "RSS/Atom-Feed", "page": "Page"}
        for s_ in p["sources"]:
            a1, a2, a3 = st.columns([5, 1.6, 0.7])
            state = ("not fetched yet" if s_["ok"] is None else
                     f"Error: {s_['error']}" if s_["ok"] is False else
                     f"{s_['n']} posts found" + (f" · {s_['note']}" if s_.get("note") else ""))
            a1.markdown(f"**{escape(s_['name'])}** <span class='small'>· {escape(kind_de.get(s_['kind'], 'unknown'))} · "
                        f"{escape(state)}{' · checked ' + escape(s_['checked']) if s_['checked'] else ''}</span><br>"
                        f"<span class='small'>{escape(s_['url'])}</span>", unsafe_allow_html=True)
            opts = ["research", "media"]
            cur = a2.selectbox("Type", opts, index=opts.index(s_["cat"]), key=f"ins_cat_{s_['id']}",
                               format_func=lambda c: {"research": "Research", "media": "Podcast/Video"}[c],
                               label_visibility="collapsed")
            if cur != s_["cat"]:
                ins.set_category(s_["id"], cur)
                st.rerun()
            if a3.button("", key=f"ins_rm_{s_['id']}", icon=":material/delete:", help="Remove source"):
                ins.remove_source(s_["id"])
                st.rerun()
    ins.mark_seen()


def page_news():
    from lib import home_data as hd
    from lib import watchlist as wl
    from news_view import render_news
    tickers = current_tickers()
    tickers += [t for t in wl.tickers() if t not in tickers]
    if not tickers:
        ui_header("News")
        st.info("No portfolio loaded yet – first start a run under Setup and automation.")
        return
    try:
        payload = hd.news_payload(tickers)
    except Exception as ex:  # Fehler sichtbar machen statt leerer Seite
        ui_header("News")
        st.error(f"News data could not be loaded: {ex}")
        st.exception(ex)
        return
    rt = render_news({**payload, "part": "top"}, key="news_top")
    r1, r2, r3 = st.columns(3)                       # Lesestoff oben, Signale und Schlagzeilen darunter
    with r1:
        reads_section()
    insights_section(cols=(r2, r3))
    left, right = st.columns([1.9, 1])
    with left:
        rm = render_news({**payload, "part": "main"}, key="news_main")
    with right:
        rs = render_news({**payload, "part": "side"}, key="news_side")
    for res in (rt, rm, rs):
        if res.open:
            st.session_state["company"] = res.open["t"]
            st.session_state.pop("report_id", None)
            go("research")
    if rt.digest:
        st.session_state["show_digest"] = True
    if st.session_state.get("show_digest"):
        st.divider()
        c1, c3, c2 = st.columns([5, 1.3, 1])
        c1.subheader("News Digest")
        import glob as _g
        nd = sorted(_g.glob(str(AIF / "reports" / "news_*" / "*_news_digest.pdf")), key=os.path.getmtime)
        if nd:
            c3.download_button("PDF", Path(nd[-1]).read_bytes, file_name=Path(nd[-1]).name, mime="application/pdf",
                               key="nd_pdf", icon=":material/download:")
        if c2.button("Close", key="close_digest"):
            st.session_state.pop("show_digest", None)
            st.rerun()
        st.caption("Green = number found in the collected news data (hover to see source and passage), red = not found.")
        embed("news_digest.html", 2600)


# =============================================================== Funds (13F und Investor Letters)
def _fd_yours(x):
    return "portfolio" if x.get("mine") else ("watchlist" if x.get("watch") else "")


def _fd_change(r):
    if r["status"] in ("new", "sold"):
        return "new" if r["status"] == "new" else "sold out"
    if r.get("note"):
        return "split"
    if r.get("chg") is None:
        return "–"
    return "unchanged" if r["status"] == "unchanged" else f"{r['chg'] * 100:+.0f}%"


def _fd_pick(rows, key):
    """Auswahlfeld zu Tabellenzeilen; Rueckgabe: ausgewaehlte Zeile oder None."""
    opts = {}
    for r in rows:
        t = r.get("Ticker")
        if t and t != "–":
            opts.setdefault(f"{t} · {r.get('Company') or ''}".strip(" ·"), r)
    if not opts:
        return None
    pick = st.selectbox("Stock", list(opts), index=None, key=key, placeholder="Select a stock to open it or add it to your watchlist",
                        label_visibility="collapsed")
    return opts.get(pick) if pick else None


def _fd_table(rows, cols, key, height=None, select=True):
    """Tabelle als HTML (ohne pyarrow); darunter ein Auswahlfeld. Rueckgabe: ausgewaehlte Zeile (dict) oder None."""
    num = [c for c in cols if c.startswith("Weight") or c.endswith("weight") or c in ("Value ($m)", "Funds")]

    def cell(c, v):
        if v is None or v == "":
            return ""
        if c == "Value ($m)":
            return f"{v:,.0f}"
        if c in num and c != "Funds":
            return f"{v:.1f}%"
        if c == "Yours":
            return f"<span class='fd-y'>{escape(str(v))}</span>"
        if c == "Ticker":
            return f"<b>{escape(str(v))}</b>"
        return escape(str(v))
    head = "".join(f"<th class='{'r' if c in num else ''}'>{escape(c)}</th>" for c in cols)
    body = "".join("<tr>" + "".join(f"<td class='{'r' if c in num else ''}'>{cell(c, r.get(c))}</td>" for c in cols) + "</tr>"
                   for r in rows)
    box = f"max-height:{height}px;overflow:auto" if height and len(rows) > 10 else ""
    st.markdown(FD_CSS + f"<div class='fd-w' style='{box}'><table class='fd-t'><thead><tr>{head}</tr></thead><tbody>{body}"
                "</tbody></table></div>", unsafe_allow_html=True)
    return _fd_pick(rows, key) if select else None


FD_CSS = """<style>
.fd-w{border:1px solid rgba(128,128,128,.22);border-radius:10px;margin:4px 0 8px}
.fd-t{width:100%;border-collapse:collapse;font-size:calc(15.5px*var(--bfs,1))}
.fd-t th{text-align:left;font-weight:600;color:rgba(128,128,128,1);padding:7px 10px;border-bottom:1px solid rgba(128,128,128,.3);
 white-space:nowrap}
.fd-t td{padding:6px 10px;border-bottom:1px solid rgba(128,128,128,.14);vertical-align:top}
.fd-t tr:last-child td{border-bottom:0}.fd-t tbody tr:hover{background:rgba(128,128,128,.07)}
.fd-t .r{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.fd-y{font-size:calc(13px*var(--bfs,1));font-weight:600;color:light-dark(#7A5F2C,#D9BF84);background:rgba(184,154,90,.14);
 border-radius:6px;padding:1px 7px;white-space:nowrap}
</style>"""


def _fd_actions(row, key):
    """Aktionen zur ausgewaehlten Zeile: Firmenseite oeffnen (wenn im Depot) oder auf die Watchlist setzen."""
    t = (row or {}).get("Ticker")
    if not row or not t or t == "–":
        return
    from lib import watchlist as wl
    c1, c2, c3 = st.columns([2.2, 1.4, 1.6])
    c1.markdown(f"**{escape(t)}** <span class='small'>· {escape(str(row.get('Company') or ''))}</span>", unsafe_allow_html=True)
    base = {x.upper().split(".")[0]: x for x in current_tickers()}
    if t.upper() in base:
        if c2.button("Open company", key=f"{key}_open", icon=":material/domain:"):
            st.session_state["company"] = base[t.upper()]
            st.session_state.pop("report_id", None)
            go("research")
    if c3.button("Add to watchlist", key=f"{key}_wl", icon=":material/visibility:"):
        ok, msg = wl.add(t, "from the Funds page")
        (st.success if ok else st.info)(msg)


def page_funds():
    from lib import funds as fd
    from lib import watchlist as wl
    ui_header("Funds", "The funds you follow: holdings and quarterly changes from their 13F filings, and their investor "
              "letters – summarised and matched to your portfolio.", beta=True)
    my, watch = current_tickers(), wl.tickers()
    pend = fd.pending()
    c1, c2, c3 = st.columns([3.6, 1.3, 1.9])
    c1.caption("13F filings: quarterly, filed up to 45 days after the quarter ends, US-listed long positions only (no "
               "shorts, no European listings, options not counted). Source: SEC EDGAR. Letters: the funds’ own websites.")
    if c2.button("Update funds", key="fd_upd", icon=":material/sync:",
                 help="Loads new 13F filings from SEC EDGAR and looks for new letters. No AI costs; about a minute."):
        with st.status("Loading 13F filings and letters …", expanded=True) as box:
            try:
                fd.refresh_all(force=True, log=box.write)
                box.update(label="Funds updated", state="complete")
            except Exception as ex:
                box.update(label=f"Update failed: {ex}", state="error")
        st.rerun()
    if c3.button(f"Summarise {len(pend)} new letter{'' if len(pend) == 1 else 's'}", key="fd_sum", disabled=not pend,
                 icon=":material/auto_awesome:", help="One model call per letter, about 1–3 cents each"):
        if not ab.load_settings()["openrouter"]:
            st.warning("No OpenRouter key – enter it under Settings first.")
        else:
            with st.status("Summarising letters …", expanded=True) as box:
                for x in pend[:8]:
                    try:
                        r = fd.summarise(x["id"])
                        box.write(f"{x['fund_name']}: {x['title']} – {len(r['positions'])} companies")
                    except Exception as ex:
                        box.write(f"{x['fund_name']}: {x['title']} – not summarised ({str(ex)[:140]})")
                box.update(label="Letters summarised", state="complete")
            st.rerun()
    ov = fd.overview(my, watch)
    have = [f for f in ov["funds"] if f["snap"] and f["snap"].get("period")]
    tab = tile_tabs("fd_tabs", FD_TABS, FD_TAB_LABEL, FD_TAB_SUB, key="fd_tab", default="Ideas") or "Ideas"
    if tab == "Ideas":
        _fd_ideas(fd, ov, have, my)
    elif tab == "Holdings":
        _fd_holdings(fd, ov, have)
    elif tab == "Letters":
        _fd_letters(fd, ov, my, watch)
    else:
        _fd_manage(fd, ov)


def _fd_trades(fd, moves, key, big=True, select=True):
    """Bewegungen eines Fonds, gruppiert: neu, aufgestockt, reduziert, verkauft."""
    mv = [m for m in moves if not big or max(m["w"], m["w_prev"]) >= 0.01]
    if not mv:
        st.caption("No changes of 10% or more in the share count." if not moves else
                   "Only small positions changed (below 1% of the fund).")
        return [] if not select else None
    rows = [{"Move": fd.STATUS_LABEL[m["status"]], "Ticker": m["t"] or "–", "Company": m["name"].title(),
             "Shares": _fd_change(m), "Weight now": m["w"] * 100, "Weight before": m["w_prev"] * 100,
             "Yours": _fd_yours(m)} for m in mv]
    got = _fd_table(rows, ["Move", "Ticker", "Company", "Shares", "Weight now", "Weight before", "Yours"], key, select=select)
    return got if select else rows


def _fd_ideas(fd, ov, have, my):
    if not have:
        st.info("No 13F data yet. Press “Update funds”: the app loads the filings of your funds from "
                "SEC EDGAR (free, about a minute).")
        return
    cur = [f for f in have if not f["snap"].get("stale")]
    newp = [m for m in ov["moves"] if m["status"] == "new"]
    ui_kpis([("Funds with current 13F", str(len(cur)), f"quarter {ov['period']}"),
             ("New positions", str(len(newp)), "bought last quarter"),
             ("Sold out", str(sum(1 for m in ov["moves"] if m["status"] == "sold")), "positions closed"),
             ("Your holdings", f"{len(ov['overlap'])} of {len(my)}", "also held by these funds")])
    stale = [f for f in have if f["snap"].get("stale")]
    if stale:
        st.caption("Not included because their latest 13F is older: " + ", ".join(
            f"{f['name']} ({f['snap']['period']})" for f in stale) + ". The manager may file under another name – see Manage.")
    with st.container(border=True):
        st.markdown("**Trades last quarter, by fund** <span class='small'>· new positions, exits and changes of 10% or more "
                    "in the share count</span>", unsafe_allow_html=True)
        a, b = st.columns([2.2, 3])
        names = [f["name"] for f in cur if any(m["fund_id"] == f["id"] for m in ov["moves"])]
        pick = a.selectbox("Fund", ["All funds"] + names, key="fd_mv_f", label_visibility="collapsed")
        big = b.checkbox("Only positions of at least 1% of the fund", value=True, key="fd_big")
        allrows = []
        for n in (names if pick == "All funds" else [pick]):
            mv = [m for m in ov["moves"] if m["fund"] == n]
            f = next(x for x in cur if x["name"] == n)
            cnt = {k: sum(1 for m in mv if m["status"] == k) for k in ("new", "added", "reduced", "sold")}
            st.markdown(f"**{escape(n)}** <span class='small'>· {escape(f['manager'])} · {cnt['new']} new · {cnt['added']} added · "
                        f"{cnt['reduced']} reduced · {cnt['sold']} sold</span>", unsafe_allow_html=True)
            allrows += _fd_trades(fd, mv, f"fd_t_mv_{f['id']}", big, select=False)
        _fd_actions(_fd_pick(allrows, "fd_p_mv"), "fd_a_mv")
    with st.container(border=True):
        st.markdown("**Your stocks: which funds own them** <span class='small'>· a check on what you already hold</span>",
                    unsafe_allow_html=True)
        if ov["overlap"]:
            rows = [{"Ticker": x["t"], "Company": x["name"].title(), "Funds": x["n"],
                     "Who": " · ".join(f"{y['fund']} {y['w'] * 100:.1f}%" + (f" ({_fd_change(y)})" if y["status"] != "unchanged" else "")
                                       for y in sorted(x["funds"], key=lambda y: -y["w"]))} for x in ov["overlap"]]
            _fd_actions(_fd_table(rows, ["Ticker", "Company", "Funds", "Who"], "fd_t_ov"), "fd_a_ov")
        else:
            st.caption("None of your holdings appears in the latest 13F filings of these funds.")
    with st.container(border=True):
        a, b = st.columns([3.4, 2])
        a.markdown("**Fund favourites you do not own** <span class='small'>· new ideas: stocks that several of your funds "
                   "hold</span>", unsafe_allow_html=True)
        incl = b.checkbox("Also show stocks I own", value=False, key="fd_own")
        pool = [x for x in ov["shared"] if incl or not x["mine"]]
        multi = [x for x in pool if x["n"] >= 2]
        src = multi or pool[:25]
        if not multi:
            st.caption("No such stock is held by two or more funds; showing the largest single positions.")
        rows = [{"Ticker": x["t"] or "–", "Company": x["name"].title(), "Funds": x["n"],
                 "Who": ", ".join(y["fund"] for y in sorted(x["funds"], key=lambda y: -y["w"])),
                 "Average weight": x["avg_w"] * 100, "Highest weight": x["max_w"] * 100, "Yours": _fd_yours(x)} for x in src[:60]]
        if rows:
            _fd_actions(_fd_table(rows, ["Ticker", "Company", "Funds", "Who", "Average weight", "Highest weight", "Yours"],
                                  "fd_t_sh", height=420), "fd_a_sh")
    st.caption("Pick a stock under a table to open the company or put it on your watchlist. 13F data shows positions at the "
               "end of the quarter, not today’s portfolio.")


def _fd_holdings(fd, ov, have):
    with13 = [f for f in ov["funds"] if f["cik"]]
    if not with13:
        st.info("No fund with a 13F filing on the list.")
        return
    names = [f["name"] for f in with13]
    pick = st.selectbox("Fund", names, key="fd_fund", label_visibility="collapsed")
    f = with13[names.index(pick)] if pick in names else with13[0]
    s = f["snap"]
    if not s:
        st.info("No data yet – press “Update funds”.")
        return
    if s.get("error"):
        st.warning(f"Last update failed: {s['error']}")
    if not s.get("period"):
        return
    ui_kpis([("Positions", str(s["n"]), f"{s['n_options']} option line{'' if s['n_options'] == 1 else 's'} not counted" if s.get("n_options") else "stocks only"),
             ("Top 5", f"{s['top5'] * 100:.0f}%", f"top 10: {s['top10'] * 100:.0f}%"),
             ("Reported value", f"${s['total_usd'] / 1e9:,.1f}bn", "US-listed long positions"),
             ("Quarter", s["period"], f"filed {s['filed']}")])
    st.markdown(f"<span class='small'>{escape(f['manager'])} · SEC name: {escape(s.get('sec_name') or '–')} · compared "
                f"with {escape(s.get('prev_period') or 'no earlier quarter')} · <a href='{escape(s['url'])}' target='_blank' "
                f"rel='noopener'>filing on SEC EDGAR</a></span>", unsafe_allow_html=True)
    if s.get("stale"):
        st.warning(f"The latest 13F of this filer is for {s['period']}, older than the other funds. The manager may have "
                   "stopped filing or files under another name; search for the current filer under Manage.")
    my = {x.upper().split(".")[0] for x in current_tickers()}
    mine_ = lambda t_: bool(t_) and t_.replace("-", "") in my
    with st.container(border=True):
        st.markdown(f"**Trades in the quarter to {escape(s['period'])}** <span class='small'>· compared with "
                    f"{escape(s.get('prev_period') or 'no earlier quarter')}; new positions, exits and changes of 10% or more</span>",
                    unsafe_allow_html=True)
        tr = [{**r, "mine": mine_(r["t"]), "watch": False} for r in s["rows"]
              if r["status"] in ("new", "sold") or (r["chg"] is not None and abs(r["chg"]) >= 0.10)]
        rank = {"new": 0, "added": 1, "reduced": 2, "sold": 3}
        tr.sort(key=lambda m: (rank.get(m["status"], 9), -max(m["w"], m["w_prev"])))
        big = st.checkbox("Only positions of at least 1% of the fund", value=False, key="fd_hbig")
        _fd_actions(_fd_trades(fd, tr, f"fd_t_ht_{f['id']}", big), "fd_a_ht")
    st.markdown("**All positions**")
    rows = [{"Ticker": r["t"] or "–", "Company": r["name"].title(), "Weight": r["w"] * 100,
             "Value ($m)": r["value"] * s["scale"] / 1e6, "Shares vs. last quarter": _fd_change(r),
             "Weight before": r["w_prev"] * 100, "Yours": "portfolio" if r["t"] and r["t"].replace("-", "") in my else ""}
            for r in s["rows"]]
    _fd_actions(_fd_table(rows, ["Ticker", "Company", "Weight", "Value ($m)", "Shares vs. last quarter", "Weight before",
                                 "Yours"], f"fd_t_h_{f['id']}", height=560), "fd_a_h")
    last = next((x for x in ov["letters"] if x["fund"] == f["id"] and x.get("summary")), None)
    if last:
        with st.container(border=True):
            st.markdown(f"**Latest letter** <span class='small'>· {escape(last['title'])} · {escape(last['date'])}</span>",
                        unsafe_allow_html=True)
            st.markdown("\n".join(f"- {s_}" for s_ in last["summary"]))


def _fd_age(d):
    try:
        m = (date.today() - date.fromisoformat(d[:10])).days // 30
    except Exception:
        return ""
    return "this month" if m <= 0 else f"{m} month{'' if m == 1 else 's'} ago" if m < 24 else f"{m // 12} years ago"


def _fd_letter(fd, x, mine, wl_):
    with st.container(border=True):
        a, b, c = st.columns([6, 1.3, 0.6])
        link = (f" · <a href='{escape(x['url'])}' target='_blank' rel='noopener'>source</a>" if x.get("url") else " · uploaded file")
        a.markdown(f"**{escape(x['fund_name'])}** · {escape(x['title'])}<br><span class='small'>{escape(x.get('period') or '')}"
                   f"{' · ' if x.get('period') else ''}"
                   + (f"added {escape(x['date'])}, publication date not found" if x.get("dated") is False
                      else f"{escape(x['date'])} ({_fd_age(x['date'])})") +
                   f"{' · ' + str(x['pages']) + (' page' if x['pages'] == 1 else ' pages') if x.get('pages') else ''}"
                   f"{link}</span>", unsafe_allow_html=True)
        if not x.get("summary"):
            if b.button("Summarise", key=f"fd_s_{x['id']}", icon=":material/auto_awesome:", help="One model call, about 1–3 cents"):
                try:
                    with st.spinner("Summarising (about 20 seconds) …"):
                        fd.summarise(x["id"])
                    st.rerun()
                except Exception as ex:
                    st.error(f"Not summarised: {ex}")
        if c.button("", key=f"fd_d_{x['id']}", icon=":material/delete:", help="Remove this letter from the list"):
            fd.remove_letter(x["id"])
            st.rerun()
        if not x.get("summary"):
            st.caption("Not summarised yet.")
            return
        st.markdown("\n".join(f"- {s_}" for s_ in x["summary"]))
        if x.get("themes"):
            st.markdown(" ".join(f"<span class='ui-pill'>{escape(t_)}</span>" for t_ in x["themes"]), unsafe_allow_html=True)
        if x.get("positions"):
            rows = [{"Company": p["company"], "Ticker": p.get("ticker") or "–", "Action": p["action"], "Manager’s view": p["view"],
                     "Yours": "portfolio" if (p.get("ticker") or "").replace("-", "") in mine else
                     ("watchlist" if (p.get("ticker") or "").replace("-", "") in wl_ else "")} for p in x["positions"]]
            _fd_actions(_fd_table(rows, ["Company", "Ticker", "Action", "Manager’s view", "Yours"], f"fd_t_l_{x['id']}"),
                        f"fd_a_l_{x['id']}")
        notes = []
        if x.get("dropped"):
            notes.append(f"{x['dropped']} named compan{'y was' if x['dropped'] == 1 else 'ies were'} dropped because "
                         f"the name does not appear in the letter")
        if x.get("truncated"):
            notes.append("long document: only the first part was read")
        notes.append("ask questions about this letter in the Report archive")
        st.caption(" · ".join(notes))


def _fd_letters(fd, ov, my, watch):
    L = ov["letters"]
    mine = {x.upper().split(".")[0] for x in my}
    wl_ = {x.upper().split(".")[0] for x in watch}
    if not L:
        st.info("No letters yet. Press “Update funds”: the app looks on each fund’s own letters page. "
                "You can also add a letter by link or file under Manage.")
        return
    names = ["All funds"] + sorted({x["fund_name"] for x in L})
    pick = st.selectbox("Fund", names, key="fd_lf", label_visibility="collapsed")
    st.caption("Newest first. Only letters from the funds’ own websites or added by you, no news reports. Summaries are "
               "written by the model in its own words; companies it names are kept only if they appear in the letter "
               "text. A letter is the manager’s opinion, not a verified fact.")
    sel = [x for x in L if pick == "All funds" or x["fund_name"] == pick]
    cut = date.fromordinal(date.today().toordinal() - 365).isoformat()
    new, old = [x for x in sel if x["date"] >= cut], [x for x in sel if x["date"] < cut]
    for x in new[:30]:
        _fd_letter(fd, x, mine, wl_)
    if not new:
        st.caption("No letter from the last 12 months.")
    if old:
        with st.expander(f"Older than 12 months ({len(old)})"):
            for x in old[:30]:
                _fd_letter(fd, x, mine, wl_)


def _fd_manage(fd, ov):
    st.markdown("**Funds on your list**")
    for f in ov["funds"]:
        s = f["snap"]
        a, b, c = st.columns([3.2, 4, 0.6])
        status = ("no 13F (not a US filer): letters only" if not f["cik"] else
                  f"13F failed: {s['error']}" if s and s.get("error") and not s.get("period") else
                  f"13F {s['period']}, {s['n']} positions" + (" – OLD, check the filer" if s.get("stale") else "")
                  if s and s.get("period") else "13F not loaded yet")
        lst = f"<br><span class='small'>Letters: {escape(str(f['letter_status'])[:340])}</span>" if f.get("letter_status") else ""
        a.markdown(f"**{escape(f['name'])}** <span class='small'>· {escape(f['manager'])}</span><br><span class='small'>"
                   f"{'CIK ' + str(f['cik']) + ' · ' if f['cik'] else ''}{escape(status)} · {f['n_letters']} letter"
                   f"{'' if f['n_letters'] == 1 else 's'}</span>{lst}", unsafe_allow_html=True)
        url = b.text_input("Letters page", value=f.get("letters_url") or "", key=f"fd_u_{f['id']}",
                           placeholder="Page that lists the fund’s letters (optional)", label_visibility="collapsed")
        if (url or "").strip() != (f.get("letters_url") or ""):
            fd.edit_fund(f["id"], letters_url=(url or "").strip())
            st.rerun()
        if c.button("", key=f"fd_r_{f['id']}", icon=":material/delete:", help="Remove this fund from your list"):
            fd.remove_fund(f["id"])
            st.rerun()
    if st.button("Restore the default list", key="fd_restore", type="tertiary"):
        fd.restore_defaults()
        st.rerun()
    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.markdown("**Add a fund** <span class='small'>· by name (searches SEC EDGAR for 13F filers) or by CIK</span>",
                    unsafe_allow_html=True)
        with st.form("fd_add", clear_on_submit=False, border=False):
            name = st.text_input("Name", placeholder="e.g. Akre Capital", label_visibility="collapsed")
            cik = st.text_input("CIK", placeholder="CIK number (optional)", label_visibility="collapsed")
            lurl = st.text_input("Letters page", placeholder="Letters page (optional)", label_visibility="collapsed")
            if st.form_submit_button("Add fund", icon=":material/add:") and name.strip():
                try:
                    if cik.strip().isdigit():
                        fd.add_fund(name, int(cik), lurl)
                        st.session_state.pop("fd_matches", None)
                        st.rerun()
                    hits = fd.find_cik(name)
                    if len(hits) == 1:
                        fd.add_fund(name, hits[0][0], lurl)
                        st.rerun()
                    elif hits:
                        st.session_state["fd_matches"] = {"name": name, "url": lurl, "hits": hits}
                    else:
                        fd.add_fund(name, None, lurl)
                        st.info("No 13F filer with this name on SEC EDGAR – added for letters only.")
                except Exception as ex:
                    st.error(str(ex))
        m = st.session_state.get("fd_matches")
        if m:
            opt = [f"{n} (CIK {c})" for c, n in m["hits"]]
            ch = st.selectbox("Several filers match – choose one", opt, key="fd_match_pick")
            if st.button("Add selected", key="fd_match_go"):
                try:
                    fd.add_fund(m["name"], m["hits"][opt.index(ch)][0], m["url"])
                    st.session_state.pop("fd_matches", None)
                    st.rerun()
                except Exception as ex:
                    st.error(str(ex))
    with c2, st.container(border=True):
        st.markdown("**Add a letter** <span class='small'>· by link (PDF or web page) or as a file</span>",
                    unsafe_allow_html=True)
        names = [f["name"] for f in ov["funds"]]
        with st.form("fd_let", clear_on_submit=True, border=False):
            fn = st.selectbox("Fund", names, label_visibility="collapsed") if names else None
            title = st.text_input("Title", placeholder="Title, e.g. Letter Q3 2026", label_visibility="collapsed")
            lurl = st.text_input("Link", placeholder="Link to the letter (PDF or page)", label_visibility="collapsed")
            up = st.file_uploader("File", type=["pdf"], label_visibility="collapsed")
            if st.form_submit_button("Add letter", icon=":material/add:") and fn and (lurl.strip() or up):
                f = fd.get(ov["funds"][names.index(fn)]["id"])
                try:
                    if up is not None:
                        fd.store_letter(f, title or up.name, data=up.getvalue(), ctype="application/pdf", filename=up.name)
                    else:
                        fd.store_letter(f, title or lurl.rsplit("/", 1)[-1], url=lurl.strip())
                    st.success("Letter added – summarise it on the Letters tab.")
                except Exception as ex:
                    st.error(f"Not added: {ex}")
    st.caption("Letters and filings are stored on this computer only (research/funds, outside git). The app shows its "
               "own summary and the link, not the letter text.")


def funds_section(t):
    """Firmenseite: welche der verfolgten Fonds die Aktie halten und was ihre Briefe dazu sagen."""
    from lib import funds as fd
    try:
        h = fd.holders(t)
    except Exception:
        return
    if not h["holders"] and not h["mentions"]:
        return
    with st.container(border=True):
        st.markdown("**Funds on this stock** <span class='small'>· 13F filings (SEC EDGAR) and investor letters of the "
                    "funds you follow</span>", unsafe_allow_html=True)
        for r in h["holders"][:8]:
            st.markdown(f"<div style='display:flex;justify-content:space-between;padding:4px 0'><span><b>{escape(r['fund'])}"
                        f"</b></span><span>{escape(fd.describe(r))} <span class='small'>· quarter {escape(r['period'])}"
                        f"</span></span></div>", unsafe_allow_html=True)
        for m in h["mentions"][:3]:
            src = f" <a href='{escape(m['url'])}' target='_blank' rel='noopener'>source</a>" if m.get("url") else ""
            st.markdown(f"<div style='padding:6px 0;border-top:1px solid rgba(128,128,128,.18)'><span class='small'>Letter · "
                        f"{escape(m['fund'])} · {escape(m['date'])} · {escape(m.get('action') or 'mentioned')}</span><br>"
                        f"{escape(m.get('view') or '')}{src}</div>", unsafe_allow_html=True)
        st.caption("13F positions are as of quarter end and filed up to 45 days later. Letter remarks are the manager’s "
                   "opinion, paraphrased by the model.")


# =============================================================== Protokoll / Einstellungen
def page_log():
    import glob as _glob
    ui_header("Log", "All agent runs with duration and cost, the chat questions, the evaluation and maintenance tools.")
    runs = []
    for f in sorted(_glob.glob(str(AIF / "research" / "pipeline_runs" / "*.json")), reverse=True):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        steps = d.get("steps") or []
        runs.append({"stamp": d.get("started", Path(f).stem), "tickers": d.get("tickers") or [], "steps": steps,
                     "ok": sum(1 for x in steps if x.get("ok")), "cost": d.get("cost_usd"),
                     "sec": sum(x.get("seconds") or 0 for x in steps), "md": Path(f).with_suffix(".md")})
    chats = []
    lp = AIF / "research" / "chat_log.jsonl"
    if lp.exists():
        for line in lp.read_text(encoding="utf-8").splitlines():
            try:
                chats.append(json.loads(line))
            except Exception:
                pass
    tot_cost = sum(r["cost"] or 0 for r in runs) + sum(c.get("cost") or 0 for c in chats)
    fc_t = sum(c.get("fc_total") or 0 for c in chats)
    ui_kpis([("Runs", str(len(runs)), "pipeline and app"), ("Agent steps", str(sum(len(r["steps"]) for r in runs)),
              f"{sum(r['ok'] for r in runs)} successful"), ("Total cost", f"{tot_cost:.2f} USD", "runs and chat"),
             ("Chat questions", str(len(chats)), (f"{sum(c.get('fc_matched') or 0 for c in chats)}/{fc_t} numbers verified" if fc_t else "–"))])
    tab1, tab2, tab3, tab4 = st.tabs(["Runs", "Chat", "Evaluation", "Tools"])
    with tab4:
        tools_section()
    with tab1:
        if not runs:
            st.caption("No runs yet.")
        rows = [[escape(r["stamp"].replace("_", " ")), escape(", ".join(r["tickers"][:6]) + (" …" if len(r["tickers"]) > 6 else "")),
                 f"{r['ok']}/{len(r['steps'])}", f"{r['sec'] / 60:.0f} min", f"{r['cost']:.2f} USD" if r["cost"] is not None else "–"]
                for r in runs[:40]]
        if rows:
            html_table(["Start", "Holding", "Steps ok", "Duration", "Cost"], rows)
            pick = st.selectbox("Run details", [r["stamp"] for r in runs[:40]], index=None,
                                placeholder="Choose run …")
            if pick:
                r = next(x for x in runs if x["stamp"] == pick)
                show_steps({"steps": r["steps"], "done": None})
                if r["md"].exists():
                    with st.expander("Log as text"):
                        st.markdown(r["md"].read_text(encoding="utf-8"))
        st.divider()
        if st.button("Rebuild dashboard (without agent run)", icon=":material/refresh:"):
            from lib.html_site import build_site
            with st.spinner("Building dashboard pages and archive …"):
                build_site(current_tickers())
            st.toast("Dashboard updated")
    with tab2:
        if not chats:
            st.caption("No questions asked yet.")
        rows = [[escape(c.get("ts", "")[:16]), escape(c.get("question", "")[:110]),
                 f"{c.get('fc_matched')}/{c.get('fc_total')}" if c.get("fc_total") else "–", str(len(c.get("cited") or [])),
                 f"{c['cost']:.4f} USD" if isinstance(c.get("cost"), (int, float)) else "–"] for c in reversed(chats[-60:])]
        if rows:
            html_table(["Time", "Question", "Numbers verified", "Sources", "Cost"], rows)
    with tab3:
        mode = st.segmented_control("View", ["Evaluation", "Label sample"], default="Evaluation",
                                    key="eval_mode", label_visibility="collapsed")
        if mode == "Label sample":
            eval_labeling()
            return
        summ = AIF / "eval" / "summary.md"
        if summ.exists():
            ch = AIF / "eval" / "summary_chart.png"
            if ch.exists():
                st.image(str(ch))
            st.markdown(summ.read_text(encoding="utf-8"))
        else:
            st.caption("No evaluation yet – run evaluation.ipynb (creates eval/summary.md).")


LABEL_CSS = """<style>
.lb-card{border:1px solid rgba(128,128,128,.25);border-radius:14px;padding:16px 18px;margin:4px 0 10px}
.lb-card .meta{font-size:calc(15.5px*var(--bfs,1));color:rgba(128,128,128,1);margin-bottom:8px}
.lb-card .sent{font-size:calc(19px*var(--bfs,1));line-height:1.6}.lb-card mark{background:#F5C451;color:#1E1B16;border-radius:3px;padding:0 3px}
.lb-src{margin-top:12px;padding:10px 12px;border-radius:10px;background:rgba(128,128,128,.08);font-size:calc(16.5px*var(--bfs,1));line-height:1.55}
.lb-src .h{font-weight:600;font-size:calc(15.5px*var(--bfs,1));margin-bottom:3px}.lb-src u{text-decoration-color:#1D9E75;text-underline-offset:2px}
</style>"""


def _mark(text, needle, words=()):
    """Text escapen, erste Fundstelle von needle markieren, Kontextwoerter unterstreichen."""
    import re as _re
    t = escape(str(text or ""))
    n = escape(str(needle or "")).strip()
    i = t.find(n) if n else -1
    if i < 0 and n:                                # "15 %" in der Quelle gegen "15%" im Report
        m = _re.search(_re.escape(n.replace(" ", "")).replace("%", r"\s?%"), t)
        i, n = (m.start(), m.group(0)) if m else (-1, n)

    def und(seg):
        for w in words:
            seg = _re.sub(r"\b(" + _re.escape(w) + r"[a-z]*)", r"<u>\1</u>", seg, count=1, flags=_re.I)
        return seg
    return und(t[:i]) + f"<mark>{n}</mark>" + und(t[i + len(n):]) if i >= 0 else und(t)


def eval_labeling():
    from lib import labeling as lb
    its = lb.items()
    if not its:
        st.caption("No sample – run scripts/eval_summary.py first (creates eval/manual_review_sample.csv).")
        return
    st.markdown(LABEL_CSS, unsafe_allow_html=True)
    s = lb.stats(its)
    pc = lambda v: "–" if v is None else f"{v * 100:.0f} %"
    ui_kpis([("Labelled", f"{s['labelled']} / {s['total']}", f"{s['unsure']} unklar"),
             ("Found and correct", pc(s["found_correct"]), f"n = {s['found_n']} · fact check says found"),
             ("Not found but correct", pc(s["notfound_correct"]), f"n = {s['notfound_n']} · e.g. computed numbers"),
             ("Context matches: correct", pc(s["ctx_ok_correct"]), f"n = {s['ctx_ok_n']} · green"),
             ("Number only: correct", pc(s["ctx_no_correct"]), f"n = {s['ctx_no_n']} · yellow")])
    st.caption("Per number: is it correct in the context of the sentence? The source passage is shown below with the number "
               "highlighted. The order is random; 100–150 numbers already give a usable estimate.")
    c1, c2, c3 = st.columns([1.2, 1.4, 1])
    grp = c1.selectbox("Group", ["all", "found", "not found"], key="lb_grp")
    reps = sorted({x["report"] for x in its})
    rsel = c2.selectbox("Report", ["all"] + reps, key="lb_rep")
    only_open = c3.toggle("open only", value=True, key="lb_open")
    pool = [x for x in its if (grp == "all" or (x["group"] == "found") == (grp == "found"))
            and (rsel == "all" or x["report"] == rsel) and (not only_open or not x["label"])]
    if not pool:
        st.success("Everything in this selection is labelled.")
    else:
        x = pool[0]
        ev = x.get("evidence") or {}
        status = ("<span class='ui-pill wait'>number found, different context</span>" if x.get("context_ok") is False
                  else "<span class='ui-pill ok'>found by fact check</span>" if x["group"] == "found"
                  else "<span class='ui-pill no'>not found</span>")
        src_html = ""
        if x["group"] == "found":
            where = ev.get("origin") or x["source"] or "Source"
            snip = ev.get("snippet")
            src_html = (f"<div class='lb-src'><div class='h'>Source: {escape(where)}</div>"
                        + (f"„{_mark(snip, ev.get('hl') or x['figure'].lstrip('$'), ev.get('context_words') or ())}“" if snip
                           else "<span class='small'>No passage stored (older report).</span>") + "</div>")
        st.markdown(f"<div class='lb-card'><div class='meta'><span class='ui-pill'>{escape(x['report'])}</span> "
                    f"{escape(x['section'])} &nbsp; {status} &nbsp; {len(pool)} left</div>"
                    f"<div class='sent'>{_mark(x['context'], x['figure'])}</div>{src_html}</div>", unsafe_allow_html=True)
        b1, b2, b3, b4, _ = st.columns([1, 1, 1, 1.4, 2])
        for col, lab, val, typ in ((b1, "Correct", "1", "primary"), (b2, "Wrong", "0", "secondary"),
                                   (b3, "Unclear", "u", "secondary")):
            if col.button(lab, key=f"lb_{val}_{x['i']}", type=typ, use_container_width=True):
                lb.set_label(x["i"], val)
                st.session_state["lb_last"] = x["i"]
                st.rerun()
        if st.session_state.get("lb_last") is not None and b4.button("Undo last", key="lb_undo"):
            lb.set_label(st.session_state.pop("lb_last"), "")
            st.rerun()


def page_settings():
    s = ab.load_settings()
    done = [s["openrouter"], s["SEC_USER_AGENT"], s["FINNHUB_API_KEY"]]
    ui_header("Settings", "Setup guide, keys and display. Everything stays local on this computer – keys are stored in "
                          "finrobot_autogen/config_api_keys and OAI_CONFIG_LIST and never go to Git.")
    if not all(done):
        st.info(f"**Welcome to BLUMBÖRG.** Three keys and you can start – about 5 minutes. {sum(done)} of 3 done.",
                icon=":material/waving_hand:")
        _asof = _demo_seed.seeded_as_of() if _demo_seed else None
        if _asof:
            st.success(f"**Just looking around?** The demo portfolio (Valley Forge) is already loaded with its research as of "
                       f"{_asof}. Open **Agent brief**, **Portfolio** or **Company research** in the menu – no key needed, no "
                       "costs. Keys are only needed to refresh the reports or analyse your own portfolio.",
                       icon=":material/visibility:")
    ok = lambda b: "<span class='ui-pill ok'>done</span>" if b else "<span class='ui-pill wait'>missing</span>"

    def step(n, title, status, text, links):
        st.markdown(f"<div class='ui-step'><span class='ui-num'>{n}</span><b>{title}</b> &nbsp;{status}</div>"
                    f"<div class='small' style='margin:2px 0 8px'>{text}</div>", unsafe_allow_html=True)
        if links:
            cs = st.columns(len(links) + 1)
            for c, (lab, url) in zip(cs, links):
                c.link_button(lab, url, icon=":material/open_in_new:")

    with st.container(border=True):
        step(1, "OpenRouter – the language model (required)", ok(s["openrouter"]),
             "OpenRouter gives one key for many models (default: Claude Haiku). Create an account, add credits (prepaid, "
             "from $5), then create a key. Set a credit limit on the key – a full first run with the DEMO portfolio costs "
             "roughly $1–3.", [("Add credits", "https://openrouter.ai/credits"), ("Create key", "https://openrouter.ai/keys")])
        c1, c2, c3 = st.columns([3, 1, 1])
        orr = c1.text_input("OpenRouter API key", type="password", placeholder="sk-or-v1-…", label_visibility="collapsed",
                            key="set_orr")
        if c2.button("Save", key="set_orr_save", type="primary", disabled=not orr):
            ab.save_settings(openrouter_key=orr.strip())
            st.session_state["set_msg"] = ("ok", "OpenRouter key saved.")
            st.rerun()
        if c3.button("Test", key="set_orr_test", disabled=not s["openrouter"]):
            good, msg = ab.test_openrouter()
            (st.success if good else st.error)(f"OpenRouter: {msg}")
    with st.container(border=True):
        step(2, "SEC user agent – no account needed (required)", ok(s["SEC_USER_AGENT"]),
             "SEC EDGAR is free, but the SEC asks every program to identify itself with a name and an e-mail address. "
             "Just type yours, e.g. <code>Jane Doe jane@uni.edu</code>. It is only sent to the SEC.",
             [("SEC fair-access rules", "https://www.sec.gov/os/accessing-edgar-data")])
        c1, c2, c3 = st.columns([3, 1, 1])
        ua = c1.text_input("SEC user agent", placeholder="First Last name@example.com", label_visibility="collapsed",
                           key="set_ua")
        if c2.button("Save", key="set_ua_save", type="primary", disabled=not ua):
            ab.save_settings(SEC_USER_AGENT=ua.strip())
            ab.register_keys()
            st.session_state["set_msg"] = ("ok", "SEC user agent saved.")
            st.rerun()
        if c3.button("Test", key="set_ua_test", disabled=not s["SEC_USER_AGENT"]):
            good, msg = ab.test_sec()
            (st.success if good else st.error)(f"SEC: {msg}")
    with st.container(border=True):
        step(3, "Finnhub – company news and peers (free)", ok(s["FINNHUB_API_KEY"]),
             "Register for the free plan; the key is shown on your dashboard right after sign-up.",
             [("Register", "https://finnhub.io/register"), ("Dashboard (key)", "https://finnhub.io/dashboard")])
        c1, c2, c3 = st.columns([3, 1, 1])
        fh = c1.text_input("Finnhub API key", type="password", label_visibility="collapsed", key="set_fh")
        if c2.button("Save", key="set_fh_save", type="primary", disabled=not fh):
            ab.save_settings(FINNHUB_API_KEY=fh.strip())
            ab.register_keys()
            st.session_state["set_msg"] = ("ok", "Finnhub key saved.")
            st.rerun()
        if c3.button("Test", key="set_fh_test", disabled=not s["FINNHUB_API_KEY"]):
            good, msg = ab.test_finnhub()
            (st.success if good else st.error)(f"Finnhub: {msg}")
    if st.session_state.get("set_msg"):
        kind, msg = st.session_state.pop("set_msg")
        st.toast(msg)
    with st.container(border=True):
        st.markdown("<div class='ui-step'><span class='ui-num'>✓</span><b>No key needed</b></div><div class='small'>"
                    "<b>Yahoo Finance</b> (prices, financial statements, consensus, ETF holdings) through the open-source "
                    "<code>yfinance</code> library – free, unofficial, quotes delayed; Yahoo occasionally slows down "
                    "requests, then simply try again later. <b>Google News</b> (RSS), <b>SEC EDGAR</b> (10-K, 10-Q, 8-K), "
                    "<b>Deutsche Bundesbank</b> (5-year Bund yield).</div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("<div class='ui-step'><span class='ui-num'>4</span><b>Try it with the DEMO portfolio</b></div>"
                    "<div class='small' style='margin:2px 0 8px'>The DEMO portfolio rebuilds Valley Forge Capital's "
                    "positions since 2016 from its public 13F filings. Under Setup and automation → Analysis choose "
                    "<b>DEMO · Valley Forge (13F)</b>, click <b>Create plan</b> and <b>Start analysis</b>. The first full "
                    "run takes about 1–1.5 hours and runs in the background.</div>", unsafe_allow_html=True)
        if st.button("Go to Analysis", icon=":material/arrow_forward:", disabled=not all(done), key="set_go"):
            go("run")
    with st.expander("Advanced: models and optional keys"):
        with st.form("keys_adv"):
            models = st.text_input("Models offered in the app (comma-separated OpenRouter model IDs)",
                                   value=", ".join(s["models"] or ["anthropic/claude-haiku-5.5"]),
                                   help="e.g. anthropic/claude-haiku-5.5, google/gemini-4-neon – the model list on "
                                        "openrouter.ai/models shows the IDs.")
            sa = st.text_input("sec-api.io key (optional, only a fallback for 10-K sections)", type="password")
            if st.form_submit_button("Save"):
                ab.save_settings(models=[m.strip() for m in models.split(",") if m.strip()], SEC_API_KEY=sa)
                st.success("Saved.")
                st.rerun()
    ui = ab.load_ui()
    with st.container(border=True):
        st.markdown("**Display and interests**")
        fs = st.segmented_control("Font size", list(ab.FONT_SCALES), default=ui["font"], key="ui_font",
                                  format_func=lambda k: {"Klein": "Small", "Normal": "Normal", "Groß": "Large", "Sehr groß": "Extra large"}.get(k, k))
        if fs and fs != ui["font"]:
            ab.save_ui(font=fs)
            st.rerun()
        with st.form("ui_int", border=False):
            interests = st.text_area("Your interests (for the reading picks on the News page)", value=ui["interests"],
                                     placeholder="e.g. value and quality investing, AI infrastructure, semiconductors, "
                                                 "capital allocation, fund letters, CEO interviews", height=90)
            if st.form_submit_button("Save interests"):
                ab.save_ui(interests=interests.strip())
                st.success("Saved. The next reading picks will take this into account.")


def page_agents():
    """Agenten bearbeiten: Prompts, Zusatzanweisungen, Parameter, Modell (lokal, versioniert, Reset auf Standard)."""
    from lib import agent_settings as AS
    ui_header("Agents", "How each agent works: prompts, extra instructions, parameters and model. Changes stay on this "
                        "computer and apply from the next run; every saved version is kept and the defaults in the code "
                        "are never overwritten. The fact check is not part of the prompts and cannot be switched off.")
    left, right = st.columns([1.25, 3])
    with left:
        sel = st.radio("Agent", [a["key"] for a in AS.AGENTS], key="ag_sel", label_visibility="collapsed",
                       format_func=lambda k: next(a["name"] for a in AS.AGENTS if a["key"] == k) + ("  ●" if AS.changed(k) else ""))
        st.caption("● = changed by you")
    a = next(x for x in AS.AGENTS if x["key"] == sel)
    with right:
        st.markdown(f"#### {escape(a['name'])}", unsafe_allow_html=True)
        st.markdown("<div class='ag-info'>" + "".join(
            f"<div class='r'><b>{lab}</b><span>{escape(a.get(k) or '–')}</span></div>"
            for lab, k in (("What it does", "what"), ("Sources", "sources"), ("Result", "output"), ("When it runs", "when")))
            + "</div>", unsafe_allow_html=True)
        if sel != "style":
            models = model_options()
            cur = AS.model(sel)
            opts = ["(default model)"] + [m for m in models if m]
            if cur and cur not in opts:
                opts.append(cur)
            m = st.selectbox("Model", opts, index=opts.index(cur) if cur in opts else 0, key=f"ag_model_{sel}",
                             help="Model for this agent only; '(default model)' uses the model chosen for the run.")
            newm = None if m == "(default model)" else m
            if newm != cur:
                AS.set_model(sel, newm)
                st.toast("Model saved")
        for x in a["params"]:
            v = AS.param(x["key"], x["default"])
            if x["kind"] == "pct":
                nv = st.slider(x["label"], int(round(x["lo"] * 100)), int(round(x["hi"] * 100)), int(round(v * 100)),
                               step=1, format="%d%%", help=x["help"] or None, key=f"ag_p_{x['key']}") / 100
            else:
                nv = st.slider(x["label"], int(x["lo"]), int(x["hi"]), int(v), step=int(x["step"]),
                               help=x["help"] or None, key=f"ag_p_{x['key']}")
            if abs(nv - v) > 1e-9:
                AS.set_param(x["key"], nv)
                st.toast("Parameter saved")
        if a["params"] and any(x["key"] in AS.load()["params"] for x in a["params"]):
            if st.button("Reset parameters", key=f"ag_pr_{sel}"):
                for x in a["params"]:
                    AS.set_param(x["key"], None)
                    st.session_state.pop(f"ag_p_{x['key']}", None)
                st.rerun()
        for p in a["prompts"]:
            d = AS.load()
            try:
                dflt = AS.default(p["key"])
            except Exception as ex:
                st.error(f"Default prompt could not be loaded: {ex}")
                continue
            edited = p["key"] in d["prompts"]
            st.markdown(f"**{escape(p['label'])}** " + ("<span class='ui-pill run'>edited</span>" if edited else
                                                       "<span class='ui-pill'>default</span>")
                        + (f"<br><span class='small'>{escape(p['help'])}</span>" if p["help"] else ""), unsafe_allow_html=True)
            if p["template"]:
                st.caption("Words in {braces} are filled in by the app and must stay in the text; write literal braces "
                           "as {{ and }}.")
            k = f"ag_txt_{p['key']}"
            txt = st.text_area(p["label"], d["prompts"].get(p["key"]) or dflt, height=300, key=k, label_visibility="collapsed")
            c1, c2, _ = st.columns([1, 1.4, 3])
            if c1.button("Save", key=f"ag_save_{p['key']}", type="primary"):
                try:
                    AS.set_prompt(p["key"], txt)
                    st.toast("Saved – used from the next run")
                    st.rerun()
                except ValueError as ex:
                    st.error(str(ex))
            if edited and c2.button("Reset to default", key=f"ag_rst_{p['key']}"):
                AS.reset_prompt(p["key"])
                st.session_state.pop(k, None)
                st.rerun()
            hist = AS.history(p["key"])
            if hist:
                with st.expander(f"Versions ({len(hist)})"):
                    for i, h in enumerate(hist[:10]):
                        h1, h2 = st.columns([4, 1])
                        h1.markdown(f"<span class='small'>{escape(h['ts'].replace('T', ' '))}</span>", unsafe_allow_html=True)
                        if h["text"] != "(reset to default)" and h2.button("Restore", key=f"ag_res_{p['key']}_{i}"):
                            try:
                                AS.set_prompt(p["key"], h["text"])
                                st.session_state.pop(k, None)
                                st.rerun()
                            except ValueError as ex:
                                st.error(str(ex))
                        st.code(h["text"][:2500] + ("…" if len(h["text"]) > 2500 else ""), language=None)
        if a["extra"]:
            ek = f"ag_ex_{a['extra']}"
            st.markdown("**Extra instructions** <span class='small'>· appended to the agent's task, e.g. what to focus on; "
                        "leave empty for none</span>", unsafe_allow_html=True)
            ex_txt = st.text_area("Extra instructions", AS.load()["extras"].get(a["extra"], ""), height=110, key=ek,
                                  label_visibility="collapsed",
                                  placeholder="e.g. Always compare margins with the two closest peers and name the main "
                                              "risk to the dividend.")
            if st.button("Save extra instructions", key=f"ag_exs_{sel}"):
                AS.set_extra(a["extra"], ex_txt)
                st.toast("Saved – used from the next run")
        if sel in ("annual_report", "earnings_review"):
            with st.container(border=True):
                st.markdown("**Test the change on one company** <span class='small'>· rebuilds this report in the "
                            "background (annual report ≈ $0.10, earnings review ≈ $0.04)</span>", unsafe_allow_html=True)
                from lib import company_data as cd
                tick = sorted({c["t"] for c in cd.companies()})
                if tick:
                    t1, t2 = st.columns([2, 1])
                    tt = t1.selectbox("Company", tick, key=f"ag_tt_{sel}", label_visibility="collapsed")
                    if t2.button("Run test", key=f"ag_tb_{sel}", icon=":material/play_arrow:"):
                        _start_company_run(tt, steps=[sel], label=f"{tt}: test {a['name']}",
                                           extra={"plan_args": {"force": [sel]}})


TOOLS = [("Score forecasts", "score_forecasts.py", [], "Checks last week's forecasts against the actual price moves (forecasts/forecast_log.csv)."),
         ("Evaluation summary", "eval_summary.py", [], "Collects all fact checks and runs into eval/summary.md and draws the manual review sample."),
         ("Evaluation report", "eval_report.py", [], "Writes the evaluation for the course report (Markdown and chart in eval/)."),
         ("Fact-check error rate", "factcheck_fpr.py", [], "How often the fact check accepts a wrong number (eval/fpr_results.csv)."),
         ("Rebuild DEMO portfolio from 13F", "build_13f_portfolio.py", ["--cik", "1697868", "--name", "sample_transactions_vfc"],
          "Downloads Valley Forge's 13F filings again and rebuilds the DEMO transactions."),
         ("Compare SEC sections with sec-api", "compare_sec_api.py", [], "Own 10-K/10-Q splitting vs. sec-api.io on the same filings."),
         ("Check foreign filers", "check_foreign_filer.py", ["ASML", "TSM", "MA"], "Data check for 20-F issuers before a run (no model, no cost)."),
         ("App test (all pages)", "test_app.py", [], "Opens every page of the app and reports crashes (takes a few minutes).")]


def tools_section():
    """Wartungs-Skripte per Knopf (statt VS Code). Laufen als eigener Prozess; Ausgabe in research/tool_runs/."""
    import subprocess
    out_dir = AIF / "research" / "tool_runs"
    st.caption("Maintenance scripts that used to be run from VS Code. Each runs in the background; the output appears "
               "below and is saved in research/tool_runs/.")
    procs = st.session_state.setdefault("tool_procs", {})
    for i, (label, script, args, desc) in enumerate(TOOLS):
        log = out_dir / f"{Path(script).stem}.log"
        with st.container(border=True):
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"**{escape(label)}**<br><span class='small'>{escape(desc)}</span>", unsafe_allow_html=True)
            p = procs.get(script)
            running = p is not None and p.poll() is None
            if c2.button("Running …" if running else "Run", key=f"tool_{i}", disabled=running, icon=None if running else ":material/play_arrow:"):
                out_dir.mkdir(parents=True, exist_ok=True)
                env = dict(os.environ, PYTHONIOENCODING="utf-8")
                fh = open(log, "w", encoding="utf-8")
                procs[script] = subprocess.Popen([sys.executable, str(AIF / "scripts" / script), *args], cwd=str(AIF.parent),
                                                 stdout=fh, stderr=subprocess.STDOUT, env=env)
                st.rerun()
            if log.exists():
                txt = log.read_text(encoding="utf-8", errors="replace")
                state = "running" if running else ("finished" if p is None or p.returncode == 0 else f"exit code {p.returncode}")
                with st.expander(f"Output ({state}, {time.strftime('%d %b %H:%M', time.localtime(log.stat().st_mtime))})", expanded=running):
                    st.code(txt[-6000:] or "(no output yet)", language=None)
                    st.download_button("Download full output", txt.encode("utf-8"), file_name=log.name,
                                       mime="text/plain", key=f"tool_dl_{i}", icon=":material/download:")
    if any(p.poll() is None for p in procs.values()):
        if st.button("Refresh output", icon=":material/refresh:"):
            st.rerun()


PAGE_DEFS = [("home", "Agent brief", ":material/space_dashboard:", page_home, "Today"),
             ("news", "News", ":material/newspaper:", page_news, "Today"),
             ("portfolio", "Portfolio", ":material/donut_large:", page_portfolio, "Analysis"),
             ("analysis", "Portfolio analysis", ":material/query_stats:", page_analysis, "Analysis"),
             ("research", "Company research", ":material/domain:", page_research, "Analysis"),
             ("funds", "Funds", ":material/account_balance:", page_funds, "Analysis"),
             ("chat", "Report archive", ":material/inventory_2:", page_chat, "Analysis"),
             ("run", "Setup and automation", ":material/tune:", page_run, "System"),
             ("agents", "Agents", ":material/smart_toy:", page_agents, "System"),
             ("log", "Log", ":material/receipt_long:", page_log, "System"),
             ("settings", "Settings", ":material/settings:", page_settings, "System")]
_default = os.environ.get("BLUMBOERG_TEST_PAGE") or (
    "settings" if not (ab.load_settings()["openrouter"] and ab.load_settings()["SEC_USER_AGENT"])   # neue Nutzer: Setup-Guide
    else "home" if ab.latest_brief()[0] else "run")   # Seitentest: scripts/test_app.py
PAGE_OBJ = {k: st.Page(fn, title=t, icon=ic, url_path=k, default=(k == _default)) for k, t, ic, fn, _ in PAGE_DEFS}
_sections = {}
for _k, _t, _ic, _fn, _sec in PAGE_DEFS:
    _sections.setdefault(_sec, []).append(PAGE_OBJ[_k])
_nav = st.navigation(_sections, position="sidebar")
brand_header()
market_refresh_button()
portfolio_switcher()
status_bar()
_nav.run()
