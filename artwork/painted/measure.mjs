import{createCanvas,loadImage}from'@napi-rs/canvas';
import {fileURLToPath} from 'node:url';
const pic=await loadImage(fileURLToPath(new URL('./references/00-original.jpeg',import.meta.url)));
const ctx=createCanvas(pic.width,pic.height).getContext('2d');ctx.drawImage(pic,0,0);
const d=ctx.getImageData(0,0,pic.width,pic.height).data;
const rgb=(x,y)=>{let i=4*(y*pic.width+x);return [d[i],d[i+1],d[i+2]]};
let get=(x,y)=>rgb(x,y).reduce((a,x)=>a+x,0)/3;
for(let y=1080;y<=1620;y+=20){
 let x=95;while(x<310&&get(x,y)>75)x++;
 let e=1625;while(e>1398&&get(e,y)>75)e--;
 console.log(y,x,e)
}
for(let x=120;x<415;x+=15) {
 let y=1652;while(y>1520&&get(x,y)>77)y--;
 let z=1652;while(z>1520&&get(1709-x,z)>77)z--;
 console.log('bottom',x,y,1709-x,z)
}
for(let x=500;x<850;x+=10){
 let y=1235;while(y<1470 && rgb(x,y)[2]<210)y++;
 let z=1235;while(z<1470 && rgb(1713-x,z)[2]<210)z++;
 console.log('finger',x,y,1713-x,z)
}