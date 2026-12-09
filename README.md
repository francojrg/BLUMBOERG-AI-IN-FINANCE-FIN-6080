# BLUMBÖRG

An AI-assisted portfolio management toolkit for private investors. BLUMBÖRG tracks a stock portfolio, researches every holding from its SEC filings, and shows each week where a decision is needed. Every number in an AI-written text is checked against its source.

It runs locally on your own computer. Project for FIN 6080 AI in Finance (University of Mannheim, HWS 2026), built on the open-source framework [FinRobot](https://github.com/AI4Finance-Foundation/FinRobot). For academic purposes only, not investment advice.

![Agent brief with the action list](ai_in_finance/docs/img/04_agent_brief.png)

All screenshots show the demo portfolio that ships with the repository: the holdings of Valley Forge Capital Management, rebuilt from its 13F filings with synthetic transactions. They were taken in dark mode on 9 December 2026 on a fresh installation without keys, as described under "Look around first" (the analysis setup on 4 December); the app follows the light or dark setting of your system.

## Why BLUMBÖRG

**The customer.** A private investor who holds 10 to 30 individual stocks and reads an annual report at least occasionally.

**The problem.** Personal investing is split across tools that do not know each other. A portfolio tracker (getquin EUR 9.99, Parqet EUR 11.99 a month) analyses data that already sits in the broker's export, and it knows what you hold but not why. A research tool such as Fiscal.ai (USD 49 a month for filings, statements and screens) knows the company but not your position or your reasons. Searchable investor letters cost extra (Buyside Digest, USD 30 a month). News is the same for every reader. Your broker app shows no benchmark and no review of your own trades. A general chatbot has no portfolio, no memory of a thesis from one quarter to the next, and no check of the numbers it writes.

**The value proposition.** One app on your own computer that replaces the tracker subscription and adds research, news and fund ideas on top, all tied to the same portfolio:

- **Connected.** Every holding carries three to four investment theses. Quarterly results and headlines are checked against them, and a broken thesis lands in an action list.
- **Checkable.** Every number in an AI-written text is either traced to its source or marked for a closer look.
- **It reviews your own decisions.** Every buy and sell is compared with what the same money would have earned in the index.
- **A second opinion, not an autopilot.** The app places no trades; a thesis can be challenged, revised or dropped in a workbench.
- **Cheap, private and yours.** About USD 0.50 a month in API fees for ten holdings with your own key, no advertising, portfolio data never leaves your computer, and every prompt can be adapted (see Customisation).

BLUMBÖRG does not replace the database of a research terminal; it replaces the reading.

## What it does

| Layer | Functions | AI involved |
| --- | --- | --- |
| Portfolio | Imports weights, share counts or broker exports (Trade Republic, Scalable Capital, Smartbroker). Performance against a benchmark per year, dividends, ETF look-through, risk, stress tests and optimisation | None, pure Python |
| Research | For companies that file with the SEC (US stocks and ADRs such as ASML and TSMC): annual report analysis, a thesis tracker with one record per quarter, earnings reviews and previews, forecast model with an own price target, questions on any report | 13 agents in total, five of them in beta |
| News | Collects the news on every holding from Finnhub, Yahoo Finance, Google News and SEC 8-K filings, removes duplicates and rates each item for relevance, direction and materiality. Related items are linked into stories, and a weekly digest names the themes that run across the portfolio. A second agent searches for five to seven reads, podcasts and videos on your holdings, watchlist and interests from sources you do not follow yet | News tracker and reading picks agents |
| Funds | Holdings and quarterly trades of the funds you follow from their 13F filings, matched to your portfolio. Investor letters are stored locally and summarised | One model call per letter |
| Decision | Weekly brief, an action list in three levels (decide, read up, calm), a workbench to resolve a broken thesis, "since your last visit" | Brief and workbench agents |

The design rule: **Python fetches and computes every number, the language model writes and judges, and Python checks every number in the text against the sources.** In the annual report the model no longer types figures that Python already holds: it writes an id such as `{{revenue.FY2025}}` and Python inserts the value; the PDF lists every inserted figure with its source. In the app each number is marked blue (inserted by Python), green (number and context found in the sources), yellow (number only), orange (calculated by the model, formula checked), pale green (found only in the SEC's XBRL data) or red (not found).

## Customisation

- **What the app reads:** several portfolios (including the demo), the benchmark (MSCI ACWI or FTSE All-World), the watchlist, news and research sources ("Manage sources" on the News page), the funds to follow, and the schedule of the automatic run.
- **How the agents write:** on the **Agents** page every prompt of the 13 AI functions can be edited, including a shared investor profile and shared rules, with a version history of the last 20 versions and a reset. Each agent has its own parameters (for example words per section, position caps, figure placeholders on or off) and its own model.
- Edits are stored locally in `ai_in_finance/research/agent_settings.json` and override the defaults in the code, which stay unchanged. Templates are checked on saving so that a broken placeholder cannot crash an agent. The fact check cannot be switched off.

## Quick start (about 15 minutes)

1. Install [Python 3.11](https://www.python.org/downloads/release/python-3119/) and tick "Add python.exe to PATH". Python 3.12 or newer does not work.
2. Get the code (or **Code → Download ZIP** on GitHub and unpack it):
   ```
   git clone https://github.com/francojrg/BLUMBOERG-AI-IN-FINANCE-FIN-6080.git
   ```
3. Double-click `ai_in_finance\setup.bat`. It creates the Python environment and installs the packages (once, 5 to 10 minutes).
4. Double-click `ai_in_finance\Start BLUMBÖRG.bat`. The app opens in the browser at http://localhost:8501.

**macOS or Linux:** the same steps in a terminal, run from the repository folder with Python 3.11:
```
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r ai_in_finance/requirements-app.txt
python -c "import site,os;p=[s for s in site.getsitepackages() if s.endswith('site-packages')][0];open(os.path.join(p,'finrobot_local.pth'),'w').write(os.path.abspath('finrobot_autogen'))"
cp finrobot_autogen/config_api_keys_sample finrobot_autogen/config_api_keys; echo "[]" > finrobot_autogen/OAI_CONFIG_LIST
streamlit run ai_in_finance/app/app.py
```

### Look around first (no keys, no costs)

The repository ships with the research of the demo portfolio as of 4 December 2026 in `ai_in_finance/demo_data/`. On the first start the app copies it into place, so every page is filled before you enter a key: the agent brief, the portfolio pages, the company pages of the ten holdings, the news and the 13F data of the funds. Open any page from the menu.

The reports themselves are part of the repository (`ai_in_finance/reports/`), the newest from 9 December. The **Report archive** holds about 50 annual reports and earnings reviews of 25 companies (15 of them outside the demo portfolio, also under **Company research → All**), 40 quarter records, the votes of the investment committee and the weekly brief, each as PDF and with the fact check; earlier versions are kept. Reports of your own portfolios stay on your computer and never go to the repository.

Without a key everything can be read; questions about a report, the Audit and new runs need the OpenRouter key. Prices and news stay at their date until you press **Update market data**, which reloads the free data. A run under **Setup and automation** brings the reports up to date; it needs the keys below and creates only what is missing or outdated.

### Step 1: enter three keys

On first start the app opens on **Settings** with a setup guide. Each card has links to create the key, a **Save** and a **Test** button.

![Setup guide on the Settings page](ai_in_finance/docs/img/01_setup_keys.png)

| Key | Cost | Used for |
| --- | --- | --- |
| OpenRouter (required) | Prepaid from USD 5 | The language model of all agents |
| SEC user agent (required) | Free, no account: your name and e-mail | Downloads from SEC EDGAR |
| Finnhub (recommended) | Free | Company news and peer suggestions |

Keys stay on your computer in `finrobot_autogen/config_api_keys` and `OAI_CONFIG_LIST`. Both files are excluded from Git. Set a spending limit on the OpenRouter key.

### Step 2: follow the checklist

The **Agent brief** page shows what is still missing and leads to the next step.

![Setup checklist on the Agent brief page](ai_in_finance/docs/img/02_setup_checklist.png)

### Step 3: start the first analysis

Go to **Setup and automation** and choose the portfolio **DEMO · Valley Forge (13F)**. For your own portfolio, download the transaction history from your broker as a CSV file and upload it there; exports from Trade Republic, Scalable Capital and Smartbroker are recognised. Press **Create plan**, check the cost estimate, then **Start analysis**. The run continues in the background. A full first run of the demo portfolio takes 1 to 1.5 hours and costs about USD 1 to 3; reports that already exist are not created again.

![Start analysis](ai_in_finance/docs/img/03_start_analysis.png)

### Step 4: read the result

The **Agent brief** shows what changed since your last visit and which positions need action. A click on a tile opens the reasons and leads to the thesis workbench, the portfolio analysis or the company page.

The button **Update market data** at the top of every page reloads prices, analyst data, the calendar, news feeds and fund filings and recalculates the portfolio. It uses free sources only and causes no AI costs.

A detailed guide in German is in [`ai_in_finance/INSTALLATION.md`](ai_in_finance/INSTALLATION.md) and [`ai_in_finance/ANLEITUNG_APP.md`](ai_in_finance/ANLEITUNG_APP.md).

## Tour

**Portfolio.** Value, gains and return against the benchmark, a heat map of the positions for several periods, the allocation and a watchlist.

![Portfolio page](ai_in_finance/docs/img/05_portfolio.png)

**Portfolio analysis, tab "Performance and decisions".** Return against the benchmark, performance per year split into price gains, dividends, realised gains, fees and taxes, the contribution of each position, and what the portfolio would be worth if nothing had ever been sold.

![Portfolio analysis: performance and decisions](ai_in_finance/docs/img/06_portfolio_analysis.png)

**Portfolio analysis, tab "Risk and optimisation".** Risk figures against two indices, stress tests on historical periods, and optimised weights with a walk-forward backtest.

![Portfolio analysis: risk and optimisation](ai_in_finance/docs/img/07_portfolio_risk.png)

**Company research.** One tile per holding with its status and the share of numbers verified in the latest report.

![Company research](ai_in_finance/docs/img/08_company_research.png)

**Company page.** Eight sections per company, chosen from tiles: Overview, Theses, Earnings, KPIs, News, Ratings & Forecast, Valuation & Peers, Downloads. The overview shows the latest results, the key takeaways and the reasons behind the current status. Reports are listed with their latest version; earlier runs are kept under "Earlier versions". Each quarter record is also available as a one-page PDF in the same list, set from the stored record without a model call. A rebuilt annual report sets new theses: quarter records written before it count as missing and are reviewed again, the earnings review is built only with exactly the current theses, and the page marks a review that still rates earlier ones.

![Company page: overview](ai_in_finance/docs/img/09_company_page.png)

**Theses.** The investment theses from the annual report with their status per quarter. The thesis tracker turns each thesis into measurable milestones and reviews every quarter on its own. A broken or weakened thesis can be resolved with an agent in the thesis workbench.

![Company page: theses](ai_in_finance/docs/img/10_company_theses.png)

**News.** The rated news for this company from the news desk, grouped by the thesis it supports or challenges, then analyst actions, then the rest. Each line is the app's own one-sentence finding with a link to the source and the share price move against the market on that day.

**Ratings & Forecast.** Analyst consensus from Yahoo Finance, the funds that hold the stock, the vote of the investment committee, and a forecast model with three scenarios and an own price target.

![Company page: ratings and forecast](ai_in_finance/docs/img/11_company_ratings.png)

**Valuation & Peers.** A reverse DCF with sliders shows which growth the current price assumes. Below it are the financial quality scores and the peer comparison: margins, growth, returns and multiples over four years against the peers that the Annual Report agent chose and justified.

**Funds.** The funds on your list with their holdings from the latest 13F filing and their trades of the last quarter, sorted by fund. Two tables connect them to your portfolio: which funds own your stocks, and which stocks several funds own that you do not. Investor letters are downloaded from the funds' own websites, stored on your computer and summarised by the model; the app shows its own summary and a link to the source.

![Funds](ai_in_finance/docs/img/12_funds.png)

**News.** The news desk of the app, curated by AI. At the top are the themes that connect several holdings. Below, an agent picks the reads, podcasts and videos worth your time and says in one sentence why; it can only choose from real candidates and never invents a link. Next to it are the newest posts of the bank research and podcast sources you follow. The lower part shows the rated headlines per holding with the price reaction against the index and the running stories.

![News](ai_in_finance/docs/img/13_news.png)

**Report archive.** Every report in one library: annual reports, earnings reviews, quarter records, investor letters and the weekly brief, filterable by type and by "In my portfolio". Reports can be read as PDF or With fact check: blue figures inserted by Python, green found, yellow other context, orange the model's own calculation, pale green found only in the SEC's XBRL data, red not found; hover for source, passage or formula. Annual reports also offer Audit (beta), a sentence-by-sentence check with verbatim quotes for about USD 0.06 to 0.10, where you mark each verdict right or wrong. Open one and ask questions about it; answers cite the report.

![Report archive](ai_in_finance/docs/img/14_report_archive.png)

## How reliable is it?

Three variants wrote the same annual report for Amazon, Alphabet and Mastercard (fiscal year 2025, Claude Haiku 5.5).

| Variant | Numbers found in the sources |
| --- | --- |
| Plain prompt without tools | 74.6% |
| Agent with tools | 93.5% |
| Agent with one round of self-correction | 99.8% |

The check itself was tested with deliberately falsified numbers. On the six reports it was tuned on, requiring a fitting word near the number cut the false numbers it accepts from 39% to 23%. On a report it was not tuned on (Mastercard, 8 December), 41% of falsified percentages still passed, because more source tables offer more chance matches; extending the word rule to amounts cut accepted false amounts from 29% to 8%. "Found in the sources" therefore means traceable, not proven correct.

| Risk | Safeguard (runs in every annual report) | Test | Result |
| --- | --- | --- | --- |
| Number mistyped | Python inserts the figures it holds (placeholders, on by default) | 3 live runs (Mastercard, TSMC, ASML) | 254 of 587 numbers inserted by Python (43%); no figure with an id typed by the model. First run on a new company (FICO): 71 inserted, none typed |
| Number from the wrong year | Period check | 274 figures swapped for the prior year's value | 261 caught (95%); covers about 1 figure in 9 |
| Own calculation wrong | The model writes the formula, Python recomputes it | 9 reports | 100 of 102 formulas right; a formula for about 7 in 10 computed figures |

The fact check runs in all agents (annual report, earnings review, quarter records, brief, news digest, portfolio review, preview, chat answers). The period check and the placeholders run in the annual report only. `Test alles.bat` (`scripts/check_all.py`) repeats the offline checks on the stored reports without costs.

Further tests, each with method and full tables in [`ai_in_finance/docs/EVIDENCE.md`](ai_in_finance/docs/EVIDENCE.md):

- **Auditor for whole sentences.** On request (button "Audit this report" in the report archive, about USD 0.06 to 0.10 per annual report) a second model call judges each sentence of a report against the sources and must prove its verdict with a verbatim quote, which code then verifies. On 240 sentences from the six evaluation reports it supports 106 of 206 factual sentences, rejects 46 of 49 deliberately falsified ones and found one wrong ratio that the number check had missed. The 51% is a lower bound, not an error rate (section 9).
- **Calculated figures.** A number the model computes itself (a margin, a growth rate) cannot be found in a source. The model writes its calculation behind the figure; Python redoes it and then moves the formula out of the text. In the PDF the figure keeps an orange star with a row number (red if the calculation is wrong), and the appendix table "Figures calculated by the model" lists the formula with Python's result. Yellow stars mark numbers found only in a different context, red stars numbers not found. In nine reports of 7 and 8 December the model wrote 102 formulas: 100 reproduce the figure and 2 could not be read; 44 further calculated figures carry no formula (section 10).
- **Figure placeholders and period check.** Method, the swap test and the three live runs are in sections 13 and 14. Every number of the evaluation reports with its source passage is in `ai_in_finance/eval/claims_evaluation_3_1.csv`.
- **Checking the check.** `scripts/verify_flow.py <TICKER>` replays one report from its stored files without a model call: source files with time stamps, revenue recomputed from the raw Yahoo line, the fact check, a falsification test and the formulas. Run on the Mastercard report of 8 December, it exposed the weakness above, which led to the word rule for amounts and a rule against conflicting metric words such as operating versus EBITDA margin (section 15).
- **Manual sample.** 50 numbers from the six evaluation reports are prepared for a hand check in `ai_in_finance/eval/manual_review_50.xlsx`. A pre-check by the AI assistant sits in separate columns; the author's own verdicts go in column J.
- **Real broker data.** The importer was run on exports from Trade Republic, Scalable Capital and Smartbroker.
- **Outside benchmark.** Anthropic's equity research plugin analysed Alphabet from the same filings; 43 key numbers were compared. Both reach the same conclusions; the comparison exposed two errors and one gap in BLUMBÖRG.
- **Fund data.** Akre Capital's 13F for the third quarter of 2026 matches a second source in all 20 positions. A ticker check on 257 positions found 4 wrong and 20 missing tickers, which are corrected.
- **Operation.** Two unattended runs for the ten demo holdings on 4 December produced 32 of 33 planned quarter records for USD 0.21.

How AI output was checked and corrected while the app was built is logged in [`ai_in_finance/docs/AI_WORKFLOW_LOG.md`](ai_in_finance/docs/AI_WORKFLOW_LOG.md).

Known limits:

- 13F filings cover US-listed long positions only and are filed up to 45 days after the quarter ends. They show a fund's positions at quarter end, not its portfolio today.
- The forecast model gives no own price target for companies that report in one currency and trade in another (for example ASML and TSMC).
- A summary of an investor letter is the model's reading of the manager's opinion. Companies it names are kept only if the name appears in the letter text.
- A long report can hit the model's output limit. The app then asks for the missing parts. On 7 December one annual report was saved without its theses before that check covered them; an annual report without theses is now rejected.
- A rebuilt annual report sets new theses. Until the quarter records and the earnings review have run again, the company page shows the new theses without a status and says so.
- Statement figures, prices and consensus come from Yahoo Finance, a secondary source. A match in the fact check shows agreement with Yahoo or with the app's own calculation (reverse DCF, quality scores), not with the filing. The SEC's XBRL data is used for quarterly history and, since 9 December, to re-check red figures: an amount the fact check cannot find in the agent's sources is looked up in the company's XBRL filing data and, if found there, shown pale green with its tag. Percentages are not in XBRL and stay red.
- Research covers companies with SEC filings only, which excludes most European stocks.
- Prompts and the reading of answers are tuned to Claude Haiku 5.5; a run with a second model failed in 12 of 14 steps.
- Features marked Beta in the app were not part of the evaluation.

## Business model and running costs

The portfolio layer costs nothing to run. The research layer uses Claude Haiku 5.5 through OpenRouter; all data comes from free sources.

| Item | Cost per run | Runs per year, 10 holdings | Cost per month |
| --- | --- | --- | --- |
| Annual report | USD 0.10 | 10 | USD 0.08 |
| Earnings review | USD 0.04 | 40 | USD 0.13 |
| Quarter record (thesis status) | under USD 0.01 | 40 | USD 0.01 |
| News, portfolio review and brief | USD 0.06 | 52 | USD 0.26 |
| **Total** | | | **about USD 0.50** |

The table describes steady use: one annual report per company and year, one review per quarter. The figures are as billed by OpenRouter and hold for this one model; costs grow in proportion to the number of holdings. With figure placeholders an annual report costs about USD 0.12 to 0.14. The cost of every call is shown on the app's **Log** page.

**Business model: open source with "bring your own key".** The user enters an own OpenRouter key and pays the model provider directly, about USD 0.50 a month for ten holdings, with no subscription to forget. A hosted version billing usage at twice the model cost (about EUR 1 a month for ten holdings) would also have to pay for licensed market data, because Yahoo Finance data is meant for personal use; at that price it could not, so open source is the base case. First users would come from student investment clubs and FinTwit communities on X.

## Repository layout

```
BLUMBOERG-AI-IN-FINANCE-FIN-6080
├── README.md                          this file
├── LICENSE, NOTICE                    Apache 2.0 licence of FinRobot
├── setup.py                           installs the finrobot package
├── ai_in_finance                      the project
│   ├── app                            Streamlit app
│   │   ├── app.py                     pages, navigation, settings
│   │   ├── home_view.py               agent brief
│   │   ├── portfolio_view.py          portfolio and portfolio analysis
│   │   ├── company_view.py            company page
│   │   ├── news_view.py               news page
│   │   └── brief_view.py              weekly brief
│   ├── lib                            agents, data access, calculations
│   │   ├── pipeline.py                decides what is due and runs the agents in order
│   │   ├── report_agent.py            annual report agent
│   │   ├── thesis_tracker.py          thesis book and quarter records
│   │   ├── quarter_pdf.py             one-page PDF per quarter record (no model call)
│   │   ├── earnings_reviewer_multi.py earnings review over several quarters
│   │   ├── news_tracker.py            news rating, stories, weekly digest
│   │   ├── reads.py                   curated reads, podcasts and videos
│   │   ├── brief_agent.py             weekly brief and action list
│   │   ├── thesis_workbench.py        resolve a weakened or broken thesis
│   │   ├── forward_model.py           forecast model and own price target
│   │   ├── funds.py                   13F filings and investor letters
│   │   ├── transactions.py            broker exports to one format
│   │   ├── performance.py             returns, contributions, decisions
│   │   ├── portfolio_engine.py        risk, optimisation, backtest
│   │   ├── placeholders.py            figure ids, insertion by Python, provenance list
│   │   ├── ratios.py                  key ratios computed in Python, period check
│   │   ├── auditor.py                 sentence-by-sentence audit with verbatim quotes (on request)
│   │   ├── xbrl_check.py              second look-up of red amounts in the SEC's XBRL data
│   │   ├── html_site.py               fact-check pages: every number coloured, source on hover
│   │   ├── company_data.py            report archive and company dashboards
│   │   ├── agent_settings.py          prompts, parameters and model per agent (Agents page)
│   │   └── ...                        further agents and data modules
│   ├── scripts                        command-line runs: pipeline, evaluation, tests (check_all.py, verify_flow.py, factcheck_fpr.py, audit_reports.py, build_demo_data.py, make_screenshots.py)
│   ├── portfolios                     sample portfolios (own broker exports stay local)
│   ├── demo_data                      state of the demo portfolio, copied into place on a fresh installation
│   ├── reports                        agent output per company (PDF, text, fact check), archive
│   ├── eval                           evaluation results for the report (claims_evaluation_3_1.csv, fpr_results.csv, audit/, manual_review_50.xlsx)
│   ├── forecasts                      output of the weekly forecaster (out of the automatic run; on demand as "Short-term view")
│   ├── notebooks                      one notebook per agent
│   ├── notes                          logs of the first runs of the original FinRobot
│   ├── docs
│   │   ├── EVIDENCE.md                every measurement with method and full tables
│   │   ├── AI_WORKFLOW_LOG.md         how AI output was checked and corrected (29 cases)
│   │   └── img                        screenshots used in this file
│   ├── setup.bat                      creates the environment and installs the packages
│   ├── Start BLUMBÖRG.bat             starts the app
│   ├── Test alles.bat                 all offline checks, no costs
│   ├── INSTALLATION.md                installation and first run (German)
│   ├── ANLEITUNG_APP.md               user guide (German)
│   └── PROJEKTKARTE.md                where everything is in the code (German)
└── finrobot_autogen                   FinRobot library, with own extensions
    └── finrobot
        ├── functional
        │   ├── fact_check.py          fact check (number search, context rule, formula check)
        │   ├── reportlab.py           annual report PDF (modified)
        │   └── outlook.py             consensus, reverse DCF, quality scores
        └── data_source
            └── edgar_sections.py      10-K and 10-Q sections from SEC EDGAR
```

Not in the repository: API keys, own portfolios and everything under `ai_in_finance/research/` (app state, costs, portfolio data, investor letters). The demo data is the one exception: it holds the demo portfolio only and is rebuilt with `python ai_in_finance/scripts/build_demo_data.py`, which refuses to run while another portfolio is active.

## What comes from where

- **FinRobot** (AI4Finance Foundation, Apache 2.0): the agent framework in `finrobot_autogen/` (roles, tool registration, AutoGen workflows, unchanged) and the starting point for the annual report agent. The app loads 26 of its 47 Python files, 4 of them added and 8 modified; changes are marked in the code ("Angepasst").
- **Own work:** everything in `ai_in_finance/`, the fact check and the SEC EDGAR access in `finrobot_autogen/`.
- **Data:** SEC EDGAR (10-K, 10-Q, 8-K, 13F), Yahoo Finance, Finnhub, Google News, and the websites of the funds for their letters. **Language model:** Claude Haiku 5.5 via OpenRouter (`anthropic/claude-haiku-5.5`) by default; the model can be changed per agent in the app, but only this one is tested end to end.

Reference: Yang, H. et al. (2024): FinRobot: An Open-Source AI Agent Platform for Financial Applications using Large Language Models. arXiv:2405.14767.
