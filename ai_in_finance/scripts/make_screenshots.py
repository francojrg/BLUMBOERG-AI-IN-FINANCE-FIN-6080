"""
Screenshots der laufenden App im festen Format (1440 px breit, Dark Mode), z. B. fuer das Deckblatt des Berichts.

Vorher: App starten (Start BLUMBOERG.bat) und das Demo-Portfolio auswaehlen. Einmalig: pip install playwright
Benutzt den installierten Microsoft Edge (kein zusaetzlicher Browser-Download noetig).

    python ai_in_finance/scripts/make_screenshots.py            (App unter http://localhost:8501)
    python ai_in_finance/scripts/make_screenshots.py http://localhost:8502

Ergebnis: ai_in_finance/docs/img/cover/1_portfolio_analysis.png, 2_company_research.png, 3_report_archive.png.
Bricht ab, wenn nicht das Demo-Portfolio aktiv ist (keine Screenshots eines privaten Depots).
"""
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "docs" / "img" / "cover"
URL = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8501").rstrip("/")
WIDTH = 1440


def settle(pg, extra=2500):
    """Warten, bis Streamlit fertig gerechnet hat (Status-Anzeige weg), dann kurz fuer Diagramme."""
    pg.wait_for_timeout(1500)
    try:
        pg.wait_for_selector('[data-testid="stStatusWidget"]', state="detached", timeout=90000)
    except Exception:
        pass
    pg.wait_for_timeout(extra)


def shot(pg, path, height, name):
    pg.set_viewport_size({"width": WIDTH, "height": height})
    pg.goto(f"{URL}/{path}")
    settle(pg)
    pg.screenshot(path=str(OUT / name))
    print("saved", OUT / name)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge", headless=True)
        except Exception:
            browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_context(viewport={"width": WIDTH, "height": 900}, color_scheme="dark").new_page()
        page.goto(f"{URL}/analysis")
        settle(page)
        if "DEMO" not in page.inner_text("body").upper():
            print("Stopped: the demo portfolio is not active. Select 'DEMO · Valley Forge' in the app and run again.")
            browser.close()
            sys.exit(1)

        shot(page, "analysis", 1560, "1_portfolio_analysis.png")
        shot(page, "research", 1560, "2_company_research.png")

        # Report archive: Mastercard-Annual-Report mit Faktencheck, Maus ueber einer gruenen Zahl
        try:
            page.set_viewport_size({"width": WIDTH, "height": 1150})
            page.goto(f"{URL}/chat")
            settle(page, 1500)
            page.get_by_placeholder("Search reports").fill("MA Annual")
            page.keyboard.press("Enter")
            settle(page, 1000)
            page.get_by_role("button", name=re.compile(r"^Annual Report")).first.click()
            settle(page, 1500)
            page.get_by_text("With fact check", exact=True).first.click()
            settle(page, 3000)
            frame = page.frame_locator("iframe").last
            num = frame.locator("span.num.ok").filter(has_text=re.compile(r"\$\d")).first
            num.scroll_into_view_if_needed()
            num.hover()
            page.wait_for_timeout(800)
            page.screenshot(path=str(OUT / "3_report_archive.png"))
            print("saved", OUT / "3_report_archive.png")
        except Exception as e:
            print(f"Report archive screenshot skipped ({type(e).__name__}: {e})")
        browser.close()


if __name__ == "__main__":
    main()
