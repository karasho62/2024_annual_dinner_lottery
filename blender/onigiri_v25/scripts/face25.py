"""Curved facial features. Facial roots intentionally have local pivots."""
from form25 import *
from rice25 import front
ALT=[]
def root(n,c,alt=False):
 if alt:ALT.append(n)
 return empty(n,c,'Head')
def hide(n,h=True):
 o=bpy.data.objects.get(n)
 if o:
  for item in [o,*o.children_recursive]:
   item.hide_render=h;item.hide_viewport=h
def eyes():
 group('04   •   Eyes')
 flash=mat('Eyes • claret','9b3724',.28)
 iris=tintmat('Eyes • coffee crystal',.27,coat=.13)
 iris.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.13
 brow=mat('Brows • charcoal','0d0907',.59)
 blush=tintmat('Facial tint',.7,alpha=True)
 blush.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=0
 pink=mat('Blush • markings','f87c7e',.57)
 for t,s in [('L',1),('R',-1)]:
  n='eye_'+t;cx=s*.20;cz=1.502
  c=V((cx,front(cx,cz)-.019,cz))
  r=root(n,c)
  def pt(u,v,f=0):
   x=cx+.0675*u;z=cz+.081*v
   return V((x,front(x,z)-.027-.022*sqrt(max(0,1-u*u-v*v))-f,z))
  values=[]
  def surf(i,a):
   # Lens surface over the changing curvature of the face
   k=sin(pi/2*(i+1)/16);u=k*cos(a);v=-k*sin(a)
   p=pt(u,v,.004)
   d=sqrt((u+.025)**2+(v-.08)**2)
   power=exp(-((d-.77)/.21)**2)*sstep((-v-.035)*1.35)
   gleam=power*exp(-((v+.69)**2+.6*u**2)/.11)
   values.append((.002+power*.036+gleam*.11,.00065+power*.002+gleam*.023,.0015+power*.009+gleam*.009,1))
   return p
  N=dense(60)
  verts=[surf(i,T*j/N) for i in range(16) for j in range(N)]
  faces=tile(16,N,True,False)
  center=len(verts);verts.append(pt(0,0,.004));values.append((.002,.00065,.0015,1))
  faces.extend((j,center,(j+1)%N) for j in range(N))
  offset=len(verts)
  for i in range(1,9):
   k=cos(i*pi/18)
   for j in range(N):
    a=T*j/N;u,v=k*cos(a),-k*sin(a)
    verts.append(pt(u,v,-.037*sqrt(1-k*k)))
    values.append((.001,.0007,.001,1))
  for i in range(8):
   a=(15*N if i==0 else offset+(i-1)*N);b=offset+i*N
   faces.extend((a+j,a+(j+1)%N,b+(j+1)%N,b+j) for j in range(N))
  faces.append(tuple(range(len(verts)-N,len(verts))))
  lens=mesh('Iris.'+t,verts,faces,iris,None)
  colors(lens,values);under(lens,r)
  for u,v,w in [(-.245,.43,.0147),(.205,-.25,.0054)]:
   under(orb('Reflection.'+t,pt(u,v,.012),(w,.005,w*1.12),White,None,seg=22),r).visible_shadow=False
  b=root('brow_'+t,(s*.20,front(.20,1.66)-.041,1.66))
  ps=[(.143,1.663),(.156,1.674),(.178,1.68),(.202,1.677),(.222,1.667),(.24,1.653),(.249,1.649)]
  under(tube('Brow.'+t,[(x*s,front(x,z)-.025,z) for x,z in ps],[(0,.002),(.065,.011),(.16,.016),(.39,.0165),(.85,.012),(.95,.009),(1,.001)],brow,None,5,dense(20),Y),b)
  r=root('blush_'+t,(.291*s,front(.291,1.392)-.03,1.392))
  values=[]
  def cheek(i,a):
   d=.001+.999*i/10;x=s*.291+cos(a)*d*.117;z=1.393-sin(a)*d*.081
   values.append((1,.17,.214,.92*(1-sstep((d-.04)/.96))))
   return x,front(x,z)-.040,z
  patch=ridges('Cheek.'+t,cheek,11,blush,None,dense(48),caps=False,recalc=False)
  colors(patch,values);under(patch,r)
  for j in range(4):
   x=s*.291+.0215*(j-1.5)
   ps=[(x+u*.010,front(x+u*.010,1.393+u*.016)-.041,1.393+u*.016) for u in [-1,0,1]]
   under(tube('Paint.'+t,ps,[(0,.0008),(.07,.0026),(.93,.0026),(1,.0007)],pink,None,6,7),r)
  for variant in ['closed','alt_surprised','alt_cry','alt_money','alt_heart','starry']:
   rt=root(n+'_'+variant,c,True)
   def arc(ps,w,m,sp=3):
    under(tube(variant+'.'+t,[(cx+x,front(cx+x,cz+z)-.049,cz+z) for x,z in ps],w,m,None,sp,10,Y),rt)
   if variant in ['closed','alt_cry']:
    f=-1 if variant=='alt_cry' else 1
    arc([(.062*i,f*(.012-.032*i*i)) for i in [-1,-.5,0,.5,1]],[(0,.002),(.07,.009),(.5,.012),(.93,.009),(1,.002)],Ink)
    if f<0:
     under(orb('Teardrop',c+V((.034*s,-.041,-.048)),(.018,.014,.039),mat('Tear.'+t,'86d4ff',.14,coat=.44),None,seg=20),rt)
   elif variant=='alt_surprised':
    under(orb('Wonder',c,(.034,.037,.04),Ink,None,seg=24),rt)
    under(orb('Catch',c+V((-.009,-.032,.014)),(.009,.006,.009),White,None,seg=16),rt)
   elif variant=='alt_money':
    arc([(.04,.037),(0,.05),(-.037,.031),(0,0),(.037,-.028),(0,-.05),(-.04,-.04)],.012,Gold)
    arc([(0,.075),(0,-.075)],.007,Gold)
   else:
    def symbol(a):
     if variant=='starry':
      f=.078 if a%2==0 else .038
      return f*sin(a*pi/5),f*cos(a*pi/5)
     a=a*T/32;return .0046*16*sin(a)**3,.0044*(13*cos(a)-5*cos(2*a)-2*cos(3*a)-cos(4*a))
    num=10 if variant=='starry' else 32
    vs=[V((cx+x,front(cx+x,cz+z)-.046,cz+z)) for x,z in map(symbol,range(num))]
    faces=[(i,(i+1)%num,num) for i in range(num)]
    sym=mesh('Emote.'+t,vs+[c-.048*Y],faces,Trim if variant=='starry' else Red,None)
    under(solid(sym,.01,0 if variant=='alt_heart' else .002),rt)
