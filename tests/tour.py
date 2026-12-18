"""Capture a specialist search and a paired study against a temporary database.

Usage: python tests/tour.py [directory]. Only the fixed, fictional sample is used.
"""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from system import service

SAMPLE = "A heart doctor who can see Sam soon"
STUDY_SEED = 234459761  # OS draw recorded for the small interactive comparison.


def capture(url, out):
    out.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as tool:
        browser = tool.chromium.launch()
        page = browser.new_page(
            viewport={"width": 402, "height": 874},
            device_scale_factor=2,
            has_touch=True,
            is_mobile=True,
            reduced_motion="reduce",
            color_scheme="light",
            timezone_id="America/New_York",
            locale="en-US",
        )

        def shot(name, *, full=False):
            page.evaluate("document.fonts.ready")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(path=out / f"{name}.png", full_page=full, animations="disabled")

        def tap(name):
            button = page.get_by_role("button", name=name, exact=True)
            expect(button).to_be_visible()
            button.tap()

        def title(text):
            expect(page.locator("h1")).to_have_text(text)

        page.goto(url)
        title("Find a specialist for Sam")
        page.locator(".hero").evaluate("img => img.decode()")
        shot("search")
        tap(SAMPLE)
        title("Willow Falls Pediatrics")
        expect(page.locator(".metrics")).to_contain_text("11 days")
        shot("office")
        tap("See backup options")
        title("Which Juniper plan does Sam have?")
        expect(page.locator("#preview-ppo")).to_contain_text("Meadow Landing")
        expect(page.locator("#preview-hmo")).to_contain_text("Cedar Landing")
        shot("plans")
        tap("Juniper PPO")
        title("Offices to check")
        expect(page.locator("article").nth(1)).to_contain_text("Meadow Landing")
        shot("backups", full=True)
        tap("Save this office Willow Falls Pediatrics")
        expect(page.locator("#saved")).to_contain_text("1")
        page.reload()
        title("Offices to check")
        page.locator("#saved").tap()
        expect(page.locator("dialog")).to_contain_text("Willow Falls")
        page.locator("dialog [data-action=open]").tap()
        expect(page.locator("dialog h2").first).to_have_text("Willow Falls Pediatrics")
        drawer = page.locator("dialog")
        sources = drawer.locator("summary").filter(has_text="Where this came from")
        sources.tap()
        expect(drawer.locator("section time").first).to_be_visible()
        expect(drawer.locator(".report").last).to_be_in_viewport(ratio=1)
        shot("evidence")
        sources.tap()
        page.emulate_media(color_scheme="dark")
        drawer.locator(".call summary").tap()
        expect(drawer.locator(".script")).to_contain_text("Juniper PPO")
        expect(drawer.get_by_role("button", name="Copy questions")).to_be_in_viewport(ratio=1)
        shot("saved")
        page.keyboard.press("Escape")

        page = browser.new_page(
            viewport={"width": 1220, "height": 910}, device_scale_factor=1.5,
            color_scheme="light", locale="en-US", reduced_motion="reduce",
        )
        page.goto(url + "/eval")
        page.get_by_text("Eligible first leads").wait_for()
        page.locator("#seed").fill(str(STUDY_SEED))
        page.get_by_role("button", name="Run study").click()
        expect(page.locator("#status")).to_contain_text(f"seed {STUDY_SEED}")
        expect(page.locator("#out .metric")).to_have_count(2)
        shot("study", full=True)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, default=Path("captures"))
    args = parser.parse_args()
    with TemporaryDirectory() as tmp, service(Path(tmp) / "tour.sqlite") as http:
        capture(str(http.base_url), args.directory)
