/** A low-resolution contact shadow follows each rigid white glove. The
 * translucent penumbra is separate from the opaque artwork in the atlas. */
import { PNG } from 'pngjs';
import { join } from 'node:path';
import { writeFileSync } from 'node:fs';
const painted=/^(rice|wave|idle|cheer|hollow[LR]|hostPalm|hostMic|soft|half|open|dawn|softGrip|tray|dish|receive|rise|petal|spread|pinch[ABCD]|folded|arc|curve|rollIn|edgeOn|rollOut|support|thin|thick|thumbsup|mini_heart|finger_heart|chopsticks|ruby|red[LR]|triangle[LR])$/;
export function addShadows(jobs,folder) {
  const layers={};
  for(const {key,img,w,h,x,y} of jobs.slice()){
    if(!painted.test(key))continue;
    const small=/^(wave|idle|cheer|support|thin|thick|thumbsup|mini_heart|finger_heart|chopsticks|red[LR]|triangle[LR]|ruby)$/.test(key);
    const scale=small?1.26:4;
    const baseW=Math.round(w/scale),baseH=Math.round(h/scale);
    const blur=key.startsWith('hollow')||key==='rice'?5:3;
    const rim=blur*3+3;
    const W=baseW+2*rim,H=baseH+2*rim;
    const dst=new PNG({width:W,height:H});
    let src=new Float64Array(W*H),tmp=new Float64Array(W*H);
    for(let j=0;j<baseH;j++)for(let i=0;i<baseW;i++){
      let total=0;
      for(let k=0;k<3;k++) for(let l=0;l<3;l++) {
        const u=Math.floor((i+(k+.5)/3)*img.width/baseW),v=Math.floor((j+(l+.5)/3)*img.height/baseH);
        total+=img.data[4*(v*img.width+u)+3];
      }
      src[(j+rim)*W+i+rim]=total/9;
    }
    for(let pass=0;pass<3;pass++)for(const step of [1,W]){
      for(let i=0;i<src.length;i++){
        let sum=0;
        for(let r=-blur;r<=blur;r++)sum+=src[i+r*step]||0;
        tmp[i]=sum/(2*blur+1);
      }
      [tmp,src]=[src,tmp];
    }
    for(let i=0;i<src.length;i++){
      dst.data[4*i]=38;dst.data[4*i+1]=32;dst.data[4*i+2]=36;
      dst.data[4*i+3]=Math.round(src[i]);
    }
    const name='shadow_'+key;
    const q={x:x-w*rim/baseW,y:y-h*rim/baseH,w:w*W/baseW,h:h*H/baseH};
    jobs.push({key:name,img:dst,...q});
    const file=name+'.png';
    layers[name]={file,...q};
    writeFileSync(join(folder,file),PNG.sync.write(dst));
  }
  writeFileSync(join(folder,'layers.json'),JSON.stringify(layers,null,2)+'\n');
}
