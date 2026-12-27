from playwright.sync_api import sync_playwright
from pathlib import Path
from PIL import Image, ImageDraw
from io import BytesIO
import random,re
import argparse, subprocess
parser=argparse.ArgumentParser(description="Forest Glass UI smoke test (offline fixtures; no real user data)")
parser.add_argument("--leaflet-dir", required=True, type=Path, help="Local Leaflet 1.9.4 dist directory")
parser.add_argument("--baseline-ref", default="main", help="Git ref containing the pre-redesign index.html")
parser.add_argument("--baseline-file", type=Path, help="Alternative baseline HTML")
parser.add_argument("--app-file", type=Path, default=Path(__file__).resolve().parents[2]/"index.html")
parser.add_argument("--chromium", type=Path, help="Optional custom Chromium executable")
parser.add_argument("--screenshots", type=Path, help="Optional directory for clearly synthetic test captures")
args=parser.parse_args()
root=args.app_file.resolve().parent
leaflet=args.leaflet_dir
assert "Leaflet 1.9.4" in (leaflet/"leaflet.js").read_text()[:250], "Use the same Leaflet version as the app"
if args.screenshots: args.screenshots.mkdir(parents=True,exist_ok=True)
def capture(page,name):
 if args.screenshots: page.screenshot(path=str(args.screenshots/name))
rng=random.Random(44)
im=Image.new('RGB',(256,256),'#82966b');d=ImageDraw.Draw(im)
for _ in range(90):
 x,y=rng.randrange(256),rng.randrange(256);w,h=rng.randrange(8,80),rng.randrange(10,65)
 d.rectangle((x,y,x+w,y+h),fill=rng.choice(['#53714f','#607f55','#a4a675','#7c8b62','#314e35','#9a9e70']))
