"""Live renderer cue recorder and dry run. Deliberate trigger/exit states."""
from gallery import *
import math
def ease(x):
 q=max(0,min(1,x));return q*q*(3-2*q)
def seek(t,points):
 for a,b in zip(points,points[1:]):
  if t<=b[0]:return a[1]+(b[1]-a[1])*ease((t-a[0])/(b[0]-a[0]))
 return points[-1][1]
def cue(name,t,fp):
 ids=[L[0],R[0]]
 if name in ['down','abort','rest','bare','twice']:ids=[L[1],R[1]]
 if name=='freeR':ids=[P[1],L[1],R[1]]
 if name=='blocked':ids=[P[1],R[0]]
 if name=='band':ids=[P[5],L[0],R[0]]
 if name=='joined':ids=[B[1]]
 if name=='swap' and t>=940:ids=[P[8],R[0]]
 if name=='both' and t>=940:ids=[B[1]]
 if name=='abort' and t>=940:ids=[L[1],R[0]]
 if name=='cheers':ids=[P[12],P[13],P[11]]
 if name=='bare':ids=[L[3],R[4]]
 if name=='dance-pair':ids=[B[2]]
 if name=='dance-cup':ids=[P[8],R[0]]
 if name=='double':ids=[P[1],R[5]]
 if name=='hatRight':ids=[P[1],R[4]]
 if name=='cheerLeft':ids=[L[2],R[1]]
 if name=='cancelhat':ids=[P[5],R[0]] if t>=940 else ids
 grooving=name.startswith('dance') or name=='cheers'
 p={'ParamBreath':.5,'ParamMouthOpenY':.78,'ParamMouthForm':.5}
 if grooving and t>=0 and t<2250:
  q=t/2250;z=math.sin(4*math.pi*q);phase=math.sin(math.pi*q)
  p.update(PaintGroovePhase=q,ParamBodyAngleZ=9*z,ParamArmL=.65*z,ParamArmR=-.60*z,ParamBodyY=-.43*math.cos(q*4*math.pi)*phase,ParamLegL=max(0,z),ParamLegR=max(0,-z),ParamHatLift=.32*phase,ParamHatTilt=.21*z)
 if not grooving and t>=0 and t<1950 and not(name=='abort' and t>=940):
  tuck=seek(t,[(0,0),(380,1),(1050,.84),(1650,0)])
  p.update(PaintHatPhase=t/1950,ParamHatLift=.82*tuck,ParamHatOffsetX=.55*tuck,ParamHatTilt=.85*tuck,ParamBodyY=-.25*tuck,ParamAngleY=-6*tuck)
 return dict(ids=ids,p=p,t=t+3300)
start="""async ({color})=>{
 const {PaintedScene}=await import('/src/engine/painted/scene.ts');
 api.engine.painted.active.scene=new PaintedScene();
 const surface=document.createElement('canvas');surface.width=api.cv.width;surface.height=api.cv.height;
 const ctx=surface.getContext('2d');
 window.record=(spec,im)=>{
   const shot=paint(spec);let jpg;
   if(im){
    ctx.fillStyle=color;ctx.fillRect(0,0,surface.width,surface.height);ctx.drawImage(api.cv,0,0);
    jpg=surface.toDataURL('image/jpeg',.967).split(',')[1];
   }
   return {jpg,frame:shot.frame,err:shot.err};
 };
}"""
def film(pg,folder,name,shots,fps=30,color='#17263b',encode=True,skip=1):
 dest=folder/name;dest.mkdir(exist_ok=True,parents=True)
 tmp=root/'shots'/folder.name/name;tmp.mkdir(exist_ok=True,parents=True)
 pg.evaluate(start,dict(color=color))
 paintlist=[];f=0;flips=[];pin=[]
 for i,spec in enumerate(shots):
  row=pg.evaluate('([spec,im])=>record(spec,im)',[spec,i%skip==0])
  img=row.pop('jpg',None)
  if img:(tmp/f'{f:04}.jpg').write_bytes(base64.b64decode(img));f+=1
  if row.get('err') or not row.get('frame') or pg.issues:raise ValueError(row.get('err'),pg.issues)
  frame=row['frame'];action=frame.get('action',{})
  if frame['flipped']:flips.append([i,frame['firstFlip'],frame['flipped']])
  if action.get('lift',0)>0:
   pin.append(math.dist(action['point'],action['pin']))
  paintlist.append(dict(frame=frame,**spec))
 print(name,len(flips),'bad frames',flips[:4],'max pin',max(pin or [0]),flush=True)
 (dest/'frames.json').write_text(json.dumps(paintlist,separators=(',',':')),'utf8')
 if encode:
  subprocess.run(['ffmpeg','-loglevel','error','-y','-framerate',str(fps/skip),'-i',str(tmp/'%04d.jpg'),'-frames:v',str(f),'-pix_fmt','yuv420p','-c:v','libx264','-preset','veryfast','-crf','14','-movflags','faststart',str(dest/'take.mp4')],check=True)
 return dict(count=len(shots),flips=flips,pins=len(pin),error=max(pin or [0]))
def record(label,actions,fps=30,w=856,h=920):
 out=evidence/label;out.mkdir(parents=True,exist_ok=True)
 results={}
 with browser(w,h) as ctx:
  pg=lab(ctx)
  for name in actions:
   shots=[cue(name,t*1000/fps,fps) for t in range(-round(.3*fps),round(2.7*fps))]
   results[name]=film(pg,out,name,shots,fps)
  assert pg.evaluate('mediaCalls')==0
 (out/'summary.json').write_text(json.dumps(results,indent=1),'utf8')
if __name__=='__main__':record(sys.argv[1],sys.argv[2:] or ['host','freeR','down','blocked','abort','swap','dance','cheers'])
