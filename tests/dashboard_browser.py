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
from liquiditywatch.forecast_feasibility import build_feasibility
from liquiditywatch.forecast_benchmarks import build_benchmarks
from liquiditywatch.forecast_models import build_models
from liquiditywatch.forecast_backtest import build_backtest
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
        # Home: one working corridor chart, toggles, presets, tooltip, CSV
        for sel in (".dyn-chip","[data-csv]","[data-png]"):
            assert page.locator("#landing "+sel).first.is_hidden(), sel
        assert page.locator('#landing [data-preset]:visible').count()==4
        page.locator('#landing button[data-preset="all"]').click()
        page.locator("#landing canvas").scroll_into_view_if_needed()
        box=page.locator("#landing canvas").bounding_box()
        page.mouse.move(box["x"]+box["width"]*0.5,box["y"]+40)
        page.wait_for_timeout(200)
        assert page.locator(".dyn-tip:visible").count()>=1
        assert "2026" in page.locator(".dyn-tip:visible").first.inner_text()
        with page.expect_download() as dl:
            page.evaluate("goTab(9)"); page.locator("#simple [data-csv]").click()
        assert dl.value.suggested_filename.endswith(".csv")
        assert "UZONIA" in open(dl.value.path(),encoding="utf-8").readline()
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang)
            for i,sub in ((0,None),(4,2),(4,4)):
                page.locator("nav button").nth(i).click()
                if sub is not None: page.locator("#subnav button").nth(sub).click()
                for j in range(page.locator("#choices button").count()):
                    page.locator("#choices button").nth(j).click()
                    assert page.locator("#plot").evaluate("(c)=>c.width>0 && c.height>0")
                if i==0:
                    assert page.locator("#landing canvas").evaluate(
                        "(c)=>c.width>0 && c.height>0")
        page.locator("#nav button").nth(4).click()
        page.locator("#subnav button").nth(3).click()
        assert page.locator("#rings .donut").count()==2
        from playwright.sync_api import expect
        for quarter, borrower in [('2026-Q3', 66), ('2026-Q1', 81)]:
            page.locator("#range").select_option(quarter)
            record = page.evaluate("q=>DATA.concentration.find(r=>r.quarter===q)", quarter)
            assert record["borrow_top3"] == borrower
            for i, key in enumerate(("borrow_top3", "lend_top3")):
                expected = page.evaluate("v=>fmt(v)+'%'", record[key])
                expect(page.locator("#rings .donut strong").nth(i)).to_have_text(expected)
        page.locator("#nav button").nth(0).click()
        # Today page: one chart, two tables, own headline; detail lives elsewhere.
        assert page.locator("#landing canvas").count()==1
        assert page.locator("#landing .today-table").count()==2
        assert page.locator(".heading").is_hidden()
        assert page.locator("#kpis").is_hidden()
        assert page.locator("#standardPanels").is_hidden()
        page.locator("#lang").select_option("en"); page.wait_for_timeout(200)
        home_text=page.locator("#landing").inner_text()
        for text in ("UZONIA and the interest-rate corridor",
                     "Liquidity, trillion soum","Overnight deals",
                     "Rates data"):
            assert text in home_text, text
        import re as _re
        assert not _re.search(r"\bB\d{2}\b",home_text), home_text
        for lang in ("ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang); page.wait_for_timeout(200)
            assert page.locator("#landing .today-sec h2").first.inner_text().strip()
        # B13: breaks timeline + chart annotation toggle, rendered from the
        # real registry payload injected into the fixture snapshot
        data=load_data(db)
        data["structural_breaks"]=build_structural_breaks()
        data["commentary"]=build_commentary(data)
        data["release"]={"generated_at":"2026-12-25T00:00:00+00:00"}
        data["programme5"]={"corridor":{"width_pp":2.0,
            "effective_from":"2021-08-01","source":"https://cbu.uz/"}}
        out2=Path(td)/"breaks.html"; render_data(data,out2)
        page.goto(out2.as_uri()); page.wait_for_timeout(400)
        # Corridor bounds shown by default, inside the chart scale
        assert page.locator('#landing input[data-series="floor"]').is_checked()
        assert page.locator('#landing input[data-series="ceiling"]').is_checked()
        page.evaluate("goTab(3); choice=2; render()"); page.wait_for_timeout(300)
        toggle=page.locator("#dynControls button").filter(has_text="Institutsional")
        assert toggle.count()==1
        toggle.first.click(); page.wait_for_timeout(150)
        assert toggle.first.get_attribute("aria-pressed")=="false"
        page.evaluate("goTab(7)"); page.wait_for_timeout(300)
        method_tabs=page.locator("#methods .reportTools button")
        assert method_tabs.count()>=4, method_tabs.count()
        method_tabs.nth(3).click(); page.wait_for_timeout(300)
        assert page.locator("#methods table tr").count()==20
        assert page.locator("#methods button").filter(has_text="CSV").count()>=1
        # B14: commentary panel in Reports, all languages + download
        page.evaluate("goTab(6)"); page.wait_for_timeout(300)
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
            import re
            heading = page.locator("#regimePanel h2")
            expect(heading).to_be_visible()
            expect(heading).to_have_text(re.compile(r"\S"))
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
        data["forecast_feasibility"]=build_feasibility(data,load_research_input())
        data["forecast_benchmarks"]=build_benchmarks(data,load_research_input(),data["forecast_feasibility"])
        data["forecast_models"]=build_models(data,load_research_input(),data["forecast_feasibility"])
        data["forecast_backtest"]=build_backtest(data,load_research_input(),data["forecast_feasibility"])
        _band=lambda lo,hi:{"low":lo,"high":hi,"backtest_coverage":0.8,"backtest_coverage_n":50}
        data["forecast_publication"]={"schema":1,"classification":"model_projection_not_official",
         "summary":{"published":1,"suppressed":0,"origin":"2026-06-30"},
         "forecasts":[{"id":"uzonia/daily:rate","names":{"uz":"UZONIA","en":"UZONIA","ru":"UZONIA"},
          "unit":"percent","horizon":"7d","steps":5,"origin":"2026-06-30",
          "estimated_target_date":"2026-07-07","last_observed":14.1,"central":14.0,
          "bands":{"50":_band(13.9,14.1),"80":_band(13.8,14.2),"95":_band(13.6,14.4)},
          "method":"moving_average","status":"published",
          "backtest":{"mae":0.2},"input_sha256":"x","label":"model_projection_not_official"}],
         "suppressed_research_only":[],"unavailable":[]}
        from liquiditywatch.scenario_simulator import BOUNDS as _SB
        data["scenario_simulator"]={"schema":1,"classification":"accounting_simulation_not_prediction",
         "baseline":{"date":"2026-06-30","C_tn":20.0,"R_tn":18.0,"A_tn":50.0,"P_tn":1.0,"L_tn":51.0,
          "policy_rate_percent":14.0,"reserve_ratio_nc_percent":4.0,"reserve_ratio_fx_percent":7.0,
          "averaging_ratio":1.0,"uzonia_percent":13.9,"uzonia_date":"2026-06-30"},
         "bounds":_SB,"presets":[{"id":"baseline","inputs":{},"result":{}},
          {"id":"fiscal_injection_10tn","inputs":{"fiscal_tsa_tn":10.0},"result":{}}],
         "summary":{"status":"available","baseline_date":"2026-06-30","baseline_L_tn":51.0,"presets":2}}
        data["forecast_operations"]={"schema":1,"classification":"forecast_operations_monitoring",
         "state":"published","current_vintage_id":"fc-test","vintages":[],"vintages_truncated":0,
         "monitoring":{"matured":[],"verdicts":[]},
         "summary":{"state":"published","vintages":1,"current_vintage_id":"fc-test",
          "matured_cells":0,"degraded_cells":0,"published_cells":1}}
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
        # B22: forecast feasibility panel, no future values
        assert page.locator("#forecastPanel").count()==1
        assert page.locator("#forecastFeasibilityTable tr").count()>=2
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang)
            page.wait_for_timeout(250)
            assert page.locator("#forecastPanel h2").inner_text().strip()
        page.locator("#lang").select_option("en"); page.wait_for_timeout(250)
        with page.expect_download() as dl:
            page.locator("#forecastFeasibilityCsv").click()
        assert dl.value.suggested_filename=="LiquidityWatch-forecast-feasibility.csv"
        # B23: benchmark diagnostics panel, selectors + CSV
        assert page.locator("#benchmarkPanel").count()==1
        assert page.locator("#benchmarkTable tr").count()==9
        assert page.locator("#benchmarkTarget").count()==1
        assert page.locator("#benchmarkHorizon").count()==1
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang)
            page.wait_for_timeout(250)
            assert page.locator("#benchmarkPanel h2").inner_text().strip()
        page.locator("#lang").select_option("en"); page.wait_for_timeout(250)
        with page.expect_download() as dl:
            page.locator("#benchmarkCsv").click()
        assert dl.value.suggested_filename=="LiquidityWatch-forecast-benchmarks.csv"
        # B24: model specifications panel, no future values
        assert page.locator("#modelPanel").count()==1
        assert page.locator("#modelTable tr").count()>=2
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang)
            page.wait_for_timeout(250)
            assert page.locator("#modelPanel h2").inner_text().strip()
        page.locator("#lang").select_option("en"); page.wait_for_timeout(250)
        with page.expect_download() as dl:
            page.locator("#modelCsv").click()
        assert dl.value.suggested_filename=="LiquidityWatch-forecast-models.csv"
        # B25: rolling-origin backtest panel, no future values
        assert page.locator("#backtestPanel").count()==1
        assert page.locator("#backtestTable tr").count()==15
        assert page.locator("#backtestTarget").count()==1
        assert page.locator("#backtestHorizon").count()==1
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang)
            page.wait_for_timeout(250)
            assert page.locator("#backtestPanel h2").inner_text().strip()
        page.locator("#lang").select_option("en"); page.wait_for_timeout(250)
        with page.expect_download() as dl:
            page.locator("#backtestCsv").click()
        assert dl.value.suggested_filename=="LiquidityWatch-forecast-backtest.csv"
        # B26: forecast publication panel + CSV
        assert page.locator("#publicationPanel").count()==1
        assert page.locator("#publicationTable tr").count()==2
        assert page.locator("#publicationChart").count()==1
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang)
            page.wait_for_timeout(250)
            assert page.locator("#publicationPanel h2").inner_text().strip()
        page.locator("#lang").select_option("en"); page.wait_for_timeout(250)
        with page.expect_download() as dl:
            page.locator("#publicationCsv").click()
        assert dl.value.suggested_filename=="LiquidityWatch-forecast-publication.csv"
        # B27: scenario simulator panel, preset + CSV/PNG
        assert page.locator("#simulatorPanel").count()==1
        assert page.locator("#simulatorTable tr").count()==8
        assert page.locator("#simulatorChart").count()==1
        page.locator("#simulatorPreset").select_option("fiscal_injection_10tn")
        page.wait_for_timeout(300)
        assert "61" in page.locator("#simulatorTable").inner_text()
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang)
            page.wait_for_timeout(250)
            assert page.locator("#simulatorPanel h2").inner_text().strip()
        page.locator("#lang").select_option("en"); page.wait_for_timeout(250)
        with page.expect_download() as dl:
            page.locator("#simulatorCsv").click()
        assert dl.value.suggested_filename=="LiquidityWatch-scenario.csv"
        with page.expect_download() as dl:
            page.locator("#simulatorPng").click()
        assert dl.value.suggested_filename=="LiquidityWatch-scenario.png"
        # B28: forecast operations panel + CSV
        assert page.locator("#operationsPanel").count()==1
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang)
            page.wait_for_timeout(250)
            assert page.locator("#operationsPanel h2").inner_text().strip()
        page.locator("#lang").select_option("en"); page.wait_for_timeout(250)
        with page.expect_download() as dl:
            page.locator("#operationsCsv").click()
        assert dl.value.suggested_filename=="LiquidityWatch-forecast-operations.csv"
        # Programme 6: weekly brief, divergences, cycle panels (no composite)
        from liquiditywatch.programme6 import build_programme6
        data["programme6"]=build_programme6(data)
        out5=Path(td)/"programme6.html"; render_data(data,out5)
        page.goto(out5.as_uri()); page.wait_for_timeout(400)
        assert page.locator("[data-divergence]").count()==0
        page.evaluate("goTab(6)"); page.wait_for_timeout(400)
        assert page.locator("[data-divergence]").count()==6
        assert page.locator("[data-cycle]").count()>=12
        div_text=page.locator("[data-divergence]").first.text_content()
        assert "½" not in div_text and "2×" not in div_text, div_text
        assert page.locator("#briefPanel").count()==1
        assert page.locator("#briefArchive").count()==1
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang); page.wait_for_timeout(250)
            assert page.locator("#briefPanel h2").text_content().strip()
        page.locator("#lang").select_option("en"); page.wait_for_timeout(250)
        with page.expect_download() as dl:
            page.locator("#briefPanel button").filter(has_text="Telegram").click()
        assert dl.value.suggested_filename.startswith("weekly-brief-telegram-")
        # B20: download centre in Methods catalogue
        page.evaluate("goTab(7)"); page.wait_for_timeout(400)
        assert page.locator("#downloadCentre").count()==1
        assert page.locator("#downloadInventory tr").count()==14
        for lang in ("en","ru","uz-Cyrl","uz-Latn"):
            page.locator("#lang").select_option(lang); page.wait_for_timeout(250)
            assert page.locator("#downloadCentre h3").inner_text().strip()
        page.locator("#lang").select_option("en"); page.wait_for_timeout(250)
        with page.expect_download() as dl:
            page.locator("#downloadCentre button").filter(has_text="Codebook").click()
        assert dl.value.suggested_filename=="codebook.csv"
        assert "indicator_id" in open(dl.value.path(),encoding="utf-8").readline()
        with page.expect_download() as dl:
            page.locator("#downloadBundle").click()
        assert dl.value.suggested_filename=="liquiditywatch-data.zip"
        import zipfile as _zf
        with _zf.ZipFile(dl.value.path()) as _z:
            names=_z.namelist()
            assert "codebook.csv" in names and "manifest.json" in names
            assert "liquiditywatch-data.xlsx" in names
            assert "observations_daily.csv" in names
        with page.expect_download() as dl:
            page.locator("#downloadCentre button").filter(has_text="Excel").click()
        assert dl.value.suggested_filename=="liquiditywatch-data.xlsx"
        with _zf.ZipFile(dl.value.path()) as _z:
            assert "xl/workbook.xml" in _z.namelist()
        # B21: accessibility basics
        assert page.locator("#skipLink").count()==1
        assert page.locator("main#main").count()==1
        assert page.evaluate("document.querySelectorAll('th:not([scope])').length")==0
        assert page.evaluate("matchMedia('(prefers-reduced-motion: reduce)')!==null")
        # Data views: one chart, one table, one download; short brief; methods
        page.locator("#lang").select_option("en")
        for tab in (9,10,11):
            page.evaluate(f"goTab({tab})"); page.wait_for_timeout(300)
            assert page.locator("#simple canvas").count()==1
            assert page.locator("#simple table.today-table").count()==1
            assert page.locator("#simple [data-csv]:visible").count()==1
        page.evaluate("goTab(12)"); page.wait_for_timeout(300)
        brief=page.locator("#shortBrief").inner_text()
        assert len(brief.split())<=350 and "undefined" not in brief and "NaN" not in brief, brief
        assert page.locator("#briefDay option").count()>=1
        page.evaluate("goTab(13)"); page.wait_for_timeout(300)
        with page.expect_download() as dl:
            page.locator('#simple button[data-file="codebook.csv"]').click()
        assert dl.value.suggested_filename=="codebook.csv"
        page.evaluate("goTab(0)"); page.wait_for_timeout(300)
        small=page.evaluate("""[...document.querySelectorAll('button,select')].filter(e=>e.offsetParent&&e.getBoundingClientRect().height<36).length""")
        assert small==0, small
        page.locator("#nav button").first.focus()
        page.keyboard.press("ArrowRight"); page.wait_for_timeout(300)
        assert page.evaluate("document.activeElement===document.querySelectorAll('#nav button')[1]")
        # B30 regression matrix: widths x languages x tabs, no overflow,
        # no placeholder leakage, headings present in every language.
        for width in (320,390,768):
            page.set_viewport_size({"width":width,"height":844})
            for lang in ("en","ru","uz-Cyrl","uz-Latn"):
                page.locator("#lang").select_option(lang)
                for tab in range(13):
                    page.evaluate(f"goTab({tab})")
                    page.wait_for_timeout(120)
                    assert page.evaluate(
                        "document.documentElement.scrollWidth <= window.innerWidth+1"), (width,lang,tab)
                    body=page.locator("body").inner_text()
                    assert "[object Object]" not in body, (width,lang,tab)
        page.set_viewport_size({"width":390,"height":844})
        page.wait_for_timeout(150)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        assert not errors, errors
        browser.close()
