"""Compare actor art with the locked on-stage camera. New image data only from matching local plates."""
import sys,qa,re
from urllib.parse import urlsplit
port=sys.argv[1];label=sys.argv[2];art=sys.argv[3];groups=sys.argv[4:] or ['portrait','swap','hat']
qa.candidate='http://127.0.0.1:'+port
from montage import *
assert port in ['5290','5289','5288','5286']
assert re.fullmatch(r'[-A-Za-z0-9_]+',label)
book=(root/'workbooks'/art) if art!='-' else root/{'5290':'lining','5289':'fitting','5288':'dress','5286':'candidate'}[port]/'langcore-live2d-studio/public/characters/onigiri_mc/painted'
rev=json.loads((book/'manifest.json').read_bytes())['revision']
def prepare(ctx):
 if art!='-':
  assert re.fullmatch(r'p[0-9a-z]+',art)
  def serve(r):
   name=urlsplit(r.request.url).path.split('/')[-1]
   assert name in ['manifest.json','plate-0.png','plate-1.png']
   r.fulfill(path=book/name)
  ctx.route(qa.candidate+'/characters/onigiri_mc/painted/*',serve)
 pg=lab(ctx)
 assert rev==pg.stats['frame']['revision']
 return pg
def snapgrip():
 with browser(1640,1764) as ctx:
  pg=prepare(ctx)
  cases0=cases()
  for i,index in enumerate([16,17,22,23,24,30,4,5,13,11,0,2]):
   item=cases0[index]
   s=show(item)
   state=pg.evaluate(settle,{**s,'t':t(i),'steps':70})
   assert not state['flips'] and not state['bad']
   snap(pg,out/(str(index)+'.png'))
  assert not pg.issues and not pg.evaluate('mediaCalls')
def t(j):return j*2850
def swap():
 with browser(856,920) as ctx:
  pg=prepare(ctx)
  trials=[('trophy',outfit(P[1])),('bowl',outfit(P[14])),('fan',outfit(P[3])),('tea',outfit(P[8])),('join',B[1:2]),('press',B[0:1])]
  for name,nextIds in trials:
   order=[]
   for i in range(104):
    when=i*1000/30-250
    row=cue('host',when,30)
    if when>=950:
     row['p']={'ParamBreath':.5,'ParamMouthOpenY':.78,'ParamMouthForm':.5}
     row['ids']=nextIds
    order.append(row)
   assert not film(pg,out,name,order)['flips']
  assert not pg.issues and not pg.evaluate('mediaCalls')
def namecues():
 fps=30
 guard=True
 with browser(856,920) as ctx:
  pg=prepare(ctx)
  for name,prop in [('names',outfit(P[14])),('carry',outfit(P[1])),('two',B[0:1])]:
   order=[]
   for i in range(168):
    t=i*1000/fps
    # Actual logical readout starts at 700 and again 420 ms after the first
    # audio. Keep the gloved hands in motion while clearing visible props.
    first=700<=t<1920;gap=1920<=t<2340;second=2340<=t<3420;tail=3420<=t<3850
    ids=(prop if t<700 else [L[0],R[0]] if first or second else outfit(P[14]) if gap else outfit(P[1]))
    p=dict(ParamBreath=.5,ParamMouthForm=.25,ParamMouthOpenY=.46+.39*math.sin(t*.026) if first or second else .15)
    if guard and (first or gap or second or tail):p.update(PaintReading=1)
    order.append(dict(ids=ids,p=p,t=1000+t))
   assert not film(pg,out,name,order)['flips']
  assert not pg.issues and not pg.evaluate("mediaCalls")
