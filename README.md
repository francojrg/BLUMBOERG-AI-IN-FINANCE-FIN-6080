# BLUMBÖRG

A personal research terminal for private investors. BLUMBÖRG tracks a stock portfolio, researches every holding from its SEC filings, and shows each week where a decision is needed. Every number in an AI-written text is checked against its source.

It runs locally on your own computer. Project for FIN 6080 AI in Finance (University of Mannheim, HWS 2026), built on the open-source framework [FinRobot](https://github.com/AI4Finance-Foundation/FinRobot). For academic purposes only, not investment advice.

![Portfolio page](ai_in_finance/docs/img/05_portfolio.png)

All screenshots show the demo portfolio that ships with the repository: the holdings of Valley Forge Capital Management, rebuilt from its 13F filings with synthetic transactions.

## What it does

| Layer | Functions | AI involved |
| --- | --- | --- |
| Portfolio | Imports weights, share counts or broker exports (Trade Republic, Scalable Capital, Smartbroker). Performance against a benchmark, dividends, ETF look-through, risk and optimisation | None, pure Python |
| Research | Annual report analysis, multi-quarter earnings reviews with thesis status, news tracker, forward model with an own price target, questions on any report | Nine agents |
| Decision | Weekly brief, an action list in three groups, a workbench to resolve a broken thesis, "since your last visit" | Brief and workbench agents |

The design rule: **Python fetches and computes every number, the language model writes and judges, and a fact check verifies the text.** In the app each number is marked green (number and context found in the sources), yellow (number only) or red (not found).

## Quick start (Windows, about 15 minutes)

1. Install [Python 3.11](https://www.python.org/downloads/release/python-3119/) and tick "Add python.exe to PATH". Python 3.12 or newer does not work.
2. Get the code:
   ```
   git clone https://github.com/francojrg/BLUMB-RG---AI-IN-FINANCE-FIN-6080.git
   ```
3. Double-click `ai_in_finance\setup.bat`. It creates the Python environment and installs the packages (once, 5 to 10 minutes).
4. Double-click `ai_in_finance\Start BLUMBÖRG.bat`. The app opens in the browser at http://localhost:8501.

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

The **Overview** page shows what is still missing and leads to the next step.

![Setup checklist on the Overview page](ai_in_finance/docs/img/02_setup_checklist.png)

### Step 3: start the first analysis

Go to **Setup and automation**. Choose the portfolio **DEMO · Valley Forge (13F)** or upload your own file, press **Create plan**, check the cost estimate, then **Start analysis**. The run continues in the background. A full first run of the demo portfolio takes 1 to 1.5 hours and costs about USD 1 to 3; reports that already exist are not created again.

![Start analysis](ai_in_finance/docs/img/03_start_analysis.png)

### Step 4: read the result

The **Overview** shows what changed since your last visit and which positions need action. A click on a tile opens the reasons and leads to the thesis workbench, the portfolio analysis or the company page.

![Overview with action list](ai_in_finance/docs/img/04_overview.png)

A detailed guide in German is in [`ai_in_finance/INSTALLATION.md`](ai_in_finance/INSTALLATION.md) and [`ai_in_finance/ANLEITUNG_APP.md`](ai_in_finance/ANLEITUNG_APP.md).

## Tour

**Portfolio analysis.** Return against the benchmark, structure, risk comparison, stress tests and optimisation, each with its own time window.

![Portfolio analysis](ai_in_finance/docs/img/06_portfolio_analysis.png)

**Company research.** One tile per holding with its status and the share of numbers verified in the latest report.

![Company research](ai_in_finance/docs/img/07_company_research.png)

**Company page.** All reports of a company, its investment theses with their status per quarter, and the reasons behind the current rating. A broken or weakened thesis can be resolved with an agent in the thesis workbench.

![Company page](ai_in_finance/docs/img/08_company_page.png)

**Deep dive.** Every report in one library. Open one and ask questions about it; answers cite the report.

![Deep dive](ai_in_finance/docs/img/09_deep_dive.png)

## How reliable is it?

Three variants wrote the same annual report for Amazon, Alphabet and Mastercard (fiscal year 2025, Claude Haiku 5.5).

| Variant | Numbers found in the sources |
| --- | --- |
| Plain prompt without tools | 74.6% |
| Agent with tools | 93.5% |
| Agent with one round of self-correction | 99.8% |

The check itself was tested with deliberately falsified numbers: it accepts 23% of them with the context match switched on (39% without). "Found in the sources" therefore means traceable, not proven correct. Details are in [`ai_in_finance/eval/`](ai_in_finance/eval/).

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
  *.bat               setup, start and test by double-click
  INSTALLATION.md     installation and first run (German)
  ANLEITUNG_APP.md    user guide (German)
  PROJEKTKARTE.md     where everything is in the code (German)
finrobot_autogen/     FinRobot library, with own extensions
  finrobot/functional/fact_check.py     fact check
  finrobot/functional/outlook.py        consensus, reverse DCF, quality scores
  finrobot/data_source/edgar_sections.py  10-K and 10-Q sections from SEC EDGAR
```

Not in the repository: API keys, own portfolios and everything under `ai_in_finance/research/` (app state, costs, portfolio data).

## What comes from where

- **FinRobot** (AI4Finance Foundation, Apache 2.0): the agent framework in `finrobot_autogen/` and the starting point for the annual report agent. Files changed for this project are marked in the code.
- **Own work:** everything in `ai_in_finance/`, the fact check and the SEC EDGAR access in `finrobot_autogen/`.
- **Data:** SEC EDGAR, Yahoo Finance, Finnhub. **Language model:** Claude Haiku 5.5 via OpenRouter by default; the model can be changed per agent in the app.

Reference: Yang, H. et al. (2024): FinRobot: An Open-Source AI Agent Platform for Financial Applications using Large Language Models. arXiv:2405.14767.
