"""Full-bleed high resolution studio reference, actual WebGL colors and alpha, fixed scale."""
from gallery import *
from PIL import Image
from pathlib import Path
from importlib import import_module
from hashlib import sha256
def shoot():
 suite=import_module("record-h")
 suite.seal()
 folder=evidence/'front-h'
 folder.mkdir(exist_ok=False)
 w,h=2336,2512
 listall=[('front',[B[1]]),('rest',[L[1],R[1]]),('wave',[L[0],R[0]])]+[(f"{i+1:02}-"+v['key'],v['ids']) for i,v in enumerate(cases()) if i not in [0,13]]
 results={}
 with browser(w,h) as ctx:
  pg=lab(ctx,bg='#fff')
  for i,(name,ids) in enumerate(listall):
   stamp=i*3600
   spec=dict(p=dict(ParamBreath=.5,ParamMouthOpenY=.86 if name!='rest' else 0,ParamMouthForm=.25),ids=ids,t=stamp, opt=dict(zoom=1))
   status=pg.evaluate(settle,{**spec,'steps':79})
   assert not status['flips'] and not status['bad']
   spec['t']+=1600
   frame=draw(pg,spec,folder/(name+'.png'),True)
   assert frame and not frame['flipped'] and not pg.issues
   if i<3:
    snap(pg,folder/(name+'-white.png'))
    assert frame['L']['pose']==dict(rest='idle',front='hollow',wave='wave')[name]
   pic=folder/(name+'.png')
   with Image.open(pic) as art:
    assert art.size==(w,h)
    bb=art.getchannel('A').point(lambda a: 0 if a<30 else 255).getbbox()
   border=min(bb[0],bb[1],w-bb[2],h-bb[3])
   print(name,bb,border,flush=True)
   results[name]=dict(file=pic.name,sha256=sha256(pic.read_bytes()).hexdigest(),size=[w,h],bounds=bb,padding=border,spec=spec,frame=frame)
  assert pg.evaluate('mediaCalls')==0
 assert len(results)==32
 (folder/'catalog.json').write_text(json.dumps(results,indent=1,ensure_ascii=False),'utf8')
 suite.seal()
if __name__=='__main__':shoot()
