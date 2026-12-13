"""Price help for belongings: a rough new-price guide shows while the item name is typed, tapping a price fills in
"Price new today" (the owner approves it by saving), a Google Shopping search opens for today's price, a pasted link is
kept, price paid is optional, an existing item's price can be checked later, and the claim packet says where each
new price came from. Also Spanish."""
import json, sys, base64, re, datetime
from playwright.sync_api import sync_playwright
from helpers import URL, start_own

PDF_TEXT = """async b64 => {
  for(const s of ['vendor/pdf.min.js','vendor/pdf.worker.min.js']) await new Promise((ok,no)=>{ const e=document.createElement('script'); e.src=s; e.onload=ok; e.onerror=no; document.head.appendChild(e); });
  const data = Uint8Array.from(atob(b64), c=>c.charCodeAt(0)); const doc = await pdfjsLib.getDocument({data, isEvalSupported:false}).promise;
  let t = ''; for(let i=1;i<=doc.numPages;i++){ const pg = await doc.getPage(i); const c = await pg.getTextContent(); t += c.items.map(x=>x.str).join(' ') + '\\n'; } return t; }"""
out = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, accept_downloads=True)
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.clock.install(time=datetime.datetime(2026, 11, 28, 10, 0))
    pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(500)
    pg.click('[data-act=agreeOwn]'); pg.wait_for_timeout(300)
    pg.fill('#rnName', 'Price house'); pg.select_option('#rnState', 'MS'); pg.click('[data-act=saveName]'); pg.wait_for_timeout(300)
    st = lambda: pg.evaluate("()=>JSON.parse(localStorage.getItem('stormfile_v4'))")
    pg.click('nav.tabs button[data-tab=inventory]'); pg.wait_for_timeout(300)
    pg.evaluate("()=>{ const b=document.querySelector('.room-head'); b && b.click(); }"); pg.wait_for_timeout(300)
    rid = pg.get_attribute('[data-priceitem]', 'data-priceitem')

    # 1. typing the name shows the rough guide and a Google Shopping search, without losing the cursor
    pg.click(f'#n-{rid}'); pg.keyboard.type('Leather couch'); pg.wait_for_timeout(200)
    hint = pg.text_content(f'#ph-{rid}')
    out['guide_shows'] = 'Rough price for a new sofa' in hint and '$700' in hint and '$2,500' in hint
    href = pg.get_attribute(f'#ph-{rid} a[data-shop]', 'href') or ''
    out['shop_link'] = href.startswith('https://www.google.com/search?q=') and 'Leather%20couch' in href and pg.get_attribute(f'#ph-{rid} a[data-shop]', 'target') == '_blank'
    # 1b. pick a different search site or AI helper: the button changes right away, the name stays typed, and the choice is remembered
    pg.select_option(f'#ph-{rid} select[data-pricesite]', 'chatgpt'); pg.wait_for_timeout(200)
    href2 = pg.get_attribute(f'#ph-{rid} a[data-shop]', 'href') or ''
    out['site_switch'] = href2.startswith('https://chatgpt.com/?q=') and 'Leather%20couch' in href2 and 'ChatGPT' in pg.text_content(f'#ph-{rid} a[data-shop]') and st().get('priceSite') == 'chatgpt' and pg.input_value(f'#n-{rid}') == 'Leather couch'
    pg.select_option(f'#ph-{rid} select[data-pricesite]', 'amazon'); pg.wait_for_timeout(200)
    out['site_amazon'] = (pg.get_attribute(f'#ph-{rid} a[data-shop]', 'href') or '').startswith('https://www.amazon.com/s?k=Leather%20couch')
    pg.select_option(f'#ph-{rid} select[data-pricesite]', 'google'); pg.wait_for_timeout(200)
    out['focus_kept'] = pg.evaluate(f"()=>document.activeElement && document.activeElement.id==='n-{rid}'") and pg.input_value(f'#n-{rid}') == 'Leather couch'

    # 2. tap a guide price: it fills "Price new today"; nothing is saved until the owner taps Add item
    pg.click(f'#ph-{rid} [data-useprice] >> nth=1'); pg.wait_for_timeout(200)
    out['use_fills_field'] = pg.input_value(f'#t-{rid}') == '1600'
    out['not_saved_yet'] = len(st()['properties'][0]['rooms'][0]['items']) == 0
    pg.fill(f'#y-{rid}', '2019'); pg.click(f'form[data-additem="{rid}"] button[type=submit]'); pg.wait_for_timeout(300)
    it = st()['properties'][0]['rooms'][0]['items'][0]
    out['saved_guide_price'] = it.get('t') == 1600 and it.get('tSrc') == 'guide' and it.get('v') == 0 and it['tAt'].startswith('2026-11-28')
    v = pg.text_content('#view')
    out['row_shows'] = 'New price $1,600 from the rough guide, chosen Nov 28, 2026' in v and 'Bought 2019' in v and 'Bought 2019 for' not in v and '$1,600' in v

    # 3. paid only still works; neither price is refused; a name with no guide match still gets the search
    pg.fill(f'#n-{rid}', 'Grandma quilt'); pg.dispatch_event(f'#n-{rid}', 'input'); pg.wait_for_timeout(150)
    hint = pg.text_content(f'#ph-{rid}')
    out['no_match_search_only'] = 'Rough price' not in hint and 'Find today' in hint
    pg.click(f'form[data-additem="{rid}"] button[type=submit]'); pg.wait_for_timeout(300)
    out['needs_a_price'] = len(st()['properties'][0]['rooms'][0]['items']) == 1
    pg.fill(f'#v-{rid}', '300'); pg.fill(f'#y-{rid}', '2016'); pg.click(f'form[data-additem="{rid}"] button[type=submit]'); pg.wait_for_timeout(300)
    q = st()['properties'][0]['rooms'][0]['items'][1]
    out['paid_only'] = q.get('v') == 300 and 't' not in q

    # 4. typed price plus a pasted link: owner source, link kept; a bad link is dropped
    pg.fill(f'#n-{rid}', 'Samsung 65 inch TV'); pg.dispatch_event(f'#n-{rid}', 'input'); pg.wait_for_timeout(100)
    pg.click(f'#ph-{rid} [data-useprice] >> nth=0'); pg.fill(f'#t-{rid}', '899'); pg.dispatch_event(f'#t-{rid}', 'input')
    pg.fill(f'#tu-{rid}', 'https://www.example-store.com/tv/123'); pg.fill(f'#v-{rid}', '1100')
    pg.click(f'form[data-additem="{rid}"] button[type=submit]'); pg.wait_for_timeout(300)
    tv = st()['properties'][0]['rooms'][0]['items'][2]
    out['own_price_link'] = tv.get('t') == 899 and tv.get('tSrc') == 'owner' and tv.get('tu') == 'https://www.example-store.com/tv/123' and tv.get('v') == 1100
    out['link_shown'] = pg.get_attribute('#view a.src[href="https://www.example-store.com/tv/123"]', 'target') == '_blank'

    # 5. check the price of an item added earlier (the quilt): edit, save, then the packet lists it
    pg.click('[data-priceedit$=":1"]'); pg.wait_for_timeout(200)
    out['edit_opens'] = pg.is_visible('form[data-setprice$=":1"]') and 'Find today' in pg.text_content('form[data-setprice$=":1"]')
    pg.fill('form[data-setprice$=":1"] input[name=t]', '450'); pg.fill('form[data-setprice$=":1"] input[name=tu]', 'javascript:alert(1)')
    pg.click('form[data-setprice$=":1"] button[type=submit]'); pg.wait_for_timeout(300)
    q = st()['properties'][0]['rooms'][0]['items'][1]
    out['edit_saved'] = q.get('t') == 450 and q.get('tSrc') == 'owner' and 'tu' not in q and not pg.is_visible('form[data-setprice]')
    out['history'] = any('New price for Grandma quilt' in h['what'] for h in st()['properties'][0]['history'])

    # 6. claim packet: "Not known" for unknown paid price, * on checked prices, and where each price came from
    pg.evaluate("""()=>{ document.querySelector('nav.tabs button[data-tab=claim]').click(); }"""); pg.wait_for_timeout(200)
    pg.evaluate("()=>{ const s=document.querySelector('[data-act=startClaim]'); s&&s.click(); document.querySelectorAll('#view details').forEach(d=>d.open=true); }"); pg.wait_for_timeout(300)
    with pg.expect_download(timeout=90000) as dl: pg.click('[data-act=packet]')
    t = pg.evaluate(PDF_TEXT, base64.b64encode(open(dl.value.path(), 'rb').read()).decode())
    out['packet_sources'] = 'Where the price came from' in t and 'Rough price guide in StormFile' in t and 'example-store.com/tv/123' in t and 'Entered by the policyholder' in t
    out['packet_not_known'] = 'Not known' in t and '*' in t

    # 7. Spanish: the guide, buttons and fields read in Spanish, and Spanish item names match
    ctx2 = b.new_context(viewport={'width': 360, 'height': 780}, is_mobile=True, locale='es-US'); q2 = ctx2.new_page()
    q2.on('pageerror', lambda e: errs.append(str(e)))
    q2.goto(URL, wait_until='networkidle'); q2.wait_for_timeout(500)
    q2.click('[data-act=agreeOwn]'); q2.wait_for_timeout(300)
    q2.fill('#rnName', 'Casa'); q2.select_option('#rnState', 'MS'); q2.click('[data-act=saveName]'); q2.wait_for_timeout(300)
    q2.click('nav.tabs button[data-tab=inventory]'); q2.wait_for_timeout(300)
    q2.evaluate("()=>{ const b=document.querySelector('.room-head'); b && b.click(); }"); q2.wait_for_timeout(300)
    r2 = q2.get_attribute('[data-priceitem]', 'data-priceitem')
    q2.fill(f'#n-{r2}', 'Refrigerador'); q2.dispatch_event(f'#n-{r2}', 'input'); q2.wait_for_timeout(300)
    h2 = q2.text_content(f'#ph-{r2}'); f2 = q2.text_content(f'form[data-additem="{r2}"]')
    out['spanish'] = 'Precio aproximado de uno nuevo (refrigerador)' in h2 and 'Usar $' in h2 and 'Buscar el precio de hoy en Google' in h2 and 'Buscar con' in h2 and 'Precio nuevo hoy' in f2 and not re.search(r'Rough price|Find today|Price new today', h2 + f2)
    out['errors'] = errs
    b.close()
ok = all(v for k, v in out.items() if k != 'errors') and not out['errors']
print(json.dumps(out, indent=1)); print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
