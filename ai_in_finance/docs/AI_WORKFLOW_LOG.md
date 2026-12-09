# AI workflow log

## 1. Timeline

| Period | Work |
| --- | --- |
| 11 to 25 October | Search for a topic |
| Until 19 November | FinRobot set up; diagnosis of the original |
| 19 to 23 November | Safeguards against invented data; the fact check |
| 23 to 25 November | Measurement of the agent and of the check |
| 20 to 27 November | More agents, the pipeline and the app |
| 29 November to 2 December | External benchmark; forecast model and workbench |
| 3 to 4 December | Funds, scorecard, demo data, README |
| 5 to 7 December | Auditor for whole sentences; marker and formula check for calculated figures; one page per quarter; one set of theses across all reports |

## 2. Cases in which AI output was checked and corrected

| # | What went wrong | How it was found | Response |
| --- | --- | --- | --- |
| 1 | The original FinRobot agent wrote "hypothetical financial data" for Soitec and reported success | Reading the first report | Rule against invented figures in every prompt; fact check |
| 2 | The fact check counted the agent's own log file as a source | Measuring the false-positive rate | File removed; rate fell from 46% to 39% |
| 3 | Share price in reports came from the filing date | External benchmark | Fixed and retested |
| 4 | The assistant claimed the revised prompts were 35% shorter | I asked for a measurement | The figure was 12% |
| 5 | Grouping of the action list built into a part of the page that is never shown, and reported as done | Opening the page | Rebuilt in the right component |
| 6 | Taxes were computed but never reached the dashboard | The performance card showed none | Missing field added |
| 7 | "The heat map changes its tile sizes": it did not. The fix that followed sized today's holdings by their weight at the start of the period and left out positions bought since; neither of us had asked what a heat map of a past period should show | I insisted after looking at it; later I compared it with other tools | Tiles show today's portfolio (size = today's weight); the period only sets the colour, as in Finviz and TradingView |
| 8 | 20 of 23 errors in the earnings review looked like logic errors | Reading the log | They were API budget limits |
| 9 | Three of four quarter records for ASML failed on a missing package | Run with real data | Repair of malformed answers rewritten without the dependency |
| 10 | 6 of 27 quarter records of one run saved without a thesis status | Counting the records after the run | Answers without required fields are rejected |
| 11 | Letters from 2004 and 2005 loaded as new; an annual report dated in the future | Looking at the list | Year pattern and date logic corrected |
| 12 | One stored memo broke the sorting of all letters | Error message in the app | A helper returned a pair instead of a date; fixed |
| 13 | Scorecard quarters from 2019 to 2025 missing for Moody's | Live test | The company had renamed its revenue field; fields are merged |
| 14 | No earnings release found for four companies | Opening the filing page | The app now reads the document type instead of the file name |
| 15 | Demo package named stocks from my own portfolio | Reading the package before the commit | Automatic check against all known companies |
| 16 | Tables crashed on the laptop through a library conflict | Error message | Tables rebuilt without that library |
| 17 | A screenshot would have shown a warning that only the test environment displays | Comparison with the running app | Screenshot retaken |
| 18 | An API key was pasted into the chat in October | Noticed at once | Key revoked; keys are only entered locally |
| 19 | News reports appeared among the investor letters | I saw unfamiliar sources on the page | Letters only from the funds' own websites |
| 20 | A sign-up form was stored as Akre's quarterly commentary | Reading the stored text after the first live run | Forms are no longer read as letter text |
| 21 | A letter of Giverny Capital Asset Management was filed under Giverny Capital, a different firm | Checking the funds' own websites | Source replaced |
| 22 | Bank of America shown as Banco Bradesco in two funds | Checking the fund data against a second source and the companies' names | Fixed assignments by security number |
| 23 | The same thesis carried two statuses for one quarter, one from the earnings review and one from the thesis tracker | Comparing both blocks on the company page | The earnings review now takes its statuses from the quarter records |
| 24 | The auditor's first run supported only 37% of sentences and reported three contradictions that were none | The rate looked too low; reading the cases | The assistant's source filter had dropped the peer and segment tables; fixed, 51% |
| 25 | The formula check reported eight calculation errors in one report | Reading the eight cases | The check had attached each formula to the wrong number; all eight formulas were right |
| 26 | After a rebuilt annual report the company page showed eight theses, and the tracker showed statuses that belonged to other theses | I saw it on the Mastercard page | Reports now share one set of theses; outdated records and reviews are flagged and renewed |
| 27 | An annual report was saved without its theses and the run reported "ok" | Reading the run log after the rebuild | An annual report without theses is rejected |
| 28 | The assistant told me that "Create plan" would renew outdated quarter records; it would not | It read the plan code when the problem came up again | Corrected, and the plan now does it |
| 29 | "Interesting reads" picked only from the sources I already follow | I noticed it on the News page | Candidates now come from search only; my own sources are left out |

## 3. Working rules

- Every change passes an automated test that opens the pages before it reaches the laptop.
- Each request states what a correct result must show; a change counts only after exactly that has been checked in the app.
- Interface changes are shown as a picture before they are installed.
- A fix counts only after a run with real data.
- Demos, screenshots and the repository use the demo portfolio only; the assistant never reads the broker exports.
- API keys are entered locally and never appear in the chat.
- I commit and push myself.
- The 50 hand labels are mine. The assistant's pre-check sits in separate columns and is reported as a pre-check.

## 4. Prompt structure

Each agent prompt has eight parts: role, investor profile, task, inputs, judgement, rules, output, style. Five blocks are shared by all agents and stored once: the investor profile, the common rules, the scale for a thesis status, a KPI playbook and the style rules. An excerpt from the common rules:

```
COMMON RULES
- Use only the data you are given or fetch with tools. Never invent figures,
  guidance, quotes, companies or tickers. If data is missing or a tool fails, say so.
- Copy figures exactly as given. Mark any figure you derive yourself and show its inputs.
- No buy or sell orders: trimming, adding or exiting may only appear as an option
  to consider.
```
