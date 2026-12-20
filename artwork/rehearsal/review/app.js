'use strict';
const $=id=>document.getElementById(id),clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
const rootLinks=['screen','reference','hands','motion','proof'];
function reset(id){let n=$(id);n.replaceChildren();return n}
function tag(t,p,label,cls){let n=document.createElement(t);if(cls)n.className=cls;if(label!=null)n.textContent=label;p.appendChild(n);return n}
function list(id,items,act,start=0){
  const parent=reset(id);
  const choose=i=>Array.from(parent.children).forEach((b,k)=>b.setAttribute('aria-pressed',k===i));
  items.forEach((item,i)=>{
    const b=tag('button',parent);
    if(typeof item==='string')b.textContent=item;
    else{b.append(item[0]);tag('small',b,item[1])}
    b.addEventListener('click',()=>{choose(i);act(i)});
  });
  choose(start);return choose;
}
function syncButton(id,btn){
  const m=$(id),b=$(btn);
  const label=()=>b.textContent=m.paused||m.ended?'▶ 播放':'Ⅱ 暂停';
  b.onclick=()=>{if(m.paused||m.ended)m.play().catch(e=>{if(e.name!=='AbortError')b.textContent='请打开原片'});else m.pause()};
  ['play','pause','ended','loadeddata','emptied'].forEach(k=>m.addEventListener(k,label));
}
function seek(v,t){if(!Number.isFinite(v.duration)){v.addEventListener('loadedmetadata',()=>seek(v,t),{once:true});return}
  v.currentTime=clamp(t,0,v.duration-.003);
}
function transport(name,prev,next,speed,btn,frame,render){
  let v=$(name);
  const step=d=>{v.pause();seek(v,(Math.floor(v.currentTime*frame()+.005)+d+.12)/frame())};
  $(prev).onclick=()=>step(-1);$(next).onclick=()=>step(1);
  $(speed).onchange=()=>v.playbackRate=+$(speed).value;
  v.onloadedmetadata=()=>{v.playbackRate=+$(speed).value;render()};
  syncButton(name,btn);v.onseeked=render;v.ontimeupdate=render;
  return step;
}
const film=$('film'),sub=$('excerpt');
let active=0,currentChapter=0,scene;
function showClock(){
  let t=film.currentTime;const item=data.films[active];
  $('clock').textContent=t.toFixed(2).padStart(5,'0')+' / 10.00';
  const idx=item.notes.reduce((i,row,k)=>t>=row[0]-.0001?k:i,0);
  if(idx!==currentChapter){currentChapter=idx;lightChapter(idx)}
}
function lightChapter(k){[...$('chapters').children].forEach((n,i)=>n.setAttribute('aria-pressed',k===i))}
function switchFilm(i){
  film.pause();const entry=data.films[i];
  if(i!==active){film.removeAttribute('poster');film.src=entry.url;film.load()}
  active=i;currentChapter=0;$('title').textContent=entry.name;$('desc').textContent=entry.text;
  $('raw').href=entry.url;$('vf').textContent=entry.res+'　'+entry.fps+' fps';
  const p=reset('chapters');entry.notes.forEach(([t,n,d])=>{
    const b=tag('button',p);tag('span',b,t.toFixed(2));tag('b',b,n);tag('span',b,d);
    b.onclick=()=>{seek(film,t+.001);showClock()};
  });lightChapter(0);showClock();
}
list('films',data.films.map(x=>[x.name,x.line]),switchFilm);
const frameStep=transport('film','prev','next','pace','toggle',()=>data.films[active].fps,showClock);switchFilm(0);
const subject=$('compareBox'),areas=[['指尖与内孔',862,1427,863],['领结',860,1174,710],['眼神',859,744,908],['袖口',1231,1514,580],['鞋带',621,2169,530]];
let region=0,ref=0;
function split(n){
  n=Math.round(clamp(n,0,100));$('split').value=n;$('percent').textContent=n+'%';
  $('mask').style.clipPath='inset(0 '+(100-n)+'% 0 0)';
  $('cut').style.left=n+'%';$('cut').hidden=n===0||n===100;
}
$('split').oninput=()=>split(+$('split').value);
$('original').onclick=()=>split(100);$('current').onclick=()=>split(0);$('flip').onclick=()=>split(+$('split').value>50?0:100);
subject.onkeydown=e=>{if(e.key.startsWith('Arrow')){split(+$('split').value+(e.key==='ArrowRight'?3:-3));e.preventDefault()}};
function scrub(el,fn){
  function update(e){const r=el.getBoundingClientRect();fn(clamp((e.clientX-r.x)/r.width,0,1),clamp((e.clientY-r.y)/r.height,0,1))}
  el.onpointerdown=e=>{el.setPointerCapture(e.pointerId);update(e)};
  el.onpointermove=e=>{if(el.hasPointerCapture(e.pointerId))update(e)};
}
scrub(subject,x=>split(100*x));
function local(id,w,h,x,y,z){
  const img=$(id),box=img.parentNode,W=box.clientWidth,H=box.clientHeight;
  const left=clamp(W*.5-x*z,Math.min(W-w*z,0),0),top=clamp(H*.5-y*z,Math.min(H-h*z,0),0);
  Object.assign(img.style,{width:(w*z)+'px',left:left+'px',top:top+'px'});return [left,top,W,H];
}
function cropRef(i){
 region=i;const [,x,y,w]=areas[i],scale=$('detailA').parentNode.clientWidth/w;
 for(const name of ['detailA','detailB'])local(name,1728,2364,x,y,scale);
}
function reference(i){
 ref=i;let e=data.ref[i];$('leftCap').textContent=e.name;
 $('leftPic').src=$('detailA').src=e.src;
 $('rightPic').src=$('detailB').src=data.front;
 $('refText').textContent=e.text;split(50);cropRef(region);
}
function prevVersions(i){
 const p=reset('history');
 ['v2.2','v2.3','v2.4','R27','painted'].forEach((k,n)=>{
  const name=['v2.2','v2.3','v2.4','R27 三维','精绘 2.5D'][n];
  const a=tag('a',p);a.href=data.match+'/'+k+'-'+['hollow','wave','idle'][i]+'.png';a.target='_blank';a.rel='noopener';
  const img=tag('img',a);img.src=a.href;img.alt=name;tag('span',a,name);
 });
}
list('viewTabs',data.ref.map(r=>r.name+' / 精绘'),reference);
list('regions',areas.map(x=>x[0]),cropRef);
list('historyChoices',['空心','挥手握麦','垂手'],prevVersions);
let group=0,idx=0,tonal=0,spot=0,point=[.5,.5],paintMenu;
const parts=['左肩','左肘','左腕','左手指','右肩','右肘','右腕','右手指','两手接触','眼口'];
const choice=()=>group===2?data.matrix[idx]:data.gallery[idx];
function sidePoint(o,i){
 if(i===8)return [864,1450];if(i===9)return [864,830];
 const side=i<4?'L':'R',sign=side==='L'?1:-1,a=o[side],local=(x,y)=>[864+sign*x,y];
 switch(i%4){
  case 0:return local(599,1206);
  case 1:return local(a.ex,a.ey);
  case 2:return local(a.x,a.y);
  default: {
   const offsets={mic:[-88,-69],support:[232,-220],hollow:[-319,-65],triangle:[-295,-49],red:[-255,-40],chopsticks:[-192,-119]};
   const [x,y]=offsets[a.pose]||[303*Math.cos(a.heading),303*Math.sin(a.heading)];
   return local(a.x+x,a.y+y);
  }
 }
}
function zoom(){
 const box=$('plate');if(!box.clientWidth)return;
 const [W,H]=[box.clientWidth,box.clientHeight],z=+$('zoom').value;
 const [L,T,w,h]=local('scopePic',W,H,point[0]*W,point[1]*H,z);
 // The transparent close-up and the small portrait have different safe
 // margins. Align their centred, height-fitted projections exactly.
 const nativeWidth=H*z*(2336/2512);
 Object.assign($('scopePic').style,{width:nativeWidth+'px',left:(L+(W*z-nativeWidth)*.5)+'px'});
 $('zoomValue').textContent=z.toFixed(1)+' ×';
 Object.assign($('cursor').style,{left:-L/z+'px',top:-T/z+'px',width:Math.min(w/z,W)+'px',height:Math.min(h/z,H)+'px'});
}
function gotoPoint(i){
 spot=i;const [x,y]=sidePoint(choice(),i),k=Math.min(1280/2336,1360/2512);
 point=[.5+(x-864)*k/1280,.5+(y-1182)*k/1360];zoom();
}
const clearPart=list('locations',parts,gotoPoint);
$('zoom').oninput=zoom;
scrub($('plate'),(x,y)=>{point=[x,y];spot=-1;clearPart(-1);zoom()});
function focusSelection(){
 const o=choice(),datum=group===2?'combos':tonal?'light':'dark';
 const src=data.galleryDir+'/'+datum+'/'+o.path;
 $('which').textContent=group===2?'左 '+(Math.floor(idx/6)+1)+'　右 '+(idx%6+1):attrs(idx);
 $('portraitLabel').textContent=o.name;
 $('full').alt=o.name+'全身';
 $('full').src=src;$('fullLink').href=src;
 $('scopePic').src=o.native;$('nativeLink').href=o.native;
 $('scope').style.background=group!==2&&tonal?'#faf8f3':'#182236';
 $('focusTip').textContent=o.tip;
 for(const b of document.querySelectorAll('.rack button'))b.setAttribute('aria-pressed',Number(b.dataset.idx)===idx);
 clearPart(spot);if(spot>=0)gotoPoint(spot);else zoom();
}
$('full').onload=zoom;
const attrs=i=>i<6?'左手 · 画面右侧':i<12?'右手 · 画面左侧':i<16?'双手 · 胸前':data.gallery[i].role;
function pick(i){
 idx=i;
 spot=group===2?0:i>=12&&i<=15?8:i>=6&&i<=11?7:i===18||i===21||i===26||i===27?9:i===28?7:3;
 focusSelection();
}
const toneChoice=list('theme',['深色','浅色'],i=>{tonal=i;focusSelection()});
function selectGroup(k){
 group=k;$('theme').hidden=group===2;
 $('rackTitle').textContent=['16 组姿势','15 件道具','6 × 6 单手组合'][k];
 const p=reset('rackItems'),mat=reset('matrix');p.parentNode.classList.toggle('props',k===1);
 if(k===2){
  const grid=tag('div',mat,null,'matrix');
  data.matrix.forEach((o,i)=>{const b=tag('button',grid,(Math.floor(i/6)+1)+'·'+(i%6+1));b.title=o.name;b.dataset.idx=i;b.onclick=()=>pick(i)});
  tag('p',mat,'行是左手，列是右手。按两边各自的 1–6 顺序选择。','key');
  [0,6].forEach(k=>tag('p',mat,(k?'右手　':'左手　')+data.gallery.slice(k,k+6).map((v,i)=>(i+1)+' '+v.name).join('　'),'key'));
 }else{
  for(const [a,b,txt] of k===0?[[0,6,'左手'],[6,12,'右手'],[12,16,'双手']]:[[16,31,'']]){
    let sect=tag('section',p);if(txt)tag('h3',sect,txt);
    let grid=tag('div',sect,null,'picks');
    for(let i=a;i<b;i++){
     const button=tag('button',grid);if(k)tag('span',button,String(i-a+1).padStart(2,'0'));
     button.append(data.gallery[i].name);button.onclick=()=>pick(i);button.dataset.idx=i;
    }
  }
 }
 pick(k===0?0:k===1?17:0);
}
list('catalogTabs',['姿势','道具','左右组合'],selectGroup);
$('seeClip').onclick=()=>{activate('motion');const g=[5,2,6][group];showSet(g,group===1?idx-16:idx);markSet(g)};
let activeSet=0,selected=0;
function sceneClock(){
 if(!scene)return;
 const fps=scene.fps;
 const d=Number.isFinite(sub.duration)?sub.duration:0,frame=Math.min(Math.max(0,Math.round(d*fps)-1),Math.floor(sub.currentTime*fps+.003));
 $('frameNumber').textContent=sub.currentTime.toFixed(2)+' s　 /　帧 '+String(frame).padStart(3,'0')+'　·　'+fps+' fps';
}
function showScene(j){
 selected=j;scene=data.scenes[activeSet].items[j];sub.pause();sub.src=scene.path+'/take.mp4';sub.preload='auto';sub.load();sub.loop=$('repeat').checked;
 $('sceneTitle').textContent=scene.title;$('sceneNotes').textContent=scene.text;
 $('source').href=sub.src;$('trajectory').href=scene.path+'/frames.json';sceneClock();
}
$('repeat').onchange=()=>sub.loop=$('repeat').checked;
function showSet(s,j=0){
 activeSet=s;const set=data.scenes[s];
 $('scount').textContent=set.name+'　/　'+set.items.length+' 段';
 list('scenes',set.items.map(i=>i.title),showScene,j);showScene(j);
}
const markSet=list('groups',data.scenes.map(g=>g.name),i=>showSet(i));
const sceneStep=transport('excerpt','before','after','slow','playScene',()=>scene?.fps||30,sceneClock);
let first=true,hand=false;
function activate(page){
 if(!rootLinks.includes(page))page='screen';
 if(page!=='screen')film.pause();
 if(page!=='motion')sub.pause();
 for(const n of rootLinks)$(n).hidden=n!==page;
 [...$('nav').children].forEach(e=>{if(e.hash==='#'+page)e.setAttribute('aria-current','page');else e.removeAttribute('aria-current')});
 if(page==='reference'){if(first){first=false;reference(0);prevVersions(0)}else cropRef(region)}
 if(page==='hands'){if(!hand){selectGroup(0);hand=true}zoom()}
 if(page==='motion'&&!scene)showSet(0);
 if(page==='proof')document.querySelectorAll('img[data-src]').forEach(i=>{i.src=i.dataset.src;delete i.dataset.src});
 WindowTop();
}
function WindowTop(){window.scrollTo({top:0,behavior:'instant'})}
window.addEventListener('resize',()=>{if(!$('reference').hidden)cropRef(region);if(!$('hands').hidden)zoom()});
window.addEventListener('hashchange',()=>activate(location.hash.slice(1)));
window.addEventListener('keydown',e=>{
 if(/^(INPUT|BUTTON|SELECT|VIDEO|A)$/.test(e.target.tagName))return;
 const main=!$('screen').hidden;if(!main&&$('motion').hidden)return;
 if(['ArrowLeft','ArrowRight',' '].includes(e.key)){
  e.preventDefault();
  if(e.key===' '){$(main?'toggle':'playScene').click();return}
  (main?frameStep:sceneStep)(e.key==='ArrowLeft'?-1:1);
 }
});
activate(location.hash.slice(1));

