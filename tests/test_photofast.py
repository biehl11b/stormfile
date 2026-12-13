"""A photo shows as soon as it's saved, even while the phone is still finding the location (or asking permission).
The location is added to that photo's record when it arrives; if it never comes, the photo is still saved."""
import json, sys
from playwright.sync_api import sync_playwright
from helpers import URL, fixtures

out = {}
with sync_playwright() as p:
    for case in ['slow', 'never']:
        b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(500)
        # the phone takes 4 seconds to find the location, or never answers (the app gives up after 9)
        pg.evaluate("""c => { navigator.geolocation.getCurrentPosition = ok => { if(c==='slow') setTimeout(()=>ok({coords:{latitude:30.3157, longitude:-89.2475, accuracy:12}}), 4000); }; }""", case)
        pg.click('[data-act=agreeOwn]'); pg.wait_for_timeout(300)
        pg.fill('#rnName', 'Photo house'); pg.select_option('#rnState', 'MS'); pg.click('[data-act=saveName]'); pg.wait_for_timeout(300)
        pg.click('nav.tabs button[data-tab=inventory]'); pg.click('.room-head >> nth=0'); pg.wait_for_timeout(300)
        pg.set_input_files('input[data-roomphoto][data-source=camera] >> nth=0', [fixtures()['big']]); pg.wait_for_timeout(1800)
        shown = pg.locator('#view .thumbs figure').count()
        rec = lambda: json.loads(pg.evaluate("()=>localStorage.getItem('stormfile_v4')"))['properties'][0]['rooms'][0]['photoData']
        out[case + '_shows_fast'] = shown == 1 and len(rec()) == 1
        pg.wait_for_timeout(4000 if case == 'slow' else 8500)
        r = rec()
        hist = pg.evaluate("()=>JSON.stringify(JSON.parse(localStorage.getItem('stormfile_v4')).properties[0].history||[])")
        if case == 'slow':
            out['slow_gets_location'] = len(r) == 1 and r[0].get('gps', {}).get('lat') == 30.3157 and 'no location' not in hist and 'Added 1 photo' in hist
        else:
            out['never_saved_without_location'] = len(r) == 1 and not r[0].get('gps') and 'no location' in hist
        out[case + '_errors'] = errs
        b.close()
print(json.dumps(out, indent=1))
ok = all(v for k, v in out.items() if not k.endswith('_errors')) and not any(out[k] for k in out if k.endswith('_errors'))
print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
