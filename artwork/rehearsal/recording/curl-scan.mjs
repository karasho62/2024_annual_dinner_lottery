/** Chest height hand transitions sampled independently from the animation clock. */
import {pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
import {writeFileSync} from 'node:fs'
const [folder,file]=process.argv.slice(2);
const {ArmMotion}=await import(pathToFileURL(resolve(folder,'src/engine/painted/motion.ts')).href);
const sets=[['arm_R'],['arm_R_chopsticks'],['arm_L_idle','arm_R_idle'],['arm_R_wave','arm_L'],['arm_both_heart_hollow'],['arm_both_heart_glow']];
const pair=sets[4];
const order=['folded','softGrip','arc','curve','dawn','hollow'];
const rank=k=>k==='mic'||k==='chopsticks'?0:order.indexOf(k);
const tally={cases:0,frames:0,steady:0,fast:0,max:0,flip:0,blink:0,wrong:0,short:0,undock:0,examples:{}};
function trial(kind,fps,dx,dy,side,toPair,cut){
 const host=sets[kind],A=toPair?host:pair,B=toPair?pair:host;
 const arm=new ArmMotion(),p={ArmLC:1,ArmRC:1,ArmEC:1,ArmLEC:1,ArmREC:1,ArmLWX:dx,ArmRWX:-dx,ArmLWY:dy,ArmRWY:dy,ArmLEX:.71,ArmREX:-.71,ArmLEY:.6,ArmREY:.6};
 const frame=(keys,t)=>arm.update(p,id=>keys.includes(id),t)[side];
 const first=frame(A,0);
 let track=[],before=first,prev,errors=[];
 if(!toPair && kind>=2 && frame(A,475).pose!=='hollow')throw Error('initial');
 for(let i=-1;i<fps*(cut?2:1.08);i++){
  const t=Math.round(1e3*i/fps);
  const row=i<0?first:frame(cut&&t>=cut?A:B,1200+t);
  if(kind>=2 && toPair && first.pose!=='folded')return;
  if(row.pose==='hollow' && row.kind!=='hollow')errors.push('wrong');
  if(row.pose!==row.kind && row.arrival>.001 && ['mic','chopsticks'].includes(row.kind) && !cut) errors.push('undock');
  if(t>=0){
   const r=rank(row.pose),s=rank(before.pose),diff=r-s;
   const dir=(cut && t>=cut?-1:1)*(toPair?1:-1);
   if(!cut && diff*dir<0 && s>=0 && r>=0 && (kind<2||dy>.45))errors.push('flip');
   if(fps>=24 && s>=0 && r>=0 && Math.abs(diff)>2)errors.push('blink');
   if(fps>=24 && s>=0 && r>=0 && Math.abs(diff)>1)errors.push('short');
   if(!cut && t>800 && row.pose==='hollow'!==toPair)errors.push('wrong');
   if(!cut && t>705 && prev && prev===row.pose && row.pose!==before.pose)errors.push('wrong');
   tally.max=Math.max(tally.max,Math.hypot(row.x-before.x,row.y-before.y));
  }
  if(!track.length||track.at(-1)[1]!==row.pose)track.push([t,row.pose,row.kind,Number(row.heading.toFixed(2)),Number(row.arrival.toFixed(6))]);
  prev=before.pose;before=row;tally.frames++;
 }
 tally.cases++;
 if(!cut)tally.steady++; else tally.fast++;
 for(const t of new Set(errors)){
  tally[t]++; const key=t+':'+(cut?'fast':'steady');
  const e=tally.examples[key]??={num:0,list:[]};e.num++;
  if(e.list.length<4)e.list.push({kind,fps,dx,dy,side,toPair,cut,track})
 }
}
for(const fps of [15,24,25,30,48,50,59.94,60,72,75,80,90,100,120,144,165,200,240]){
 for(let k=0;k<4;k++)for(const x of [.1,.46])for(const y of [.3,.52,.88])for(const dir of [true,false]){
  const side=k<=1?'R':'L';
  for(const cut of [undefined,170,244,316,402,510,641])trial(k,fps,x,y,side,dir,cut);
 }
}
writeFileSync(file,JSON.stringify(tally,null,1));
for(const k in tally.examples) console.log(k,tally.examples[k].num,JSON.stringify(tally.examples[k].list[0].track.map(([t,k])=>t+'='+k)));
delete tally.examples;console.log(tally);