def change():
 fps=30
 with browser(856,920) as ctx:
  pg=prepare(ctx)
  for name in ['host','abort','cancelhat','cheers','blocked','dance-cup']:
   shots=[cue(name,t*1000/fps,fps) for t in range(-9,81)]
   assert not film(pg,out,name,shots)['flips']
  for name,prop in [('lead-bowl',outfit(P[14])),('lead-cup',outfit(P[1])),('lead-heart',B[0:1]),('lead-fan',outfit(P[3])),('lead-left',L[4:5])]:
   order=[]
   for i in range(105):
    t=i*1000/fps
    lead=700<=t<1070; on=1070<=t<2470
    ids=prop
    p=dict(ParamBreath=.5,ParamMouthForm=.25,ParamMouthOpenY=.38+.29*math.sin(t*.026) if on else .15)
    if lead:p.update(PaintPreparing=1)
    if on:p.update(PaintReading=1)
    order.append(dict(ids=ids,p=p,t=1000+t))
   assert not film(pg,out,name,order)['flips']
  assert not pg.issues and not pg.evaluate('mediaCalls')
def quick():
 fps=60
 with browser(1072,1152) as ctx:
  pg=prepare(ctx)
  for name,prop in [('cup',P[1]),('cup-tea',P[8]),('gold',P[0]),('meal',P[14]),('ruby',B[0])]:
   order=[]
   for i in range(85):
    t=i*1000/fps
    order.append(dict(ids=outfit(prop) if 350<=t<1090 else [L[0],R[0]],p=dict(ParamBreath=.5,ParamMouthForm=.25,ParamMouthOpenY=.51),t=1000+t))
   assert not film(pg,out,name,order,fps)['flips']
  assert not pg.issues and not pg.evaluate('mediaCalls')
def items():
 fps=60
 with browser(1072,1152) as ctx:
  pg=prepare(ctx)
  for name,prop in [('cup',P[1]),('cup-tea',P[8]),('gold',P[0]),('meal',P[14]),('onigiri',P[7])]:
   order=[]
   for i in range(160):
    t=i*1000/fps
    order.append(dict(ids=outfit(prop) if 350<=t<1530 else [L[0],R[0]],p=dict(ParamBreath=.5,ParamMouthForm=.25,ParamMouthOpenY=.51),t=1000+t))
   assert not film(pg,out,name,order,fps)['flips']
  assert not pg.issues and not pg.evaluate('mediaCalls')
def hat():
 with browser(1168,1256) as ctx:
  pg=prepare(ctx)
  for name,shots in json.loads((root/'hatcase.json').read_bytes()).items():
   assert not film(pg,out,'top-'+name,shots,60,color='#f5f2ed')['flips']
  assert not pg.issues and not pg.evaluate('mediaCalls')
def corners():
 fps=60
 with browser(1072,1152) as ctx:
  pg=prepare(ctx)
  for name,prop in [('ruby',B[0]),('ring',B[1]),('triangle',B[3])]:
   order=[]
   for i in range(123):
    t=i*1000/fps
    order.append(dict(ids=outfit(prop) if 350<=t<1090 else [L[0],R[0]],p=dict(ParamBreath=.5,ParamMouthForm=.25,ParamMouthOpenY=.51),t=1000+t))
   assert not film(pg,out,name,order,fps)['flips']
def closehands():
 with browser(970,1040) as ctx:
  pg=prepare(ctx)
  for category in ['both','release']:
   for name,index in [('ruby',0),('heart',1),('rice',3)]:
    order=[]
    for i in range(99):
     t=i*1000/30
     use=480<=t<1680
     pose=[B[index]] if use else [L[1],R[1]] if category=='both' else [L[0],R[0]]
     order.append(dict(ids=pose,p=dict(ParamBreath=.5,ParamMouthForm=.25,ParamMouthOpenY=.51,ArmLC=1,ArmRC=1,ArmLWX=-.2,ArmRWX=.2,ArmLWY=.73,ArmRWY=.73),t=1000+t))
    assert not film(pg,out,category+'-'+name,order,30)['flips']
