"""Rounded triangular rice mound. Surface courses mapped with tangent frames.
Outer contour 0.59 half-width at Z1.22, grains compress close to appliques.
"""
from form25 import *
import bisect
profile=[(.99,.50,.365),(1.085,.556,.396),(1.19,.564,.404),(1.30,.543,.397),(1.43,.50,.372),(1.52,.46,.35),(1.625,.405,.316),(1.73,.335,.268),(1.83,.247,.21),(1.899,.171,.15),(1.94,.108,.102),(1.962,.059,.058),(1.97,.002,.002)]
profile=[V(p) for p in profile]
def dims(z):
 if z>=1.938:return (max(.00001,.032*(1.9701-z)/.087)**.5,)*2
 for i,p in enumerate(profile[1:]):
  if z<=p[0]:
   t=(z-profile[i][0])/(p[0]-profile[i][0])
   _,a,b=interp(profile,i+clamp(t));return (a,b)
 return .0001,.0001
def pt(z,a):
 rx,ry=dims(z)
 # polar form keeps even sampling at the principal axes
 s,c=sin(a),cos(a);n=2.36-.35*sstep((z-1.55)/.397)
 d=(abs(s)**n+abs(c)**n)**(-1/n)
 # The lower portion narrows under the sleeve caps. Only grains,
 # never the rigid shirt, should be visible above the collar.
 tuck=1-.086*(1-sstep((z-1.12)/.15))*abs(s)**3
 return V((rx*d*s*tuck,-ry*d*c*tuck,z))
def front(x,z):
 a,b=dims(z);n=2.36-.35*sstep((z-1.55)/.397)
 return -b*max(.001,1-abs(x/a)**n)**(1/n)
