// Local audition. No runtime import, remote resources, camera or microphone.
import {Painter} from './src/engine/painted/painter.ts'
import {parseBook} from './src/engine/painted/book.ts'
import {PaintedScene, requiredSprites} from './src/engine/painted/scene.ts'
import {HostPose,hatBlockReason} from './src/engine/poseIntent.ts'
import {createDefaultParams,EXPRESSION_PRESETS,resolveExpressionParams} from './src/types/live2d.ts'

const $=id=>document.getElementById(id), $$=q=>[...document.querySelectorAll(q)]
const {book,plots,parts,poses,props,voice,clip}=ARCHIVE
const names=new Map(poses),defaults=createDefaultParams()
const base=Object.fromEntries(parts.filter(([id])=>!/^(arm_|prop_)/.test(id)))
const all=new Set(parts.map(([id])=>id))
const cv=$('view'),stage=$('stage'),ctl=new HostPose(all,props),ms=performance.now.bind(performance)
const pressed=(el,b)=>el.setAttribute('aria-pressed',String(!!b))
const text=(id,s)=>{let el=$(id);if(el.textContent!==s)el.textContent=s}
const active=o=>Object.keys(o).filter(k=>o[k]&&names.has(k))
const describe=id=>names.get(id)||''
const trim=(n,l,h)=>Math.min(h,Math.max(l,n))
const decode=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0))
const sha=async a=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',a)),n=>n.toString(16).padStart(2,'0')).join('')
const say=new Audio(URL.createObjectURL(new Blob([decode(voice)],{type:'audio/wav'})))
const line=new Audio(URL.createObjectURL(new Blob([decode(ARCHIVE.line)],{type:'audio/wav'})))
let speech=null
function endSpeech(msg){
 if(!speech)return
 speech=null
 line.pause();line.currentTime=0
 pressed($('name'),false);text('name','模拟读名')
 $('hat').disabled=$('beat').disabled=false
 $('time').value=0;dirty=true
 if(msg)note(msg)
}
function startSpeech(){
 if(speech){endSpeech('已停止读名');return}
 if(!scene.frame || warm)return
 exitClip();note('')
 const delay=scene.frame.nameLead?370:0
 speech={start:stageTime,lead:delay,phase:delay?'prepare':'play'}
 hat=beat=blink=-5000;focus=null;pressedHand=null;dragAmt=0;$('target').hidden=true
 pressed($('name'),true);text('name','停止读名')
 $('hat').disabled=$('beat').disabled=true
 dirty=true
 if(!delay)startPhrase(speech)
}
function startPhrase(token){
 token.phase='play';dirty=true
 line.currentTime=0
 line.play().catch(()=>{if(token===speech)endSpeech('语音未能播放，请检查浏览器的声音权限')})
}
function readName(t){
 const item=speech
 if(!item)return
 if(item.phase==='prepare' && t-item.start>=item.lead)startPhrase(item)
 if(item.phase==='play' && line.ended){
   item.phase='rest';item.finish=t;dirty=true
 }
 if(item.phase==='rest' && t-item.finish>430){endSpeech('读名结束，恢复当前选择');return}
 const early=item.phase==='prepare',reading=item.phase==='play'
 const seconds=reading?line.currentTime:0
 const time=reading?2.110+seconds:early?1.86:3.97
 const p={...defaults,...clip[Math.min(239,Math.round(time*60))].p}
 p.ParamArmR=p.ParamArmL=p.ArmRC=p.ArmLC=0
 p.PaintPreparing=early?1:0;p.PaintReading=early?0:1
 p.PaintHatPhase=p.PaintGroovePhase=-1
 if(!reading)p.ParamMouthOpenY=0
 text('mode',early?'先收道具':reading?'读名保护':'稍停')
 text('subtitle',early?'收回道具，举起麦克风':reading?'欢迎，幸运嘉宾！':'回到最新选择')
 $('time').value=10*Math.min(1,(t-item.start)/(item.lead+(line.duration||1.83)*1000+430))
 return p
}
let gl,gpu,scene=new PaintedScene(),epoch=0,request=0,idleClock=0,last,dirty=true,frames=0,clock=0
let zoom=0,wire=false,light=false,breath=true,mood=null,observation='',locked=false,blink=-5000,wink=false
let hat=-5000,beat=-5000,focus=null,pressedHand=null,dragAmt=0,trail={x:0,y:0},stageTime=0
let performing=false,playingAt=0,clipId=-1,feedback,run=0,flips=0,params={},current={},warm=true
function note(s){clearTimeout(feedback);text('message',s);if(s)feedback=setTimeout(()=>text('message',''),2450)}
function changeTab(el){
 for(const b of $$('#tabs button'))pressed(b,b===el)
 for(const p of $$('[data-page]'))p.hidden=p.dataset.page!==el.dataset.for
}
function exitClip(end=false){
 if(!performing)return
 run++;say.pause();performing=false;clipId=-1;text('reel','▶　演一遍十秒')
 $('time').value=0;dirty=true
 if(end)note('演出结束，已回到试演手位')
}
function stopAuto(){
 observation='';ctl.clearCamera()
}
function prepare(manual=true){exitClip();if(manual)stopAuto();dirty=true;note('')}
function pose(ids){
 prepare();ctl.replace('operator',ids)
}
function setMood(expr){
 mood=expr
 const p=expr?resolveExpressionParams(expr):{ParamMouthOpenY:.86,ParamMouthForm:.25}
 $('open').value=p.ParamMouthOpenY??0;$('smile').value=p.ParamMouthForm??.25
 for(const el of $$('#moods button'))pressed(el,el.dataset.mood===(mood?.id||'photo'))
}
function build(){
 poses.forEach(([k,label],i)=>{
   const b=document.createElement('button');b.textContent=label;b.dataset.key=k;b.title=label;pressed(b,false)
   b.onclick=()=>{
     prepare();if(k.startsWith('arm_')){
       if(k==='arm_R'&&ctl.selected.includes(k))ctl.edit({arm_R_idle:true})
       else ctl.edit({[k]:true})
     } else ctl.edit({[k]:!current[k]})
   }
   $(i<6?'left':i<12?'right':i<16?'both':'items').append(b)
 })
 for(const expr of [null,...EXPRESSION_PRESETS]){
   const b=document.createElement('button');b.textContent=expr?.nameZh||'原画笑容';b.dataset.mood=expr?.id||'photo'
   b.onclick=()=>{prepare(false);setMood(expr)}
   $('moods').append(b)
 }
 setMood(null)
 for(const b of $$('#tabs button'))b.onclick=()=>changeTab(b)
 for(const b of $$('#observed button'))b.onclick=()=>{
   prepare();observation=b.dataset.watch
   if(observation)ctl.observe({[observation]:true},false)
 }
 $('lock').onchange=()=>{prepare(false);locked=$('lock').checked}
 $('host').onclick=()=>pose([])
 $('rest').onclick=()=>pose(['arm_L_idle','arm_R_idle'])
 $('remove').onclick=()=>{
   if(performing)exitClip()
   prepare()
   const now=ctl.resolve({micLocked:locked})
   if(!now.arm_R||props.some(o=>now[o.id]&&o.autoArmR==='arm_R'))return note('右手当前没有麦克风')
   ctl.edit({arm_R_idle:true});locked=false;$('lock').checked=false
 }
 $('party').onclick=()=>{prepare(false);ctl.celebrate(!ctl.celebrating,locked)}
 $('hat').onclick=()=>{
   prepare(false)
   if(hat>=0&&stageTime-hat<1950){hat=-5000;return}
   const why=hatBlockReason(props,Object.fromEntries(Object.entries(ctl.resolve({micLocked:locked})).map(([k,visible])=>[k,{visible}])))
   if(why)note(why==='no-hat'?'戴头带时改为点头致意':'双手占用，改为点头致意')
   hat=stageTime;beat=-5000
 }
 $('beat').onclick=()=>{prepare(false);beat=stageTime-beat<2250?-5000:stageTime;hat=-5000}
 for(const k of ['turn','tilt','open','smile'])$(k).oninput=()=>prepare(false)
 $('blink').onclick=()=>{prepare(false);blink=stageTime;wink=false}
 $('wink').onclick=()=>{prepare(false);blink=stageTime;wink=true}
 $('square').onclick=()=>{prepare(false);$('tilt').value=$('turn').value='0';breath=false;idleClock=0}
 $('breath').onclick=()=>{prepare(false);breath=!breath}
 $('bg').onclick=()=>{light=!light;stage.classList.toggle('light',light);text('bg',light?'深底':'浅底');pressed($('bg'),light)}
 $('wire').onclick=()=>{wire=!wire;pressed($('wire'),wire)}
 $('zoom').onclick=()=>{zoom=(zoom+1)%3;text('zoom',['近景','脸部','全身'][zoom]);pressed($('zoom'),zoom);focus=null;pressedHand=null;$('target').hidden=true}
 $('name').onclick=startSpeech
 $('reset').onclick=()=>{
   endSpeech();pose([]);hat=beat=blink=-5000;locked=false;breath=true;idleClock=0
   $('tilt').value=$('turn').value='0';$('lock').checked=false;setMood(null)
   if(light)$('bg').click()
   if(wire)$('wire').click()
   while(zoom)$('zoom').click()
   dragAmt=0;focus=null;pressedHand=null;$('target').hidden=true;changeTab($$('#tabs button')[0])
 }
 $('reel').onclick=async()=>{
   if(performing)return exitClip()
   endSpeech();prepare(false);const ticket=++run
   scene=new PaintedScene();performing=true;playingAt=stageTime;hat=beat=blink=-5000
   focus=null;pressedHand=null;dragAmt=0;$('target').hidden=true
   say.currentTime=0;clipId=-1;text('reel','■　停止演出')
   try{await say.play()}catch{if(ticket===run&&performing){exitClip();note('浏览器未允许播放音频，请再次点击')}}
 }
 say.addEventListener('ended',()=>{if(performing)exitClip(true)})
 window.addEventListener('keydown',e=>{
   if(e.key==='Escape'){exitClip();endSpeech()}
 })
}

