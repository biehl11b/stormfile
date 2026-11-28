"""Practice mode: with your own (empty) records you can run a practice storm (forecast, watch, warning, passed) and a
practice claim. A banner shows on every screen, letters and "send to adjuster" are blocked, the packet is stamped
PRACTICE, and ending practice puts the real claim, storm setting and record history back exactly as they were, and
removes damage photos added only to the practice claim. Real belongings added during practice stay."""
import json, sys, base64, datetime
from playwright.sync_api import sync_playwright
from helpers import URL, open_claim, fixtures

PDF_TEXT = """async b64 => {
  for(const s of ['vendor/pdf.min.js','vendor/pdf.worker.min.js']) await new Promise((ok,no)=>{ const e=document.createElement('script'); e.src=s; e.onload=ok; e.onerror=no; document.head.appendChild(e); });
  const data = Uint8Array.from(atob(b64), c=>c.charCodeAt(0)); const doc = await pdfjsLib.getDocument({data, isEvalSupported:false}).promise;
  let t = ''; for(let i=1;i<=doc.numPages;i++){ const pg = await doc.getPage(i); const c = await pg.getTextContent(); t += c.items.map(x=>x.str).join(' ') + '\\n'; } return t; }"""
FILES = """async () => { const d = await new Promise((ok,no)=>{ const r = indexedDB.open('stormfile',1); r.onsuccess=()=>ok(r.result); r.onerror=()=>no(r.error); });
  if(!d.objectStoreNames.contains('files')) return [];
  return await new Promise(ok=>{ const q = d.transaction('files').objectStore('files').getAllKeys(); q.onsuccess=()=>ok(q.result.map(String)); }); }"""
out = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, accept_downloads=True)
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.clock.install(time=datetime.datetime(2026, 11, 28, 10, 0))
    pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(500)
    pg.click('[data-act=agreeOwn]'); pg.wait_for_timeout(300)
    pg.fill('#rnName', 'My house'); pg.select_option('#rnState', 'MS'); pg.click('[data-act=saveName]'); pg.wait_for_timeout(300)
    st = lambda: pg.evaluate("()=>JSON.parse(localStorage.getItem('stormfile_v4'))")
    out['starts_empty'] = st()['sample'] is False and len(st()['properties']) == 1
    before = st(); claim0 = json.dumps(before['properties'][0]['claim'], sort_keys=True); hist0 = len(before['properties'][0].get('history', []))
    threat0 = before['threat']

    # 1. Storm tab offers a practice storm; starting it shows the banner and the steps
    pg.click('nav.tabs button[data-tab=storm]'); pg.wait_for_timeout(300)
    out['offer_on_storm'] = pg.is_visible('[data-act=startPractice]')
    pg.click('[data-act=startPractice]'); pg.wait_for_timeout(300)
    v = pg.text_content('#view')
    out['banner'] = pg.is_visible('.practicebar') and 'Practice mode' in pg.text_content('.practicebar')
    out['forecast_step'] = 'Practice storm' in v and 'Practice: a hurricane is forecast' in v and 'What your phone would show' in v and 'A storm may reach My house in 5 days' in v and 'Delia' not in v
    pg.click('.levels [data-level=warning]'); pg.wait_for_timeout(200)
    out['warning_step'] = 'Hurricane warning' in pg.text_content('#view') and 'Final checklist' in pg.text_content('#view')
    pg.click('nav.tabs button[data-tab=home]'); pg.wait_for_timeout(200)
    out['banner_everywhere'] = pg.is_visible('.practicebar')
    pg.click('nav.tabs button[data-tab=storm]'); pg.wait_for_timeout(200)
    pg.click('.levels [data-level=after]'); pg.wait_for_timeout(200)
    pg.click('[data-act=startPracticeClaim]'); pg.wait_for_timeout(300)

    # 2. practice claim: walk it, add a real belonging along the way, try to send (blocked), make the stamped packet
    pg.click('nav.tabs button[data-tab=claim]'); pg.wait_for_timeout(200)
    out['claim_started'] = st()['properties'][0]['claim'].get('started') is True and pg.is_visible('.practicebar')
    pg.evaluate("()=>document.querySelectorAll('#view details').forEach(d=>d.open=true)")
    if pg.is_visible('#clNum'): pg.fill('#clNum', 'PRACTICE-123'); pg.press('#clNum', 'Tab')
    pg.evaluate("()=>document.querySelectorAll('#view details').forEach(d=>d.open=true)")
    lock = pg.query_selector('#sec-lock [data-act=lockRecord]')
    if lock: lock.click(); pg.wait_for_timeout(600)
    out['practice_history_tagged'] = any(h.get('pr') and h['what'].startswith('Practice: ') for h in st()['properties'][0]['history'])
    # a damage photo added to the practice claim
    files0 = set(pg.evaluate(FILES))
    dmg = pg.query_selector('#view input[type=file][data-dmgphoto], #view input[type=file][data-claimphoto], #view input[type=file][data-damage]')
    if dmg:
        dmg.set_input_files([fixtures()['small']]); pg.wait_for_timeout(1500)
    added_files = set(pg.evaluate(FILES)) - files0
    pg.evaluate("()=>document.querySelectorAll('#view details').forEach(d=>d.open=true)")
    pg.click('[data-act=packetSend]'); pg.wait_for_timeout(400)
    out['send_blocked'] = 'nothing is sent' in (pg.text_content('.toast') or '') and not any('opened to send' in h['what'] for h in st()['properties'][0]['history'])
    lt = pg.query_selector('a#ltMail')
    if lt:
        lt.click(); pg.wait_for_timeout(300)
        out['letter_blocked'] = 'nothing is sent' in (pg.text_content('.toast') or '')
    with pg.expect_download(timeout=90000) as dl: pg.click('[data-act=packet]')
    t = pg.evaluate(PDF_TEXT, base64.b64encode(open(dl.value.path(), 'rb').read()).decode())
    out['packet_stamped'] = t.count('PRACTICE - NOT A REAL CLAIM') >= 1
    # a real belonging added during practice
    pg.click('nav.tabs button[data-tab=inventory]'); pg.wait_for_timeout(200)
    pg.evaluate("()=>{ const b=document.querySelector('.room-head'); b && b.click(); }"); pg.wait_for_timeout(200)
    rid = pg.get_attribute('[data-priceitem]', 'data-priceitem')
    pg.fill(f'#n-{rid}', 'Dining table'); pg.fill(f'#v-{rid}', '900'); pg.click(f'form[data-additem="{rid}"] button[type=submit]'); pg.wait_for_timeout(300)

    # 3. end practice: real claim, storm setting and history back; real item kept; practice photo removed
    pg.click('.practicebar [data-act=endPractice]'); pg.wait_for_timeout(500)
    s = st(); P0 = s['properties'][0]
    out['banner_gone'] = not pg.is_visible('.practicebar') and 'practice' not in s
    out['claim_restored'] = json.dumps(P0['claim'], sort_keys=True) == claim0
    out['threat_restored'] = s['threat'] == threat0
    out['history_clean'] = not any(h.get('pr') or h['what'].startswith('Practice: ') for h in P0.get('history', [])) and len(P0.get('history', [])) == hist0 + 1 and any(h['what'].startswith('Added Dining table') for h in P0['history'])
    out['real_item_kept'] = any(it['n'] == 'Dining table' for r in P0['rooms'] for it in r['items'])
    pg.wait_for_timeout(300)
    out['practice_files_removed'] = not (added_files & set(pg.evaluate(FILES)))
    out['added_damage_photo'] = bool(added_files) if dmg else 'no damage-photo input found'
    # 4. the claim tab also offers a practice claim directly
    pg.click('nav.tabs button[data-tab=claim]'); pg.wait_for_timeout(200)
    out['offer_on_claim'] = pg.is_visible('[data-act=startPracticeClaim]')
    pg.click('[data-act=startPracticeClaim]'); pg.wait_for_timeout(300)
    out['direct_practice_claim'] = st().get('practice') is not None and st()['threat'] == 'after' and pg.is_visible('.practicebar')
    pg.click('.practicebar [data-act=endPractice]'); pg.wait_for_timeout(300)
    out['direct_restored'] = json.dumps(st()['properties'][0]['claim'], sort_keys=True) == claim0 and st()['threat'] == threat0
    out['errors'] = errs
    b.close()
ok = all(v is True for k, v in out.items() if k not in ('errors', 'added_damage_photo')) and not out['errors']
print(json.dumps(out, indent=1)); print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
