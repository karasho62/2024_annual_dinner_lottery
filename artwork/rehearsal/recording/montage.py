"""Repeatable cue and prop time-series. Renderer time and encoded video time agree."""
from actions import *
from itertools import permutations
def seq(name):
 idle=[L[1],R[1]]
 def unpack(keys):
  return [k if isinstance(k,list) else outfit(k) for k in keys]
 rolls={
 'pairs':[idle,B[0],B[1],B[2],B[3],idle,[L[0],R[0]]],
 'return':[B[1],B[0],B[3],B[2],idle,[R[5],L[2]],idle],
 'guest':[idle,L[0],L[2],L[3],L[4],L[5],idle],
 'host':[idle,R[0],R[2],R[3],R[4],R[5],idle],
 'serve':[idle,P[6],P[14],R[5],R[0],P[8],idle],
 'feast':[idle,P[0],P[1],P[7],P[8],P[14],idle],
 'party':[idle,P[3],P[4],P[9],P[12],P[13],idle],
 'accessories':[[L[0],R[0]],P[2],P[5],P[10],P[11],[P[13],P[12],P[5],P[11],P[10]],idle],
 'mix':[idle,[L[4],R[0]],P[1],P[14],[P[13],P[12]],B[1],P[4],idle],
 'hurry':[L[0],R[0],P[3],B[1],P[14],P[0],P[8],B[0],P[5],P[4],B[3],B[2],P[11],P[14],P[13],B[1],idle,R[0]],
 'to-red':[idle,B[0],idle,B[2],B[0],B[1],idle],
 'shapes':[B[0],B[1],B[0],B[2],B[3],B[1],B[3],B[0]],
 }
 if name.startswith('switch'):
  return [(.8,idle),(1.8,outfit(P[int(name[6:])])),(1.4,idle)]
 return [((.69 if i==0 else .365 if name=='hurry' and i<len(rolls[name])-1 else 1.53),key) for i,key in enumerate(unpack(rolls[name]))]
def scenario(roll,fps=30):
 shots=[]
 for ix,(sec,ids) in enumerate(roll):
  for t in range(round(sec*fps)):
   i=len(shots);z=2*math.pi*i/fps
   p={'ParamBreath':.47+.27*math.sin(z/3.4),'ParamMouthOpenY':.88-.25*math.cos(z/1.77),'ParamMouthForm':.63,
      'ParamAngleX':8*math.sin(z/5.7),'ParamAngleY':3*math.cos(z/4.2),'ParamEyeBallX':.26*math.sin(z/4.4),
      'ParamEyeLOpen':seek(i/fps%3.1,[(0,1),(1.35,1),(1.46,.02),(1.54,.26),(1.61,1)]),
      'ParamBodyAngleZ':2*math.sin(z/3.84)}
   p['ParamEyeROpen']=p['ParamEyeLOpen']
   shots.append(dict(ids=ids,p=p,t=round(3600+1000*i/fps),layers={'headdress_top_hat':{'visible':P[5] not in ids,'opacity':1}}))
 return shots
def clips(tag,listings,w=856,h=920):
 out=evidence/tag;out.mkdir(parents=True,exist_ok=True)
 results={}
 with browser(w,h) as ctx:
  pg=lab(ctx)
  for k in listings:
   specs=scenario(seq(k))
   results[k]=film(pg,out,k,specs,color='#faf8f3' if k in ['feast','return','accessories','host'] else '#15263c')
   results[k]['roll']=seq(k)
  assert not pg.issues and pg.evaluate('mediaCalls')==0
 (out/'manifest.json').write_text(json.dumps(results,indent=1),'utf8')
if __name__=='__main__':clips(sys.argv[1],sys.argv[2:] or ['guest','host','pairs','return','serve','feast','party','accessories','mix','hurry'])
