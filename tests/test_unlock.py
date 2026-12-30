"""Free to try: the store app's free version (policy, deductible, 3 photos, 3 items), the unlock screen, buying, restoring,
people who already paid, sample data, Spanish, and the web version (never limited)."""
import json, os, subprocess, sys, shutil, threading, http.server, functools
from playwright.sync_api import sync_playwright
from helpers import fixtures, open_settings

HERE = os.path.dirname(os.path.abspath(__file__)); NATIVE = os.path.join(HERE, '..', 'native')
stub = os.path.join(NATIVE, 'node_modules/@capacitor/core/dist'); made_stub = not os.path.exists(stub)
os.makedirs(stub, exist_ok=True)
if made_stub: open(os.path.join(stub, 'capacitor.js'), 'w').write('/* stub for tests */')
subprocess.run(['node', 'scripts/prepare-www.mjs'], cwd=NATIVE, check=True, stdout=subprocess.DEVNULL)
if made_stub: shutil.rmtree(os.path.join(NATIVE, 'node_modules'))
WWW = os.path.join(NATIVE, 'www')
shutil.copy(os.path.join(HERE, 'native-mock.js'), os.path.join(WWW, 'vendor/capacitor.js'))
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=WWW))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_address[1]}/'
WEB = os.environ.get('STORMFILE_URL', 'http://localhost:8771/')
fx = fixtures(); out = {}; errs = []

def page(b, pre='', url=URL):
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    if pre: ctx.add_init_script(pre)
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(url, wait_until='networkidle'); pg.wait_for_timeout(600)
    return ctx, pg

def own(pg):
    pg.click('[data-act=agreeOwn]'); pg.wait_for_timeout(300)
    pg.fill('#rnName', 'Coast house'); pg.select_option('#rnState', 'MS'); pg.click('[data-act=saveName]'); pg.wait_for_timeout(300)
    pg.evaluate("()=>{ const x=document.createElement('button'); x.dataset.act='setupDone'; document.getElementById('view').appendChild(x); x.click(); }"); pg.wait_for_timeout(200)

def inv(pg):
    pg.click('nav.tabs button[data-tab=inventory]'); pg.wait_for_timeout(150)
    if not pg.is_visible('form[data-additem] >> nth=0'): pg.click('.room-head >> nth=0'); pg.wait_for_timeout(150)

def photo(pg, n=1):
    inv(pg); pg.set_input_files('input[data-roomphoto][data-source=library] >> nth=0', [fx['small']] * n); pg.wait_for_timeout(1500 + 500 * n)

def item(pg, name):
    inv(pg); pg.fill('input[name=n] >> nth=0', name); pg.fill('input[name=v] >> nth=0', '500'); pg.fill('input[name=y] >> nth=0', '2022')
    pg.click('form[data-additem] button[type=submit] >> nth=0'); pg.wait_for_timeout(300)

wall = lambda pg: pg.is_visible('.paywall')
close = lambda pg: pg.evaluate("()=>{const b=document.querySelector('.paywall [data-pw=close]'); b&&b.click();}")
nphotos = lambda pg: pg.evaluate("()=>JSON.parse(localStorage.getItem('stormfile_v4')).properties.reduce((n,p)=>n+p.rooms.reduce((m,r)=>m+(r.photoData||[]).length,0),0)")
nitems = lambda pg: pg.evaluate("()=>JSON.parse(localStorage.getItem('stormfile_v4')).properties.reduce((n,p)=>n+p.rooms.reduce((m,r)=>m+r.items.length,0),0)")
calls = lambda pg, fn: [c for c in pg.evaluate('()=>window.__calls') if c[0] == 'Purchase' and c[1] == fn]

