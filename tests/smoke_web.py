"""End-to-end regression of routed workspaces, theme, acquisition and archive."""
import os
from playwright.sync_api import sync_playwright, expect
BASE=os.getenv('ENOSE_WEB_URL','http://localhost:8080')
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1000}); errors=[]
    page.on('pageerror',lambda err: errors.append(str(err)))
    page.goto(BASE,wait_until='domcontentloaded')
    expect(page.locator('#connection')).to_contain_text('API connected',timeout=30000)
    assert page.evaluate('new Set([...document.querySelectorAll("[id]")].map(e=>e.id)).size === document.querySelectorAll("[id]").length'), 'Duplicate DOM IDs'
    def go(route):
        page.locator('nav a[data-route="'+route+'"]').click()
        expect(page.locator('section#'+route)).to_be_visible()
        assert page.locator('section.workspace:visible').count()==1
        expect(page.locator('nav a[data-route="'+route+'"]')).to_have_attribute('aria-current','page')
    go('twin'); page.select_option('#theme','light')
    expect(page.frame_locator('#twinframe').locator('html')).to_have_attribute('data-theme','light')
    page.reload(wait_until='domcontentloaded'); expect(page.locator('#theme')).to_have_value('light')
    expect(page.locator('#twin')).to_be_visible()
    page.select_option('#theme','dark')
    expect(page.frame_locator('#twinframe').locator('html')).to_have_attribute('data-theme','dark')
    go('studio'); expect(page.locator('#studioCanvas')).to_be_visible()
    page.select_option('#studioPart','mq138'); expect(page.locator('#studioPartTitle')).to_have_text('MQ-138')
    page.click('#explodeView'); expect(page.locator('#explodeView')).to_have_attribute('aria-pressed','true')
    page.click('#isolatePart'); expect(page.locator('#isolatePart')).to_have_attribute('aria-pressed','true')
    page.click('#resetView'); expect(page.locator('#explodeView')).to_have_attribute('aria-pressed','false')
    go('demo'); page.click('#demoNext'); expect(page.locator('#demoCounter')).to_have_text('Step 2 / 6')
    expect(page.locator('#demoOpen')).to_have_attribute('href','#acquisition')
    go('acquisition'); expect(page.locator('#start')).to_be_enabled(timeout=30000)
    page.select_option('#source','acetone'); page.select_option('#speed','30')
    expect(page.locator('#feedback')).to_contain_text('speed accepted',timeout=10000)
    expect(page.locator('#start')).to_be_enabled(timeout=10000); page.click('#start')
    expect(page.locator('#feedback')).to_contain_text('accepted',timeout=10000)
    go('twin'); expect(page.frame_locator('#twinframe').locator('#syncStatus')).to_contain_text('Live synchronized',timeout=15000)
    expect(page.locator('#physical')).to_be_disabled()
    go('overview'); expect(page.locator('#runs')).to_have_text('1',timeout=45000)
    go('model'); expect(page.locator('#prediction')).to_have_text('acetone',timeout=20000)
    expect(page.locator('#validation')).to_contain_text('Independent synthetic holdout',timeout=30000)
    expect(page.locator('#confusion table')).to_be_visible()
    expect(page.locator('#researchResults')).to_contain_text('Fasting regression',timeout=30000)
    expect(page.locator('#drivers .driver-row').first).to_be_visible(timeout=15000)
    expect(page.locator('#pcaVariance')).to_contain_text('explained variance',timeout=15000)
    page.select_option('#pcaSplit','holdout')
    go('signals'); expect(page.locator('#download')).to_be_enabled()
    with page.expect_download() as d: page.click('#download')
    assert d.value.suggested_filename=='enose-simulated-run.json'
    with page.expect_download() as d: page.click('#downloadCsv')
    assert d.value.suggested_filename=='enose-simulated-run.csv'
    go('cohort'); expect(page.locator('#archiveRows tr').first).to_be_visible(timeout=15000)
    page.locator('#archiveRows button').first.click(); expect(page.locator('#archiveDetail')).to_be_visible()
    with page.expect_download() as d: page.click('#recordCsv')
    assert d.value.suggested_filename=='enose-archive-run.csv'
    page.select_option('#campaignPreset','timeline'); expect(page.locator('#campaignStart')).to_be_enabled(timeout=15000)
    page.click('#campaignStart'); expect(page.locator('#campaignStatus')).to_contain_text('synthetic measurements saved',timeout=120000)
    with page.expect_download() as d: page.click('#exportArchive')
    assert d.value.suggested_filename=='enose-synthetic-dataset.json'
    go('metabolic'); expect(page.locator('#metRows tr').first).to_be_visible(timeout=15000)
    expect(page.locator('#metCount')).to_have_text('6')
    expect(page.locator('#metStatus')).to_contain_text('Known simulated input')
    page.click('#estimateTimeline'); expect(page.locator('#estimateStatus')).to_contain_text('Completed',timeout=30000)
    with page.expect_download() as d: page.click('#exportTimeline')
    assert d.value.suggested_filename=='enose-synthetic-timeline.csv'
    go('hardware'); expect(page.locator('#hwBroker')).to_have_text('Offline',timeout=15000)
    page.set_viewport_size({'width':390,'height':844})
    for route in ['overview','acquisition','twin','signals','cohort','metabolic','model','hardware','studio','demo']:
        go(route); page.wait_for_timeout(150)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+2'), route+' mobile overflow'
    other=browser.new_page(); other.goto(BASE,wait_until='domcontentloaded')
    expect(other.locator('#connection')).to_contain_text('API connected',timeout=30000)
    expect(other.locator('#runs')).to_have_text('0')
    other.locator('nav a[data-route="cohort"]').click(); expect(other.locator('#archiveTotal')).to_have_text('0',timeout=15000)
    other.close()
    assert not errors,errors
    print('PASS: eight workspaces, theme persistence, synchronized twin, acquisition, ML, exports, archive, hardware isolation, mobile layout')
    browser.close()
