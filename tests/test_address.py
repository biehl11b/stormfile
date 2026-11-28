"""Each property's street address: entered when setting up (or later), checked ZIP, shown under the property name and
in the property list, on the claim packet cover, in claim letters and in the message to the adjuster, recorded in
the history, and added for a second property. Also Spanish."""
import json, sys, base64
from playwright.sync_api import sync_playwright
from helpers import URL, open_claim

PDF_TEXT = """async b64 => {
  for(const s of ['vendor/pdf.min.js','vendor/pdf.worker.min.js']) await new Promise((ok,no)=>{ const e=document.createElement('script'); e.src=s; e.onload=ok; e.onerror=no; document.head.appendChild(e); });
  const data = Uint8Array.from(atob(b64), c=>c.charCodeAt(0)); const doc = await pdfjsLib.getDocument({data, isEvalSupported:false}).promise;
  let t = ''; for(let i=1;i<=doc.numPages;i++){ const pg = await doc.getPage(i); const c = await pg.getTextContent(); t += c.items.map(x=>x.str).join(' ') + '\\n'; } return t; }"""
out = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, accept_downloads=True); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(500)
    pg.click('[data-act=agreeOwn]'); pg.wait_for_timeout(300)
    out['fields'] = pg.is_visible('#rnStreet') and pg.is_visible('#rnZip') and pg.get_attribute('#rnStreet', 'autocomplete') == 'address-line1'
    pg.fill('#rnName', 'Our house'); pg.fill('#rnStreet', '101  Beach Blvd'); pg.fill('#rnAddr', 'Pass Christian'); pg.select_option('#rnState', 'MS')
    pg.fill('#rnZip', '3957'); pg.click('[data-act=saveName]'); pg.wait_for_timeout(300)
    out['zip_checked'] = pg.is_visible('#rnZip') and 'ZIP' in (pg.text_content('.toast') or '')
    pg.fill('#rnZip', '39571'); pg.click('[data-act=saveName]'); pg.wait_for_timeout(300)
    st = pg.evaluate("()=>JSON.parse(localStorage.getItem('stormfile_v4'))"); P0 = st['properties'][0]
    out['saved'] = P0['street'] == '101 Beach Blvd' and P0['zip'] == '39571' and P0['address'] == 'Pass Christian, MS' and P0['state'] == 'MS'
    out['history'] = any(h['what'] == 'Property address: 101 Beach Blvd, 39571' for h in P0['history'])
    pg.click('nav.tabs button[data-tab=home]'); pg.wait_for_timeout(200)
    out['shown'] = '101 Beach Blvd, Pass Christian, MS 39571' in pg.text_content('#view')
    # claim: letters, the adjuster message and the packet cover use the full address
    open_claim(pg); pg.evaluate("()=>document.querySelectorAll('#view details').forEach(d=>d.open=true)"); pg.wait_for_timeout(200)
    lt = pg.input_value('#ltOut') if pg.query_selector('#ltOut') else ''
    out['letter'] = 'Property: 101 Beach Blvd, Pass Christian, MS 39571' in lt
    with pg.expect_download(timeout=90000) as dl: pg.click('[data-act=packet]')
    t = pg.evaluate(PDF_TEXT, base64.b64encode(open(dl.value.path(), 'rb').read()).decode())
    out['packet_cover'] = '101 Beach Blvd, Pass Christian, MS 39571' in t
    # a second property with its own address
    pg.click('nav.tabs button[data-tab=home]'); pg.wait_for_timeout(200)
    pg.evaluate("()=>{ const d=document.querySelector('details.add'); d && (d.open=true); }")
    pg.fill('#apName', 'Camp house'); pg.fill('#apStreet', '22 Bayou Rd'); pg.fill('#apAddr', 'Kiln'); pg.select_option('#apState', 'MS'); pg.fill('#apZip', '39556')
    pg.click('#addProp button[type=submit]'); pg.wait_for_timeout(300)
    st = pg.evaluate("()=>JSON.parse(localStorage.getItem('stormfile_v4'))")
    P1 = [x for x in st['properties'] if x['name'] == 'Camp house'][0]
    out['second_property'] = P1['street'] == '22 Bayou Rd' and P1['zip'] == '39556' and P1['address'] == 'Kiln, MS'
    pg.click('nav.tabs button[data-tab=home]'); pg.wait_for_timeout(200)
    out['list_shows_each'] = '22 Bayou Rd, Kiln, MS 39556' in pg.text_content('#view')
    # Spanish
    pg.evaluate("()=>{ const s=JSON.parse(localStorage.getItem('stormfile_v4')); s.lang='es'; s.renaming=true; localStorage.setItem('stormfile_v4', JSON.stringify(s)); }")
    pg.reload(wait_until='networkidle'); pg.wait_for_timeout(500)
    v = pg.text_content('#view')
    out['spanish'] = 'Dirección (calle y número)' in v and 'Código postal' in v and 'Street address' not in v
    out['errors'] = errs
    b.close()
ok = all(v is True for k, v in out.items() if k != 'errors') and not out['errors']
print(json.dumps(out, indent=1, ensure_ascii=False)); print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
