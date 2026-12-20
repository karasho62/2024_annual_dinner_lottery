// Inspection only. Reference grid and virtual cuff pivots for the tailoring pass.
import { loadImage, createCanvas } from '@napi-rs/canvas';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const here=path.dirname(fileURLToPath(import.meta.url));
const at=p=>path.resolve(here,p);
const from=at('../../../langcore-live2d-studio/public/characters/onigiri_mc');
const out=at('../../../../inspect');
fs.mkdirSync(out,{recursive:true});
const arm=JSON.parse(fs.readFileSync(path.join(from,'rig.json'),'utf8')).armature;
const pic=await loadImage(path.join(from,'armature.png'));
const original=await loadImage(at('references/00-original.jpeg'));
function save(c,name){fs.writeFileSync(path.join(out,name+'.png'),c.toBuffer('image/png'))}
function grid(im, x,y,w,h,step,name){
 const sheet=createCanvas(w,h),c=sheet.getContext('2d');
 c.drawImage(im,-x,-y);
 c.strokeStyle='#50edfa88';c.fillStyle='#34d3ed';c.lineWidth=.7;c.font='12px Arial';
 for(let i=0;i<w;i+=step){
  c.beginPath();c.moveTo(i,0);c.lineTo(i,h);c.stroke();c.fillText(String(x+i),i+1,14)
 }
 for(let j=0;j<h;j+=step){c.beginPath();c.moveTo(0,j);c.lineTo(w,j);c.stroke();c.fillText(String(y+j),2,j+13)}
 save(sheet,name);
}
grid(original,50,1050,1600,650,50,'grid');
for (const [file,name] of [['01-neutral-front.png','idle'],['04-mc-wave.png','host']]){
 const img=await loadImage(at('references/'+file));
 console.log(file,img.width,img.height);
 grid(img,0,400,img.width,name==='host'?480:810,40,name);
}
const ids=['wave','idle','mic','chopsticks','finger_heart','support','thick','thin','thumbsup','cheer','mini_heart','onigiri','heart','heart_light','mic_item'];
const sheet=createCanvas(1350,1660),c=sheet.getContext('2d');
c.fillStyle='#2f414d';c.fillRect(0,0,1350,1660);
ids.forEach((name,i)=>{
 const sprite=arm.sprites[name], [x,y,w,h]=sprite.rect;
 const scale=Math.min(296/h,410/w),ox=450*(i%3)+225-scale*(x+w/2),oy=332*Math.floor(i/3)+175-scale*(y+h/2);
 c.save();c.translate(ox,oy);c.scale(scale,scale);c.drawImage(pic,...sprite.uv,x,y,w,h);
 c.strokeStyle='#67e9f7';c.lineWidth=.55;c.beginPath();c.arc(0,0,30,0,7);c.moveTo(-40,0);c.lineTo(40,0);c.moveTo(0,-40);c.lineTo(0,40);c.stroke();
 c.restore();c.fillStyle='white';c.font='14px Arial';c.fillText(name,450*(i%3)+10,332*Math.floor(i/3)+16);
});
save(sheet,'hands')
