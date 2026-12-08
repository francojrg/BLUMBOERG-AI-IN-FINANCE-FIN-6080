"""
FinGPT-Forecaster, wie im FinRobot-Tutorial (tutorials_advanced/agent_fingpt_forecaster.ipynb), mit kleinen
Ergaenzungen fuer die Auswertung.

Original: Ein "Market_Analyst" holt Firmenprofil, News und Basis-Kennzahlen (Finnhub) sowie Kursdaten (Yahoo),
nennt 2-4 positive Entwicklungen und 2-4 Bedenken und sagt die Kursbewegung der naechsten Woche grob voraus
(z. B. "up 2-3%").

Ergaenzungen:
- Modell ueber OpenRouter; Ticker statt Firmenname; Datum automatisch.
- Feste Schlusszeile "PREDICTION: UP|DOWN <von>-<bis>%", damit die Vorhersage maschinell auswertbar ist.
- Jede Vorhersage wird mit Schlusskurs am Prognosetag in forecasts/forecast_log.csv protokolliert;
  scripts/score_forecasts.py prueft sie eine Woche spaeter gegen den tatsaechlichen Kurs.
- Optional (extended=True): zusaetzlich Konsens, Revisionen und Quality Scores (outlook.py).
- Ab v3: News und Profil ueber lib/news_tools.py (neueste News ohne Duplikate, neutrales Profil).
"""
import csv
import json
import os
import re
from datetime import date, datetime
from pathlib import Path

from . import agent_settings as _AS  # Prompts/Parameter aus der App (research/agent_settings.json)
# autogen und die FinRobot-Tools werden erst in build_forecaster geladen: die App liest ueber latest() nur gespeicherte
# Sichten und soll dafuer nicht das ganze Agenten-Paket importieren.

AIF = Path(__file__).resolve().parents[1]
LOG = AIF / "forecasts" / "forecast_log.csv"
PROMPT_VERSION = "v4"
# v1: Formatbeispiel mit Zahlen ("DOWN 1-2%") -> Modell uebernahm die Spanne fast immer
# v2: Format ohne Zahlenbeispiel
# v3: zusaetzlich neueste News ohne Duplikate statt Zufallsauswahl, neutrales Firmenprofil (lib/news_tools.py)
# v4: feste Abschnitte (POSITIVE DEVELOPMENTS, POTENTIAL CONCERNS, SUMMARY) fuer die Karte "Short-term view";
#     nur Zahlen aus den Tool-Ergebnissen; Faktencheck der Antwort gegen die Tool-Ergebnisse (JSON neben der .md)
PRED_RE = re.compile(r"PREDICTION:\s*(UP|DOWN|FLAT)\s*(?:by\s*)?(\d+(?:\.\d+)?)?\s*(?:-|to|–)?\s*(\d+(?:\.\d+)?)?\s*%?", re.I)

SYSTEM = ("As a Market Analyst, one must possess strong analytical and problem-solving abilities, collect necessary "
          "financial information and aggregate them based on client's requirement. For coding tasks, only use the "
          "functions you have been provided with. Reply TERMINATE when the task is done.")


def build_forecaster(llm_config, extended=False):
    import autogen
    from finrobot.data_source import FinnHubUtils, YFinanceUtils
    from finrobot.toolkits import register_toolkits
    from . import news_tools
    from .outlook_tools import get_consensus_and_liquidity
    analyst = autogen.AssistantAgent(name="Market_Analyst", system_message=_AS.get("forecast.system", SYSTEM), llm_config=llm_config)
    user_proxy = autogen.UserProxyAgent(
        name="User_Proxy",
        is_termination_msg=lambda x: x.get("content", "") and x.get("content", "").rstrip().endswith("TERMINATE"),
        human_input_mode="NEVER",
        max_consecutive_auto_reply=10,
        code_execution_config=False,
    )
    tools = [
        {"function": news_tools.get_company_profile, "name": "get_company_profile",
         "description": "get a company's profile information"},
        {"function": news_tools.get_company_news, "name": "get_company_news",
         "description": "retrieve the most recent market news related to designated company"},
        {"function": FinnHubUtils.get_basic_financials, "name": "get_financial_basics",
         "description": "get latest financial basics for a designated company"},
        {"function": YFinanceUtils.get_stock_data, "name": "get_stock_data",
         "description": "retrieve stock price data for designated ticker symbol"},
    ]
    if extended:
        tools.append({"function": get_consensus_and_liquidity, "name": "get_consensus_and_liquidity",
                      "description": get_consensus_and_liquidity.__doc__})
    register_toolkits(tools, analyst, user_proxy)
    return analyst, user_proxy


