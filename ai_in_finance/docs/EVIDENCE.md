# Evidence in detail

This file gives the methods and full tables behind the results quoted in the README and in the project report. All runs used Claude Haiku 5.5 unless stated otherwise.

## 1. Supported numbers per company

Three variants wrote the annual-report analysis for fiscal year 2025 (25 November 2026). The measure is the share of numbers in the text that the fact check finds in the sources; in brackets the count of supported and of all numbers.

| Company | Plain prompt, no tools | Agent, no self-correction | Self-correction, round 1 | Self-correction, final |
| --- | --- | --- | --- | --- |
| Amazon | 80.6% (29/36) | 91.1% (164/180) | 90.6% (145/160) | 100.0% (153/153) |
| Alphabet | 64.8% (35/54) | 94.6% (175/185) | 95.2% (199/209) | 99.5% (207/208) |
| Mastercard | 78.4% (29/37) | 94.7% (143/151) | 98.1% (155/158) | 100.0% (157/157) |
| **Mean** | **74.6%** | **93.5%** | **94.6%** | **99.8%** |

- **What self-correction changes.** Round 1 left 28 unsupported numbers. 27 disappeared from the text and 1 remained (527 numbers before, 518 after). Most were percentages the agent had computed itself, such as margins and growth rates; some were probably correct.
- **The plain prompt is not directly comparable.** It writes only a quarter as many numbers.
- **Time and cost.** Self-correction took 265 instead of 237 seconds (+12%) and cost USD 0.054 instead of 0.043 (+25%). At temperature 0.5 the cost of one report ranged from USD 0.037 to 0.071.

## 2. Test of the fact check

Each number counted as supported was falsified 20 times by 10 to 50% and checked again (6 reports, 706 numbers). The rate is the share of falsified numbers that still count as supported. The test ran offline, so the rates are a lower bound.

| Type of number | Number match only | Number plus context | Still supported with context |
| --- | --- | --- | --- |
| Money amounts | 20% | 20% (no context test) | 323 of 323 |
| Percentages | 53% | 23% | 197 of 306 |
| Other numbers | 53% | 17% | 35 of 60 |
| **Total** | **39%** | **23%** | 558 of 706 |

- **Two false matches the first version accepted.** "Cloud operating margin 14%" was supported by "R&D in % of revenue 14%", and "11.0% WACC" by "cost of revenues +11%".
- **Remaining weakness.** In tables with several year columns, a number from the prior-year column of the same row still counts as supported.
- **Not independent.** The parameters of the context match (a window of 8 words and three thresholds) were chosen on the same six reports.
- **The brief.** Its fact check went through three stages: 81 of 90 numbers supported; 90 of 90 after units such as bn and mn were recognised; 83 of 83 after dates and form numbers were no longer counted as numbers.

## 3. External benchmark

All nine workflows of Anthropic's equity research plugin ran for Alphabet on the filings from the BLUMBÖRG cache (27 to 29 November). 43 key numbers were checked against the filings. Both tools reach the same core conclusions; BLUMBÖRG puts the third-quarter EPS miss at −10.5%, the plugin at −11.1%. The plugin rated the stock "hold" with a price target of USD 300, later 305; the forecast model added to BLUMBÖRG afterwards values it at about USD 265 in a test.

| | Plugin | BLUMBÖRG |
| --- | --- | --- |
| Better at | Own rating and price target; forward DCF with scenarios and sensitivities; an editable Excel model; event-based thesis tracking | Automatic data; fact check with footnotes; reverse DCF; cost (cents instead of hours); portfolio context; a view across several quarters |
| Found in BLUMBÖRG | | Two errors: share price and 52-week range taken from the filing date instead of the report date; the scorecard of the earnings review showed "vs n/a". One gap: no rating or price target of its own |

## 4. Fund data (4 December)

