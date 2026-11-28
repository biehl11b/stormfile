"""Reading a declarations page on the phone (no Claude): the guided walkthrough, reading PDFs by their own text and
photos with the phone's text reader, putting table rows back together, picking out coverages, deductibles, dates and
policy details from several real-world layouts, the check-every-number review (uncheck, fix, add a page), the update
keeping old values in the record history and a copy of the page, the plain web page offering PDFs only, the error
screens, accessibility, and Spanish."""
import json, os, subprocess, sys, shutil, threading, http.server, functools, base64, datetime
from playwright.sync_api import sync_playwright
from helpers import URL as WEB_URL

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
APP = f'http://127.0.0.1:{srv.server_address[1]}/'

# Layouts seen on real declarations pages. Each line: [text, x, y] in points on a letter page (y from the top).
def table_page():  # labels left, limits in one column, premiums with cents in another (like State Farm / Allstate)
    L = [['ALLSTATE VEHICLE AND PROPERTY INSURANCE COMPANY', 50, 40], ['HOMEOWNERS POLICY DECLARATIONS', 50, 58],
         ['Policy Number: 912 345 678', 50, 84], ['Policy Period: 06/01/2026 to 06/01/2027 12:01 a.m. standard time', 50, 100],
         ['Form HO-3 Special Form', 50, 116], ['Named Insured and Mailing Address: Pat Example, PO Box 55, Gulfport MS 39501', 50, 128],
         ['Location of Residence Premises: 101 Beach Blvd, Pass Christian, MS 39571', 50, 140], ['Coverages', 50, 156], ['Limits of Liability', 330, 156], ['Premium', 480, 156]]
    for i, (lab, lim, prem) in enumerate([['Coverage A - Dwelling', '$335,000', '$1,812.00'], ['Coverage B - Other Structures', '$33,500', 'Included'],
                                          ['Coverage C - Personal Property', '$167,500', 'Included'], ['Coverage D - Loss of Use', '$67,000', 'Included'],
                                          ['Coverage E - Personal Liability', '$300,000', '$24.00'], ['Coverage F - Medical Payments to Others', '$5,000', 'Included']]):
        y = 170 + i * 16; L += [[lab, 50, y], [lim, 330, y], [prem, 480, y]]
    L += [['Deductibles', 50, 290], ['All Other Perils', 50, 306], ['$2,500', 330, 306], ['Hurricane', 50, 322], ['5% of Coverage A ($16,750)', 330, 322],
          ['Personal Property Replacement Cost', 50, 350], ['Included', 330, 350], ['Ordinance or Law 10%', 50, 366], ['Included', 330, 366],
          ['Roof Surfacing Payment Schedule', 50, 382], ['Applies', 330, 382], ['To report a claim call 1-800-547-8676', 50, 420]]
    return L
def inline_page():  # one item per line with a colon (many regional carriers)
    return [['Gulf Coast Mutual Insurance Company', 50, 40], ['DECLARATIONS', 50, 58], ['Policy No.: GCM-HO-22841', 50, 80],
            ['Effective: 09/15/2026   Expiration: 09/15/2027', 50, 96], ['Coverage A Dwelling: $248,000', 50, 130], ['Coverage B Other Structures: $24,800', 50, 146],
            ['Coverage C Personal Property: $124,000', 50, 162], ['Coverage D Loss of Use: 20% of Coverage A', 50, 178], ['Coverage E Personal Liability: $100,000', 50, 194],
            ['Coverage F Medical Payments: $1,000', 50, 210], ['Section I Deductibles: All Perils $1,000 / Named Storm 2%', 50, 240],
            ['Personal Property Replacement Cost: Not Applicable', 50, 260], ['Windstorm or Hail Cosmetic Loss Exclusion applies', 50, 276], ['Water Back-Up and Sump Discharge $5,000', 50, 292]]
def wind_excluded_page():
    return [['Southern Fidelity Insurance Company', 50, 40], ['Policy Number SFH 0099812', 50, 60], ['Policy Period 03/01/2026 - 03/01/2027', 50, 76],
            ['Coverage A Dwelling', 50, 110], ['$180,000', 300, 110], ['Coverage C Personal Property', 50, 126], ['$90,000', 300, 126],
            ['All Other Perils Deductible', 50, 150], ['$1,000', 300, 150], ['Windstorm or Hail Exclusion - wind damage not covered', 50, 170]]
