import{createCanvas,loadImage}from'@napi-rs/canvas';
import {fileURLToPath} from 'node:url';
const pic=await loadImage(fileURLToPath(new URL('./references/11-grip.png',import.meta.url)));
const ctx=createCanvas(pic.width,pic.height).getContext('2d');ctx.drawImage(pic,0,0);
const d=ctx.getImageData(0,0,pic.width,pic.height).data;
for(let y=65;y<334;y+=10){
 let x=625,z=1000; const ok=(x,y)=>{let i=4*(y*pic.width+x);return d[i]<100&&d[i+1]<95&&d[i+2]<90};
 while(x<940&&!ok(x,y))x++;
 while(z>650&&!ok(z,y))z--;
 console.log(y,x,z);
}