"""Animation library. Positions are host-local. Reuses the same rig as the runtime.
No scale keys. Root height is reserved for intentional air time.
"""
from library25 import *
def blend(pa,pb,k):
 p={}
 for n in set(pa)|set(pb):
  q,a=pa.get(n,(Q(),O));r,b=pb.get(n,(Q(),O))
  p[n]=(q.slerp(r,k),mix(a,b,k))
 return p
def limb(t,goal,dir,index,pole=None,style='rest'):
 a=Arm(t,goal,dir,index,pole)
 if style=='rest':a.digits_relax()
 if style=='show':
  for j in range(3):a.curl(j,.062,.12,(j-1)*.138)
  a.digit(3,(-a.s*.25,-.756,-.61),(-a.s*.28,-.61,-.77))
 return a.p
def paired(l,**kw):
 p={}
 for t,s in SIDES:
  goal,vector,index,pole=l(s)
  p|=limb(t,goal,vector,index,pole,**kw)
 return p
def body(arms,tilt=0,nod=0,face=0,twist=0,lean=0,drop=.006,x=0,fwd=0,air=0,feet=None,spin=0,hat=None):
 p=dict(arms)
 b=Euler((lean,tilt,twist)).to_quaternion()
 move=V((x,-fwd,-drop))
 setp(p,'Body',b,move)
 setp(p,'Head',Euler((nod,-tilt*.35,face)).to_quaternion())
 setp(p,'Root',qaxis(Z,spin),Z*air)
 if hat:setp(p,'Hat',*hat)
 for t,s in SIDES:
  h,k,l='Thigh_'+t,'Shin_'+t,'Foot_'+t
  u=rest('Body')
  off,pitch=(feet or {}).get(t,(O,0))
  target=u+b.inverted()@(rest(l)+off-move-u)
  _,_,upper,lower=ik(rest(h),rest(k),rest(l),target,rest(h)-Y)
  setp(p,h,upper);setp(p,k,upper.inverted()@lower)
  setp(p,l,lower.inverted()@b.inverted()@qaxis(X,pitch))
 return p
def plantar(p):
 # Follow the received leg transforms all the way down to the leather last.
 # Correct only sub-key drift. The Root channel still carries intentional air time.
 worst=0.
 for t,s in SIDES:
  pose=M.Identity(4)
  for joint in ['Body','Thigh_'+t,'Shin_'+t,'Foot_'+t,'Toe_'+t]:
   pivot=rest(joint);q,v=p.get(joint,(Q(),O))
   q=Q((q.w,q.x,-q.z,q.y));d=V((v.x,-v.z,v.y))
   pose=pose@M.Translation(pivot+d)@q.to_matrix().to_4x4()@M.Translation(-pivot)
   if joint.startswith(('Foot','Toe')):
    # Insole arcs behind and ahead of the metatarsals including tread.
    angle=s*.155
    ys=[-.263,-.201,-.156] if joint.startswith('Toe') else [-.143,-.05,.05,.095,.15]
    for y in ys:
     width=.131*max(.001,1-abs((y+.059)/.22)**2.47)**.405
     for u in [-width,0,width]:
      z=(pose@V((s*.252+u*cos(angle)-y*sin(angle),u*sin(angle)+y*cos(angle),0))).z
      worst=min(worst,z)
 return -worst
def polish(p,clips):
 # Include curved in-betweens when a long transition would push a shoe into
 # the floor. Preserve both endpoints, full turns, loop phase and beat times.
 for name,c in clips.items():
  keys=c['keys'];extra=[]
  for (left,a),(right,b) in zip(keys,keys[1:]):
   count=round((right-left)*24)
   if count<2:continue
   if plantar(blend(p[a],p[b],.5))<.00082:continue
   n=max(2,math.ceil(count/2.2))
   for j in range(1,n):
    f=round(count*j/n)
    mid=blend(p[a],p[b],sstep(f/count))
    delta=plantar(mid)
    q,v=mid['Body'];mid['Body']=(q,v+Y*delta)
    key='B_'+name+'_'+str(round(left*24)+f)
    p[key]=mid;extra.append([round((round(left*24)+f)/24,6),key])
  keys.extend(extra);keys.sort()
 for name,c in clips.items():
  for _,n in c['keys']:
   q,v=p[n]['Body'];p[n]['Body']=(q,v+Y*plantar(p[n]))
 return clips
