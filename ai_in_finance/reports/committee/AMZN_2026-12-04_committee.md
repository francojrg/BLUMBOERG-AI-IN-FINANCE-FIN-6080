# Investment Committee: AMZN (2026-12-04)

**AMZN 6-month target price and recommendation (as of 2026-12-04): final report, blocked**

**Result:** TARGET PRICE: not determined. RECOMMENDATION: hold, as a default with no verified basis to buy or sell. The team cannot produce a supportable 6-month target because the share count is missing, the price series conflicts on the latest row, the free cash flow reconciliation has not started, and the FY2026 10-Q is not in the index. Further internal orders would hit the same tool limits, so I am closing the data phase here and escalating the blockers to the operator.

**Verified data (dated source, tool-only)**

| Metric | Value | Period | Source | Date |
|---|---|---|---|---|
| Operating cash flow | $139,514mm | FY2025 | FY2025 10-K | FY2025 10-K filing, date not retrieved |
| Capex (purchases of property and equipment) | $128,320mm | FY2025 | FY2025 10-K | Same |
| Free cash flow (OCF less capex) | $11,194mm | FY2025 | Computed from the 10-K figures above | Same |
| FY2027E revenue consensus | $960.5B ($960,548.4mm) | FY2027E | Consensus tool | Snapshot 2026-12-04 |
| FY2026E revenue consensus | $829.2B | FY2026E | Consensus tool | Snapshot date not confirmed |
| Latest close | $258.78 (258.779999) | 2026-12-03 | Stock tool | Single source; Open, Low and Volume conflict between pulls |
| 2026-11-04 close | $266.03 (266.029999) | 2026-11-04 | Stock tool | Matches reference; outside the 20-day window |

**Not verified or excluded**
- Tool FCF of $7,695mm for FY2025. The $3,499mm gap to the 10-K figure is unreconciled.
- TTM FCF of -$37,641mm at 2026-09-30. Likely a different definition; excluded.
- Balance sheet figures: $271,949mm total debt and -$157,723mm net cash. Not found in any retrieved passage; excluded. The long-term debt ($65.6B) and long-term lease ($87.3B) pieces reconcile to about $152.9B at FY2025, but short-term debt is missing.
- Share count: not available from either financial metrics call.
- Latest-day price: the 2026-12-03 row conflicts between pulls (Open, Low, Volume). The close is consistent, but the record is not authoritative.
- 2026-12-04 close: not available.
- EPS consensus of $12.80 (FY2026E) and $10.67 (FY2027E): these are different fiscal years, not a revision. The gap is unexplained.
- Gross margin, operating margin, net margin, AWS sales and AWS operating margin for FY2024 to FY2025 and 2026 quarters: not retrieved.
- $2.5B FTC settlement and $2.7B severance: accounting presentation not established from the 10-K.
- The $309.5M settlement: not found in the FY2025 10-K; not used.
- Q3 FY2026 10-Q: not in the search index.

**Thesis status (no classification)**
- [0] AWS margin above 36%: cannot be tested. No AWS segment data retrieved.
- [1] FCF above $11.2B in FY2026: cannot be tested. The FY2025 10-K figure of $11,194mm is for the prior year, not the FY2026 signpost. The TTM figure conflicts with it and is unreconciled.
- [2] Revenue growth at or above 15.7% and consensus FY2027 not revised down: partly testable. FY2027E consensus is $960.5B, matching the thesis reference. Revenue growth for FY2026 cannot be tested because the 10-Q is missing. The EPS 90-day change is aggregate only: current-year EPS down 0.9%, next-year EPS up 1.3%.
- [3] Gross margin above 50% and no new legal charge: cannot be tested. No gross margin series retrieved; the FTC and severance treatment is unestablished.

**Variant view and bear case (unverified)**
The firm's own model (2026-12-03, 12-month target $209.79, SELL) implies about 19% downside from $258.78. I have not validated its inputs, and I do not adopt it. The bear case that cannot yet be ruled out is that net debt rose sharply during 2026 (the reported but unverified debt change), so the thesis [1] cash-flow path would be at risk. The 19.8% reverse-DCF growth implied by the price, against about 15.7% consensus, is a model output, not a fact.

**What would change the recommendation**
- Verified 2026-09-30 balance sheet and nine-month cash flow (confirming or refuting the TTM FCF and debt figures). A confirmed net debt rise with negative FCF would support a sell view.
- Share count from a dated source, so a per-share valuation can be built.
- A reconciled FCF definition for FY2025 (resolving the $3,499mm gap) and FY2026 signposts for theses [0] and [1].
- Reconciled price history and a verified 2026-12-03 record.

**Blockers for the operator**
1. Add the Q3 FY2026 10-Q and FY2025 10-K metadata to the search index, or approve a named second source.
2. Provide the share count from a dated source.
3. Confirm which of the two pulls is authoritative for 2026-12-03, and supply the 2026-12-04 close if one exists.
4. Reconcile the $3,499mm FCF gap.

No target price, no thesis classification and no file citations should be used until these are resolved. The project is not complete.

TARGET PRICE: not determined
RECOMMENDATION: hold

TERMINATE
