"""
Eigener Annual-Report-Agent ("Expert_Investor" + Zusatztools), getrennt von den FinRobot-Tutorials.

Die Basis-Rolle kommt aus FinRobots agent_library; hier werden Werkzeuge und Anweisungen
ergaenzt. So bleibt sichtbar, was von FinRobot stammt und was eigene Arbeit ist.

Wichtigste Aenderung gegenueber FinRobot: Die Analyse-Tools liefern die fertige Analyse direkt
als Tool-Ergebnis zurueck. Im Original schreiben sie nur eine Auftragsdatei, und ein zweiter
"Shadow"-Agent verfasst die Analyse in einem verschachtelten Chat. Dessen Ergebnis erscheint im
Gespraech als eigene Nachricht des Haupt-Agenten; vorsichtige Modelle (z. B. Claude Haiku)
halten es dann fuer selbst erfunden und verwerfen es. Als Tool-Ergebnis ist die Herkunft eindeutig.
"""
import copy
import functools
import inspect
from textwrap import dedent

import autogen
from finrobot.agents.agent_library import library
from finrobot.agents.workflow import SingleAssistant
from finrobot.functional.analyzer import ReportAnalysisUtils
from finrobot.functional.reportlab import ReportLabUtils, reset_build_rounds

from .outlook_tools import get_consensus_and_liquidity
from .peer_tools import get_peer_candidates
from .style import STYLE_RULES
from . import agent_settings as _AS  # Prompts/Parameter aus der App (research/agent_settings.json)

# Analyse-Tools, die im Original nur eine Auftragsdatei schreiben
INSTRUCTION_TOOLS = [
    "analyze_income_stmt", "analyze_balance_sheet", "analyze_cash_flow", "analyze_segment_stmt",
    "income_summarization", "get_risk_assessment", "get_competitors_analysis",
    "analyze_business_highlights", "analyze_company_description",
]
PREFIX = "instruction & resources saved to "
ANALYST_SYSTEM = """ROLE
You are a senior equity research analyst. Answer the instruction using only the resources provided (10-K text and
financial tables).

RULES
- Do not add facts that are not in the resources.
- Write in English prose.

STYLE
[[STYLE_RULES]]"""

# Systemprompt des Report-Agenten (ersetzt den generischen FinRobot-Rollentext "Expert_Investor", der Rueckfragen an
# einen "Client" verlangte)
AGENT_SYSTEM = """ROLE
You are the lead equity analyst who writes the annual report on a listed company with the tools provided. Work
autonomously; never invent data, companies or tickers; if a tool fails, say so. The rules of the task apply.

RULES
- The analysis tools return their result as tool output starting with 'ANALYSIS RESULT'. It is based on the 10-K
  text and financial tables and is your source material for the report sections.

Reply TERMINATE when everything is settled."""

# Auftrag (frueher fest im Code, jetzt auf der Agents-Seite editierbar). Platzhalter fuellt default_message().
ANNUAL_TASK = """ROLE
You write the annual report on {company} for fiscal year {fyear}, based on its {form}, and format it into a pdf.

[[INVESTOR_PROFILE]]

TASK
Write five sections (business and market position, operating results, financial position and cash flow, risks,
competitors and valuation), an investment summary for page 1, 3-4 key takeaways and 3-4 investment theses that the
earnings reviewer will check after every quarter.
Emphasis: what the current valuation requires versus what the business has delivered.

INPUTS AND TOOLS (in this order)
1. Peers: {peer_instruction}
2. The analysis tools (income statement, balance sheet, cash flow, segments, business highlights, company
   description, risk assessment, competitors). Base the report on their ANALYSIS RESULT outputs.
3. get_consensus_and_liquidity once for {company} and {fyear}: consensus growth and EPS, forward EV/Sales, cash
   runway, dilution, reverse DCF and implied return, estimate revisions, earnings surprises, quality scores. These
   figures are dated after the {form}; say so.
4. build_annual_report once all texts are final. All file operations in "{work_dir}".
{foreign_issuer_note}

JUDGEMENT
- Valuation: in the investment summary, compare the growth implied by the reverse DCF with consensus and historical
  growth, and say plainly what the current valuation requires.
- A key takeaway states your investment view and its main reason, not a plain fact (e.g. "Margin expansion should
  continue as launch volumes scale: gross margin rose to 34.4% [1]"). Do not repeat the summary's first sentences.
- An investment thesis is a claim that can turn out wrong. Each one has: thesis (the view), evidence (figures with
  citation), signpost (a measurable KPI or dated event that will confirm it, e.g. "Subscription ARR growth above
  30%") and invalidation (what would prove it wrong). Takeaways and theses match.

RULES
[[COMMON_RULES]]
- Cite sources inline as [1] {form}, [2] Yahoo Finance financials/prices, [3] analyst consensus, [4] peer financials.
- Do not generate the pdf until everything above is fulfilled.

OUTPUT (passed to build_annual_report; field names are fixed)
- the five sections: roughly {section_words} words each, 2-4 paragraphs
- investment summary: {summary_words} words
- key_takeaways: a list of 3-4 sentences, max. 25 words each, with citations
- investment_theses: a list of 3-4 objects {{thesis, evidence, signpost, invalidation}}
- peer_tickers: the chosen peers; segment_data: segment revenues for the last two fiscal years as stated in the
  {form} (USD millions)
If build_annual_report returns a SELF-CHECK list, revise the texts once as instructed and rebuild.

STYLE
[[STYLE_RULES]]"""


