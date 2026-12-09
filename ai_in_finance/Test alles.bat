@echo off
REM Alle Pruefungen ohne Modellaufruf und ohne Kosten: Syntax, JavaScript, Platzhalter, Periodenpruefung,
REM Formelregel, Seitentest. Mit --quick nur die Seiten statt jeder Firma mit jedem Reiter.
cd /d "%~dp0\.."
call .venv\Scripts\activate.bat
set PYTHONIOENCODING=utf-8
python ai_in_finance\scripts\check_all.py %*
echo.
pause
