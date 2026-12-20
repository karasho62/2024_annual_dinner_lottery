"""Print-size detail photographs from the reopened native file."""
from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.argv+=['--imported']
from review25 import *
setup()
sc.cycles.samples=int(opt('samples',14))
items={
 'rice': ('arm_both_heart_hollow',1, -.192,-.31,1.67,.444,4,-3),
 'face': ('arm_both_heart_hollow',1,0,-.30,1.47,1.145,1,0),
 'hat': ('idle',1,.16,0,1.939,1.182,14,24),
 'lapel': ('idle',1,0,-.404,1.005,.95,6,-9),
 'shoe':('idle',1,.252,0,.178,.642,17,36),
 'hand': ('arm_L',1,.948,-.295,1.452,.898,0,0),
 'back': ('arm_L',1,.948,-.295,1.452,.895,4,179),
 'arm': ('arm_both_heart_hollow',1,0,-.482,.862,1.714,0,0),
 'grip': ('host',25,-.46,-.57,.978,.961,4,-19),
 'hollow':('arm_both_heart_hollow',1,0,-.6,.853,.842,7,9),
 'mic':('arm_R',1,-.496,-.6,.9,.923,7,3),
}
for k in opt('items',','.join(items)).split(','):
 n,f,x,y,z,span,el,angle=items[k]
 action(n,f)
 view(x,z,span,1560 if k=='arm' else 1080,752 if k=='arm' else 800,angle,el,y)
 photo(k)
