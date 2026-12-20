"""Split trouser legs, ribbed hosiery and low-cut canvas shoes."""
from form25 import *
def legs():
 group('08   •   Trousers & socks')
 outsole=mat('Sole • caramel','796152',.64,noise=715)
 stitch=mat('Welt • sage','607462',.64)
 for s,t in [(1,'L'),(-1,'R')]:
  thigh='Thigh_'+t;shin='Shin_'+t;foot='Foot_'+t
  x=.252*s
  pro=[(.265,.153,.18),(.27,.156,.18),(.287,.158,.188),(.335,.177,.211),(.391,.194,.244),(.444,.215,.257),(.503,.227,.27),(.55,.227,.274)]
  def tr(i,a):
   z,w,d=pro[i]
   return mix(x,.22*s,i/7)+w*sp(sin(a),.77),.003-d*sp(cos(a),.77),z+.004*cos(a*3)
  sub(ridges('Pleated trouser.'+t,tr,len(pro),Velvet,thigh,dense(56)),0 if LOW else 1)
  tube('Trouser • crease.'+t,[tr(i,0) for i in range(1,8)],.0015,Velvet,thigh,1,8)
  rib=[(.102,.088),(.177,.092),(.202,.094),(.21,.096),(.22,.092),(.228,.09),(.237,.096),(.245,.095),(.253,.091),(.274,.096),(.34,.097)]
  def sock(i,a):
   z,r=rib[i];r+=.0016*cos(44*a)
   return x+r*cos(a),r*1.1*sin(a),z+.002*sin(a*3+i)
  ridges('Rib knit.'+t,sock,len(rib),Twill,shin,64 if LOW else 176)
  group('09   •   Sneakers')
  q=qaxis(Z,s*.155)
  def coord(p):return V((x,0,0))+q@V(p)
  def xy(a):
   v=sp(cos(a),.81)
   return .144*(1+.063*v)*sp(sin(a),.81),-.059-.225*v
  def outsole_profile(n,rings,m):
   def side(i,a):
    w,z=rings[i];dx,dy=xy(a)
    return coord((dx*w,(dy+.059)*w-.059,z+.002*max(cos(a),0)))
   return ridges(n+'.'+t,side,len(rings),m,foot,dense(68))
  outsole_profile('Vulcanized',[(.948,.008),(.979,.009),(1,.017),(1,.051),(.998,.061),(.983,.065),(.946,.066)],Snow)
  outsole_profile('Piping',[(.998,.043),(1.006,.044),(1.006,.050),(.998,.051)],Leather)
  outsole_profile('Gum',[(.9,.001),(.97,.002),(.983,.008),(.979,.012)],outsole)
  for j in range(10):
   dy=-.239+.04*j
   w=.104*sqrt(max(.15,1-((dy+.059)/.218)**2))
   tube('Herringbone',[coord((-w,dy,.002)),coord((0,dy-.016,.002)),coord((w,dy,.002))],.002,outsole,foot,1,6)
  # Closed heel cup, pushed-in opening and forefoot cap
  def heel(i,a):
   w=[.958,.962,.949,.903,.81,.735,.709,.671,.618,.601][i]
   z=[.055,.067,.098,.152,.19,.204,.208,.207,.195,.15][i]
   u=i/9;dx,dy=xy(a);f=max(0,cos(a))**2
   return coord((dx*w,(dy+.059)*w-.059+.082*u**2*f+.031*u,z-(.038*sin(u*pi)**1.4+.024)*f))
  solid(ridges('Quarter.'+t,heel,10,Leather,foot,dense(64),caps=False),.006,.002)
  tube('Padded collar',[heel(6,a*T/48) for a in range(49)],.006,Leather,foot,1,10)
  # Shaped white rubber toe guard with a half-dome vamp
  def toe(i,a):
   v=i/10;dy=-.173-.108*v
   w=.133*sqrt(max(.005,1-v**2.35))
   return coord((w*sp(sin(a),.93),dy,.060+.068*max(0,cos(a))**.84*(1-.14*v)*sqrt(max(.005,1-v**2))))
  rr=[[toe(i,a*pi/36) for a in range(-18,19)] for i in range(11)]
  solid(grid('Rubber toe.'+t,rr,Snow,foot,False,False),.008,.002)
  tube('Vamp • seam',rr[0],.0036,Snow,foot,1,9)
  for j in [-1,1]:
   tube('Quarter • stitching',[heel(i,j*1.14) for i in range(1,7)],.0012,stitch,foot,samp=2,N=6)
   tube('Heel • seam',[heel(i,pi+j*.28) for i in range(1,7)],.0013,stitch,foot,samp=2,N=6)
  orb('Tongue.'+t,coord((0,-.117,.161)),(.075,.075,.042),Leather,foot,q@qaxis(X,.49),28,.63)
  for j in range(3):
   dy=-.179+.029*j;z=.139+.017*j
   w=.086+.002*j
   for sign in [-1,1]:
    u=coord((sign*w,dy,z))
    norm=q@V((sign*.49,-.45,.74))
    button('Eyelet',u,.014,.009,Trim,foot,norm)
    button('Eyelet • liner',u+norm*.004,.0081,.006,Ink,foot,norm)
   for sign in [-1,1]:
    pts=[coord((k*w,dy+.011*(1+sign*k),z+.041*(1-k*k)+.009*(1+sign*k)+.002*sign)) for k in [-1,-.72,0,.72,1]]
    tube('Lace',pts,.009,Twill,foot,4,10,Y,.44)
  # Split flex at the metatarsal pivot. Quarter, outsole and vamp move
  # together rather than allowing a rigid cap to open at the join.
  from arms25 import weights
  for ob in list(bpy.data.objects):
   if BIND.get(ob.name)!=foot or ob.type!='MESH':continue
   ys=[(ob.matrix_basis@v.co).y for v in ob.data.vertices]
   if min(ys)>-.142:continue
   ws=[sstep((-y-.127)/.087) for y in ys]
   if min(ws)>.9999:BIND[ob.name]='Toe_'+t
   else:weights(ob,[{foot:1-a,'Toe_'+t:a} for a in ws])
  group('08   •   Trousers & socks')

def consolidate():
 """Apply shoe detailing before skinning and pack by side for real-time."""
 if not LOW:return
 from arms25 import weights,SKIN
 bpy.context.view_layer.update()
 for t in ['L','R']:
  g='Foot_'+t
  parts=[ob for ob in SKIN if ob.vertex_groups.get(g)]
  bpy.ops.object.select_all(action='DESELECT')
  for o in parts:
   SKIN.remove(o);o.select_set(True)
  bpy.context.view_layer.objects.active=next(o for o in parts if o.name=='Vulcanized.'+t)
  bpy.ops.object.convert(target='MESH',keep_original=False)
  bpy.ops.object.join()
  shoe=bpy.context.object;shoe.name='Sneaker_'+t
  assert shoe.vertex_groups.get(g) and shoe.vertex_groups.get('Toe_'+t)
  SKIN.append(shoe);shoe.select_set(False)
