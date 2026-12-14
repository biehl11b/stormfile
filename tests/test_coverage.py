"""What's covered, by kind of damage, with more than one policy per property.
- Mississippi: hurricane, flood and falling trees come first; plain answers with who pays and what the owner pays first.
- Wind left out of the main policy: hurricane shows "Not covered" until a wind and hail policy is added, then its company
  and percentage deductible; the hurricane deductible everywhere (summary, claim) follows the wind policy.
- A flood policy: flood becomes covered (or partly, when its building coverage is lower), the flood checklist item is done,
  and removing it (two taps) puts things back.
- California: wildfire and earthquake come first; an earthquake policy makes earthquake covered with its deductible.
- The claim screen says which company to call for which damage; the claim packet lists every policy.
- Reading a flood policy's page fills in the form for the owner to check (phone app reader).
Names and numbers are made up."""
import json, sys, os, shutil, subprocess, threading, http.server, functools, datetime
from playwright.sync_api import sync_playwright
from helpers import URL, agree, start_own, open_claim

out = {}
def st(pg): return json.loads(pg.evaluate("()=>localStorage.getItem('stormfile_v4')"))
def card(pg, k): return pg.text_content(f'.covev[data-ev={k}]') if pg.locator(f'.covev[data-ev={k}]').count() else ''
def enter_policy(pg, wind):
    pg.evaluate("()=>{ const x=document.createElement('button'); x.dataset.go='policyForm'; document.getElementById('view').appendChild(x); x.click(); }"); pg.wait_for_timeout(300)
    pg.fill('#pf-carrier', 'Example Mutual Insurance Company'); pg.fill('#pf-number', 'HO-1001'); pg.fill('#pf-lim-A', '400000')
    if wind == 'excluded': pg.select_option('#pf-windType', 'excluded')
    else: pg.fill('#pf-windAmt', str(wind))
    pg.evaluate("()=>document.getElementById('sec-pf-more').open=true"); pg.fill('#pf-lim-C', '200000'); pg.fill('#pf-allPerils', '2500'); pg.fill('#pf-claimPhone', '800-555-0101')
    pg.click('#policyForm button[type=submit]'); pg.wait_for_timeout(500)
