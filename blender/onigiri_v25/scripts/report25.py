"""Index genuine images and compute row extents without resampling or changing art."""
from pathlib import Path
import json,sys
from statistics import median
from PIL import Image
V=Path(__file__).resolve().parents[1]
A=V.parents[1]/'artifacts/onigiri-v25-review'
R=V/'renders'
def extent(path):
 with Image.open(path) as img:
  W,H=img.size
  a=img.load()
  # Estimate the local backdrop separately on every row. Ignore the
  # bottom shadow by selecting a stronger threshold near the ground.
  edge=max(2,W//50)
  samples=[]
  for y in range(0,1182,2):
   i=int(y*H/1182)
   row=[a[j,i][:3] for j in range(W)]
   bg=[median(ch) for ch in zip(*(row[:edge]+row[-edge:]))]
   d=43 if i/H>.91 else 8
   def outside(x):
    r,g,b=row[x];return abs(r-bg[0])>d or abs(g-bg[1])>d or abs(b-bg[2])>d
   left=next((x for x in range(W-3) if outside(x) and outside(x+2)),W)
   right=next((x for x in range(W-1,left,-1) if outside(x) and outside(x-2)),0)
   if right-left<5:continue
   samples.append([y,round(left*864/W),round(right*864/W)])
  return samples
def read(p):return p.read_text('utf8').strip()
def main():
 files=[V/'references/00-original.jpeg',R/'27-hero/arm_both_heart_hollow.png',R/'24-hero/arm_both_heart_hollow.png']+[R/(p+'.png') for p in ('22-show','20-dress','18-heart','15-front','11-heart')]
 if '--outlines' in sys.argv:
  d=[extent(f) for f in files]
  for f,points in zip(files,d):print(f.name,len(points),points[0],points[-1],min(p[1] for p in points),max(p[2] for p in points))
  (A/'outlines.json').write_text(json.dumps(d))
  return
 content=json.loads(read(A/'facts.json'))
 content['outline']=json.loads(read(A/'outlines.json'))
 for k,f in dict(readme='BLENDER',build='BUILD',history='VISUAL_REVIEW',rollback='ROLLBACK').items():content[k]=read(V/('docs/'+f+'.md'))
 content.update(tools=read(V/'docs/environment.txt'),changed=read(A/'changes.md'),qa=read(V/'reviews/asset_test/r27-final.md'))
 (A/'review-data.js').write_text('const data='+json.dumps(content,ensure_ascii=False,separators=(',',':'))+';','utf8')
if __name__=='__main__':main()
