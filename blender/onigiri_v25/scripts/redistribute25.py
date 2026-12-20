"""Optimize a sparse articulated glove skin against the native gesture library.
The solution remains ordinary editable Blender weights. Rest vertices are fixed.
Run with the base GLB and fitted motion. No network or camera is used.
"""
from flex25 import Map
import gripfit25 as g
from gripfit25 import np,R,P,json
from scipy.optimize import minimize
import sys
def samples(sk):
 seen=set()
 for n,p in g.lib['poses'].items():
  if not sk.dig[0] in p:continue
  r=sk.extract(p)
  key=r.as_matrix().round(3).tobytes()
  if key in seen:continue
  seen.add(key)
  if not n.startswith(('arm_','prop_')) and sk.evaluate(r)[1].min()>.14:continue
  yield n,r
def solve(side):
 sk=Map(side)
 ws=sk.w.copy()
 # Define groups between which the painter may transfer weight. Limit
 # each vertex to its own finger, respecting the shared knuckle webs.
 base=ws.copy();vec=np.zeros_like(base);start=np.zeros(len(ws))
 for i,(w,v) in enumerate(zip(ws,sk.v)):
  if w[0]>.9999 and v[1]>-101:continue
  finger=w[1:].reshape(4,2).sum(axis=1)
  if finger.sum()<1e-6:
   k=np.argmin(abs(v[2]-np.array([75,0,-75])))
   finger[k]=1
  k=np.argmax(finger)
  a=k*2+1;b=a+1
  along=sk.j[2*k+1]
  f=along@(v-sk.j[2*k])/np.linalg.norm(along)
  if f>=np.linalg.norm(along)+63:continue
  # At least two longitudinal rings remain fully controlled by each tip.
  if w[a]>.999 and (v[0]*sk.sign)>18:continue
  if w[b]>0 or (w[0]<1.e-6 and f>np.linalg.norm(along)*.54):
   vec[i,b]=1;vec[i,a]=-1;start[i]=w[b]
  else:
   vec[i,0]=-1;vec[i,1::2]=finger/finger.sum();start[i]=1-w[0]
  base[i]=w-start[i]*vec[i]
 inds=np.flatnonzero(np.abs(vec).max(1)>.0001)
 faces=sk.faces
 selected=np.flatnonzero(np.abs(vec)[faces].max((1,2))>0)
 tri=faces[selected].astype(int)
 ar=sk.areas[selected];rn=sk.n0[selected]
 # Precompute affine displacement and reference normals for all poses.
 data=list(samples(sk))
 print(side,len(data),[n for n,r in data if sk.evaluate(r)[1].min()<0],flush=True)
 m,t=map(np.stack,zip(*(sk.fk(r) for _,r in data)))
 def packed(w):
  A=(w@m.reshape(len(m),9,9)).reshape(len(m),-1,3,3)
  pts=(A@sk.v[None,:,:,None])[:,:,:,0]+w@t
  return pts,A
 p0,a0=packed(base);delta,da=packed(vec)
 i0,i1,i2=tri.T
 u0=p0[:,i1]-p0[:,i0];v0=p0[:,i2]-p0[:,i0]
 ref0=((a0[:,i0]+a0[:,i1]+a0[:,i2])@rn[None,:,:,None])[:,:,:,0]/3
 dn=[(da[:,idx]@rn[None,:,:,None])[:,:,:,0]/3 for idx in [i0,i1,i2]]
 df=[delta[:,idx] for idx in [i0,i1,i2]]
 def dot(a,b):return np.einsum('ijk,ijk->ij',a,b)
 # Optimization over a locally active set. Keep every gesture on hand
 # for discovering constraint violations that migrate to adjacent faces.
 def gen(active,reg):
  key,ix=np.where(active);h=tri[ix]
  def filt(x):return np.ascontiguousarray(x[key,ix])
  d0,d1,d2=map(filt,df)
  n0,n1,n2=map(filt,dn)
  us,vs,rs=map(filt,(u0,v0,ref0));inv=1/ar[ix]
  e0=sk.restedge[selected[ix]]
  prev=start[inds]
  def dp(a,b):return np.einsum('ij,ij->i',a,b)
  def loss(x):
   w=start.copy();w[inds]=x
   a,b,c=w[h].T
   u=us+b[:,None]*d1-a[:,None]*d0
   v=vs+c[:,None]*d2-a[:,None]*d0
   nr=rs+a[:,None]*n0+b[:,None]*n1+c[:,None]*n2
   norm=np.cross(u,v)
   value=dp(nr,norm)*inv
   h1=np.minimum(0,value-.137)
   g1=np.cross(v,nr)
   g2=np.cross(nr,u)
   grads=np.stack([dp(norm,n0)-dp(g1+g2,d0),dp(norm,n1)+dp(g1,d1),dp(norm,n2)+dp(g2,d2)],axis=1)*(2*h1*inv)[:,None]
   loss=h1@h1
   for j,(d,hx,hy,r,dx,dy) in enumerate([(v,0,2,e0[:,0],d0,d2),(u,0,1,e0[:,1],d0,d1),(v-u,1,2,e0[:,2],d1,d2)]):
    length2=dp(d,d)/(r*r)
    diff=np.maximum(0,length2-3.48)+np.minimum(0,length2-.068)
    penalty=.0003
    loss+=penalty*diff@diff
    grads[:,hx]-=4*penalty*diff*dp(d,dx)/(r*r)
    grads[:,hy]+=4*penalty*diff*dp(d,dy)/(r*r)
   jac=np.bincount(h.ravel(),weights=grads.ravel(),minlength=len(w))[inds]
   return loss+reg*np.sum((x-prev)**2),jac+2*reg*(x-prev)
  return loss
 def score(w):
  A,B,C=w[tri].T
  u=u0+df[1]*B[None,:,None]-df[0]*A[None,:,None]
  v=v0+df[2]*C[None,:,None]-df[0]*A[None,:,None]
  ref=ref0+dn[0]*A[None,:,None]+dn[1]*B[None,:,None]+dn[2]*C[None,:,None]
  return dot(np.cross(u,v),ref)/ar
 w=start.copy();active=np.zeros_like(score(w),dtype=bool)
 for epoch,reg in enumerate([.048,.009,.002,.0006,.00035]):
  z=score(w);active|=(z<.225)
  if epoch>0:
   for k,flags in enumerate(active):
    bad=np.unique(tri[flags])
    active[k]|=np.isin(tri,bad).any(1)
  sol=minimize(gen(active,reg),w[inds],jac=True,bounds=[(0,1)]*len(inds),method='L-BFGS-B',options={'maxiter':110,'ftol':2.e-10})
  w[inds]=sol.x;z=score(w)
  print('round',epoch,'energy',round(sol.fun,4),'bad',int((z<0).sum()),'min',round(z.min(),4),'iters',sol.nit,flush=True)
 new=base+vec*w[:,None];new[new<2e-6]=0
 new/=new.sum(1,keepdims=True)
 sk.w=new;sk.wf=new[sk.faces].mean(axis=1)
 print('rigid',(new>.9999999).sum(axis=0),'influences',int((new>0).sum(axis=1).max()))
 for n,r in data:
  v,dot,ext=sk.evaluate(r)
  if dot.min()<.05:print(n,'neg',int((dot<0).sum()),'min',round(dot.min(),3),'ext',round(ext.max(),2))
 return dict(rest=sk.v.round(4).tolist(),names=['Hand_'+side]+sk.dig,weights=new.round(7).tolist())
if __name__=='__main__':
 out=P/'reviews'/'trial-skin.json'
 out.write_text(json.dumps({s:solve(s) for s in 'LR'},separators=(',',':')))
