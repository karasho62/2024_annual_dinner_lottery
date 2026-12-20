"""Build either the full authoring file or the WebGL package. Run in an isolated Blender."""
import sys,bpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from form25 import *
import rice25,face25,studio25
def opt(k,d=''):return sys.argv[sys.argv.index('--'+k)+1] if '--'+k in sys.argv else d
ver=opt('id','draft')
assert 'aimc.original' in bpy.path.basename(bpy.data.filepath)
bpy.context.preferences.filepaths.save_version=0
for o in list(bpy.data.objects):bpy.data.objects.remove(o,do_unlink=True)
SC.render.fps=24
rice25.rice();rice25.nori();rice25.brim()
face25.eyes();face25.mouth()
import tailor25,steps25
tailor25.jacket();steps25.legs();steps25.consolidate()
import arms25
arms25.build()
# MODEL
import bind25,pose25
props=bind25.setup_props() if '--props' in sys.argv else {}
rig=bind25.bind_all()
import library25
poses=library25.library();clips={}
idle={**poses['arm_L_idle'],**poses['arm_R_idle']}
import clips25
clips=clips25.polish(poses,clips25.build(poses))
# RIG
if '--export' in sys.argv:
 assert LOW
 folder=P/opt('export-dir','exports')
 folder.mkdir(parents=True,exist_ok=True)
 path=folder/'onigiri-v25.glb'
 if '--motion-only' not in sys.argv:bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_yup=True,export_animations=False,export_apply=True,export_morph=True,export_skins=True,export_lights=False,export_cameras=False,export_materials='EXPORT',export_vertex_color='MATERIAL',export_all_vertex_colors=True)
 (folder/'motion-v25.json').write_text(json.dumps(dict(version=1,poses={n:pose25.encode(p) for n,p in poses.items()},clips=clips),ensure_ascii=False,sort_keys=True,separators=(',',':')))
# EXPORT
for n in face25.ALT:face25.hide(n)
studio25.room()
if '--head' in sys.argv:
 SC.camera=bpy.data.objects['02 • Portrait'];SC.camera.data.ortho_scale=1.57;SC.camera.location.z=1.65;SC.camera.rotation_euler=(pi/2,0,0)
 SC.render.resolution_x=1960;SC.render.resolution_y=1730
if '--feet' in sys.argv:
 SC.camera.data.ortho_scale=.63;SC.camera.location=(.254,-6,.189)
 SC.render.resolution_x=1976;SC.render.resolution_y=1560
def show(id):
 for n in props:face25.hide(n,n not in library25.visible(id))
 face25.hide('headdress_top_hat',id=='prop_headband_ganbatte')
 ps=idle|poses.get(id,{})
 if id=='host':ps=poses['arm_L']|poses['arm_R']
 bind25.apply_pose(ps)
 SC.camera.data.ortho_scale=3.57 if id in ['host','arm_L','arm_R_wave'] else 2.364
 if '--wide' in sys.argv:SC.render.resolution_x=3110;SC.camera.data.ortho_scale=3.1
 if '--close' in sys.argv:
  SC.camera.location=(0,-6,.84);SC.camera.data.ortho_scale=1.648
  SC.render.resolution_x=2856;SC.render.resolution_y=1170
 if '--angle' in sys.argv:
  a=radians(float(opt('angle')));SC.camera.location=V((6*sin(a),-6*cos(a),SC.camera.location.z))
  SC.camera.rotation_euler=(pi/2,0,a)
show(opt('pose','arm_both_heart_hollow'))
if '--actions' in sys.argv:
 import actions25
 actions25.library(rig,props,poses,clips)
if '--master' in sys.argv:
 # A wider camera for the entire action reel, standard lens stays registered.
 group('90   •   Studio')
 SC.camera=studio25.camera('03 • Showreel',(0,-6,1.23),(0,0,1.23),3.66)
 SC.render.resolution_x=1920;SC.render.resolution_y=1440;SC.render.resolution_percentage=100
 SC.cycles.samples=36
 for a in bpy.context.screen.areas:
  if a.type=='VIEW_3D':
   space=a.spaces.active;space.shading.type='MATERIAL'
   space.shading.use_scene_world=False;space.shading.use_scene_lights=False
   space.shading.studiolight_rotate_z=.73;space.shading.studiolight_background_alpha=0
   space.region_3d.view_distance=4.25
 rig['version']='2.5 • '+opt('revision','R26')
 rig['source']='00-original.jpeg • 1000 px/m • +X character left • front is -Y'
 note=bpy.data.texts.new('READ ME • 饭团司仪')
 note.write('饭团司仪 2.5    |    晚宴舞台版\n播放时间线预览整组动作。选择 AIMC25，切换动画摄影表到动作编辑器，可选择 MC • 或 Pose • 开头的动作。动作的结束帧见帧范围。\n视口默认隐藏叠加层，使用 Shift + Alt + Z 或视口叠加按钮显示骨骼后进入姿态模式。\n相机 00 对准原参考图，使用 1728 × 2364 输出。03 用于完整动作。\n驱动仅用简单表达式，脸部和道具可在 AIMC25 自定义属性中调整。请另存副本。')
# POSE
bpy.context.view_layer.update()
if '--save' in sys.argv:
 bpy.ops.file.pack_all()
 bpy.ops.wm.save_as_mainfile(filepath=str(P/opt('save')))
if '--no-render' not in sys.argv:
 if '--batch' in sys.argv:
  for name in opt('batch').split(','):
   show(name);studio25.render(P/'renders'/ver/(name+'.png'))
 else:studio25.render(P/'renders'/(ver+'.png'))
