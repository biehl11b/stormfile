"""A real-world declarations page photographed by hand (two columns: coverages on the left, agent and home details on
the right; deductible amounts printed half a line above their labels). The phone's reader gives each line's tilt, and
StormFile must straighten the page and match every amount to its own label at any tilt, never taking a number from the
details column (like square footage) or a street number. Names and numbers are made up."""
import json, os, sys, math, subprocess, shutil, threading, http.server, functools
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright
NATIVE = os.path.join(HERE, '..', 'native')
stub = os.path.join(NATIVE, 'node_modules/@capacitor/core/dist'); made = not os.path.exists(stub); os.makedirs(stub, exist_ok=True)
if made: open(os.path.join(stub, 'capacitor.js'), 'w').write('/* stub */')
subprocess.run(['node', 'scripts/prepare-www.mjs'], cwd=NATIVE, check=True, stdout=subprocess.DEVNULL)
if made: shutil.rmtree(os.path.join(NATIVE, 'node_modules'))
WWW = os.path.join(NATIVE, 'www'); shutil.copy(os.path.join(HERE, 'native-mock.js'), os.path.join(WWW, 'vendor/capacitor.js'))
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=WWW)); threading.Thread(target=srv.serve_forever, daemon=True).start()
# [text, left x, center y, width] in display px of the 1500x2000 photo, as seen on the page (already tilted as photographed)
P = [['Homeowners Declarations Page',925,37,410],['Policy Number: 4XKTM118Q2209356-00 Effective: 07/30/2026 - 07/30/2027 12:01 AM Local Standard Time',440,65,910],
 ['HO5',108,33,80],['SEABIRD',68,190,200],['INSURANCE',70,230,195],['Policy Number: 4XKTM118Q2209356-00',965,121,395],['Transaction: New Business',1105,149,255],
 ['Effective Date: 07/30/2026',1112,177,250],['Underwritten By:',1198,206,165],['We are pleased to provide you with a Homeowner\'s Insurance Policy through',70,262,770],
 ['Example Specialty Insurance Company',978,236,390],['Example Specialty Insurance Company.',70,288,425],['AM Best Rated A-',1203,265,165],['EXAMPLE',1095,303,270],
 ['INSURANCE PROGRAM MANAGEMENT',1096,334,250],['Named Insured(s):',70,330,215],['Pat Example & Sam Example',70,363,265],['For policy assistance, please contact:',1070,383,310],
 ['4410 Live Oak Lane',70,393,270],['Your Agent:',1266,411,115],['Pass Christian, MS 39571',70,422,262],['Jordan Agent',1227,440,155],
 ['Harbor Agency LLC',1090,468,295],['Coverage Information',165,508,275],['12020 Main St',1183,497,205],['Biloxi, MS 39532',1228,526,160],
 ['Coverage A - Dwelling',70,558,255],['$635,000',735,550,100],['License #: 10000001',1190,556,200],
 ['Coverage B - Other Structures',70,604,348],['$63,500',752,595,85],['228-555-0142 | agent@example.com',913,586,480],
 ['Coverage C - Personal Property',70,648,363],['$127,000',740,638,100],['Residence Premises / Insured Location',1017,624,378],
 ['Coverage D - Loss of Use',70,692,293],['$63,500',755,683,85],['4410 Live Oak Lane',1146,652,250],['Pass Christian, MS 39571',1135,682,262],
 ['Coverage E - Personal Liability',70,733,355],['$500,000',743,727,100],['County: Harrison',1235,711,165],['(per occurrence)',70,770,160],['Location Details',1247,745,155],
 ['Coverage F - Medical Payments to Others',70,801,483],['$5,000',773,791,75],['Construction Type: Wood Framing',1070,784,337],['(per person)',70,842,122],
 ['Sq Footage: 3369',1240,811,170],['Year Built: 2005',1255,841,157],['Roof Materials: Composition - Architectural',986,875,428],['Shingle',1345,901,70],['Roof Year: 2024',1262,932,157],
 ['Occupancy: Primary',1222,963,198],['Fire Alarm: Local Monitoring',1140,994,284],['Burglar Alarm: Local Monitoring',1105,1024,322],['Flood Zone: AE',1279,1055,150],
 ['Opening Protection: No Protection',1083,1085,348],['Deductibles',170,1091,157],['$5,000',780,1145,77],['All Other Perils',72,1168,183],['5% ($31,750)',712,1187,147],['Windstorm or Hail',72,1208,226],
 ['Premiums and Other Charges',184,1294,387],['$3,556.00',767,1337,112],['Base Premium:',72,1367,188],['$350.00',790,1378,90],['Policy Fee:',72,1410,130],['$195.00',790,1420,90],
 ['Inspection Fee:',72,1452,187],['$10.25',808,1461,75],['Stamping Fee:',72,1492,175],['$164.04',796,1503,90],['Surplus Lines State Tax',72,1530,280],['$123.03',797,1545,90],['MWUA Fee',72,1580,137],
 ['Total',222,1667,68],['$4,398.32',770,1638,124],['25% Minimum earned premium applies. Fees are fully earned and non-refundable.',75,1725,665],['example.com',670,1822,222],['Page 1 of 6',91,1858,125],['OUA DEC (2022-11)',1288,1800,200]]
