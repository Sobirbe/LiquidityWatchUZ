"""Browser smoke test using synthetic fixture only."""
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from liquiditywatch.dashboard import load_data,render,render_data
from liquiditywatch.structural_breaks import build_structural_breaks
from liquiditywatch.commentary import build_commentary
from test_dashboard import fixture
from liquiditywatch.liquidity_decomposition import build_decomposition
from liquiditywatch.liquidity_regimes import build_regimes
from liquiditywatch.comparisons import build_comparisons
from liquiditywatch.indicator_registry import load_research_input
from test_liquidity_decomposition import fixture as decomposition_fixture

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
        # B15: analytical homepage hierarchy, generic KPI row hidden on Home
        assert page.locator("#landing .home-sec").count()==8
        assert page.locator("#kpis").is_hidden()
        page.locator("#lang").select_option("en"); page.wait_for_timeout(200)
        home_text=page.locator("#landing").inner_text()
        for text in ("Current conditions","Structural liquidity",
                     "Momentum and funding pressure","Policy stance","Drivers",
                     "Outlook","No forecast published",
                     "Data quality and freshness"):
            assert text in home_text, text
        for lang in ("ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang); page.wait_for_timeout(200)
            assert page.locator("#landing .home-sec h2").first.inner_text().strip()
        # B13: breaks timeline + chart annotation toggle, rendered from the
        # real registry payload injected into the fixture snapshot
        data=load_data(db)
        data["structural_breaks"]=build_structural_breaks()
        data["commentary"]=build_commentary(data)
        data["release"]={"generated_at":"2026-12-25T00:00:00+00:00"}
        out2=Path(td)/"breaks.html"; render_data(data,out2)
        page.goto(out2.as_uri()); page.wait_for_timeout(400)
        toggle=page.locator("#dynControls button").filter(has_text="Institutsional")
        assert toggle.count()==1
        toggle.first.click(); page.wait_for_timeout(150)
        assert toggle.first.get_attribute("aria-pressed")=="false"
        page.locator("nav button").last.click(); page.wait_for_timeout(300)
        method_tabs=page.locator("#methods .reportTools button")
        assert method_tabs.count()>=4, method_tabs.count()
        method_tabs.nth(3).click(); page.wait_for_timeout(300)
        assert page.locator("#methods table tr").count()==20
        assert page.locator("#methods button").filter(has_text="CSV").count()>=1
        # B14: commentary panel in Reports, all languages + download
        page.locator("nav button").nth(5).click(); page.wait_for_timeout(300)
        assert page.locator("#commentaryPanel li").count()>=1
        assert page.locator("#commentaryPanel .claim").count()>=1
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang); page.wait_for_timeout(200)
            assert page.locator("#commentaryPanel li").first.inner_text().strip()
        with page.expect_download() as dl:
            page.locator("#commentaryPanel button").filter(has_text="TXT").click()
        assert dl.value.suggested_filename.endswith(".txt")
        # B16: interactive waterfall, three layers, unavailable not zero
        series,structural,reviews,autonomous=decomposition_fixture()
        data["series"].update(series)
        data["structural_liquidity"]=structural
        data["liquidity_decomposition"]=build_decomposition(
            series,structural,reviews,autonomous)
        data["quarterly_reviews"]=reviews
        data["liquidity_regimes"]=build_regimes(data)
        out3=Path(td)/"waterfall.html"; render_data(data,out3)
        page.goto(out3.as_uri()); page.wait_for_timeout(400)
        page.evaluate("goTab(2); choice=2; render()"); page.wait_for_timeout(400)
        assert page.locator("#decompositionWaterfall").count()==1
        assert page.locator("#decompositionWaterfall rect[data-step]").count()==5
        assert "87.30" in page.locator("#waterfallTable").inner_text()
        page.locator('#waterfallControls button[data-layer="autonomous_account"]').click()
        page.wait_for_timeout(300)
        assert page.locator("#decompositionWaterfall rect[data-step]").count()>=7
        assert "—" in page.locator("#waterfallTable").inner_text()
        page.locator('#waterfallControls button[data-layer="certified_daily_endpoints"]').click()
        page.wait_for_timeout(300)
        assert page.locator("#waterfallControls select").count()==2
        page.locator("#decompositionWaterfall rect[data-step]").nth(1).focus()
        page.wait_for_timeout(150)
        assert page.locator("#waterfallDetail").inner_text().strip()
        page.locator('#waterfallControls button[data-layer="quarterly_identity"]').click()
        page.wait_for_timeout(300)
        page.locator("#decompositionQuarter").select_option("2026-Q2")
        page.wait_for_timeout(300)
        assert "—" in page.locator("#waterfallTable").inner_text()
        with page.expect_download() as dl:
            page.locator("#decompositionPanel button").filter(has_text="CSV").first.click()
        assert dl.value.suggested_filename.startswith("liquidity-waterfall-")
        with page.expect_download() as dl:
            page.locator("#decompositionPanel button").filter(has_text="PNG").first.click()
        assert dl.value.suggested_filename.endswith(".png")
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang); page.wait_for_timeout(250)
            assert page.locator("#waterfallControls").inner_text().strip()
            assert page.locator("#decompositionWaterfall").count()==1
        # B17: descriptive regime panel, quarterly + monthly + sensitivity
        assert page.locator("#regimePanel").count()==1
        assert page.locator("#regimeQuarterlyTable tr").count()>=2
        assert page.locator("#regimeSensitivityTable tr").count()==5
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang); page.wait_for_timeout(250)
            assert page.locator("#regimePanel h2").inner_text().strip()
        with page.expect_download() as dl:
            page.locator("#regimePanel button").filter(has_text="CSV").click()
        assert dl.value.suggested_filename=="liquidity-regimes.csv"
        # B18: indicator comparisons panel in Research
        data["policy"]={"intervals":[["2026-01-01","2026-12-31",14.0]],
                        "source":"https://cbu.uz/policy","disputed":[]}
        data["series"]["uzonia/daily:rate"]={
            "source":"https://cbu.uz/uzonia",
            "points":[["2026-03-31",13.9],["2026-06-30",14.1]]}
        data["comparisons"]=build_comparisons(data,load_research_input())
        out4=Path(td)/"comparisons.html"; render_data(data,out4)
        page.goto(out4.as_uri()); page.wait_for_timeout(400)
        page.evaluate("goTab(8)")
        page.wait_for_selector("#comparisonPanel",timeout=10000)
        page.wait_for_function("document.querySelector('#comparisonPanel').dataset.matchedN!==undefined",timeout=10000)
        assert page.locator("#comparisonPanel").count()==1
        assert page.locator("#comparisonFreq").count()==1
        assert page.locator("#comparisonSeries0").count()==1
        assert page.locator("#comparisonPanel").get_attribute(
            "data-matched-n")=="2"
        assert page.locator("#comparisonAssocTable tr").count()>=2
        assert page.locator("#comparisonUnavailableTable tr").count()==9
        page.locator("#comparisonTransform").select_option("zscore")
        page.wait_for_timeout(300)
        assert page.locator("#comparisonPanel").get_attribute(
            "data-transform")=="zscore"
        page.locator("#comparisonFreq").select_option("quarterly")
        page.wait_for_timeout(300)
        assert "—" in page.locator("#comparisonAssocTable").inner_text()
        with page.expect_download() as dl:
            page.locator("#comparisonCsv").click()
        assert dl.value.suggested_filename.startswith(
            "LiquidityWatch-comparisons-quarterly-")
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang)
            page.wait_for_timeout(250)
            assert page.locator("#comparisonPanel h2").inner_text().strip()
        page.set_viewport_size({"width":390,"height":844})
        page.wait_for_timeout(150)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        assert not errors, errors
        browser.close()
