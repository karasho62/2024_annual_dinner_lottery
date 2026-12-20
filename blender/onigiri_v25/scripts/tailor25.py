"""Individually cut jacket panels, velvet lapels and a ruched bow."""
from form25 import *
def size(t):
 return .546+.016*cos(t*pi*1.7)+.041*t**2+.009*sin(pi*t),.416+.031*sin(pi*t)+.031*t**3
def pos(a,t):
 x,y=size(t);k=2.72
 u,v=sin(a),cos(a)
 w=(abs(u)**k+abs(v)**k)**(-1/k)
 return V((x*w*u,-y*w*v,.382+.781*t+(.121+.026*t)*abs(u)**1.33+.042*max(-v,0)**4+.008*t))
def jp(x,z,ofs=0):
 t=clamp((z-.383)/.79)
 for i in range(3):
  w,d=size(t)
  c=min(abs(x/w),.998)
  b=(1-c**2.72)**(1/2.72)
  a=atan2(c,b)
  t=clamp(t+(z-pos(a,t).z)/.79)
 return V((x,-d*b-ofs,z))
def jacket():
 group('06   •   Evening dress')
 # Interior shirt shell under the open jacket
 def shirt(i,a):
  k=i/13;z=.545+.621*k
  return (.475*sp(sin(a),.74),-(.406+.019*sin(k*2.72)+.019*k**7)*sp(cos(a),.74),z)
 ridges('Cotton • plastron',shirt,14,Twill,'Body',dense(80))
 for s in [-1,1]:
  path=[(s*.035,-.401-.019*sin(k*2.72)-.019*k**7-.006,.545+.621*k) for k in [j/12 for j in range(13)]]
  tube('Shirt • pin tuck',path,.00165,Twill,samp=1,N=7)
 for z in [.64,.832,1.007]:
  p=V((0,-.411-.019*sin((z-.5)/.666*2.72),z))
  button('Jet • border',p,.024,.012,Ink)
  button('Jet • inlay',p-Y*.006,.018,.008,Button)
  for dx in [-.005,.005]:
   button('Thread',p-Y*.009+dx*X,.0023,.004,Velvet)
 ridges('Cummerbund',lambda i,a:((.353+.096*i/3)*sp(sin(a),.72),-.421*sp(cos(a),.72),.333+.23*i/3+.048*abs(sin(a))**2),4,Velvet,'Body',dense(72))
 tube('Cummerbund • fold',[(.198*sin(a*.86),-.423+.018*abs(a)**2,.523) for a in [-1,-.5,0,.5,1]],.002,Ink)
 def gap(t):
  return ramp([(0,.197),(.05,.178),(.25,.125),(.32,.124),(.43,.137),(.65,.19),(.81,.229),(1,.256)],t)
 num=32 if LOW else 68;rows=21 if LOW else 43
 def edge(t):
  w,d=size(t);f=gap(t)/w
  return atan2(f,(1-f**2.72)**(1/2.72))
 for s in [-1,1]:
  rr=[]
  for i in range(rows):
   r=[];t=i/(rows-1)
   for j in range(num+1):
    u=j/num
    a=mix(edge(t),pi,u)
    p=pos(a,t);p.x*=s
    if u>.96:p.x+=s*.022*(1-sstep(t/.19))*((u-.96)/.04)**2
    p.z+=.006*cos(u*7)*t-.034*t**8
    r.append(p)
   rr.append(r)
  panel=grid('Frock • L' if s>0 else 'Frock • R',rr,Coal,'Body',False,False)
  solid(panel,.017,.004)
  tube('Frock • hem',[p-Z*.002 for p in rr[0]],.0074,Gold,samp=1,N=dense(18))
  path=[r[0]-Y*.01 for r in rr if r[0].z<.836]
  path += [jp(s*.221,.933,.015),jp(s*.308,1.032,.017)]
  tube('Frock • piping',[p for p in path if p.z<.74]+[jp(s*.135,.731,.033)],.0072,Trim,samp=2,N=dense(16))
  # Notched lapel, both slopes curve over the breast
  peak=[(.304,1.192),(.331,1.105),(.264,1.075),(.309,1.031),(.245,.989),(.167,.803),(.133,.731)]
  outside=[(.449,1.202),(.425,1.159),(.404,1.126),(.393,1.088),(.33,1.002),(.217,.838),(.136,.731)]
  inside=[(.303,1.192),(.334,1.103),(.265,1.075),(.308,1.032),(.243,.953),(.174,.801),(.135,.731)]
  # Pinned notches. Soft face curves from inner edge to sleeve line
  rr=[]
  for i,(p,q) in enumerate(zip(inside,outside)):
   row=[]
   for j in range(13):
    k=j/12;x=mix(p[0],q[0],k);z=mix(p[1],q[1],k)
    row.append(jp(s*x,z,.018+.008*sin(pi*k)))
   rr.append(row)
  solid(grid('Satin • peak lapel',rr,Silk,'Body',False,False),.009,.002)
  tube('Satin • gold return',[r[0]-Y*.005 for r in rr],.0075,Trim,samp=1,N=14)
  for r in rr[:4]:orb('Satin • mitre',r[0]-Y*.005,(.0075,)*3,Trim,seg=14)
  def pocket(x,z,w,h):
   rows=[]
   for t in (0,.13,.8,1):
    rows.append([jp(s*(x+w*(k-.5)),z+h*t+.024*(k-.5),.021+.003*sin(t*pi)) for k in (0,.03,.25,.5,.75,.97,1)])
   solid(grid('Welt pocket',rows,Coal,'Body',False,False),.013,.003)
   tube('Welt pocket • lip',rows[-1],.002,Silk,samp=1,N=8)
  pocket(.385,.602,.225,.061)
  if s==1:pocket(.389,.935,.161,.035)
  seam=[pos(2.34,t/12) for t in range(13)]
  tube('Princess seam',[(s*p.x,p.y+.008,p.z) for p in seam],.0023,Velvet,samp=1,N=7)
 for z in [.603,.764]:
  p=jp(-.18,z,.016)
  button('Livery • rim',p,.024,.014,Trim)
  button('Livery • coin',p-Y*.006,.021,.01,Gold)
  tube('Buttonhole',[jp(.17,z,.01),jp(.218,z,.01)],.004,Ink,samp=1,N=8)
 tube('Center back',[(0,pos(pi,j/15).y+.008,pos(pi,j/15).z) for j in range(3,16)],.0028,Velvet,samp=1,N=8)
 # Shawl collar extends over the natural shoulder and rolls behind the neck
 k=dense(104)
 rr=[]
 for j in range(7):
  row=[]
  for i in range(k):
   a=i*T/k;t=j/6
   p=pos(a,1)
   p.z+=.066*(t-.68)-.024*abs(sin(a))+.007*abs(cos(a))**3
   fac=1.022+.014*sin(pi*t)-.058*t-.096*(max(0,cos(a))**26)
   p.x*=fac;p.y*=fac
   row.append(p)
  rr.append(row)
 solid(grid('Rolled collar',rr,Silk,'Body',True,False),.017,.004)
 bow()
def bow():
 group('07   •   Silk bow')
 for s in [-1,1]:
  # Raised edges and the inward crease formed by the center knot
  def point(i,a):
   t=[.008,.047,.137,.29,.46,.63,.79,.9,.963,.989,.998][i]
   edge=[.82,.91,1,1,1,1,.995,.98,.9,.71,.23][i]
   w=sin(a)
   x=s*(.023+.157*t)
   z=1.097+.007*t+(.041+.065*t**.75)*sp(w,.72)*edge
   pinch=.027*exp(-((w+.075*t)/.36)**2)*sin(pi*t)**.68
   y=-.477-(.046+.007*t-pinch+.009*sin(pi*t)*sin(2*a))*sp(cos(a),.73)*edge+.009*t*t
   return x,y,z
  sub(ridges('Butterfly • pleats',point,11,Bow,'Body',dense(40)),0 if LOW else 1)
 orb('Butterfly • knot',(0,-.496,1.098),(.041,.045,.051),Bow,gamma=.49)
