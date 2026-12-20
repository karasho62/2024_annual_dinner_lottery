"""Background Blender rig, mesh, material, viewport and render self-test (copy only)."""
import bpy,json,math,sys
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'reviews'/'probe'
p.mkdir(exist_ok=True)
b=bpy
sc=b.context.scene
c=b.data.objects['Cube']
c.name='Verification'
c.data.vertices[7].co.z+=.3
m=b.data.materials.new('Verification satin');m.diffuse_color=(.8,.32,.055,1)
m.use_nodes=True;m.node_tree.nodes.get('Principled BSDF').inputs[0].default_value=m.diffuse_color
c.data.materials.clear();c.data.materials.append(m)
mod=c.modifiers.new('edge','BEVEL');mod.width=.16;mod.segments=5
b.ops.object.armature_add(location=(0,0,-1))
obj=b.context.object;obj.name='ArmatureProbe'
bone=obj.pose.bones[0];bone.rotation_mode='XYZ';bone.rotation_euler.z=.27
g=c.vertex_groups.new(name=bone.name);g.add(list(range(8)),1,'REPLACE')
mod=c.modifiers.new('skin','ARMATURE');mod.object=obj
b.ops.mesh.primitive_torus_add(major_radius=1.4,minor_radius=.1)
sc.render.resolution_x=384;sc.render.resolution_y=320;sc.render.resolution_percentage=100
sc.render.engine='CYCLES';sc.cycles.samples=3;sc.render.filepath=str(p/'probe.png')
b.ops.render.render(write_still=True)
views=[tuple(a.spaces.active.region_3d.view_rotation) for a in b.context.screen.areas if a.type=='VIEW_3D']
sc.render.engine='BLENDER_WORKBENCH';sc.display.shading.color_type='MATERIAL';sc.render.filepath=str(p/'solid.png')
b.ops.render.render(write_still=True)
b.ops.wm.save_as_mainfile(filepath=str(p/'smoke.blend'))
b.ops.wm.open_mainfile(filepath=str(p/'smoke.blend'),use_scripts=False)
assert views and len(b.data.objects['Verification'].modifiers)==2 and len(b.data.objects['ArmatureProbe'].pose.bones)==1
(p/'smoke.json').write_text(json.dumps({'status':'verified','viewport':views,'device':b.app.version_string,'objects':list(b.data.objects.keys())}))
