"""Offline fit against the *exported* skinned surface in local wrist space.
Requires numpy, scipy. Produces a new candidate only. No Blender state is touched.
"""
import os,json,sys,struct
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.optimize import least_squares
P=Path(__file__).resolve().parent.parent
raw=(P/'exports/onigiri-v25.glb').read_bytes()
buf=20+struct.unpack_from('<I',raw,12)[0]
doc=json.loads(raw[20:buf])
names={n['name']:n for n in doc['nodes'] if 'name' in n}
lib=json.loads((P/'exports/motion-v25.json').read_bytes())
def accessor(a):
 ac=doc['accessors'][a]
 v=doc['bufferViews'][ac['bufferView']]
 n={'VEC3':3,'VEC4':4,'SCALAR':1}[ac['type']]
 dt={5126:'f',5123:'H',5121:'B',5125:'I'}[ac['componentType']]
 return np.ndarray((ac['count'],n),dt,raw,offset=buf+8+ac.get('byteOffset',0)+v.get('byteOffset',0),strides=(v.get('byteStride',n*np.dtype(dt).itemsize),np.dtype(dt).itemsize))
def tran(n):return np.array(names[n].get('translation',[0]*3))*1000
def glove(side):
 g=names['Glove.'+side]
 joints=[doc['nodes'][i]['name'] for i in doc['skins'][g['skin']]['joints']]
 att=doc['meshes'][g['mesh']]['primitives'][0]['attributes']
 v=1000.*accessor(att['POSITION']).astype('d')
 for bone in ['Root','Body','Shoulder','UpperArm','Forearm','Hand']:
  v-=tran(bone+('_'+side if bone not in ('Root','Body') else ''))
 values=accessor(att['WEIGHTS_0'])
 ix=accessor(att['JOINTS_0'])
 def weight(name):return np.sum(values*(ix==joints.index(name+'_'+side)),axis=1)
 ids=['Index','Middle','Ring','Thumb']
 bones=[b+i for b in ids for i in ('1','2')]
 mats=np.stack([weight(b) for b in ['Hand']+bones],axis=1)
 rest=np.stack([tran(n+'_'+side) for n in bones])
 tags=(np.argmax(mats,axis=1)+1)//2
 return v,rest,mats,tags
