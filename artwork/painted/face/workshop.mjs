/**
 * Fixed, source-resolution cut paths. All pixel positions are in 00-original
 * coordinates unless explicitly marked as plate-local. No network or AI run.
 */
import { createCanvas, loadImage, Path2D } from '@napi-rs/canvas';
import { PNG } from 'pngjs';
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

export const workshop = resolve(dirname(fileURLToPath(import.meta.url)), '..');
export const limit = (x, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, x));
export function smooth(a, b, x) { const t = limit((x-a)/(b-a)); return t*t*(3-2*t); }
export const mix = (a,b,k) => a+(b-a)*k;
export function blend(f,b,a) {
  if (a<=0) return f;
  if (a>=1) return b;
  return [mix(f[0],b[0],a),mix(f[1],b[1],a),mix(f[2],b[2],a),mix(f[3],b[3],a)];
}
export const oval = (x,y,cx,cy,rx,ry)=>Math.hypot((x-cx)/rx,(y-cy)/ry);
const byte = f=>Math.round(limit(f,0,255));
export function paint(w,h,draw){
  const ctx=createCanvas(w,h).getContext('2d');
  draw(ctx);
  const pixels=ctx.getImageData(0,0,w,h).data;
  const read=(x,y)=>{
    const i=4*(limit(Math.round(x),0,w-1)+w*limit(Math.round(y),0,h-1));
    return [pixels[i],pixels[i+1],pixels[i+2],pixels[i+3]];
  };
  read.w=w;read.h=h;
  return read;
}
export async function reference(name,coords) {
  const asset=await loadImage(readFileSync(resolve(workshop,name)));
  const {width,height}=asset;
  const [x,y,w,h] = coords || [0,0,width,height];
  const source=paint(w,h,ctx=>{
    ctx.imageSmoothingQuality='high';
    ctx.drawImage(asset,0,0,w,h);
  });
  const read=(u,v)=>source(u-x,v-y);
  read.w=w;read.h=h;
  return read;
}
export function pathMask(rect,path){
  const [x,y,w,h]=rect;
  const mask=paint(w,h,c=>{
    c.fillStyle='#fff';
    c.translate(-x,-y);
    c.fill(typeof path==='string'?new Path2D(path):path);
  });
  return (u,v)=>u<x||v<y||u>=x+w||v>=y+h ? 0 : mask(u-x,v-y)[3]/255;
}
// The white photo background enters the outermost source pixels of dark
// objects. Retain native edge detail, suppress the white fringe on dark stages.
export function unmatte(rgb, inner, cover){
  if(cover<=0) return [0,0,0,0];
  const [r,g,b]=rgb, dr=(r+g+b-inner[0]-inner[1]-inner[2])/3;
  if(dr<15) return [r,g,b,cover*255];
  const z=limit((dr-8)/38)*smooth(210,70,(inner[0]+inner[1]+inner[2])/3);
  return [mix(r,inner[0],z),mix(g,inner[1],z),mix(b,inner[2],z),cover*255];
}
export function exportSet(folder){
  const layers={};
  mkdirSync(folder,{recursive:true});
  return {
    sprite(name,rect,sample,display=rect){
      if (layers[name])throw Error('Duplicate layer '+name);
      const [x,y,w,h]=rect;
      const data=Buffer.alloc(w*h*4);
      let covered=0;
      for(let v=0,i=0;v<h;v++)for(let u=0;u<w;u++,i+=4) {
        const c=sample(x+u,y+v);
        if(!c||!(c[3]>.49))continue;
        data[i]=byte(c[0]);data[i+1]=byte(c[1]);data[i+2]=byte(c[2]);data[i+3]=byte(c[3]);
        covered++;
      }
      if(!covered)throw Error('Empty '+name);
      const file=name+'.png';
      writeFileSync(resolve(folder,file),PNG.sync.write({width:w,height:h,data},{deflateLevel:7}));
      const [dx,dy,dw,dh]=display;
      layers[name]={file,x:dx,y:dy,w:dw,h:dh};
    },
    commit(){
      writeFileSync(resolve(folder,'layers.json'),JSON.stringify(layers,null,2)+'\n');
      console.log(Object.keys(layers).length, 'face sprites');
    },
  };
}
export const master=[0,0,1728,2364];