function view(){
 const w=cv.width,h=cv.height
 const scale=Math.min(w/2336,h/2512),fit=zoom===0?1:zoom===1?Math.min(w/2130,h/1550)/scale:Math.min(w/1460,h/1130)/scale
 const room=zoom===0&&stage.clientHeight<556&&stage.clientWidth<660 ? .088 :0
 const z=fit*(1-room),s=z*scale
 const cy=[1182,1015,743][zoom]-h*room/(2*s)
 return {zoom:z,panX:0,panY:(cy-1182)*2*s/h,showMeshWireframe:wire,cy,s}
}
function pointer(ev){
 const box=cv.getBoundingClientRect(),v=view()
 const sx=ev.clientX-box.x,sy=ev.clientY-box.y
 $('target').style.left=sx+'px';$('target').style.top=sy+'px'
 return {x:(sx/box.width-.5)*cv.width/v.s+864,y:(sy/box.height-.5)*cv.height/v.s+v.cy}
}
function bindDrag(){
 cv.addEventListener('pointerdown',ev=>{
   if(!ev.isPrimary||ev.button!==0||!scene.frame||performing||speech)return
   prepare(false);cv.setPointerCapture(ev.pointerId);focus=pointer(ev)
   const f=scene.frame;pressedHand=f.L.pair?'both':focus.x>=855?'L':'R'
   const side=pressedHand==='L'?1:-1,target=f[pressedHand==='L'?'L':'R']
   const assign=pressedHand!=='both'&&target.kind==='idle'
   focus.wx=855+side*target.x;focus.wy=target.y;focus.side=pressedHand;focus.lastId=ev.pointerId
   if(assign)note('拖动放松的腕点，换成挥手可向上抬高')
   $('target').hidden=false;trail={x:0,y:0};dragAmt=pressedHand==='both'?1:0
 })
 cv.addEventListener('pointermove',ev=>{
   if(!focus||!pressedHand||ev.pointerId!==focus.lastId)return
   const pos=pointer(ev);trail.x=pos.x-focus.x;trail.y=pos.y-focus.y
 })
 function release(ev){
   if(!focus||focus.lastId!==ev.pointerId)return
   pressedHand=null;$('target').hidden=true
 }
 for(const n of ['pointercancel','pointerup','lostpointercapture'])cv.addEventListener(n,release)
}
function adjust(p,dt){
 if(!focus)return
 const dx=trail.x,dy=trail.y
 if(focus.side==='both'){
    const left=scene.frame?.L?.pair
    if(!left){focus=null;pressedHand=null;$('target').hidden=true;return}
    const gain=1-Math.exp(-dt/90)
    focus.fx=focus.fx===undefined?0:focus.fx+(dx/1116-focus.fx)*gain
    focus.fy=focus.fy===undefined?0:focus.fy+(dy/1116-focus.fy)*gain
    if(!pressedHand){focus.fx*=1-gain;focus.fy*=1-gain}
    Object.assign(p,{ArmLC:dragAmt,ArmRC:dragAmt,ArmLWX:.22+focus.fx,ArmRWX:-.22+focus.fx,ArmLWY:.36+focus.fy,ArmRWY:.36+focus.fy})
 }else{
    const s=focus.side,dir=s==='L'?1:-1
    const wy=trim((focus.wy+dy-1240)/369,-.95,1.25)
    const wx=trim(((focus.wx+dx-855)*dir-558-(wy>.68?57:0))/252+.5,-.65,1.72)
    p['Arm'+s+'WX']=wx*dir;p['Arm'+s+'WY']=wy;p['Arm'+s+'C']=dragAmt
    p['Arm'+s+'EX']=dir*trim(.8+(wx-.6)*.22,.58,1.09);p['Arm'+s+'EY']=trim(.5+wy*.36,-.28,1.14);p['Arm'+s+'EC']=dragAmt*.8
 }
 dragAmt+=(Number(!!pressedHand)-dragAmt)*(1-Math.exp(-dt/(pressedHand?68:103)))
 if(!pressedHand&&dragAmt<.007){focus=null;dragAmt=0}
}
function uiState(patch,p){
 const selected=active(patch),pair=selected.find(k=>k.startsWith('arm_both'))
 const hand=s=>selected.find(k=>props.some(o=>o.id===k&&o['autoArm'+s]))||selected.find(k=>k.startsWith('arm_'+s))
 const l=hand('L'),r=hand('R')
 const hands=pair?'双手 · '+describe(pair):'左 '+(describe(l)||'—')+'　右 '+(describe(r)||'—')
 text('hands',speech?'恢复后 · '+hands:hands)
 $('remove').disabled=!performing&&r!=='arm_R'
 $('remove').title=r==='arm_R'?'右手放下麦克风，保留左手选择':'右手当前没有麦克风'
 const accessories=selected.filter(id=>props.some(o=>o.id===id&&!o.autoArmL&&!o.autoArmR)).map(describe)
 text('intent',speech?'读名期间可改选道具，结束后按最新选择恢复。':performing?'根据原样片参数实时绘制，随时点手型可接管。':(observation?'模拟识别 '+describe(observation)+'　':ctl.selected.length||ctl.celebrating?'手动选择　':'默认主持　')+(locked?'麦克风保护　':'')+(accessories.length?accessories.join(' · '):'无附加装饰'))
 for(const b of $$('[data-key]')){
    const id=b.dataset.key,own=id.startsWith('prop_')||pair===id||l===id||r===id
    pressed(b,own&&patch[id])
 }
 for(const b of $$('[data-watch]'))pressed(b,!performing&&observation===b.dataset.watch)
 pressed($('breath'),breath);pressed($('party'),!performing&&ctl.celebrating)
 text('party',ctl.celebrating?'撤去庆祝':'一键全开')
 current=patch
}
function clockTick(dt){
 const t=stageTime
 if(breath)idleClock+=dt
 let vis,p
 if(performing){
   const i=Math.min(599,Math.floor(say.currentTime*60))
   const sample=clip[i];p={...defaults,...sample.p};vis={...base}
   for(const id of sample.ids)vis[id]=true
   if(i!==clipId){$('time').value=say.currentTime;dirty=dirty||!clip[clipId]||clip[clipId].ids.join()!=sample.ids.join();clipId=i}
   const cue=i<108?'举手问好':i<239?'读名 · 保留麦克风':i<308?'撤麦，放松双手':i<356?'指尖合拢':i<529?'空心爱心 · 胸前跟随':i<562?'松手':'回到主持姿势'
   text('subtitle',say.currentTime.toFixed(1)+' s　'+cue)
   text('mode','十秒试演')
 }else{
   const patch=ctl.resolve({micLocked:locked})
   vis={...base,...patch}
   if(mood?.partOverrides)for(const [id,b] of Object.entries(mood.partOverrides))if(!/^(prop_|arm_|headdress_)/.test(id))vis[id]=b
   const u=breath?idleClock:0
   p={...defaults,...(mood?resolveExpressionParams(mood):{})}
   const close=x=>1-Math.pow(Math.max(0,1-((x-107)/107)**2),2)
   const cycle=breath?close((idleClock+1720)%3960):1,manual=close(t-blink)
   p.ParamEyeLOpen*=Math.min(cycle,manual);p.ParamEyeROpen*=Math.min(cycle,wink?1:manual)
   p.ParamAngleX=(p.ParamAngleX||0)+Number($('turn').value)+Math.sin(u*.0014)*2
   p.ParamBodyAngleZ=(p.ParamBodyAngleZ||0)+Number($('tilt').value)*.53+Math.sin(u*.0016)*.56
   p.ParamAngleZ=(p.ParamAngleZ||0)+Number($('tilt').value)*.76
   p.ParamBreath=.5+Math.sin(u*.002)*.29
   p.ParamMouthOpenY=Number($('open').value);p.ParamMouthForm=Number($('smile').value)
   if(t-hat<1950)p.PaintHatPhase=(t-hat)/1950
   if(t-beat<2250)p.PaintGroovePhase=(t-beat)/2250
   if(pressedHand!=='L'&&lively(patch))p.ParamArmL=.24*Math.sin(u*.0056)
   adjust(p,dt)
   text('mode',p.PaintHatPhase!==undefined?'敬礼':p.PaintGroovePhase!==undefined?'律动':observation?'模拟输入':pressedHand?'手腕跟随':wire?'网格检查':'实时试演')
   text('subtitle',pressedHand?(pressedHand==='both'?'双手共用中心，松开可回正':'腕点已接入，松开可回位'):'按住手套或双手中心，拖动试试')
 }
 if(speech)p=readName(t)??p
 if(dirty){uiState(vis,p);dirty=false}
 return {vis,p}
}
function lively(s){return s.arm_L&&!props.some(o=>o.autoArmL&&s[o.id])}

