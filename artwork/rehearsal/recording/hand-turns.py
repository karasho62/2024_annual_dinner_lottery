"""Repeat torso-level hand poses in the real WebGL2 program. No media devices."""
from montage import *
def take(tag,mode='short',fps=30):
 out=evidence/tag
 out.mkdir(exist_ok=True,parents=True)
 scenarios={'chest':[ [L[1],R[0]],B[1],[L[1],R[0]],B[2],[L[3],R[5]],B[1],[L[0],R[0]],B[1],[L[1],R[1]]],
 'turns':[[L[0],R[0]],B[1],[L[0],R[0]],B[1], [L[1],R[5]],B[1],[L[4],R[5]],B[1], [L[1],R[1]]]}
 with browser(912,968) as ctx:
  pg=lab(ctx)
  for name,roll in scenarios.items():
   if mode!='all' and name!=mode:continue
   specs=scenario([(.7 if i==0 else 1.17,ids) for i,ids in enumerate(roll)],fps)
   if name=='chest':
    for frame in specs:
     frame['p'].update(ArmLC=1,ArmRC=1,ArmLEC=1,ArmREC=1,ArmLWX=.1,ArmRWX=-.1,ArmLWY=.5,ArmRWY=.5,
          ArmLEX=.72,ArmREX=-.72,ArmLEY=.68,ArmREY=.68)
   data=film(pg,out,name,specs,fps,color='#15263c' if name=='turns' else '#f6f2ec')
   assert not data['flips']
  assert not pg.issues and not pg.evaluate('mediaCalls')
if __name__=='__main__':take(sys.argv[1],sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else 30)