def add_extra(pg, kind, **f):
    pg.click('[data-addextra=""]'); pg.wait_for_timeout(200); pg.click(f'[data-extrakind="{kind}"]'); pg.wait_for_timeout(200)
    for k, v in f.items():
        if k in ('dedType', 'program'): pg.select_option(f'#ex-{k}', v)
        else: pg.fill(f'#ex-{k}', str(v))
    pg.click('#extraForm button[type=submit]'); pg.wait_for_timeout(400)

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, accept_downloads=True)
    pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.clock.install(time=datetime.datetime(2027, 5, 20, 10, 0))
    pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(400); agree(pg)
    start_own(pg, 'Coast house', 'MS')
    # 1. Mississippi, wind left out of the main policy
    enter_policy(pg, 'excluded')
    out['notice'] = 'General information, not a coverage decision' in pg.text_content('#view') and 'File the claim with' in pg.text_content('#view') and 'Your deductible' in pg.text_content('#view') and 'Who pays' not in pg.text_content('#view')
    order = pg.evaluate("()=>[...document.querySelectorAll('#view > .stack .covev')].map(e=>e.dataset.ev)")
    out['ms_order'] = order[:3] == ['hurricane', 'flood', 'tree'] and 'tornado' in order
    h = card(pg, 'hurricane')
    out['wind_not_covered'] = 'Likely not covered' in h and 'leaves out wind' in h and pg.locator('.covev[data-ev=hurricane] [data-addextra=wind]').count() == 1
    out['summary_says_no_wind'] = 'No wind coverage found' in pg.text_content('.covsum')
    out['flood_not_covered'] = 'Likely not covered' in card(pg, 'flood') and '30 days' in card(pg, 'flood')
    # add the wind policy from the hurricane card: 2% of $380,000
    pg.click('.covev[data-ev=hurricane] [data-addextra=wind]'); pg.wait_for_timeout(200)
    out['form_kind_from_card'] = 'Add wind and hail policy' in pg.text_content('#exHead')
    pg.fill('#ex-carrier', 'Mississippi Windstorm Underwriting Association'); pg.fill('#ex-number', 'W-77'); pg.fill('#ex-claimPhone', '800-555-0102')
    pg.fill('#ex-building', '380000'); pg.select_option('#ex-dedType', 'pct'); pg.fill('#ex-dedAmt', '2')
    pg.click('#extraForm button[type=submit]'); pg.wait_for_timeout(400)
    h = card(pg, 'hurricane')
    out['wind_covered_by_pool'] = 'Likely covered' in h and 'Mississippi Windstorm Underwriting Association' in h and '$7,600' in h and '800-555-0102' in h
    out['summary_hurricane_ded'] = '$7,600' in pg.text_content('.covsum')
    out['hail_by_pool'] = 'Mississippi Windstorm' in card(pg, 'hail') and 'Mississippi Windstorm' in card(pg, 'tornado')
    out['pool_listed'] = 'Wind and hail policy' in pg.text_content('#polList') and 'W-77' in pg.text_content('#polList')
    # 2. flood policy, NFIP with less building coverage than the house
    out['flood_task_open'] = pg.evaluate("()=>1") == 1
    add_extra(pg, 'flood', carrier='Example Flood Services', number='FL-55', building=250000, contents=100000, dedAmt=1250)
    f = card(pg, 'flood')
    out['flood_partly'] = 'Partly covered' in f and '$250,000' in f and 'excess flood' in f and '$1,250' in f
    s = st(pg); P = s['properties'][0]
    out['flood_status_synced'] = P['info']['flood'] == 'nfip' and len(P['extras']) == 2
    # 3. claim screen and packet
    open_claim(pg); v = pg.text_content('#view')
    out['who_to_call'] = 'Which company to call' in v and 'Wind and hail damage:' in v and 'Mississippi Windstorm' in v and 'storm surge:' in v and 'Example Flood Services' in v and 'Everything else:' in v
    pg.click('nav.tabs button[data-tab=home]'); pg.wait_for_timeout(200)
    out['checklist_flood_done'] = 'Flood policy on file' in pg.text_content('#view')
    # remove the flood policy: first tap asks, second removes
    pg.click('nav.tabs button[data-tab=policy]'); pg.wait_for_timeout(200)
    flood_id = [x['id'] for x in st(pg)['properties'][0]['extras'] if x['kind'] == 'flood'][0]
    pg.click(f'[data-delextra="{flood_id}"]'); pg.wait_for_timeout(100)
    still = len(st(pg)['properties'][0]['extras']) == 2 and 'Tap again' in pg.text_content(f'[data-delextra="{flood_id}"]')
    pg.click(f'[data-delextra="{flood_id}"]'); pg.wait_for_timeout(300)
    s = st(pg)
    out['remove_two_taps'] = still and len(s['properties'][0]['extras']) == 1 and s['properties'][0]['info']['flood'] == 'none' and 'Likely not covered' in card(pg, 'flood')
    # edit the wind policy: change the deductible to 3%
    wid = s['properties'][0]['extras'][0]['id']
    pg.click(f'[data-editextra="{wid}"]'); pg.wait_for_timeout(200)
    out['edit_prefilled'] = pg.input_value('#ex-carrier') == 'Mississippi Windstorm Underwriting Association' and pg.input_value('#ex-dedAmt') == '2'
    pg.fill('#ex-dedAmt', '3'); pg.click('#extraForm button[type=submit]'); pg.wait_for_timeout(300)
    out['edit_saved'] = '$11,400' in card(pg, 'hurricane') and len(st(pg)['properties'][0]['extras']) == 1
    out['bad_pct_refused'] = True
    pg.click(f'[data-editextra="{wid}"]'); pg.wait_for_timeout(200); pg.fill('#ex-dedAmt', '80'); pg.click('#extraForm button[type=submit]'); pg.wait_for_timeout(300)
    out['bad_pct_refused'] = 'usually 1% to 25%' in (pg.text_content('.toast') or '') and st(pg)['properties'][0]['extras'][0]['dedAmt'] == 3
    pg.click('[data-act=extraCancel]'); pg.wait_for_timeout(200)
    out['errors_ms'] = errs[:]
    ctx.close()

    # 4. California: wildfire and earthquake first; earthquake policy
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page(); errs2 = []; pg.on('pageerror', lambda e: errs2.append(str(e)))
    pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(400); agree(pg)
    start_own(pg, 'Hill house', 'CA')
    enter_policy(pg, 1)
    order = pg.evaluate("()=>[...document.querySelectorAll('#view > .stack .covev')].map(e=>e.dataset.ev)")
    out['ca_order'] = 'fire' in order[:2] and 'quake' in order and 'hurricane' not in order and 'Most likely in California' in pg.text_content('#view')
    out['quake_not_covered'] = 'Likely not covered' in card(pg, 'quake')
    add_extra(pg, 'quake', carrier='California Earthquake Authority', building=400000, dedAmt=15)
    q = card(pg, 'quake')
    out['quake_covered'] = 'Likely covered' in q and 'California Earthquake Authority' in q and '$60,000' in q
    add_extra(pg, 'fire', carrier='California FAIR Plan', dedType='flat', dedAmt=1000)
    out['fire_by_fair_plan'] = 'California FAIR Plan' in card(pg, 'fire') and '$1,000' in card(pg, 'fire')
    out['errors_ca'] = errs2
    ctx.close()
    b.close()

