"""Re-open the delivered file, evaluate saved actions and photograph registered QA views."""
import bpy,sys,math,os,json,time
from mathutils import Vector as V,Quaternion as Q
from math import sin,cos,pi
from pathlib import Path
def opt(k,d=''):return sys.argv[sys.argv.index('--'+k)+1] if '--'+k in sys.argv else d
P=Path(__file__).resolve().parent.parent
out=P/'renders'/opt('id','proof');out.mkdir(exist_ok=True,parents=True)
sc=bpy.context.scene;rig=bpy.data.objects['AIMC25'];cam=bpy.data.objects['00 • MATCH 1728 x 2364'];sc.camera=cam
def action(name,f=1):
 a=bpy.data.actions.get('MC • '+name) or bpy.data.actions.get('Pose • '+name) or bpy.data.actions.get(name)
 assert a,name
 ad=rig.animation_data;ad.action=a;ad.action_slot=a.slots[0]
 sc.frame_set(f);bpy.context.view_layer.update()
def setup():
 try:
  pr=bpy.context.preferences.addons['cycles'].preferences
  pr.compute_device_type='CUDA';pr.refresh_devices()
  for d in pr.devices:d.use=(d.type=='CUDA')
  sc.cycles.device='GPU' if any(d.use for d in pr.devices) else 'CPU'
 except Exception as e:print(e)
 sc.render.use_persistent_data=True
 sc.cycles.samples=int(opt('samples',8));sc.render.resolution_percentage=100
 sc.render.image_settings.file_format='PNG'
def view(x=.007,z=1.115,span=2.364,w=648,h=887,angle=0,el=0,y=0):
 a,b=math.radians(angle),math.radians(el)
 cam.location=V((x,y,z))+6*V((sin(a)*cos(b),-cos(a)*cos(b),sin(b)))
 cam.rotation_euler=(pi/2-b,0,a)
 cam.data.ortho_scale=span
 sc.render.resolution_x=w;sc.render.resolution_y=h
def photo(name):
 sc.render.filepath=str(out/(name+'.png'))
 bpy.ops.render.render(write_still=True)
def workbench():
 sc.render.engine='BLENDER_WORKBENCH'
 sc.display.shading.light='STUDIO';sc.display.shading.color_type='SINGLE';sc.display.shading.show_cavity=True
 sc.display.shading.single_color=(.68,.68,.68)
 sc.display.render_aa='8';sc.display.shading.show_shadows=True
 sc.display.shading.background_type='WORLD';sc.world.color=(.15,.16,.18)
 sc.display.shading.show_object_outline=False
def framecheck():
 setup()
 if '--clay' in sys.argv:workbench()
 for shot in opt('shots','arm_both_heart_hollow').split(','):
  parts=shot.split(':')
  name=parts[0];f=int(parts[1]) if len(parts)>1 else 1
  angle=float(parts[2]) if len(parts)>2 else 0
  action(name,f)
  view(0,1.144,3.05,772,617,angle)
  if '--proof' in sys.argv:view(0,1.19,3.25,452,363,angle)
  if '--reg' in sys.argv:view(angle=angle)
  if '--hi' in sys.argv:view(.007,1.115,2.364,1728,2364,angle)
  if '--detail' in sys.argv:
   key=opt('detail');x,y,z,span,w,h,el={'eye':(-.2,-.37,1.50,.331,688,640,0),'shoes':(0,0,.22,1.21,964,550,12),'arm':(0,-.5,.86,1.749,1470,724,0),'hat':(.16,0,1.97,1.16,960,730,18),'face':(0,-.3,1.47,1.286,1100,665,0),'hand':(.8,-.3,1.39,.836,676,630,0),'lapel':(0,-.4,1.02,1.03,840,520,6),'rice':(-.192,-.37,1.683,.413,840,540,4),'shoe':(.252,0,.16,.58,940,718,17)}[key]
   view(x,z,span,w,h,angle,el,y)
  photo(shot.replace(':','-'))
if __name__=='__main__' and '--imported' not in sys.argv:framecheck()
