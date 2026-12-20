"""Re-open the standalone authoring and stage checks and sample reachable grip surfaces."""
import bpy
from pathlib import Path
import json
import math

QA=Path("D:/onigiri-v25/prop-qa")
OUT=Path(__file__).resolve().parents[1]/"reviews"/"props"


def probe(key,samples):
    obj=bpy.data.objects[key].children[0]
    result=[]
    for x,z,side in samples:
        hit,p,n,face=obj.ray_cast((x,.5*side,z),(0,-side,0),distance=1.)
        assert hit, (key,x,z)
        assert all(math.isfinite(c) for c in p)
        result.append({'contact_m':[round(c,6) for c in p],
                       'outward':[round(c,5) for c in n]})
    return result


def sample():
    fixed=[(0,.061,-1),(0,0,-1),(0,-.061,-1),(0,.020,1)]
    samples={k:fixed for k in ('mic','prop_party_popper','prop_glowstick_R',
                               'prop_glowstick_L','prop_matsuri_fan')}
    samples['bigHeart']=[(s*x,z,side) for s in (1,-1) for x,z,side in (
        (.115,.004,-1),(.095,-.055,-1),(.062,-.106,-1),(.158,.022,1))]
    samples['glowHeart']=[(.041,.001,-1),(-.041,.001,-1)]
    samples['chopsticks']=[(side*(.0215+z*.052),z,side)
                           for side in (1,-1) for z in (.061,0,-.061)]
    samples['prop_cheer_glowstick']=[(side*(.012+z*.238),z,side)
                                      for side in (1,-1) for z in (.061,0,-.061)]
    return {k:probe(k,pts) for k,pts in samples.items()}


def run():
    pair={}
    for label in ('props-stage','props-master'):
        bpy.ops.wm.open_mainfile(filepath=str(QA/(label+'.blend')),load_ui=False,use_scripts=False)
        assert len(bpy.data.objects)==38
        assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
        pair[label]=sample()
    delta=max(abs(a['contact_m'][1]-b['contact_m'][1])
              for k,items in pair['props-master'].items()
              for a,b in zip(items,pair['props-stage'][k]))
    pair['max_abs_ydiff_m']=round(delta,7)
    print('Max contact Y delta',delta)
    (OUT/'contacts.json').write_text(json.dumps(pair,indent=2),encoding='utf8')


if __name__=='__main__':
    run()
