"""Dev tool: drive every feature of the app in a real headless browser and print PASS/FAIL per step.
Run from source/:  .venv/bin/python tests/ui_full_check.py   (needs `playwright install chromium`)"""
from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

SOURCE = Path(__file__).resolve().parents[1]
OUT = SOURCE / "docs" / "ui_screenshots"
PORT = 8766
BASE = f"http://localhost:{PORT}"
results: list[tuple[str, bool, str]] = []


def step(name, fn):
    try:
        fn()
        results.append((name, True, ""))
        print("PASS", name)
    except Exception as e:  # noqa: BLE001
        results.append((name, False, str(e)[:200]))
        print("FAIL", name, "->", str(e)[:200].replace("\n", " "))


def wait_up():
    for _ in range(60):
        try:
            urllib.request.urlopen(f"{BASE}/_stcore/health", timeout=1)
            return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("app did not start")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, STREAMLIT_BROWSER_GATHER_USAGE_STATS="false")
    proc = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app/streamlit_app.py", "--server.port",
                             str(PORT), "--server.headless", "true"], cwd=SOURCE, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_up()
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 390, "height": 4200})

            def home():
                page.goto(BASE)
                page.wait_for_selector("text=Understand your electricity bill", timeout=30000)
            step("1 home page opens", home)

            def sample():
                page.get_by_role("button", name="Try a K-Electric sample").click()
                page.wait_for_selector("text=Pay Rs", timeout=120000)
                page.wait_for_selector("text=We read your bill twice", timeout=30000)
            step("2 sample bill: hero + trust banner", sample)

            def details():
                page.get_by_text("Checks we ran").click()
                page.wait_for_timeout(500)
                page.get_by_text("Show all details").click()
                page.wait_for_selector("text=Technical view", timeout=10000)
                for text in ("Meter readings", "What you're paying for", "Charges", "Taxes and duties", "Your use over time"):
                    page.get_by_text(text, exact=True).first.wait_for(state="visible", timeout=10000)
            step("3 details, checks, charts", details)

            def pill():
                page.get_by_role("button", name="How much tax am I paying?").click()
                page.wait_for_selector("text=Taxes and duties total", timeout=60000)
                page.wait_for_selector("text=Based only on this bill", timeout=10000)
            step("4 suggested question answered", pill)

            def worked_out():
                page.get_by_text("How we worked this out").first.click()
            step("5 'How we worked this out' opens", worked_out)

            def typed():
                box = page.get_by_placeholder("Type your question")
                box.fill("How much will I save if I use 50 fewer units?")
                box.press("Enter")
                page.wait_for_selector("text=Estimate:", timeout=120000)
            step("6 typed question gives an estimate", typed)

            def typed_fallback():
                box = page.get_by_placeholder("Type your question")
                box.fill("What does MUCT mean on my bill?")
                box.press("Enter")
                page.wait_for_selector("text=MUCT", timeout=120000)
            step("7 another typed question", typed_fallback)
            page.screenshot(path=str(OUT / "check_phone_full_result.png"))

            def start_over():
                page.get_by_role("button", name="Start over with another bill").click()
                page.wait_for_selector("text=Add your bill photo", timeout=30000)
            step("8 start over returns to upload", start_over)

            def urdu():
                page.get_by_text("اردو", exact=True).first.click()
                page.wait_for_selector("text=اپنا بجلی کا بل", timeout=30000)
                page.get_by_text("English", exact=True).first.click()
                page.wait_for_selector("text=Understand your electricity bill", timeout=30000)
            step("9 Urdu and back to English", urdu)

            def compare():
                page.goto(f"{BASE}/compare")
                page.wait_for_selector("text=Compare two bills", timeout=30000)
                boxes = page.get_by_role("combobox")
                boxes.nth(0).click()
                page.get_by_role("option").nth(0).click()
                page.wait_for_timeout(1500)
                boxes.nth(1).click()
                page.get_by_role("option").nth(1).click()
                page.wait_for_selector("text=Bill B", timeout=60000)
                page.get_by_text("What changed", exact=True).first.wait_for(state="visible", timeout=120000)
            step("10 compare two sample bills", compare)
            page.screenshot(path=str(OUT / "check_phone_compare.png"))

            def results_page():
                page.goto(f"{BASE}/create-results")
                page.wait_for_selector("text=Create result files", timeout=30000)
                page.get_by_role("button", name="Create result files").click()
                page.get_by_text("level1.csv").first.wait_for(state="visible", timeout=280000)
                page.get_by_role("button", name="Download").first.wait_for(state="visible", timeout=60000)
            step("11 Create Result Files page runs", results_page)
            page.screenshot(path=str(OUT / "check_phone_create_results.png"))

            def help_page():
                page.goto(f"{BASE}/help")
                page.wait_for_selector("text=What does this app do", timeout=30000)
            step("12 Help page", help_page)
            browser.close()
    finally:
        proc.terminate()
    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} steps passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
