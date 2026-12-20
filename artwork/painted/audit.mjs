/** Reproducible source and texture audit for the independent painted appearance. */
import {createHash} from 'node:crypto';
import {readFileSync,readdirSync,lstatSync,existsSync} from 'node:fs';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {PNG} from 'pngjs';

const base=fileURLToPath(new URL('.',import.meta.url));
export const digest=data=>createHash('sha256').update(data).digest('hex');
const encode=data=>digest(JSON.stringify(data));
const assert=(ok,note)=>{if(!ok)throw Error('Painted audit: '+note);};
export const profile=JSON.parse(readFileSync(join(base,'profile.json'),'utf8'));
const seal=join(base,'painted.lock.json');

export function indexInputs(){
  const keys=['profile.json','package.json','package-lock.json',
    ...['audit','build','ensemble','panels','props','refine','shade','stitch','tailor','welt'].map(n=>n+'.mjs')];
  for(const name of ['face','generated','references','registered','registered/trim','plates']){
    for(const file of readdirSync(join(base,name),{withFileTypes:true})){
      if(file.isFile() && /\.(mjs|png|jpeg|json|txt)$/.test(file.name))keys.push(name+'/'+file.name);
    }
  }
  return Object.fromEntries(keys.sort().map(key=>{
    const bytes=readFileSync(join(base,key));
    return [key,{bytes:bytes.length,sha256:digest(bytes)}];
  }));
}
export function layerStats(im){
  const {width:w,height:h,data}=im;
  let x0=w,y0=h,x1=-1,y1=-1,lit=0,partial=0;
  for(let y=0,i=3;y<h;y++)for(let x=0;x<w;x++,i+=4){
    const a=data[i];if(!a)continue;
    lit++;if(a<255)partial++;
    if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y;
  }
  assert(lit>0,'empty sprite');
  return {rgba:digest(data),alpha:[x0,y0,x1+1,y1+1,lit,partial]};
}
function region(bytes,x,y,w,h){
  const layer=new PNG({width:w,height:h});
  PNG.bitblt(bytes,layer,x,y,w,h,0,0);
  return layer;
}
export function verify(out,{locked=false}={}){
  const read=(name,limit)=>{
    const file=join(out,name),s=lstatSync(file);
    assert(s.isFile() && !s.isSymbolicLink() && s.size<=limit,'invalid file '+name);
    return readFileSync(file);
  };
  const book=JSON.parse(read('manifest.json',192*1024).toString('utf8'));
  const {revision,...data}=book;
  assert(book.version==='2.6.0' && book.schema===1 && revision===encode(data),'revision');
  assert(encode(book.profile)===encode(profile),'registration profile');
  const inputs=indexInputs();
  assert(book.inputRevision===encode(inputs),'workshop input fingerprint');
  if(locked||existsSync(seal)){
    const lock=JSON.parse(readFileSync(seal,'utf8'));
    assert(lock.revision===revision && encode(lock.inputs)===book.inputRevision,'sealed input or output changed');
  }
  assert(Array.isArray(book.atlases) && book.atlases.length>0 && book.atlases.length<=8,'atlas list');
  const tex=[];
  let pixels=0;
  for(const [i,a] of book.atlases.entries()){
    assert(a.name==='plate-'+i+'.png','unexpected path');
    const bytes=read(a.name,24000000);
    assert(digest(bytes)===a.sha256,a.name+' digest');
    const w=bytes.readUInt32BE(16),h=bytes.readUInt32BE(20);
    pixels+=w*h;
    assert(bytes.readUInt32BE(0)===0x89504e47&&bytes.readUInt32BE(4)===0x0d0a1a0a&&
      w===a.width&&h===a.height&&w>0&&h>0&&w<=4096&&h<=4096&&pixels<=30e6,'invalid atlas header');
    const bitmap=PNG.sync.read(bytes);
    assert(digest(bitmap.data)===a.rgba,a.name+' pixel digest');
    tex.push(bitmap);
  }
  const table=Object.entries(book.sprites);
  assert(table.length===172,'incomplete sprite table');
  const samples=new Map(),occupied=tex.map(()=>[]);
  for(const [key,v] of table){
    assert(/^[a-zA-Z][a-zA-Z0-9_]{0,60}$/.test(key) && Number.isSafeInteger(v.atlas) &&
      Array.isArray(v.uv)&&v.uv.length===4 && v.uv.every(Number.isSafeInteger),key+' registration');
    const page=tex[v.atlas], [x,y,w,h]=v.uv;
    assert(page && x>=16 && y>=16 && w>0 && h>0 && x+w+16<=page.width && y+h+16<=page.height,
      key+' atlas bounds');
    assert([v.x,v.y,v.w,v.h].every(n=>Number.isFinite(n)&&Math.abs(n)<=4096) && v.w>0 && v.h>0,key+' display bounds');
    for(const [l,t,r,b] of occupied[v.atlas])assert(x+w+32<=l||y+h+32<=t||x>=r+32||y>=b+32,key+' overlap');
    occupied[v.atlas].push([x,y,x+w,y+h]);
    if(v.crop){
      assert(Array.isArray(v.crop)&&v.crop.length===4&&v.crop.every(Number.isSafeInteger),key+' trim');
      const [l,t,w0,h0]=v.crop;
      assert(l>=0&&t>=0&&l+w<=w0&&t+h<=h0&&w0<=4096&&h0<=4096,key+' trim bounds');
    }
    const layer=region(page,x,y,w,h), stats=layerStats(layer);
    assert(stats.rgba===v.rgba && encode(stats.alpha)===encode(v.alpha),key+' pixel or coverage mismatch');
    if(/^(fore|crown)[LR]/.test(key))samples.set(key,layer.data);
  }
  for(const key of ['foreR','foreL','crownR','crownL']){
    for(const suffix of key.endsWith('R')?['Up','Down','Grip']:['Up','Down']){
      const left=samples.get(key),right=samples.get(key+suffix);
      assert(left&&left.length===right?.length && book.sprites[key].atlas===book.sprites[key+suffix].atlas,key+' material mismatch');
      for(let p=3;p<left.length;p+=4)if(left[p]!==right[p])throw Error('Alpha drift '+key+suffix);
    }
  }
  const info={revision,inputs};
  console.log('Verified '+table.length+' sprites, '+tex.length+' atlases ('+pixels+' px), '+Object.keys(inputs).length+
    ' inputs, '+(locked?'sealed ':'')+revision);
  return info;
}
