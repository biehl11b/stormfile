"""First-time setup, the Rooms screen order, photo-first items, feedback in Settings and the store rating prompt.
- Setup: step 1 (home), step 2 (insurance: read the page, type it in, or skip), step 3 (first room photos), then home.
  After a policy is saved during setup, the policy screen shows the way on to step 3.
- Rooms come first on the Rooms screen; roof check-up, outside, upgrades and vehicles fold below.
- Add an item starting with a photo: the photo is saved with the room's photos and linked to the item.
- Settings has Send feedback. The phone's rating box is asked for once, only after real use, never during a claim."""
import json, sys, os, shutil, subprocess, threading, http.server, functools, datetime
from playwright.sync_api import sync_playwright
from helpers import URL, fixtures

out = {}
st = lambda pg: json.loads(pg.evaluate("()=>localStorage.getItem('stormfile_v4')"))
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(400)
    pg.click('[data-act=agreeOwn]'); pg.wait_for_timeout(300)
    v = pg.text_content('#view')
    out['step1'] = 'step 1 of 3' in v and pg.locator('#rnName').count() == 1 and 'Sample data removed' not in pg.evaluate("()=>{ const t=document.querySelector('.toast'); return t ? t.textContent : ''; }")
    pg.click('[data-act=saveName]'); pg.wait_for_timeout(200)
    out['needs_state'] = 'Pick your state' in pg.evaluate("()=>{ const t=document.querySelector('.toast'); return t ? t.textContent : ''; }") and 'step 1 of 3' in pg.text_content('#view')
    pg.fill('#rnName', 'Our house'); pg.fill('#rnStreet', '12 Oak St'); pg.fill('#rnAddr', 'Pass Christian'); pg.select_option('#rnState', 'MS'); pg.fill('#rnZip', '39571')
    pg.click('[data-act=saveName]'); pg.wait_for_timeout(300)
    s = st(pg); P = s['properties'][0]
    out['step2'] = 'step 2 of 3' in pg.text_content('#view') and P['name'] == 'Our house' and P['street'] == '12 Oak St' and P['zip'] == '39571'
    out['focus_heading'] = pg.evaluate("()=>document.activeElement && document.activeElement.id") == 'setupHead'
    # type the policy in, then the policy screen shows the way to step 3
    pg.click('[data-go=policyForm]'); pg.wait_for_timeout(200)
    out['bar_on_form'] = 'step 2 of 3' in pg.text_content('.setupbar')
    pg.fill('#pf-carrier', 'Example Mutual'); pg.fill('#pf-lim-A', '300000'); pg.fill('#pf-windAmt', '2'); pg.click('#policyForm button[type=submit]'); pg.wait_for_timeout(500)
    out['policy_then_next'] = 'What’s covered' in pg.text_content('#view h1') and 'Next: first photos' in pg.text_content('.setupbar')
    pg.click('.setupbar [data-act=setupNext]'); pg.wait_for_timeout(300)
    out['step3'] = 'step 3 of 3' in pg.text_content('#view') and pg.locator('#setupRoom').count() == 1
    pg.select_option('#setupRoom', label='Kitchen'); pg.wait_for_timeout(200)
    pg.set_input_files('input[data-roomphoto][data-source=library]', [fixtures()['small']]); pg.wait_for_timeout(1500)
    s = st(pg); kit = [r for r in s['properties'][0]['rooms'] if r['name'] == 'Kitchen'][0]
    out['step3_photo_in_room'] = len(kit.get('photoData', [])) == 1 and '1 photo saved' in pg.text_content('#view') and 'Done: go to my home' in pg.text_content('#view')
    pg.click('[data-act=setupDone]'); pg.wait_for_timeout(300)
    s = st(pg)
    out['done_home'] = s['tab'] == 'home' and 'setup' not in s and pg.locator('.setupbar').count() == 0 and 'Our house' in pg.text_content('#view h1')
    # skipping works too (second run)
    ctx2 = b.new_context(viewport={'width': 390, 'height': 844}); pg2 = ctx2.new_page(); pg2.goto(URL, wait_until='networkidle'); pg2.wait_for_timeout(300)
    pg2.click('[data-act=agreeOwn]'); pg2.wait_for_timeout(200); pg2.select_option('#rnState', 'TX'); pg2.click('[data-act=saveName]'); pg2.wait_for_timeout(200)
    pg2.click('[data-act=setupNext]'); pg2.wait_for_timeout(200)
    skip_ok = 'Skip for now' in pg2.text_content('[data-act=setupDone]'); pg2.click('[data-act=setupDone]'); pg2.wait_for_timeout(200)
    out['skip_all'] = skip_ok and json.loads(pg2.evaluate("()=>localStorage.getItem('stormfile_v4')"))['tab'] == 'home'
    ctx2.close()
    # rooms first; other sections fold below
    pg.click('nav.tabs button[data-tab=inventory]'); pg.wait_for_timeout(300)
    order = pg.evaluate("""()=>{ const a = document.querySelector('.room'), r = document.getElementById('sec-roof'), o = document.getElementById('sec-outside'), u = document.getElementById('sec-upgrades'), v = document.getElementById('sec-vehicles');
      const pos = e => e ? e.getBoundingClientRect().top + scrollY : -1; return [pos(a), pos(r), pos(o), pos(u), pos(v), !!(r && !r.open)]; }""")
    out['rooms_first'] = order[0] > 0 and order[0] < order[1] < order[2] < order[3] < order[4] and order[5]
    out['add_room_button_one_line'] = pg.evaluate("()=>{ const b = document.querySelector('#addRoom button'); return b.getBoundingClientRect().height < 60 && b.textContent.trim()==='Add'; }")
    # photo-first item
    pg.click('.room-head >> nth=0'); pg.wait_for_timeout(200)
    pg.set_input_files('input[data-itemphoto] >> nth=0', [fixtures()['big']]); pg.wait_for_timeout(2500)
    out['photo_then_name_focus'] = pg.evaluate("()=>document.activeElement && document.activeElement.name") == 'n' and 'Photo saved. Now say what it is.' in pg.text_content('#view')
    pg.keyboard.type('Leather couch'); pg.fill('input[name=y] >> nth=0', '2021'); pg.fill('input[name=t] >> nth=0', '1600')
    pg.click('form[data-additem] button[type=submit] >> nth=0'); pg.wait_for_timeout(400)
    s = st(pg); room = s['properties'][0]['rooms'][0]; it = room['items'][0]
    out['item_has_photo'] = it['n'] == 'Leather couch' and it.get('ph', {}).get('id') and any(ph.get('id') == it['ph']['id'] for ph in room['photoData']) and 'itemPhoto' not in s
    out['item_photo_shown'] = pg.locator('.phbtn.itemph').count() == 1
    out['counts_grammar'] = '1 item' in pg.text_content('.room-head >> nth=0') and '1 items' not in pg.text_content('#view')
    # settings: feedback
    pg.evaluate("()=>{ const x=document.createElement('button'); x.dataset.go='settings'; document.getElementById('view').appendChild(x); x.click(); }"); pg.wait_for_timeout(300)
    out['settings_feedback'] = 'Something confusing, missing or broken?' in pg.text_content('#view') and pg.locator('#view [data-go=feedback]').count() >= 1
    out['errors'] = errs
    b.close()

