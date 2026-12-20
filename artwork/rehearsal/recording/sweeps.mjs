/** Deterministic stress of arm + hat while simulated wrists cross. Numeric QA only. */
import {readFileSync,writeFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const [folder,target,n='3200',pick]=process.argv.slice(2);
const load=key=>import(pathToFileURL(resolve(folder,'src/engine/painted',key+'.ts')).href);
const {Painter}=await load('painter');
const {PaintedScene}=await load('scene');
const book=JSON.parse(readFileSync(join(folder,'public/characters/onigiri_mc/painted/manifest.json')));
const gl=new Proxy({drawingBufferWidth:1600,drawingBufferHeight:1000,NO_ERROR:0,getError:()=>0,createVertexArray:()=>({}),createBuffer:()=>({}),createTexture:()=>({}),getUniformLocation:()=>({})},
  {get:(o,k)=>k in o?o[k]:typeof k==='string'&&/^[A-Z0-9_]+$/.test(k)?1:()=>{}});
const gpu=new Painter(gl,book,book.atlases.map(a=>({width:a.width,height:a.height})),()=>({}));
const view={zoom:1,panX:0,panY:0};
const keys=[['arm_R','arm_L'],['prop_trophy','arm_L','arm_R_idle'],['arm_L_idle','arm_R_idle'],['arm_R_wave','prop_trophy'],
 ['arm_R_chopsticks','arm_L_thumbsup'],['arm_R_idle','arm_L'],['arm_R','arm_L_finger_heart'],['arm_L_mini_heart','arm_R_cheer'],
 ['arm_L_thumbsup','prop_glowstick_R'],['arm_L_idle','arm_R_cheer'],['arm_R_chopsticks','prop_feast_bowl_plain'], ['arm_both_heart'],
 ['arm_both_onigiri'], ['arm_both_heart_glow'],['prop_glowstick_R','prop_glowstick_L'], ['arm_R_thumbsup','prop_matsuri_fan'], ['arm_both_heart_hollow']];
const modes=[5,10,15,24,30,60,90], names=['L','R'];
let state=0;const rand=()=>{state=(Math.imul(1664525,state)+1013904223)>>>0;return state/4294967296};
const report={book:book.revision,seed:9912991,hz:modes,sha:{},byMode:{},misses:0,flips:0,bad:{},held:0,error:0,depth:{min:Infinity},frames:0,triangles:0};
for(const key of ['scene','motion','face','salute','painter'])report.sha[key]=createHash('sha256').update(readFileSync(resolve(folder,'src/engine/painted',key+'.ts'))).digest('hex');
for(let trial=0;trial<Number(n);trial++){
 if(pick!==undefined&&trial!==Number(pick)) continue;
 state=(report.seed+trial*278337)>>>0;
 let scene=new PaintedScene();
 const hz=modes[trial%modes.length], len=trial%3===0?3850:2580, primary=trial%10;
 const step=()=>Math.floor(rand()*keys.length);
 const x0=2.9*rand()-.94, y0=2.88*rand()-1.15, turn=1+rand()*4.7;
 const cut=trial%4===1?3500:200+Math.round(rand()*1470),reprise=trial%3===0?cut+86+Math.round(rand()*612):Infinity;
 const table=[primary,step(),step(),step()],delta=38+Math.round(rand()*530);
 const sign=trial%2===0?-1:1;
 let t=0,frames=[];
 for(let i=0;t<=len;i++){
   t=Math.round(1000*i/hz+.38);
   const offset=t<cut?0:trial%4===2?2:Math.min(3,1+Math.floor((t-cut)/delta));
   const choice=table[offset];
   const ids=keys[choice];
   const f=(t*.001*turn), z=trial%5===2?(offset%2?-1:1):Math.sin(f)*sign;
   const p={ParamAngleX:30*z,ParamAngleY:-30*z,ParamAngleZ:30*z,ParamBodyAngleX:15*z,ParamBodyAngleZ:12*z,ParamBodyY:Math.cos(f)*sign,ParamBreath:.9,ParamMouthOpenY:.9,ParamMouthForm:.7,ParamEyeLOpen:1,ParamEyeROpen:1};
   if(trial%13){
     for(const side of names){
       const d=side==='L'?1:-1,u='Arm'+side;
       const phase=(trial%2||d<0)?1:-1;
       p[u+'C']=trial%9||offset!==2?1:0;
       p[u+'EC']=1;
       p[u+'WX']=d*Math.max(-.95,Math.min(1.87,x0+(trial%4?1.62*z*phase:0)));
       p[u+'WY']=Math.max(-1.2,Math.min(1.8,y0+(trial%4?Math.sin(f*1.1-2)*phase*1.51:0)));
       p[u+'EX']=d*(.82+phase*z*.62);
       p[u+'EY']=.62+1.05*phase*Math.cos(f);
     }
   }
   const phase=t<reprise?t:t-reprise;
   if(phase<1950 && !(t>=cut&&t<reprise&&trial%5===0)) p.PaintHatPhase=phase/1950;
   frames.push({t,p,ids});
   gpu.start(view);
   scene.paint(gpu,p,k=>k==='headdress_top_hat'||k.startsWith('shoe_')||ids.includes(k),t);
   gpu.end();
   const diag=gpu.diagnostics,frame=scene.frame;
   report.triangles+=diag.triangles;report.frames++;
   const h=report.byMode[hz]??={frames:0,fail:0};h.frames++;
   if(frame.action.lift>0&&frame.action.reach===1){report.held++;report.error=Math.max(report.error,Math.hypot(frame.action.point[0]-frame.action.pin[0],frame.action.point[1]-frame.action.pin[1]))}
   for(const side of names){
     const a=frame[side], r=(a.x-a.ex)*Math.cos(a.heading)+(a.y-a.ey)*Math.sin(a.heading);
     if(r<report.depth.min)report.depth={min:r,side,trial,t,a};
   }
   if(diag.flipped){
     report.misses++;report.flips+=diag.flipped;h.fail++;
     const type=diag.firstFlip;
     const e=report.bad[type]??={count:0,example:{trial,t,frame,diag,p,ids},trials:[]};
     e.count++;if(e.trials.at(-1)!==trial)e.trials.push(trial);
     if(e.count===1)console.log('first',type,trial,t);
   }
   if(pick!==undefined)console.log(t,frame.action.hand,...names.map(s=>{let a=frame[s];return [a.pose,a.x,a.y,a.ex,a.ey,a.heading].map(t=>typeof t==='number'?t.toFixed(2):t).join(' ')}),diag.firstFlip);
 }
 if(pick!==undefined)writeFileSync(target+'.frames',JSON.stringify(frames));
 if(trial%500===499)console.log('scanned',trial+1,report.frames,report.misses);
}
console.log(report.frames,'submissions',report.misses,'failures',Object.keys(report.bad),'wrist depth',report.depth.min,'pin',report.error);
writeFileSync(target,JSON.stringify(report,null,2));
if(report.misses||report.error>0.001)process.exitCode=1;
