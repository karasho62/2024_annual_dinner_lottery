"""Record actual Studio rendering; caller selects a group to keep sessions independent."""
from qa import *
from pathlib import Path
import shutil,subprocess,hashlib
from datetime import datetime,timezone
from snapshot import main,studio,walk,sha,baseline
def seal():
 for repo in (main,studio):
  path=root/'candidate'/repo
  idx=json.loads((baseline/('F26H-'+repo+'.json')).read_bytes())
  assert idx=={f:sha(path/f) for f in walk(path,path)}
def check(sub):
 out=evidence/sub
 assert not out.exists() and not (root/'shots'/sub).exists(),sub
def prepare():
 seal()
 print('F26H',datetime.now(timezone.utc).isoformat(),flush=True)
def run(*a):
 subprocess.run([sys.executable,'-X','utf8','-B',str(root/a[0]),*a[1:]],check=True)

from montage import *
def catalogue():
 prepare()
 out=evidence/'index-h'
 check(out.name)
 out.mkdir(exist_ok=False)
 library={}
 with browser(1016,1092) as ctx:
  pg=lab(ctx)
  for category,file in [('gesture','gallery'),('duo','matrix')]:
   collection=json.loads((evidence/'takes-h'/(file+'.json')).read_bytes())
   for i,row in enumerate(collection[:16] if category=='gesture' else collection):
    label=category+'-'+str(i+1)
    target=row['ids'];start=[L[1],R[1]];end=[L[0],R[0]]
    if target==start or target==end or target==[L[1],R[0]]:
     start=[B[1]]
     if target==end:end=[L[1],R[1]]
    cues=[(.54,start),(1.8,target),(1.42,end)]
    order=scenario(cues)
    for distance in [0,-1]:
     assert order[distance]['ids']==(start if distance==0 else end)
    snap=film(pg,out,label,order,color='#122339' if i%2==0 else '#faf9f4')
    f=json.loads((out/label/'frames.json').read_bytes())
    state=f[58]['frame']
    assert all(state[k]['pose']==row['frame'][k]['pose'] for k in ['L','R']),label
    assert not snap['flips']
    library[label]=dict(**snap,target=target,script=cues)
  assert pg.evaluate('mediaCalls')==0 and not pg.issues
 assert len(library)==52
 (out/'summary.json').write_text(json.dumps(library,indent=2),'utf8')
 prepare()
if __name__=='__main__':
 catalogue()
 check('handheld-h')
 run('look79.py','5286','handheld-h','-','exchange','mic60')
 prepare()
