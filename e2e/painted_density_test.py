"""Measure the projection iframe with production CSS, without a live venue."""
import json
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / 'product/src/lottery'
SCENES = [(1280, 720), (1920, 1080), (3840, 2160), (2160, 3840)]


def test_portrait_density():
    cases = [dict(width=w, height=h, slot=slot, count=n) for w, h in SCENES
             for slot, n in [('standby', 1), ('corner-left', 10), ('corner-right', 1)]]
    scales = json.loads(subprocess.check_output([
        'node', '-e', "const {projectionLayout}=require('./revealLayout.cjs');"
        "console.log(JSON.stringify(JSON.parse(process.argv[1]).map(c=>projectionLayout(c).scale)))",
        json.dumps(cases)
    ], cwd=STAGE))
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', args=['--mute-audio'])
        try:
            page = browser.new_page()
            page.set_content('<aside class="avatar-stage-slot"><iframe class="avatar-iframe"></iframe></aside>')
            page.add_style_tag(path=STAGE / 'index.css')
            page.add_style_tag(content='*{transition:none!important}')
            for case, scale in zip(cases, scales):
                page.set_viewport_size({k: case[k] for k in ['width', 'height']})
                for mode in ['classic', 'painted', '3d']:
                    saved = page.evaluate("""([slot,scale,mode])=>{
                      const outer=document.querySelector('aside'),frame=outer.firstElementChild;
                      outer.dataset.slot=slot;
                      outer.dataset.appearance=mode;
                      outer.style.setProperty('--projection-scale',String(scale));
                      const rect=e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.width,r.height]};
                      return {box:rect(outer),view:rect(frame),
                        pixels:[frame.contentWindow.innerWidth,frame.contentWindow.innerHeight]};
                    }""", [case['slot'], scale, mode])
                    diff = [abs(a-b) for a, b in zip(saved['box'], saved['view'])]
                    assert max(diff) < .1, (case, mode, saved)
                    factor = max(1, scale) if mode == 'painted' else 1
                    for n, base in zip(saved['pixels'], [480, 640]):
                        assert abs(n - factor*base) < 1, (case, mode, saved)
        finally:
            browser.close()


if __name__ == '__main__':
    test_portrait_density()
    print('PASS portrait density and original position on all 36 layouts')