def normal(z,a):return (pt(z,a+.0003)-pt(z,a-.0003)).cross(pt(z+.0002,a)-pt(z-.0002,a)).normalized()
def rice():
 group('01   •   Koshihikari')
 core=ridges('Steamed rice • core',lambda i,a:pt(.995+.975*sin((pi*.5)*i/49),a),50,Rice,'Head',dense(96))
 rng=random.Random(2511)
 verts=[];faces=[];values=[];ci=[];mount=[]
 tones=[mat('Rice pearl %02d'%i,h,.235+.025*(i%3),sss=.28,coat=.245) for i,h in enumerate(['fffaf4','fffcf7','fffaf6','f9f6f1','fefcf8'])]
 n=7 if LOW else 12
 ring=[(-.99,.16),(-.81,.65),(-.4,.95),(.17,1),(.7,.80),(.96,.39),(1,.12)] if LOW else [(-1,.105),(-.966,.34),(-.86,.62),(-.66,.85),(-.34,.975),(0,1),(.32,.97),(.64,.89),(.83,.69),(.95,.41),(1,.135)]
 temp=tile(len(ring),n,True,True)
 # Arc-length sampling along the meridian. Displaced courses stagger in azimuth.
 s=[1.08];z=1.08
 while z<1.969:
  dr=(pt(z+.0003,.8)-pt(z-.0003,.8)).length/.0006
  z+=.043/dr
  if z<1.969:s.append(z)
 for ri,z in enumerate(s):
  count=max(3,round(sum(dims(z))*pi/.045))
  ofs=ri*.436+.197*sin(ri*1.091)
  for i in range(count):
   a=(i+ofs+rng.uniform(-.29,.29))*T/count
   slope=(pt(z+.0004,a)-pt(z-.0004,a)).length/.0008
   h=min(1.969,z+rng.uniform(-.014,.014)/slope)
   center=pt(h,a);no=normal(h,a)
   side=(pt(h,a+.0003)-pt(h,a-.0003)).normalized()
   up=no.cross(side)
   # Rice tends to follow surface flow with small eddies and tapered tips
   tilt=.65*sin(3*a+ri*.47)+.4*cos(8*a-ri*.85)+rng.uniform(-1.05,1.05)
   along=up*cos(tilt)+side*sin(tilt);cross=no.cross(along)
   lightness=rng.uniform(.82,1.15)
   length=rng.uniform(.032,.046);width=rng.uniform(.020,.027);dep=rng.uniform(.011,.018)
   center+=no*rng.uniform(.001,.007)
   bend=rng.uniform(-.005,.005);lean=rng.uniform(-.005,.005)
   base=len(verts);tone=rng.randrange(len(tones));phase=rng.random()*T
   for f,d in ring:
    mid=center+along*(length*f)+cross*(bend*f*f)+no*(lean*f)
    for j in range(n):
     u=T*j/n; rough=1+.047*sin(3*u+phase+f*1.5)+.02*cos(5*u-.7*f)
     verts.append(tuple(mid+cross*(width*d*cos(u)*rough)+no*(dep*d*sin(u)*rough)))
   mount.append(tuple(no))
   faces.extend([tuple(x+base for x in r) for r in temp])
   ci.extend([tone]*len(temp))
 grain=mesh('Rice • fitted curved grains',verts,faces,None,'Head',recalc=False)
 for m in tones:grain.data.materials.append(m)
 grain.data.polygons.foreach_set('material_index',ci)
 # Blend split normals toward the true tangent field of the rice mound.
 # This avoids a dark rim around every single grain at LED viewing distance.
 import numpy as np
 arr=np.empty(len(verts)*3,'f')
 grain.data.vertices.foreach_get('normal',arr);arr=arr.reshape(-1,3)
 pole=np.repeat(np.asarray(mount,'f'),len(ring)*n,axis=0)
 dot=np.sum(arr*pole,axis=1)
 w=(.47 if LOW else .20)*np.clip(1+dot*1.06,0,1)
 tmp=arr+pole*w[:,None];tmp/=np.maximum(np.linalg.norm(tmp,axis=1,keepdims=True),1e-5)
 grain.data.normals_split_custom_set_from_vertices(tmp.tolist())
 grain['grain_count']=len(ci)//len(temp)
 # Allow the crown to nod without dragging the hidden side grains through
 # the upper arms. One weight per grain preserves its shape.
 import arms25
 for obj,stride in [(core,dense(96)),(grain,len(ring)*n)]:
  BIND.pop(obj.name,None);arms25.SKIN.append(obj)
  vg=[obj.vertex_groups.new(name=n) for n in ['Body','Head']]
  for i in range(0,len(obj.data.vertices),stride):
   p=obj.data.vertices[i+stride//2].co
   h=sstep((p.z-1.205-(.051*abs(p.x/.564) if obj==grain else .05))/.172)
   indices=list(range(i,i+stride))
   if h<1:vg[0].add(indices,1-h,'REPLACE')
   if h>0:vg[1].add(indices,h,'REPLACE')
 print('grain coverage:',grain['grain_count'])
def nori():
 group('02   •   Nori')
 ma=tintmat('Nori • roasted',.36)
 def make(i,j):
  u,v=i/40,j/23
  z=1.125+.172*v
  x=(u*2-1)*(.224-.014*v-.038*(v**14)-.073*(1-v)**5)
  p=x*106;q=z*98
  w=(.32*sin(p*.9+sin(q))+.2*sin(q*1.4+p*.48)+.13*cos(p*1.7-q*1.9)+.22*cos(p*3+q*.9)+.16*sin(q*3.2))
  k=.63+.49*w
  y=front(x,z)-.032-.008*w-.036*(1-sstep((z-1.159)/.052))
  if '--finish' in sys.argv:
   # Keep the roasted sheet just ahead of the rolled collar on both sides.
   # Front turns toward the rice above the neckline.
   h=sstep((1.256-z)/.059)
   y=mix(y,-.459+.032*x*x-.003*w,h)
   k*=.79
  return (x,y,z),(.026*k,.033*k,.007*k,1)
 rows=[[make(i,j) for i in range(41)] for j in range(24)]
 o=grid('Nori • curved bib',[[p[0] for p in r] for r in rows],ma,'Head',False,False)
 colors(o,[p[1] for r in rows for p in r]);solid(o,.005,0)
def brim():
 group('03   •   Top hat')
 pivot=V((.161,0,1.881))
 q=qaxis(Y,radians(22))
 hat=empty('headdress_top_hat',pivot,'Hat')
 def add(n,pro,m,sy=.94,seg=96):
  if '--finish' in sys.argv and not LOW and n.startswith(('Crown','Brim')):
   pro=[tuple(p) for p in sample(pro,3)]
   seg*=2
  o=lathe(n,pivot,pro,m,None,q,seg,sy,caps=pro[0]!=pro[-1] and pro[0][0]<.01)
  return under(o,hat)
 # Closed wall with a real opening and lining underneath
 add('Crown • molded felt',[(.006,.203),(.166,.204),(.208,.202),(.232,.194),(.241,.18),(.245,.154),(.25,.012),(.252,-.004),(.263,-.009),(.271,.002),(.272,.022),(.268,.147),(.263,.191),(.255,.212),(.243,.224),(.223,.232),(.18,.236),(.006,.236)],Felt)
 add('Brim • turned edge',[(.246,-.018),(.27,-.022),(.324,-.026),(.36,-.018),(.385,-.005),(.398,.01),(.405,.025),(.404,.035),(.398,.041),(.390,.042),(.379,.034),(.359,.018),(.326,.006),(.28,.006),(.249,.012),(.243,.003),(.246,-.018)],Felt,seg=116).modifiers.clear()
 add('Sweatband',[(.242,-.017),(.246,-.018),(.247,.042),(.24,.044),(.239,.024),(.242,-.017)],Velvet)
 add('Ribbon • satin gold',[(.27,.012),(.276,.012),(.276,.018),(.274,.083),(.273,.089),(.269,.09)],Gold)
 for h in [.017,.084]:
  add('Ribbon • welt',[(.275+.003*cos(a*T/8)-(h-.017)*.027,h+.003*sin(a*T/8)) for a in range(9)],Trim,seg=88)
 for a in [.81]:
  clip=q@qaxis(Z,a)
  c=pivot+q@V((.279*sin(a),-.279*cos(a)*.94,.05))
  under(box('Ribbon • keeper',c,(.047,.022,.096),Gold,None,.009,clip),hat)
  for j in [1,2]:
   a2=a+.145+.066*(j-1)
   under(button('Ribbon • stud',pivot+q@V((.277*sin(a2),-.277*cos(a2)*.94,.05)),.008,.009,Trim,None,q@V((sin(a2),-cos(a2),0))),hat)
