"""Isolated Edge/Chrome tab. Drives the Studio's production WebGL2 renderer.
The page fixture contains one canvas and a controllable clock. No mock GPU."""
from qa import *
from time import sleep
boot="""async ({enabled,loadWait})=>{
 const {Live2DWebGLRenderer}=await import('/src/engine/webglRenderer.ts');
 const {parseRigManifest}=await import('/src/characters/parseRig.ts');
 const {createDefaultParams}=await import('/src/types/live2d.ts');
 const rig=parseRigManifest(await (await fetch('./characters/onigiri_mc/rig.json')).json(),'onigiri_mc');
 const cv=document.querySelector('canvas');
 const gl=cv.getContext('webgl2',{alpha:true,antialias:true,premultipliedAlpha:true,stencil:true,preserveDrawingBuffer:true});
 const gpu=gl.getExtension('WEBGL_debug_renderer_info');
 window.infoGPU={renderer:gl.getParameter(gpu?gpu.UNMASKED_RENDERER_WEBGL:gl.RENDERER),size:gl.getParameter(gl.MAX_TEXTURE_SIZE)};
 const params=createDefaultParams(),view={zoom:1,panX:0,panY:0,showMeshWireframe:false,showPivots:false,showBounds:false,backgroundStyle:'transparent'};
 window.log=[];
 const report=(status,reason)=>window.log.push({status,reason});
 const engine=new Live2DWebGLRenderer(cv,{onContextRestored:()=>engine.loadRig(rig).catch(e=>log.push({error:e.message}))});
 window.api={cv,gl,rig,params,view,engine,report};
 if(enabled)engine.setPainted(true,report);
 await engine.loadRig(rig);
 window.paint=({ids=['arm_L','arm_R'],p={},opt={},layers={},t=0,bg,alpha=false})=>{
   if(bg)document.body.style.background=bg;
   const states=Object.fromEntries(rig.parts.filter(p=>/^(arm_|prop_)/.test(p.id))
     .map(p=>[p.id,{visible:ids.includes(p.id),opacity:1}]));
   engine.updatePartState({...states,...layers});
   const clock=performance.now;
   performance.now=()=>10000+t;
   try{ engine.render({...params,...p},{...view,...opt}); }
   finally{performance.now=clock}
   return {frame:engine.paintedFrame,classic:!!engine.armFrame,log:window.log,
     ...(alpha?{png:cv.toDataURL()}:{}),err:gl.getError()};
 };
 if(!loadWait)return true;
 const until=performance.now()+12000;
 const start=performance.now();
 while(performance.now()<until) {
   const result=paint({});
   if(!enabled||result.frame||log.at(-1)?.status==='fallback') return {...result,ms:performance.now()-start,device:infoGPU};
   await new Promise(r=>setTimeout(r,17));
 }
 throw Error(JSON.stringify(log));
}"""
def lab(ctx,origin=candidate,enable=True,wait=True,fail='',bg='#182236'):
 pg=page(ctx)
 pg.route_web_socket('**/*',lambda ws:None)
 pg.route(origin+'/probe',lambda r:r.fulfill(status=200,content_type='text/html',body='<!doctype html><style>body{margin:0;background:'+bg+'}canvas{width:100vw;height:100vh;display:block}</style><canvas></canvas>'))
 if fail=='missing':pg.route('**/painted/manifest.json',lambda r:r.fulfill(status=404,body='missing'))
 elif fail=='invalid':pg.route('**/painted/manifest.json',lambda r:r.fulfill(status=200,content_type='application/json',body='{"schema":1}'))
 elif fail=='corrupt':pg.route('**/painted/plate-0.png*',lambda r:r.fulfill(status=200,content_type='image/png',body='oops'))
 elif fail=='timeout':pg.route('**/painted/manifest.json',lambda r:None)
 pg.goto(origin+'/probe')
 data=pg.evaluate(boot,dict(enabled=enable,loadWait=wait))
 if wait:
  print('startup',fail or 'normal',data.get('device'),round(data['ms']),data['log'][-2:],flush=True)
  assert not data['err'] and pg.evaluate('mediaCalls')==0 and not pg.issues,pg.issues
  if fail:
   assert data.get('classic') and not data.get('frame') and data['log'][-1]['reason']==('invalid' if fail=='corrupt' else fail),data
  elif enable:
   assert data.get('frame') and data['log'][-1]['status']=='ready',data
 pg.stats=data
 return pg
def draw(pg,spec,path=None,alpha=False):
 v=pg.evaluate('(opts)=>paint(opts)',dict(spec,alpha=alpha))
 if path:
  path.parent.mkdir(exist_ok=True,parents=True)
  if alpha:path.write_bytes(base64.b64decode(v.pop('png').split(',')[1]))
  else:snap(pg,path)
 if v['err'] or pg.issues:raise ValueError([v['err'],pg.issues])
 return v.get('frame')
def recovery():
 out=evidence/'baseline'
 with browser(740,840) as ctx:
  results={}
  for fail in ('missing','invalid','corrupt','timeout'):
   pg=lab(ctx,fail=fail)
   results[fail]=pg.stats;snap(pg,out/('fallback-'+fail+'.png'));pg.close()
  pg=lab(ctx,enable=False)
  results['off']=pg.stats;snap(pg,out/'classic.png')
  for k in ('missing','invalid','corrupt','timeout'):
   assert (out/('fallback-'+k+'.png')).read_bytes()==(out/'classic.png').read_bytes(),k
  (out/'recovery.json').write_text(json.dumps(results,indent=2),'utf8')
def stills(label):
 out=evidence/label
 out.mkdir(parents=True,exist_ok=True)
 with browser(1400,1512) as ctx:
  pg=lab(ctx)
  rows={}
  for idx,(name,ids,p) in enumerate([
    ('wave',['arm_L','arm_R'],{'ParamMouthOpenY':.86}),
    ('idle',['arm_L_idle','arm_R_idle'],{}),
    ('hollow',['arm_both_heart_hollow'],{'ParamMouthOpenY':.86}),
  ]):
   opts=dict(t=2000*idx,ids=ids,p=p)
   draw(pg,opts)
   opts['t']+=1200
   rows[name]=draw(pg,opts,out/(name+'.png'))
   print(name,rows[name]['flipped'],rows[name]['drawCalls'],rows[name].get('firstFlip'),flush=True)
  (out/'stills.json').write_text(json.dumps(rows,indent=2),'utf8')
if __name__=='__main__':
 if sys.argv[1]=='recovery':recovery()
 else:stills(sys.argv[1])
