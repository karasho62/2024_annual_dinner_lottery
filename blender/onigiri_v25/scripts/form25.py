"""Shared parametric topology and physically based material library."""
import bpy, bmesh, sys, math, os, random, json, time, shutil
from math import sin,cos,tan,atan2,pi,sqrt,acos,exp,floor,radians,atan
from mathutils import Vector as V,Matrix as M,Quaternion as Q,Euler
from pathlib import Path
P=Path(__file__).resolve().parent.parent
SC=bpy.context.scene
LOW='--low' in sys.argv
FAST='--fast' in sys.argv
T=2*pi
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
O=V((0,0,0))
def clamp(x,a=0,b=1):return max(a,min(x,b))
def mix(a,b,t):return a*(1-t)+b*t
def sstep(t):
 t=clamp(t);return t*t*(3-2*t)
def sp(x,p):return math.copysign(abs(x)**p,x)
def qaxis(a,theta):return Q(V(a),theta)
def rot(a,b):return V(a).rotation_difference(V(b))
def dense(n):return max(6,round(n*.55)) if LOW else n
def interp(arr,t):
 i=max(0,min(len(arr)-2,int(t)))
 a,b,c,d=arr[max(i-1,0)],arr[i],arr[i+1],arr[min(i+2,len(arr)-1)]
 f=clamp(t-i)
 return b+0.5*f*((c-a)+f*((2*a-5*b+4*c-d)+f*(3*(b-c)+d-a)))
def sample(arr,n=4):
 a=[V(q) for q in arr];return [interp(a,i/n) for i in range(n*(len(arr)-1)+1)]
def ramp(keys,t):
 for (x,a),(y,b) in zip(keys,keys[1:]):
  if t<=y:return mix(a,b,clamp((t-x)/(y-x)))
 return keys[-1][-1]
def rgb(h):
 if not isinstance(h,str):return tuple(h)
 c=[int(h[i:i+2],16)/255 for i in [0,2,4]]
 return tuple(k/12.92 if k<=.04045 else ((k+.055)/1.055)**2.4 for k in c)
def mat(n,h,r=.4,metal=0,noise=0,depth=.0003,sheen=0,sss=0,coat=0,emit=0):
 m=bpy.data.materials.new(n);m.use_nodes=True
 color=(*rgb(h),1)
 m.diffuse_color=color;m.roughness=r;m.metallic=metal
 nt=m.node_tree;bs=nt.nodes.get('Principled BSDF')
 for k,v in {'Base Color':color,'Roughness':r,'Metallic':metal,'Sheen Weight':sheen,'Subsurface Weight':sss,'Coat Weight':coat,'Coat Roughness':.17,'Subsurface Scale':.007,'Emission Color':color,'Emission Strength':emit}.items():
  bs.inputs[k].default_value=v
 if h in ['141416','0e1013','1b1c1d','121317','100b0c','0d0907','3b050d']:
  bs.inputs['Specular IOR Level'].default_value=.155 if h=='1b1c1d' else .09
  bs.inputs['Sheen Weight'].default_value=sheen*.2
 if not LOW and n.startswith(('10 •','16 •')):
  oc=nt.nodes.new('ShaderNodeAmbientOcclusion');oc.location=(-285,365);oc.samples=3
  oc.inputs['Distance'].default_value=.155 if h=='fffaf4' else .237
  oc.inputs['Color'].default_value=color if h!='faf7f3' else (*rgb('eee8e2'),1)
  mixer=nt.nodes.new('ShaderNodeMixRGB');mixer.location=(-110,280)
  mixer.inputs[0].default_value=.74 if h=='fffaf4' else .66;mixer.inputs[1].default_value=color
  nt.links.new(oc.outputs[0],mixer.inputs[2]);nt.links.new(mixer.outputs[0],bs.inputs['Base Color'])
 if noise and not LOW:
  tex=nt.nodes.new('ShaderNodeTexNoise');tex.location=(-630,-155);tex.inputs['Scale'].default_value=noise
  tex.inputs['Detail'].default_value=2.7;tex.inputs['Roughness'].default_value=.69
  coord=nt.nodes.new('ShaderNodeTexCoord');coord.location=(-870,-180)
  nt.links.new(coord.outputs['Object'],tex.inputs[0])
  bump=nt.nodes.new('ShaderNodeBump');bump.location=(-320,-110);bump.inputs['Strength'].default_value=.44;bump.inputs['Distance'].default_value=depth
  nt.links.new(tex.outputs['Fac'],bump.inputs['Height']);nt.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
 return m