def build(p):
 clips={}
 def add(name,items,loop=False,stride=None):
  keys=[]
  for f,a in items:
   key='K_'+name+'_'+str(f)
   p[key]=a;keys.append([round(f/24,6),key])
  clips[name]=dict(duration=keys[-1][0],loop=loop,keys=keys)
  if stride:clips[name]['strideMeters']=stride
 idle=p['arm_L_idle']|p['arm_R_idle']
 default=body(idle)
 ready=paired(lambda s:((s*.757,-.397,.759),(-s*.365,-.855,.12),(-s*.35,.44,1),(s*.865,-.01,.79)))
 openpalms=paired(lambda s:((s*.585,-.653,.986),(-s*.8,-.18,.777),(-s*.45,.29,-.65),(s*.865,-.32,.74)),style='show')
 high=paired(lambda s:((s*.935,-.26,1.51),(s*.546,0,1),(-s,.05,.43),(s*.967,-.15,1.04)),style='show')
 cheer=p['arm_L_cheer']|p['arm_R_cheer']
 salute=limb('L',(.704,-.235,1.614),(-.716,.36,.72),(.43,.33,.77),(.965,-.107,1.133))
 intro=limb('L',(1.143,-.437,.992),(1,-.16,.213),(.11,-1,-.27),(.861,-.045,.71),'show')
 pump=paired(lambda s:((s*.86,-.361,.856),(s*.85,-.456,.13),(s*.15,0,1),(s*.79,-.135,.67)),style='show')
 def breath(f):
  c=sin(f*pi/36);k=1-cos(f*pi/36)
  return body(blend(idle,ready,.038*k),tilt=.012*c,nod=-.023*k,face=.04*c,drop=.012-.0054*k,x=.011*c)
 add('idle',[(f,breath(f)) for f in range(0,73,9)],True)
 for run in [0,1]:
  n=16 if run else 24;steps=[]
  stride=.64 if run else .4
  for i in range(9):
   feet={};arms={}
   b=i*pi/4;air=.036*abs(sin(b))**3 if run else 0
   for t,s in SIDES:
    f=s*cos(b);g=max(0,-s*sin(b))
    feet[t]=(V((0,-stride*.25*f,g*(.067+.039*run))),.18*g)
    w=V((s*(.689+.039*run),-.16+f*(.211+.152*run),.54+.107*run+.048*f*f))
    arms|=limb(t,w,(s*.07,-.339+.38*f,-.97),(.12*s,-1,0),(.762*s,.11,.751))
   stride_pose=body(arms,tilt=.024*sin(b),lean=.095 if run else .032,nod=-.035,twist=-.084*cos(b),face=.052*cos(b),drop=(.032+.038*run)*(.5+.5*cos(2*b))+.008,x=.023*sin(b),air=air,feet=feet)
   for t,s in SIDES:setp(stride_pose,'Toe_'+t,qaxis(X,-.105*max(0,-s*sin(b))))
   steps.append((i*n//8,stride_pose))
  add('run' if run else 'walk',steps,True,stride)
 turns=[(0,default),(5,body(idle,face=.113,drop=.032,spin=-.075))]
 for i in range(1,13):
  turn=sstep(i/12)*T;k=sin(i*pi/12)
  feet={t:(V((0,0,k*.064*max(0,s*sin(i*pi/2)))),0) for t,s in SIDES}
  turns.append((5+3*i,body(blend(idle,pump,.36*k),spin=turn,drop=.014+.012*sin(pi*i/2)**2,feet=feet,face=.16*k)))
 add('turn',turns+[(49,default)])
 prep=body(ready,tilt=-.033,nod=.06,drop=.033)
 for name,a in [('introduce',intro),('point',fist('L','point'))]:
  reach=a|p['arm_R_idle']
  add(name,[(0,default),(6,prep),(14,body(reach,tilt=.057,face=.144,twist=.119,x=.05)),(22,body(reach,tilt=.047,face=.168,twist=.095,x=.04)),(37,body(reach,tilt=.043,face=-.034,twist=.08,x=.034)),(44,prep),(53,default)])
 bow=body(ready,lean=.356,nod=.066,drop=.042,fwd=-.074)
 add('bow',[(0,default),(8,body(idle,lean=-.044,nod=-.031)),(18,bow),(29,body(ready,lean=.391,nod=.08,drop=.05,fwd=-.083)),(42,body(idle,lean=-.028,nod=-.031)),(50,default)])
 add('expect',[(0,default),(6,prep),(16,body(openpalms,tilt=-.064,nod=-.071)),(29,body(openpalms,tilt=-.042,nod=-.083,drop=.025)),(41,body(openpalms,tilt=.033,nod=-.048)),(50,prep),(56,default)])
 add('surprise',[(0,default),(5,prep),(11,body(high,lean=-.097,nod=-.075,x=-.024)),(18,body(pump,lean=-.056,nod=-.017,drop=.018)),(26,body(pump,lean=-.034)),(38,default)])
 add('nervous',[(0,default),(8,prep)]+[(10+i*3,body(openpalms,tilt=.024*(-1)**i,face=.079*sin(i*.99),drop=.041-.01*(-1)**i,x=.017*(-1)**i)) for i in range(10)]+[(44,prep),(53,default)])
 for name in ['jump','celebrate','bounce']:
  reps={'jump':1,'celebrate':2,'bounce':3}[name];ht={'jump':.185,'celebrate':.126,'bounce':.043}[name]
  steps=[(0,default)]
  for j in range(reps):
   f=j*20;direction=(-1)**j
   a=high if name=='jump' else cheer if name=='celebrate' else blend(ready,pump,.7)
   steps.append((f+5,body(ready,tilt=-direction*.036,drop=.074,nod=.052)))
   for k in range(0,9,2):
    z=1-((k-4)/4)**2
    feet={t:(V((.036*s*z,0,.028*z)),.087*z) for t,s in SIDES}
    steps.append((f+7+k,body(blend(ready,a,.59+.41*z),tilt=direction*(.032+.036*z),drop=.021*(1-z),nod=-.062*z,air=ht*z,feet=feet,hat=(Q(),Z*(.038*max(0,sin((k-3)/5*pi)))))))
   steps.append((f+18,body(ready,tilt=.024*direction,drop=.062,nod=.04)))
  add(name,steps+[(reps*20+6,default)])
 add('farewell',[(0,default),(8,prep),(16,body(pump,nod=-.04)),(25,body(pump)),(36,bow),(49,bow),(62,default)])
 # Hat, hand and torso each follow the same lift trajectory.
 def lift(k):
  offset=V((.133*k,-.049*k,.231*k));q=qaxis(Y,.142*k)
  rim=V((.501,-.151,1.752))
  grasp=rest('Hat')+q@(rim-rest('Hat'))+offset
  a=Arm('L',grasp+q@V((.183,-.074,-.119)),q@V((-.82,.35,.53)),q@V((.41,-.08,.85)),(.952,-.13,1.107))
  for i in range(3):a.curl(i,.5,.63)
  a.digit(3,(-.65,-.45,-.63),(-.36,.57,-.71))
  return body(p['arm_R_idle']|a.p,nod=0,lean=.162*k,tilt=-.039*k,drop=.015+.022*k,hat=(q,offset))
 add('salute',[(0,default),(5,prep),(12,body(p['arm_L']|p['arm_R_idle'])),(19,lift(0)),(22,lift(0)),(27,lift(.74)),(31,lift(1)),(39,lift(.97)),(44,lift(.72)),(49,lift(0)),(53,lift(0)),(59,body(p['arm_L']|p['arm_R_idle'])),(68,default)])
 for name in ['host','wave']:
  r=p['arm_R'] if name=='host' else p['arm_R_idle']
  steps=[(0,body(p['arm_L_idle']|r)),(6,body(ready|r))]
  for f in range(7):
   k=sin(f*pi/2)
   l=Arm('L',(.914+.077*k,-.271,1.343+.043*k),(.19+.415*k,-.035,1),(-1,0,.18+.4*k),(.91,-.077,.774))
   l.p|={b:v for b,v in p['arm_L'].items() if any(b.startswith(d) for d in DIGITS)}
   steps.append((12+f*5,body(l.p|r,tilt=.031+.021*k,nod=-.035*k,face=.027*k)))
  add(name,steps+[(49,body(ready|r)),(56,body(p['arm_L_idle']|r))])
 a=p['arm_both_heart_hollow']
 add('heart',[(0,default),(6,prep),(14,body(openpalms)),(21,body(a,tilt=.024)),(30,body(a,tilt=.017,nod=-.034)),(45,body(a,tilt=-.043,nod=-.018)),(53,body(openpalms)),(59,prep),(67,default)])
 return clips
