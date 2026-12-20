// Build a portable, no-network audition from one sealed Studio snapshot.
// The static page executes the actual motion solver, shaders, meshes & pose resolver.
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
const root=path.resolve(process.argv[2]||'D:/onigiri-p26');
const report=path.resolve(process.argv[3]||'D:/2024_annual_dinner_lottery/artifacts/onigiri-p26-review');
const studio=path.join(root,'candidate/langcore-live2d-studio');
const assets=path.join(studio,'public/characters/onigiri_mc');
const read=p=>fs.readFileSync(p,'utf8'),load=p=>JSON.parse(read(p));
const hash=x=>crypto.createHash('sha256').update(x).digest('hex');
const live=load(path.join(root,'vault','F26H-langcore-live2d-studio.json'));
function sealed(p){
  const data=fs.readFileSync(p),key=path.relative(studio,p).replaceAll('\\','/');
  if(hash(data)!==live[key])throw Error(key+' modified');
  return data;
}
const esbuild=require(path.join(studio,'node_modules/esbuild'));
const local=k=>read(path.join(__dirname,k));
const out=esbuild.buildSync({absWorkingDir:studio,stdin:{contents:local('app.js'),sourcefile:'viewer.ts',resolveDir:studio,loader:'ts'},target:'chrome112',metafile:true,platform:'browser',format:'iife',bundle:true,write:false,minify:true});
const files={};
for(const k of Object.keys(out.metafile.inputs)){
 if(k==='viewer.ts')continue;
 if(!k.startsWith('src/'))throw Error(k);
 files[k]=hash(sealed(path.resolve(studio,k)));
}
const book=JSON.parse(sealed(path.join(assets,'painted','manifest.json')));
const plots=book.atlases.map(a=>{
 const bytes=sealed(path.join(assets,'painted',a.name));
 if(hash(bytes)!==a.sha256)throw Error(a.name);
 return bytes.toString('base64');
});
const parts=JSON.parse(sealed(path.join(assets,'rig.json'))).parts.map(({id,visible})=>[id,!!visible]);
const pack=JSON.parse(sealed(path.join(studio,'src/characters/onigiri_mc/pack.json')));
const take=load(path.join(report,'encoreH/greeting/frames.json'));
const inputs=JSON.stringify([take.source,take.audio,take.frames.map(f=>[f.t,f.ids,f.p])]);
if(hash(inputs)!=='e662120efdf5d6434dbfca4b3735fd2150057721acc3156b165711d94b43e8a0')
  throw Error('Opening take uses different performance inputs');
const gallery=load(path.join(report,'takes-h/gallery.json'));
if(take.revision!==book.revision||take.frames.length!==600||gallery.length!==31)throw Error('Edition mismatch');
if(Object.keys(book.sprites).length!==172)throw Error('Sprite count changed')
const line=fs.readFileSync(path.join(root,'phrase1.wav')).toString('base64');
const data={line,book,plots,parts,props:pack.props,poses:gallery.map(({key,name})=>[key,name]),voice:fs.readFileSync(path.join(root,'take.wav')).toString('base64'),clip:take.frames.map(({ids,p,t})=>({ids,p,t}))};
const html=local('page.html').replace('/*LAYOUT*/',()=>local('style.css')).replace('/*APP*/',()=>(
  'const ARCHIVE='+JSON.stringify(data).replaceAll('<','\\u003c')+';\n'+out.outputFiles[0].text));
if(/https?:\/\//.test(html.replaceAll('http://www.w3.org/2000/svg','')))throw new Error('external URL');
fs.writeFileSync(path.join(report,'play-h.html'),html);
fs.mkdirSync(path.join(report,'workshop','player-h'),{recursive:true});
for(const file of ['page.html','style.css','app.js','build.cjs'])fs.copyFileSync(path.join(__dirname,file),path.join(report,'workshop','player-h',file));
fs.writeFileSync(path.join(report,'workshop','player-h','inputs.json'),JSON.stringify({files,performance:hash(inputs),release:book.revision,output:hash(html),bytes:Buffer.byteLength(html)},null,2));
console.log(hash(html),Buffer.byteLength(html),Object.keys(files).length);
