"""Draw the actual evaluated control cage and rig from a reopened authoring file.
All diagnostics operate in memory only. X-ray guides project bone origins into
the orthographic camera, connecting anatomical pivots (not short stick tails).
"""
import sys,math,bpy,os,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.argv+=['--imported']
from review25 import *
setup()
def inspect():
 a=rig.animation_data
 assert a.action.name.startswith('00')
 info=dict(version=rig['version'],file=bpy.data.filepath,fps=sc.render.fps,frames=sc.frame_end,actions={k.name:[float(o) for o in k.frame_range] for k in bpy.data.actions},cameras=[k.name for k in bpy.data.cameras],objects=len(sc.objects),bones={b.name:b.parent.name if b.parent else '' for b in rig.pose.bones},materials=[m.name for m in bpy.data.materials],maps=[(k.name,list(k.size),bool(k.packed_file)) for k in bpy.data.images if k.source=='FILE'],markers={k.name:k.frame for k in sc.timeline_markers})
 assert len(info['bones'])==40 and len(info['actions'])==50 and info['frames']==678
 assert all(d[2] for d in info['maps'] if d[1][0])
 drivers=[]
 for g in (bpy.data.objects,bpy.data.shape_keys):
  for k in g:
   x=k.animation_data
   if x:drivers.extend((k.name,d.data_path) for d in x.drivers if not d.driver.is_valid)
 info['invalid_drivers']=drivers
 (out/'audit.json').write_text(json.dumps(info,ensure_ascii=False,indent=1),'utf8')
 print('AIMC audit',info['version'],len(drivers),len(info['maps']))
 assert not drivers
inspect()
if '--audit' in sys.argv:sys.exit(0)
def diagnostic():
 workbench()
 sc.display.shading.show_shadows=False
 sc.display.shading.show_cavity=True
 sc.display.shading.color_type='OBJECT'
 sc.display.shading.show_specular_highlight=False
 sc.view_settings.view_transform='Standard';sc.view_settings.look='None'
 sc.world.color=(.034,.052,.062)
 bpy.data.objects['Ground • pearl'].hide_render=True
 for o in sc.objects:o.color=(.48,.51,.53,1)
def curves(name,segments,size,rgb):
 c=bpy.data.curves.new(name,'CURVE')
 c.dimensions='3D';c.bevel_depth=size;c.bevel_resolution=1
 o=bpy.data.objects.new(name,c)
 sc.collection.objects.link(o);o.color=(*rgb,1)
 for a,b in segments:
  s=c.splines.new('POLY');s.points.add(1)
  s.points[0].co=(*a,1);s.points[1].co=(*b,1)
 return o
def lines():
 diagnostic();action('arm_both_heart_hollow')
 for t in 'LR':
  for part in ('Sleeve.','Glove.'):
   o=bpy.data.objects[part+t]
   for m in o.modifiers:
    if m.type=='SUBSURF':m.show_viewport=False;m.show_render=False
   g=bpy.context.evaluated_depsgraph_get();g.update()
   k=o.evaluated_get(g);me=k.data
   pts=[k.matrix_world@(v.co+v.normal*.001) for v in me.vertices]
   curves('edges.'+o.name,[(pts[e.vertices[0]],pts[e.vertices[1]]) for e in me.edges],.00085,(.005,.102,.12) if part.startswith('G') else (.18,.04,.01))
 view(0,.883,1.72,1760,800,0,0,-.32);photo('topology')
 view(.473,.87,.95,1340,980,29,4,-.39);photo('elbow')
def xray():
 diagnostic()
 action('host',25)
 obs=[]
 for b in rig.pose.bones:
  if not b.parent or b.name.startswith('Elbow'):continue
  col=(.024,.74,.84) if b.name.endswith('_L') else (1,.29,.045) if b.name.endswith('_R') else (1,.8,.13)
  if b.name.startswith('Grip'):col=(.7,.15,.85)
  radius=.005 if b.name.startswith(('Thumb','Index','Middle','Ring')) else .0085
  c=curves('axis '+b.name,[(V((0,0,0)),V((0,0,1)))],radius,col)
  bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=radius*2)
  j=bpy.context.object;j.color=(*col,1)
  obs.append((b,c,j))
 def update():
  bpy.context.view_layer.update()
  for b,c,j in obs:
   p,q=(rig.matrix_world@x.head for x in (b.parent,b))
   p.y=-2;q.y=-2
   j.location=q
   for i,x in enumerate((p,q)):c.data.splines[0].points[i].co=(*x,1)
 def snap(label):
  update();photo(label)
 view(0,1.148,3.28,1440,1152)
 snap('host-rig')
 action('arm_both_heart_hollow');view(0,.893,1.78,1740,768);snap('hands-rig')
 if '--reel' in sys.argv:
  view(0,1.24,3.6,960,720)
  sc.display.render_aa='FXAA'
  action('00 • Onigiri showreel')
  for i in range(0,sc.frame_end,2):
   if '--until' in sys.argv and time.time()>=float(opt('until')):break
   name='xray-%04d'%(i//2)
   if (out/(name+'.png')).exists():continue
   sc.frame_set(i+1);snap(name)
if '--wire' in sys.argv:lines()
else:xray()