def tintmat(n,r=.4,metal=0,alpha=False,coat=0):
 m=mat(n,'ffffff',r,metal,coat=coat);nt=m.node_tree;bs=nt.nodes.get('Principled BSDF')
 vc=nt.nodes.new('ShaderNodeVertexColor');vc.layer_name='Tint';vc.location=(-320,300)
 nt.links.new(vc.outputs[0],bs.inputs['Base Color'])
 if alpha:nt.links.new(vc.outputs[1],bs.inputs['Alpha']);m.surface_render_method='DITHERED'
 return m
def colors(o,col):
 attr=o.data.color_attributes.new(name='Tint',type='FLOAT_COLOR',domain='POINT')
 import numpy as np
 attr.data.foreach_set('color',np.asarray(col,dtype='f').ravel())
 o.data.color_attributes.active_color=attr
def group(name):
 global coll
 coll=bpy.data.collections.get(name) or bpy.data.collections.new(name)
 if not SC.collection.children.get(name):SC.collection.children.link(coll)
 return coll
coll=SC.collection
BIND={}; G={}
def bind(o,bone='Body'):
 if bone:BIND[o.name]=bone
 return o
def link(n,dat,bone='Body'):
 o=bpy.data.objects.new(n,dat);coll.objects.link(o);return bind(o,bone)
def empty(n,c=(0,0,0),bone='Body'):
 o=link(n,None,bone);o.empty_display_type='PLAIN_AXES';o.empty_display_size=.02;o.location=c;G[n]=o
 return o
def under(o,parent):
 BIND.pop(o.name,None);o.parent=parent;o.matrix_parent_inverse=parent.matrix_basis.inverted()
 return o
