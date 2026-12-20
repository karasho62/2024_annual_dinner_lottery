"""Local WebGL2 hero take, clocked at a fixed rate. PNG transport, x264 export."""
from pilot import *
import subprocess,hashlib,os
def reel(label,mode,w=850,h=920,fps=30):
 out=evidence/label/mode
 out.mkdir(parents=True,exist_ok=True)
 seq=root/'shots'/label/mode;seq.mkdir(parents=True,exist_ok=True)
 audio=root/'take.wav'
 src=(root/'export30.js').read_bytes()
 with browser(w,h) as ctx:
  pg=lab(ctx)
  analysis=pg.evaluate(src.decode('utf8'),dict(audio=base64.b64encode(audio.read_bytes()).decode(),mode=mode,fps=fps))
  clips=[]
  for i in range(fps*10):
   row=pg.evaluate('(i)=>shot(i,true)',i)
   if not row.get('frame') or row['err'] or row['frame'].get('flipped'):raise AssertionError(str(row)[:300])
   buf=base64.b64decode(row.pop('jpg'))
   assert buf[:4]==b'\x89PNG'
   (seq/f'{i:04}.png').write_bytes(buf)
   clips.append(row)
   if i%100==99: print(label,mode,i+1,'frames',flush=True)
  calls=pg.evaluate('mediaCalls')
  assert not pg.issues and not calls
  data=dict(audio=analysis,source=hashlib.sha256(src).hexdigest(),w=w,h=h,fps=fps,mediaCalls=calls,
   revision=clips[0]['frame']['revision'],frames=clips)
  (out/'frames.json').write_text(json.dumps(data,separators=(',',':')),'utf8')
 subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-y','-framerate',str(fps),'-i',str(seq/'%04d.png'),'-i',str(audio),
   '-filter:v','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','fast','-threads','3',
   '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-g',str(fps),'-crf','8',
   '-c:a','aac','-b:a','144k','-movflags','faststart','-t','10',str(out/'take.mp4')],check=True)
 print('saved',out,flush=True)

if __name__=='__main__':
 for mode in ['tracked','locked','manual','reverse']:
  reel('proof30',mode)
  data=json.loads((evidence/'proof30'/mode/'frames.json').read_bytes())['frames']
  prev=json.loads((evidence/'edition'/mode/'frames.json').read_bytes())['frames']
  assert data==prev,(mode,next(i for i,p in enumerate(zip(data,prev)) if p[0]!=p[1]))
  print('matched',mode,len(data))