# the rating box, in the phone app (native mock)
NATIVE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'native')
stub = os.path.join(NATIVE, 'node_modules/@capacitor/core/dist'); made = not os.path.exists(stub); os.makedirs(stub, exist_ok=True)
if made: open(os.path.join(stub, 'capacitor.js'), 'w').write('/* stub */')
subprocess.run(['node', 'scripts/prepare-www.mjs'], cwd=NATIVE, check=True, stdout=subprocess.DEVNULL)
if made: shutil.rmtree(os.path.join(NATIVE, 'node_modules'))
WWW = os.path.join(NATIVE, 'www'); shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'native-mock.js'), os.path.join(WWW, 'vendor/capacitor.js'))
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=WWW)); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True); ctx.add_init_script("window.__plat='ios'")
    pg = ctx.new_page(); errs2 = []; pg.on('pageerror', lambda e: errs2.append(str(e)))
    pg.goto(f'http://127.0.0.1:{srv.server_address[1]}/', wait_until='networkidle'); pg.wait_for_timeout(400)
    pg.click('[data-act=agreeOwn]'); pg.wait_for_timeout(200); pg.select_option('#rnState', 'MS'); pg.click('[data-act=saveName]'); pg.wait_for_timeout(200)
    pg.click('[data-act=setupNext]'); pg.click('[data-act=setupDone]'); pg.wait_for_timeout(200)
    asks = lambda: pg.evaluate("()=>(window.__calls||[]).filter(c=>c[0]==='InAppReview').length")
    def add_item(name):
        pg.fill('input[name=n] >> nth=0', name); pg.fill('input[name=t] >> nth=0', '500'); pg.click('form[data-additem] button[type=submit] >> nth=0'); pg.wait_for_timeout(250)
    pg.click('nav.tabs button[data-tab=inventory]'); pg.wait_for_timeout(200); pg.click('.room-head >> nth=0'); pg.wait_for_timeout(200)
    for i in range(5): add_item(f'Lamp {i}')
    pg.wait_for_timeout(1800)
    out['no_ask_first_days'] = asks() == 0
    # three days later: one more item asks once, and never again
    pg.evaluate("()=>{ const s = JSON.parse(localStorage.getItem('stormfile_v4')); s.agreedAt = new Date(Date.now() - 4*24*3600*1000).toISOString(); localStorage.setItem('stormfile_v4', JSON.stringify(s)); }")
    pg.reload(wait_until='networkidle'); pg.wait_for_timeout(400); pg.click('nav.tabs button[data-tab=inventory]'); pg.wait_for_timeout(200)
    if not pg.locator('input[name=n]').count(): pg.click('.room-head >> nth=0'); pg.wait_for_timeout(200)
    add_item('Lamp 6'); pg.wait_for_timeout(1800)
    first = asks()
    add_item('Lamp 7'); pg.wait_for_timeout(1800)
    out['asks_once_after_use'] = first == 1 and asks() == 1
    out['errors_native'] = errs2
    b.close()
srv.shutdown()
print(json.dumps(out, indent=1))
ok = all(v for k, v in out.items() if not k.startswith('errors')) and not out['errors'] and not out['errors_native']
print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
