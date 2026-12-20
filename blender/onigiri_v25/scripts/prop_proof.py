"""Isolated contact sheet, Blender model checks and glTF re-import smoke test.

Use --factory-startup --background -P prop_proof.py -- my-unique-tag [options].
The temporary .blend and glb are saved only under D:/onigiri-v25/prop-qa.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
import bmesh
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT/'scripts'))
import props25

QA = Path("D:/onigiri-v25/prop-qa")
OUT = ROOT / "reviews" / "props"


def parse():
    parser=argparse.ArgumentParser()
    parser.add_argument("label")
    parser.add_argument("--lod", action="store_true")
    parser.add_argument("--pick", nargs="*", default=[])
    parser.add_argument("--yaw", type=float, default=0.)
    parser.add_argument("--pitch", type=float, default=10.)
    parser.add_argument("--columns", type=int, default=4)
    parser.add_argument("--cell", type=int, default=450)
    parser.add_argument("--samples", type=int, default=7)
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--no-render", action="store_true")
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--black", action="store_true")
    parser.add_argument("--cpu", action="store_true")
    return parser.parse_args(sys.argv[sys.argv.index('--')+1:])


def light(scene, name, p, energy, size, color, aim):
    data=bpy.data.lights.new(name, 'AREA')
    data.shape='DISK'
    data.energy=energy
    data.size=size
    data.color=color
    obj=bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location=p
    obj.rotation_euler=(Vector(aim)-obj.location).to_track_quat('-Z','Y').to_euler()


def sheet(scene, roots, cfg):
    pitch,yaw = map(math.radians,(cfg.pitch,cfg.yaw))
    eye=Vector((math.sin(yaw)*math.cos(pitch),-math.cos(yaw)*math.cos(pitch),math.sin(pitch)))
    right=Vector((math.cos(yaw),math.sin(yaw),0))
    up=eye.cross(right).normalized()
    cols, rows=cfg.columns, math.ceil(len(roots)/cfg.columns)
    for i,root in enumerate(roots.values()):
        mesh=root.children[0].data
        coords=[v.co for v in mesh.vertices]
        xs=[v.dot(right) for v in coords]
        ys=[v.dot(up) for v in coords]
        scale=.86/max(max(xs)-min(xs), max(ys)-min(ys))
        root.scale=(scale,)*3
        root.location=right*(i%cols-(cols-1)/2-scale*(max(xs)+min(xs))/2)
        root.location+=up*((rows-1)/2-i//cols-scale*(max(ys)+min(ys))/2)
    cam=bpy.data.objects.new('Proof camera', bpy.data.cameras.new('Proof lens'))
    cam.data.type='ORTHO'
    cam.data.ortho_scale=max(cols,rows)
    scene.collection.objects.link(cam)
    scene.camera=cam
    cam.location=eye*8
    cam.rotation_euler=(-eye).to_track_quat('-Z','Y').to_euler()
    light(scene,"Key",eye*4+up*4-right*4, 600, 4,(1,.93,.80),(0,0,0))
    light(scene,"Fill",eye*3+right*5+up*1, 365, 3, (.84,.9,1),(0,0,0))
    light(scene,"Rim",right*2-eye*4+up*5, 850, 3,(1,.83,.64),(0,0,0))
    scene.world=bpy.data.worlds.new("Linen wall")
    scene.world.use_nodes=True
    nodes,links=scene.world.node_tree.nodes,scene.world.node_tree.links
    shader=nodes.get("Background")
    mix=nodes.new('ShaderNodeMixRGB')
    path=nodes.new('ShaderNodeLightPath')
    links.new(path.outputs['Is Camera Ray'],mix.inputs['Fac'])
    mix.inputs[1].default_value=(.38,.37,.36,1)
    mix.inputs[2].default_value=((.015,.023,.038,1) if cfg.black else (.64,.695,.77,1))
    links.new(mix.outputs[0],shader.inputs[0])
    scene.render.engine="CYCLES"
    scene.cycles.samples=cfg.samples
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=3
    if not cfg.cpu:
        from studio25 import set_gpu
        set_gpu()
    else:
        scene.cycles.device='CPU'
    scene.render.resolution_x=cols*cfg.cell
    scene.render.resolution_y=rows*cfg.cell
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.render.filepath=str(OUT/(cfg.label+'.png'))
    bpy.ops.render.render(write_still=True)


def topology(mesh):
    bm=bmesh.new()
    bm.from_mesh(mesh)
    boundary=sum(e.is_boundary for e in bm.edges)
    bad_direction=sum(e.is_manifold and not e.is_contiguous for e in bm.edges)
    broken=sum(not e.is_manifold and not e.is_boundary for e in bm.edges)
    volume=bm.calc_volume(signed=True)
    bm.free()
    return dict(boundary=boundary,bad_direction=bad_direction,broken=broken,volume=volume)


def check(roots, readback=False):
    result={}
    for key,root in roots.items():
        obj,=root.children
        mesh=obj.data
        assert obj.type=='MESH' and root.type=='EMPTY' and root.name==key
        assert tuple(root.scale)==(1.,)*3 and tuple(obj.scale)==(1.,)*3
        assert all(math.isfinite(c) for v in mesh.vertices for c in v.co)
        assert not mesh.validate(verbose=True,clean_customdata=False), key
        assert mesh.uv_layers.active
        assert all(mat.use_nodes for mat in mesh.materials)
        bounds=[[round(f([v.co[i] for v in mesh.vertices]),6) for i in range(3)] for f in (min,max)]
        mesh.calc_loop_triangles()
        result[key]=dict(vertices=len(mesh.vertices),triangles=len(mesh.loop_triangles),
                         materials=len(mesh.materials),bounds=bounds,
                         tiny=sum(t.area<1e-13 for t in mesh.loop_triangles),
                         meta={k:v for k,v in root.items()})
        if not readback:
            result[key]['topology']=topology(mesh)
    print("PROPS",len(result),"TRIANGLES",sum(r["triangles"] for r in result.values()))
    return result


def main():
    cfg=parse()
    assert cfg.label.replace('-','').replace('_','').isalnum()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    roots={}
    if cfg.pick:
        for name in cfg.pick:
            b=props25._Sculpt(name, cfg.lod)
            getattr(props25,'_'+name)(b)
            roots[name]=b.finish()
    else:
        roots=props25.build(cfg.lod)
    report=check(roots)
    if cfg.strict:
        base=QA.parent/'candidate'/'langcore-live2d-studio'
        data=json.loads((base/'src/characters/onigiri_mc/pack.json').read_text(encoding='utf8'))
        rig=json.loads((base/'public/characters/onigiri_mc/rig.json').read_text(encoding='utf8'))
        grip=rig['armature']['objects']
        assert set(roots)=={p['id'] for p in data['props']}|{'mic','chopsticks','bigHeart','glowHeart'}
        assert report['mic']['meta']['flag_text']=='Good\nFood\nBrighter\nPeople'
        for key,entry in report.items():
            assert entry['tiny']==0,(key,entry)
            for prop in ('boundary','broken','bad_direction'):
                assert entry['topology'][prop]==0,(key,prop)
            assert entry['topology']['volume']>0
            if key in grip:
                assert entry['meta']['grip']==grip[key]
                if grip[key]=='support':
                    assert abs(entry['bounds'][0][2])<1.e-6,key
        for key,dims in [('bigHeart',[.425,.14,.38]),('glowHeart',[.135,.058,.116])]:
            lo,hi=report[key]['bounds']
            assert max(abs((hi[i]-lo[i])-dims[i]) for i in range(3))<.0001
        assert all(img.packed_file for img in bpy.data.images if img.source=='FILE')
    if cfg.export or cfg.save:
        bpy.ops.wm.save_as_mainfile(filepath=str(QA/(cfg.label+'.blend')))
    if cfg.export:
        path=str(QA/(cfg.label+'.glb'))
        bpy.ops.export_scene.gltf(filepath=path,export_format='GLB',export_extras=True,
                                  export_texcoords=True,export_tangents=True,export_animations=False)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=path,merge_vertices=False)
        roots={k:bpy.data.objects[k] for k in roots}
        reload=check(roots,True)
        for k in roots:
            report[k]['reimport']=reload[k]
            assert report[k]['bounds']==reload[k]['bounds'],k
            for attr in ('triangles','materials','meta','tiny'):
                assert report[k][attr]==reload[k][attr],(k,attr)
    if cfg.strict:
        files=[ROOT/'scripts'/'props25.py', ROOT/'scripts'/'prop_surfaces.py',
               *sorted((ROOT/'textures'/'props').glob('*.png'))]
        if cfg.export:
            files.append(QA/(cfg.label+'.glb'))
        if cfg.export or cfg.save:
            files.append(QA/(cfg.label+'.blend'))
        digests={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
        (OUT/(cfg.label+'-hashes.json')).write_text(json.dumps(digests,indent=2),encoding='utf8')
    (OUT/(cfg.label+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    if not cfg.no_render:
        sheet(bpy.context.scene,roots,cfg)


if __name__=='__main__':
    main()
