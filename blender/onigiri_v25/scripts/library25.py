"""Authoring presets. All distances in metres, all rotations in radians."""
from pose25 import *
SUPPORT=['prop_golden_onigiri','prop_trophy','prop_feast_rice_chopsticks','prop_hana_onigiri_snack','prop_full_tea_cup','prop_feast_bowl_plain']
STICKS=['prop_matsuri_fan','prop_cheer_glowstick','prop_party_popper','prop_glowstick_L','prop_glowstick_R']
WEAR=['prop_party_shades','prop_void_sweat','prop_floating_hearts_notes','prop_headband_ganbatte']
def fist(t,kind):
 s=1 if t=='L' else -1
 pole=(s*.737,-.27,.685);w=(s*.555,-.65,.795)
 along=(-s,0,.19);index=(0,0,1);ang=-s*.17
 if kind=='mic' and '--finish' in sys.argv:
  w=(s*.555,-.697,.795)
 if kind=='chopsticks':
  w=(s*.503,-.62,.817);ang=.995;along=(-s,-.27,-.338)
 elif kind in STICKS:
  w=(s*.793,-.51,.936);along=(-s,-.23,.102);ang=s*(.413 if 'popper' in kind else .139)
  pole=(s*.844,-.18,.73)
 elif kind in ['cheer','thumbsup','pinch','mini','point']:
  w=(s*.708,-.557,.982);along=(-s,-.332,.173)
  pole=(s*.798,-.231,.68)
  if kind=='cheer':
   w=(s*.889,-.363,1.238);along=(s*.165,0,1);index=(-s,.0,.17)
  if kind=='point':
   w=(s*1.169,-.372,1.122);along=(s,0,.207)
 a=Arm(t,w,along,index,pole)
 thick=kind in ['mic','prop_cheer_glowstick','prop_glowstick_R','prop_glowstick_L','prop_party_popper']
 tool=kind in STICKS or kind in ['mic','chopsticks']
 for j in range(3):
  a.curl(j,1.09 if thick else 1.32,1.48 if thick else 1.63)
 a.digit(3,(-s*.892,-.35,-.48),(-s*.32,.756,-.58))
 if tool:
  a.grip((-s*(.093 if thick else .082),-.037 if kind=='mic' else 0,-.129),qaxis(Y,ang))
  if kind=='chopsticks':
   a.curl(0,.87,1.68,-.107);a.curl(1,1.208,1.74,.04)
   a.digit(3,(-s*.93,-.22,-.43),(-s*.46,.56,-.64))
 if kind=='thumbsup':
  a.digit(3,(-s*.155,-.975,-.181),(-s*.028,-.996,.16))
 if kind=='point':a.curl(0,.04,.09)
 if kind in ['pinch','mini']:
  if kind=='pinch':
   a.digit(0,(-s*.363,-.891,.29),(-s*.71,-.466,.55))
   a.digit(3,(-s*.39,-.645,-.624),(-s*.238,-.813,-.55))
  else:
   a.digit(0,(-s*.52,-.65,-.49),(-s*.654,-.33,.62))
   a.digit(3,(-s*.37,-.855,-.28),(-s*.73,-.28,-.64))
 return a.p
def support(kind):
 x,y,z=.67,-.527,.805;idx=(.866,-.5,0)
 if kind=='prop_feast_bowl_plain':x,y,z=.462,-.661,.735
 if kind=='prop_trophy':x,y,z=.797,-.464,.777
 a=Arm('L',(x,y,z),(-.53,-.848,.047),idx,(.827,-.15,.681))
 for j in range(3):a.curl(j,.104,.258,(j-1)*.109)
 a.digit(3,(-.36,-.69,-.65),(-.732,.08,-.68))
 a.grip((-.068,.01,-.142))
 return a.p
def both(t,kind):
 s=1 if t=='L' else -1
 if kind=='big':
  a=Arm(t,(s*.363,-.648,.751),(-s,-.848,.27),(-.12*s,.04,1),(s*.839,-.389,.673))
  for j in range(3):a.curl(j,.47,.33,(j-1)*.058)
  a.digit(3,(-s*.76,-.3,-.62),(-s*.19,.23,-.952))
 elif kind=='rice':
  a=Arm(t,(s*.2855,-.626,.776),(-s,-.04,.497),(0,.949,-.63),(s*.772,-.394,.715))
  for j,(u,v) in enumerate([((-.12,.24,.71),(.432,.57,.412)),((-.545,.152,.799),(-.904,-.063,.48)),((-.913,-.055,.49),(-.97,-.04,.29)),((-.979,-.072,-.235),(-.951,.341,-.18))]):
   a.digit(j,(s*u[0],*u[1:]),(s*v[0],*v[1:]),True)
 else:return hand(t,'heart')
 return a.p
def library():
 p=poses()
 for t,s in SIDES:
  for kind in ['thumbsup','cheer']:p['arm_'+t+'_'+kind]=fist(t,kind)
 p['arm_L_finger_heart']=fist('L','pinch');p['arm_L_mini_heart']=fist('L','mini')
 p['arm_R']=p['mic']=fist('R','mic')
 p['arm_R_chopsticks']=p['chopsticks']=fist('R','chopsticks')
 p['arm_both_heart']=p['bigHeart']=both('L','big')|both('R','big')
 p['arm_both_onigiri']=both('L','rice')|both('R','rice')
 p['arm_both_heart_glow']=p['glowHeart']=p['arm_both_heart_hollow']
 for n in SUPPORT:p[n]=support(n)
 p['prop_feast_bowl_plain']|=p['chopsticks']
 for n in STICKS:p[n]=fist('R' if n.endswith('_R') else 'L',n)
 for n in WEAR:p[n]={}
 if '--refit' in sys.argv:
  for name,pose in json.loads((P/'rigging/grips-R25.json').read_text()).items():
   for n,vals in pose.items():
    x,y,z,w,*d=vals
    p[name][n]=(Q((w,x,y,z)).normalized(),V(d))
  p['prop_feast_bowl_plain'].update(p['chopsticks'])
 assert len([n for n in p if n.startswith('arm_')])==16
 return p
def visible(name):
 return {'arm_R':['mic'],'host':['mic'],'arm_R_chopsticks':['chopsticks'],'arm_both_heart':['bigHeart'],'arm_both_heart_glow':['glowHeart'],'prop_feast_bowl_plain':['chopsticks',name]}.get(name,[name])
