"""Real candidate renderer. Isolated browser, app-level failure injection only."""
from pilot import *
from hashlib import sha256
out=evidence/'recovery-h'
out.mkdir(parents=True,exist_ok=True)
data={}
asyncJS="""async ({kind,baseline})=>{
 const {engine,gl,cv,report,rig}=api;
 const wait=t=>new Promise(r=>setTimeout(r,t));
 const obj={trace:log};
 const t0=performance.now();
 const sel={t:7000,ids:['arm_L_idle','arm_R_idle'],p:{ParamMouthOpenY:.83,ParamBreath:.5}};
 const draw=()=>{
   const d=paint(sel);
   if(d.err)throw Error('gl '+d.err);
   return d;
 };
 const until=async (expect,drawNow=true)=>{
   const t=performance.now();
   while(performance.now()<t+14000){
     if(drawNow&&!gl.isContextLost())draw();
     if(expect())return;
     await wait(15);
   }
   throw Error(kind+' timeout '+JSON.stringify(log));
 };
 const init=draw();
 const phase=()=>log.at(-1)?.status;
 if(init.frame||!init.classic)throw Error('No held fallback before load');
 const ref=cv.toDataURL();
 let delay;
 if(kind==='late'){
   // A late result even after cancellation. The stale completion must not win.
   const real=fetch;let done=false;
   window.fetch=async function(url,opt){
     if(String(url).endsWith('painted/manifest.json')&&!done){
       done=true;
       const result=await real(url,{...opt,signal:undefined});
       await new Promise(r=>delay=r);
       return result;
     }
     return real(url,opt);
   };
   engine.setPainted(true,report);
   await until(()=>!!delay);
   engine.setPainted(false,report);
   const image=draw();
   if(image.frame || !image.classic||phase()!=='off')throw Error('late off');
   engine.setPainted(true,report);
   await until(()=>phase()==='ready');
   const revision=engine.paintedFrame.revision,n=log.length;
   delay();await wait(220);draw();
   if(!revision||engine.paintedFrame?.revision!==revision||n!==log.length)throw Error('retry replaced');
   obj.revision=revision;
 } else if(kind==='unsupported'){
   engine.painted.rig({...rig,armature:undefined});
   engine.setPainted(true,report);
   draw();
 } else {
   if(kind==='sha'||kind==='revision'||kind==='missing-page'||kind==='oversize'){
     const real=fetch;
     window.fetch=async function(url,opt){
       const body=await real(url,opt);
       if(kind==='missing-page'&&String(url).includes('plate-1.png'))return new Response(null,{status:404});
       if(kind==='oversize'&&String(url).includes('manifest.json'))return new Response(new Uint8Array(205824));
       if(kind==='sha'&&String(url).includes('plate-0.png')){
         const a=new Uint8Array(await body.arrayBuffer());a[a.length-80]^=1;
         return new Response(a,{headers:{'content-type':'image/png'}});
       }
       if(kind==='revision'&&String(url).includes('manifest.json')){
         const m=await body.json();m.revision='1'.repeat(64);
         return new Response(JSON.stringify(m),{headers:{'content-type':'application/json'}});
       }
       return body;
     }
   }
   if(kind==='bitmap'){
     const decode=createImageBitmap;
     window.createImageBitmap=async (...args)=>{
       const im=await decode(...args);
       return {get width(){return im.width+1},get height(){return im.height},close(){im.close();obj.closed=true}};
     }
   }
   if(kind==='initial-draw'){
     const drawElements=gl.drawElements;
     gl.drawElements=function(...args){
       const result=drawElements.apply(gl,args);
       if(engine.painted.active && !engine.painted.active.ready && !obj.injected){
         obj.injected=true;
         gl.viewport(0,0,-1,0); // generates GL_INVALID_VALUE without altering viewport state
       }
       return result;
     }
   }
   engine.setPainted(true,report);
   await until(()=>['ready','fallback'].includes(phase()));
   if(kind==='runtime'){
     const scene=engine.painted.active.scene,original=scene.paint.bind(scene);
     scene.paint=(...args)=>{original(...args);throw Error('simulated failed frame');};
     draw();
   }
   if(kind==='restore'||kind==='restore-bad'){
     const ext=gl.getExtension('WEBGL_lose_context');
     if(!ext)throw Error('NO extension');
     let lost=false,restored=false;
     cv.addEventListener('webglcontextlost',()=>lost=true,{once:true});
     cv.addEventListener('webglcontextrestored',()=>restored=true,{once:true});
     ext.loseContext();await until(()=>lost,false);
     if(phase()!=='loading'||engine.paintedFrame)throw Error('lost without invalidation');
     await wait(175);
     if(kind==='restore-bad'){
       const real=fetch;
       window.fetch=(url,opt)=>String(url).includes('painted/plate-0.png')?Promise.resolve(new Response(null,{status:404})):real(url,opt);
     }
     ext.restoreContext();await until(()=>restored,false);
     await until(()=>['ready','fallback'].includes(phase()));
     obj.lost=lost;obj.restored=restored;
   }
 }
 const expected={'unsupported':'unsupported','runtime':'render','initial-draw':'render','restore-bad':'missing',
 'missing-page':'missing',sha:'invalid',bitmap:'invalid',oversize:'invalid',revision:'invalid'}[kind];
 const frame=draw();
 if(expected){
   if(phase()!=='fallback'||log.at(-1)?.reason!==expected||frame.frame||!frame.classic)throw Error(kind+' '+JSON.stringify(log));
   if(kind==='bitmap'&&!obj.closed)throw Error('leaked decoded image');
   if(kind==='initial-draw'&&(!obj.injected||log.some(x=>x.status==='ready')))throw Error('ready before usable frame');
 }else if(!frame.frame||phase()!=='ready')throw Error('expected painted');
 obj.status=phase();obj.end=frame.frame?.revision||'classic';obj.time=performance.now()-t0;
 obj.equivalent=ref===cv.toDataURL();
 obj.mediaCalls=mediaCalls;
 return obj;
}"""
def run():
 with browser(790,864) as ctx:
  for k in ('revision','sha','missing-page','oversize','bitmap','unsupported','initial-draw','runtime','late','restore','restore-bad'):
   pg=lab(ctx,enable=False)
   d=pg.evaluate(asyncJS,dict(kind=k,baseline='classic'))
   p=out/(k+'.png')
   snap(pg,p)
   d['screenshot']=sha256(p.read_bytes()).hexdigest()
   d['issues']=pg.issues
   assert not pg.issues and d['mediaCalls']==0,(k,pg.issues)
   assert d['end']!='classic' or d['equivalent'],(k,d)
   data[k]=d
   (out/'extra.json').write_text(json.dumps(data,indent=2),'utf8')
   print(k,d['end'],d['equivalent'],d['trace'][-1],flush=True)
   pg.close()
if __name__=='__main__':
 import pilot
 pilot.evidence=out
 (out/'baseline').mkdir(exist_ok=True)
 recovery()
 run()
 print('verified',len(data)+5)
