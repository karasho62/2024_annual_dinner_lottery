"""Browser checks using only file URLs under the delivery and no permission grants."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import json,sys,time,traceback
here=Path(__file__).resolve().parent
dest=Path('D:/2024_annual_dinner_lottery/artifacts/饭团司仪-2.6-精绘候选')
goal=(dest/sys.argv[1]).resolve()
assert goal.is_relative_to(dest)
url=goal.as_uri()
out=here/('qa-'+sys.argv[2])
out.mkdir(exist_ok=False)
errors=[]
counter={}
def create(context):
 pg=context.new_page()
 pg.on('pageerror',lambda e:errors.append('JS '+str(e)))
 pg.on('console',lambda m:errors.append('Console '+m.text) if m.type=='error' else None)
 pg.on('requestfailed',lambda r:errors.append(str([r.url,r.failure])) if not 'ABORTED' in (r.failure or '') else None)
 pg.goto(url,wait_until='load')
 return pg
def pic(pg,k):
 pg.wait_for_timeout(120)
 pg.screenshot(path=out/(k+'.png'),full_page=True)
def hit(s):pg.locator(s).first.click(timeout=2000)
def ready(s):
 pg.wait_for_function("s=>{let a=document.querySelector(s);return a.complete && a.naturalWidth>0}",arg=s,timeout=3000)
def count(k):counter[k]=counter.get(k,0)+1
def skip(n):
 pg.evaluate("i=>{const v=document.getElementById('film');v.currentTime=i}",n)
def media(tag):
 pg.wait_for_function("s=>document.querySelector(s).readyState>=2",arg=tag,timeout=6000)
def activate(i):
 hit('#nav a:nth-child('+str(i)+')')
 pg.wait_for_function("i=>document.querySelectorAll('main>section')[i-1].hidden===false",arg=i,timeout=3200)
def fits():
 return pg.evaluate("()=>[document.documentElement.scrollWidth,innerWidth,Array.from(document.querySelectorAll('main>section:not([hidden]) button,header a')).filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>e.textContent).slice(0,4)]")
def screen(width,height,label,full=False):
 global pg
 pg.set_viewport_size({'width':width,'height':height})
 for i,k in enumerate(['cover','ref','gown','scenes','proof'],1):
  activate(i)
  if i==2:ready('#leftPic');ready('#rightPic')
  if i==3:ready('#full');ready('#scopePic')
  if i==4:media('#excerpt')
  a,b,spill=fits()
  if a>b:errors.append([label,k,'overflow',a,b])
  if spill:errors.append([label,k,'button',spill])
  count('panels')
  if full or i==1:pic(pg,label+'-'+k)
def exercise():
 activate(1)
 for i in range(1,8):
  hit('#films button:nth-child('+str(i)+')');media('#film')
  pg.select_option('#pace',value='.5')
  for k in [2,3,4,5]:
   hit('#chapters button:nth-child('+str(k)+')')
   pg.wait_for_function("()=>!document.querySelector('#film').seeking",timeout=4000)
   count('seek')
  hit('#prev');hit('#next');hit('#toggle')
  pg.wait_for_function("()=>!document.querySelector('#film').paused",timeout=4000)
  hit('#toggle');count('films')
 pg.locator('.media .seekbar button').first.click()
 assert pg.evaluate("document.getElementById('film').muted")
 pg.locator('.media .seekbar input').fill('6500')
 assert abs(pg.evaluate("document.getElementById('film').currentTime")-6.5)<.05
 count('volume-and-scrub')
 activate(2)
 for i in (1,2):
  hit('#viewTabs button:nth-child('+str(i)+')');ready('#leftPic')
  for k in range(1,6):hit('#regions button:nth-child('+str(k)+')');ready('#detailA');count('loupe')
 for k in range(1,4):
  hit('#historyChoices button:nth-child('+str(k)+')')
  pg.wait_for_function("()=>Array.from(document.querySelectorAll('#history img')).every(i=>i.naturalWidth>0)",timeout=3500)
  count('history')
 for s in ['original','current','flip']:hit('#'+s)
 assert pg.locator('#split').input_value()=='100'
 activate(3)
 for k,n in [(1,16),(2,15),(3,36)]:
  hit('#catalogTabs button:nth-child('+str(k)+')')
  for t in range(1,(3 if k<3 else 2)):
   if k<3:hit('#theme button:nth-child('+str(t)+')')
   assert pg.locator('.rack button').count()==n
   for i in range(n):
    pg.locator('.rack button').nth(i).click();ready('#full');ready('#scopePic');count('portraits')
    assert pg.evaluate("""()=>{const i=document.querySelector('#scopePic');return i.naturalWidth===2336 && i.naturalHeight===2512 && i.src===document.getElementById('nativeLink').href}""")
    count('native')
    ps=pg.evaluate("""()=>[...document.querySelectorAll('#locations button')].map(b=>{
     b.click();const e=document.getElementById('cursor').getBoundingClientRect(),q=document.getElementById('plate').getBoundingClientRect();
     return e.width>5 && e.height>5 && e.x>=q.x-1 && e.y>=q.y-1 && e.right<=q.right+1 && e.bottom<=q.bottom+1})""")
    assert len(ps)==10 and all(ps),(k,i,t,ps)
    if t==1:
     if (k,i)==(2,1):hit('#locations button:nth-child(4)');pic(pg,'award')
     hit('#seeClip')
     pg.wait_for_function("()=>location.hash==='#motion'");media('#excerpt')
     route={1:f'index-h/gesture-{i+1}',2:f'propsH/switch{i}',3:f'index-h/duo-{i+1}'}[k]
     assert pg.locator('#trajectory').get_attribute('href')==route+'/frames.json'
     if (k,i)==(2,1):assert '奖杯' in pg.locator('#sceneTitle').inner_text()
     count('direct')
     activate(3)
 activate(4)
 for i in range(1,1+pg.locator('#groups button').count()):
  hit('#groups button:nth-child('+str(i)+')')
  for j in range(pg.locator('#scenes button').count()):
   pg.locator('#scenes button').nth(j).click()
   media('#excerpt')
   hit('#after');count('clips')
   v=pg.locator('#trajectory').get_attribute('href')
   assert (dest/v).exists()
  hit('#playScene');pg.wait_for_timeout(130);hit('#playScene')
 activate(5)
 for a in pg.locator('#proof a').all():
  anchor=a.get_attribute('href').split('#')[0]
  if anchor.startswith(('http','file:')):continue
  assert (dest/anchor).is_file(),anchor
  count('proof')
 assert pg.evaluate('window.mediaRequests')==0
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True,args=['--mute-audio','--disable-background-networking','--no-first-run'])
 c=b.new_context(viewport={'width':1366,'height':768},permissions=[],service_workers='block')
 c.add_init_script("""window.mediaRequests=0; for(const k of ['getUserMedia','getDisplayMedia','enumerateDevices']){
 if(navigator.mediaDevices)Object.defineProperty(navigator.mediaDevices,k,{value(){window.mediaRequests++;throw Error('media forbidden')}})}""")
 c.route('**/*',lambda r:r.continue_() if r.request.url.startswith((dest.as_uri()+'/', 'data:','blob:')) else r.abort())
 try:
  pg=create(c)
  screen(1366,768,'pc',True)
  screen(390,844,'phone',True)
  for w,h in [(320,660),(768,1024),(1024,768),(1920,1080)]:screen(w,h,str(w))
  if 'visual' not in sys.argv:exercise()
 except Exception as e:
  errors.append(traceback.format_exc()[-860:])
 finally:
  (out/'result.json').write_text(json.dumps(dict(file=str(goal),counts=counter,problems=errors),ensure_ascii=False,indent=1),'utf8')
  c.close();b.close()
print(counter,'problems',len(errors),errors[:4],errors[-1:] if len(errors)>4 else [])
if errors:raise SystemExit(2)
