import{createCanvas,loadImage}from'@napi-rs/canvas';
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
const {ids,path,out,cols,w,h,region}=JSON.parse(readFileSync(process.argv[2],'utf8'));
const C=createCanvas(w*cols,(h+20)*Math.ceil(ids.length/cols)),ctx=C.getContext('2d');
ctx.fillStyle='#0b111d';ctx.fillRect(0,0,C.width,C.height);
ctx.fillStyle='#fafafa';ctx.font='13px Arial';ctx.imageSmoothingQuality='high';
for(const [i,n] of ids.entries()){
 const src=typeof n==='string'?n:n.toString().padStart(4,'0')+'.jpg';
 const img=await loadImage(join(path,src));
 const x=w*(i%cols),y=(h+20)*Math.floor(i/cols);
 const [u,v,a,b]=region??[0,0,img.width,img.height];
 const k=Math.min(w/a,h/b);
 ctx.drawImage(img,u,v,a,b,x+(w-a*k)*.5,y+(h-b*k)*.5,k*a,k*b);
 ctx.fillText(String(n),x+6,y+h+15);
}
writeFileSync(out,C.toBuffer('image/jpeg',96));