"""Mirrored metric glove block and continuous four-sided sleeve topology.
Object space is Blender world throughout. No pose modifies object scale."""
from form25 import *
SIDES=[('L',1),('R',-1)]
DIGITS=['Index','Middle','Ring','Thumb']
BONES={};SKIN=[]
def joint(n,c,parent,length=.068):BONES[n]=(V(c),parent,length);return BONES[n][0]
def rest(n):return BONES[n][0].copy()
def weights(o,maps):
 BIND.pop(o.name,None);SKIN.append(o)
 grp={}
 for i,mp in enumerate(maps):
  assert abs(sum(mp.values())-1)<.0001
  for n,f in mp.items():
   if f<.00001:continue
   if n not in grp:grp[n]=o.vertex_groups.new(name=n)
   grp[n].add([i],f,'REPLACE')
 return o
def setup():
 joint('Root',O,None,.19);joint('Body',(0,0,.50),'Root',.435)
 joint('Head',(0,0,1.19),'Body',.446);joint('Hat',(.161,0,1.881),'Head',.169)
 for t,s in SIDES:
  joint('Thigh_'+t,(s*.252,0,.425),'Body',.14)
  joint('Shin_'+t,(s*.252,-.009,.269),'Thigh_'+t,.113)
  joint('Foot_'+t,(s*.252,0,.155),'Shin_'+t,.102)
  joint('Toe_'+t,(s*.26,-.157,.048),'Foot_'+t,.055)
  joint('Shoulder_'+t,(s*.39,0,1.167),'Body',.11)
  p=joint('UpperArm_'+t,(s*.544,-.079,1.136),'Shoulder_'+t,.13)
  v=V((s*.349,-.131,-.928)).normalized()
  e=joint('Forearm_'+t,p+v*.397,'UpperArm_'+t,.117)
  joint('Elbow_'+t,e,'UpperArm_'+t,.072)
  w=joint('Hand_'+t,e+v*.425,'Forearm_'+t,.086)
  joint('Grip_'+t,w,'Hand_'+t,.074)
  for j,d in enumerate(DIGITS):
   if j<3:f=V((0,.075*(j-1),-.161));u=-Z
   else:f=V((-s*.031,-.046,-.071));u=V((-s*.22,-.79,-.57)).normalized()
   a=joint(d+'1_'+t,w+f,'Hand_'+t,.052)
   joint(d+'2_'+t,a+u*[.092,.096,.087,.112][j],d+'1_'+t,.04)
