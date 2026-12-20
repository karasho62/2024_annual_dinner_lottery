import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.argv+=['--imported']
from review25 import *
setup()
sc.cycles.samples=5
action('arm_both_heart_hollow')
rig.animation_data.action=None
for idx,vis,jaw,roundness,angle in [('smile',1,1,0,90),('front',1,1,0,0),('happy',0,1,0,0),('open',0,1,0,90),('pout',2,1,0,45),('O',0,.36,1,0)]:
 rig['viseme']=vis;rig['round']=roundness;rig['jaw']=jaw
 rig.update_tag();bpy.context.view_layer.update()
 view(0,1.391,.424,438,292,angle,0,-.392)
 print('FACE',idx,rig['jaw'],bpy.data.objects['mouth_open'].scale.z,bpy.data.objects['mouth_cavity'].data.shape_keys.key_blocks['Round'].value)
 photo(idx)
