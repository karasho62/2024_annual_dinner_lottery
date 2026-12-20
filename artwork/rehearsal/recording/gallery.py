"""Fixed camera real GPU captures. All images are from the live browser tab."""
from pilot import *
from itertools import product
import subprocess
names=['挥手','放松','加油','点赞','手指比心','小爱心','麦克风','放松','加油','点赞','挥手','筷子',
 '捧大红心','空心爱心','发光爱心','饭团','金箔好运饭团','迷你金奖杯','补抽蓝汗滴','祭典应援扇','双支应援棒',
 '必胜加油头带','开饭热气饭碗','华御结招牌饭团','吃饱热抹茶杯','派对庆祝拉炮','酷炫派对墨镜','飘浮爱心与音符','右手红应援棒','左手金应援棒','吃饭端碗（配筷子）']
L=['arm_L'+s for s in ['','_idle','_cheer','_thumbsup','_finger_heart','_mini_heart']]
R=['arm_R'+s for s in ['','_idle','_cheer','_thumbsup','_wave','_chopsticks']]
B=['arm_both_'+s for s in ['heart','heart_hollow','heart_glow','onigiri']]
P=['prop_'+s for s in ['golden_onigiri','trophy','void_sweat','matsuri_fan','cheer_glowstick','headband_ganbatte','feast_rice_chopsticks','hana_onigiri_snack','full_tea_cup','party_popper','party_shades','floating_hearts_notes','glowstick_R','glowstick_L','feast_bowl_plain']]
def outfit(k):
 if k in B: return [k]
 if k in L:return [k,R[0]]
 if k in R:return [L[1],k]
 return [L[1],R[1] if k==P[12] else R[5] if k==P[14] else R[0],k]
def cases():
 return [dict(name=name,key=k,ids=outfit(k),idx=i) for i,(k,name) in enumerate(zip(L+R+B+P,names))]
def show(ip,steps=64):
 ids=ip['ids']
 return dict(ids=ids,p=dict(ParamBreath=.5,ParamMouthForm=.25,ParamMouthOpenY=.86,**ip.get('pose',{})),t=2400*ip['idx']+1000,steps=steps)
settle="""({t,steps,...spec})=>{
 let f,flips=0,bad=0;
 for(let i=0;i<=steps;i++){
   const shot=paint({...spec,t:t+i*20});f=shot.frame;
   flips+=f.flipped;bad+=shot.err;
 }
 return {frame:f,flips,bad};
}"""
def gallery(tag,mode='all',w=1280,h=1360):
 out=evidence/tag
 items=cases()
 if mode=='combos':items=[dict(name=l+' · '+r,idx=i,key=l+'-'+r,ids=[l,r]) for i,(l,r) in enumerate(product(L,R))]
 elif mode not in ('all','both'):items=[items[int(i)-1] for i in mode.split(',')]
 with browser(w,h) as ctx:
  pg=lab(ctx)
  for i,item in enumerate(items):
   spec=show(item)
   data=pg.evaluate(settle,spec)
   path=out/('combos' if mode=='combos' else 'dark')/(f"{item['idx']+1:02}-"+item['key']+'.png')
   snap(pg,path)
   if mode=='both':
    pg.evaluate("document.body.style.background='#faf8f3'")
    snap(pg,out/'light'/path.name)
    pg.evaluate("document.body.style.background='#182236'")
   if pg.issues or data['flips'] or data['bad']:print(item['key'],data['flips'],data['bad'],pg.issues,flush=True)
   item.update(data,spec=spec,path=path.name)
  out.mkdir(exist_ok=True,parents=True)
  (out/('matrix.json' if mode=='combos' else 'gallery.json')).write_text(json.dumps(items,indent=1,ensure_ascii=False),'utf8')
  print(tag,len(items),'flips',sum(i['flips'] for i in items),'bad',sum(i['bad'] for i in items),flush=True)
  assert not pg.issues and not sum(i['flips']+i['bad'] for i in items)
if __name__=='__main__':gallery(*sys.argv[1:3])
