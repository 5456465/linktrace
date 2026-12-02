"""Capture three submission screenshots from a running LinkTrace UI."""

import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    parser.add_argument("--output", type=Path, default=Path("docs/screenshots"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            page.goto(args.url)
            page.get_by_role("button", name="Run research").click()
            rows = page.locator("#table-body tr")
            expect(rows).to_have_count(4, timeout=60_000)
            page.locator(".facts").screenshot(path=args.output / "facts.png")

            page.get_by_role("button", name="164,683", exact=True).click()
            expect(page.get_by_role("link", name="Open original SEC filing")).to_be_visible()
            page.locator("#evidence-panel").screenshot(path=args.output / "evidence.png")

            page.get_by_role("button", name="Marvin R. Ellison", exact=True).first.click()
            expect(page.locator("#graph")).to_contain_text("Home Depot 2014 Form 8-K")
            page.get_by_text("Cypher and parameters", exact=True).click()
            page.locator(".graph-card").screenshot(path=args.output / "graph.png")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
