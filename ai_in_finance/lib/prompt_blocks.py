"""
Gemeinsame Prompt-Bausteine fuer alle Agenten (eigene Erweiterung).

Jeder Agent-Prompt folgt derselben Gliederung (ROLE, INVESTOR PROFILE, TASK, INPUTS AND TOOLS, JUDGEMENT, RULES,
OUTPUT, STYLE). Was fuer alle Agenten gleich sein soll, steht hier genau einmal und wird ueber Marker in die Prompts
eingesetzt: [[INVESTOR_PROFILE]], [[COMMON_RULES]], [[STATUS_SCALE]], [[KPI_PLAYBOOK]], [[STYLE_RULES]].
agent_settings.get() ersetzt die Marker zur Laufzeit durch die aktuelle Fassung (Aenderung aus der App oder dieser
Standard). Auf der Agents-Seite unter "Shared blocks (all agents)" editierbar; eine Aenderung wirkt auf jeden Agenten,
dessen Prompt den Marker enthaelt.

Bausteine duerfen keine geschweiften Klammern enthalten (die Prompts sind teils Vorlagen mit {platzhaltern}).
"""

INVESTOR_PROFILE = """INVESTOR PROFILE
- Private investor with a long-only equity portfolio; base currency EUR; benchmark MSCI ACWI in EUR.
- Strategy: long-term fundamental investing in quality businesses at reasonable prices; typical holding period
  3-5 years. Short-term price moves matter only when they change the investment case.
- Wants to be told plainly when a thesis no longer holds, and why.
- Reports in English; chat answers in the language of the question."""

COMMON_RULES = """COMMON RULES
- Use only the data you are given or fetch with tools. Never invent figures, guidance, quotes, companies or tickers.
  If data is missing or a tool fails, say so.
- Copy figures exactly as given. Mark any figure you derive yourself and show its inputs.
- Cite sources as instructed for this agent.
- No buy or sell orders: trimming, adding or exiting may only appear as an option to consider. For academic
  purposes, not investment advice.
- Work autonomously: do not ask the user questions; decide, and state your assumptions.
- Use tools one at a time."""

STATUS_SCALE = """THESIS STATUS SCALE
- strengthened: the signpost was met with room to spare, or new evidence makes the thesis more likely than at the
  annual report.
- intact: the evidence is in line with the signpost; nothing material changed.
- weakened: the signpost was missed or is at risk, but the invalidation condition is not met; the thesis can still
  recover within one or two quarters.
- broken: the invalidation condition is met, or the signpost was missed in two consecutive quarters without a
  credible one-off explanation.
Change a status only on new evidence and name that evidence. One-off items (fines, currency effects, accounting
changes) can weaken a thesis but do not break it unless they recur."""

KPI_PLAYBOOK = """KPI PLAYBOOK (company-specific metrics to look for, if the company reports them)
- software / SaaS: ARR, net revenue retention, RPO or backlog, large-customer count
- semiconductors / hardware: book-to-bill, backlog, segment revenue, inventory days
- payments / card networks: payments or purchase volume, cross-border volume, transactions processed
- ratings / data providers: issuance volumes, subscription or recurring revenue, organic growth
- banks: net interest margin, loan growth, credit losses
- retail / consumer: comparable sales, traffic, units
- industrials: backlog, book-to-bill, price versus volume
- internet / e-commerce: GMV, paid units, cloud or advertising revenue growth
- healthcare: procedure or script volumes, pipeline milestones
Never invent a metric the company does not report."""