# Kennzahlen (Margen, Wachstumsraten, Bilanzrelationen) rechnet Python vorab (lib/ratios.py): Die Analyse-Tools bekommen
# sie als fertige Tabelle, der Faktencheck als Quelle [2]. Das Modell soll sie abschreiben statt selbst zu rechnen.
RATIO_TOOLS = {"analyze_income_stmt": "income", "analyze_segment_stmt": "income", "analyze_balance_sheet": "balance",
               "analyze_cash_flow": "cash"}
try:
    from finrobot.functional import reportlab as _rl
    from . import ratios as _ratios
    if _ratios.source_values not in _rl.EXTRA_SOURCES:
        _rl.EXTRA_SOURCES.append(_ratios.source_values)
except Exception as _e:                          # ohne Kennzahlen laeuft der Report wie bisher
    print(f"Key ratios not available: {_e}")
    _ratios = None
# Platzhalter fuer Abschlusszahlen (Versuch, Schalter "annual.placeholders" auf der Agents-Seite, Standard aus): Das
# Modell schreibt {{revenue.FY2025}}, Python setzt beim Bau den Wert ein (lib/placeholders.py).
try:
    from . import placeholders as _ph
    if _ph.apply not in _rl.TEXT_FILTERS:
        _rl.TEXT_FILTERS.append(_ph.apply)
    if _ph.source_values not in _rl.EXTRA_SOURCES:          # eingesetzte Zusatzkennungen als Quelle [2]
        _rl.EXTRA_SOURCES.append(_ph.source_values)
    if hasattr(_rl, "APPENDIX_HOOKS") and _ph.appendix_flowables not in _rl.APPENDIX_HOOKS:
        _rl.APPENDIX_HOOKS.append(_ph.appendix_flowables)   # Herkunftsliste im PDF
except Exception as _e:
    print(f"Figure placeholders not available: {_e}")
    _ph = None


def _placeholders_on():
    try:
        return bool(_ph and _ph.enabled())
    except Exception:
        return False


def _ratio_block(func, args, kwargs, instruction=""):
    name = getattr(func, "__name__", "")
    if name == "get_competitors_analysis":             # Peer-Kennungen nur im Platzhalter-Modus
        if not _placeholders_on():
            return ""
        try:
            t = kwargs.get("ticker_symbol") or (args[0] if args else None)
            return _ph.peer_block(t, instruction) if t else ""
        except Exception as e:
            print(f"Peer figure ids skipped: {e}")
            return ""
    kind = RATIO_TOOLS.get(name)
    if not kind or _ratios is None:
        return ""
    try:
        t = kwargs.get("ticker_symbol") or (args[0] if args else None)
        if t and _placeholders_on():
            try:
                blk = _ph.id_block(kind, t)
            except Exception as e:
                print(f"Figure ids for the analysis tool not available, key ratios used instead: {e}")
                blk = ""
            if blk:
                return blk
        return _ratios.block(kind, t) if t else ""
    except Exception as e:
        print(f"Key ratios for the analysis tool skipped: {e}")
        return ""


# Alle LLM-Clients der Analyse-Tools (fuer Token-Zaehlung in der Evaluation)
ANALYSIS_CLIENTS = []


def _analysis_llm_config(llm_config):
    cfg = {k: v for k, v in llm_config.items() if k not in ("parallel_tool_calls", "tools", "functions")}
    return cfg