W, H, LH = 1500., 2000., 26.
def lines(extra_deg, slope):
    a = math.radians(extra_deg); out = []
    base = -8/585  # tilt already in the photo (px dy per px dx)
    for t, x, cy, w in P:
        cx = x + w/2; nx = (cx-750)*math.cos(a) - (cy-1000)*math.sin(a) + 750; ny = (cx-750)*math.sin(a) + (cy-1000)*math.cos(a) + 1000
        tilt = base + math.tan(a); hh = LH + abs(w*tilt)  # an upright box around a tilted line is taller
        d = {'text': t, 'x': (nx-w/2)/W, 'y': (ny-hh/2)/H, 'w': w/W, 'h': hh/H}
        if slope: d['s'] = tilt * W / H  # rise over run in page units (0-1 both ways)
        out.append(d)
    return out
want = {'number': '4XKTM118Q2209356-00', 'form': 'HO-5', 'renewal': '2027-07-30', 'carrier': 'Example Specialty Insurance Company',
        'street': {'street': '4410 Live Oak Lane', 'zip': '39571'}, 'limA': 635000, 'limB': 63500, 'limC': 127000, 'limD': 63500, 'limE': 500000,
        'limF': 5000, 'wind': {'windType': 'pct', 'windAmt': 5}, 'allPerils': 5000}
bad = []
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); pg.goto(f'http://127.0.0.1:{srv.server_address[1]}/'); pg.wait_for_function('window.SF_DEC')
    for deg in [0, 1.5, 3, 4, -2, -4]:
        r = pg.evaluate("L => { const f = {}; SF_DEC.parseDec(SF_DEC.decRows(L), 'home', 'Pass Christian').forEach(x=>{ f[x.k] = x.alt ? 'TWO VALUES' : x.val; }); return f; }", lines(deg, True))
        for k, v in want.items():
            if r.get(k) != v: bad.append(f'tilt {deg}: {k} = {r.get(k)!r}, expected {v!r}')
    # the whole path a photo takes in the app (file, phone reader, page rows): the tilt must come through too
    pg.evaluate("L => { window.__ocr = () => ({text:'', lines: L}); }", lines(3, True))
    r = pg.evaluate("""async () => { const f = new File([new Uint8Array([255,216,255,217])], 'p.jpg', {type:'image/jpeg'});
      const L = await SF_DEC.decReadFiles([f], ()=>{}); const o = {}; SF_DEC.parseDec(SF_DEC.decRows(L), 'home', '').forEach(x=>{ o[x.k] = x.alt ? 'TWO VALUES' : x.val; }); return o; }""")
    for k in ['limA', 'limB', 'limC', 'limD', 'limE', 'limF', 'allPerils', 'wind']:
        if r.get(k) != want[k]: bad.append(f'photo path, tilt 3: {k} = {r.get(k)!r}')
    # a straight page from an older app version (no tilt sent) still reads
    r = pg.evaluate("L => { const f = {}; SF_DEC.parseDec(SF_DEC.decRows(L), 'home', '').forEach(x=>{ f[x.k] = x.val; }); return f; }", lines(0.47, False))
    for k in ['limA', 'limB', 'limC', 'limD', 'limE', 'allPerils']:
        if r.get(k) != want[k]: bad.append(f'no tilt sent: {k} = {r.get(k)!r}')
    b.close()
srv.shutdown()
print(json.dumps({'problems': bad}, indent=1))
if bad: sys.exit(1)
print('PASS')
