from contextlib import contextmanager
from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit
from time import perf_counter
import os,json,sys,base64
root=Path(__file__).resolve().parent
evidence=Path('D:/2024_annual_dinner_lottery/artifacts/onigiri-p26-review')
evidence.mkdir(parents=True,exist_ok=True)
frozen='http://127.0.0.1:5287'
candidate='http://127.0.0.1:5285' if os.environ.get('P26_LAB')=='bench' else 'http://127.0.0.1:5286'
headless=r'C:\Program Files\Google\Chrome\Application\chrome.exe'
DENY="""(()=>{globalThis.mediaCalls=0;
const denied=()=>{mediaCalls++;return Promise.reject(new Error('Camera & microphone disabled in rehearsal'))};
for(const k of ['getUserMedia','getDisplayMedia']) if(navigator.mediaDevices) Object.defineProperty(navigator.mediaDevices,k,{value:denied});
if(navigator.mediaDevices) Object.defineProperty(navigator.mediaDevices,'enumerateDevices',{value:async()=>[]});
})()"""
@contextmanager
def browser(w=1060,h=1120,dpr=1):
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=headless,headless=True,args=['--mute-audio','--use-fake-device-for-media-stream','--enable-webgl','--enable-unsafe-swiftshader','--disable-background-networking','--no-first-run'])
  ctx=b.new_context(viewport={'width':w,'height':h},device_scale_factor=dpr,permissions=[],service_workers='block')
  ctx.add_init_script(DENY)
  ctx.route('**/*',lambda r:r.continue_() if urlsplit(r.request.url).hostname in ('127.0.0.1','localhost') or r.request.url.startswith(('blob:','data:')) else r.abort())
  try: yield ctx
  finally:ctx.close();b.close()
def page(ctx):
 pg=ctx.new_page()
 pg.issues=[]
 pg.on('pageerror', lambda exc:pg.issues.append(str(exc)[:300]))
 pg.on('console',lambda msg: print('error',msg.text[:200],flush=True) if msg.type=='error' else None)
 return pg
def snap(pg,path):
 path.parent.mkdir(exist_ok=True,parents=True)
 pg.screenshot(path=str(path),animations='allow')
 assert not pg.evaluate('mediaCalls'), 'unexpected device request'
def info(pg):
 return pg.evaluate("""()=>({status: Array.from(document.querySelectorAll('[data-volume]'),e=>({...e.dataset})),
 canvas: Array.from(document.querySelectorAll('canvas'), c=>[c.width,c.height,Math.round(c.getBoundingClientRect().width)]),calls:mediaCalls, text: document.body.innerText.slice(0,100)})""")
if __name__=='__main__':
 out=evidence/'baseline'
 out.mkdir(exist_ok=True)
 with browser(1540,980) as ctx:
  results={}
  for v in ('2d','3d'):
   pg=page(ctx)
   pg.goto(frozen+'/?mode=manual&char=onigiri_mc&renderer='+v+'&bg=dark')
   pg.wait_for_selector('canvas',timeout=18000);pg.wait_for_timeout(3200)
   for _ in range(3):
    mod=pg.locator('[role=dialog]:visible')
    if mod.count():mod.last.locator('button').first.click(timeout=2000);pg.wait_for_timeout(350)
   pg.wait_for_timeout(640)
   print(v,info(pg),pg.issues[:2],flush=True)
   snap(pg,out/('studio-'+v+'.png'));results[v]=dict(info(pg),issues=pg.issues)
   pg.close()
  (out/'startup.json').write_text(json.dumps(results,indent=2,ensure_ascii=False),'utf8')
