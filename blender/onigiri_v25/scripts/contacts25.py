"""Measure uploaded mesh vertices after skinning. Blender background mode."""
import sys, bpy, math
from mathutils import Vector as V
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from review25 import action,rig
import numpy as np
def vertices(name):
 o=bpy.data.objects[name].evaluated_get(bpy.context.evaluated_depsgraph_get())
 a=np.empty(len(o.data.vertices)*3,'f');o.data.vertices.foreach_get('co',a)
 return a.reshape(-1,3)@np.asarray(o.matrix_world.to_3x3()).T+np.asarray(o.matrix_world.translation)
for n in ['arm_both_onigiri','arm_both_heart_hollow','arm_both_heart']:
 action(n)
 pts=vertices('Glove.L')*1000
 print(n)
 for z in range(675,1010,15):
  sel=pts[abs(pts[:,2]-z)<7.5]
  if len(sel):
   k=np.argmin(sel[:,0]);print('%s: %.1f y%.1f..%.1f'%(z,sel[k,0],sel[k,1],sel[:,0].max()))
 for b in ['UpperArm','Forearm','Hand','Index1','Middle1','Ring1','Thumb1']:
  print(b,tuple(round(f*1000) for f in rig.pose.bones[b+'_L'].head))
