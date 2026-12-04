# BLUMBÖRG

A personal research terminal for private investors. BLUMBÖRG tracks a stock portfolio, researches every holding from its SEC filings, and shows each week where a decision is needed. Every number in an AI-written text is checked against its source.

It runs locally on your own computer. Project for FIN 6080 AI in Finance (University of Mannheim, HWS 2026), built on the open-source framework [FinRobot](https://github.com/AI4Finance-Foundation/FinRobot). For academic purposes only, not investment advice.

![Agent brief with the action list](ai_in_finance/docs/img/04_agent_brief.png)

All screenshots show the demo portfolio that ships with the repository: the holdings of Valley Forge Capital Management, rebuilt from its 13F filings with synthetic transactions. They were taken in dark mode on 4 December 2026; the app follows the light or dark setting of your system.

## What it does

| Layer | Functions | AI involved |
| --- | --- | --- |
| Portfolio | Imports weights, share counts or broker exports (Trade Republic, Scalable Capital, Smartbroker). Performance against a benchmark per year, dividends, ETF look-through, risk, stress tests and optimisation | None, pure Python |
| Research | Annual report analysis, a thesis tracker with one record per quarter, earnings reviews and previews, news tracker, forecast model with an own price target, questions on any report | 13 agents, five of them in beta |
| Funds | Holdings and quarterly trades of the funds you follow from their 13F filings, matched to your portfolio. Investor letters are stored locally and summarised | One model call per letter |
| Decision | Weekly brief, an action list in three levels (decide, read up, calm), a workbench to resolve a broken thesis, "since your last visit" | Brief and workbench agents |

The design rule: **Python fetches and computes every number, the language model writes and judges, and a fact check verifies the text.** In the app each number is marked green (number and context found in the sources), yellow (number only) or red (not found).

## Quick start (Windows, about 15 minutes)

1. Install [Python 3.11](https://www.python.org/downloads/release/python-3119/) and tick "Add python.exe to PATH". Python 3.12 or newer does not work.
2. Get the code:
   ```
   git clone https://github.com/francojrg/BLUMB-RG---AI-IN-FINANCE-FIN-6080.git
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

Go to **Setup and automation**. Choose the portfolio **DEMO · Valley Forge (13F)** or upload your own file, press **Create plan**, check the cost estimate, then **Start analysis**. The run continues in the background. A full first run of the demo portfolio takes 1 to 1.5 hours and costs about USD 1 to 3; reports that already exist are not created again.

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

**Company page.** Six tabs per company: Overview, Theses, Earnings, KPIs, Ratings & Forecast, Downloads. The overview shows the latest results, the key takeaways and the reasons behind the current status.

![Company page: overview](ai_in_finance/docs/img/09_company_page.png)

**Theses.** The investment theses from the annual report with their status per quarter. The thesis tracker turns each thesis into measurable milestones and reviews every quarter on its own. A broken or weakened thesis can be resolved with an agent in the thesis workbench.

![Company page: theses](ai_in_finance/docs/img/10_company_theses.png)

**Ratings & Forecast.** Analyst consensus from Yahoo Finance, the funds that hold the stock, the vote of the investment committee, and a forecast model with three scenarios and an own price target.

![Company page: ratings and forecast](ai_in_finance/docs/img/11_company_ratings.png)

**Funds.** The funds on your list with their holdings from the latest 13F filing and their trades of the last quarter, sorted by fund. Two tables connect them to your portfolio: which funds own your stocks, and which stocks several funds own that you do not. Investor letters are downloaded from the funds' own websites, stored on your computer and summarised by the model; the app shows its own summary and a link to the source.

![Funds](ai_in_finance/docs/img/12_funds.png)

**News.** Themes across the holdings, reads picked by an agent, bank research, podcasts and videos, and the rated news per holding.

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

The check itself was tested with deliberately falsified numbers: it accepts 23% of them with the context match switched on (39% without). "Found in the sources" therefore means traceable, not proven correct. Details are in [`ai_in_finance/eval/`](ai_in_finance/eval/).

Known limits:

- 13F filings cover US-listed long positions only and are filed up to 45 days after the quarter ends. They show a fund's positions at quarter end, not its portfolio today.
- The forecast model gives no own price target for companies that report in one currency and trade in another (for example ASML and TSMC).
- A summary of an investor letter is the model's reading of the manager's opinion. Companies it names are kept only if the name appears in the letter text.
- Features marked Beta in the app were not part of the evaluation.

## Repository layout

```
README.md             this file
LICENSE, NOTICE       Apache 2.0 licence of FinRobot
setup.py              installs the finrobot package
ai_in_finance/        the project
  app/                Streamlit app (pages and components)
  lib/                agents, data access, calculations, pipeline
  scripts/            command-line runs: pipeline, evaluation, tests
  portfolios/         sample portfolios (own broker exports stay local)
  reports/            agent output per company (PDF, text, fact check), archive
  eval/               evaluation results for the report
  forecasts/          output of the retired weekly forecaster (kept as evidence)
  notebooks/          one notebook per agent
  notes/              logs of the first runs of the original FinRobot
  docs/img/           screenshots used in this file
  demo_data/          state of the demo portfolio, copied into place on a fresh installation
  *.bat               setup, start and test by double-click
  INSTALLATION.md     installation and first run (German)
  ANLEITUNG_APP.md    user guide (German)
  PROJEKTKARTE.md     where everything is in the code (German)
finrobot_autogen/     FinRobot library, with own extensions
  finrobot/functional/fact_check.py     fact check
  finrobot/functional/outlook.py        consensus, reverse DCF, quality scores
  finrobot/data_source/edgar_sections.py  10-K and 10-Q sections from SEC EDGAR
```

Not in the repository: API keys, own portfolios and everything under `ai_in_finance/research/` (app state, costs, portfolio data, investor letters). The demo data is the one exception: it holds the demo portfolio only and is rebuilt with `python ai_in_finance/scripts/build_demo_data.py`, which refuses to run while another portfolio is active.

## What comes from where

- **FinRobot** (AI4Finance Foundation, Apache 2.0): the agent framework in `finrobot_autogen/` and the starting point for the annual report agent. Files changed for this project are marked in the code.
- **Own work:** everything in `ai_in_finance/`, the fact check and the SEC EDGAR access in `finrobot_autogen/`.
- **Data:** SEC EDGAR (10-K, 10-Q, 8-K, 13F), Yahoo Finance, Finnhub, Google News, and the websites of the funds for their letters. **Language model:** Claude Haiku 5.5 via OpenRouter by default; the model can be changed per agent in the app.

Reference: Yang, H. et al. (2024): FinRobot: An Open-Source AI Agent Platform for Financial Applications using Large Language Models. arXiv:2405.14767.