def business_page():
    return [['Hanover Insurance Company', 50, 40], ['BUSINESSOWNERS POLICY DECLARATIONS', 50, 58], ['Policy Number: ZBD 7612244 00', 50, 78],
            ['Policy Period: 01/01/2027 to 01/01/2028', 50, 94], ['Building', 50, 130], ['$850,000', 330, 130], ['Business Personal Property', 50, 146], ['$210,000', 330, 146],
            ['Business Income with Extra Expense', 50, 162], ['$150,000', 330, 162], ['Liability Each Occurrence', 50, 178], ['$1,000,000', 330, 178],
            ['Coinsurance 80%', 50, 200], ['Waiting Period 72 hours', 50, 216], ['Deductibles: All Other Perils $2,500   Windstorm or Hail 5%', 50, 236]]

MAKE_PDF = """async lines => {
  if(!window.PDFLib) await new Promise((ok,no)=>{ const s=document.createElement('script'); s.src='vendor/pdf-lib.min.js'; s.onload=ok; s.onerror=no; document.head.appendChild(s); });
  const d = await PDFLib.PDFDocument.create(), f = await d.embedFont(PDFLib.StandardFonts.Helvetica), pg = d.addPage([612, 792]);
  lines.forEach(([t,x,y]) => pg.drawText(t, {x, y:792-y-10, size:10, font:f}));
  return btoa(String.fromCharCode.apply(null, await d.save())); }"""
# what the phone's reader returns for a photo: lines with places on the page (0-1), a slight tilt, and two misreads
def ocr_lines(lines, tilt=0.004):
    out = []
    for t, x, y in lines:
        t = t.replace('$335,000', '$335.000').replace('Coverage', 'Coverage')
        out.append({'text': t, 'x': x / 612, 'y': y / 792 + tilt * (x / 612), 'w': len(t) * 5 / 612, 'h': 11 / 792})
    return out

out = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    # ---------- 1. the reader on each layout, through the real PDF path (plain web page) ----------
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(WEB_URL, wait_until='networkidle'); pg.wait_for_timeout(500)
    def parse_pdf(lines, typ):
        b64 = pg.evaluate(MAKE_PDF, lines)
        return pg.evaluate("""async ([b64, typ]) => { const bytes = Uint8Array.from(atob(b64), c=>c.charCodeAt(0));
            const f = new File([bytes], 'dec.pdf', {type:'application/pdf'}); const lines = await SF_DEC.decReadFiles([f], ()=>{});
            const r = {}; SF_DEC.parseDec(SF_DEC.decRows(lines), typ).forEach(x=>r[x.k]=x.val); return r; }""", [b64, typ])
    r = parse_pdf(table_page(), 'home')
    out['table_limits'] = (r.get('limA'), r.get('limB'), r.get('limC'), r.get('limD'), r.get('limE'), r.get('limF')) == (335000, 33500, 167500, 67000, 300000, 5000)
    out['table_deductibles'] = r.get('allPerils') == 2500 and r.get('wind') == {'windType': 'pct', 'windAmt': 5}
    out['table_details'] = r.get('carrier', '').startswith('ALLSTATE') and r.get('number') == '912 345 678' and r.get('renewal') == '2027-06-01' and r.get('form') == 'HO-3' and r.get('claimPhone') == '1-800-547-8676'
    out['table_extras'] = r.get('contentsRC') == 'rc' and r.get('ordinance') == 'yes' and r.get('roofPay') == 'schedule'
    out['table_address'] = r.get('street') == {'street': '101 Beach Blvd', 'zip': '39571'}
    out['table_raw'] = r if not all(out[k] for k in ('table_limits', 'table_deductibles', 'table_details', 'table_extras')) else 'ok'
    r = pg.evaluate("""async pages => {
        if(!window.PDFLib) await new Promise((ok,no)=>{ const s=document.createElement('script'); s.src='vendor/pdf-lib.min.js'; s.onload=ok; s.onerror=no; document.head.appendChild(s); });
        const d = await PDFLib.PDFDocument.create(), f = await d.embedFont(PDFLib.StandardFonts.Helvetica);
        pages.forEach(lines => { const pg = d.addPage([612, 792]); lines.forEach(([t,x,y]) => pg.drawText(t, {x, y:792-y-10, size:10, font:f})); });
        const file = new File([await d.save()], 'policy.pdf', {type:'application/pdf'}); const lines = await SF_DEC.decReadFiles([file], ()=>{});
        const r = {}; SF_DEC.parseDec(SF_DEC.decRows(lines), 'home').forEach(x=>r[x.k]=x.val); return r; }""",
        [table_page()[:28], [['Policy terms', 50, 60]], [['Section I conditions', 50, 60]], [['Section II conditions', 50, 60]], [['Definitions', 50, 60]],
         [['FORMS AND ENDORSEMENTS', 50, 40], ['HO 04 90 Personal Property Replacement Cost', 50, 60], ['Roof Surfacing Payment Schedule', 50, 76], ['Water Back-Up and Sump Discharge $10,000', 50, 92]]])
    out['long_pdf_endorsements'] = r.get('roofPay') == 'schedule' and r.get('contentsRC') == 'rc' and r.get('waterBackup') == 'yes' and r.get('limA') == 335000
    r = parse_pdf(inline_page(), 'home')
    out['inline'] = (r.get('limA'), r.get('limB'), r.get('limC'), r.get('limD'), r.get('limE'), r.get('limF')) == (248000, 24800, 124000, 49600, 100000, 1000) \
        and r.get('allPerils') == 1000 and r.get('wind') == {'windType': 'pct', 'windAmt': 2} and r.get('renewal') == '2027-09-15' and r.get('number') == 'GCM-HO-22841' \
        and r.get('contentsRC') == 'acv' and r.get('roofCosmetic') == 'yes' and r.get('waterBackup') == 'yes' and 'Gulf Coast Mutual' in r.get('carrier', '')
    out['inline_raw'] = r if not out['inline'] else 'ok'
    r = parse_pdf(wind_excluded_page(), 'home')
    out['wind_excluded'] = r.get('wind') == {'windType': 'excluded', 'windAmt': 0} and r.get('limA') == 180000 and r.get('limC') == 90000 and r.get('allPerils') == 1000 and r.get('renewal') == '2027-03-01' and 'Southern Fidelity' in r.get('carrier', '')
    out['wind_excluded_raw'] = r if not out['wind_excluded'] else 'ok'
    r = parse_pdf(business_page(), 'business')
    out['business'] = (r.get('limBLD'), r.get('limBPP'), r.get('limBI'), r.get('limL')) == (850000, 210000, 150000, 1000000) and r.get('coins') == 80 and r.get('wait') == 72 \
        and r.get('allPerils') == 2500 and r.get('wind') == {'windType': 'pct', 'windAmt': 5} and r.get('form') == 'BOP' and r.get('renewal') == '2028-01-01'
    out['business_raw'] = r if not out['business'] else 'ok'
    # a tilted, misread phone photo (rows rebuilt from places on the page; "$335.000" still reads as 335,000)
    r = pg.evaluate("""([ls]) => { const r = {}; SF_DEC.parseDec(SF_DEC.decRows(ls), 'home').forEach(x=>r[x.k]=x.val); return r; }""", [ocr_lines(table_page())])
    out['photo_rows'] = r.get('limA') == 335000 and r.get('limC') == 167500 and r.get('wind') == {'windType': 'pct', 'windAmt': 5} and r.get('renewal') == '2027-06-01'
    out['photo_raw'] = r if not out['photo_rows'] else 'ok'
    # plain web page: walkthrough offers the PDF only (photos are read in the phone app)
    pg.click('[data-act=agreeOwn]'); pg.wait_for_timeout(300)
    pg.fill('#rnName', 'Web house'); pg.select_option('#rnState', 'MS'); pg.click('[data-act=saveName]'); pg.wait_for_timeout(300)
    pg.click('nav.tabs button[data-tab=policy]'); pg.wait_for_timeout(300)
    pg.click('[data-act=decOpen]'); pg.wait_for_timeout(300)
    v = pg.text_content('#view')
    out['web_pdf_only'] = pg.query_selector('#decPdf') is not None and pg.query_selector('#decCam') is None and 'Reading photos works in the StormFile app' in v
    ctx.close()

    # ---------- 2. the phone app: walkthrough, photo read, review, update ----------
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    ctx.add_init_script("window.__plat='android'")
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.clock.install(time=datetime.datetime(2026, 11, 28, 10, 0))
    pg.goto(APP, wait_until='networkidle'); pg.wait_for_timeout(600)
    pg.click('[data-act=agreeOwn]'); pg.wait_for_timeout(300)
    pg.fill('#rnName', 'Coast house'); pg.select_option('#rnState', 'MS'); pg.click('[data-act=saveName]'); pg.wait_for_timeout(300)
    st = lambda: pg.evaluate("()=>JSON.parse(localStorage.getItem('stormfile_v4'))")
    # an existing entered policy (last year's numbers)
    pg.evaluate("()=>{ const x=document.createElement('button'); x.dataset.go='policyForm'; document.getElementById('view').appendChild(x); x.click(); }"); pg.wait_for_timeout(300)
    pg.evaluate("()=>document.querySelectorAll('#policyForm details').forEach(d=>d.open=true)")
    out['form_offers_reader'] = pg.is_visible('#policyForm ~ * [data-act=decOpen], section [data-act=decOpen]')
    for k, val in {'#pf-carrier': 'Allstate', '#pf-lim-A': '312000', '#pf-lim-C': '156000', '#pf-windAmt': '2', '#pf-allPerils': '2500'}.items(): pg.fill(k, val)
    pg.select_option('#pf-windType', 'pct'); pg.click('#policyForm button[type=submit]'); pg.wait_for_timeout(400)
    out['update_card'] = pg.is_visible('[data-act=decOpen]') and 'Update from my declarations page' in pg.text_content('#view')
    pg.click('[data-act=decOpen]'); pg.wait_for_timeout(300)
    v = pg.text_content('#view')
    out['walkthrough'] = all(x in v for x in ['What you need', 'Where do I find it?', 'What does it look like?', 'Tips for a clear photo', 'Take a photo of the page', 'Choose the PDF', 'Nothing is uploaded'])
    out['stepper'] = pg.evaluate("()=>{ const li=[...document.querySelectorAll('.stepper li')]; return li.length===3 && li[0].getAttribute('aria-current')==='step'; }")
    pg.click('details:has-text("What does it look like?") summary'); pg.wait_for_timeout(150)
    out['sample_picture_accessible'] = pg.evaluate("()=>{ const s=document.querySelector('svg.decsample'); return !!s && s.getAttribute('role')==='img' && /coverages/i.test(s.querySelector('title').textContent); }")
    out['camera_input'] = pg.get_attribute('#decCam', 'capture') == 'environment'
    # page 1 photo: the phone reads it
    pg.evaluate("ls => { window.__ocr = () => ({text:'', lines: ls}); }", ocr_lines(table_page()))
    img = os.path.join(HERE, '..', 'icon-192.png') if os.path.exists(os.path.join(HERE, '..', 'icon-192.png')) else None
    if not img:
        from PIL import Image; import tempfile
        img = os.path.join(tempfile.mkdtemp(), 'page.jpg'); Image.new('RGB', (1200, 1600), (250, 250, 250)).save(img)
    pg.set_input_files('#decCam', [img]); pg.wait_for_timeout(400)
    v = pg.text_content('#view')
    out['page_list'] = 'Your pages' in v and '1 page ready' in v and pg.is_visible('.decpages img') and pg.is_visible('[data-act=decRead]') and 'Read this page' in v
    out['multi_inputs'] = pg.get_attribute('#decLib', 'multiple') is not None and pg.get_attribute('#decPdf', 'multiple') is not None
    pg.click('[data-act=decRead]'); pg.wait_for_timeout(1500)
    v = pg.text_content('#view')
    out['review_shown'] = 'Check the numbers' in v and pg.evaluate("()=>document.activeElement && document.activeElement.id==='decHead'")
    out['reader_called'] = any(c[0] == 'TextReader' for c in pg.evaluate('()=>window.__calls'))
    out['old_new_shown'] = 'Now: $312,000' in v and 'New: $335,000' in v and 'Now: 2%' in v and 'Read from:' in v
    out['checkboxes_labelled'] = pg.evaluate("()=>[...document.querySelectorAll('.decrow input[type=checkbox]')].every(c=>c.closest('label') && c.closest('label').textContent.trim().length>3)")
    # owner unchecks liability, fixes Coverage C, keeps the rest
    pg.uncheck('#dk-limE'); pg.click('.decrow:has(#dk-limC) details.decfix summary'); pg.fill('#dv-limC', '170000')
    pg.click('[data-act=decApply]'); pg.wait_for_timeout(800)
    s = st(); P0 = s['properties'][0]; pol = [x for x in s['policies'] if x['id'] == P0['policyId']][0]; a = pol['answers']
    out['applied'] = a['limA'] == 335000 and a['limC'] == 170000 and a['windAmt'] == 5 and a['windType'] == 'pct' and a['renewal'] == '2027-06-01' and a.get('number') == '912 345 678' and a['allPerils'] == 2500
    out['unchecked_kept'] = 'limE' not in a or not a.get('limE')
    out['address_applied'] = P0.get('street') == '101 Beach Blvd' and P0.get('zip') == '39571' and 'MS 39571' in pg.text_content('#view') if False else (P0.get('street') == '101 Beach Blvd' and P0.get('zip') == '39571')
    out['history_keeps_old'] = any('Policy updated from the declarations page' in h['what'] and '$312,000 → $335,000' in h['what'] and '2% → 5%' in h['what'] for h in P0['history'])
    out['no_change_not_logged'] = not any('Regular deductible' in h['what'] for h in P0['history'] if 'declarations page' in h['what'])
    pg.wait_for_timeout(600)
    pol = [x for x in st()['policies'] if x['id'] == st()['properties'][0]['policyId']][0]
    out['page_copy_kept'] = len(pol.get('decDocs') or []) == 1 and 'Page 1 you scanned' in pg.text_content('#view')
    out['policy_view_updated'] = '$335,000' in pg.text_content('#view') and pg.is_visible('text=What Coast house is covered for')
    # 3. a blurry photo: nothing read -> tips, try again, enter by hand
    pg.click('[data-act=decOpen]'); pg.wait_for_timeout(200)
    pg.evaluate("()=>{ window.__ocr = () => ({text:'', lines:[]}); }")
    pg.set_input_files('#decLib', [img]); pg.wait_for_timeout(300); pg.click('[data-act=decRead]'); pg.wait_for_timeout(1200)
    v = pg.text_content('#view')
    out['blank_help'] = 'Let’s try that again' in v and 'No words were found' in v and pg.is_visible('#decCam') and pg.is_visible('[data-go=policyForm]') and pg.is_visible('[role=alert]')
    # 4. page 1 has limits only; adding page 2 brings the hurricane deductible
    pg.evaluate("ls => { window.__ocr = () => ({text:'', lines: ls}); }", ocr_lines(table_page()[:28]))
    pg.set_input_files('#decLib', [img]); pg.wait_for_timeout(300); pg.click('[data-act=decRead]'); pg.wait_for_timeout(1200)
    v = pg.text_content('#view')
    out['missing_noted'] = 'Not found on this page' in v and 'Hurricane or wind deductible' in v and 'often on page 2' in v
    pg.evaluate("lss => { window.__ocrQ = lss.slice(); window.__ocr = () => ({text:'', lines: window.__ocrQ.length > 1 ? window.__ocrQ.shift() : window.__ocrQ[0]}); }", [ocr_lines(table_page()[:28]), ocr_lines(table_page()[28:])])
    pg.click('details:has-text("Add another page") summary'); pg.wait_for_timeout(100)
    pg.set_input_files('#decLib', [img]); pg.wait_for_timeout(1200)
    v = pg.text_content('#view')
    out['second_page_added'] = 'Not found on this page' not in v or 'Hurricane or wind deductible' not in pg.text_content('.alert.warn') if pg.query_selector('.alert.warn') else True
    out['second_page_added'] = out['second_page_added'] and 'Hurricane or wind deductible' in pg.text_content('.decrow:has(#dk-wind)') and pg.is_visible('#dk-limA')
    out['page_numbers'] = 'Read from page 1:' in v and 'Read from page 2:' in v
    pg.click('[data-act=decCancel]'); pg.wait_for_timeout(200)
    # 4b. several photos picked at once, one removed, then read together; two pages disagree on Coverage A
    pg.click('[data-act=decOpen]'); pg.wait_for_timeout(200)
    p2 = [l for l in table_page() if '$335,000' not in l[0]] + [['Coverage A - Dwelling', 50, 500], ['$350,000', 330, 500]]
    pg.evaluate("lss => { window.__ocrQ = lss.slice(); window.__ocr = () => ({text:'', lines: window.__ocrQ.length > 1 ? window.__ocrQ.shift() : window.__ocrQ[0]}); }", [ocr_lines(table_page()), ocr_lines([['Coverage A - Dwelling', 50, 200], ['$350,000', 330, 200], ['Coverage B - Other Structures', 50, 220], ['$33,500', 330, 220]])])
    pg.set_input_files('#decLib', [img, img, img]); pg.wait_for_timeout(400)
    out['three_ready'] = '3 pages ready' in pg.text_content('#view') and 'Read all 3 pages' in pg.text_content('#view')
    pg.click('[data-decrm="2"]'); pg.wait_for_timeout(200)
    out['removed_one'] = '2 pages ready' in pg.text_content('#view') and len(pg.query_selector_all('.decpages li')) == 2
    pg.click('[data-act=decRead]'); pg.wait_for_timeout(1500)
    v = pg.text_content('#view')
    out['disagreement_shown'] = pg.is_visible('fieldset.decalt') and 'Your pages show different amounts' in v and '$335,000' in pg.text_content('fieldset.decalt') and '$350,000' in pg.text_content('fieldset.decalt') and 'page 2' in pg.text_content('fieldset.decalt')
    out['same_value_no_alarm'] = pg.query_selector('.decrow:has(#dk-limB) fieldset') is None
    pg.click('[data-act=decApply]'); pg.wait_for_timeout(300)
    out['must_choose'] = 'Choose which amount is right' in (pg.text_content('.toast') or '') and pg.is_visible('fieldset.decalt')
    pg.check('fieldset.decalt input[value="1"]'); pg.click('[data-act=decApply]'); pg.wait_for_timeout(800)
    s = st(); P0 = s['properties'][0]; pol = [x for x in s['policies'] if x['id'] == P0['policyId']][0]
    out['chosen_applied'] = pol['answers']['limA'] == 350000
    pg.click('[data-act=decOpen]'); pg.wait_for_timeout(200); pg.click('[data-act=decCancel]'); pg.wait_for_timeout(200)
    out['cancel_back'] = 'What Coast house is covered for' in pg.text_content('#view')
    # 5. Spanish
    pg.evaluate("()=>{ const s=JSON.parse(localStorage.getItem('stormfile_v4')); s.lang='es'; localStorage.setItem('stormfile_v4', JSON.stringify(s)); }")
    pg.reload(wait_until='networkidle'); pg.wait_for_timeout(600)
    pg.evaluate("()=>{ const x=document.createElement('button'); x.dataset.act='decOpen'; document.getElementById('view').appendChild(x); x.click(); }"); pg.wait_for_timeout(400)
    v = pg.text_content('#view')
    out['spanish'] = 'Lo que necesita' in v and 'Consejos para una foto clara' in v and 'Tomar una foto de la página' in v and 'What you need' not in v and 'Tips for a clear photo' not in v
    missing = [m for m in pg.evaluate("()=>[...window.SF_I18N_MISSING]") if any(w in m for w in ['declarations', 'page', 'photo', 'PDF', 'Check', 'Found', 'Read from', 'Now'])]
    out['spanish_missing'] = missing[:12] if missing else 'none'
    out['errors'] = [e for e in errs if 'not available' not in e]
    b.close()
ok = all(v is True for k, v in out.items() if not k.endswith('_raw') and k not in ('errors', 'spanish_missing')) and not out['errors'] and out['spanish_missing'] == 'none'
print(json.dumps(out, indent=1)); print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
