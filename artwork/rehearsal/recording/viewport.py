"""Isolated matching views for the original browser engines and the candidate.
A rendering probe uses the real engine and local rig. No device or live data.
"""
from qa import *
from time import perf_counter
library=Path('D:/2024_annual_dinner_lottery/blender/onigiri_v25')
engine_boot="""async ({variant,hold})=>{
const zero=performance.now();
const {Live2DWebGLRenderer}=await import('/src/engine/webglRenderer.ts');
const {parseRigManifest}=await import('/src/characters/parseRig.ts');
const {createDefaultParams}=await import('/src/types/live2d.ts');
const rig=parseRigManifest(await (await fetch('./characters/onigiri_mc/rig.json')).json(),'onigiri_mc');
const cv=document.querySelector('canvas');
cv.width=innerWidth;cv.height=innerHeight;
const gl=cv.getContext('webgl2',{alpha:true,antialias:true,premultipliedAlpha:true,stencil:true,preserveDrawingBuffer:hold});
const gpu=gl.getExtension('WEBGL_debug_renderer_info');
const device={renderer:gl.getParameter(gpu?gpu.UNMASKED_RENDERER_WEBGL:gl.RENDERER),size:gl.getParameter(gl.MAX_TEXTURE_SIZE)};
const params=createDefaultParams(),view={zoom:1,panX:0,panY:0,showMeshWireframe:false,showPivots:false,showBounds:false,backgroundStyle:'transparent'};
const log=[];
const report=(status,reason)=>log.push({status,reason});
const engine=new Live2DWebGLRenderer(cv,{onContextRestored:()=>engine.loadRig(rig)});
const volume=variant==='R27'?new (await import('/src/engine/volumeSession.ts')).VolumeSession(cv,false,'3d',report):null;
if(variant==='painted')engine.setPainted(true,report);
if(volume)engine.volume=volume;
await engine.loadRig(rig);
window.api={gl,cv,engine,volume,rig,view,params};
const idsList=rig.parts.filter(p=>/^(arm_|prop_)/.test(p.id)).map(p=>p.id);
let last='-';
window.runView=({t,ids=['arm_L','arm_R'],p={},opt={}}={})=>{
 const key=ids.join('|');
 if(last!==key){
   last=key;
   const parts=Object.fromEntries(idsList.map(id=>[id,{visible:ids.includes(id),opacity:1}]));
   engine.updatePartState(parts);
 }
 const pose={...params,...p},framing={...view,...opt};
 const render=()=>engine.render(pose,framing);
 if(t===undefined)render();
 else {const clock=performance.now;performance.now=()=>10000+t;try{render()}finally{performance.now=clock}}
};
window.area=()=>{
 const w=cv.width,h=cv.height;
 const s=new Uint8Array(w*h*4);
 gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,s);
 let minX=w,maxX=0,top=h,bottom=0,n=0;
 for(let y=0;y<h;y++) for(let x=0;x<w;x++)if(s[(w*(h-1-y)+x)*4+3]>195){
   n++;top=Math.min(top,y);bottom=Math.max(bottom,y);minX=Math.min(minX,x);maxX=Math.max(maxX,x);
 }
 return {w,h,n,minX,maxX,top,bottom,length:bottom-top+1,cx:(maxX+minX)/2};
};
let first=0;
for(let i=0;performance.now()<zero+19000;i++){
 runView();
 if(!i)first=performance.now()-zero;
 const status=log.at(-1)?.status;
 if(status==='fallback')throw Error(JSON.stringify(log));
 if(variant==='painted'?!!engine.paintedFrame:volume?volume.active:true){
  return {first,ready:performance.now()-zero,version:rig.version,variant,device,frame:engine.paintedFrame,
     armature:!!engine.armFrame,log,w:cv.width,h:cv.height,dpr:devicePixelRatio,err:gl.getError()};
 }
 await new Promise(requestAnimationFrame);
}
throw Error('startup timeout')
}"""
def view(ctx,variant,hold=True,color='#f9f8f6',init='',origin=None):
 if not origin:origin=candidate if variant=='painted' else frozen
 pg=page(ctx)
 pg.on('console',lambda msg:print('webgl',msg.text[:240],flush=True) if 'INVALID' in msg.text else None)
 pg.route_web_socket('**/*',lambda ws:None)
 if init:pg.add_init_script(init)
 pg.route(origin+'/probe',lambda r:r.fulfill(status=200,content_type='text/html',body='<!doctype html><style>body{margin:0;background:'+color+'}canvas{width:100vw;height:100vh;display:block}</style><canvas></canvas>'))
 if variant in ('v2.2','v2.3','v2.4','v2.1','v2'):
  src=root/'legacy'/variant/'public'/'characters'/'onigiri_mc'
  def fixture(route):
   name=urlsplit(route.request.url).path.split('/onigiri_mc/')[-1]
   file=(src/name).resolve()
   if file.is_relative_to(src) and file.suffix in ('.json','.png') and file.is_file():
    return route.fulfill(path=file)
   return route.fulfill(status=404,body='isolated exercise')
  pg.route('**/characters/onigiri_mc/**',fixture)
 pg.goto(origin+'/probe')
 result=pg.evaluate(engine_boot,{'variant':variant,'hold':hold})
 if result['err'] or pg.issues or pg.evaluate('mediaCalls'):raise RuntimeError(result,pg.issues)
 pg.stats=result
 return pg
cases=[('hollow',['arm_both_heart_hollow']),('wave',['arm_L','arm_R']),('idle',['arm_L_idle','arm_R_idle'])]
framing="""({ids,p,t,target,baseline,fx})=>{
 let opts={zoom:.80,panX:0,panY:0};
 for(let i=0;i<63;i++)runView({t:t+20*i,ids,p,opt:opts});
 const bounds=[];
 for(let i=0;i<6;i++){
  runView({t:t+1280,ids,p,opt:opts});
  const a=area(); bounds.push({a,opts:{...opts}});
  if(a.n<400) throw Error(JSON.stringify(a));
  if(i<2)opts.zoom*=target/a.length;
  else{
    if(!fx && i===2)opts.panX+=2*(a.w/2-a.cx)/a.w;
    else if(fx) opts.panX=fx.panX;
    opts.panY+=2*(a.bottom-baseline)/a.h;
  }
 }
 const geom=area();
 return {bounds,geom,opts,frame:api.engine.paintedFrame,fault:api.gl.getError()};
}"""
def compare(tag,variants,w=1970,h=1650):
 out=evidence/tag;out.mkdir(parents=True,exist_ok=True)
 with browser(w,h) as ctx:
  for v in variants:
   pg=view(ctx,v)
   data={'stats':pg.stats,'cases':{}}
   first=None
   for i,(k,ids) in enumerate(cases):
    p={'ParamMouthOpenY':0 if k=='idle' else .86,'ParamMouthForm':.25,'ParamBreath':.5}
    row=pg.evaluate(framing,dict(ids=ids,p=p,t=2200*i,target=round(h*.875),baseline=round(h*.94),fx=first))
    if not first:first=row['opts']
    snap(pg,out/(v+'-'+k+'.png'))
    print(v,k,row['geom'],row['opts'],flush=True)
    assert not row['fault'] and not pg.issues,pg.issues
    data['cases'][k]=dict(row,ids=ids,p=p)
   (out/(v+'.json')).write_text(json.dumps(data,indent=2),'utf8')
   pg.close()
if __name__=='__main__':
 compare(sys.argv[1],sys.argv[2:] or ['v2.2','v2.3','v2.4','R27','painted'])