d.line([(0,90),(120,125),(256,70)],fill='#b7b69a',width=4)
out=BytesIO();im.save(out,format='PNG');tile=out.getvalue()
baseline=args.baseline_file.read_text() if args.baseline_file else subprocess.check_output(['git','-C',str(root),'show',args.baseline_ref+':index.html']).decode('utf-8');candidate=args.app_file.read_text()
scripts=lambda text: re.findall(r'<script[^>]*>(.*?)</script>',text,re.S)
assert scripts(candidate)[:2]==scripts(baseline)
ids=lambda text: set(re.findall(r'\bid="([^"]+)"',text))
assert ids(baseline)<=ids(candidate)
assert re.findall(r'https?://[^\s"\']+',candidate)==re.findall(r'https?://[^\s"\']+',baseline)
assert not re.search(r'\b(fetch|XMLHttpRequest|sendBeacon|WebSocket|localStorage|sessionStorage|indexedDB|geolocation)\b',re.sub(r'/\*.*?\*/','',scripts(candidate)[-1],flags=re.S))
print('STATIC: existing JS byte-identical; original IDs and URLs unchanged')
with sync_playwright() as pw:
 browser=pw.chromium.launch(**({'executable_path':str(args.chromium)} if args.chromium else {}),args=['--no-sandbox'])
 for width,height in [(390,844),(320,667),(1280,900)]:
  context=browser.new_context(viewport={'width':width,'height':height},service_workers='block',permissions=[],locale='fr-FR')
  def route(r):
   u=r.request.url
   if 'leaflet@1.9.4/dist/' in u:
    p=leaflet/u.split('/dist/',1)[1]
    if p.exists():r.fulfill(path=p);return
   if 'localhost:8765/' in u:
    if u=='http://localhost:8765/':r.fulfill(body=candidate,content_type='text/html');return
    if '/assets/champignons/' in u:r.fulfill(body=tile,content_type='image/png');return
    r.fulfill(status=404,body='');return
   if '/wmts' in u or 'tile.openstreetmap' in u or 'cartocdn' in u:
    r.fulfill(body=tile,content_type='image/png');return
   r.abort()
  context.route('**/*',route)
  page=context.new_page()
  errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
  page.goto('http://localhost:8765/',wait_until='domcontentloaded')
  page.wait_for_timeout(450)
  assert page.locator('#appNav button').count()==7
  assert page.locator('#appNav').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
  assert page.locator('#map .leaflet-container,.leaflet-pane').count()>0,errors
  assert page.locator('#panel').evaluate('(e)=>e.classList.contains("collapsed")')==(width<=600)
  assert page.locator('#gpsFab').bounding_box()['height']>=44
  for b in page.locator('#appNav button').all():
   box=b.bounding_box();assert box['width']>=44 and box['height']>=44,(width,b.inner_text(),box)
  capture(page,f'map-{width}.png')
  if width<=600:page.locator('#togglePanel').click()
  assert page.locator('#mcTerrain').is_visible()
  page.locator('#mcTerrain').click()
  assert page.locator('#mcTerrain').get_attribute('aria-pressed')=='true'
  assert page.locator('#appNav').evaluate('(e)=>getComputedStyle(e).backdropFilter')=='none'
  page.locator('#mcTerrain').click()
  assert page.locator('#mcTerrain').get_attribute('aria-pressed')=='false'
  capture(page,f'panel-{width}.png')
  if width<=600:page.locator('#togglePanel').click()
  for name in ['coins','champignons','identifier','mycologues','aidez','plus']:
   b=page.locator(f'#appNav button[data-page="{name}"]');b.click()
   assert page.locator('#appView').is_visible(), (width,name,errors)
   assert b.get_attribute('aria-current')=='page', (name,b.get_attribute('aria-current'))
   assert page.locator('#appView h2').first.is_visible(),(name,errors)
   if name=='coins':
    assert page.locator('#coinCoordinates').is_visible()
    capture(page,f'coins-{width}.png')
    # A fictitious coordinate in this isolated test only; no external requests are permitted.
    page.locator('#coinCoordinates').fill('47.100000, -1.100000')
    page.locator('#coinManual').click()
    assert page.locator('#observationModal').is_visible(),errors
    capture(page,f'observation-{width}.png')
    page.locator('#cancelObservation').click()
    assert not page.locator('#observationModal').is_visible()
    assert page.evaluate("JSON.parse(localStorage.getItem('mycomap-observations-v1')||'[]').length")==0
    page.locator('#coinManual').click()
    page.locator('#observationNote').fill('TEST-FICTIF')
    page.locator('#observationForm button[type=submit]').click()
    assert not page.locator('#observationModal').is_visible()
    saved=page.evaluate("JSON.parse(localStorage.getItem('mycomap-observations-v1'))")
    assert len(saved)==1 and saved[0]['lat']==47.1 and saved[0]['lng']==-1.1 and saved[0]['note']=='TEST-FICTIF'
    assert 'TEST-FICTIF' in page.locator('#appView').inner_text()
    page.reload(wait_until='domcontentloaded')
    page.locator('#appNav button[data-page=coins]').click()
    assert 'TEST-FICTIF' in page.locator('#appView').inner_text()
   if name=='champignons':
    page.locator('#catalogSearch').fill('Cèpe de Bordeaux')
    assert page.locator('#speciesToggle').count()==1,errors
    capture(page,f'catalog-{width}.png')
   if name=='identifier':
    assert 'Ne consomme jamais' in page.locator('#appView').inner_text()
    capture(page,f'identifier-{width}.png')
  page.locator('#appNav button[data-page="carte"]').click()
  assert not page.locator('#appView').is_visible()
  assert page.locator('#appNav button.active').get_attribute('data-page')=='carte'
  assert not errors,errors
  print(f'PASS {width}x{height}: map, 7 tabs, private coordinate form/cancel/save/reload, catalog search, warning, terrain mode, current-page state; no JS exceptions')
  context.close()
 browser.close()
