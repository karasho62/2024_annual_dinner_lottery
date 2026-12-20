from pathlib import Path
import hashlib,json,shutil,subprocess,os,sys
here=Path(__file__).resolve().parent
baseline=here/'vault'
assert here.name=='onigiri-p26'
baseline.mkdir(exist_ok=True)
main='2024_annual_dinner_lottery'
studio='langcore-live2d-studio'
orig=Path('D:/')
r27=orig/'onigiri-v25/candidate'
def sha(path):
 with path.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
skip={'node_modules','.git','env','.venv','.vite','__pycache__','coverage','.pytest_cache','server/cache','server/data','server/.env','product/dist','dist'}
def walk(path,root):
 for d,dirs,files in os.walk(path):
  dirs[:]=[n for n in dirs if n not in skip and (Path(d)/n).relative_to(root).as_posix() not in skip and not (Path(d)/n).is_junction() and not (Path(d)/n).is_symlink()]
  for f in files:
   file=Path(d)/f
   if not file.is_symlink() and not f.startswith('.env') and not f.endswith('.pyc'): yield file.relative_to(root).as_posix()
def snapshot(label,root,names):
 out={}
 for name in sorted(set(names)):
  if any(name.startswith(x+'/') for x in ('server/data','server/cache')):continue
  file=root/name
  if not file.is_file() or file.is_symlink():continue
  key=sha(file)
  obj=baseline/'objects'/key[:2]/key
  if not obj.exists():
   obj.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(file,obj)
  if sha(obj)!=key:raise IOError(name)
  out[name]=key
 (baseline/(label+'.json')).write_text(json.dumps(out,indent=1,ensure_ascii=False),'utf8')
 print(label,len(out),flush=True)
 return out
def gitfiles(root,label):
 cmd=['git','--no-optional-locks','-C',str(root)]
 for what,ex in [('head',['rev-parse','HEAD']),('status',['status','--porcelain=v1','-uall'])]:
  (baseline/(label+'-'+what+'.txt')).write_bytes(subprocess.check_output(cmd+ex))
 a=subprocess.check_output(cmd+['ls-files','--cached','--others','--exclude-standard','-z'])
 return [k.decode('utf-8') for k in a.split(b'\0') if k]
if __name__=='__main__':
 assert not (here/'READY').exists()
 for name in (studio,main):
  for folder,tag in ((orig,'original'),(orig/'onigiri-1219/candidate','v24')):
   root=folder/name
   snapshot(tag+'-'+name,root,gitfiles(root,tag+'-'+name))
 root=orig/main
 extra=['aimc','product/src/reference','artifacts/mascot-review-1219','artifacts/20261219_ref_pic','blender/onigiri_v25']
 extra+=[f.relative_to(root).as_posix() for f in (root/'artifacts').iterdir() if f.name.startswith(('onigiri-','arm-repaint-')) and 'p26' not in f.name]
 files=['artifacts/20261220_new_image.jpeg']
 for n in extra:files.extend(walk(root/n,root))
 snapshot('legacy-art',root,files)
 for name in (studio,main):
  root=r27/name
  out=snapshot('R27-'+name,root,walk(root,root))
  dst=here/'candidate'/name
  for n,key in out.items():
   target=dst/n
   target.parent.mkdir(parents=True,exist_ok=True)
   assert not target.exists() or sha(target)==key
   if not target.exists():shutil.copy2(baseline/'objects'/key[:2]/key,target)
   if sha(target)!=key:raise IOError(n)
  for nm in (['node_modules'] if name==studio else ['product/node_modules','server/node_modules']):
   if not (dst/nm).exists():shutil.copytree(root/nm,dst/nm,ignore=shutil.ignore_patterns('.vite','.cache','.vite-temp'))
  print('installed',name,flush=True)
 (here/'READY').write_text('R27 pair verified, lottery data excluded\n')
