"""Run against the complete frontend proxy + API + ML stack."""
import os
from playwright.sync_api import sync_playwright, expect

BASE=os.getenv('ENOSE_WEB_URL','http://localhost:8080')
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True, args=['--no-sandbox'], **({'executable_path':os.environ['CHROMIUM_PATH']} if os.getenv('CHROMIUM_PATH') else {}))
    page=browser.new_page(viewport={'width':1440,'height':1000}); errors=[]
    page.on('pageerror',lambda err: errors.append(str(err)))
    page.goto(BASE,wait_until='domcontentloaded')
    expect(page.locator('#connection')).to_contain_text('API connected',timeout=30000)
    expect(page.locator('#validation')).to_contain_text('Independent synthetic holdout',timeout=30000)
    expect(page.locator('#start')).to_be_enabled(timeout=30000)
    page.select_option('#theme','light')
    expect(page.locator('html')).to_have_attribute('data-theme','light')
    expect(page.frame_locator('#twinframe').locator('html')).to_have_attribute('data-theme','light')
    page.reload(wait_until='domcontentloaded')
    expect(page.locator('#theme')).to_have_value('light')
    page.select_option('#theme','dark')
    expect(page.locator('html')).to_have_attribute('data-theme','dark')
    expect(page.frame_locator('#twinframe').locator('html')).to_have_attribute('data-theme','dark')
    expect(page.locator('#start')).to_be_enabled(timeout=30000)
    page.select_option('#source','acetone'); page.select_option('#speed','30')
    expect(page.locator('#feedback')).to_contain_text('speed accepted',timeout=10000)
    expect(page.locator('#start')).to_be_enabled(timeout=10000)
    page.click('#start'); expect(page.locator('#feedback')).to_contain_text('accepted',timeout=10000)
    frame=page.frame_locator('#twinframe')
    expect(frame.locator('#syncStatus')).to_contain_text('Live synchronized',timeout=10000)
    expect(page.locator('#runs')).to_have_text('1',timeout=40000)
    expect(page.locator('#prediction')).to_have_text('acetone',timeout=15000)
    page.locator('#download').scroll_into_view_if_needed()
    expect(page.locator('#download')).to_be_enabled()
    with page.expect_download() as d: page.click('#download')
    assert d.value.suggested_filename=='enose-simulated-run.json'
    with page.expect_download() as csv: page.click('#downloadCsv')
    assert csv.value.suggested_filename=='enose-simulated-run.csv'
    expect(page.locator('#physical')).to_be_disabled()
    page.set_viewport_size({'width':390,'height':844}); page.wait_for_timeout(600)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+2'), 'Mobile horizontal overflow'
    assert not errors, errors
    print('PASS: browser startup, independent ML metrics, virtual run, live twin sync, prediction, JSON download, hardware guard, mobile layout; no page errors')
    browser.close()
