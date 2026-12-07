"""
Gemeinsame Stilregeln fuer alle Agenten (abgeleitet aus Investor-Letters von Fundsmith, Giverny, Pershing Square und
Greenlight; siehe Projekt-Dokument 'letter-leitfaden'). Werden an System-Prompts bzw. Aufgaben angehaengt.
"""
STYLE_RULES = (
    "WRITING STYLE (like the best investor letters): lead with the result and the numbers, then the explanation. "
    "Discuss problems before successes. Explain shortfalls with named, specific causes - an explanation, not an excuse. "
    "Give every number its context (period, comparison, source). Name what would prove a view wrong. Write plainly: no "
    "promotional words (e.g. 'compelling', 'highly attractive', 'exceptional'), no filler, no generic disclaimers in the "
    "body. Mark any rough or back-of-the-envelope calculation as illustrative. Never invent motives, facts or figures "
    "that are not in the provided data. "
    "DERIVED FIGURES: a figure that is not written in the data but that you calculated yourself (ratio, margin, growth "
    "rate, difference, sum, multiple) gets its calculation directly after it, in exactly this form: "
    "67.9% (derived: operating income 20,095 / revenue 29,591) or 55.0% (derived: revenue 71,089 / prior-year revenue "
    "45,872 - 1). Name each input, use only + - * / and brackets, and use inputs that appear in the data. Python "
    "recalculates every formula; a figure that its formula does not reproduce is reported back to you as an error. "
    "Figures copied from the data get no formula."
)