setup()
def sleeve(t,s):
 group('10   •   Tailored arms')
 ub='UpperArm_'+t;fb='Forearm_'+t;eb='Elbow_'+t
 S=rest(ub);E=rest(fb);W=rest('Hand_'+t)
 v=(W-S).normalized();q=rot(Z,v)
 u=v.cross(Y).normalized();b=v.cross(u).normalized()
 # The sleeve head rolls over the cap. Three graduated weight bands
 # either side of an independent half-angle elbow preserve its volume.
 pro=[(-.133,.012),(-.130,.036),(-.119,.066),(-.094,.096),(-.065,.113),(-.022,.128),(.024,.133),(.07,.13),(.137,.124),(.202,.12),(.222,.118),(.244,.116),(.266,.119),(.28,.121),(.294,.1195),(.312,.116),(.335,.119),(.353,.121),(.367,.122),(.381,.121),(.402,.12),(.418,.118),(.438,.119),(.46,.121),(.475,.12),(.498,.118),(.527,.1165),(.587,.111),(.637,.109),(.686,.107),(.697,.103),(.705,.099)]
 N=dense(48);rr=[];skin=[]
 for j,(k,r) in enumerate(pro):
  k=k*.397/.367 if k<.367 else .397+(k-.367)*.425/.374
  row=[]
  for i in range(N):
   a=T*i/N
   phase=k+.022*cos(a+.54)
   pinch=(.0054*exp(-((phase-.304)/.018)**2)+.0038*exp(-((phase-.425)/.016)**2))*(.5-.5*cos(a-.36))
   radius=r+.009*exp(-((k-.396)/.143)**2)-pinch+.0014*sin(3*a+.8*k)+.001*sin(5*a+7*k)
   p=S+k*v+(radius*cos(a)*u+(.96+.04*k)*radius*sin(a)*b)
   # slightly raised shoulder crown and a fuller triceps contour
   p+=Z*(.009*sstep((.23-k)/.23))-.011*Y*sin(pi*clamp(k/.367))**2
   row.append(p)
   # At the inner edge x' = x - f * ((1-cos(phi))*x + r*sin(phi)).
   # Keep x' monotone across the complete interval up to 59 degrees
   # half-angle, unlike a narrow smoothstep, which turns the fabric inside out.
   x=abs(k-.397);extent=.272
   f=min(1.,x*(.485+.114/extent)/(.485*x+.114))
   # A small symmetric cross-fade rounds the outer peak of the elbow.
   g=.068*exp(-(x/.042)**2)
   skin.append({ub:(f if k<.397 else 0)+g,fb:(f if k>=.397 else 0)+g,eb:1-f-2*g})
  rr.append(row)
 o=weights(grid('Sleeve.'+t,rr,Coal,None),skin)
 sub(o,0 if LOW else 1)
 # Rolled metal ferrule with lined hollow, separate from the shirt
 pro=[(.105,-.123),(.112,-.122),(.117,-.116),(.118,-.107),(.119,-.045),(.117,-.026),(.113,-.022),(.104,-.021),(.087,-.026),(.083,-.03),(.083,-.117),(.105,-.123)]
 lathe('Cuff • gold.'+t,W,pro,Gold,fb,q,64,caps=False)
 for h in [-.115,-.029]:
  lathe('Cuff • bead.'+t,W,[(.117+.0019*cos(a*T/8),h+.0019*sin(a*T/8)) for a in range(9)],Trim,fb,q,56,caps=False)
 lathe('Wrist • lining.'+t,W,[(.068,-.096),(.079,-.064),(.077,-.007),(.069,.023),(.057,.035)],Twill,fb,q)
 for h in [-.151]:
  normal=(-Y-v.dot(-Y)*v).normalized()
  c=W+h*v+normal*.104
  button('Cufflink.'+t,c,.018,.015,Gold,fb,normal)
  button('Cufflink • bead.'+t,c+.009*normal,.014,.003,Trim,fb,normal)
