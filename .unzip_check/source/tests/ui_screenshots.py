"""Dev tool: start the app, open the sample-bill flow and save screenshots at phone and desktop widths.
Run from source/: .venv/bin/python tests/ui_screenshots.py  (needs `playwright install chromium`)."""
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
PORT = 8765
SIZES = {"phone": (390, 844), "desktop": (1280, 800)}
TALL = {"phone": 6500, "desktop": 3600}


def wait_up(url: str, tries: int = 60) -> None:
    for _ in range(tries):
        try:
            urllib.request.urlopen(url, timeout=1)
            return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("app did not start")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, STREAMLIT_BROWSER_GATHER_USAGE_STATS="false")
    proc = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app/streamlit_app.py", "--server.port", str(PORT),
                             "--server.headless", "true"], cwd=SOURCE, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_up(f"http://localhost:{PORT}/_stcore/health")
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for name, (w, h) in SIZES.items():
                page = browser.new_page(viewport={"width": w, "height": h})
                page.goto(f"http://localhost:{PORT}")
                page.wait_for_selector("text=Understand your electricity bill", timeout=30000)
                page.screenshot(path=str(OUT / f"{name}_1_upload.png"), full_page=True)
                overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                print(name, "upload horizontal overflow px:", overflow)
                btn = page.locator("button:has-text('sample'), button:has-text('Sample'), button:has-text('KESC'), "
                                   "button:has-text('K-Electric')").first
                btn.click()
                page.wait_for_selector("text=Pay Rs", timeout=120000)
                page.wait_for_timeout(1500)
                page.set_viewport_size({"width": w, "height": TALL[name]})
                page.wait_for_timeout(2500)
                page.screenshot(path=str(OUT / f"{name}_2_result.png"))
                print(name, "result horizontal overflow px:",
                      page.evaluate("document.documentElement.scrollWidth - window.innerWidth"))
                page.close()
            for route in ("compare", "create_results", "help"):
                page = browser.new_page(viewport={"width": 390, "height": 1800})
                page.goto(f"http://localhost:{PORT}/{route}")
                page.wait_for_timeout(4000)
                page.screenshot(path=str(OUT / f"phone_page_{route}.png"))
                print(route, "overflow px:", page.evaluate("document.documentElement.scrollWidth - window.innerWidth"))
                page.close()
            page = browser.new_page(viewport={"width": 390, "height": 1500})
            page.goto(f"http://localhost:{PORT}")
            page.wait_for_selector("text=Understand your electricity bill", timeout=30000)
            page.get_by_text("اردو", exact=True).first.click()
            page.wait_for_selector("text=اپنا بجلی کا بل", timeout=30000)
            page.wait_for_timeout(1500)
            page.screenshot(path=str(OUT / "phone_urdu_1_upload.png"))
            print("urdu overflow px:", page.evaluate("document.documentElement.scrollWidth - window.innerWidth"))
            browser.close()
    finally:
        proc.terminate()
    return 0


if __name__ == "__main__":
    sys.exit(main())