def solve(name):
 side='R' if name in ('mic','chopsticks','prop_glowstick_R') else 'L'
 s=1 if side=='L' else -1
 v,j,w,tags=glove(side)
 p=lib['poses'][name];G=p['Grip_'+side];orig=R.from_quat(G[:4])
 dig=[b+i+'_'+side for b in ['Index','Middle','Ring','Thumb'] for i in ('1','2')]
 old=R.from_quat([p[n][:4] for n in dig])
 # offsets: grip xyz, local tilt, then base and distal flexion angles, thumb rotation
 size=43 if name in ('mic','prop_party_popper') else 42 if 'glowstick' in name else 29
 base=np.asarray(G[4:])*1000
 v0=v*w[:,0,None];ia=[np.flatnonzero(t) for t in w[:,1:].T]
 blocks=[w[idx,k+1,None] for k,idx in enumerate(ia)]
 rel=v.copy()
 msk=[tags==i for i in range(5)]
 loc=[(v[i]-j[k-k%2]-k%2*j[k])*b for k,(i,b) in enumerate(zip(ia,blocks))]
 def contact(x,debug=False,export=False):
  tr=base+x[:3];orient=orig*R.from_rotvec(x[3:6])
  delta=np.zeros((8,3));delta[:6,2]=x[6:12]*s
  delta[6:8]=x[12:18].reshape(2,3)
  r=R.from_rotvec(delta)*old
  if export:
   pack={n:q.tolist()+[0.,0.,0.] for n,q in zip(dig,r.as_quat())}
   pack['Grip_'+side]=orient.as_quat().tolist()+(tr*.001).tolist()
   return pack
  m=r.as_matrix();m[1::2]=m[::2]@m[1::2]
  q=j.copy();q[1::2]=q[::2]+(m[::2]@j[1::2,:,None])[:,:,0]
  sk=v0.copy()
  for k,index in enumerate(ia):
   sk[index]+=loc[k]@m[k].T+blocks[k]*q[k]
  oc=(sk-tr)@orient.as_matrix()
  a,y,b=oc.T
  if name=='prop_cheer_glowstick':
   d=np.minimum.reduce([np.hypot((a-h*(12+y*.238))*.973,b+h*23)-23.5 for h in (-1,1)])
  elif name=='chopsticks':
   d=np.minimum.reduce([np.hypot(a-h*(21.5+.052*y),b+h*(13-.046*y))-14.8 for h in (-1,1)])
  else:d=np.hypot(a,b)-size
  d=np.maximum(d,abs(y)-124)
  if name=='mic':
   panel=np.maximum.reduce([abs(a)-123,abs(b)-94,115-y])
   d=np.minimum(d,panel)
  if name=='prop_party_popper':
   d=np.minimum(d,np.maximum(np.hypot(a,b)-(44+.36*(y-81)),81-y))
  mm=np.array([d[sel].min() for sel in msk])
  if debug:return dict(minima_mm=mm.round(2).tolist(),inward5=int((d< -5).sum()),translation=tr.round(2).tolist())
  # A little glove compression at contact, no deep penetration or visible hovering.
  return np.r_[np.minimum(d+1.8,0)*.49,(mm+1.25)*1.74,np.maximum(mm-2.8,0)*.5,
               x[:3]*.135,x[3:6]*18,x[6:12]*4,x[12:]*5,
               np.diff(x[6:12].reshape(3,2),axis=0).ravel()*4]
 low=np.r_[[-39,-36,-25],[-.40,-.16,-.4],[-.23,-.22]*3,[-.89]*6]
 hi=np.r_[[39,36,25],[.40,.16,.4],[.76,.68]*3,[.89]*6]
 start=np.r_[[-s*13,12,0],np.zeros(3),[.26,.06]*3,[-s*.11,s*.28,.1,0.,.06,0.]]
 # Opposing thumb passes around the wrist side of the shaft. Starting on
 # the correct side avoids a local minimum inside the handle.
 def between(u,v):
  u=u/np.linalg.norm(u);v=v/np.linalg.norm(v)
  return R.from_quat(np.r_[np.cross(u,v),1+u@v])
 u=j[7]
 first=between(u,np.array([-s*.869,.493,.03]))
 second=between(u,first.inv().apply([-s*.582,-.81,.06]))
 start[12:15]=(first*old[6].inv()).as_rotvec()
 start[15:]=(second*old[7].inv()).as_rotvec()
 low[12:]=-2;hi[12:]=2
 start=np.clip(start,low,hi)
 print(name,'before',contact(np.zeros(len(start)),True),flush=True)
 result=least_squares(contact,start,bounds=(low,hi),max_nfev=48,ftol=2e-5)
 if name=='chopsticks':
  low[3:6]=[-.66,-.34,-.72];hi[3:6]=[.66,.34,.72]
  for angle in [.20,-.31,.35,.57,-.46]:
   x=start.copy();x[0:3]=[23,13,9];x[3]=angle;x[5]=-.559 if abs(angle)>.4 else -.255;x[8]=.536
   r=least_squares(contact,x,bounds=(low,hi),max_nfev=48,ftol=2e-5)
   if r.cost<result.cost:result=r
 print(name,result.nfev,'after',contact(result.x,True),'cost',round(result.cost,2),flush=True)
 return contact(result.x,export=True)
if __name__=='__main__':
 path=P/'reviews'/'grip-trial.json'
 path.write_text(json.dumps({n:solve(n) for n in sys.argv[1:] or ['mic','prop_matsuri_fan','prop_party_popper','prop_glowstick_L','prop_glowstick_R','prop_cheer_glowstick','chopsticks']},indent=1))
