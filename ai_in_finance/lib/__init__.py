"""Eigene Agenten und Tools fuer das AI-in-Finance-Projekt (aufbauend auf FinRobot)."""

try:                                    # Yahoo liefert bei manchen Firmen kein "Total Revenue" mehr (lib/yf_compat.py)
    from . import yf_compat as _yfc
    _yfc.apply()
except Exception:
    pass