function shader(g,vert,frag){
 const p=g.createProgram()
 for(const [type,source] of [[g.VERTEX_SHADER,vert],[g.FRAGMENT_SHADER,frag]]){
  const s=g.createShader(type);g.shaderSource(s,source);g.compileShader(s)
  if(!g.getShaderParameter(s,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(s))
  g.attachShader(p,s);g.deleteShader(s)
 }
 g.linkProgram(p)
 if(!g.getProgramParameter(p,g.LINK_STATUS))throw Error(g.getProgramInfoLog(p))
 return p
}
function resize(){
 const b=stage.getBoundingClientRect()
 const scale=Math.min(devicePixelRatio*1.33,2.5,2400/b.width,2180/b.height)
 const w=Math.round(b.width*scale),h=Math.round(b.height*scale)
 if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h;gl.viewport(0,0,w,h)}
}
function fail(e){
 endSpeech()
 cancelAnimationFrame(request);request=0;exitClip()
 $('cover').hidden=false;$('back').hidden=false
 $('cover').querySelector('strong').textContent='暂时无法试演'
 text('status','本地载入失败');$('status').classList.remove('ok')
 text('explain',(e?.message||'请在启用硬件加速的 Chrome 或 Edge 中打开。')+' 可直接看录好的样片。')
 console.error(e)
}
function draw(now){
 try{
  if(gl.isContextLost())return
  const dt=last===undefined?16.6667:Math.max(0,Math.min(64,now-last));last=now
  stageTime+=dt
  const {p,vis}=clockTick(dt);params=p
  gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT)
  gpu.start(view());scene.paint(gpu,p,id=>!!vis[id],stageTime);gpu.end()
  const d=gpu.diagnostics
  if(d.flipped)flips+=d.flipped
  frames++
  if(now-clock>900||warm){
   if(warm){
    if(gl.getError())throw Error('显卡未能完成第一帧。')
    $('cover').hidden=true;text('status','本机运行');$('status').classList.add('ok');warm=false
   }else text('stats',Math.round(1000*frames/(now-clock))+' FPS')
   clock=now;frames=0
  }
  request=requestAnimationFrame(draw)
 }catch(e){fail(e)}
}
async function load(){
 const token=++epoch,bitmaps=[]
 try{
  const checked=parseBook(book,requiredSprites)
  const {revision,...layout}=checked
  if(!crypto.subtle||await sha(new TextEncoder().encode(JSON.stringify(layout)))!==revision)throw Error('清单校验失败。')
  for(const [i,a] of checked.atlases.entries()){
   if(Math.max(a.width,a.height)>gl.getParameter(gl.MAX_TEXTURE_SIZE))throw Error('显卡贴图尺寸不足。')
   const bytes=decode(plots[i])
   if(a.sha256!==await sha(bytes))throw Error('精绘图集损坏。')
   const b=await createImageBitmap(new Blob([bytes],{type:'image/png'}),{premultiplyAlpha:'premultiply',colorSpaceConversion:'none',imageOrientation:'none'})
   bitmaps.push(b)
   if(b.width!==a.width||b.height!==a.height)throw Error('图集尺寸不匹配。')
  }
  if(token!==epoch||gl.isContextLost())return
  resize()
  gpu=new Painter(gl,checked,bitmaps,shader)
  warm=true;dirty=true;last=undefined;draw(ms())
 }catch(e){if(token===epoch)fail(e)}
 finally{for(const b of bitmaps)b.close()}
}
try{
 gl=cv.getContext('webgl2',{alpha:true,premultipliedAlpha:true,antialias:true,stencil:true,preserveDrawingBuffer:true})
 if(!gl)throw Error('需要支持 WebGL 2 的浏览器和显卡。')
 cv.addEventListener('webglcontextlost',e=>{
   e.preventDefault();++epoch;cancelAnimationFrame(request);exitClip();endSpeech();stopAuto()
   hat=beat=blink=-5000;focus=pressedHand=null;dragAmt=0;$('target').hidden=true
   scene=new PaintedScene();$('cover').hidden=false;text('status','正在恢复画面')
 })
 cv.addEventListener('webglcontextrestored',load)
 new ResizeObserver(resize).observe(stage)
 Object.defineProperty(window,'audition',{get:()=>({revision:book.revision,frame:scene.frame,d:gpu?.diagnostics,flips,params,selected:ctl.selected,speech:speech?.phase||'',lineTime:line.currentTime,display:active(current),observed:observation,stageTime,clipId,playing:performing,phase:stageTime-hat})})
 build();bindDrag();load()
}catch(e){fail(e)}
