/** Offline deterministic layout. Do not update the legacy rigs or pack files.
 * Authoring inputs live next to this script. Distributable PNGs are paired
 * with the Studio's optional loader. Set --out to verify from an empty folder.
 */
import {digest,profile,layerStats,indexInputs,verify} from './audit.mjs';
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync, writeFileSync, mkdirSync, renameSync, lstatSync, mkdtempSync, unlinkSync, rmdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { PNG } from 'pngjs';
import { addShadows } from './shade.mjs';

const base=fileURLToPath(new URL('.',import.meta.url));
const args=process.argv.slice(2);
function setting(name,def){
  const i=args.indexOf(name);
  if(i<0)return def;
  if(!args[i+1]||args[i+1].startsWith('-'))throw Error('Missing directory');
  return resolve(args[i+1]);
}
const out=setting('--out',resolve(base,'../../../langcore-live2d-studio/public/characters/onigiri_mc/painted'));
const source=setting('--layers',resolve(base,'layers'));
const padding=16;
const locked=args.includes('--locked');
const lock=join(base,'painted.lock.json');
if(locked&&!existsSync(lock))throw Error('Missing painted.lock.json');
for(let i=0;i<args.length;i++){
  if(['--layers','--out'].includes(args[i])){i++;continue;}
  if(!['--verify','--locked','--seal','--full'].includes(args[i]))throw Error('Unknown option '+args[i]);
}
if(args.includes('--verify') || args.includes('--seal')){
  const info=verify(out,{locked:args.includes('--locked')});
  if(args.includes('--seal')){
    writeFileSync(join(base,'painted.lock.json'),JSON.stringify(info,null,2)+'\n',{flag:'wx'});
  }
  process.exit(0);
}
// The complete set is the default, including when rebuilt outside the studio.
const {tailor}=await import('./tailor.mjs');
const inputs=indexInputs();
const inputRevision=digest(JSON.stringify(inputs));
if(existsSync(lock)){
  const expected=JSON.parse(readFileSync(lock,'utf8'));
  if(inputRevision!==digest(JSON.stringify(expected.inputs)))throw Error('Refusing to rebuild with modified workshop inputs');
}
const face=join(source,'face'),sleeves=join(source,'arms');
mkdirSync(out,{recursive:true});
mkdirSync(face,{recursive:true});
const rebuild=spawnSync(process.execPath,[join(base,'face/build.mjs'),face,join(source,'repair.png')],{stdio:'inherit'});
if(rebuild.status!==0)throw Error('face build failed');
await tailor(sleeves);
const jobs=[];
for(const folder of [face,sleeves]){
  const layers=JSON.parse(readFileSync(join(folder,'layers.json'),'utf8'));
  for(const [key,{file,x,y,w,h}] of Object.entries(layers)){
    if(!/^[a-zA-Z][a-zA-Z0-9_]*$/.test(key)||file!==key+'.png'||jobs.some(j=>key===j.key))throw Error(key);
    const img=PNG.sync.read(readFileSync(join(folder,file)));
    if(!img.data.some((n,i)=>i%4===3 && n>0))throw Error('empty '+key);
    jobs.push({key,x,y,w,h,img});
  }
}
const shadows=join(source,'shadows');
mkdirSync(shadows,{recursive:true});
addShadows(jobs,shadows);
// Preserve the hidden margins on every curtain/rod with a reveal axis.
// Only trim all-transparent margins on wrist studies with an explicit
// (0,0) local pivot. No additional resampling occurs during packing.
const studies=/^(?:shadow_)?(?:soft|half|open|folded|arc|curve|rollIn|edgeOn|rollOut|dawn|softGrip|tray|dish|receive|rise|petal|spread|pinch[ABCD])$/;
for(const j of jobs)if(studies.test(j.key)){
  const [left,top,right,bottom]=layerStats(j.img).alpha;
  const l=Math.max(0,4*Math.floor((left-4)/4)),t=Math.max(0,4*Math.floor((top-4)/4));
  const w0=j.img.width,h0=j.img.height;
  const w=Math.min(w0,right+4)-l,h=Math.min(h0,bottom+4)-t;
  const crop=new PNG({width:w,height:h});
  PNG.bitblt(j.img,crop,l,t,w,h,0,0);
  j.x+=l*j.w/w0;j.y+=t*j.h/h0;j.w*=w/w0;j.h*=h/h0;
  if(layerStats(j.img).alpha[4]!==layerStats(crop).alpha[4])throw Error('Clipped '+j.key);
  j.crop=[l,t,w0,h0];j.img=crop;
}
const sprites={},atlases=[];
const variant=/^(fore|crown)[LR](Down|Up|Grip)$/;
const faceKeys=new Set(Object.keys(JSON.parse(readFileSync(join(face,'layers.json'),'utf8'))));
const primary=k=>faceKeys.has(k)||/^(shadow_|crown|fore|return|stud|host|hollow|wave|idle)/.test(k);
const blocks=jobs.filter(j=>!variant.test(j.key)).map(j=>{
  const stack=[j,...jobs.filter(p=>variant.test(p.key)&&p.key.startsWith(j.key))];
  return {stack,W:(j.img.width+padding*2)*stack.length,H:j.img.height+padding*2,key:j.key};
});
// In ordinary hosting, all opaque art and contact shadows come from page 0.
// Keep the page break at the infrequently used drawings. Choose the most
// compact deterministic row layout for each set within the WebGL2 limit.
function layout(blocks){
  const ordered=blocks.slice().sort((a,b)=>b.H-a.H||b.W-a.W||(a.key<b.key?-1:1));
  let best;
  for(let width=2560;width<=4096;width+=16){
    const rows=[],units=[];let height=0;
    for(const {stack,W,H} of ordered){
      if(W>width){height=Infinity;break;}
      let row=rows.find(row=>row.h>=H&&width-row.x>=W);
      if(!row){row={x:0,y:height,h:H};rows.push(row);height+=H;}
      for(const item of stack){
        const {img}=item;
        const uv=[row.x+padding,row.y+padding,img.width,img.height];
        units.push({uv,img,item});row.x+=img.width+padding*2;
      }
    }
    height=Math.ceil(height/16)*16;
    if(height>4096)continue;
    if(!best||height*width<best.height*best.width)best={width,height,units};
  }
  if(!best)throw Error('Texture set no longer fits a WebGL page');
  return best;
}
const groups=[layout(blocks.filter(b=>primary(b.key))),layout(blocks.filter(b=>!primary(b.key)))];
if(groups.reduce((n,p)=>n+p.width*p.height,0)>30e6)throw Error('Atlas pixel budget');
for(const [atlas,page] of groups.entries())for(const {item,uv} of page.units){
  const {key,x,y,w,h,img,crop}=item;
  sprites[key]={atlas,uv,x,y,w,h,...layerStats(img),...(crop?{crop}:{})};
}
const files=new Map();
for(const [i,{width,height,units}] of groups.entries()){
  const page=new PNG({width,height:Math.ceil(height/16)*16});
  page.data.fill(0);
  for(const {uv:[x,y,w,h],img} of units) PNG.bitblt(img,page,0,0,w,h,x,y);
  const rgba=digest(page.data);
  const name='plate-'+i+'.png', bytes=PNG.sync.write(page,{filterType:4,deflateLevel:7});
  files.set(name,bytes);
  atlases.push({name,width,height:page.height,sha256:digest(bytes),rgba});
}
const manifest={schema:1,version:'2.6.0',inputRevision,profile,atlases,sprites};
manifest.revision=digest(JSON.stringify(manifest));
if(inputRevision!==digest(JSON.stringify(indexInputs())))throw Error('Workshop inputs changed during build');
files.set('manifest.json',Buffer.from(JSON.stringify(manifest,null,2)+'\n'));
// Validate the complete staging area, including the decoded pixels and source
// seal, before touching an installed texture. Publish the manifest last.
// On a process interruption the loader rejects a mismatched set and stays 2D.
const staging=mkdtempSync(join(out,'.verify-'));
const previous=new Map(),changed=[];
try{
  for(const [name,bytes] of files){
    const dest=join(out,name);
    if(existsSync(dest)){
      const s=lstatSync(dest);
      if(!s.isFile()||s.isSymbolicLink()||s.size>24e6)throw Error('Unexpected output '+dest);
      previous.set(name,readFileSync(dest));
    }
    writeFileSync(join(staging,name),bytes,{flag:'wx'});
  }
  verify(staging,{locked});
  try{
    for(const [name,bytes] of files){
      if(previous.get(name)?.equals(bytes))continue;
      renameSync(join(staging,name),join(out,name));
      changed.push(name);
    }
  }catch(error){
    for(const name of changed.reverse()){
      const tmp=join(staging,name),dest=join(out,name);
      if(previous.has(name)){
        writeFileSync(tmp,previous.get(name),{flag:'wx'});renameSync(tmp,dest);
      }else unlinkSync(dest);
    }
    throw error;
  }
}finally{
  for(const name of files.keys()){
    const tmp=join(staging,name);
    if(existsSync(tmp))unlinkSync(tmp);
  }
  rmdirSync(staging);
}
console.log('Painted',manifest.version,manifest.revision,jobs.length,'sprites',atlases.map(a=>[a.width,a.height]));
