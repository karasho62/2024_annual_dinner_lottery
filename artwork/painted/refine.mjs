/**
 * Keep the wrist of the opening studies on the same white rib and gold
 * band as the relaxed hand and the wave. On the closing studies only
 * the two distal pads move. Units are 00 pixels with the wrist facing up.
 */
import { createCanvas } from '@napi-rs/canvas';

const studies = {
  // yaw, rib width before fitting, lateral centre, axial offset, tilt, tip taper
  soft: [0, 185, 4, -2, .104, .036],
  half: [0, 182, -1, -4, .006, .064],
  open: [.49, 176, -2, 15, .033, .101]
};

// Centres and normals of the two projected pads at local y = -332.
// The white rib of 00 is foreshortened to 191 px. The 75–78 px thumb
// section there projects to about 84 px on the 211–212 px open rib.
const bends = {
  // thumb centre, y/x slope, transverse correction, front finger centre, correction
  arc:   [46, .16, .175, -121, .059],
  curve: [49, .20, .155, -168, .115]
};

function ramp(a,b,x) {
  const t=Math.max(0,Math.min(1,(x-a)/(b-a)));
  return t*t*(3-2*t);
}

// Single inverse sample in premultiplied colour avoids dark halos along
// white fingers. A fully transparent source never contributes its RGB.
function sample(src,w,h,px,py,dst,i) {
  const x=Math.floor(px),y=Math.floor(py);
  if(x<0 || x+1>=w || y<0 || y+1>=h) return;
  const tl=4*(y*w+x),tr=tl+4,bl=tl+w*4,br=bl+4;
  const fx=px-x,fy=py-y;
  const a=(1-fx)*(1-fy)*src[tl+3], b=fx*(1-fy)*src[tr+3];
  const c=(1-fx)*fy*src[bl+3], d=fx*fy*src[br+3];
  const sum=a+b+c+d;
  if(sum<.5)return;
  for(let j=0;j<3;j++)dst[i+j]=(a*src[tl+j]+b*src[tr+j]+c*src[bl+j]+d*src[br+j])/sum;
  dst[i+3]=sum;
}

export function refine(key,canvas,x,y,k) {
  const bend=Object.hasOwn(bends,key)?bends[key]:null;
  if(!bend&&!Object.hasOwn(studies,key))return canvas;
  const [yaw=0,rib,cx,offset,tilt,taper]=studies[key]??[];
  const c=Math.cos(yaw-Math.PI/2),s=Math.sin(yaw-Math.PI/2);
  const {width:w,height:h}=canvas;
  const target=createCanvas(w,h),ctx=target.getContext('2d');
  const src=canvas.getContext('2d').getImageData(0,0,w,h).data;
  const frame=ctx.createImageData(w,h),dst=frame.data;
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    const dx=(i+.5-x)*k,dy=(j+.5-y)*k;
    const u=dx*c-dy*s,v=dx*s+dy*c;
    const ptr=(w*j+i)*4;
    if(bend){
      // Freeze the heel, cuff, gold ring and the proximal palm byte for
      // byte. Keep the two pads on opposite sides of the thumb web.
      if(v>=-212){
        for(let q=0;q<4;q++)dst[ptr+q]=src[ptr+q];
        continue;
      }
      const [centre,slope,shrink,outer,trim]=bend;
      const t=ramp(-212,-327,v);
      const thumb=t*ramp(-52,-6,u)*shrink*(u-centre+slope*(v+332))/(1+slope*slope);
      const finger=t*ramp(-50,-90,u)*trim*(u-outer);
      const u0=u+thumb+finger,v0=v+slope*thumb;
      sample(src,w,h,x-v0/k-.5,y+u0/k-.5,dst,ptr);
      continue;
    }
    const lateral=key==='soft'?u:-u;
    const cuff=ramp(-186,-88,v)*(1-ramp(115,197,lateral));
    const tips=ramp(-245,-340,v);
    if(!cuff&&!tips){
      for(let q=0;q<4;q++)dst[ptr+q]=src[ptr+q];
      continue;
    }
    // Fit the line through the wrist before the gold ring. Keep the
    // material and highlights on both surfaces in the same coordinates.
    const band=ramp(-62,-23,v);
    const ratio=(rib+(key==='open'?18:14)*band)/(212+22*band);
    // Let a little space open in each web before the larger final wave.
    const spread=key==='open'?6*ramp(-303,-385,v)*
      (ramp(-94,-111,u)-ramp(-14,3,u)):0;
    const u0=u+cuff*((u+3)*ratio+cx-u)+tips*taper*(u+25)+spread;
    const v0=v+cuff*(offset+tilt*u0);
    sample(src,w,h,x+(u0*c+v0*s)/k-.5,y+(v0*c-u0*s)/k-.5,dst,ptr);
  }
  ctx.putImageData(frame,0,0);
  return target;
}

// These four atlas fragments share the same underlying painting. Front
// fingers have a cropped origin. Match repairs across the rear and front
// surfaces so that withdrawing the handle never reveals a second outline.
const grips = {
  thin: [327,355,0], thin_front: [256,235,71],
  thick: [338,352,0], thick_front: [265,247,73]
};

function trimShadow(w,h,thin){
  const g=createCanvas(w,h).getContext('2d');
  g.beginPath();
  g.moveTo(0,0);
  if(thin){
    g.lineTo(0,192);
    g.lineTo(30,202);
    g.bezierCurveTo(34,227,55,253,75,277);
    g.bezierCurveTo(93,299,121,329,142,327);
    g.lineTo(181,326);
  }else{
    g.lineTo(0,139);
    g.lineTo(43,157);
    g.bezierCurveTo(40,172,47,202,62,227);
    g.bezierCurveTo(78,252,106,295,131,310);
    g.quadraticCurveTo(144,319,160,311);
    g.lineTo(183,310);
  }
  g.lineTo(w,h);
  g.lineTo(w,0);
  g.closePath();
  g.fill();
  return g.getImageData(0,0,w,h).data;
}

