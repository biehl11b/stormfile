"""Makes sample declarations-page photos for the virtual iPhone check (made-up company, names and numbers):
straight.jpg  - a flat, straight page
tilted.jpg    - the same page leaning about 2.5 degrees, like a photo taken by hand
camera.jpg    - an iPhone camera photo: 4032x3024 pixels stored sideways with the 'turn it' flag (EXIF 6), like the
                Camera app saves a portrait photo
The layout is two columns (coverages left, agent and home details right), with the deductible amounts printed half a
line above their labels, like a real surplus-lines declarations page. Copyright (c) 2026 Coastline Code LLC."""
import os, sys
from PIL import Image, ImageDraw, ImageFont

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
def font(size):
    for f in ['/System/Library/Fonts/Supplemental/Arial.ttf', '/System/Library/Fonts/Helvetica.ttc', '/Library/Fonts/Arial.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']:
        if os.path.exists(f): return ImageFont.truetype(f, size)
    return ImageFont.load_default()
W, H = 1700, 2200
pg = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(pg); f, fb = font(30), font(36)
def t(x, y, s, big=False): d.text((x, y), s, fill=(20, 20, 20), font=fb if big else f)
t(1000, 40, 'Homeowners Declarations Page', True)
t(480, 95, 'Policy Number: 4XKTM118Q2209356-00 Effective: 07/30/2026 - 07/30/2027 12:01 AM')
t(80, 200, 'SEABIRD INSURANCE', True)
t(1080, 200, 'Underwritten By:'); t(1080, 240, 'Example Specialty Insurance Company')
t(80, 330, 'Named Insured(s):'); t(80, 370, 'Pat Example & Sam Example'); t(80, 410, '4410 Live Oak Lane'); t(80, 450, 'Pass Christian, MS 39571')
t(1080, 330, 'Your Agent: Jordan Agent'); t(1080, 370, 'Harbor Agency LLC'); t(1080, 410, '12020 Main St'); t(1080, 450, 'Biloxi, MS 39532')
t(120, 560, 'Coverage Information', True)
rows = [('Coverage A - Dwelling', '$635,000', 'License #: 10000001'), ('Coverage B - Other Structures', '$63,500', '228-555-0142 | agent@example.com'),
        ('Coverage C - Personal Property', '$127,000', 'Residence Premises / Insured Location'), ('Coverage D - Loss of Use', '$63,500', '4410 Live Oak Lane'),
        ('Coverage E - Personal Liability', '$500,000', 'Pass Christian, MS 39571'), ('Coverage F - Medical Payments to Others', '$5,000', 'Sq Footage: 3369')]
for i, (a, b, c) in enumerate(rows):
    y = 630 + i * 62; t(80, y, a); t(820, y, b); t(1080, y, c)
t(120, 1080, 'Deductibles', True)
t(820, 1140, '$5,000'); t(80, 1162, 'All Other Perils')
t(820, 1200, '5% ($31,750)'); t(80, 1222, 'Windstorm or Hail')
t(120, 1330, 'Premiums and Other Charges', True)
for i, (a, b) in enumerate([('Base Premium:', '$3,556.00'), ('Policy Fee:', '$350.00'), ('Inspection Fee:', '$195.00')]):
    y = 1400 + i * 60; t(820, y - 22, b); t(80, y, a)
t(80, 2100, 'Page 1 of 6')
pg.save(os.path.join(out, 'straight.jpg'), quality=90)
# leaning about 2.5 degrees, a little smaller on a gray table, like a quick photo
bg = Image.new('RGB', (W + 200, H + 200), (120, 120, 120)); bg.paste(pg, (100, 100))
bg.rotate(2.5, resample=Image.BICUBIC, expand=False, fillcolor=(120, 120, 120)).save(os.path.join(out, 'tilted.jpg'), quality=90)
# iPhone camera: portrait photo stored as 4032x3024 landscape pixels with orientation 6 (turn 90 degrees right to view)
cam = bg.rotate(-1.5, resample=Image.BICUBIC, fillcolor=(120, 120, 120)).resize((3024, 4032), Image.BICUBIC).rotate(90, expand=True)
ex = Image.Exif(); ex[274] = 6
cam.save(os.path.join(out, 'camera.jpg'), quality=92, exif=ex.tobytes())
for n in ['straight.jpg', 'tilted.jpg', 'camera.jpg']:
    im = Image.open(os.path.join(out, n)); print(n, im.size, 'orientation', im.getexif().get(274), os.path.getsize(os.path.join(out, n)), 'bytes')
