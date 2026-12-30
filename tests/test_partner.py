"""Partner versions (web link ?agency=code): an insurance agency or a pro (roofer, restoration company, home inspector)
shows "Provided by" with its phone on Home and the Claim tab, in English and Spanish; bad codes are ignored."""
import json, sys
from playwright.sync_api import sync_playwright
from helpers import URL, start_own

out = {}; errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    def page(q):
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True)
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(URL + q, wait_until='networkidle'); pg.wait_for_timeout(800)
        pg.evaluate("()=>{const a=document.querySelector('[data-act=agreeOwn]'); a&&a.click();}"); pg.wait_for_timeout(300)
        start_own(pg); pg.click('nav.tabs button[data-tab=home]'); pg.wait_for_timeout(300)
        return ctx, pg
    ctx, pg = page('?agency=demo'); v = pg.text_content('#view')
    out['agency_home'] = 'Provided by' in v and 'Your Agency Name' in v and 'Call your agent' in v
    ctx.close()
    ctx, pg = page('?agency=demo-pro'); v = pg.text_content('#view')
    out['pro_home'] = 'Provided by' in v and 'Your Company Name' in v and 'Call your agent' not in v and pg.is_visible('.card.partner a[href^="tel:"]')
    pg.click('nav.tabs button[data-tab=claim]'); pg.wait_for_timeout(300); v = pg.text_content('#view')
    out['pro_claim'] = 'Need help after the storm?' in v and 'Your Company Name' in v
    pg.evaluate("()=>{const x=document.createElement('button'); x.dataset.go='settings'; document.getElementById('view').appendChild(x); x.click();}"); pg.wait_for_timeout(200)
    pg.click('[data-lang=es]'); pg.wait_for_timeout(300)
    pg.click('nav.tabs button[data-tab=home]'); pg.wait_for_timeout(300); v = pg.text_content('#view')
    out['pro_spanish'] = 'Ofrecido por' in v and 'Your Company Name' in v and 'Llamar' in v
    miss = pg.evaluate('()=>[...window.SF_I18N_MISSING]')
    out['pro_no_missing'] = not [m for m in miss if m in ('Call', 'Need help after the storm?', 'Your insurance company decides what your policy covers.') or 'insurance agent' in m]
    if not out['pro_no_missing']: print(miss)
    ctx.close()
    ctx, pg = page('?agency=../x'); out['bad_code_ignored'] = 'Provided by' not in pg.text_content('#view'); ctx.close()
    for code in ['gulf-south-roofing', 'carter-inspections', 'mattina']:
        ctx, pg = page('?agency=' + code); out['live_' + code] = 'Provided by' in pg.text_content('#view'); ctx.close()
    b.close()
out['no_js_errors'] = not errs
if errs: print(errs[:5])
ok = all(out.values()); print(json.dumps(out, indent=1)); print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
