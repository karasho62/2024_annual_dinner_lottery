"""Metric FK pose library generated from analytic two-link goals.
Quaternions in authoring space are stored as local channels of +Z upright bones.
"""
from arms25 import *
def unit(p):return V(p).normalized()
def orient(along,index):
 # rotate local -Z to the extended fingers, local -Y to the index side
 z=-unit(along);x=(-V(index)).cross(z).normalized()
 return M((x,z.cross(x),z)).transposed().to_quaternion()
def localq(q):return Q((q.w,q.x,q.z,-q.y)).normalized()
def localv(v):return V((v.x,v.z,-v.y))
def setp(p,b,q=Q(),v=O):
 p[b]=(localq(q),localv(v))
def ik(S,E,W,goal,pole):
 a=(E-S).length;b=(W-E).length
 D=V(goal)-S;axis=D.normalized();l=clamp(D.length,abs(a-b)+.052,a+b-.00001)
 m=(a*a-b*b+l*l)/(2*l)
 h=sqrt(max(0,a*a-m*m));pole=V(pole)-S
 El=S+m*axis+h*(pole-pole.dot(axis)*axis).normalized()
 Wr=S+l*axis
 upper=rot(E-S,El-S)
 lower=rot(upper@(W-E),Wr-El)@upper
 return El,Wr,upper,lower
class Arm:
 def __init__(self,t,goal,along,index,pole=None):
  self.t=t;s=self.s=1 if t=='L' else -1;self.p={}
  self.q=orient(along,index)
  u,f,h='UpperArm_'+t,'Forearm_'+t,'Hand_'+t
  self.el,self.w,self.u,self.f=ik(rest(u),rest(f),rest(h),goal,pole or (s*.773,-.211,.724))
  rel=self.u.inverted()@self.f
  setp(self.p,u,self.u);setp(self.p,f,rel);setp(self.p,'Elbow_'+t,Q().slerp(rel,.5))
  setp(self.p,h,self.f.inverted()@self.q)
 def digit(self,j,d1,d2=None,absolute=False):
  t=self.t;d=DIGITS[j]
  a,b=d+'1_'+t,d+'2_'+t
  v=unit(rest(b)-rest(a))
  if absolute:
   d1=self.q.inverted()@V(d1)
   if d2 is not None:d2=self.q.inverted()@V(d2)
  r1=rot(v,d1);r2=Q() if d2 is None else rot(v,r1.inverted()@V(d2))
  setp(self.p,a,r1);setp(self.p,b,r2)
 def curl(self,j,d1,d2,spread=0):
  axis=self.s*Y
  q1=qaxis(X,spread)@qaxis(axis,d1)
  q2=q1@qaxis(axis,d2)
  self.digit(j,q1@(-Z),q2@(-Z))
 def grip(self,loc,q=Q()):
  setp(self.p,'Grip_'+self.t,self.q.inverted()@q,V(loc))
 def digits_relax(self):
  s=self.s
  for j in range(3):self.curl(j,.185+j*.055,.34+j*.06,(j-1)*.075)
  self.digit(3,(-s*.33,-.60,-.77),(-s*.43,-.18,-.91))
def hand(t,kind):
 s=1 if t=='L' else -1
 if kind in ('heart','rice','big'):
  a=Arm(t,(s*.283,-.642,.802),(-s,.04,.447),(0,1,-.69),(s*.792,-.39,.602))
  for j,(v,w) in enumerate([((.3,.29,.88),(.41,-.64,.31)),((-.62,-.01,.82),(-.828,-.11,-.594)),((-.948,-.05,.378),(-.747,-.058,-.724)),((-.995,-.058,-.075),(-.827,-.112,-.599))]):
   a.digit(j,(s*v[0],*v[1:]),(s*w[0],*w[1:]),True)
 elif kind=='wave':
  a=Arm(t,(s*.938,-.303,1.316),(s*.297,-.043,1),(-s,.06,.28),(s*.86,-.093,.72))
  for j in range(3):a.curl(j,.024,.073,(j-1)*.189)
  a.digit(3,(-s*.37,-.826,-.421),(-s*.43,-.70,-.566))
 elif kind in ('grip','mic','chop'):
  a=Arm(t,(s*.492,-.621,.799),(-s,0,.34),(0,0,1),(s*.77,-.248,.697))
  for j in range(3):a.curl(j,1.09,1.27)
  a.digit(3,(-s*.89,-.27,-.45),(-s*.52,.72,-.53))
  a.grip((-s*.088,0,-.136),qaxis(Y,.18))
 else:
  a=Arm(t,(s*.701,-.223,.484),(s*.052,-.152,-1),(s*.20,-1,.1),(s*.77,.51,.72))
  a.digits_relax()
 return a.p
def poses():
 return {'arm_L':hand('L','wave'),'arm_R':hand('R','mic'),'arm_R_wave':hand('R','wave'),'arm_L_idle':hand('L','idle'),'arm_R_idle':hand('R','idle'),'arm_both_heart_hollow':{**hand('L','heart'),**hand('R','heart')}}
def encode(p):
 return {n:[round(f,7) for f in (q.x,q.y,q.z,q.w,*v)] for n,(r,v) in p.items() for q in [r.normalized()]}
