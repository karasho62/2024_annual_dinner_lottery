"""Recheck shot changes on isolated WebGL2 instances. No browser media inputs."""
import qa
import sys
qa.candidate='http://127.0.0.1:'+sys.argv[1]
from montage import *
from hero import reel
from time import perf_counter
def record(label):
 fps=30
 out=evidence/label
 out.mkdir(exist_ok=True)
 guard='old' not in label
 with browser(856,920) as ctx:
  pg=lab(ctx)
  for name,nextIds in [('trophy',outfit(P[1])),('bowl',outfit(P[14])),('cheer',outfit(P[13])),('join',B[1:2]),('press',B[0:1])]:
   order=[]
   for i in range(104):
    t=i*1000/fps-250
    row=cue('host',t,fps)
    if t>=950:
     row['p']={'ParamBreath':.5,'ParamMouthOpenY':.78,'ParamMouthForm':.5}
     row['ids']=nextIds
    order.append(row)
   assert not film(pg,out,name,order)['flips']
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
if __name__=='__main__':
 if sys.argv[2]=='hero':reel(sys.argv[3],'greeting',1190,1288,30)
 elif sys.argv[2]=='gallery':gallery(sys.argv[3],'all')
 else:record(sys.argv[2])