def _wrap_analysis_tool(func, llm_config):
    client = autogen.OpenAIWrapper(**_analysis_llm_config(llm_config))
    ANALYSIS_CLIENTS.append(client)

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        result = str(func(*args, **kwargs))
        if not result.startswith(PREFIX):
            return result  # z. B. Fehlermeldung: unveraendert durchreichen
        path = result[len(PREFIX):].strip()
        with open(path, encoding="utf-8") as f:
            instruction = f.read()
        ratio_block = _ratio_block(func, args, kwargs, instruction)
        if ratio_block and "KEY RATIOS for" not in instruction and "FIGURE IDS for" not in instruction:
            instruction += "\n\n" + ratio_block
            with open(path, "a", encoding="utf-8") as f:      # der Ordner zeigt, was das Modell bekam
                f.write("\n\n" + ratio_block)
        response = client.create(messages=[{"role": "system", "content": _AS.get("annual.analyst", ANALYST_SYSTEM)},
                                           {"role": "user", "content": instruction}], cache=None)
        text = (client.extract_text_or_completion_object(response) or [""])[0] or ""
        analysis_path = path[:-4] + "_analysis.txt" if path.endswith(".txt") else path + "_analysis.txt"
        with open(analysis_path, "w", encoding="utf-8") as f:
            f.write(text)
        if ratio_block.startswith("FIGURE IDS for") and "{{" in text:      # der Agent braucht die Werte hinter den Kennungen
            text += _ph.RESULT_NOTE + ratio_block.split("\n", 2)[-1]
        return (f"ANALYSIS RESULT (tool output, written from the 10-K text and financial tables in {path}; "
                f"also saved to {analysis_path}):\n\n{text}")

    return wrapper


def _ignore_unknown_kwargs(func):
    """Modelle erfinden gelegentlich Zusatzparameter (z. B. 'peer_tickers_placeholder'); das fuehrte zu einer
    Endlosschleife aus TypeErrors. Unbekannte Parameter werden ignoriert und im Ergebnis gemeldet."""
    allowed = set(inspect.signature(func).parameters)

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        dropped = [k for k in kwargs if k not in allowed]
        result = func(*args, **{k: v for k, v in kwargs.items() if k in allowed})
        return f"{result} (Ignored unknown parameters: {', '.join(dropped)})" if dropped else result

    return wrapper


def _consensus_tool():
    """Konsens-Tool; im Platzhalter-Modus mit Kennungen fuer Konsens, Kurs, Reverse DCF, Qualitaet und Liquiditaet."""
    @functools.wraps(get_consensus_and_liquidity)
    def wrapper(ticker_symbol, fyear):
        text = get_consensus_and_liquidity(ticker_symbol, fyear)
        if _placeholders_on() and not str(text).startswith("Consensus and liquidity data not available"):
            try:
                blk = _ph.outlook_block(ticker_symbol, fyear)
                if blk:
                    text += "\n\n" + blk
            except Exception as e:
                print(f"Consensus figure ids skipped: {e}")
        return text
    return wrapper


def make_agent_config(llm_config):
    ANALYSIS_CLIENTS.clear()
    reset_build_rounds()
    if _ph:
        _ph.reset()
    cfg = copy.deepcopy(library["Expert_Investor"])
    tools = []
    for t in cfg["toolkits"]:
        if t is ReportAnalysisUtils:
            for name in dir(ReportAnalysisUtils):
                if name.startswith("_") or not callable(getattr(ReportAnalysisUtils, name)):
                    continue
                f = getattr(ReportAnalysisUtils, name)
                tools.append(_wrap_analysis_tool(f, llm_config) if name in INSTRUCTION_TOOLS else f)
        elif t is ReportLabUtils.build_annual_report:
            tools.append(_ignore_unknown_kwargs(t))
        else:
            tools.append(t)
    cfg["toolkits"] = tools + [get_peer_candidates, _consensus_tool()]
    cfg["profile"] = _AS.get("annual.system", AGENT_SYSTEM)   # statt des generischen FinRobot-Rollentexts
    return cfg


ACCEPT_REPLY = ("Accept the report as it is: it has been built and fact-checked, and the evaluation allows exactly one "
                "revision round. Do not rebuild it again and do not ask further questions. Reply TERMINATE now.")
REVISE_REPLY = ("Do the self-check revision now: correct or remove the figures listed by the fact check and call "
                "build_annual_report exactly once more. Then reply TERMINATE.")


