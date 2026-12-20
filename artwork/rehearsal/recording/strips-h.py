"""Preview strips made from original capture sequences for human spot checks."""
from pathlib import Path
from subprocess import run
import json
import sys
from collections import defaultdict
here=Path(__file__).resolve().parent
p=Path('D:/2024_annual_dinner_lottery/artifacts/onigiri-p26-review')
out=here/'strips-h'
out.mkdir(exist_ok=False)
batches={
 'actions-h':{'salute':'host freeR down blocked band joined','cut':'abort swap both bare cancelhat hatRight','beat':'cheerLeft double dance dance-cup dance-pair cheers'},
 'transfers-h':{'cycle':'guest host pairs return','plate':'serve feast party accessories','swap':'mix hurry to-red shapes'},
 'propsH':{'prop'+str(j):(' '.join('switch'+str(i) for i in range(5*j,5*j+5))) for j in range(3)},
 'cue-h':{'cue1':'trophy bowl cheer join','cue2':'press names carry two'},
 'index-h':{s+str(j):(' '.join(s+'-'+str(i+1) for i in range(4*j,4*j+4))) for s,n in [('gesture',4),('duo',9)] for j in range(n)},
 'handheld-h':{'barter':'stick-trade left-turn scrub glow-speak','read1':'praise busy fist raised','read2':'both stick soup'},
 'shoulder-review/final-h':{'max':'heart bowl'},
}
catalog={}
for folder,groups in batches.items():
 for slug,clips in groups.items():
  files=[]
  labels=clips.split()
  spec=[]
  for name in labels:
   film=p/folder/name
   keys=json.loads((film/'frames.json').read_bytes())
   n=len(keys)
   f=here/'shots'/Path(folder).name/name
   assert len(list(f.glob('*.jpg')))==n,(folder,name,n,f)
   t={
    'actions-h':[0,16,23,29,33,36,43,55,64,83],
    'propsH':[0,26,31,36,41,64,80,85,89,116],
    'index-h':[0,20,24,27,32,50,75,79,83,109],
    'handheld-h':([0,22,31,35,38,43,49,58,78,n-1] if n<170 else [0,24,32,36,43,55,102,111,119,161])
   }.get(folder)
   if t is None:
    changes=[i for i in range(1,n) if keys[i].get('ids')!=keys[i-1].get('ids')]
    if folder=='transfers-h' and len(changes)==6:
     t=[0,changes[0]+8,changes[0]+24,changes[1]+9,changes[1]+26,changes[2]+24,changes[3]+23,changes[4]+22,changes[5]+6,n-1]
    elif folder=='transfers-h':
     t=[0]+[q+20 for q in changes[:8]]+[n-1] if len(changes)==8 else [round((n-1)*j/9) for j in range(10)]
    else:t=[round((n-1)*j/9) for j in range(10)]
   spec.append([name,n,t])
   files.extend(f/(f'{min(i,n-1):04d}.jpg') for i in t)
  assert all(k.exists() for k in files)
  txt=out/(slug+'.txt')
  txt.write_text(''.join("file '"+k.as_posix()+"'\n" for k in files),'utf8')
  run(['ffmpeg','-loglevel','error','-threads','2','-filter_threads','2','-f','concat','-safe','0','-i',str(txt),'-vf',f'scale=178:-1,tile=10x{len(labels)}:padding=2:color=0x425160','-frames:v','1','-q:v','2',str(out/(slug+'.jpg'))],check=True)
  catalog[slug]=[folder,spec]
  print(slug,len(labels),flush=True)
  (out/'inspect.json').write_text(json.dumps(catalog,indent=1),'utf8')
