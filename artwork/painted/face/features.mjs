import {blend, limit, mix, oval, paint, smooth} from './workshop.mjs';
import {Path2D} from '@napi-rs/canvas';

const dark=(col)=>col[0]*.25+col[1]*.5+col[2]*.25;
const bar=(u)=>smooth(210,40,u);

function ink(q) {
  const a=bar(dark(q));
  if(a<=0)return;
  return [q[0]*a,q[1]*a,q[2]*a,a*255];
}

function eyes({sprite},plate,side,x,y,high,tiny){
  const rect=[x-80,y-91,160,182];
  const [hx,hy,rx,ry]=high,[gx,gy,ux,uy]=tiny;
  const main=(i,j)=>oval(i,j,hx,hy,rx,ry);
  const sub=(i,j)=>oval(i,j,gx,gy,ux,uy);
  // Respect the asymmetric chocolate-glass eye shape. A narrow ring carries
  // the original outer antialias, while the inner reflection can move.
  function alpha(i,j,q){
    const s=oval(i,j,x,y,68,81);
    if(s<.83)return 1;
    if (s>1.15)return 0;
    return bar(dark(q));
  }
  sprite('eye'+side,rect,(i,j)=>{
    const q=plate(i,j),a=alpha(i,j,q);if(!a)return;
    const e=oval(i,j,x,y,68,81);
    // Original dark edge over a low-key coffee coloured eye bed.
    const bed=[18+33*smooth(y,y+72,j),8,9+7*smooth(y,y+72,j),255];
    const t=blend(bed,q,smooth(.52,.90,e));
    return [a*t[0],a*t[1],a*t[2],a*255];
  });
  sprite('iris'+side,rect,(i,j)=>{
    const original=plate(i,j),a=alpha(i,j,original);
    if(!a)return;
    let rgb=original;
    // Fill only under the two separated catchlights. Reuse radial rim
    // colour in the same quadrant of that eye.
    for(const [cx,cy,rx,ry] of [high,tiny]) {
      const t=oval(i,j,cx,cy,rx,ry);
      if(t>1.6)continue;
      const k=1.47/Math.max(.001,t);
      const edge=plate(cx+(i-cx)*k,cy+(j-cy)*k);
      const tint=dark(edge)>140?plate(cx+rx*1.42,cy+2):edge;
      rgb=blend(rgb,tint,smooth(1.49,.92,t));
    }
    return [rgb[0],rgb[1],rgb[2],255*a*smooth(1.018,.932,oval(i,j,x,y,68,81))];
  });
  for(const [name,get,[cx,cy,rx,ry]]of [['catch',main,high],['glint',sub,tiny]]){
    const w=Math.ceil(rx*1.78),h=Math.ceil(ry*1.78);
    sprite(name+side,[cx-w,cy-h,2*w,2*h],(i,j)=>{
      const a=smooth(1.61,1.18,get(i,j));if(!a)return;
      const q=plate(i,j);
      return [q[0],q[1],q[2],a*255];
    });
  }
}

