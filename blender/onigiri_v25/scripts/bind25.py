"""Control rig, skin weights and local attach frames."""
from arms25 import *
RIG=None
EXTRA={}
def align(o,pivot,mat):
 o.parent=pivot;o.matrix_parent_inverse=mat.inverted()
def bind_all():
 global RIG
 group('00   •   AIMC controls')
 data=bpy.data.armatures.new('AIMC • Character')
 rig=RIG=link('AIMC25',data,None)
 bpy.context.view_layer.objects.active=rig;rig.select_set(True)
 rig.show_in_front=True;rig.data.display_type='STICK'
 bpy.ops.object.mode_set(mode='EDIT')
 for n,(p,par,length) in BONES.items():
  b=data.edit_bones.new(n);b.head=p;b.tail=p+Z*length;b.roll=0
  if par:b.parent=data.edit_bones[par];b.use_connect=False
 bpy.ops.object.mode_set(mode='OBJECT')
 for n,b in data.bones.items():
  flag=any(n.startswith(d) for d in DIGITS)
  c='Fingers' if flag else ('Sockets' if 'Grip' in n else 'Body')
  if '_' in n:c+=' • '+n[-1]
  (data.collections.get(c) or data.collections.new(c)).assign(b)
  b.color.palette='THEME04' if n.endswith('_L') else ('THEME03' if n.endswith('_R') else 'THEME09')
  rig.pose.bones[n].rotation_mode='QUATERNION'
 bpy.context.view_layer.update()
 for name,bn in BIND.items():
  b=data.bones[bn];o=bpy.data.objects[name]
  o.parent=rig;o.parent_type='BONE';o.parent_bone=bn
  o.matrix_parent_inverse=(b.matrix_local@M.Translation((0,b.length,0))).inverted()
 for o in SKIN:
  o.parent=rig
  mod=o.modifiers.new('AIMC • skin','ARMATURE');mod.object=rig
 bpy.context.view_layer.update()
 return rig
def apply_pose(p,rig=None):
 for b in (rig or RIG).pose.bones:
  q,d=p.get(b.name,(Q(),O))
  b.rotation_quaternion=q;b.location=d
 bpy.context.view_layer.update()
def setup_props():
 import props25
 props=props25.build(lod=LOW)
 for n,o in props.items():
  where={'prop_party_shades':(0,-.438,1.50),'prop_headband_ganbatte':(0,0,1.79),'prop_void_sweat':(.474,-.34,1.412),'prop_floating_hearts_notes':(.634,-.18,1.9),'bigHeart':(0,-.68,.84),'glowHeart':(0,-.685,.84)}
  if n in where:
   o.location=where[n];bind(o,'Body' if n in ['bigHeart','glowHeart'] else 'Head')
  else:
   bone='Grip_'+('R' if n in ['mic','chopsticks','prop_glowstick_R'] else 'L')
   o.location=rest(bone);bind(o,bone)
  EXTRA[n]=o
 return props
