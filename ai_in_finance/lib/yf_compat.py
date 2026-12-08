"""
Ausgleich fuer eine Aenderung der Yahoo-Daten (bemerkt am 8. Dezember 2026).

Seit dem 8.12. fehlt in Yahoos Gewinn- und Verlustrechnung bei manchen Firmen (Mastercard, Spotify) die Zeile
"Total Revenue"; es gibt nur noch "Operating Revenue" mit demselben Wert. Bewertungsgrafik, Reverse DCF, Prognosemodell
und Kennzahlen lesen "Total Revenue" und brachen ab ("Keine Geschaeftsjahre vor dem Einreichungsdatum verfuegbar").

apply() ergaenzt die fehlende Zeile an einer Stelle fuer alle Aufrufer: yfinance.Ticker.get_income_stmt (darauf
beruhen income_stmt, financials, quarterly_income_stmt usw.). Fehlt "Total Revenue" und gibt es "Operating Revenue",
wird die Zeile kopiert. Steht "Total Revenue" da, aendert sich nichts. Wird beim Import von lib einmal ausgefuehrt.
"""
_APPLIED = False
PAIRS = [("Total Revenue", "Operating Revenue"), ("TotalRevenue", "OperatingRevenue")]


def fill_total_revenue(df):
    try:
        import pandas as pd
        if not isinstance(df, pd.DataFrame) or df.empty:
            return df
        for want, have in PAIRS:
            if want not in df.index and have in df.index:
                df = pd.concat([df.loc[[have]].rename(index={have: want}), df])
    except Exception:
        pass
    return df


def apply():
    global _APPLIED
    if _APPLIED:
        return True
    try:
        from yfinance.base import TickerBase
    except Exception:
        return False
    orig = TickerBase.get_income_stmt
    if getattr(orig, "_total_revenue_fill", False):
        _APPLIED = True
        return True

    def get_income_stmt(self, as_dict=False, pretty=False, freq="yearly"):
        df = fill_total_revenue(orig(self, False, pretty, freq))
        return df.to_dict() if as_dict and hasattr(df, "to_dict") else df

    get_income_stmt._total_revenue_fill = True
    get_income_stmt.__doc__ = orig.__doc__
    TickerBase.get_income_stmt = get_income_stmt
    _APPLIED = True
    return True