def mesh(n,verts,faces,material=None,bone='Body',smooth=True,recalc=True):
 data=bpy.data.meshes.new(n);data.from_pydata(verts,[],faces);data.update()
 if recalc:
  bm=bmesh.new();bm.from_mesh(data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(data);bm.free()
 if smooth:data.polygons.foreach_set('use_smooth',[True]*len(data.polygons))
 if material:data.materials.append(material)
 return link(n,data,bone)
def tile(rows,cols,wrap=True,caps=False):
 faces=[(i*cols+j,i*cols+(j+1)%cols,(i+1)*cols+(j+1)%cols,(i+1)*cols+j) for i in range(rows-1) for j in range(cols-int(not wrap))]
 if caps:faces.extend([tuple(reversed(range(cols))),tuple(range((rows-1)*cols,rows*cols))])
 return faces
def grid(n,rr,ma,bone='Body',wrap=True,caps=True,**kw):
 return mesh(n,[v for r in rr for v in r],tile(len(rr),len(rr[0]),wrap,caps),ma,bone,**kw)
def ridges(n,fun,count,ma,bone='Body',steps=48,**kw):
 return grid(n,[[fun(i,j*T/steps) for j in range(steps)] for i in range(count)],ma,bone,**kw)
def bevel(o,e=.003,count=3,angle=.65):
 a=o.modifiers.new('Rolled edge','BEVEL');a.width=e;a.segments=count if not LOW else min(2,count);a.limit_method='ANGLE';a.angle_limit=angle
 a.harden_normals=True
 b=o.modifiers.new('Tailored normals','WEIGHTED_NORMAL');b.keep_sharp=True
 return o
def solid(o,t=.006,e=.002):
 a=o.modifiers.new('Thickness','SOLIDIFY');a.thickness=t;a.offset=0
 if e:bevel(o,e)
 return o
def sub(o,n=1):
 if n:
  m=o.modifiers.new('Surface polish','SUBSURF');m.levels=n;m.render_levels=n
 return o
def orb(n,c,r,ma,bone='Body',q=None,seg=36,gamma=1):
 N=dense(seg);K=N//2
 def f(i,a):
  t=pi*((i+.016)/(K+.032)-.5)
  return (r[0]*sp(cos(a),gamma)*sp(cos(t),gamma),r[1]*sp(sin(a),gamma)*sp(cos(t),gamma),r[2]*sp(sin(t),gamma))
 o=ridges(n,f,K+1,ma,bone,N,recalc=False)
 o.location=c
 if q is not None:o.rotation_mode='QUATERNION';o.rotation_quaternion=q
 return o
def box(n,c,d,m,bone='Body',e=.008,q=None):
 v=[(x*d[0]/2,y*d[1]/2,z*d[2]/2) for z in [-1,1] for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
 o=mesh(n,v,tile(2,4,True,True),m,bone,False);o.location=c
 if q is not None:o.rotation_mode='QUATERNION';o.rotation_quaternion=q
 return bevel(o,e,5) if e else o
def lathe(n,c,profile,m,bone='Body',q=None,seg=64,sy=1,caps=True):
 o=ridges(n,lambda i,a:(profile[i][0]*cos(a),sy*profile[i][0]*sin(a),profile[i][1]),len(profile),m,bone,dense(seg),caps=caps)
 o.location=c
 if q is not None:o.rotation_mode='QUATERNION';o.rotation_quaternion=q
 return o
def button(n,c,rad,th,m,bone='Body',normal=-Y):
 profile=[(rad*.82,-th/2),(rad*.97,-th*.41),(rad,-th*.22),(rad,th*.29),(rad*.93,th*.45),(rad*.74,th*.51),(rad*.22,th*.56)]
 return lathe(n,c,profile,m,bone,rot(Z,normal),32)
def tube(n,points,r,m,bone='Body',samp=4,N=12,axis=None,aspect=1):
 ps=sample(points,samp) if samp>1 else [V(p) for p in points]
 rr=[];u=V(axis) if axis is not None else None
 for i,p in enumerate(ps):
  t=(ps[min(i+1,len(ps)-1)]-ps[max(0,i-1)]).normalized()
  if u is None:u=t.orthogonal().normalized()
  v=t.cross(u).normalized();u=v.cross(t).normalized()
  rad=r if type(r) in (float,int) else ramp(r,i/(len(ps)-1))
  rr.append([p+rad*(u*cos(a*T/N)+v*aspect*sin(a*T/N)) for a in range(N)])
 return grid(n,rr,m,bone)
def mats():
 global Coal,Felt,Silk,Velvet,Gold,Trim,Bow,Leather,Snow,Glove,Button,Ink,Rice,Red,White,Twill
 Coal=mat('01 • Midnight barathea','141416',.61,noise=740,depth=.00047,sheen=.075)
 Felt=mat('02 • Felt','0e1013',.73,noise=395,depth=.00085,sheen=.08)
 Silk=mat('03 • Lapel satin','1b1c1d',.46,noise=860,depth=.0004,sheen=.065)
 Velvet=mat('04 • Tailored shorts','121317',.68,noise=640,depth=.00045,sheen=.044)
 Gold=mat('05 • Antique champagne','dfac5f',.3,.77,noise=1400,depth=.00008,coat=.075)
 Trim=mat('06 • Gilt binding','ffd486',.29,.72)
 Bow=mat('07 • Silk champagne','dda75c',.37,.43,noise=970,depth=.00022,sheen=.14)
 Leather=mat('08 • Pine leather','1e382c',.47,noise=520,depth=.0005,coat=.09)
 Snow=mat('09 • Porcelain rubber','eee9dd',.51,noise=780)
 Glove=mat('10 • Ivory glove','fffaf4',.415,noise=670,depth=.0005,sheen=.05,sss=.025)
 Button=mat('11 • Jet button','0e0b0d',.31,coat=.19)
 Ink=mat('12 • Eyeliner','100b0c',.53)
 Rice=mat('13 • Rice pillow','ede5d6',.4,sss=.19)
 Red=mat('14 • Coral','d32f49',.35)
 White=mat('15 • Catchlights','fffdf2',.27,emit=.72)
 Twill=mat('16 • Shirt','ebe4df' if LOW else 'faf7f3',.55,noise=740,sheen=.05)
mats()