function cheek({sprite},plate,clean,side,x,y) {
  // Reconstruct the warm blush separately from the rice underneath. A little
  // extra pink beneath the eye perimeter ensures no bitten-out edge on blink.
  sprite('blush'+side,[x-120,y-93,240,183],(i,j)=>{
    const t=oval(i,j,x,y,96,69);
    if(t>1.19)return;
    const q=plate(i,j),b=clean(i,j);
    const inEye=oval(i,j,side==='L'?1065:666,795,72,87);
    const k=smooth(1.19,.86,t);
    const warm=smooth(1.0,.38,t);
    const cleanEdge=blend(b,q,smooth(1.025,1.16,inEye));
    const a=Math.max(255*warm*.79,Math.min(255,(q[0]-q[1])*2.06))*smooth(1.025,1.12,inEye);
    if(a<2)return;
    const p=255/a;
    const rgb=cleanEdge.map((v,z)=>limit(b[z]+(v-b[z])*p,0,255));
    return [rgb[0],rgb[1],rgb[2],a*k];
  });
}
function mouth({sprite},plate,expressions) {
  const rect=[765,865,198,104];
  const inside=(x,y,q)=>{
    if(y<869 || y>964 || x<771 || x>957)return 0;
    return Math.max(smooth(207,166,q[1])*smooth(213,168,q[2]),smooth(37,64,q[0]-q[1]));
  };
  sprite('cavity',rect,(x,y)=>{
    const q=plate(x,y),a=inside(x,y,q);
    if(!a)return;
    const tongue=smooth(62,105,q[0])*smooth(914,920,y);
    const color=blend(q,[49,6,12,255],tongue);
    return [color[0]*a,color[1]*a,color[2]*a,255*a];
  });
  sprite('tongue',rect,(x,y)=>{
    const q=plate(x,y),a=inside(x,y,q);
    if(!a || y<916||x<795||x>929)return;
    const w=smooth(915,919,y)*smooth(927,921,Math.abs(x-864)+862);
    return [q[0],q[1],q[2],255*a*w];
  });
  sprite('mouthLine',[213,294,89,31],(i,j)=>ink(expressions(i,j)),[775,884,178,62]);
  sprite('round',[1258,284,49,60],(i,j)=>ink(expressions(i,j)),[815,858,98,120]);
}
function expressive({sprite}) {
  function badge(name,shape,fill,x,y,w,h,shine=false){
    const q=paint(2*w,2*h,c=>{
      c.scale(2,2);
      const gradient=c.createLinearGradient(0,3,0,h-3);
      fill.forEach((col,i)=>gradient.addColorStop(i/(fill.length-1),col));
      const path=new Path2D(shape);c.fillStyle=gradient;
      c.shadowColor='rgba(80,20,5,.3)'; c.shadowOffsetY=3;c.shadowBlur=5;
      if(name.startsWith('moneyEye')){
        c.save(); c.translate(1,4); c.fillStyle='#743b0c'; c.fill(path); c.restore();
      }
      c.fill(path);
      c.shadowColor='transparent';
      if(name.startsWith('surpriseEye')) {
        const white=c.createRadialGradient(54,45,9,76,78,76);
        white.addColorStop(0,'#ffffff');white.addColorStop(.6,'#f5f5fa');white.addColorStop(1,'#c4bdbb');
        c.fillStyle=white;c.fill(path);
        c.fillStyle='#160b0e';c.beginPath();c.arc(75,78,18,0,2*Math.PI);c.fill();
        c.fillStyle='#fff';c.beginPath();c.arc(70,72,5,0,2*Math.PI);c.fill();
        return;
      }
      if(name.startsWith('starEye')||name.startsWith('moneyEye')) {
        const star=name.startsWith('starEye');
        const flare=(x,y,r)=>{
          c.fillStyle='#fff5b9';c.shadowColor='#ed8c1b';c.shadowBlur=7;
          c.beginPath();c.moveTo(x-r,y);c.quadraticCurveTo(x,y,x,y-r*1.45);
          c.quadraticCurveTo(x,y,x+r,y);c.quadraticCurveTo(x,y,x,y+r*1.45);
          c.quadraticCurveTo(x,y,x-r,y);c.fill();
        };
        flare(w*.78,star?h*.27:h*.18,10);flare(w*.83,h*.70,6);
        if(star)flare(w*.22,h*.68,4);
        c.shadowColor='transparent';
      }
      c.clip(path);
      if(name==='cryLine') {
        const pink=c.createRadialGradient(86,86,4,89,91,46);
        pink.addColorStop(0,'#feb4aa');pink.addColorStop(1,'#a1333e');
        c.fillStyle=pink;
        c.fill(new Path2D('M33 97 C40 60 66 47 89 61 Q131 31 155 91 L99 109Z'));
        return;
      }
      if(name.startsWith('starEye')){
        const starGlow=c.createRadialGradient(94,90,1,94,90,55);
        starGlow.addColorStop(0,'#fffde5');starGlow.addColorStop(.34,'#fff8bc');starGlow.addColorStop(1,'#f2a82455');
        c.fillStyle=starGlow;c.fill(path);
        c.fillStyle='#ffffeabf';c.fill(new Path2D('M94 26 Q94 87 148 87 Q96 88 94 152 Q93 89 41 87 Q93 83 94 26'));
        return;
      }
      if(name.startsWith('heartEye')){
        const glow=c.createRadialGradient(74,69,0,88,74,78);
        glow.addColorStop(0,'#ffb298');glow.addColorStop(.73,'#ec1a4366');glow.addColorStop(1,'#98103055');
        c.fillStyle=glow;c.fill(path);
        c.strokeStyle='#ffb0bf';c.lineWidth=6;c.stroke(new Path2D('M103 28 Q136 4 151 39'));
      }
      if(name.startsWith('cryEye')||name==='drool'){
        c.strokeStyle='#ffffffae';c.lineWidth=3;c.stroke(path);
        c.fillStyle='#fff9'; c.beginPath();c.arc(w*.58,h*.859,w*.055,0,2*Math.PI);c.fill();
      }
      if(shine){
        const light=c.createRadialGradient(w*.31,h*.22,1,w*.31,h*.23,w*.38);
        light.addColorStop(0,'#ffffffa8');light.addColorStop(1,'#ffffff00');
        c.fillStyle=light;c.fillRect(0,0,w,h);
        c.fillStyle='#fff9';c.beginPath();c.ellipse(w*.26,h*.245,w*.078,h*.046,-.67,0,2*Math.PI);c.fill();
      }
    });
    sprite(name,[0,0,w*2,h*2],q,[x-w/2,y-h/2,w,h]);
  }
  const berry=['#240207','#4b0b19','#240409'];
  badge('pout','M18 22 Q33 4 54 21 Q76 38 99 20 C115 11 114 29 101 37 Q76 49 52 35 Q21 55 12 36 Q9 27 18 22 Z',berry,864,918,124,62);
  badge('cryLine','M9 69 Q14 42 29 23 Q44 4 63 17 Q76 26 90 15 Q102 6 117 16 Q131 27 147 16 Q169 1 186 33 Q211 99 175 93 Q115 69 52 88 Q9 111 9 69Z',berry,864,917,212,110);
  badge('drool','M18 5 Q22 33 12 51 C-9 105 60 104 43 56 Q30 21 36 5Z',['#ecfcff','#acdeff','#54b7e0'],928,962,52,96,true);
  const gold=['#ed9428','#fff1a3','#ffc637','#c77415'];
  for(const [side,x]of [['L',1065],['R',665]]){
    badge('heartEye'+side,'M84 44 C113 -2 166 10 160 63 Q157 101 84 149 Q9 99 8 63 C1 8 57 2 84 44Z',['#fa425b','#ff6779','#ed2248','#a60028'],x,795,168,164,true);
    badge('moneyEye'+side,'M61 9 L82 9 L82 27 Q105 30 117 48 L97 65 Q83 47 65 50 C45 51 47 66 67 70 C142 83 124 136 81 141 L81 161 L61 161 L61 141 Q27 135 18 110 L40 98 C55 127 97 121 89 104 C81 93 20 94 24 56 Q27 31 61 26Z',gold,x,795,140,172,true);
    badge('cryEye'+side,'M13 10 Q38 21 65 9 C81 7 82 24 68 29 C55 43 72 62 65 76 C57 92 52 97 63 120 C75 151 34 154 41 127 C46 102 40 94 46 76 C56 52 39 36 19 35 Q0 28 13 10Z',['#85d3edae','#5cb4d5c6','#abebf2e2','#66a7c1e0'],x+7*(side==='L'?1:-1),909,90,151,true);
    badge('starEye'+side,'M90 23 Q94 14 98 23 C107 66 114 72 148 83 Q158 87 148 91 C114 100 106 113 98 150 Q94 159 90 150 C80 111 75 101 40 91 Q30 87 40 83 C75 72 80 65 90 23Z',gold,x,796,188,176,true);
    badge('surpriseEye'+side,'M75 6 C166 5 168 151 75 151 C-17 151 -16 6 75 6Z',['#fff','#ece7e3','#afa9a5'],x,795,150,158);
  }
}
export function cutFeatures(pack,original,clean,expression){
  eyes(pack,original,'R',665,795,[657,759,17,18],[686,816,7,8]);
  eyes(pack,original,'L',1065,796,[1039,759,16,18],[1099,838,9,12]);
  cheek(pack,original,clean,'R',558,901);
  cheek(pack,original,clean,'L',1152,901);
  for(const [side,x,xx,bx,lx] of [['R',665,108,625,1136],['L',1065,311,1005,1332]]){
    pack.sprite('brow'+side,[bx,596,108,61],(i,j)=>{
      const q=original(i,j);
      if(dark(q)>130)return;
      return ink(q);
    });
    pack.sprite('shut'+side,[xx,730,98,52],(i,j)=>ink(expression(i,j)),[x-90,749,180,96]);
    pack.sprite('lid'+side,[lx,736,98,24],(i,j)=>{
      const q=ink(expression(i,j));if(!q)return;
      q[3]*=smooth(758,751,j);
      return q;
    },[x-80,752,160,38]);
  }
  mouth(pack,original,expression);
  expressive(pack);
}