def glove(t,s):
 group('11   •   Four-finger gloves')
 H='Hand_'+t;W=rest(H);skin=[];vs=[];fs=[]
 def add(p,w):
  key=len(vs);vs.append(p);skin.append(w);return key
 def stitch(a,b):
  for j in range(len(a)):fs.append((a[j-1],a[j],b[j],b[j-1]))
 # 16-point palm perimeter branches into three 8-point loops at the webs.
 cells={};perimeter=[(0,i) for i in range(7)]+[(1,6)]+[(2,i) for i in range(6,-1,-1)]+[(1,0)]
 def loop(pos,i):
  a,b=pos;x=(a-1)*.049;y=(b-3)*.0375
  return V((x,y,-.161))
 for a in range(3):
  for b in range(7):
   if a==1 and b%2:continue
   k=clamp((b-1)/2,0,2);i=int(k);f=k-i
   mp={H:.60,DIGITS[i]+'1_'+t:.4*(1-f)}
   if f:mp[DIGITS[i+1]+'1_'+t]=f*.4
   p=loop((a,b),i)
   if a==1 and b in [2,4]:p.z+=.013
   cells[a,b]=add(W+p,mp)
 old=[cells[k] for k in perimeter]
 for depth,rx,ry,squash in [(-.14,.06,.120,.61),(-.11,.066,.122,.71),(-.075,.065,.117,.86),(-.043,.064,.103,.94),(-.02,.066,.087,1),(.019,.060,.067,1),(.057,.023,.025,1)]:
  row=[]
  for j,(a,b) in enumerate(perimeter):
   u=(a-1);v=(b-3)/3
   ang=atan2(v,u)
   p=V((rx*sp(cos(ang),squash),ry*sp(sin(ang),squash),depth))
   # Expand lower and upper side sections adjacent to the corners
   if abs(u)==1 and depth<-.06:
    p.x=mix(p.x,rx*u*(1-.12*abs(v)**2),.64)
    p.y=mix(p.y,ry*v*.94,.71)
   row.append(add(W+p,{H:1}))
  stitch(old,row);old=row
 fs.append(tuple(old))
 for i,d in enumerate(DIGITS):
  a=d+'1_'+t;b=d+'2_'+t
  J=rest(a);v=rest(b)-J;l=v.length;v.normalize()
  u=V((1,0,0));up=-v.cross(u).normalized();u=v.cross(up).normalized()
  if i<3:
   ids=[(0,2*i),(1,2*i),(2,2*i),(2,2*i+1),(2,2*i+2),(1,2*i+2),(0,2*i+2),(0,2*i+1)]
   old=[cells[k] for k in ids]
   pro=[(.017,.045),(.038,.044),(l-.021,.044),(l,.043),(l+.023,.042),(l+.044,.041),(l+.064,.038),(l+.079,.028),(l+.087,.013)]
  else:
   old=None
   pro=[(-.038,.023),(-.021,.046),(.003,.056),(.031,.058),(.063,.052),(l-.021,.046),(l,.045),(l+.023,.046),(l+.055,.046),(l+.078,.039),(l+.092,.026),(l+.098,.013)]
  for f,r in pro:
   row=[]
   for j in range(8):
    ang=T*(j-3)/8
    p=J+v*f+u*r*1.15*cos(ang)+up*r*1.012*sin(ang)
    alpha=sstep((f+.036)/.072);beta=sstep((f-l+.044)/.088)
    row.append(add(p,{H:1-alpha,a:alpha*(1-beta),b:alpha*beta}))
   if old is not None:stitch(old,row)
   else:fs.append(tuple(row))
   old=row
  fs.append(tuple(old))
 o=weights(mesh('Glove.'+t,vs,fs,Glove,None),skin)
 if '--trained' in sys.argv:
  # Retain the control topology in the rigging checkpoint, evaluate one
  # common subdivision here so LOD weights and first master level agree.
  from mathutils.kdtree import KDTree
  spec=json.loads((P/'rigging/weights-R26.json').read_text())[t]
  tree=KDTree(len(spec['rest']))
  for idx,(x,y,z) in enumerate(spec['rest']):tree.insert(V((x,-z,y))*.001,idx)
  tree.balance()
  bpy.ops.object.select_all(action='DESELECT')
  bpy.context.view_layer.objects.active=o;o.select_set(True)
  sub(o);bpy.ops.object.modifier_apply(modifier=o.modifiers[-1].name)
  assert len(o.data.vertices)==len(spec['rest'])
  o.vertex_groups.clear()
  gs=[o.vertex_groups.new(name=n) for n in spec['names']]
  mapped=set()
  for point in o.data.vertices:
   _,k,dist=tree.find(point.co-W)
   assert dist<.000003 and k not in mapped,(t,k,dist)
   mapped.add(k)
   for g,w in zip(gs,spec['weights'][k]):
    if w>1.e-7:g.add([point.index],w,'REPLACE')
  o.select_set(False)
  sub(o,0 if LOW else 1)
 else:sub(o,1 if LOW else 2)
 lathe('Glove • rolled wrist.'+t,W+Z*.009,[(.062,-.047),(.079,-.042),(.087,-.031),(.089,-.012),(.086,.006),(.079,.016),(.064,.024)],Glove,H,seg=48,sy=1.07)
def build():
 for t,s in SIDES:sleeve(t,s);glove(t,s)
