"""Read-only source audit. Never walk live records or dependency trees."""
import json,sys,hashlib,os,html
from pathlib import Path
from datetime import datetime,timezone
V=Path(__file__).resolve().parents[1]; ROOT=V.parents[1]
lab=Path('D:/onigiri-v25')
B=lab/'baseline'; O=ROOT/'artifacts/onigiri-v25-review'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(t):return json.loads((B/(t+'.json')).read_text('utf8'))
def snap(root,files):
 d={}
 for f in files:
  assert not f.startswith(('server/data/','server/cache/')) and not '..' in Path(f).parts
  p=root/f
  if p.is_file() and not p.is_symlink():d[f]=sha(p)
 return d
def src(r):
 for base,dirs,names in os.walk(r):
  dirs[:]=[d for d in dirs if d not in ['node_modules','.git','coverage','dist','.vite','__pycache__','.venv','.cache','artifacts','build','.pytest_cache','test-results','playwright-report'] and (Path(base)/d).relative_to(r).as_posix() not in ['server/data','server/cache'] and not (Path(base)/d).is_junction() and not (Path(base)/d).is_symlink()]
  for n in names:
   if not n.endswith(('.pyc','.tsbuildinfo','.log','.blend1')):yield (Path(base)/n).relative_to(r).as_posix()
def compare(d,e):return {f:('新增' if f not in d else '副本未带入' if f not in e else '修改') for f in sorted(set(d)|set(e)) if d.get(f)!=e.get(f)}
def unchanged(label,root):
 original=read(label);new=snap(root,original)
 diff=compare(original,new)
 return dict(files=len(original),changed=diff)
def main():
 info=dict(time=datetime.now(timezone.utc).isoformat(),source={},candidate={})
 for k in ['2024_annual_dinner_lottery','langcore-live2d-studio']:
  for l,r in [('orig',Path('D:/')),('v24',Path('D:/onigiri-1219/candidate'))]:
   key=l+'-'+k
   info['source'][key]=unchanged(key,r/k)
  root=lab/'candidate'/k
  old=read('v24-'+k);current=snap(root,set(old)|set(src(root)))
  info['candidate'][k]=dict(files=len(current),hashes=current,diff=compare(old,current))
 if '--art' in sys.argv:info['source']['art']=unchanged('art',ROOT)
 info['aimc']={p.name:sha(p) for p in [ROOT/'blender/aimc.blend',V/'backups/aimc.original.blend']}
 assert len(set(info['aimc'].values()))==1
 info['deliverables']={f:sha(V/f) for f in ['Onigiri_MC_v2.5_R27.blend','exports/onigiri-v25.glb','exports/motion-v25.json'] if (V/f).exists()}
 lines=['# 文件改动与原件复核','','所有工程改动位于 D:/onigiri-v25/candidate 下的独立副本。以下差异相对 v2.4 工作树，包含继承的未提交工作作为比较基线。缺失表示隔离复制时未带入。原主仓内新增 blender/onigiri_v25、artifacts/onigiri-v25-review 和 artifacts/onigiri-v25-reference。未向原 Studio 写入文件。未提交或发布。','','## 原有文件 SHA-256 复核','','按开始时登记的文件比对。排除了正式运行数据、服务缓存与依赖。历史美术清单另外包含原始蓝底、建模参考、脚本及历史验收产物。','']
 for key,result in info['source'].items():
  lines+=['* '+key+' 共 '+str(result['files'])+' 个，变化 '+str(len(result['changed']))+' 个。']
  for f,reason in result['changed'].items():lines+=['  * '+reason+'  '+f]
 lines+=['','原始 aimc.blend 与保护副本相同。','',list(info['aimc'].values())[0],'','## 交付摘要','']
 for n,h in info['deliverables'].items():lines+=['* '+n+'  '+h]
 for key,result in info['candidate'].items():
  lines+=['','## '+key,'']
  for f,reason in result['diff'].items():lines+=['* '+reason+'  '+f]
 (O/'changes.md').write_text('\n'.join(lines)+'\n','utf8')
 (O/'inventory.json').write_text(json.dumps(info,ensure_ascii=False,indent=1),'utf8')
 print('\n'.join(lines))
if __name__=='__main__':main()
