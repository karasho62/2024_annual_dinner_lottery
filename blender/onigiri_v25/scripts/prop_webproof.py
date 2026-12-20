"""One offline browser page with the candidate's Three.js and real prop GLB.

No web server is started. All resource reads are fulfilled by Playwright from
the explicit allow-list. No device permissions, no running application touched.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import struct
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

WORK=Path('D:/onigiri-v25/prop-qa')
APP=WORK.parent/'candidate/langcore-live2d-studio'
THREE=APP/'node_modules/three'
OUT=Path(__file__).resolve().parents[1]/'reviews'/'props'
ORIGIN='http://127.0.0.1:15864'

HTML="""<!doctype html><html><head><meta charset="utf-8">
<link rel="icon" href="data:,"><script type="importmap">{
"imports":{"three":"/build/three.module.js","three/examples/jsm/":"/examples/jsm/"}
}</script></head><body style="margin:0"><script type="module">
import * as T from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';

const renderer=new T.WebGLRenderer({alpha:true,premultipliedAlpha:true,antialias:true,preserveDrawingBuffer:true});
const gl=renderer.getContext();
const info=gl.getExtension('WEBGL_debug_renderer_info');
const hardware=info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
renderer.shadowMap.enabled=true;
renderer.shadowMap.type=T.PCFSoftShadowMap;
renderer.outputColorSpace=T.SRGBColorSpace;
renderer.toneMapping=T.NeutralToneMapping;
renderer.toneMappingExposure=1.02;
document.body.append(renderer.domElement);
const scene=new T.Scene();
const map=new T.PMREMGenerator(renderer);
const env=new RoomEnvironment();
const room=map.fromScene(env,.04);
env.dispose();
map.dispose();
scene.environment=room.texture;
scene.environmentIntensity=.42;
const key=new T.DirectionalLight(0xfff4e8,1.95);
key.position.set(-2.7,5.8,3.4);
key.target.position.set(0,1,0);
key.castShadow=true;
Object.assign(key.shadow.camera,{near:.5,far:14,left:-2,right:2,bottom:-2,top:2});
key.shadow.camera.updateProjectionMatrix();
key.shadow.mapSize.set(1024,1024);
key.shadow.bias=-.0003;
key.shadow.normalBias=.007;
const rim=new T.DirectionalLight(0xffe7cb,1.45);
rim.position.set(2.3,2.5,-2);
const fill=new T.HemisphereLight(0xfffaff,0xdadff8,.66);
const asset=await new GLTFLoader().loadAsync('/props.glb');
const group=asset.scene;
scene.add(group,key,key.target,rim,fill);
group.traverse(o=>{
  if (!o.isMesh) return;
  o.frustumCulled=false;
  o.castShadow=true;
  o.receiveShadow=true;
});
const camera=new T.OrthographicCamera(-.5,.5,.5,-.5,.1,25);
window.draw=(args)=>{
  const {pick,columns,cell,yaw,pitch,dark}=args;
  const rows=Math.ceil(pick.length/columns);
  const width=columns*cell,height=rows*cell;
  renderer.setSize(width,height);
  renderer.setClearColor(dark?0x1c263a:0xe7eef9,1);
  renderer.setScissorTest(false);
  renderer.clear();
  renderer.setScissorTest(true);
  const result={hardware,three:T.REVISION,webgl:gl.getParameter(gl.VERSION),items:{}};
  for (let i=0;i<pick.length;i++){
    const id=pick[i];
    const obj=group.getObjectByName(id);
    if (!obj || obj.parent!==group) throw Error('Absent prop '+id);
    for (const c of group.children) c.visible=c===obj;
    const before=new T.Box3().setFromObject(obj,true);
    const center=before.getCenter(new T.Vector3());
    obj.rotation.set(pitch,-yaw,0,'XYZ');
    obj.position.copy(center.clone().applyQuaternion(obj.quaternion).negate());
    obj.position.y+=1;
    obj.updateWorldMatrix(true,true);
    const box=new T.Box3().setFromObject(obj,true);
    const dims=box.getSize(new T.Vector3());
    const p=box.getCenter(new T.Vector3());
    camera.position.set(p.x,p.y,8);
    camera.zoom=.84/Math.max(dims.x,dims.y);
    camera.updateProjectionMatrix();
    const x=i%columns*cell,y=(rows-1-Math.floor(i/columns))*cell;
    renderer.setViewport(x,y,cell,cell);
    renderer.setScissor(x,y,cell,cell);
    renderer.render(scene,camera);
    const materials=[];
    let triangles=0;
    obj.traverse(o=>{
      if (!o.isMesh) return;
      triangles+=(o.geometry.index?.count||o.geometry.getAttribute('position').count)/3;
      const m=o.material;
      if(!o.geometry.getAttribute('uv'))throw Error(id+' UV absent');
      materials.push({name:m.name,map:m.map?.name,normal:m.normalMap?.name,
        alpha:m.opacity,emission:m.emissive?.getHexString(),strength:m.emissiveIntensity});
    });
    result.items[id]={triangles,materials,min:before.min.toArray(),max:before.max.toArray(),
      calls:renderer.info.render.calls,glError:gl.getError(),flag:obj.userData.flag_text};
    obj.position.set(0,0,0);
    obj.quaternion.identity();
    obj.updateWorldMatrix(true,true);
  }
  return {result,png:renderer.domElement.toDataURL('image/png').split(',')[1]};
};
window.done=()=>{room.dispose();renderer.dispose();renderer.forceContextLoss();};
</script></body></html>"""


def run():
    ap=argparse.ArgumentParser()
    ap.add_argument('label')
    ap.add_argument('--source',default='stage2')
    cfg=ap.parse_args()
    assert all(s.replace('-','').isalnum() for s in (cfg.label,cfg.source))
    os.environ.update(TMP=str(WORK),TEMP=str(WORK))
    glb=WORK/(cfg.source+'.glb')
    raw=glb.read_bytes()
    length=struct.unpack_from('<I',raw,12)[0]
    payload=json.loads(raw[20:20+length])
    assert all('uri' not in img for img in payload['images'])
    expected=json.loads((OUT/(cfg.source+'.json')).read_text(encoding='utf8'))
    nodes=list(expected)
    assert len(nodes)==19
    paths={('/'+rel):THREE/rel for rel in (
        'build/three.module.js','build/three.core.js',
        'examples/jsm/loaders/GLTFLoader.js','examples/jsm/utils/BufferGeometryUtils.js',
        'examples/jsm/environments/RoomEnvironment.js')}
    requested=[]
    rejects=[]
    errors=[]
    def fulfill(route):
        url=route.request.url
        requested.append(url)
        target=urlsplit(url).path
        if url==ORIGIN+'/':
            return route.fulfill(body=HTML,content_type='text/html')
        if url==ORIGIN+'/props.glb':
            return route.fulfill(path=glb,content_type='model/gltf-binary')
        if target in paths and url==ORIGIN+target:
            return route.fulfill(path=paths[target],content_type='text/javascript')
        rejects.append(url)
        route.abort()
    def capture(page,tag,pick,columns,cell,yaw,pitch,dark):
        resp=page.evaluate('args=>window.draw(args)',dict(pick=pick,columns=columns,
                           cell=cell,yaw=yaw,pitch=pitch,dark=dark))
        (OUT/f'{cfg.label}-{tag}.png').write_bytes(base64.b64decode(resp['png']))
        data=resp['result']
        for key,item in data['items'].items():
            probe=expected[key]
            assert item['glError']==0 and item['triangles']==probe['triangles'],key
            assert len(item['materials'])==probe['materials']
            lo,hi=probe['bounds']
            for actual,wanted in [(item['min'],[lo[0],lo[2],-hi[1]]),
                                  (item['max'],[hi[0],hi[2],-lo[1]])]:
                assert max(abs(x-y) for x,y in zip(actual,wanted))<.00001,(key,actual,wanted)
        assert data['items']['mic']['flag']=='Good\nFood\nBrighter\nPeople'
        return data
    exe=Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
    with sync_playwright() as play:
        browser=play.chromium.launch(headless=True,executable_path=str(exe) if exe.is_file() else None,
                  args=['--disable-background-networking','--disable-component-update','--disable-sync',
                        '--no-first-run','--disable-breakpad','--use-fake-device-for-media-stream',
                        '--host-resolver-rules=MAP * ~NOTFOUND'])
        ctx=browser.new_context(viewport={'width':1740,'height':1512},
                                service_workers='block',permissions=[])
        ctx.add_init_script("""Object.defineProperty(navigator,'mediaDevices',{value:Object.freeze({
            enumerateDevices:async()=>[],getUserMedia:async()=>{throw Error('blocked')}})})""")
        ctx.route('**/*',fulfill)
        page=ctx.new_page()
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('console',lambda msg:errors.append(msg.text) if msg.type=='error' else None)
        try:
            page.goto(ORIGIN+'/')
            page.wait_for_function("typeof window.draw==='function'",timeout=20000)
            data=capture(page,'all',nodes,5,356,0,.15,False)
            subset=['mic','chopsticks','prop_matsuri_fan','prop_golden_onigiri',
                    'prop_hana_onigiri_snack','prop_feast_rice_chopsticks']
            capture(page,'close',subset,3,550,.22,.107,True)
            capture(page,'back',nodes,5,295,2.59,.28,True)
            page.evaluate('window.done()')
            data.update(browser=browser.version,sha256=hashlib.sha256(raw).hexdigest(),size=len(raw),
                        requested=requested,rejects=rejects,errors=errors)
            (OUT/f'{cfg.label}.json').write_text(json.dumps(data,indent=2),encoding='utf8')
            assert not rejects and not errors,(rejects,errors)
            print(data['webgl'],data['hardware'],len(data['items']))
        finally:
            ctx.close()
            browser.close()
            if errors or rejects:
                print(errors,rejects)


if __name__=='__main__':
    run()
