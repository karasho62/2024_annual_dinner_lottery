"""Quick finger flexion diagnostics in hand space. The acceptance suite uses Blender instead.
Use the same rest-normal criterion as the independent asset regression.
"""
import gripfit25 as g
from gripfit25 import np,sys,P,R,json,doc,names,accessor,glove
from collections import Counter
class Map:
 def __init__(self,side):
  v,j,w,tags=glove(side)
  self.side=side;self.sign=1 if side=='L' else -1
  self.v=v;self.j=j;self.w=w
  self.dig=[b+i+'_'+side for b in ['Index','Middle','Ring','Thumb'] for i in ['1','2']]
  self.faces=accessor(doc['meshes'][names['Glove.'+side]['mesh']]['primitives'][0]['indices']).reshape(-1,3)
  self.n0=self.normal(v)
  self.areas=np.linalg.norm(self.n0,axis=1)
  self.n0=self.n0/self.areas[:,None]
  self.wf=w[self.faces].mean(axis=1)
  self.labels=np.array(['Hand']+self.dig)[self.wf.argmax(axis=1)]
  self.restedge=self.edges(v)
  self.mask=np.flatnonzero(self.wf.max(axis=1)<.999)
  self.regions={b:np.asarray([v for v,n in enumerate(self.labels) if n.startswith(b)]) for b in ['Hand','Index','Middle','Ring','Thumb']}
 def normal(self,v):
  a,b,c=v[self.faces].transpose(1,0,2)
  return np.cross(b-a,c-a)
 def edges(self,v):
  pts=v[self.faces]
  return np.linalg.norm(pts-pts[:,[2,0,1]],axis=2)
 def extract(self,p):
  return R.from_quat(np.stack([p.get(n,[0,0,0,1])[:4] for n in self.dig]))
 def fk(self,r):
  m=r.as_matrix();m[1::2]=m[::2]@m[1::2]
  q=self.j.copy();q[1::2]=q[::2]+(m[::2]@q[1::2,:,None])[:,:,0]
  p=self.j.copy();p[1::2]+=p[::2]
  t=q-(m@p[:,:,None])[:,:,0]
  m=np.concatenate([np.eye(3)[None],m],axis=0)
  t=np.vstack([np.zeros(3),t])
  return m,t
 def evaluate(self,r,verbose=False):
  m,t=self.fk(r)
  v=(self.w@m.reshape(9,9)).reshape(-1,3,3)
  v=(v@self.v[:,:,None])[:,:,0]+self.w@t
  n=self.normal(v)
  target=((self.wf@m.reshape(9,9)).reshape(-1,3,3)@self.n0[:,:,None])[:,:,0]
  dot=(n*target).sum(axis=1)/self.areas
  edges=self.edges(v)/self.restedge
  if verbose:
   mask=dot<0
   print('neg',mask.sum(),'min',round(dot.min(),3),'stretched',round(edges.max(),2),Counter(self.labels[mask].tolist()))
  return v,dot,edges
if __name__=='__main__':
 m=Map('L');k=Map('R')
 for n,p in g.lib['poses'].items():
  if n.startswith(('arm_', 'prop_')) or n in ('K_salute_31','K_point_22','K_heart_14','K_jump_11'):
   sk=m if 'Hand_L' in p else k
   if 'Hand_'+sk.side in p:
    print(n,end=' ');sk.evaluate(sk.extract(p),True)
