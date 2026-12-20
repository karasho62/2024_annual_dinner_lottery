"""Native Blender actions and simple expression drivers. No auto-exec required."""
from form25 import *
from library25 import visible
import face25
def driver(obj,field,rig,key,expr='x',index=-1):
 f=obj.driver_add(field,index)
 d=f.driver;d.type='SCRIPTED'
 v=d.variables.new();v.name='x';v.type='SINGLE_PROP'
 v.targets[0].id=rig;v.targets[0].data_path='["'+key+'"]'
 d.expression=expr
def channels(rig,props):
 def param(key,value=0.,hi=1.,lo=0.):
  rig[key]=value;rig.id_properties_ui(key).update(min=lo,max=hi,default=value)
 def switch(n,key,k):
  root=bpy.data.objects[n]
  root.hide_render=False;root.hide_viewport=False
  for ob in [root]+list(root.children_recursive):
   ob.hide_render=False;ob.hide_viewport=False
   if ob.type=='MESH':
    for field in ['hide_render','hide_viewport']:driver(ob,field,rig,key,'abs(x-%s)>0.5'%k)
 for n in props:
  param(n);switch(n,n,1)
 param('hat',1.);switch('headdress_top_hat','hat',1)
 for t in ['L','R']:
  eye='eye_'+t
  param('look_'+t,0,5,0);param('open_'+t,1.);param('brow_'+t,0.,1.,-1.)
  for i,suffix in enumerate(['','_alt_surprised','_alt_cry','_alt_money','_alt_heart','_starry']):switch(eye+suffix,'look_'+t,i)
  driver(bpy.data.objects[eye],'scale',rig,'open_'+t,'max(.069,x)',2)
  driver(bpy.data.objects['brow_'+t],'location',rig,'brow_'+t,'1.66+x*.021',2)
  switch(eye+'_closed','open_'+t,0)
 param('viseme',0,4,0);param('jaw',1.);param('round');param('sad')
 for i,s in enumerate(['open','closed','pout','alt_cry_wavy','alt_feast_drool']):switch('mouth_'+s,'viseme',i)
 driver(bpy.data.objects['mouth_open'],'scale',rig,'jaw','max(.1,x)',2)
 for n in ['mouth_cavity','mouth_tongue']:
  for k in ['Round','Sad']:driver(bpy.data.objects[n].data.shape_keys.key_blocks[k],'value',rig,k.lower())
def library(rig,props,poses,clips):
 channels(rig,props)
 anim=rig.animation_data_create()
 def action(name,duration):
  a=bpy.data.actions.new(name);a.use_fake_user=True;anim.action=a
  a.use_frame_range=True;a.frame_start=1;a.frame_end=max(2,duration+1)
  return a
 def key(k,f,v):
  rig[k]=float(v);rig.keyframe_insert(data_path='["'+k+'"]',frame=f+1,group='03 • Face and props')
 def show(name):
  active=visible(name)
  for n in props:key(n,0,n in active)
  key('hat',0,'prop_headband_ganbatte' not in active)
 def insert(f,p,prev):
  for b in rig.pose.bones:
   q,v=p.get(b.name,(Q(),O))
   if b.name in prev and q.dot(prev[b.name])<0:q=-q
   prev[b.name]=q
   b.rotation_quaternion=q;b.location=v
   b.keyframe_insert(data_path='rotation_quaternion',frame=f+1,group=b.name)
   if b.name in ['Body','Root','Hat','Grip_L','Grip_R']:b.keyframe_insert(data_path='location',frame=f+1,group=b.name)
 def expression(n,stop):
  for k in ['open_L','open_R']:
   for f,v in [(0,1),(12,1),(14,.07),(15,.07),(17,1)] if stop>20 else [(0,1)]:key(k,f,v)
  key('jaw',0,.86 if n=='host' else 1)
  if n=='host':
   for f in range(3,stop,3):key('jaw',f,.19+.72*abs(sin(f*.47)))
  for k in ['brow_L','brow_R','round','sad']:
   key(k,0,0)
   if n in ['surprise','nervous','expect'] and k!='sad':
    key(k,12,.76 if k!='round' else float(n=='surprise'));key(k,stop,0)
 default=poses['arm_L_idle']|poses['arm_R_idle']
 for name,p in poses.items():
  if not name.startswith(('arm_','prop_')):continue
  a=action('Pose • '+name,1);show(name);insert(0,default|p,{});expression(name,0)
  a.asset_mark()
 for name,c in clips.items():
  stop=round(c['duration']*24);a=action('MC • '+name,stop);show(name)
  a.use_cyclic=c['loop'];prev={}
  for time,id in c['keys']:insert(round(time*24),poses[id],prev)
  expression(name,stop)
  a.asset_mark()
 # An editable reel for pressing Play immediately after loading the .blend
 reel=action('00 • Onigiri showreel',1);prev={};start=0
 for name in ['heart','wave','bow','salute','bounce','turn','introduce','expect','celebrate','farewell','idle']:
  c=clips[name];SC.timeline_markers.new(name,frame=start+1)
  for time,id in c['keys']:insert(start+round(time*24),poses[id],prev)
  for k in ['open_L','open_R']:
   for f,v in [(0,1),(10,1),(12,.075),(13,.075),(16,1)]:key(k,start+f,v)
  start+=round(c['duration']*24)+3
 show('idle');key('jaw',0,1)
 for k in ['brow_L','brow_R','round','sad']:key(k,0,0)
 SC.frame_start=1;SC.frame_end=start;reel.frame_end=start
 SC.frame_set(30)
 bpy.context.view_layer.update()
 print('AIMC actions',len(bpy.data.actions),'frames',start)
