/**
 * Registration of dinner-jacket panels on the 00 plate.
 * Coordinates use the original 1728 x 2364 positive-down canvas.
 * L and R are the performer's sides. Never mirror the complete suit.
 */
import { smooth } from './face/workshop.mjs';
import { refineProp } from './props.mjs';
import { makeEnsemble } from './ensemble.mjs';
import { refine,refineGrip,refineRoll } from './refine.mjs';
import { refineWelt } from './welt.mjs';
import { weave } from './stitch.mjs';
import { addPanels } from './panels.mjs';
import { createCanvas, loadImage, Path2D } from '@napi-rs/canvas';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here=fileURLToPath(new URL('.',import.meta.url));
const plate=await loadImage(join(here,'references/00-original.jpeg'));
const material=join(here,'registered');
const art=JSON.parse(readFileSync(join(material,'register.json'),'utf8'));
const cleanPalm=await loadImage(join(here,'generated/palm.png'));
const curl=await loadImage(join(here,'generated/curl.png'));
const pinch=await loadImage(join(here,'generated/pinch.png'));
const roll=await loadImage(join(here,'generated/roll.png'));
const poses=await loadImage(join(here,'generated/inbetweens.png'));
const atlas=await loadImage(join(material,'armature.png'));

/** The source atlas was painted with the bowl and sticks already in
 * place. Reconstruct the occluded edge before reattaching the item so
 * even the first empty-hand frame has a single contiguous silhouette. */
function closeGrip(key,c,p) {
  if(key==='chopsticks'){
    if(c.width!==340||c.height!==368)throw Error('stick hand registration');
    p.save();
    p.globalCompositeOperation='destination-out';
    p.fill(new Path2D('M0 0L104 0L191 53L168 65L121 119L109 141L64 175L0 169Z'));
    // A small remnant of the old rod ran into the outline of the thumb.
    p.fill(new Path2D('M104 91 L129 60 L168 38 L174 63 L154 93 Z'));
    p.restore();
    p.save();
    p.globalCompositeOperation='destination-over';
    const fill=p.createLinearGradient(184,50,212,87);
    fill.addColorStop(0,'#fcf9f4');fill.addColorStop(.36,'#e2ddd8');fill.addColorStop(.75,'#c0b8b2');
    fill.addColorStop(1,'#ada39e');
    p.fillStyle=fill;
    p.fill(new Path2D('M119 148 C128 118 155 86 177 62 Q193 44 208 34 L244 28 L263 51 L221 100 L159 145Z'));
    p.restore();
    p.save();
    const pad=p.createLinearGradient(116,153,156,100);
    pad.addColorStop(0,'#e7e1de');pad.addColorStop(.52,'#fcf9f7');pad.addColorStop(1,'#eee8e5');
    p.fillStyle=pad;
    p.fill(new Path2D('M114 159 Q116 143 135 123 L147 120 L144 149Z'));
    p.restore();
  }
  if(key==='support_front'){
    // Sample the very same clean fingertip underneath the foreground
    // matte. Without this, even an empty palm gets the old bowl edge.
    if(c.width!==120||c.height!==155)throw Error('front pad registration');
    const patch=createCanvas(c.width,c.height),q=patch.getContext('2d');
    const img=p.getImageData(0,0,c.width,c.height),out=img.data;
    q.imageSmoothingQuality='high';
    const dx=(38.829+33.411)*461/153.51,dy=(-66.693+87.849)*372/123.969;
    q.drawImage(cleanPalm,1.35-dx,-.2-dy,1396/3,1127/3);
    const fresh=q.getImageData(0,0,c.width,c.height).data;
    for(let y=0;y<c.height;y++)for(let x=0;x<c.width;x++){
      const i=(y*c.width+x)*4;
      if(!out[i+3])continue;
      for(let j=0;j<3;j++)out[i+j]=fresh[i+j];
      out[i+3]*=smooth(64,195,fresh[i+3])*smooth(148,100,y);
    }
    p.putImageData(img,0,0);
  }
  if(key==='support'){
    if(c.width!==461||c.height!==372)throw Error('palm registration');
    // The registered palm was painted around a bowl. Replace only the
    // former rim and its baked shadow. Leave the thumb, glove scale,
    // bracelet and foreground finger registration in their original space.
    const layer=createCanvas(c.width,c.height), r=layer.getContext('2d');
    if(cleanPalm.width!==1396||cleanPalm.height!==1127)throw Error('open palm plate size');
    r.imageSmoothingQuality='high';
    r.drawImage(cleanPalm,1.35,-.2,1396/3,1127/3);
    const img=p.getImageData(0,0,c.width,c.height),out=img.data;
    const fresh=r.getImageData(0,0,c.width,c.height).data;
    for(let y=39;y<216;y++)for(let x=140;x<396;x++){
      // The new plate has a slightly different thumb. Stay within the
      // heel, never blending a pair of shifted silhouettes at that edge.
      const amount=smooth(150,179,x)*smooth(394,360,x)*smooth(202,148,y)*
        smooth(48,71,y)*smooth(158,180,x+.48*(y-105));
      if(amount<=0)continue;
      const i=(y*c.width+x)*4;
      const newA=smooth(12,60,fresh[i+3])*fresh[i+3]*amount;
      const oldA=out[i+3]*(1-amount);
      const total=newA+oldA;
      for(let ch=0;ch<3;ch++)out[i+ch]=total>0?
        (fresh[i+ch]*newA+out[i+ch]*oldA)/total:0;
      out[i+3]=total;
    }
    p.putImageData(img,0,0);
  }
}

