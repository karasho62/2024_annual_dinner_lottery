"""Generate seamless UV materials from first principles. Run only to rebuild maps.

Blender's bundled NumPy is sufficient. PNG export is deliberately independent of
the scene view transform. The RGB maps are sRGB, tangent normals are linear.
"""
from pathlib import Path
import struct
import zlib

import numpy as np

ROOT = Path(__file__).resolve().parents[1] / 'textures' / 'props'


def write(name, rgb):
    def chunk(tag, data):
        return struct.pack('!I', len(data)) + tag + data + struct.pack('!I', zlib.crc32(tag+data))
    data = np.uint8(np.clip(rgb, 0, 255)+.5)
    h, w, c = data.shape
    assert c == 3
    raw = b''.join(b'\0' + row.tobytes() for row in reversed(data))
    head = struct.pack('!2I5B', w, h, 8, 2, 0, 0, 0)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', head) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b'')
    (ROOT / (name + '.png')).write_bytes(png)


def grid(w=512, h=None):
    y, x = np.mgrid[:h or w, :w]
    return ((x+.5)/w).astype('f'), ((y+.5)/(h or w)).astype('f')


def bump(name, depth, strength):
    dx = np.roll(depth, 1, axis=1)-np.roll(depth, -1, axis=1)
    dy = np.roll(depth, 1, axis=0)-np.roll(depth, -1, axis=0)
    n = np.stack((dx*strength, dy*strength, np.ones_like(depth)), axis=2)
    write(name, 127.5+127.5*n/np.linalg.norm(n, axis=2, keepdims=True))


def noise(uv, freq, seed=25):
    x, y = uv
    rng = np.random.default_rng(seed)
    table = rng.uniform(-1, 1, (freq, freq)).astype('f')
    a, b = x*freq, y*freq
    i, j = np.int32(a), np.int32(b)
    u, v = a-i, b-j
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    return ((1-u)*((1-v)*table[j%freq, i%freq]+v*table[(j+1)%freq, i%freq]) +
            u*((1-v)*table[j%freq, (i+1)%freq]+v*table[(j+1)%freq, (i+1)%freq]))


def rgb_mul(v, rgb):
    return v[..., None] * np.array(rgb)


def wave():
    # Staggered nested circles on porcelain, one repeated full wave.
    u, v = grid(512, 512)
    edge = np.zeros_like(u)
    for k in (0, 1):
        row = np.floor(v*4)-k
        dx = ((u-.5*row) % 1)-.5
        y0 = row*.25
        d = np.sqrt(dx*dx + (v-y0)**2)
        sel = d < .516
        stripe = .5+.5*np.cos((d-.492)*2*np.pi/.112)
        alpha = np.clip((stripe-.46)*18, 0, 1)
        edge[sel] = alpha[sel]
    n = noise((u, v), 14) + .35*noise((u, v), 111)
    write('indigo', rgb_mul(1-edge, (237, 234, 217)) + rgb_mul(edge*(1+n*.16), (42, 85, 135)))
    bump('indigo_n', edge*.45+n*.18, .3)


def basket():
    # The two diagonal threads pass above and below one another at crossings.
    u, v = grid(256)
    p, q = (u+v)*2, (u-v)*2
    def thread(t, s):
        arc = np.sqrt(np.maximum(0, 1-((t-np.round(t))/.184)**2))
        return np.where(arc > 0, .44+.27*arc+.19*np.cos(np.pi*(np.round(t)+s)), .07)
    h = np.maximum(thread(p, q), thread(q, p+1))
    write('grille', rgb_mul(np.clip((h-.05)*1.56, .092, 1), (89, 87, 84)))
    bump('grille_n', h, 6.3)


def grain():
    uv = u, v = grid()
    a = noise(uv, 8) + noise(uv, 17)*.65
    b = noise(uv, 31)*.62 + noise(uv, 48)*.47
    c = noise(uv, 73)*.49 + noise(uv, 161)*.36
    ridges = (np.abs(a+b)+np.abs(b+c)*.42+np.abs(c)*.42)
    bump('foil_n', ridges, 1.65)
    write('nori', np.array([34, 40, 17])+rgb_mul(a*.38+b*.30+c*.25, [30, 32, 22]))
    bump('nori_n', .46*ridges + c*.5, 1.1)
    d = .58*noise(uv, 10) + .48*noise(uv, 31)+.1*noise(uv, 131)
    flecks = np.maximum(noise(uv, 92)-.79, 0)
    porcelain = .96+.045*d+.045*np.cos(8*np.pi*v+.65*d)-flecks*2.1
    write('kiln', rgb_mul(porcelain, [235, 224, 196]))
    bump('kiln_n', .82*d - 4*flecks, .85)
    wood = .905+.082*np.sin(60*np.pi*u+3*a)+.053*np.sin(88*np.pi*u+1.9*a)+.038*a
    write('cypress', rgb_mul(wood, [201, 132, 77]))
    t = np.sin(26*np.pi*(u-.25*v))*.76+np.sin(58*np.pi*u-14*np.pi*v)*.24
    bump('braid_n', t+c*.28, 1.45)


if __name__ == '__main__':
    ROOT.mkdir(parents=True, exist_ok=True)
    u, v = grid(128)
    glow = np.exp(-23*((u-.5)**2+(v-.52)**2))
    write('sunrise', rgb_mul(glow,(0,131,32)) + np.array([255,26,20]))
    basket()
    wave()
    grain()
