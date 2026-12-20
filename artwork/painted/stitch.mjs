/** Transfer the original three jacket studies into the material coordinates
 * of the two existing panels. Only the colour/crease field changes. Each key
 * carries the identical alpha and uses the same skinned mesh at runtime. */
import {createCanvas, loadImage} from '@napi-rs/canvas';
import {fileURLToPath} from 'node:url';
const clamp=(n,l=0,h=1)=>Math.max(l,Math.min(h,n));
const smooth=(x)=>{const f=clamp(x);return f*f*(3-2*f);};
const mix=(a,b,f)=>a+(b-a)*f;
async function source(path){
  const im=await loadImage(fileURLToPath(new URL('references/'+path,import.meta.url)));
  const {width:w,height:h}=im;
  const p=createCanvas(w,h).getContext('2d');
  p.drawImage(im,0,0);
  const d=p.getImageData(0,0,w,h).data;
  return (x,y)=>{
    const i=Math.floor(x),j=Math.floor(y),a=x-i,b=y-j;
    const pos=(j*w+i)*4;
    return [0,1,2].map(k=>mix(mix(d[pos+k],d[pos+4+k],a),
      mix(d[pos+w*4+k],d[pos+w*4+4+k],a),b));
  };
}
const [quiet,high,host]=await Promise.all(['01-neutral-front.png','04-mc-wave.png','11-grip.png'].map(source));
function between(value,points){
  let i=1;
  while(i<points.length-1 && value>points[i][0])i++;
  const a=points[i-1],b=points[i],f=clamp((value-a[0])/(b[0]-a[0]));
  return [mix(a[1],b[1],f),mix(a[2],b[2],f)];
}
function atRest(side,y,depth){
  // From outer sleeve seam to the underarm. Skip the original stud.
  const [a,b]=between(y,side==='L'?
    [[668,901,891],[717,934,867],[770,954,861],[824,978,860],[884,996,881],
     [920,1005,888],[954,1010,896],[982,1014,899]]:
    [[668,162,170],[717,133,198],[770,109,200],[824,87,202],[884,68,182],
     [920,58,176],[954,53,167],[982,51,163]]);
  const hide=smooth((y-935)/19)*smooth((.27-depth)/.25);
  let x=mix(a,b,clamp(depth,.03,.97));
  return quiet(x,Math.min(967,y)-hide*34-26*smooth((y-917)/53));
}
function lifted(t,v){
  // Inverse mapping of the exemplar in the raised arm's cloth coordinates.
  // Place the fold right at the armpit. Never sample the brooch or the cuff.
  const a=t/225;
  const u=(t<0?t:a*231)-17*smooth((163-t)/161);
  const w=v-82*(a<0?a*1.42*smooth((a+.54)/.54):a*(1+.42*(1-a)))
    +44*smooth((50-t)/190)-12*smooth((v+2)/113)*smooth((151-t)/107);
  const dx=618+.327*u-.945*w-771,dy=1253-.945*u-.327*w-1062;
  const y=clamp(576+.376*dy+.043*dx,562,698);
  const [inner,outer]=between(y,[[562,933,940],[578,925,958],[586,918,971],
      [591,908,981],[596,905,993],[603,899,1016],[623,891,1007],[658,886,984],[685,880,954],[698,878,934]]);
  const x=clamp(991+.378*dx-.042*dy,inner+1,outer-2);
  const remove=smooth((x-936)/74)*smooth((650-y)/23)*smooth((y-580)/23);
  const u2=Math.min(x-remove*42,outer-4);
  const px=high(u2,y);
  if(Math.max(...px)>66||px[0]>px[2]+18)return high(953,617);
  return px.map(value=>value*(.7+.3*smooth((u2-885)/15)));
}
function holding(u,v){
  const f=clamp((u+121)/360);
  const y=778+v*1.07+f*37;
  const [outer,inner]=between(y,[[635,74,310],[748,80,349],[852,120,337],[923,180,273],[963,245,279]]);
  const x=mix(outer,inner,f);
  return host(x,y);
}
export function weave(key,original,bx,by,save){
  const fore=key.startsWith('fore'),side=key.slice(-1),d=side==='L'?1:-1;
  const w=original.width,h=original.height;
  const pixels=original.getContext('2d').getImageData(0,0,w,h).data;
  const shapes=['Down','Up',...side==='R'?['Grip']:[]];
  for(const variant of shapes){
    const c=createCanvas(w,h),p=c.getContext('2d');
    const result=p.createImageData(w,h);
    const out=result.data;
    for(let row=0;row<h;row++){
      let a=0,b=w-1;
      const alpha=x=>pixels[4*(row*w+x)+3];
      while(a<w && !alpha(a))a++;
      while(b>a && !alpha(b))b--;
      if(a>=w)continue;
      for(let col=a;col<=b;col++){
        const i=4*(row*w+col);
        if(!pixels[i+3])continue;
        const t=-d*(bx+col-855-d*635);
        const v=by+row-1507-t*17/225;
        const u=clamp(row/(h-1));
        const depth=side==='L'?(b-col)/(b-a||1):(col-a)/(b-a||1);
        let px,gain;
        if(variant==='Down'){
          const y=fore?838+t*.596:669+169*clamp((by+row-1079)/428)+Math.max(0,by+row-1507)*.55;
          px=atRest(side,y,fore?.5-v/248:depth);
          gain=side==='L'?.93:1.04;
        }else if(variant==='Up'){
          px=fore?lifted(t,v):atRest(side,697+u*86,depth);
          gain=fore?(side==='L'?1.13:1.05):.69;
        }else{
          px=fore?holding(t,v):host(184-86*u+depth*195,363+u*341);
          gain=.61;
        }
        for(let k=0;k<3;k++){
          const value=Number.isFinite(px[k])?px[k]*gain:pixels[i+k];
          out[i+k]=Math.min(value,102);
        }
        out[i+3]=pixels[i+3];
      }
    }
    p.putImageData(result,0,0);
    save(key+variant,c,bx,by);
  }
}