| Check | Result |
| --- | --- |
| Akre Capital, 13F for 30 September 2026, against Dataroma | 20 of 20 positions with identical share counts and values; total USD 4,401,918,808 in the app, USD 4,401,917,000 on Dataroma (rounded to thousands) |
| Valley Forge against Dataroma | Not comparable: Dataroma showed the portfolio of 31 December 2024, the app the filing for 30 September 2026 |
| Ticker assignment, 257 positions of nine funds | 20 positions without a ticker and 4 with a wrong one: Bank of America as Banco Bradesco (twice), GE Aerospace as GE Vernova, Seaport Entertainment as Seaport Therapeutics. Cause: tickers were assigned by matching abbreviated company names. After fixed assignments by security number: 2 without a ticker. The check for wrong tickers was a name comparison, so further errors cannot be excluded |
| Investor letters | Letters load from the funds' own websites for 5 of 11 funds (Fundsmith, Vltava, Oaktree, Giverny, Berkshire Hathaway; 19 letters). Pershing Square refuses automated requests, Akre shows its commentary in a viewer the app cannot read, and four funds have no public letters page. The earlier version filed an audited annual report, a sign-up form and a letter of a different firm with a similar name as letters |

The summaries of the letters have not been evaluated: no letter had been summarised when this report was written .

## 5. Operation and cost

**Run of 4 December** for the ten demo holdings: 12 steps, USD 0.12. 33 quarters were planned.

| Result | Quarters | Detail |
| --- | --- | --- |
| Complete record | 21 | Thesis status and fact-check counts, for example 42 of 43 and 47 of 50 numbers supported for Broadcom |
| Saved without thesis status | 6 | The model's answer lacked required fields and was saved anyway; such answers are now rejected and requested again |
| Press release not found | 4 | Fourth quarters of Moody's, Nvidia, S&P Global and Visa; the app searched for "ex99" in the file name |
| No matching quarter at Yahoo Finance | 2 | Amazon and Nvidia |

