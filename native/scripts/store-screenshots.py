"""Makes the App Store and Google Play screenshots from the store version of StormFile with its sample data:
a headline on the StormFile blue, and the real app screen in a phone frame below it.
iPhone: 1290x2796 (6.7-inch) and 1206x2622 (6.3-inch, the size App Store Connect asks for in 2026). Android: 1080x1920. Run from the repo: python3 native/scripts/store-screenshots.py
Copyright (c) 2026 Coastline Code LLC."""
import os, sys, shutil, subprocess, threading, http.server, functools, base64
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
NATIVE = os.path.join(ROOT, 'native')
OUT = os.path.join(NATIVE, 'store', 'screenshots')
SHOTS = [  # file, tab, headline (white), headline (gold), what to do before the picture
    ('1-home', 'home', 'See your coverage gaps', 'before the storm does', None),
    ('2-policy', 'policy', 'What your policies', 'likely cover, in plain words', None),
    ('3-rooms', 'inventory', 'Every room, item and', 'receipt, dated and saved', None),
    ('4-storm', 'storm', 'Storm and fire seasons', 'for your state', None),
    ('5-claim', 'claim', 'Track the claim, adjuster', 'and every call', None),
    ('6-help', 'resources', 'Help in your state,', 'one tap away', None),
]
SIZES = {'ios': dict(W=1290, H=2796, cssW=390, dsf=2.4, top=530, head=96, frame=965),
         'ios63': dict(W=1206, H=2622, cssW=390, dsf=2.3, top=496, head=90, frame=902),
         'android': dict(W=1080, H=1920, cssW=360, dsf=2.2, top=420, head=72, frame=812)}

DIRS = {'ios': 'iphone', 'ios63': 'iphone-6.3', 'android': 'android'}

# the store version of the app, with a stand-in for the phone's features
stub = os.path.join(NATIVE, 'node_modules/@capacitor/core/dist'); made = not os.path.exists(stub); os.makedirs(stub, exist_ok=True)
if made: open(os.path.join(stub, 'capacitor.js'), 'w').write('/* stub */')
subprocess.run(['node', 'scripts/prepare-www.mjs'], cwd=NATIVE, check=True, stdout=subprocess.DEVNULL)
if made: shutil.rmtree(os.path.join(NATIVE, 'node_modules'))
WWW = os.path.join(NATIVE, 'www'); shutil.copy(os.path.join(ROOT, 'tests', 'native-mock.js'), os.path.join(WWW, 'vendor/capacitor.js'))
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=WWW)); threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_address[1]}/'

COMPOSE = """<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{font-family:"Barlow Condensed";font-weight:700;src:url(vendor/fonts/barlow-condensed-latin-700-normal.woff2) format("woff2")}
html,body{margin:0;width:%(W)dpx;height:%(H)dpx;overflow:hidden}
body{background:linear-gradient(180deg,#255089 0%%,#183a6b 45%%,#0c1a3a 100%%);font-family:"Barlow Condensed",sans-serif}
h1{margin:0;position:absolute;left:0;right:0;top:%(htop)dpx;text-align:center;font-size:%(head)dpx;line-height:1.05;font-weight:700;color:#fff;padding:0 60px}
h1 span{display:block;color:#f0b33c}
.phone{position:absolute;left:%(fx)dpx;top:%(top)dpx;width:%(frame)dpx;bottom:-40px;background:#0b1320;border-radius:72px 72px 0 0;padding:10px 10px 0;box-shadow:0 30px 80px rgba(0,0,0,.45)}
.phone img{display:block;width:100%%;border-radius:62px 62px 0 0}
</style></head><body><h1>%(a)s<span>%(b)s</span></h1><div class="phone"><img src="%(img)s"></div></body></html>"""

with sync_playwright() as p:
    b = p.chromium.launch()
    for plat, z in SIZES.items():
        inner = z['frame'] - 20; dsf = inner / z['cssW']; cssH = int((z['H'] - z['top'] - 10) / dsf) + 2
        ctx = b.new_context(viewport={'width': z['cssW'], 'height': cssH}, device_scale_factor=dsf, is_mobile=True, has_touch=True, locale='en-US')
        ctx.add_init_script(f"window.__plat='{'ios' if plat.startswith('ios') else plat}'")
        pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(BASE, wait_until='networkidle'); pg.wait_for_timeout(600)
        pg.click('[data-act=agree]'); pg.wait_for_timeout(500)
        pg.evaluate("()=>{ const b=document.querySelector('[data-act=hideWelcome]'); if(b) b.click(); }"); pg.wait_for_timeout(200)
        os.makedirs(os.path.join(OUT, DIRS[plat]), exist_ok=True)
        for name, tab, a, bline, prep in SHOTS:
            pg.evaluate("t=>{ const n=document.querySelector('nav.tabs button[data-tab='+t+']'); if(n) n.click(); else { const x=document.createElement('button'); x.dataset.go=t; document.getElementById('view').appendChild(x); x.click(); } window.scrollTo(0,0); }", tab)
            pg.wait_for_timeout(700)
            pg.evaluate("()=>{ document.querySelectorAll('.toast').forEach(t=>t.remove()); }")
            png = pg.screenshot()
            img = 'data:image/png;base64,' + base64.b64encode(png).decode()
            html = COMPOSE % dict(W=z['W'], H=z['H'], top=z['top'], head=z['head'], frame=z['frame'], fx=(z['W'] - z['frame']) // 2, htop=int(z['top'] * 0.26), a=a, b=bline, img=img)
            open(os.path.join(WWW, '_compose.html'), 'w').write(html)
            c2 = b.new_context(viewport={'width': z['W'], 'height': z['H']}, device_scale_factor=1); q = c2.new_page()
            q.goto(BASE + '_compose.html', wait_until='networkidle'); q.wait_for_timeout(300)
            dest = os.path.join(OUT, DIRS[plat], name + '.png')
            q.screenshot(path=dest); c2.close(); print('saved', os.path.relpath(dest, ROOT))
        if errs: print('page errors:', errs)
        ctx.close()
    b.close()
os.remove(os.path.join(WWW, '_compose.html'))
srv.shutdown()
