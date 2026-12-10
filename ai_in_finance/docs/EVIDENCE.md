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

- **Weekly price forecaster.** 17 of 27 forecasts were exactly "UP 1–3%", and its scoring never ran. Removed from the automatic run. Since 8 December it can be started by hand per company as "Short-term view" (Ratings & Forecast tab): the card shows the reasons for and against first and the direction only as a footnote with this 17-of-27 figure, and new runs are fact-checked against the data the agent fetched. Not yet run with the model in this form.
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

## 10. Calculated figures: marker and formula check (7 December)

The number check cannot confirm a figure the model computed itself, and the correction round used to delete such figures (27 of 28, section 1). Two changes address this:

1. Every number the check does not find carries a red star in the PDF.
2. The style rules require the calculation behind each derived figure, for example `11.2% (derived: operating income 79,975 / net sales 716,924)`. Python recomputes it. A correct formula whose inputs stand in the sources counts as supported, labelled "Calculated from sourced figures".

**First data**, from the seven reports rebuilt on 7 December (annual reports for Amazon and Mastercard; earnings reviews for Amazon, ASML, Mastercard, Moody's and Nvidia):

| | Count |
| --- | --- |
| Formulas written by the model | 86 |
| Reproduce the figure | 81 |
| Not readable | 3 |
| Flagged: the formula gives another value | 2 (the same sum twice: buybacks 3,000 + dividends 763 written as 3,800) |
| Figures without a source and without a formula | 45 (26 of them in the Amazon annual report, 10 in the Nvidia review) |

**An error of the checker, not of the model.** The first version attached each formula to the number directly before it. In "net sales rose 12.4% to $716,924 million (derived: 716,924 / 637,959 - 1)" that is the amount, not the growth rate. Eight correct formulas in the Amazon report were reported as calculation errors, and eight sourced amounts lost their source. Reading the eight cases showed the cause. The formula now belongs to the number in the sentence that it reproduces. The stored fact-check file of that report still shows the old result (192 of 226 numbers).

**Limits.** Five companies and one day. A formula is accepted when it reproduces any number in the 110 characters before it, which is lenient. Figures without a formula are not all calculations; some are numbers the check could not find for other reasons.

## 11. Manual sample of 50 numbers (prepared 6 December)

From the six evaluation reports: six numbers per report that the check found, and 14 of the 34 it did not find, drawn at random with a fixed seed. The file is `eval/manual_review_50.xlsx`.

**Pre-check by the AI assistant** (7 December, from the sentence, the passage named by the check and the source files; a suggestion, not a hand label):

| Result of the fact check | Rows | Right | Right by calculation | Wrong | Threshold, not checkable |
| --- | --- | --- | --- | --- | --- |
| Found | 36 | 31 | 1 | 2 | 2 |
| Not found | 14 | 0 | 11 | 0 | 3 |

- **Found for the wrong reason.** In 12 of the 36 found rows the passage named by the check does not support the number: 8 numbers are right but stand elsewhere in the sources, 2 are thresholds the model set itself, and 2 are wrong ratios (American Express at 2.0 times Mastercard's revenue instead of 2.2; Amazon at 1.7 times Alphabet's instead of 1.8).
- **Not found, yet right.** All 11 checkable numbers the check did not find are the model's own calculations and recompute correctly from the financial tables.

The author's own verdicts are entered in column J of the file. Until then this section reports the pre-check only.

## 12. One set of theses; a report saved without theses (7 December)

**Three sets of theses on one page.** A rebuilt annual report for Mastercard wrote four new theses. The earnings review written minutes later kept the four older ones from its thesis log, and the quarter records had been judged against a still earlier set of three. The company page showed eight theses, and the tracker showed statuses that belonged to other theses with the same number. The author noticed it on the page. A check on the stored data found the same mismatch for Amazon, unnoticed since 27 November.

Changes: quarter records written before the current thesis book count as missing and are reviewed again; a rebuild of the annual report includes the quarter records; the earnings review is rejected unless it rates exactly the current theses; the plan schedules a review that rates earlier theses or is older than the quarter records; the page shows only current theses and says when the review is behind.

**A report saved without theses.** The rebuild for Amazon ran into the model's output limit (16,000 tokens including its reasoning): three answers came back empty, the fourth was cut off, and the repair asked only for the missing required texts. The theses were not required, so the report was saved without them and the step reported "ok". No thesis book was built. An annual report without theses is now rejected, and after a rejection the agent only has to send what is missing.

**Confirmed for the theses the same evening.** A regular run at 17:29 planned the missing work by itself: it reviewed Mastercard's four quarters against the new theses (USD 0.02), rewrote the Mastercard review ("the last earnings review still rates the theses of an earlier annual report") and the reviews of ASML, Moody's and Nvidia ("quarter records newer than the last earnings review"). For these four companies and for Broadcom, tracker and review now show the same status for every thesis. Open: the reviews for S&P Global and TSMC failed because the spending limit of the API key was reached; Amazon's review covers the thesis status only up to the second quarter although a record for the third exists; one Nvidia quarter still has no matching quarter in the data. The rejection of an annual report without theses has not been triggered since.

## 13. Key ratios from Python and a period check (8 December)

Two changes to the annual report, both without a model call. Neither has run with the model yet; the figures below come from the reports already stored.

**Key ratios computed in Python.** Margins, growth rates and balance-sheet ratios of the last three fiscal years are computed from the Yahoo statements (`lib/ratios.py`) and handed to the analysis tools as a finished table, with the instruction to copy them. The fact check receives the same values as source [2]. Measured against the three reports rebuilt on 7 December: of the 66 formulas the model wrote there, the result of 27 (41%) is a value of this table. The rest are segment figures, sums and figures in the company's own definition (Amazon's free cash flow in the 10-K is not Yahoo's), which the model still has to calculate and show. Side effect to watch: about 80 more percentages in the source pool make a chance match of a wrong percentage slightly more likely; the context check still applies to them.

**Period check.** The number check cannot see a figure taken from the prior-year column of the same line. The period check looks at sentences that name a statement item (revenue, operating income, free cash flow, a margin and so on) with a figure that stands in the statements for that item, works out which fiscal year the sentence refers to (a named year, "from", "a year earlier", or none), and flags the figure in amber if it belongs to the neighbouring year instead. Sentences that are not clear-cut (quarters, guidance, thresholds, averages, several years) are left unchecked.

| | |
|---|---|
| Stored annual reports checked | 26 |
| Amounts and percentages in them | 3,850 |
| Checkable by these rules | 410 (11%) |
| In the fiscal year the sentence refers to | 410 |
| Flagged | 0 |
| Swap test: figure replaced by the neighbouring year's value | 261 of 274 detected (95%) |

Limits. The rules were set on these same 26 reports: a first version raised 14 flags, all of them false alarms (thresholds in theses, a GAAP margin against Yahoo's operating income, whole percentages that matched another year by chance), and the rules were tightened until none remained. Zero flags is therefore partly by construction, and the false-alarm rate on new reports is unknown. The check covers one figure in nine and only the annual report. It shows that the prior-year mix-up is rare where a sentence is unambiguous; it says nothing about the other 89%.

## 14. Figure placeholders: the model writes ids, Python inserts the numbers (8 December; on by default since the evening of 8 December)

The checks above look for errors after the model has typed a number. This change avoids the typing for statement figures. It is behind a switch on the Agents page (Annual Report, "Figure placeholders", default 0) and has not run with the model yet; with the switch off the pipeline behaves as before.

**How it works** (`lib/placeholders.py`, no model call). Every figure that Python knows from the three Yahoo statements gets an id made of item and fiscal year: 22 statement items and net debt, 11 ratios and 14 growth rates, about 160 to 180 ids per company. With the switch on, the analysis tools receive a table of ids and values instead of the key-ratio table and are told to write `{{revenue.FY2025}}` instead of the number; the report agent is told to copy placeholders unchanged. `build_annual_report` first replaces every placeholder with the formatted value ("$32.8 billion", "16.4%", "2.46x"). Unknown ids are rejected with a list, at most twice; after that they are inserted as "n/a". A log next to the report (`*_placeholders.json`) records what was inserted, which ids were unknown, which figures the model still typed although an id existed, and ids whose fiscal year differs from the year the sentence names.

**Tested without the model.**

| | |
|---|---|
| Ids in seven demo companies with stored statements | 1,162 |
| Formatted values found again by the fact check | 1,162 |
| Figures in the seven stored annual reports that have an id (item named in the same clause) | 229 of 1,434 (16%) |
| Switch off: texts and prompts unchanged | yes |
| Unknown id: build refused with a list; inserted text reaches the saved report arguments | yes |

Limits. The mode covers about one figure in six of an annual report; segment figures, company KPIs and everything else from the filing text are typed and checked as before. Whether the model keeps to the placeholders is unknown until a run; the formula rule of section 10 was followed for about two figures in three. A wrong id for the right item (the prior year) inserts a correct number in the wrong sentence; the period check of section 13 flags such a case after insertion (tested with one constructed sentence). Annual report only.

Update after the first live run (8 December, afternoon). The rebuilt Mastercard report raised one period flag, a false alarm: a margin in a ten-year projection ("easing from 50.1% to 45.0%" by 2035) was read as a prior-year figure. Sentences that name a year after the report year are now skipped, and a year followed by a comma ("In 2025, ...") is now recognised. The table above is recounted with these rules and with the new Mastercard report in place of the old one.

**First run with the model (8 December).** Mastercard, annual report rebuilt with the switch on (USD 0.07 for the report, USD 0.12 with quarter records and earnings review).

| | |
|---|---|
| Analysis tools that wrote placeholders | 4 of 4 with an id table (income, balance, cash flow, segments) |
| Placeholders in the final texts, all inserted | 31 |
| Unknown ids, rejections | 0, 0 |
| Statement figures still typed although an id existed | 13 (all 13 match the table) |
| Share of statement figures inserted by Python | 31 of 44 (70%) |
| Fact check after the revision round | 202 of 202 figures found (round 1: 202 of 206) |
| Calculated figures without a correct formula | 0 (10 formulas, all correct) |
| Period check | 20 of 20 in the right fiscal year |

Where the model kept the placeholders: investment summary 4, business overview 2, operating results 24, competitors 1. Where it typed instead: theses (5) and key takeaways (1) did not use a single placeholder, nor did the market-position and risk sections, which carry few statement figures. A first count of typed figures (28) matched values without looking at the words around them and counted, for example, a consensus growth rate of 14.3% as the equity ratio; the count now requires the item to be named in the same clause. One run, one company: whether the share holds, and whether it holds for 20-F filers in other currencies, is open.

A data change surfaced on the same day: Yahoo no longer returns the line "Total Revenue" for some companies (Mastercard, Spotify), only "Operating Revenue". The valuation chart, reverse DCF and forecast model read "Total Revenue" and failed, so the first two attempts built no report. `lib/yf_compat.py` copies "Operating Revenue" into "Total Revenue" where the latter is missing; nothing changes where it exists.


**Version 2 (8 December, evening; offline-tested, not yet run live).** The ids now also cover the peer table of the competitor tool (`{{peer.V.gross_margin.FY2025}}`, and a peer's revenue as a multiple of the company's, `{{peer.AXP.revenue_vs_MA.FY2025}}`), consensus, share price, reverse DCF, implied return, quality scores and liquidity (`{{cons.revenue.FY2026}}`, `{{rdcf.implied_growth}}`, `{{quality.altman_z}}`, `{{liq.current_ratio.LQ}}`). A figure the model types as digits although an id exists is returned once with a list "figure -> id". Every inserted figure is listed with its id and source in `*_placeholders.json` and in a new PDF appendix "Figures inserted by Python", so its origin is known by construction rather than found by searching. On the seven stored pipeline reports, the conservative detector finds 245 of 1,434 typed numbers that a statement id would have covered and 286 with the peer ids (consensus and valuation ids need live data and are not counted). The two wrong peer ratios of the manual sample (rows 45 and 50) would have been inserted as 2.20x and 1.78x.

**First live run of version 2 (Mastercard, 8 December, 20:17).** Python inserted 77 figures: 42 statement figures, 18 peer figures (including the revenue multiples 2.20x, 1.58x and 1.01x), 7 consensus, 6 reverse DCF, 2 implied return and 2 share price. The typed-figure rule returned the report once; after that the detector found no figure with an id written as digits, and no unknown id. Of the 158 numbers in the report, 77 (49%) were inserted by Python against 31 of 202 (15%) in the first run; almost all of the remaining numbers come from the 10-K text (segments, volumes, cross-border growth), for which no ids exist. The theses, which used no placeholder in the first run, now carry 11. Fact check 157 of 159 in round 1 and 158 of 158 in the final report; 7 of 7 formulas reproduce; period check 19 of 19. Cost USD 0.12 and 11 minutes for the annual report (first run USD 0.10). The PDF ends with the new appendix "Figures inserted by Python". One run, one company.

**Two further runs of version 2 (TSMC and ASML, 20-F filers in NT$ and €, 8 December evening).** TSMC: 97 figures inserted by Python (45 statements, 22 peers, 13 consensus, 8 reverse DCF, 6 liquidity, 2 implied return, 1 share price), fact check 221 of 222, 12 of 13 formulas reproduce, period check 24 of 24. ASML: 80 figures inserted (32 statements, 24 peers, 9 reverse DCF, 6 consensus, 3 implied return, 2 quality scores, 2 liquidity, 2 share price), fact check 207 of 207, 6 of 6 formulas. In both runs the typed-figure rule returned the report once, after which no figure with an id was typed and no id was unknown; currencies were inserted correctly (NT$3.81 trillion, €32.7 billion; ADR prices in $). The period check flagged one ASML figure ("a rise in total debt from €4.39 billion"): the placeholder inserted the FY2025 value, which is what the sentence means, so this is a false alarm of the period check's "from" rule, not an error. Across the three runs Python inserted 254 of 587 numbers (43%); nearly all others come from the filing text, for which no ids exist. Costs USD 0.12 to 0.14 per annual report.

## 15. The fact check on a report it was not tuned on; word rule for amounts (9 December)

`scripts/verify_flow.py` re-runs the chain of one report from its stored files, without a model call: source files and their time stamps, revenue recomputed from the raw Yahoo line against the inserted value, a fact check against the source files only, the falsification test of section 2, and the recalculation of the formulas.

**Falsification test on the Mastercard report of 8 December** (every found amount and percentage changed ten times by 10 to 50%; sources merged into one index):

| | Section 2 (six November reports, rule tuned on them) | Mastercard, 8 December |
| --- | --- | --- |
| False amounts accepted | 20% | 64% (24% without the peer statements) |
| False percentages accepted | 23% | 41% |

The difference comes from the sources: the newer runs hand over full statements of three peers and more tables, so a false value more often stands somewhere by chance. Section 2 therefore overstates how well the check separates right from wrong numbers.

**Word rule extended to amounts.** Amounts had no context test (section 2). Amounts are now in `CONTEXT_KINDS`, with the parameters unchanged. On eight stored annual reports (ABNB, ADBE, AMZN, ASML, AVGO, BE, DHR, EFX):

| | |
| --- | --- |
| Found amounts that keep a fitting word | 281 of 382 (74%) |
| False amounts accepted, number only | 29% |
| False amounts accepted, number plus word | 8% |

Cost: a quarter of the amounts found turn from green to yellow ("number found, other context"). On the Mastercard report: 128 of 154 numbers found with a fitting word, 22 number only, 4 not found. Limits: offline, sources merged into one index; percentages are unchanged.

**Two further live results (9 December).** FICO, a company not used before and with a fiscal year ending in September, annual report FY2026: 147 of 147 numbers found (130 with a fitting word), 71 figures inserted by Python, none typed although an id existed, no unknown ids, period check 10 of 10, no red figure for the XBRL re-check. Auditor run from the report archive on the Amazon annual report of 7 December: 34 of 76 factual sentences supported (15 by quote, 19 by calculation), 1 contradicted, 31 not found, 7 unproven, 3 partly supported, USD 0.06.

**Conflicting metric words (9 December).** A sentence about an operating margin could count as supported by an "EBITDA margin" line with the same value, because both share "margin". The context match now skips a passage whose metric word (gross, operating, EBITDA, pre-tax, free) differs from the one in the sentence. On ten stored annual reports: 718 instead of 729 of 1,088 found amounts and percentages keep green (11 turn yellow, among them ABNB's operating margin matched to Yahoo's EBITDA margin and an AVGO EPS figure matched to a share count); false values accepted 15% → 14%. The rule removes a specific kind of wrong match; it does little against chance matches in general.

**XBRL re-check of all stored annual reports (9 December, evening).** `scripts/xbrl_recheck_all.py` looked up the red amounts of the 25 current annual reports in the SEC's XBRL company facts (no model call). 32 red amounts and ratios qualified for the look-up; 0 were found. None of them is a figure from the company's own statements: 12 are ratios computed by Python or the model (current ratio, debt to equity, EV/EBITDA, Altman Z), 9 are figures of peer companies, 5 are the model's own sums without a formula, 2 are consensus estimates, 2 are segment figures (the company-facts interface carries no segment data), 1 is a currency conversion and 1 a share count. The remaining red figures are therefore the model's own calculations and outside data, not mistyped filing figures; the step that follows is to let Python compute derived figures from the ids instead of checking the model's formula.