**Second run on 4 December**, after the fixes for the second and third row: 11 steps, USD 0.09. All six incomplete records were written again with a thesis status, and the four fourth quarters were found. 32 of the 33 planned records now exist and are complete; one quarter of Amazon is still missing because Yahoo Finance has no matching quarter. Six records written before the fix (Moody's, Nvidia, S&P Global) rest on the 10-Q alone, without the press release. Across the 32 records the fact check finds 1,082 of 1,263 numbers in the sources (85.7%); quarter records have no self-correction round.

**Cost per step** from the pipeline logs (27 runs since 23 November, USD 15.18 in total, of which USD 7.33 in three runs on a second model):

| Step | Cost per run | Basis |
| --- | --- | --- |
| Annual report | USD 0.10 | 24 runs, about 7 minutes each |
| Earnings review | USD 0.04 | 16 runs on 25 November, about 2.5 minutes each |
| Quarter records | USD 0.08 for nine companies | 27 quarters in the first run on 4 December |
| News | USD 0.04 and 0.06 | Ten holdings on 24 and 25 November, before stories and the digest were added; the current version has not yet run on the default model |
| Portfolio review and brief | USD 0.01 to 0.02; under USD 0.01 | Runs of 24 November to 4 December |
| Investment committee (beta) | USD 0.19 to 1.28 | 3 runs in the logs, up to 55 minutes |

On the second model the news step alone cost USD 1.50 and USD 1.52.

## 6. Components cut or parked

- **Weekly price forecaster.** 17 of 27 forecasts were exactly "UP 1–3%", and its scoring never ran. Removed.
- **Investment committee.** 1 of 4 runs ended with a vote. It remains as a beta feature, switched off by default.
- **From FinRobot.** The shadow agent (the model took its analysis for invented and discarded it) and retrieval over embeddings (hard to verify) were replaced by analysis as a tool result and a keyword search in the filing.
- **News search for fund letters.** Replaced by the funds' own websites after it surfaced news reports instead of letters.

## 7. Earnings review on the quarter records (4 December)

Until 4 December the earnings review judged every thesis itself, next to the quarter records of the thesis tracker, so one quarter could carry two statuses. For Broadcom the review rated the software-margin thesis intact, intact and strengthened across three quarters, the tracker weakened in all three. The review now takes its statuses from the quarter records and reads only the newest quarter in full. A rebuild for Broadcom gave one consistent status, 171 of 171 numbers supported after the correction round (169 of 175 before it), at USD 0.04 and 159 seconds, about the same as before. The other nine demo holdings still carry reviews of the older kind.

## 8. Users

So far the app has one regular user, the author, who runs it on his own exports from three brokers (Trade Republic, Scalable Capital, Smartbroker). The demo portfolio in the repository is synthetic. Tests with further users are not documented here yet.

## 9. Auditor: whole sentences, with a quote as proof (6 December)

The fact check only looks for numbers. The auditor (`lib/auditor.py`, `scripts/audit_reports.py`, outside the app) judges whole sentences, also those without a number, and has to prove each verdict:

1. Python splits a report into sentences.
2. Python picks the six best-matching passages from the sources in the report folder (word overlap and matching figures, no model).
3. A separate model call decides: supported, supported by a calculation, contradicted, not found, or opinion. For the first three it must copy the decisive words from one passage.
4. Python checks that the quote stands in that passage character for character and that the figures of the sentence stand in the passages. A verdict without a real quote is discarded.

**Result on the six evaluation reports** (Amazon, Alphabet, Mastercard, each with and without self-correction; 40 random sentences per report; cost USD 0.20, about 10 minutes):

| Verdict | Sentences |
| --- | --- |
| Supported with a verbatim quote | 85 |
| Supported by a calculation from quoted figures | 21 |
| Partly supported (one figure not in the passages) | 3 |
| Contradicted | 1 |
| Not found | 88 |
| Verdict discarded by the code check | 8 |
| Opinion, not checkable | 34 |

106 of 206 factual sentences (51%) are supported. This is a lower bound for support, not an error rate. Of the 88 sentences not found, 31 contain no figure (transitions, or statements about what the filing does not disclose, which excerpts cannot prove), 33 have all their figures in the sources but the passage was not retrieved or not accepted, and 24 rest partly or fully on sources outside the report folder (consensus, reverse DCF, Yahoo data dated after the filing).

**The one contradiction is a real error.** The Mastercard report without self-correction says American Express has 2.0 times and PayPal 0.9 times Mastercard's revenue. The peer table in the same folder gives 72,230 / 32,791 = 2.2 and 33,172 / 32,791 = 1.0. The version with self-correction does not contain the sentence. The number fact check does not test ratios the model computed itself.

**Test of the auditor.** 49 supported sentences were falsified (one figure changed by 10 to 50%) and audited again. 46 were rejected, 45 of them by the model's own verdict and one by the code check. Of the three that passed, one is a flaw of the test (it changed "10-K" to "7-K"). Two are real misses: in sentences with several figures a secondary figure was changed, and once the false value landed within rounding distance of another figure in the passage (49.6 against 49.7).

**With and without self-correction.** Supported: 58 of 104 factual sentences with self-correction (56%) against 48 of 102 without (47%). The direction matches the fact check, but the samples are small and contain different sentences.

**First run and what it taught.** The first run supported only 37% and reported four contradictions, three of them false alarms. Causes: my source filter dropped the peer and segment tables in four of the six folders because their file names end in `_analysis.txt`; table passages reached the model without their column header; and a sentence was judged without the sentence before it. After the fixes the rate is 51% with one contradiction. The first run is kept in `eval/audit_run1`, the second in `eval/audit`.

**Limits.** How often a "supported" verdict is wrong has not been measured; that needs the 50 hand labels. The auditor uses the same model as the author of the reports, so both can share a blind spot. It sees only the files in the report folder.

