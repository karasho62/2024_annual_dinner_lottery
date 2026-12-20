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
def main_reels():
 import export30
 from hero import reel
 name='takes-h';tag='encoreH'
 check(name);check(tag)
 run('register-h.py')
 for mode in ['manual','tracked','reverse','locked']:
  export30.reel(name,mode)
  new=json.loads((evidence/name/mode/'frames.json').read_bytes())
  prev=json.loads((evidence/'proof30'/mode/'frames.json').read_bytes())
  assert len(new['frames'])==300 and new['audio']==prev['audio'] and new['source']==prev['source']
  for i,(a,b) in enumerate(zip(new['frames'],prev['frames'])):
   assert {k:v for k,v in a.items() if k!='frame'}=={k:v for k,v in b.items() if k!='frame'},(mode,i)
 print('All 1,200 inputs match.',flush=True)
 run('gallery.py',name,'both')
 run('gallery.py',name,'combos')
 run('hand-turns.py',name,'all')
 reel(tag,'greeting',1700,1840,60)
 folder=evidence/tag/'greeting'
 seq=root/'shots'/tag/'greeting'
 out=folder/'preview.mp4'
 args=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-n','-framerate','60','-i',str(seq/'%04d.png'),'-i',str(root/'take.wav'),
  '-filter:v',"select='not(mod(n,2))',setpts=N/(30*TB),scale=1190:1288:flags=lanczos:in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",'-r','30',
  '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','fast','-threads','3','-crf','12','-g','30','-c:a','aac','-b:a','144k','-movflags','faststart','-t','10',str(out)]
 subprocess.run(args,check=True)
 stats=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(out)]))['streams']
 assert len(stats)==2 and stats[0]['nb_frames']=='300' and float(stats[0]['duration'])==10
 (folder/'preview.json').write_text(json.dumps(dict(command=args,streams=stats,sha256=sha(out)),indent=2),'utf8')
 for i in [58,67,81,128,312,383,414]:
  shutil.copy2(seq/f'{i:04d}.png',folder/f'poster-{i}.png')
 print('Audience cut complete.',flush=True)
 reel(tag,'manual',1700,1840,60)
def library():
 for lab in ['actions-h','transfers-h','propsH','shoulder-review/final-h','matchH','recovery-h','cue-h']:check(lab)
 run('viewport.py','matchH')
 run('hatcase.py','final-h')
 run('dressscreen.py','5286','cue-h')
 run('actions.py','actions-h',*'host freeR down blocked band joined abort swap both dance cheers bare cancelhat hatRight cheerLeft double dance-cup dance-pair'.split())
 run('montage.py','transfers-h',*'guest host pairs return serve feast party accessories mix hurry to-red shapes'.split())
 run('montage.py','propsH',*['switch'+str(k) for k in range(15)])
 run('recovery-h.py')
if __name__=='__main__':
 prepare()
 {'reels':main_reels,'library':library}[sys.argv[1]]()
 prepare()
