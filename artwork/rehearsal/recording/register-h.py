"""Frame alignment check. Save raw browser output and compare in unoccluded windows, no resampling."""
from pilot import *
from PIL import Image
import numpy as np
import shutil,hashlib
src=root/'candidate/2024_annual_dinner_lottery/artwork/painted'
b=evidence.parent.parent/'blender/onigiri_v25'
out=evidence/'aligned-h'
out.mkdir(exist_ok=True)
for f,name in [(b/'references/00-original.jpeg','00.jpeg'),(b/'renders/27-hero/arm_both_heart_hollow.png','r27.png'),(src/'layers/repair.png','repair.png'),(src/'profile.json','profile.json'),(src/'painted.lock.json','painted.lock.json')]:
 shutil.copy2(f,out/name)
 assert f.read_bytes()==(out/name).read_bytes()
outcomes={}
w,h=Image.open(out/'00.jpeg').size
print(w,h,Image.open(out/'r27.png').size)
assert (w,h)==(1728,2364)
with browser(w,h) as ctx:
 pg=lab(ctx,bg='#fff')
 for idx,(name,ids) in enumerate([('front',['arm_both_heart_hollow']),('rest',['arm_L_idle','arm_R_idle']),('wave',['arm_L','arm_R'])]):
  spec=dict(p=dict(ParamBreath=.5,ParamMouthOpenY=.86 if name!='rest' else 0,ParamMouthForm=.25),opt=dict(zoom=2336/w),ids=ids,t=idx*3000)
  from gallery import settle
  status=pg.evaluate(settle,{**spec,'steps':79})
  assert not status['flips'] and not status['bad']
  spec['t']+=1600
  frame=draw(pg,spec,out/(name+'.png'),True)
  snap(pg,out/(name+'-white.png'))
  assert Image.open(out/(name+'.png')).size==(w,h)
  outcomes[name]={'frame':frame,'spec':spec}
  assert frame and not frame['flipped'] and not pg.issues
  print(name,frame['L']['pose'],frame['R']['pose'])
  assert frame['L']['pose']==dict(rest='idle',front='hollow',wave='wave')[name]
base=np.asarray(Image.open(out/'00.jpeg').convert('RGB'),dtype=int)
ref=np.asarray(Image.open(out/'front-white.png').convert('RGB'),dtype=int)
outcomes['areas']={}
for label,(x1,y1,x2,y2) in {
 'rice':[650,494,1055,577],'pupil':[602,723,731,853],'smile':[768,858,965,969],'bow':[709,1122,1000,1246],
 'lapel':[500,1140,639,1270],'hat':[782,279,1140,371],'shoe':[523,2142,703,2243],
 'openingTop':[766,1404,943,1433],'openingLow':[786,1490,936,1516],
 'opening':[730,1410,976,1510],'left_sleeve':[137,1310,335,1530],'right_sleeve':[1368,1302,1564,1530],
 'sheen':[473,1385,705,1540],'glove':[946,1302,1140,1560],'nori':[724,1022,1016,1097]
}.items():
 d=np.abs(base[y1:y2,x1:x2]-ref[y1:y2,x1:x2])
 outcomes['areas'][label]=dict(window=[x1,y1,x2,y2],mae=float(round(d.mean(),3)),P95=float(np.percentile(d,95)),P99=float(np.percentile(d,99)))
 print(label,outcomes['areas'][label])
(out/'alignment.json').write_text(json.dumps(outcomes,indent=2),'utf8')