def forecast_message(ticker, today=None):
    today = today or date.today().isoformat()
    return (f"Use all the tools provided to retrieve information available for {ticker} upon {today}. Analyze the positive "
            f"developments and potential concerns of {ticker} with 2-4 most important factors respectively and keep them "
            "concise. Most factors should be inferred from company related news. "
            f"Then make a rough prediction (e.g. up/down by 2-3%) of the {ticker} stock price movement for next week. "
            "Provide a summary analysis to support your prediction.\n\n"
            "Write the answer in exactly three sections with these headings on their own lines: POSITIVE DEVELOPMENTS, "
            "POTENTIAL CONCERNS, SUMMARY. In the first two sections number the factors; start each with a short title in "
            "bold, then one or two sentences that name the figure or headline it rests on. In SUMMARY say in three to "
            "five sentences which factors weigh most for next week and why, and what would change the view. Use only "
            "figures that appear in the tool results. End your answer with one line in the format "
            "'PREDICTION: <UP|DOWN|FLAT> <low>-<high>%' with direction and range taken from your own analysis "
            "(the format shows the structure only; any direction and size is allowed), followed by TERMINATE.")


def parse_prediction(text):
    m = None
    for m in PRED_RE.finditer(text or ""):
        pass
    if not m:
        return None
    direction = m.group(1).upper()
    lo = float(m.group(2)) if m.group(2) else None
    hi = float(m.group(3)) if m.group(3) else lo
    sign = {"UP": 1, "DOWN": -1, "FLAT": 0}[direction]
    mid = None if lo is None else sign * (lo + hi) / 2
    return {"direction": direction, "low": lo, "high": hi, "mid_pct": mid}


def _last_close(ticker):
    try:
        import yfinance as yf
        h = yf.Ticker(ticker).history(period="5d")
        return float(h["Close"].dropna().iloc[-1]), str(h.index[-1].date())
    except Exception:
        return None, None