export async function tailor(out) {
  mkdirSync(out,{recursive:true});
  const layers={};
  function save(key,c,x,y,w=c.width,h=c.height){
    const file=key+'.png';
    writeFileSync(join(out,file),c.toBuffer('image/png'));
    layers[key]={file,x,y,w,h};
  }
  function clip(name,box,path,custom) {
    const [x,y,w,h]=box;
    const c=createCanvas(w,h),p=c.getContext('2d');
    p.translate(-x,-y);p.clip(new Path2D(path));
    p.drawImage(plate,0,0);
    custom?.(p);
    if(name.startsWith('crown') || name.startsWith('fore')) {
      const data=p.getImageData(0,0,w,h);
      // Remove white cyc fringe at the external contour. Black woven
      // cloth has no neutral white texels in the artwork.
      for(let i=0;i<data.data.length;i+=4){
        if(Math.min(data.data[i],data.data[i+1],data.data[i+2])>201) data.data[i+3]=0;
      }
      p.putImageData(data,0,0);
    }
    save(name,c,x,y);
    if(/^(fore|crown)[RL]$/.test(name))weave(name,c,x,y,save);
  }

  // The sleeve crown is intentionally asymmetrical. Its edge runs up to
  // the collar and under the jacket. There is no painted grey seam there.
  clip('crownR',[96,1070,262,512],
    'M258 1078 C220 1125 197 1153 169 1222 Q131 1310 112 1387 C95 1466 112 1536 173 1563 Q235 1596 306 1548 Q353 1514 344 1424 C332 1276 295 1148 257 1079Z');
  clip('crownL',[1355,1070,260,512],
    'M1456 1079 C1506 1129 1525 1174 1551 1243 C1582 1323 1607 1397 1607 1453 Q1607 1548 1522 1572 C1448 1598 1366 1556 1366 1458 C1369 1375 1402 1169 1456 1079Z');

  // A narrow return from the 00 jacket carries the armpit fold across
  // the edge of the exposed 01 torso. It lives wholly inside the sleeve.
  // Never mirror the material. Both sides keep their original light.
  for(const side of ['L','R']){
    const x0=side==='R'?174:1305, y0=1092;
    const c=createCanvas(233,357),p=c.getContext('2d');
    p.drawImage(plate,-x0,-y0);
    const img=p.getImageData(0,0,233,357),d=img.data;
    const fade=(v)=>{v=Math.max(0,Math.min(1,v));return v*v*(3-2*v);};
    for(let j=0;j<357;j++)for(let i=0;i<233;i++){
      const u=side==='R'?i:232-i,ptr=(j*233+i)*4;
      const edge=fade((u-93+j*.344)/29)*fade((228-u)/49)*fade(j/63)*fade((355-j)/34);
      d[ptr+3]=Math.min(d[ptr+3],255*edge*fade((130-d[ptr])/43));
    }
    p.putImageData(img,0,0);
    save('return'+side,c,x0,y0);
  }

  // Extend only hidden fabric beneath the independent metal bracelet.
  // Separate source strips keep the cuff pin round during foreshortening.
  clip('foreR',[96,1375,367,278],
    'M106 1471 Q116 1388 222 1384 Q267 1387 357 1399 L454 1418 L454 1627 Q310 1639 222 1618 Q107 1586 106 1471Z',
    p=>{
      p.drawImage(plate,244,1380,79,260,244,1380,213,260);
    });
  clip('foreL',[1246,1372,368,282],
    'M1604 1471 Q1596 1384 1484 1381 Q1431 1388 1353 1399 L1252 1416 L1254 1627 Q1395 1639 1480 1619 Q1604 1585 1604 1471Z',
    p=>{p.drawImage(plate,1394,1379,75,260,1249,1379,220,260);});
  clip('studR',[330,1564,46,54],
    'M336 1586 C336 1568 355 1564 365 1578 C377 1594 368 1615 355 1612 Q335 1606 336 1586Z');
  clip('studL',[1339,1566,45,54],
    'M1341 1597 C1342 1574 1363 1566 1374 1580 C1385 1594 1364 1618 1350 1613 Q1341 1608 1341 1597Z');

  // Keep both lobes from the master. The cut runs through their two real
  // junctions, never across a painted shirt, bow tie or button.
  clip('hollowR',[370,1240,493,414],
    'M378 1512 C378 1465 402 1403 442 1403 L493 1404 Q526 1403 541 1415 C576 1368 621 1316 670 1289 C706 1272 732 1251 760 1251 C787 1253 823 1273 842 1292 Q858 1326 858 1374 Q858 1397 835 1399 Q807 1401 770 1372 L756 1370 C735 1398 716 1433 729 1462 C739 1481 790 1502 824 1517 Q858 1530 858 1557 L858 1575 Q853 1606 822 1601 C788 1594 774 1567 725 1567 C685 1567 699 1585 602 1581 C592 1602 570 1608 555 1608 Q537 1646 465 1646 L434 1649 C398 1649 378 1578 378 1512Z');
  clip('hollowL',[851,1240,490,414],
    'M856 1376 Q857 1320 871 1291 C903 1267 933 1241 977 1257 C1042 1287 1124 1348 1173 1418 Q1188 1400 1210 1404 L1259 1401 C1305 1399 1332 1468 1332 1522 C1332 1601 1305 1652 1262 1648 L1212 1643 Q1174 1642 1156 1607 C1132 1607 1119 1596 1110 1579 Q1075 1584 1043 1578 C1016 1571 995 1567 965 1570 C926 1573 905 1603 882 1602 Q856 1602 856 1579 L856 1554 C857 1537 876 1523 896 1515 C939 1498 972 1492 982 1454 C991 1430 974 1399 959 1369 L943 1369 Q903 1402 878 1396 Q856 1395 856 1376Z');

  addPanels(save);
  for(const [n,key] of ['soft','half','open','folded','arc','curve','rollIn','edgeOn','rollOut'].entries()){
    const i=n%3, bent=n>=3;
    const c=createCanvas(724,724),p=c.getContext('2d');
    p.drawImage(n>=6?roll:bent?curl:poses,i*724,0,724,724,0,0,724,724);
    // The three generated wrist studies have straight alpha. Remove faint
    // white cyclorama residue only outside the silhouette.
    const img=p.getImageData(0,0,724,724),d=img.data;
    for(let i=3;i<d.length;i+=4)d[i]=Math.min(255,Math.max(0,(d[i]-30)*1.23));
    p.putImageData(img,0,0);
    const [x,y]=[[117,410],[96,439],[158,501],[117,449],[104,449],[106,449],[127,399],[98,399],[91,399]][n];
    const k=n>=6?.775:bent?.765:.815;
    save(key,refineRoll(key,refine(key,c,x,y,k),x,y,k),-x*k,-y*k,724*k,724*k);
  }
  // Intermediate curls during a salute. Each source cell is registered
  // to the wave wrist (235 across the metal band, 214 at the white welt).
  if(pinch.width!==2172||pinch.height!==724)throw Error('pinch study dimensions');
  for(const [i,name] of ['pinchA','pinchB','pinchC'].entries()){
    const c=createCanvas(724,724),p=c.getContext('2d');
    p.drawImage(pinch,i*724,0,724,724,0,0,724,724);
    const img=p.getImageData(0,0,724,724),d=img.data;
    for(let j=3;j<d.length;j+=4)d[j]=(d[j]-161)*3.05;
    p.putImageData(img,0,0);
    const k=.648;
    save(name,c,-218*k,-541*k,724*k,724*k);
  }
  // Last quarter of each wrist turn. Keep the native study unmodified,
  // register to the cuff centre and reduce exactly once in premultiplied RGBA.
  for (const [key,w,h,px,py,k] of [
    ['pinchD',1153,1364,397,922,.393],
    ['dawn',1254,1254,187,770,.444],
    ['softGrip',1254,1254,201,776,.444],
    ['tray',1254,1254,277,868,.497],
    ['dish',1402,1122,302,814,.474],
    // The dorsal thumb just clears the folded fingers. Both the 529
    // pixel cuff diameter and the wrist centre are measured on the study.
    ['receive',1312,1199,293,627,.444],
    // The fingertips separate as the palm turns to present a triangle.
    ['rise',1254,1254,176,769,.474],
    // The measured diameters are 496 and 486. Both project to the
    // same 235-unit gold ring as the wave, throughout the palm turn.
    ['petal',1254,1254,180,769,.474],
    ['spread',1254,1254,178,752,.483]
  ]) {
    const raw=await loadImage(join(here,'generated',key+'.png'));
    if(raw.width!==w||raw.height!==h) throw Error('Missing inbetween '+key);
    const original=createCanvas(w,h),p=original.getContext('2d');
    p.drawImage(raw,0,0);
    const rgba=p.getImageData(0,0,w,h);
    const d=rgba.data;
    for(let j=0;j<d.length;j+=4){
      d[j+3]=(d[j+3]-97)*2.05;
      if((key==='tray'||key==='dish'||key==='receive') && d[j+3]){
        // Neutralise the rose cast of the cloth studies. Keep
        // the champagne trim and its reflected light unchanged.
        const cloth=smooth(31,13,d[j]-d[j+2]);
        const rim=smooth(95,186,d[j])*smooth(255,239,d[j]);
        const light=cloth*rim;
        d[j]+=light*(key==='dish'?4:1);
        d[j+1]+=light*(key==='dish'?8.5:5.5);
        d[j+2]+=light*(key==='dish'?7.8:5.5);
      }
    }
    p.putImageData(rgba,0,0);
    const c=createCanvas(Math.round(w*.565),Math.round(h*.565)), q=c.getContext('2d');
    q.imageSmoothingEnabled=true;q.imageSmoothingQuality='high';
    if(key==='dish'){
      // Along the cuff normal, 535 reference pixels project to 498 at
      // this camera angle. Register the study once at source resolution.
      // Keep transverse pad/cuff measurements fixed at the wave scale.
      q.scale(c.width/w,c.height/h);q.translate(px,py);q.rotate(-.684);
      q.scale(498/535,1);q.rotate(.684);
      q.drawImage(original,-px,-py);
    }else q.drawImage(original,0,0,c.width,c.height);
    save(key,c,-px*k,-py*k,w*k,h*k);
  }
  function read(key){
    const sprite=art.sprites[key];
    const [x,y,w,h]=sprite.uv;
    const c=createCanvas(w,h),p=c.getContext('2d');
    p.drawImage(atlas,x,y,w,h,0,0,w,h);
    closeGrip(key,c,p);
    return [refineWelt(key,refineGrip(key,c)),sprite.rect];
  }
  const suppressed=new Set(['edge_L','edge_R','fold_L','fold_R','heart_hollow','onigiri','heart','prop_cheer_glowstick','mic','mic_front','mic_item']);
  const keys=Object.keys(art.sprites).filter(k=>!suppressed.has(k));
  for (const key of keys){
    const [c,rect]=read(key);
    save(key,await refineProp(key,c),...rect);
  }
  await makeEnsemble(material,read,save);
  writeFileSync(join(out,'layers.json'),JSON.stringify(layers,null,2)+'\n');
  return layers;
}