def _after_build_reply(recipient, messages=None, sender=None, config=None):
    """Nach dem Bau des Reports: Rueckfragen des Agenten beantworten statt leerer Auto-Antworten (sonst baut er
    endlos weiter). Vor dem ersten Bau und bei Tool-Aufrufen gilt das normale Verhalten."""
    msgs = messages or []
    last = msgs[-1] if msgs else {}
    if last.get("tool_calls") or last.get("function_call"):
        return False, None
    if str(last.get("content") or "").rstrip().rstrip("*.").endswith("TERMINATE"):
        return False, None  # Abbruch der normalen Pruefung ueberlassen (sonst Ping-Pong)
    builds = [str(m.get("content") or "") for m in msgs if "Annual report generated successfully" in str(m.get("content") or "")]
    if not builds:
        return False, None
    if len(builds) == 1 and "SELF-CHECK" in builds[-1]:
        return True, REVISE_REPLY
    return True, ACCEPT_REPLY


def build_agent(llm_config, max_rounds=30):
    agent = SingleAssistant(
        make_agent_config(llm_config),
        llm_config,
        max_consecutive_auto_reply=max_rounds,
        human_input_mode="NEVER",
        is_termination_msg=lambda x: str(x.get("content") or "").rstrip().rstrip("*.").endswith("TERMINATE"),
    )
    try:
        from autogen import Agent
        agent.user_proxy.register_reply([Agent, None], _after_build_reply, position=0)
    except Exception as e:  # aeltere autogen-Version: Standardverhalten
        print(f"Hinweis: Abschluss-Antwort nicht registriert ({e})")
    return agent


def foreign_issuer_note(company):
    """Hinweis fuer 20-F-Emittenten (ASML, TSMC ...): Formular, Abschnitte und Berichtswaehrung. Leer bei 10-K-Firmen."""
    try:
        from finrobot.data_source.fmp_utils import _find_10k
        form = _find_10k(company, "latest").get("form", "10-K")
    except Exception:
        return ""
    if not form.startswith(("20-F", "40-F")):
        return ""
    cur = ""
    try:
        import yfinance as yf
        info = yf.Ticker(company).info or {}
        fin, trd = info.get("financialCurrency"), info.get("currency")
        if fin and fin != trd:
            sym = {"EUR": "€", "TWD": "NT$", "USD": "$", "GBP": "£", "JPY": "¥", "CHF": "CHF "}.get(fin, fin + " ")
            cur = (f" Its financial statements are reported in {fin}, while the share (ADR) trades in {trd}: write all "
                   f"company amounts in {fin} with the symbol '{sym}' (e.g. '{sym}32.7 billion'), never as '$', and only "
                   f"use {trd} for the share price.")
    except Exception:
        pass
    return (f"- {company} is a foreign private issuer: its annual report is a Form {form}, not a 10-K. The '10-K' tools "
            f"return the matching {form} sections (Item 4 business, Item 3D risk factors, Item 5 operating and financial "
            f"review); refer to the filing as 'the {form}' and cite it as [1].{cur}\n")


def default_message(company, fyear, work_dir, peers=None):
    """Auftrag an den Report-Agenten aus der editierbaren Vorlage (annual.task) und den Reglern der Agents-Seite."""
    import re as _re
    if peers:
        peer_instruction = f"use these ticker symbols for the competitor analysis: {', '.join(peers)}."
    else:
        peer_instruction = ("before the competitor analysis, call get_peer_candidates. Pass extra_tickers with US-listed "
                            "companies that have a similar business model (e.g. listed competitors named in the 10-K). "
                            "Choose the 3 most comparable peers from the returned list, business model first, size "
                            "second; state briefly why.")
    note = foreign_issuer_note(company).strip()
    m = _re.search(r"Form (\d{2}-F)", note)
    form = m.group(1) if m else "10-K"
    w = int(_AS.param("annual.section_words", 400))
    s = int(_AS.param("annual.summary_words", 150))
    msg = _AS.get("annual.task", ANNUAL_TASK).format(
        company=company, fyear=fyear, form=form, work_dir=work_dir, peer_instruction=peer_instruction,
        foreign_issuer_note=note, section_words=f"{max(w - 50, 100)}-{w + 50}", summary_words=f"{max(s - 20, 60)}-{s + 30}")
    return msg + (_ph.TASK_NOTE if _placeholders_on() else "")
