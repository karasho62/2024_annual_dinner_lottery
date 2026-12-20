"""Offline report regression. Edge uses a temporary profile and no LAN."""
from pathlib import Path
import json,sys,hashlib
from urllib.parse import urlparse,unquote
from urllib.request import url2pathname
from playwright.sync_api import sync_playwright
V=Path(__file__).resolve().parents[1];A=V.parents[1]/'artifacts/onigiri-v25-review';D=V/'reviews/contact'
debug='--draft' in sys.argv
info={'issues':[],'pages':{},'media':{}}
with sync_playwright() as x:
 b=x.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking','--mute-audio','--disable-gpu','--no-first-run'])
 ctx=b.new_context(offline=True,permissions=[],viewport={'width':1380,'height':890})
 page=ctx.new_page()
 page.on('pageerror',lambda e:info['issues'].append(str(e)))
 for file in ['index.html','studio/index.html','studio/runtime.html','stage/index.html','../onigiri-v25-reference/index.html']:
  url=(A/file).resolve()
  if not url.exists():info['issues'].append('missing '+file);continue
  page.goto(url.as_uri(),wait_until='load',timeout=90000)
  page.add_style_tag(content='*{scroll-behavior:auto!important}')
  links=set(page.evaluate("""()=>[...document.querySelectorAll('a[href],img[src],video[src],script[src]')].map(el=>el.href||el.src)"""))
  if file=='index.html':
   page.screenshot(path=str(D/'report.png'))
   page.locator('#match').scroll_into_view_if_needed()
   page.select_option('#rev','3');page.click('#diff');page.click('#diff');page.select_option('#rev','0')
   page.locator('#match').evaluate("s=>s.scrollIntoView()")
   page.screenshot(path=str(D/'overlay.png'))
   assert page.locator('#hands img').count()==16 and page.locator('#props img').count()==15
   assert page.locator('#acts button').count()==18
   for q in ['#acts button','#scale button']:
    for btn in page.locator(q).all():
     btn.evaluate('b=>b.click()')
     links.update(page.locator('#keys img').evaluate_all('list=>list.map(el=>el.src)'))
   page.locator('#hands img').first.evaluate('i=>i.click()')
   assert page.locator('dialog').is_visible()
   page.keyboard.press('Escape')
   page.locator('#scale button').first.evaluate("b=>b.click()")
   page.evaluate("()=>{for(let i of document.images)i.loading='eager'}")
   page.wait_for_function('[...document.images].every(i=>i.complete)',timeout=60000)
   for img in page.evaluate('[...document.images].filter(i=>!i.naturalWidth).map(i=>i.src)'):info['issues'].append('image '+img)
   page.set_viewport_size({'width':390,'height':844});page.evaluate('window.scrollTo(0,0)')
   page.screenshot(path=str(D/'phone.png'))
   if page.evaluate('document.body.scrollWidth>innerWidth'):info['issues'].append('narrow screen overflow')
   page.set_viewport_size({'width':1380,'height':890})
   if not debug:
    for v in page.locator('video').all():
     key=v.get_attribute('src')
     v.evaluate('v=>v.load()')
     v.evaluate("""v=>new Promise((res,rej)=>{if(v.readyState>=1)return res();v.onerror=()=>rej('load failed');v.onloadedmetadata=res;setTimeout(()=>rej('media timeout'),16000)})""")
     info['media'][key]=v.evaluate('v=>[v.videoWidth,v.videoHeight,v.duration]')
     assert info['media'][key][2]>4
  local=0
  for link in links:
   if not link.startswith('file:'):continue
   path=Path(url2pathname(urlparse(link).path))
   local+=1
   if not path.exists():info['issues'].append('missing '+str(path))
  info['pages'][file]=local
 b.close()
for p in ['exports/onigiri-v25.glb','exports/motion-v25.json','Onigiri_MC_v2.5_R27.blend']:
 h=hashlib.sha256((V/p).read_bytes()).hexdigest()
 assert h==json.loads((A/'inventory.json').read_text('utf8'))['deliverables'][p]
print(json.dumps(info,ensure_ascii=False,indent=2),flush=True)
(A/'evidence'/('html-draft.json' if debug else 'html-render.json')).write_text(json.dumps(info,ensure_ascii=False,indent=2),'utf8')
if not debug:assert not info['issues']