function timebar(video,host,play,hasAudio){
 const row=tag('div',host,null,'seekbar');
 const bar=tag('input',row);bar.type='range';bar.min='0';bar.max='10000';bar.value='0';bar.step='1';
 bar.setAttribute('aria-label',hasAudio?'问候片时间轴':'动作片时间轴');
 bar.oninput=()=>{if(video.duration>0)seek(video,video.duration*Number(bar.value)/10000)};
 const clock=()=>{
  if(Number.isFinite(video.duration)){
   bar.value=String(Math.round(10000*video.currentTime/video.duration));
   bar.setAttribute('aria-valuetext',video.currentTime.toFixed(2)+' 秒')
  }else bar.value='0';
 };
 video.addEventListener('timeupdate',clock);video.addEventListener('seeked',clock);
 video.addEventListener('emptied',clock);video.addEventListener('loadedmetadata',clock);
 if(hasAudio){
  const vol=tag('button',row,'静音');vol.setAttribute('aria-label','切换试音');
  vol.onclick=()=>{video.muted=!video.muted};
  video.addEventListener('volumechange',()=>vol.textContent=video.muted?'开声':'静音');
 }
 if(document.fullscreenEnabled){
  const full=tag('button',row,'全屏');
  full.onclick=async()=>{try{await video.requestFullscreen()}catch{window.open(video.src,'_blank','noopener')}};
  document.addEventListener('fullscreenchange',()=>video.controls=document.fullscreenElement===video);
 }
 video.controls=false;
 video.onclick=()=>{if(!video.controls)$(play).click()};
 video.oncontextmenu=()=>true;
 video.addEventListener('error',()=>{video.controls=true});
 video.addEventListener('loadeddata',()=>video.controls=document.fullscreenElement===video);
}
timebar(film,film.parentNode,'toggle',true);
timebar(sub,sub.parentNode,'playScene',false);