with sync_playwright() as p:
    b = p.chromium.launch()
    # ---- free version
    ctx, pg = page(b, 'window.__owned = false;')
    own(pg)
    open_settings(pg); v = pg.text_content('#view')
    out['settings_free_card'] = 'Basic version' in v and 'Unlock everything for $2.99' in v and 'Restore my purchase' in v
    photo(pg, 2); out['two_photos_ok'] = nphotos(pg) == 2 and not wall(pg)
    photo(pg, 2); out['third_kept_rest_blocked'] = nphotos(pg) == 3
    pg.wait_for_timeout(1200); out['wall_after_limit'] = wall(pg) and 'You’ve used the photos included in the basic version.' in pg.text_content('.paywall') and '$2.99' in pg.text_content('.paywall')
    close(pg); photo(pg, 1); out['fourth_photo_blocked'] = nphotos(pg) == 3 and wall(pg); close(pg)
    for n in ['Sofa', 'TV', 'Bed']: item(pg, n)
    out['three_items_ok'] = nitems(pg) == 3 and not wall(pg)
    item(pg, 'Fridge'); out['fourth_item_blocked'] = nitems(pg) == 3 and wall(pg) and 'items included' in pg.text_content('.paywall'); close(pg)
    # claim tracker locked; the practice claim is free
    pg.click('nav.tabs button[data-tab=claim]'); pg.wait_for_timeout(200)
    pg.click('[data-act=startClaim]'); pg.wait_for_timeout(200)
    st = pg.evaluate("()=>JSON.parse(localStorage.getItem('stormfile_v4')).properties[0].claim.started")
    out['claim_locked'] = wall(pg) and not st; close(pg)
    pg.click('[data-act=startPracticeClaim]'); pg.wait_for_timeout(300)
    out['practice_free'] = not wall(pg) and 'Practice mode' in pg.text_content('body')
    pg.click('.practicebar [data-act=endPractice]'); pg.wait_for_timeout(200)
    # policy stays free
    pg.click('nav.tabs button[data-tab=policy]'); pg.wait_for_timeout(200)
    pg.click('[data-act=demoPolicy]'); pg.wait_for_timeout(2800)
    out['policy_free'] = not wall(pg) and 'Deductible' in pg.text_content('#view')
    # cancelled and offline purchases leave it locked
    pg.evaluate("()=>{window.__buy='cancel'}"); photo(pg, 1); pg.click('.paywall [data-pw=buy]'); pg.wait_for_timeout(400)
    out['cancel_stays_locked'] = wall(pg) and not pg.evaluate("()=>!!JSON.parse(localStorage.getItem('stormfile_v4')).unlocked")
    pg.evaluate("()=>{window.__buy='fail'}"); pg.click('.paywall [data-pw=buy]'); pg.wait_for_timeout(400)
    out['offline_message'] = 'The store couldn’t be reached' in pg.text_content('body')
    pg.evaluate("()=>{window.__buy='pending'}"); pg.click('.paywall [data-pw=buy]'); pg.wait_for_timeout(400)
    out['pending_message'] = 'waiting for approval' in pg.text_content('body')
    pg.click('.paywall [data-pw=restore]'); pg.wait_for_timeout(400)
    out['restore_none'] = 'No purchase found for this Apple ID.' in pg.text_content('body') and wall(pg)
    # a purchase that finishes later (Ask to Buy) unlocks
    pg.evaluate("()=>window.__ownedFn({owned:true})"); pg.wait_for_timeout(300)
    out['late_purchase_unlocks'] = not wall(pg) and pg.evaluate("()=>!!JSON.parse(localStorage.getItem('stormfile_v4')).unlocked")
    ctx.close()
    # ---- buying
    ctx, pg = page(b, 'window.__owned = false;'); own(pg)
    photo(pg, 3); photo(pg, 1); out['buy_wall'] = wall(pg)
    pg.click('.paywall [data-pw=buy]'); pg.wait_for_timeout(500)
    out['bought'] = not wall(pg) and 'StormFile is unlocked' in pg.text_content('body') and len(calls(pg, 'buy')) == 1 and calls(pg, 'buy')[0][2]['id'] == 'com.coastlinecode.stormfile.unlock'
    photo(pg, 2); out['unlimited_after'] = nphotos(pg) == 5 and not wall(pg)
    open_settings(pg); out['settings_unlocked'] = 'Unlocked' in pg.text_content('#view') and 'Unlock everything' not in pg.text_content('#view')
    pg.reload(wait_until='networkidle'); pg.wait_for_timeout(500); photo(pg, 1)
    out['stays_unlocked_offline'] = nphotos(pg) == 6 and not wall(pg)
    ctx.close()
    # ---- restore from Settings
    ctx, pg = page(b, 'window.__owned = false; window.__restore = true;'); own(pg)
    open_settings(pg); pg.click('[data-act=unlockRestore]'); pg.wait_for_timeout(500)
    out['restore_settings'] = 'Unlocked' in pg.text_content('#view') and len(calls(pg, 'restore')) == 1
    ctx.close()
    # ---- already paid (bought the $1.99 version, or the store says owned): never limited
    ctx, pg = page(b); own(pg); photo(pg, 4)
    out['paid_never_limited'] = nphotos(pg) == 4 and not wall(pg)
    ctx.close()
    # ---- sample data isn't limited
    ctx, pg = page(b, 'window.__owned = false;')
    pg.click('[data-act=agree]'); pg.wait_for_timeout(300)
    pg.click('nav.tabs button[data-tab=claim]'); pg.wait_for_timeout(200)
    s = pg.query_selector('[data-act=startClaim]')
    if s: s.click(); pg.wait_for_timeout(200)
    out['sample_not_limited'] = not wall(pg)
    ctx.close()
    # ---- Spanish
    ctx, pg = page(b, 'window.__owned = false;'); own(pg)
    open_settings(pg); pg.click('[data-lang=es]'); pg.wait_for_timeout(300)
    photo(pg, 3); photo(pg, 1); pg.wait_for_timeout(300); t = pg.text_content('.paywall') if wall(pg) else ''
    out['spanish_wall'] = 'Desbloquee todo StormFile' in t and 'Desbloquear todo por $2.99' in t and 'Restaurar mi compra' in t
    miss = pg.evaluate('()=>[...window.SF_I18N_MISSING]')
    out['spanish_no_missing'] = not [m for m in miss if any(w in m for w in ['nlock', 'urchase', 'full version', 'basic version', 'included'])]
    if not out['spanish_no_missing']: print('missing:', miss)
    ctx.close()
    # ---- web version: never limited, no unlock card
    try:
        ctx, pg = page(b, url=WEB)
        pg.evaluate("()=>{const a=document.querySelector('[data-act=agreeOwn]'); a&&a.click();}"); pg.wait_for_timeout(300)
        if pg.is_visible('#rnName'):
            pg.fill('#rnName', 'Web house'); pg.select_option('#rnState', 'MS'); pg.click('[data-act=saveName]'); pg.wait_for_timeout(300)
            pg.evaluate("()=>{ const x=document.createElement('button'); x.dataset.act='setupDone'; document.getElementById('view').appendChild(x); x.click(); }"); pg.wait_for_timeout(200)
        photo(pg, 4); open_settings(pg)
        out['web_not_limited'] = nphotos(pg) == 4 and not wall(pg) and 'Full version' not in pg.text_content('#view')
        ctx.close()
    except Exception as e:
        out['web_not_limited'] = False; print('web check failed:', e)
    b.close()
out['no_js_errors'] = not errs
if errs: print(errs[:5])
ok = all(out.values())
print(json.dumps(out, indent=1)); print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