def forecast(llm_config, ticker, model_name="", extended=False, out_dir=None):
    ticker = ticker.upper()
    analyst, user_proxy = build_forecaster(llm_config, extended)
    user_proxy.initiate_chat(analyst, message=forecast_message(ticker) + _AS.extra("forecast.extra"), cache=None)
    msgs = analyst.chat_messages.get(user_proxy, [])  # aus Sicht des Analysten: eigene Nachrichten = "assistant"
    answer = ""
    for m in reversed(msgs):
        c = str(m.get("content") or "")
        if m.get("role") == "assistant" and "PREDICTION" in c.upper():
            answer = c
            break
    if not answer:
        answer = next((str(m.get("content")) for m in reversed(msgs) if m.get("role") == "assistant" and m.get("content")), "")
    pred = parse_prediction(answer)
    close, close_date = _last_close(ticker)
    out_dir = Path(out_dir or AIF / "forecasts")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    md = out_dir / f"{ticker}_{stamp}_forecast.md"
    md.write_text(f"# Forecast {ticker} ({stamp})\n\n{answer}\n", encoding="utf-8")
    header = ["timestamp", "ticker", "model", "extended", "direction", "low_pct", "high_pct", "mid_pct",
              "close", "close_date", "answer_file", "prompt_version"]
    LOG.parent.mkdir(parents=True, exist_ok=True)
    if LOG.exists():  # aeltere Protokolle ohne prompt_version-Spalte ergaenzen (= v1)
        rows = list(csv.reader(open(LOG, encoding="utf-8")))
        if rows and "prompt_version" not in rows[0]:
            with open(LOG, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(rows[0] + ["prompt_version"])
                w.writerows(r + ["v1"] for r in rows[1:] if r)
    new = not LOG.exists()
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(header)
        w.writerow([stamp, ticker, model_name, extended, (pred or {}).get("direction", "n/a"),
                    (pred or {}).get("low"), (pred or {}).get("high"), (pred or {}).get("mid_pct"),
                    close, close_date, md.name, PROMPT_VERSION])
    fc = None
    try:                                         # Zahlen der Antwort gegen die Tool-Ergebnisse dieses Laufs pruefen
        from finrobot.functional.fact_check import SourceIndex, run_fact_check
        parts = []
        for m in msgs:
            if m.get("role") == "assistant":
                continue
            parts.append(str(m.get("content") or ""))
            parts += [str(x.get("content") or "") for x in m.get("tool_responses") or []]
        src = SourceIndex("[1] tool results of this run")
        src.add_text("\n".join(parts))
        r = run_fact_check([("Short-term view", PRED_RE.sub("", answer))], [src], None)
        fc = {"matched": r.get("matched"), "total": r.get("total_claims"),
              "unmatched": [c.get("text") for c in r.get("claims", []) if not c.get("source")][:12]}
    except Exception as e:
        print(f"Fact check of the short-term view skipped: {e}")
    try:
        json.dump({"ticker": ticker, "stamp": stamp, "model": model_name, "prompt_version": PROMPT_VERSION, "pred": pred,
                   "close": close, "close_date": close_date, "fc": fc},
                  open(md.with_suffix(".json"), "w", encoding="utf-8"), indent=1)
    except Exception as e:
        print(f"Forecast details not saved: {e}")
    print(f"\nVorhersage: {pred}  |  Schlusskurs {close} ({close_date})  |  gespeichert: {md}")
    return answer, pred


# =============================================================== Karte "Short-term view" (ohne Modellaufruf)
_HEAD = [("positives", re.compile(r"positive developments?|positives?", re.I)),
         ("concerns", re.compile(r"(?:potential |key )?concerns?|risks?|negatives?", re.I)),
         ("summary", re.compile(r"summary(?: and prediction| analysis)?|prediction and summary|conclusion", re.I))]
_ITEM = re.compile(r"^\s*(?:\d+[.)]|[-*\u2022])\s+(.*)$")


def _plain(s):
    return re.sub(r"\s+", " ", re.sub(r"[*_`#]+", "", str(s))).strip()


def parse_view(answer):
    """Antwort des Forecasters in Abschnitte zerlegen: positives/concerns = [{title, text}], summary, intro.
    ok = False, wenn die Abschnitte nicht erkennbar sind (dann zeigt die Karte den Text ungeteilt).
    Liest auch die aelteren Antworten (v1-v3), deren Ueberschriften das Modell frei gewaehlt hat."""
    text = PRED_RE.sub("", re.sub(r"\bTERMINATE\b", "", str(answer or "")))
    out = {"intro": [], "positives": [], "concerns": [], "summary": []}
    cur, blank = "intro", False
    for raw in text.splitlines():
        line = raw.strip()
        if not line or set(line) <= set("-=_* "):
            blank = True
            continue
        head = _plain(line).rstrip(":").strip()
        is_head = len(head) <= 60 and (line.startswith("#") or bool(re.fullmatch(r"\*\*[^*]+\*\*:?", line))
                                       or (head.isupper() and len(head.split()) <= 5))
        key = next((k for k, rx in _HEAD[:2] if len(head) <= 40 and rx.fullmatch(head)), None)
        if not key and is_head:                              # frei gewaehlte Ueberschrift
            if re.search(r"summary|prediction|rationale|reasoning|outlook|conclusion|bottom line", head, re.I) \
                    or (out["positives"] and out["concerns"]):
                key = "summary"
            elif not re.search(r"analysis as of", head, re.I):
                key = "intro"
            else:
                blank = False
                continue
        if key:
            cur, blank = key, False
            continue
        m = _ITEM.match(raw)
        if cur == "concerns" and not m and blank and out["concerns"]:
            cur = "summary"                                  # Absatz nach der Liste ohne eigene Ueberschrift
        blank = False
        if cur in ("positives", "concerns"):
            if m:
                body = m.group(1).strip()
                b = re.match(r"\*\*(.+?)\*\*[:.]?\s*(.*)$", body)
                if b:
                    title, rest = b.group(1), b.group(2)
                elif ":" in body[:70] and len(body.split(":", 1)[0].split()) <= 8:
                    title, rest = body.split(":", 1)
                else:
                    title, rest = "", body
                out[cur].append({"title": _plain(title).rstrip(":."), "text": _plain(rest)})
            elif out[cur]:
                out[cur][-1]["text"] = (out[cur][-1]["text"] + " " + _plain(line)).strip()
            else:
                out[cur].append({"title": "", "text": _plain(line)})
        elif cur == "intro":
            if not line.startswith("#") and not re.search(r"analysis as of", line, re.I):
                out["intro"].append(_plain(m.group(1) if m else line))
        else:
            out[cur].append(_plain(m.group(1) if m else line))
    return {"positives": out["positives"], "concerns": out["concerns"], "summary": " ".join(out["summary"]),
            "intro": " ".join(out["intro"]), "ok": bool(out["positives"] and out["concerns"])}


def latest(ticker):
    """Letzte gespeicherte Sicht je Titel: Text, Abschnitte, Richtung, Faktencheck (soweit vorhanden)."""
    t = str(ticker).upper()
    files = sorted((AIF / "forecasts").glob(f"{t}_*_forecast.md"))
    if not files:
        return None
    p = files[-1]
    stamp = p.name[len(t) + 1:-len("_forecast.md")]
    answer = re.sub(r"\A# Forecast [^\n]*\n", "", p.read_text(encoding="utf-8"))
    side = {}
    try:
        side = json.load(open(p.with_suffix(".json"), encoding="utf-8"))
    except Exception:
        pass
    return {"ticker": t, "stamp": stamp, "date": stamp[:10], "answer": answer.strip(), "view": parse_view(answer),
            "pred": side.get("pred") or parse_prediction(answer), "fc": side.get("fc"), "model": side.get("model"),
            "close": side.get("close"), "close_date": side.get("close_date"), "file": p.name}


def log_stats():
    """Wie oft der Forecaster bisher dieselbe Spanne nannte: {n, top: (direction, low, high), top_n}."""
    if not LOG.exists():
        return {"n": 0}
    rows = [r for r in csv.DictReader(open(LOG, encoding="utf-8")) if r.get("direction") in ("UP", "DOWN", "FLAT")]
    if not rows:
        return {"n": 0}
    from collections import Counter
    (top, k), = Counter((r["direction"], r.get("low_pct"), r.get("high_pct")) for r in rows).most_common(1)
    return {"n": len(rows), "top": top, "top_n": k}
