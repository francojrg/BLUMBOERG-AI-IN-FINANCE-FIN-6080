# BLUMBÖRG

A personal research terminal for private investors. BLUMBÖRG tracks a stock portfolio, researches every holding from its SEC filings, and shows each week where a decision is needed. Every number in an AI-written text is checked against its source.

It runs locally on your own computer. Project for FIN 6080 AI in Finance (University of Mannheim, HWS 2026), built on the open-source framework [FinRobot](https://github.com/AI4Finance-Foundation/FinRobot). For academic purposes only, not investment advice.

![Agent brief with the action list](ai_in_finance/docs/img/04_agent_brief.png)

All screenshots show the demo portfolio that ships with the repository: the holdings of Valley Forge Capital Management, rebuilt from its 13F filings with synthetic transactions. They were taken in dark mode on 4 December 2026; the app follows the light or dark setting of your system.

## Why BLUMBÖRG

**The customer.** A private investor who holds 10 to 30 individual stocks and reads an annual report at least occasionally.

**The problem.** Personal investing is split across tools that do not know each other. A portfolio tracker (getquin, Parqet, Portseido, Finanzfluss Copilot) costs EUR 9 to 12 a month for analysing data that already sits in the broker's export, and it knows what you hold but not why. A research terminal such as Fiscal.ai (about EUR 20 a month) knows the company but not your position or your reasons. News is the same for every reader. Letters and filings of professional investors are scattered over fund websites and say nothing about your own holdings. A general chatbot has no portfolio, no memory of a thesis from one quarter to the next, and no check of the numbers it writes.

**The value proposition.** One app on your own computer that replaces the tracker subscription and adds research, news and fund ideas on top, all tied to the same portfolio:

- **Connected.** Every holding carries three to four investment theses. Quarterly results and headlines are checked against them, and a broken thesis lands in an action list.
- **Checkable.** Every number in an AI-written text is traced to its source and marked green, yellow or red.
- **Cheap and private.** About USD 0.50 a month in API fees for ten holdings, and portfolio data never leaves your computer.

BLUMBÖRG does not replace the database of a research terminal; it replaces the reading.

## What it does

| Layer | Functions | AI involved |
| --- | --- | --- |
| Portfolio | Imports weights, share counts or broker exports (Trade Republic, Scalable Capital, Smartbroker). Performance against a benchmark per year, dividends, ETF look-through, risk, stress tests and optimisation | None, pure Python |
| Research | Annual report analysis, a thesis tracker with one record per quarter, earnings reviews and previews, forecast model with an own price target, questions on any report | 13 agents in total, five of them in beta |
| News | Collects the news on every holding from Finnhub, Yahoo Finance, Google News and SEC 8-K filings, removes duplicates and rates each item for relevance, direction and materiality. Related items are linked into stories, and a weekly digest names the themes that run across the portfolio. A second agent searches for five to seven reads, podcasts and videos on your holdings, watchlist and interests from sources you do not follow yet | News tracker and reading picks agents |
| Funds | Holdings and quarterly trades of the funds you follow from their 13F filings, matched to your portfolio. Investor letters are stored locally and summarised | One model call per letter |
| Decision | Weekly brief, an action list in three levels (decide, read up, calm), a workbench to resolve a broken thesis, "since your last visit" | Brief and workbench agents |

The design rule: **Python fetches and computes every number, the language model writes and judges, and a fact check verifies the text.** In the app each number is marked green (number and context found in the sources), yellow (number only) or red (not found).

## Quick start (Windows, about 15 minutes)

1. Install [Python 3.11](https://www.python.org/downloads/release/python-3119/) and tick "Add python.exe to PATH". Python 3.12 or newer does not work.
2. Get the code:
   ```
   git clone https://github.com/francojrg/BLUMBOERG-AI-IN-FINANCE-FIN-6080.git
   ```
3. Double-click `ai_in_finance\setup.bat`. It creates the Python environment and installs the packages (once, 5 to 10 minutes).
4. Double-click `ai_in_finance\Start BLUMBÖRG.bat`. The app opens in the browser at http://localhost:8501.

### Look around first (no keys, no costs)

The repository ships with the research of the demo portfolio as of 4 December 2026 in `ai_in_finance/demo_data/`. On the first start the app copies it into place, so every page is filled before you enter a key: the agent brief, the portfolio pages, ten company pages with their reports, the news and the 13F data of the funds. Open any page from the menu.

Prices, news and reports stay at that date until you refresh them. **Update market data** reloads the free data. A run under **Setup and automation** brings the reports up to date; it needs the keys below and creates only what is missing or outdated.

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

**Company page.** Eight tabs per company: Overview, Theses, Earnings, KPIs, News, Ratings & Forecast, Valuation & Peers, Downloads. The overview shows the latest results, the key takeaways and the reasons behind the current status. Reports are listed with their latest version; earlier runs are kept under "Earlier versions". Each quarter record is also available as a one-page PDF in the same list, set from the stored record without a model call. A rebuilt annual report sets new theses: quarter records written before it count as missing and are reviewed again, the earnings review is built only with exactly the current theses, and the page marks a review that still rates earlier ones.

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

**Report archive.** Every report in one library. Open one and ask questions about it; answers cite the report.

![Report archive](ai_in_finance/docs/img/14_report_archive.png)

## How reliable is it?

Three variants wrote the same annual report for Amazon, Alphabet and Mastercard (fiscal year 2025, Claude Haiku 5.5).

| Variant | Numbers found in the sources |
| --- | --- |
| Plain prompt without tools | 74.6% |
| Agent with tools | 93.5% |
| Agent with one round of self-correction | 99.8% |

The check itself was tested with deliberately falsified numbers: it accepts 23% of them with the context match switched on (39% without). "Found in the sources" therefore means traceable, not proven correct.

Further tests, each with method and full tables in [`ai_in_finance/docs/EVIDENCE.md`](ai_in_finance/docs/EVIDENCE.md):

- **Auditor for whole sentences.** A separate script judges each sentence of a report against the sources and must prove its verdict with a verbatim quote, which code then verifies. On 240 sentences from the six evaluation reports it supports 106 of 206 factual sentences, rejects 46 of 49 deliberately falsified ones and found one wrong ratio that the number check had missed. The 51% is a lower bound, not an error rate (section 9).
- **Calculated figures.** A number the model computes itself (a margin, a growth rate) cannot be found in a source. Since 7 December every number without a source carries a red star in the PDF, and the model must write its calculation behind the figure so that Python can redo it. In the seven reports rebuilt that day (two annual reports and five earnings reviews) the model wrote 86 formulas: 81 reproduce the figure, 3 could not be read, and 2 were flagged because the model had written a sum of 3,763 as 3,800. 45 further figures without a source carry no formula.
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

The table describes steady use: one annual report per company and year, one review per quarter. Development costs more, because reports are rebuilt after every change: by 7 December the app's cost log shows USD 4.18 for December 2026. The figures come from the pipeline logs and hold for this one model; a run on a second, larger model cost USD 3.10. Costs grow in proportion to the number of holdings, since every step runs per company or per portfolio.

Two models follow from this. As an open-source tool with the user's own API key, BLUMBÖRG is free apart from usage. As a hosted service at EUR 5 to 10 a month, the model cost would stay under 10% of revenue. The hosted option rests on two untested assumptions: that users would pay, and that market data can be licensed, because Yahoo Finance data is meant for personal use.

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
│   │   └── ...                        further agents and data modules
│   ├── scripts                        command-line runs: pipeline, evaluation, tests
│   ├── portfolios                     sample portfolios (own broker exports stay local)
│   ├── demo_data                      state of the demo portfolio, copied into place on a fresh installation
│   ├── reports                        agent output per company (PDF, text, fact check), archive
│   ├── eval                           evaluation results for the report
│   ├── forecasts                      output of the weekly forecaster (out of the automatic run; on demand as "Short-term view")
│   ├── notebooks                      one notebook per agent
│   ├── notes                          logs of the first runs of the original FinRobot
│   ├── docs
│   │   └── img                        screenshots used in this file
│   ├── setup.bat                      creates the environment and installs the packages
│   ├── Start BLUMBÖRG.bat             starts the app
│   ├── INSTALLATION.md                installation and first run (German)
│   ├── ANLEITUNG_APP.md               user guide (German)
│   └── PROJEKTKARTE.md                where everything is in the code (German)
└── finrobot_autogen                   FinRobot library, with own extensions
    └── finrobot
        ├── functional
        │   ├── fact_check.py          fact check
        │   └── outlook.py             consensus, reverse DCF, quality scores
        └── data_source
            └── edgar_sections.py      10-K and 10-Q sections from SEC EDGAR
```

Not in the repository: API keys, own portfolios and everything under `ai_in_finance/research/` (app state, costs, portfolio data, investor letters). The demo data is the one exception: it holds the demo portfolio only and is rebuilt with `python ai_in_finance/scripts/build_demo_data.py`, which refuses to run while another portfolio is active.

## What comes from where

- **FinRobot** (AI4Finance Foundation, Apache 2.0): the agent framework in `finrobot_autogen/` and the starting point for the annual report agent. Files changed for this project are marked in the code.
- **Own work:** everything in `ai_in_finance/`, the fact check and the SEC EDGAR access in `finrobot_autogen/`.
- **Data:** SEC EDGAR (10-K, 10-Q, 8-K, 13F), Yahoo Finance, Finnhub, Google News, and the websites of the funds for their letters. **Language model:** Claude Haiku 5.5 via OpenRouter by default; the model can be changed per agent in the app.

Reference: Yang, H. et al. (2024): FinRobot: An Open-Source AI Agent Platform for Financial Applications using Large Language Models. arXiv:2405.14767.