// Suppress the isolated bright sliver under a curled finger using a
// continuous local luminance ceiling. Keep original colour differences.
function restoreCrease(d,i,X,y,thin) {
  const u=X-(thin?184:202),v=y-(thin?146:165);
  if(u< -1 || u>12 || v< -1 || v>15)return;
  let cap;
  if(thin){
    if(v>8)return;
    const valley=99+5.9*v;
    cap=valley+(183-1.9*v-valley)*ramp(.78*v-1,.78*v+2.7,u);
  }else{
    const valley=139+2.25*v+.7*u;
    cap=valley+68*ramp(13.4-.83*v,16.4-.83*v,u);
  }
  const weight=ramp(-1,1,v)*ramp(thin?9:15,thin?7:12,v)*ramp(12,6,u);
  const diff=Math.max(0,d[i+1]-cap)*weight;
  for(let j=0;j<3;j++)d[i+j]-=diff;
}

function softenPalm(d,src,i,X,y,thin) {
  // Diffuse only along the cut. Stop at the contact shadow of the
  // lower finger and ignore transparent neighbours near the outer edge.
  const t=thin?ramp(196,207,y)*ramp(240,228,y):ramp(209,216,y)*ramp(253,241,y);
  if(!t)return;
  const dist=thin?Math.abs(X-231-.22*(y-197)):
    Math.min(Math.abs(X-214),Math.abs(X-257-.24*(y-214)));
  const weight=t*ramp(18,3,dist);
  if(!weight||X<18)return;
  for(let channel=0;channel<3;channel++){
    let sum=0,n=0;
    for(let j=-12;j<=12;j++){
      const coeff=(13-Math.abs(j))*src[i+4*j+3];
      sum+=src[i+4*j+channel]*coeff;
      n+=coeff;
    }
    if(n)d[i+channel]+=(sum/n-d[i+channel])*weight;
  }
}

export function refineGrip(key,canvas){
  if(!Object.hasOwn(grips,key))return canvas;
  const [w,h,offset]=grips[key];
  if(canvas.width!==w||canvas.height!==h)throw Error('Grip atlas dimensions changed: '+key);
  const thin=key.startsWith('thin');
  const frame=canvas.getContext('2d').getImageData(0,0,w,h),d=frame.data;
  const src=d.slice(),mask=offset?null:trimShadow(w,h,thin);
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    const i=4*(w*y+x);
    if(!src[i+3])continue;
    const X=x+offset;
    if(mask)d[i+3]=d[i+3]*mask[i+3]/255;
    // Follow the tangent of the adjacent knuckle, using subpixel area
    // coverage at the silhouette. No growth into the grip aperture.
    let top=-1;
    if(thin&&X>=144&&X<=160){
      const z=X-144;
      top=64-.35*z-.016*z*z;
    }else if(!thin&&X>=177&&X<=184){
      const z=X-177;
      top=54.25-.2*z-.047*z*z;
    }else if(!thin&&X>=208&&X<=227){
      const z=X-208;
      top=32.55-.555*z+.002*z*z;
    }
    if(top>0)d[i+3]=Math.min(d[i+3],255*(y+1-top));
    if(thin&&!offset&&X>=193&&X<=210&&y>233){
      const z=210-X;
      d[i+3]=Math.min(d[i+3],255*(246.45+.411*z+.001*z*z-y));
    }
    if(!thin&&offset&&y>=185&&y<=208){
      const z=y-185;
      const edge=130.5+.027*z*z;
      d[i+3]=Math.min(d[i+3],255*(x+1-edge));
    }
    restoreCrease(d,i,X,y,thin);
    if(!offset||(!thin&&X>232))softenPalm(d,src,i,X,y,thin);
  }
  const target=createCanvas(w,h);
  target.getContext('2d').putImageData(frame,0,0);
  return target;
}

// Roll frames have a separate wrist exposure. Work in the raw horizontal
// tile, so a correction never changes a point's distance along the arm.
// The middle stripe, palm and finger pixels keep their exact sampling.
const rollWrist = {
  rollIn:  [-106, 3.65, 1.00, 2.05],
  edgeOn:  [-106, 3.65, .70, 2.05],
  rollOut: [-106, 3.70, 1.00, 2.40]
};
export function refineRoll(key,canvas,x,y,k){
  if(!Object.hasOwn(rollWrist,key))return canvas;
  const [start,rib,shoulder,rim]=rollWrist[key];
  const {width:w,height:h}=canvas;
  const frame=canvas.getContext('2d').getImageData(0,0,w,h);
  const src=frame.data.slice();
  for(let i=0;i<w;i++){
    const v=-(i+.5-x)*k;
    if(v<=start)continue;
    const band=ramp(-73,-55,v);
    const edge=shoulder+(rim-shoulder)*ramp(-17,2,v);
    const taper=key==='rollOut'?.5*ramp(-85,-75,v):0;
    const shift=(rib-taper)*ramp(start,start+17,v)*(1-band)-edge*band;
    for(let j=0;j<h;j++){
      const u=(j+.5-y)*k;
      if(Math.abs(u)<=62)continue;
      const q=4*(j*w+i);
      const delta=Math.sign(u)*shift*ramp(62,102,Math.abs(u));
      frame.data.fill(0,q,q+4);
      sample(src,w,h,i,j+delta/k,frame.data,q);
    }
  }
  const target=createCanvas(w,h);
  target.getContext('2d').putImageData(frame,0,0);
  return target;
}

