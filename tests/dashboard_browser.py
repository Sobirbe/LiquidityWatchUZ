"""Browser smoke test using synthetic fixture only."""
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from liquiditywatch.dashboard import render
from test_dashboard import fixture

with tempfile.TemporaryDirectory() as td:
    db=Path(td)/"test.sqlite"
    fixture(db)
    out=Path(td)/"preview.html"
    render(db,out)
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page(viewport={"width":1440,"height":900})
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(out.as_uri())
        # Dynamic chart: series toggles, presets, hover tooltip, shown-data CSV
        assert page.locator("#dynControls .dyn-chip").count()>=6
        assert page.locator('#dynControls button[data-preset="1Y"]').count()==1
        page.locator('#dynControls input[data-series="index"]').check()
        page.locator('#dynControls button[data-preset="all"]').click()
        page.locator("#plot").scroll_into_view_if_needed()
        box=page.locator("#plot").bounding_box()
        page.mouse.move(box["x"]+box["width"]*0.5,box["y"]+40)
        page.wait_for_timeout(200)
        assert page.locator(".dyn-tip:visible").count()>=1
        assert "2026" in page.locator(".dyn-tip:visible").first.inner_text()
        with page.expect_download() as dl:
            page.locator("#dynControls button").filter(has_text="CSV").click()
        assert dl.value.suggested_filename.endswith(".csv")
        assert "UZONIA" in open(dl.value.path(),encoding="utf-8").readline()
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang)
            for i in range(3):
                page.locator("nav button").nth(i).click()
                for j in range(page.locator("#choices button").count()):
                    page.locator("#choices button").nth(j).click()
                    assert page.locator("#plot").evaluate("(c)=>c.width>0 && c.height>0")
        page.locator("nav button").nth(1).click()
        page.locator("#subnav button").nth(1).click()
        assert page.locator("#rings .donut").count()==2
        assert page.locator("#rings").inner_text().find("66%")>=0
        page.locator("#range").select_option("2026-Q1")
        assert "81%" in page.locator("#rings").inner_text()
        page.locator("nav button").nth(0).click()
        assert page.locator("#table tr").count()==3
        # B13: methodology institutional-breaks timeline renders (fixture has
        # no snapshot breaks, so the table is header-only, never an error)
        page.locator("nav button").last.click()
        page.wait_for_timeout(200)
        method_tabs=page.locator("#methods .reportTools button")
        assert method_tabs.count()==4, method_tabs.count()
        method_tabs.nth(3).click()
        page.wait_for_timeout(200)
        assert page.locator("#methods table tr").count()>=1
        assert page.locator("#methods button").filter(has_text="CSV").count()>=1
        page.set_viewport_size({"width":390,"height":844})
        page.wait_for_timeout(150)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        assert not errors, errors
        browser.close()