def red():
 save=a=list(sys.argv)
 with browser(856,920) as ctx:
  pg=prepare(ctx)
  for name,script in [('join',B[1:2]),('press',B[0:1]),('crown-rice',B[3:4])]:
   rows=[]
   for i in range(70):
    when=i*1000/30-250
    row=cue('host',when,30)
    if when>=950:
     row['p']={'ParamBreath':.5,'ParamMouthOpenY':.78,'ParamMouthForm':.5}
     row['ids']=script
    rows.append(row)
   assert not film(pg,out,name,rows)['flips']
  order=[]
  for i in range(105):
   t=i*1000/30
   lead=700<=t<1070; on=1070<=t<2470
   p=dict(ParamBreath=.5,ParamMouthForm=.25,ParamMouthOpenY=.38+.29*math.sin(t*.026) if on else .15)
   if lead:p.update(PaintPreparing=1)
   if on:p.update(PaintReading=1)
   order.append(dict(ids=B[:1],p=p,t=1000+t))
  assert not film(pg,out,'lead-heart',order)['flips']
def mic():
 fps=int(sys.argv[-1][3:])
 with browser(1072,1152) as ctx:
  pg=prepare(ctx)
  for name,prop in [('praise',[R[3],P[1]]),('busy',[R[4],P[14]]),('fist',[R[2],P[8]]),('raised',[R[4],P[1]]),('both',[B[0]]),('stick',[L[1],P[12]]),('soup',[R[5],P[14]])]:
   order=[]
   for i in range(int(fps*1.6)):
    t=1000*i/fps
    p=dict(ParamBreath=.5,ParamMouthForm=.25,ParamMouthOpenY=.18)
    if 400<=t<770:p['PaintPreparing']=1
    if t>=770:p.update(PaintReading=1,ParamMouthOpenY=.58)
    order.append(dict(ids=prop,p=p,t=t+1200))
   assert not film(pg,out,name,order,fps)['flips']
  assert not pg.issues and not pg.evaluate('mediaCalls')
def exchange():
 with browser(1072,1152) as ctx:
  pg=prepare(ctx)
  for name,init,mid,end in [
     ('stick-trade',[L[0],R[0]],[P[12],P[1]],[L[0],R[0]]),
     ('left-turn',[L[0],R[0]],[P[12],P[1]],[B[2]]),
     ('scrub',[P[12],P[1]],[L[1],R[0]],[P[12],P[1]]),
     ('glow-speak',[B[2]],[B[2]],[B[0]])]:
   order=[]
   for i in range(180):
    t=1000*i/60
    ids=init if t<320 else mid if t<(651 if name=='scrub' else 1600) else end
    p=dict(ParamBreath=.5,ParamMouthForm=.25,ParamMouthOpenY=.2)
    if name=='glow-speak':
     if 320<=t<690:p['PaintPreparing']=1
     if 690<=t<1660:p.update(PaintReading=1,ParamMouthOpenY=.36+.34*math.sin(t*.035))
    order.append(dict(ids=ids,p=p,t=1200+t))
   assert not film(pg,out,name,order,60)['flips']
  assert not pg.issues and not pg.evaluate('mediaCalls')
def coverage():
 with browser(856,920) as ctx:
  pg=prepare(ctx)
  for name in ['host','freeR','abort']:
   shots=[cue(name,t*1000/30,30) for t in range(-9,81)]
   assert not film(pg,out,name,shots)['flips']
  for j in ['case75']:
   data=json.loads((root/'lining'/(j+'.json.frames')).read_bytes())
   assert not film(pg,out,j,data,5)['flips']
out=evidence/label;out.mkdir(exist_ok=False)
for group in groups:{'exchange':exchange,'coverage':coverage,'mic60':mic,'mic30':mic,'red':red,'corners':corners,'closehands':closehands,'portrait':snapgrip,'swap':swap,'hat':hat,'names':namecues,'change':change,'items':items,'quick':quick}[group]()
(out/'meta.json').write_text(json.dumps(dict(edition=label,rev=rev,port=port,groups=groups,book=str(book)),indent=1),'utf8')
