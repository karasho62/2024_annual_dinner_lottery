"""Review local photographs in a file-only browser, no server and no devices."""
from pathlib import Path
import argparse,sys,json,html
from playwright.sync_api import sync_playwright
V=Path(__file__).resolve().parents[1];A=V.parents[1]/'artifacts/onigiri-v25-review';D=V/'reviews/contact';D.mkdir(exist_ok=True)
t=argparse.ArgumentParser()
t.add_argument('name')
t.add_argument('paths',nargs='+')
t.add_argument('--columns',type=int,default=4)
t.add_argument('--width',type=int,default=302)
t.add_argument('--height',type=int,default=240)
t.add_argument('--crop',default='')
t.add_argument('--movie',type=int,default=0)
args=t.parse_args()
paths=[]
for s in args.paths:
 f=Path(s)
 paths+=([f] if f.is_file() else sorted(f.parent.glob(f.name)))
if not paths:raise Exception('No images')
h,w,n=args.height,args.width,args.columns
source=D/(args.name+'.html')
docs=['<!doctype html><meta charset=utf-8><style>body{display:grid;grid-template-columns:repeat('+str(n)+',1fr);margin:0;background:#28443f;font:13px/22px Arial;color:white}figure{margin:0;display:block}div{height:'+str(h)+'px;width:'+str(w)+'px;overflow:hidden;position:relative;background:#eceff3}img,canvas{width:100%;height:100%;display:block;object-fit:contain}figcaption{padding:0 8px;white-space:nowrap}</style>']
count=0
for p in paths:
 for j in range(max(1,args.movie)):
  count+=1
  cap=html.escape(p.stem)
  if args.movie:content='<canvas width="%s" height="%s"></canvas>'%(w,h)
  else:
   style=''
   if args.crop:
    scale,x,y=map(float,args.crop.split(','))
    style='width:'+str(scale*100)+'%;height:auto;position:absolute;left:'+str(100*(.5-scale*x))+'%;top:'+str(100*(.5-scale*w/h*y*4/3))+'%'
   content='<img src="'+p.resolve().as_uri()+'" style="'+style+'">'
  docs.append('<figure><div>'+content+'</div><figcaption>'+cap+'</figcaption></figure>')
if args.movie:docs.append('<video muted preload="auto" style="display:none" src="'+paths[0].resolve().as_uri()+'"></video>')
source.write_text(''.join(docs),'utf8')
with sync_playwright() as x:
 b=x.chromium.launch(channel='msedge',headless=True,args=['--disable-gpu','--disable-background-networking','--no-first-run','--mute-audio'])
 ctx=b.new_context(offline=True,permissions=[],viewport={'width':n*w,'height':(h+22)*((count+n-1)//n)})
 page=ctx.new_page();page.goto(source.as_uri())
 if args.movie:
  page.wait_for_function('document.querySelector("video").readyState>=2')
  print(page.evaluate("""async()=>{const v=document.querySelector('video');let arr=document.querySelectorAll('canvas');for(let j=0;j<arr.length;j++){
  const c=arr[j],s=(j+0.5)*v.duration/arr.length;
  await new Promise((resolve)=>{v.onseeked=resolve;v.currentTime=s});
  let k=Math.min(c.width/v.videoWidth,c.height/v.videoHeight),w=k*v.videoWidth,h=k*v.videoHeight;
  c.getContext('2d').drawImage(v,(c.width-w)/2,(c.height-h)/2,w,h);c.closest('figure').querySelector('figcaption').textContent=s.toFixed(2)+' s'
  }return [v.videoWidth,v.videoHeight,v.duration]}"""))
 else:assert page.evaluate('[...document.images].every(i=>i.complete && i.naturalWidth>0)')
 page.screenshot(path=str(source.with_suffix('.png')),full_page=True)
 print(source,count);b.close()
