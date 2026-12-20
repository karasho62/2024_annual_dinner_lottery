/** Register the real objects and break two joined illustrations into hands.
 * This file works in native atlas coordinates. The palm stays on one scale
 * with wave. The heart has an independent paint order and entrance cue. */
import { createCanvas,loadImage,Path2D } from '@napi-rs/canvas';
import {refineProp} from './props.mjs';
import { join } from 'node:path';

function separatePair(key,image,rect,save){
  const [x,y,w,h]=rect, w0=image.width,h0=image.height;
  const red=key==='heart';
  const canvas=createCanvas(w0,h0),p=canvas.getContext('2d');
  p.drawImage(image,0,0);
  const pixels=p.getImageData(0,0,w0,h0),d=pixels.data;
  let card,cardPaint,plate;
  if(red) {
    card=createCanvas(w0,h0);cardPaint=card.getContext('2d');
    // Continue the painted heart under the thumb pads. These hidden pixels
    // only appear for a few frames while it settles between the palms.
    const wash=cardPaint.createRadialGradient(342,110,74,365,147,206);
    for(const [t,c] of [[0,'#df2b30'],[.42,'#d4151d'],[.77,'#bf2122'],[.97,'#a02020'],[1,'#ae1f1e']])wash.addColorStop(t,c);
    cardPaint.fillStyle=wash;
    cardPaint.fill(new Path2D('M180 112 Q275 39 365 85 Q456 49 550 112 C551 195 481 270 390 333 Q365 352 340 333 C249 270 179 195 180 112Z'));
    plate=cardPaint.getImageData(0,0,w0,h0);
  }
  for(let j=0;j<h0;j++)for(let i=0;i<w0;i++){
    const pos=4*(j*w0+i);
    if(!d[pos+3]) continue;
    const r=d[pos],g=d[pos+1],b=d[pos+2];
    if(red && i>164 && i<565 && (j<141 || r>g*1.42+7 && r>b*1.28+6)){
      // Reject old finger-edge colour fringes outside the reconstructed
      // contour. Preserve the real specular highlights at the two peaks.
      const centre=Math.abs(i-365);
      if(j<144||plate.data[pos+3]>0|| (j>301&&centre<361-j && j<348)){
        const weight=j<144||j>311?1:Math.min(1,d[pos+3]/255*Math.max(0,(r-g-6)/83));
        for(let k=0;k<3;k++)plate.data[pos+k]+=(d[pos+k]-plate.data[pos+k])*weight;
        if(j<144||j>311)plate.data[pos+3]=d[pos+3];
      }
      d[pos+3]=0;
    }
  }
  p.putImageData(pixels,0,0);
  if(red){
    cardPaint.putImageData(plate,0,0);
    const ruby=createCanvas(414,366);
    ruby.getContext('2d').drawImage(card,-158,0);
    save('ruby',ruby,x+158*w/w0,y,414*w/w0,366*h/h0);
  }
  for(const side of ['L','R']){
    // One extra coverage texel bridges each of the contact points.
    const half=Math.round(w0/2), start=side==='L'?half-1:0;
    const width=side==='L'?w0-start:half+1;
    const part=createCanvas(width,h0);
    part.getContext('2d').drawImage(canvas,-start,0);
    save((red?'red':'triangle')+side,part,x+start*w/w0,y,width*w/w0,h);
  }
}

export async function makeEnsemble(registered,read,save){
  {
    const [pinch,rect]=read('finger_heart');
    const front=createCanvas(pinch.width,pinch.height);
    const g=front.getContext('2d');
    // Leading finger hooks over the brim. Thumb and palm behind the felt.
    g.clip(new Path2D('M119 41 L153 0 L203 0 C213 41 254 42 268 89 C289 126 303 139 305 194 L302 277 L100 277 L102 135 Q154 133 181 79 Z'));
    g.drawImage(pinch,0,0);
    save('pinch_front',front,...rect);
  }
  for(const name of ['onigiri','heart']){
    const [image,rect]=read(name);
    separatePair(name,image,rect,save);
  }
  for(const name of ['prop_void_sweat','prop_headband_ganbatte','prop_party_shades','prop_floating_hearts_notes']){
    const a=await loadImage(join(registered,'trim',name+'.png'));
    const c=createCanvas(a.width,a.height);
    c.getContext('2d').drawImage(a,0,0);
    const keys=name==='prop_headband_ganbatte'?[name+'_front',name+'_back']:[name];
    for(const key of keys)save(key,await refineProp(key,c),-a.width/2,-a.height/2,a.width,a.height);
  }
  // A narrow pool of occlusion under a tea cup/star trophy, in the grip frame.
  const contact=createCanvas(210,72),ink=contact.getContext('2d');
  ink.save();ink.translate(105,36);ink.scale(1,.34);
  const g=ink.createRadialGradient(0,0,5,0,0,104);
  g.addColorStop(0,'rgba(44,22,8,.48)');g.addColorStop(.49,'rgba(50,34,27,.27)');
  g.addColorStop(1,'rgba(43,26,9,0)');ink.fillStyle=g;
  ink.fillRect(-105,-105,210,210);ink.restore();
  save('shadow_base',contact,-105,-36);
  // Light is isolated from the hollow shape, so switching off the effect
  // always restores the two unmodified gloves and the shirt underneath.
  const radiance=createCanvas(304,266),q=radiance.getContext('2d');
  const halo=q.createRadialGradient(152,133,32,152,133,131);
  halo.addColorStop(0,'rgba(255,206,114,.96)');
  halo.addColorStop(.37,'rgba(255,106,58,.52)');
  halo.addColorStop(1,'rgba(255,48,39,0)');
  q.fillStyle=halo;q.fillRect(0,0,304,266);
  save('lightBloom',radiance,-152,-133);
}
