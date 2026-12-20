"""Head accessory registration on the current authoring geometry, no files read from .blend."""
from pathlib import Path
from math import radians, sin, cos, atan2, tau
import sys
import json
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
bpy.ops.wm.read_factory_settings(use_empty=True)
import form25, rice25, face25, tailor25, studio25, props25


def estimate(roots):
    """Measure radial stand-off to outermost visible rice surface in each region."""
    deps=bpy.context.evaluated_depsgraph_get()
    trees=[(BVHTree.FromObject(o,deps),o.matrix_world.inverted()) for o in bpy.data.objects if
           o.type=='MESH' and o.name.startswith(('Rice •','Steamed rice •','Iris.','Reflection.','Brow.'))]
    metrics={}
    for key in ('band','shades','drop'):
        root=roots[key]
        obj=root.children[0]
        for vertex in obj.data.vertices:
            p=obj.matrix_world @ vertex.co
            if key=='shades':
                part='temple' if p.y>-.301 else 'front'
            elif key=='band':
                part=str(int((atan2(p.x,-p.y)/tau*8+.5)%8))
            else:
                part=key
            axis=Vector((p.x,p.y,0)).normalized()
            origin=p+axis*.45
            d=min((tree.ray_cast(inv@origin,inv.to_3x3()@(-axis),.9)[3] or 1.)
                  for tree,inv in trees)-.45
            metrics.setdefault(key+'_'+part,[]).append(d)
    result={}
    for label,values in metrics.items():
        result[label]=dict(vertices=len(values),min_mm=round(1000*min(values),3),
                           below_0mm=sum(x<0 for x in values),below_5mm=sum(x<-.005 for x in values))
    return result

def build():
    rice25.rice()
    rice25.nori()
    face25.eyes()
    face25.mouth()
    tailor25.jacket()
    for name in face25.ALT:
        face25.hide(name)
    scene=bpy.context.scene
    studio25.room()
    cam=scene.camera
    scene.render.resolution_x=960
    scene.render.resolution_y=820
    scene.render.resolution_percentage=100
    cam.data.ortho_scale=1.65
    scene.cycles.samples=10
    mounts={'band':(0,0,1.79), 'shades':(0,-.438,1.50), 'drop':(.474,-.34,1.412),
            'music':(.634,-.18,1.90)}
    roots={}
    for name,loc in mounts.items():
        asset=props25._Sculpt(name,form25.LOW)
        getattr(props25, '_'+name)(asset)
        root=asset.finish()
        root.location=loc
        roots[name]=root
    scene.view_layers[0].update()
    label=sys.argv[sys.argv.index('--label')+1]
    assert label.replace('-','').isalnum()
    report=dict(mounts=mounts,radial=estimate(roots))
    (ROOT/'reviews'/'props'/f'{label}.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    if '--no-render' in sys.argv:
        return
    for deg in (0,34,67,156):
        t=radians(deg)
        cam.location=(5*sin(t),-5*cos(t),1.59)
        studio25.point(cam,(0,0,1.59))
        studio25.render(ROOT/'reviews'/'props'/f'{label}-{deg}.png')


if __name__=='__main__':
    build()
