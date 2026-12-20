"""Fixed registration, stage camera and look development rig."""
from form25 import *
def point(o,target):o.rotation_euler=(V(target)-o.location).to_track_quat('-Z','Y').to_euler()
def camera(n,c,t,scale=None):
 ca=bpy.data.cameras.new(n)
 o=link(n,ca,None);o.location=c;point(o,t)
 if scale:ca.type='ORTHO';ca.ortho_scale=scale
 else:ca.lens=70
 return o
def set_gpu():
 try:
  pref=bpy.context.preferences.addons['cycles'].preferences
  pref.compute_device_type='CUDA';pref.refresh_devices()
  for d in pref.devices:d.use=(d.type=='CUDA')
  SC.cycles.device='GPU' if any(d.use for d in pref.devices) else 'CPU'
 except Exception as e: print(e)
def room():
 group('90   •   Studio')
 SC.unit_settings.system='METRIC'
 SC.render.engine='CYCLES';set_gpu()
 SC.cycles.samples=8 if FAST else 32
 SC.cycles.use_denoising=True;SC.cycles.max_bounces=5
 SC.cycles.transparent_max_bounces=5
 SC.render.resolution_x=1728;SC.render.resolution_y=2364;SC.render.resolution_percentage=35 if FAST else 75
 SC.render.image_settings.file_format='PNG'
 SC.view_settings.view_transform='AgX'
 SC.view_settings.look='AgX - Medium High Contrast'
 SC.world=bpy.data.worlds.new('Photography • wrap');SC.world.use_nodes=True
 nt=SC.world.node_tree;bg=nt.nodes.get('Background')
 path=nt.nodes.new('ShaderNodeLightPath');path.location=(-620,-80)
 mix=nt.nodes.new('ShaderNodeMixRGB');mix.location=(-330,240)
 mix.inputs[1].default_value=(.201,.202,.25,1);mix.inputs[2].default_value=(5,5,5,1)
 nt.links.new(path.outputs[0],mix.inputs[0]);nt.links.new(mix.outputs[0],bg.inputs[0])
 def lamp(n,c,t,w,sz,col,sy=None):
  d=bpy.data.lights.new(n,'AREA');d.energy=w;d.size=sz;d.color=col;d.shape='DISK'
  if sy:d.shape='RECTANGLE';d.size_y=sy
  o=link(n,d,None);o.location=c;point(o,t)
 lamp('01 Key • soft',(-2.1,-2.4,3.2),(0,0,1),256,2.05,(1,.902,.793))
 lamp('02 Fill • pearl',(2.35,-1.6,1.8),(0,0,1),48,1.2,(.76,.82,1),2.4)
 lamp('03 Edge • silver',(1.65,1.22,2.7),(0,0,1.4),166,1.35,(.85,.9,1),2.3)
 lamp('04 Edge • champagne',(-1.2,.8,3.46),(0,0,1.25),146,2,(1,.93,.84))
 lamp('05 Bounce',(-.6,-2,.28),(0,0,.84),17,1.2,(1,.91,.79),.85)
 platform=mesh('Ground • pearl',[(-10,-10,-.001),(10,-10,-.001),(10,10,-.001),(-10,10,-.001)],[(0,1,2,3)],mat('Stage • shell','fcfbf8',.78),None)
 SC.camera=camera('00 • MATCH 1728 x 2364',(.007,-6,1.115),(.007,0,1.115),2.364)
 camera('01 • Stage',(1.87,-5.6,1.48),(0,0,1.09))
 camera('02 • Portrait',(.008,-3,1.65),(0,-.3,1.52),1.25)
 g=group('99   •   Source plate (toggle in Outliner)')
 o=empty('00-original • 1 px = 1 mm',(.007,.73,1.115),None)
 o.empty_display_type='IMAGE';o.data=bpy.data.images.load(str(P/'references/00-original.jpeg'))
 o.empty_display_size=2.364;o.rotation_euler=(pi/2,0,0);o.color[3]=.45;o.use_empty_image_alpha=True
 o.hide_render=True;o.hide_set(True)
 for a in bpy.context.screen.areas:
  if a.type=='VIEW_3D':
   s=a.spaces.active;s.clip_start=.005;s.overlay.show_overlays=False
   s.shading.color_type='MATERIAL';s.shading.light='STUDIO';s.shading.show_cavity=True
   s.region_3d.view_location=(0,0,1.1);s.region_3d.view_distance=3.8
   s.region_3d.view_rotation=qaxis(X,pi/2);s.region_3d.view_perspective='ORTHO'
def render(file):
 file=Path(file);file.parent.mkdir(parents=True,exist_ok=True)
 SC.render.filepath=str(file)
 bpy.ops.render.render(write_still=True)
