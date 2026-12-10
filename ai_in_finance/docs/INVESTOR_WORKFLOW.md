# Working with BLUMBÖRG: a regular routine

BLUMBÖRG is built for about 20 minutes a week, plus a closer look in earnings season and once a year. The agents prepare, Python checks every number, and you decide. This page describes that routine; installation and the pages themselves are in the [README](../../README.md).

## Who does what

| Task | Done by |
| --- | --- |
| Fetch prices, statements, filings, news and fund data; compute every ratio, return and risk figure | Python, no language model |
| Read filings, write reports, rate news, propose what needs attention | Agents (Claude Haiku 5.5 by default) |
| Check every number in an AI-written text against its sources | Python: fact check, period check, placeholders, formula check |
| Buy, sell or hold; keep, revise or drop a thesis | You. The app places no trades |

## What runs by itself

Switch on **Setup and automation → Automation**: the app checks once a day at a time you choose, stays within a monthly budget and runs only what is due.

| Step | Runs when |
| --- | --- |
| Annual report | a newer 10-K or 20-F is filed, or you press "Rebuild reports" |
| Quarter record (thesis status) | a quarter since the 10-K has no record yet |
| Earnings review | new quarterly figures since the last review |
| Earnings preview (beta) | results are due within 14 days |
| Forecast (beta) | the last one is older than 6 days |
| News digest | the last one is older than 6 days, or a holding is missing |
| Portfolio review and weekly brief | every run |

For ten holdings this costs about USD 0.50 a month. Every call and its cost is listed on the **Log** page. **Update market data** at the top of every page reloads prices, calendar, news feeds and fund filings at any time; it uses free sources only.

## Every week (about 20 minutes)

1. **Agent brief → Since your last visit.** New reports and material headlines since you last opened the app, then the brief's summary of what matters this week.
2. **Work through the action list.** Each holding is rated *Decide*, *Read up* or *Calm*. A click opens the reasons; mark a tile as done or seen and add a note, so it does not come back next week.
3. **A broken or weakened thesis → thesis workbench (beta).** Discuss it with the agent and keep, revise or drop it. The **Theses** tab of the company shows the status of every thesis per quarter.
4. **Before you act on a number, check it.** Open the report in the **Report archive** with **With fact check**. Blue (inserted by Python) and green (found with its context) are traceable; for yellow, orange and red, hover to read the source passage or the formula. Annual reports also offer **Audit (beta)**, a sentence-by-sentence check with verbatim quotes for about USD 0.06 to 0.10.
5. **News page.** The themes that connect several holdings, the running stories per holding with the price reaction against the index, and a short list of reads, podcasts and videos chosen for your holdings and interests.

## Every quarter (earnings season)

- **Before results:** the earnings preview (beta) sets out scenarios, what each would mean for the theses, and which figures to check first.
- **After results:** a quarter record per holding updates each thesis (strengthened, intact, weakened, broken), and the earnings review rates the theses over several quarters. The **KPIs** tab shows the company's own key figures with year-on-year and quarter-on-quarter changes.
- **Funds:** 13F filings arrive up to 45 days after the quarter ends. The **Funds** page shows each fund's trades, which funds own your stocks, and which stocks several funds own that you do not. New investor letters are stored on your computer and summarised.

## Once a year, and after each new 10-K or 20-F

- **New annual report:** the agent rebuilds the report and sets three to four new theses per holding; quarter records written before it are reviewed again.
- **Review your own decisions** on **Portfolio analysis**: return against the benchmark per year, split into price gains, dividends, realised gains, fees and taxes; the effect of each buy and sell against the index; *What if you had never sold?*; risk figures, and stress tests and optimised weights with a walk-forward backtest (both beta).

## Before you add a new stock

1. Type the ticker into the search box on **Company research** and press Enter: the app starts its analysis (annual report, quarter records and earnings review, about USD 0.20 for one company).
2. Read the annual report with the fact check and ask questions in the **Report archive**; answers cite the report and their numbers are checked too.
3. **Valuation & Peers:** the reverse DCF shows which growth the current price assumes; quality scores (Piotroski, Altman, Beneish) and the peer comparison put it in context.
4. **Ratings & Forecast:** analyst consensus, the funds that hold the stock, the vote of the investment committee (beta) and a forecast model with three scenarios and an own price target, downloadable as Excel.
5. Decide yourself, and write down why: the reasons become the theses the app tracks from then on.

## Adapting the routine

- **Agents** page: every prompt of the 13 AI functions, a shared investor profile and shared rules, parameters such as words per section or position caps, the model per agent, and a history of the last 20 versions with a reset.
- **Settings:** your interests (used for the reading picks), font size and light or dark mode.
- Several portfolios side by side, including the demo; reports belong to the company, so switching portfolios reuses them.

## Keep in mind

A green number is traceable, not proven correct. Statement figures and prices come from Yahoo Finance, a secondary source, research covers companies with SEC filings only, and features marked beta were not part of the evaluation. The full list is under "Known limits" in the [README](../../README.md#known-limits).