def mouth():
 group('05   •   Visemes')
 dark=mat('Mouth • mulberry','3b050d',.64)
 pink=mat('Tongue • rose','f57b87',.51,sss=.1)
 # The side camera used to see daylight behind the smile. Fit a shallow
 # curved rice bed into the mound and seat the lip on that same profile.
 seat='--seat' in sys.argv
 def depth(x,z):
  return -.408+1.18*(z-1.382)**2+.38*(x-.007)**2+.054*(z-1.382)
 if seat:
  satin=mat('Rice • lip bed','fffaf5',.30,sss=.19,coat=.12)
  def mount(i,a):
   f=.012+.988*i/11
   x=.007+.143*cos(a)*f;z=1.382-.102*sin(a)*f
   y=depth(x,z)+.053*sstep((f-.515)/.485)
   return V((x,y,z))
  ridges('Rice • smile seat',mount,12,satin,'Head',40)
 c=V((.007,-.408 if seat else -.429,1.382));r=root('mouth_open',c)
 def f(u,v,key,tongue):
  a=u*pi/2*(.56 if tongue else 1)
  x=.007+(.049 if key==1 else .089)*sin(a)
  if key==1: top,bottom=1.383+.061*cos(a),1.383-.061*cos(a)
  elif key==2:top,bottom=1.342+.06*cos(a),1.342+.026*cos(a)
  else:top,bottom=1.405+.007*cos(a)+.018*sin(a)**4-.021*sin(a)**24,1.405-.069*cos(a)**.93
  if tongue:top=bottom+(top-bottom)*(.474*cos(u*pi/2)**.87)
  z=mix(bottom,top,v)
  y=(depth(x,z)-.006 if seat else front(x,z)-.038)-(.002+.003*cos(a)*sin(v*pi) if tongue else 0)
  return x,y,z
 for tongue in [False,True]:
  coords=[(i/20*.999,j/7) for j in range(8) for i in range(-20,21)]
  wrap=seat and '--rim' in sys.argv
  faces=tile(8,41,False)
  def shell(key):
   vs=[V(f(u,v,key,tongue)) for u,v in coords]
   if wrap:vs+=[p+Y*(.006 if tongue else .015) for p in vs]
   return vs
  if wrap:
   off=len(coords)
   ring=list(range(41))+[41*j+40 for j in range(1,8)]+list(range(326,286,-1))+[j*41 for j in range(6,0,-1)]
   faces=faces+[tuple(k+off for k in reversed(face)) for face in faces]+[(a,b,b+off,a+off) for a,b in zip(ring,ring[1:]+ring[:1])]
  o=mesh('mouth_tongue' if tongue else 'mouth_cavity',shell(0),faces,pink if tongue else dark,None,recalc=wrap)
  under(o,r);o.shape_key_add(name='Basis')
  for i,k in enumerate(['Round','Sad']):
   sh=o.shape_key_add(name=k,from_mix=False);sh.value=0
   for p,v in zip(sh.data,shell(i+1)):p.co=v
 for name,ps in [('closed',[(-.062,.012),(-.04,-.003),(0,-.01),(.04,-.003),(.062,.012)]),('pout',[(-.045,0),(-.026,-.006),(0,.012),(.026,-.006),(.045,0)]),('alt_cry_wavy',[(-.071,-.017),(-.043,.011),(0,-.003),(.043,.011),(.071,-.017)]),('alt_feast_drool',[(-.07,.023),(-.027,-.004),(.027,-.004),(.07,.023)])]:
  r=root('mouth_'+name,c,True)
  under(tube('Lip.'+name,[(x,depth(x,1.382+z)-.003 if seat else -.437,1.382+z) for x,z in ps],[(0,.002),(.08,.007),(.5,.009),(.92,.007),(1,.002)],dark,None,5),r)
  if 'feast' in name:under(orb('Gleam',(.045,-.417 if seat else -.442,1.36),(.012,.009,.024),mat('Glisten','a5e5fe',.21),None,seg=22),r)
