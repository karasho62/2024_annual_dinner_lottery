"""High arm support substitution calls in actual WebGL rendering."""
from actions import *
if __name__=='__main__':
 specs=json.loads((root/'hatcase.json').read_text('utf8'))
 out=evidence/'shoulder-review'/sys.argv[1]
 out.mkdir(exist_ok=True,parents=True)
 with browser(1168,1256) as ctx:
  pg=lab(ctx)
  for name,shots in specs.items():
   data=film(pg,out,name,shots,60,color='#f5f2ed')
   assert not data['flips']
   frame=json.loads((out/name/'frames.json').read_text('utf8'))[82]
   print(sys.argv[1],name,frame['t'],frame['frame']['R']['ex'],frame['frame']['R']['pose'])
  assert not pg.issues and pg.evaluate('mediaCalls')==0