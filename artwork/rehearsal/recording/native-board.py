"""Record 67 actual WebGL2 frames at one model pixel per physical pixel.
No image processing between the browser surface and the delivery."""
from pathlib import Path
from gallery import *
from snapshot import studio,sha,walk,baseline
from PIL import Image
import io,sys,base64
label,cut,source=sys.argv[1:4]
path=root/'candidate'/studio
locked=json.loads((baseline/(cut+'-'+studio+'.json')).read_bytes())
def verify():
 assert locked=={f:sha(path/f) for f in walk(path,path)}
verify()
dest=evidence/label
dest.mkdir(exist_ok=False)
catalog={}
w,h=2336,2512
with browser(w,h) as ctx:
 pg=lab(ctx)
 for kind in ['gallery','matrix']:
  story=json.loads((evidence/source/(kind+'.json')).read_bytes())
  for n,pic in enumerate(story):
   b=pg.evaluate(settle,pic['spec'])
   assert not b['flips'] and not b['bad'] and not pg.issues
   for field in ['L','R','action','pair','nameLead','flipped']:
    assert b['frame'].get(field)==pic['frame'].get(field),(n,field)
   label=(kind+f'-{n+1:02}')
   png=pg.evaluate('api.cv.toDataURL("image/png")')
   data=base64.b64decode(png.split(',')[1])
   output=dest/(label+'.png')
   with Image.open(io.BytesIO(data)) as result:
    assert result.size==(w,h) and result.mode=='RGBA'
    L,T,R,B=result.getchannel('A').point(lambda val: 255 if val>=28 else 0).getbbox()
    padding=min(L,T,w-R,h-B)
    assert padding>=2,(label,padding)
   output.write_bytes(data)
   catalog[label]=dict(file=output.name,sha256=sha(output),size=[w,h],padding=padding,
     spec=pic['spec'],reference=pic['path'],frame=b['frame'])
   print(label,padding,flush=True)
 assert pg.evaluate('mediaCalls')==0 and not pg.issues
assert len(catalog)==67
verify()
(dest/'catalog.json').write_text(json.dumps(catalog,indent=1,ensure_ascii=False),'utf8')