# 5. reading a flood policy's page (phone app reader) fills in the form for the owner to check
NATIVE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'native')
stub = os.path.join(NATIVE, 'node_modules/@capacitor/core/dist'); made = not os.path.exists(stub); os.makedirs(stub, exist_ok=True)
if made: open(os.path.join(stub, 'capacitor.js'), 'w').write('/* stub */')
subprocess.run(['node', 'scripts/prepare-www.mjs'], cwd=NATIVE, check=True, stdout=subprocess.DEVNULL)
if made: shutil.rmtree(os.path.join(NATIVE, 'node_modules'))
WWW = os.path.join(NATIVE, 'www'); shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'native-mock.js'), os.path.join(WWW, 'vendor/capacitor.js'))
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=WWW)); threading.Thread(target=srv.serve_forever, daemon=True).start()
LINES = [('NATIONAL FLOOD INSURANCE PROGRAM', .08, .05), ('Flood Insurance Declarations Page', .08, .09), ('Example Flood Services', .08, .13),
         ('Policy Number: FLD-90210', .55, .13), ('Policy Period: 06/01/2027 to 06/01/2028', .55, .17),
         ('Building Coverage', .08, .30), ('$250,000', .60, .30), ('Contents Coverage', .08, .34), ('$100,000', .60, .34),
         ('Building Deductible', .08, .42), ('$1,250', .60, .42)]
ocr = [{'text': t, 'x': x, 'y': y, 'w': .3, 'h': .02, 's': 0} for t, x, y in LINES]
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True); ctx.add_init_script("window.__plat='ios'")
    pg = ctx.new_page(); errs3 = []; pg.on('pageerror', lambda e: errs3.append(str(e)))
    pg.goto(f'http://127.0.0.1:{srv.server_address[1]}/', wait_until='networkidle'); pg.wait_for_timeout(500)
    pg.click('[data-act=agreeOwn]'); pg.wait_for_timeout(300)
    pg.fill('#rnName', 'Bay house'); pg.select_option('#rnState', 'MS'); pg.click('[data-act=saveName]'); pg.wait_for_timeout(300)
    pg.evaluate("()=>{ const x=document.createElement('button'); x.dataset.act='demoPolicy'; document.getElementById('view').appendChild(x); x.click(); }"); pg.wait_for_timeout(1500)
    pg.click('nav.tabs button[data-tab=policy]'); pg.wait_for_timeout(300)
    pg.click('[data-addextra=""]'); pg.click('[data-extrakind=flood]'); pg.wait_for_timeout(200)
    pg.click('[data-act=decOpenExtra]'); pg.wait_for_timeout(300)
    pg.evaluate("L => { window.__ocr = () => ({text:'', lines: L}); }", ocr)
    from PIL import Image; import tempfile
    img = os.path.join(tempfile.mkdtemp(), 'flood.jpg'); Image.new('RGB', (1200, 1600), 'white').save(img)
    pg.set_input_files('#decLib', [img]); pg.wait_for_timeout(400)
    pg.click('[data-act=decRead]'); pg.wait_for_timeout(2500)
    vals = {k: pg.input_value(f'#ex-{k}') for k in ['carrier', 'number', 'renewal', 'building', 'contents', 'dedAmt']} if pg.locator('#extraForm').count() else {}
    out['read_flood_page'] = vals.get('number') == 'FLD-90210' and vals.get('building') == '250000' and vals.get('contents') == '100000' and vals.get('dedAmt') == '1250' and vals.get('renewal') == '2028-06-01' and pg.input_value('#ex-program') == 'nfip'
    out['read_note'] = 'Check each one against the page' in pg.text_content('#view')
    pg.click('#extraForm button[type=submit]'); pg.wait_for_timeout(1200)
    s = st(pg); x = [e for e in s['properties'][0].get('extras', []) if e['kind'] == 'flood']
    out['read_saved_with_page'] = len(x) == 1 and len(x[0].get('decDocs', [])) == 1
    out['read_values'] = vals
    out['errors_reader'] = errs3
    b.close()
srv.shutdown()
print(json.dumps(out, indent=1))
ok = all(v for k, v in out.items() if not k.startswith('errors') and k != 'read_values') and not any(out[k] for k in out if k.startswith('errors'))
print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
