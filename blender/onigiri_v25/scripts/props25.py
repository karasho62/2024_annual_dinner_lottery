"""Editable three-dimensional stage props for the rice-ball MC.

Importing this module never changes the scene. build() creates a single mesh
per accessory, with separate disconnected editable parts, explicit UVs and
principled materials. Long axes are +Z, audience-facing panels point to -Y.
No operators, selection changes, global unit changes or parent rigs required.
"""
from contextlib import contextmanager
from math import atan2, cos, exp, pi, sin, sqrt, tau
from pathlib import Path
from random import Random

import bpy
from mathutils import Matrix, Vector

MAPS = Path(__file__).resolve().parents[1] / "textures" / "props"

# color, metallic, roughness, emission, alpha, base map, normal map, strength
PALETTE = {
    "Graphite": ("39373a", .38, .32),
    "Black nickel": ("565356", .72, .26),
    "Wire": ("59575a", .78, .31),
    "Lattice": ("ffffff", .68, .37, 0, 1, "grille", "grille_n", 1.24),
    "Foam": ("0a090c", .0, .93),
    "Panel": ("373335", .11, .46),
    "Slogan": ("ffe8a5", .17, .28, .30),
    "Rim": ("a7a097", .86, .27),
    "Gold": ("f3c36f", .78, .245),
    "Gold edge": ("ffe3a1", .78, .21),
    "Antique": ("9f5820", .70, .32),
    "Wood": ("ffffff", 0, .39, 0, 1, "cypress"),
    "Bamboo": ("ffcc8a", .10, .38),
    "Walnut": ("663321", .08, .37),
    "Crimson": ("dd1428", .07, .237),
    "Washitsu": ("ce1b26", .07, .435),
    "Claret": ("8a1124", .08, .37),
    "Rose": ("ff889c", .05, .249, .18),
    "Glow": ("ffffff", .02, .22, .93, 1, "sunrise"),
    "Light red": ("ff2037", .05, .21, 1.22),
    "Light gold": ("ffb124", .06, .23, 1.19),
    "Flare": ("fff1ad", .33, .18, 1.20),
    "Blue": ("198fc0", .28, .22),
    "Sky": ("75daff", .22, .13, .15),
    "Shine": ("e5ffff", .19, .17, .36),
    "Violet": ("964dcb", .34, .25),
    "Ink": ("161316", .23, .237),
    "Tea glass": ("372520", .17, .137, 0, .81),
    "Coral cord": ("d22d28", .02, .64, 0, 1, None, "braid_n", .63),
    "Snow cord": ("fffaf1", .01, .59, 0, 1, None, "braid_n", .63),
    "Linen": ("fff8ef", .02, .67),
    "Rice": ("fff9e9", .02, .295),
    "Rice ivory": ("fff4dd", .03, .32),
    "Leaf": ("f9c95c", .832, .32, 0, 1, None, "foil_n", .52),
    "Seaweed": ("ffffff", .25, .416, 0, 1, "nori", "nori_n", .80),
    "Ivory": ("fff8e6", .03, .246),
    "Indigo": ("21487f", .10, .245),
    "Seigaiha": ("ffffff", .06, .23, 0, 1, "indigo", "indigo_n", .40),
    "Wabi": ("ffffff", 0, .34, 0, 1, "kiln", "kiln_n", .62),
    "Matcha": ("7a9530", .02, .21),
    "Matcha crema": ("c5ce74", 0, .38),
    "Mist": ("c7cedb", .0, .91, .21, .19),
}


def _material(key):
    tag = "Props25 / " + key
    if tag in bpy.data.materials:
        return bpy.data.materials[tag]
    spec = PALETTE[key]
    color, metal, rough, emit, alpha, base, normal, strength = (
        spec + (0, 0, 0, 0, 1, None, None, 1)[len(spec):])
    def linear(c):
        x = c/255
        return x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4
    rgb = tuple(linear(c) for c in bytes.fromhex(color)) + (1.,)
    mat = bpy.data.materials.new(tag)
    mat.use_nodes = True
    mat.diffuse_color = rgb[:3]+(alpha,)
    mat.roughness, mat.metallic = rough, metal
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    shader = nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = rgb
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = rough
    if emit:
        shader.inputs["Emission Color"].default_value = rgb
        shader.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        mat.surface_render_method = 'BLENDED'
        mat.use_backface_culling = True
        shader.inputs["Alpha"].default_value = alpha
    for name in (base, normal):
        if not name:
            continue
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(MAPS/(name + ".png")), check_existing=True)
        if name == normal:
            tex.image.colorspace_settings.name = 'Non-Color'
            detail = nodes.new("ShaderNodeNormalMap")
            detail.inputs["Strength"].default_value = strength
            tex.location, detail.location = (-930, -250), (-592, -250)
            link(tex.outputs["Color"], detail.inputs["Color"])
            link(detail.outputs["Normal"], shader.inputs["Normal"])
        else:
            tex.location = (-662, 100)
            link(tex.outputs["Color"], shader.inputs["Base Color"])
            if emit:
                link(tex.outputs["Color"], shader.inputs["Emission Color"])
        if not tex.image.packed_file:
            tex.image.pack()
    return mat


def _pose(p=(0, 0, 0), rx=0., ry=0., rz=0.):
    return (Matrix.Translation(p) @ Matrix.Rotation(rz,4,'Z') @
            Matrix.Rotation(ry,4,'Y') @ Matrix.Rotation(rx,4,'X'))


def _sp(x, power):
    return (1 if x >= 0 else -1)*abs(x)**power


def _bezier(p0, p1, p2, p3, n):
    a, b, c, d = map(Vector, (p0, p1, p2, p3))
    return [a*((1-s)**3) + b*(3*s*(1-s)**2) + c*(3*s*s*(1-s)) + d*s**3
            for s in (i/n for i in range(n+1))]


class _Sculpt:
    def __init__(self, name, lod):
        self.name, self.lod = name, lod
        self.vertices, self.faces, self.uv, self.indices, self.smooth = [], [], [], [], []
        self.materials = {}
        self.axis = Matrix.Identity(4)
        self.metadata = {}

    def n(self, master, runtime):
        return runtime if self.lod else master

    @contextmanager
    def at(self, p=(0, 0, 0), rx=0., ry=0., rz=0., matrix=None):
        old = self.axis
        self.axis = old @ (matrix if matrix is not None else _pose(p, rx, ry, rz))
        try:
            yield
        finally:
            self.axis = old

    def v(self, point):
        self.vertices.append(tuple(self.axis @ Vector(point)))
        return len(self.vertices)-1

    def face(self, m, verts, uv=None, smooth=True):
        self.faces.append(verts)
        self.indices.append(self.materials.setdefault(m, len(self.materials)))
        self.smooth.append(smooth)
        if uv is None:
            coords = [self.vertices[i] for i in verts]
            normal = (Vector(coords[1])-Vector(coords[0])).cross(Vector(coords[-1])-Vector(coords[0]))
            i = max(range(3), key=lambda j:abs(normal[j]))
            uv = [(c[(i+1)%3]*4,c[(i+2)%3]*4) for c in coords]
        self.uv.extend(uv)

    def skin(self, m, rings, caps=True, repeat=(1., 1.), loop=False, smooth=True):
        """Join closed section rings. An end may be one vertex for a pole."""
        n, nr = max(len(r) for r in rings), len(rings)
        rows = nr if loop else nr-1
        for j in range(rows):
            row, top = rings[j], rings[(j+1)%nr]
            mat = m[j] if isinstance(m,list) else m
            v0,v1 = repeat[1]*j/rows,repeat[1]*(j+1)/rows
            for i in range(n):
                u0,u1 = repeat[0]*i/n,repeat[0]*(i+1)/n
                k = (i+1)%n
                if len(row)==1:
                    self.face(mat,(row[0],top[k],top[i]),[((u0+u1)/2,v0),(u1,v1),(u0,v1)],smooth)
                elif len(top)==1:
                    self.face(mat,(row[i],row[k],top[0]),[(u0,v0),(u1,v0),((u0+u1)/2,v1)],smooth)
                else:
                    self.face(mat,(row[i],row[k],top[k],top[i]),
                              [(u0,v0),(u1,v0),(u1,v1),(u0,v1)],smooth)
        if caps and not loop:
            for ring, j in ((rings[0][::-1],0), (rings[-1],-1)):
                if len(ring)>1:
                    mat = m[j] if isinstance(m,list) else m
                    idx = len(self.vertices)
                    self.vertices.append(tuple(sum(self.vertices[i][k] for i in ring)/len(ring)
                                               for k in range(3)))
                    for i,v in enumerate(ring):
                        self.face(mat,(idx,ring[i-1],v),smooth=False)

    def turn(self, m, profile, n=None, power=1., repeat=(1.,1.), shape=None, loop=False):
        rings = []
        n = n or self.n(56,24)
        for j, section in enumerate(profile):
            z, r = section[:2]
            ry = section[2] if len(section)>2 else r
            if not r:
                rings.append([self.v((0,0,z))])
                continue
            row=[]
            for i in range(n):
                t = tau*i/n+pi/2
                x, y = r*_sp(cos(t),power), ry*_sp(sin(t),power)
                row.append(self.v(shape(x,y,z,t,j) if shape else (x,y,z)))
            rings.append(row)
        self.skin(m, rings, repeat=repeat, loop=loop)

    def dome(self, m, p, size, n=None, k=None, power=1., repeat=(1.,1.), shape=None):
        k = k or self.n(16,8)
        profile=[]
        for j in range(k+1):
            t = pi*(j/k-.5)
            f = _sp(cos(t),power) if j not in (0,k) else 0
            profile.append((_sp(sin(t),power)*size[2],f*size[0],f*size[1]))
        with self.at(p):
            self.turn(m, profile, n or self.n(28,14), power, repeat, shape)

    def hose(self, m, path, radius, n=None, loop=False, repeat=(1.,1.), up=None, flatten=1.):
        n = n or self.n(10,6)
        points = list(map(Vector,path))
        rings, a = [], Vector(up) if up else None
        for j,p in enumerate(points):
            prev = points[j-1] if j or loop else p
            after = points[(j+1)%len(points)] if j+1<len(points) or loop else p
            tangent = (after-prev).normalized()
            if a is None or abs(a.dot(tangent))>.9999:
                a = tangent.orthogonal().normalized()
            b = tangent.cross(a).normalized()
            a = b.cross(tangent).normalized()
            r = radius[j] if isinstance(radius,list) else radius
            rings.append([self.v(p+r*(a*cos(tau*i/n)+b*flatten*sin(tau*i/n))) for i in range(n)])
        self.skin(m, rings, loop=loop, repeat=repeat)

    def box(self, m, p, size, bevel):
        w,h,d= [a/2 for a in size]
        b = bevel
        kv = self.n(4,2)
        rings=[]
        with self.at(p):
            for s in (-1,1):
                for j in range(kv+1):
                    a = pi/2*(1-j/kv if s<0 else j/kv)
                    z,r = s*(d-b+b*sin(a)), max(b*cos(a),.00005)
                    pts=[]
                    for i in range(4):
                        x0 = (1 if i in (0,3) else -1)*(w-b)
                        y0 = (1 if i<2 else -1)*(h-b)
                        for k in range(kv+1):
                            t = pi/2*(i+k/kv)
                            pts.append(self.v((x0+r*cos(t),y0+r*sin(t),z)))
                    rings.append(pts)
        self.skin(m,rings)

    def finish(self):
        mesh = bpy.data.meshes.new(self.name+" / Surface")
        mesh.from_pydata(self.vertices, [], self.faces)
        for m in self.materials:
            mesh.materials.append(_material(m))
        mesh.polygons.foreach_set("material_index", self.indices)
        mesh.polygons.foreach_set("use_smooth", self.smooth)
        uv = mesh.uv_layers.new(name='UVMap')
        uv.uv.foreach_set("vector", [q for pair in self.uv for q in pair])
        mesh.update()
        root = bpy.data.objects.new(self.name, None)
        root.empty_display_type = "PLAIN_AXES"
        root.empty_display_size = .052
        obj = bpy.data.objects.new(self.name+" / Model", mesh)
        obj.parent = root
        for k,v in self.metadata.items():
            root[k]=v
        bpy.context.scene.collection.objects.link(root)
        bpy.context.scene.collection.objects.link(obj)
        return root


def _slogan(b):
    """Convert the four editable source lines to real, font-independent mesh."""
    text = "Good\nFood\nBrighter\nPeople"
    b.metadata["flag_text"] = text
    curve = bpy.data.curves.new("MC / typesetting", type="FONT")
    curve.body = text
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.resolution_u = b.n(6, 3)
    curve.size = .047
    curve.space_line = .96
    curve.offset = 0
    curve.space_character = 1.025
    curve.extrude = .00065
    tmp = bpy.data.objects.new("MC / type proof", curve)
    bpy.context.scene.collection.objects.link(tmp)
    try:
        deps = bpy.context.evaluated_depsgraph_get()
        glyphs = tmp.evaluated_get(deps)
        mesh = glyphs.to_mesh()
        vs = [v.co.copy() for v in mesh.vertices]
        x0,x1 = min(v.x for v in vs), max(v.x for v in vs)
        y0,y1 = min(v.y for v in vs), max(v.y for v in vs)
        scale = min(.176/(x1-x0), .174/(y1-y0))
        with b.at((0,-.09445,.217),rx=pi/2):
            # Blender emits separate vertices at text caps and sides. Weld only
            # identical glyph positions, retaining the flat panel shading.
            idx, unique = [], {}
            for v in vs:
                p=((v.x-(x0+x1)/2)*scale,(v.y-(y0+y1)/2)*scale,v.z)
                key=tuple(round(c,7) for c in p)
                if key not in unique:
                    unique[key]=b.v(p)
                idx.append(unique[key])
            for face in mesh.polygons:
                b.face("Slogan",[idx[i] for i in face.vertices],smooth=False)
        glyphs.to_mesh_clear()
    finally:
        bpy.data.objects.remove(tmp,do_unlink=True)
        bpy.data.curves.remove(curve)


def _mic(b):
    b.metadata.update(grip="mic", diameter=.086, head_z=.407)
    b.turn("Graphite",[(-.19,.035),(-.188,.040),(-.183,.041),(-.155,.0415),(-.150,.042),
                       (-.146,.042),(-.141,.043),(.108,.043),(.115,.048),(.119,.050)])
    b.turn("Black nickel",[(-.152,.0418),(-.151,.0426),(-.149,.0426),(-.148,.042)])
    b.turn("Foam",[(-.1907,.024),(-.189,.025)])
    b.turn("Rim",[(.106,.0431),(.107,.0445),(.110,.0445),(.111,.0436)])
    b.box("Graphite",(0,0,.217),(.244,.185,.204),.009)
    b.box("Panel",(0,-.092,.217),(.232,.004,.191),.0019)
    _slogan(b)
    b.turn("Black nickel",[(.317,.062),(.320,.066),(.327,.074),(.336,.078)])
    # Separate continuous wires in the hero model, UV relief in the stage LOD.
    with b.at((0,0,.407)):
        if b.lod:
            b.dome("Lattice",(0,0,0),(.103,)*3,48,28,repeat=(14,7))
        else:
            b.dome("Foam",(0,0,0),(.099,)*3,56,32)
            count, steps = 32, 132
            for sign in (-1,1):
                for i in range(count):
                    path, widths=[],[]
                    for j in range(steps+1):
                        u=-.93+2.46*j/steps
                        t=tau*i/count+sign*u
                        phi=u
                        d=.00163*sign*cos(count*u)*max(.15,cos(phi)**.45)
                        r=.1016+d
                        path.append((r*cos(phi)*cos(t),r*cos(phi)*sin(t),r*sin(phi)))
                        widths.append(.00165*max(.18,cos(phi)**.45))
                    b.hose("Wire",path,widths,6)
            b.dome("Wire",(0,0,.1016),(.006,.006,.0021),16,6)
        b.turn("Black nickel",[(-.0135,.1024),(-.012,.1057),(-.010,.1067),(.010,.1067),
                               (.012,.1057),(.0135,.1024)])
        b.turn("Rim",[(-.008,.1067),(-.007,.1071),(.007,.1071),(.008,.1067)])


def _heart(b, m, size):
    """Round sculpt with inset cleft and paired soft lobes, closed front/back."""
    n,k = b.n(100,60), b.n(24,16)
    # A periodic silhouette with a rounded tip, avoiding a folded polar cusp.
    profile = [
        ((0,.318),(.148,.532),(.418,.518),(.485,.291)),
        ((.485,.291),(.562,.044),(.349,-.221),(.045,-.476)),
        ((.045,-.476),(.012,-.504),(.006,-.505),(0,-.505)),
    ]
    path = []
    for seg,count in zip(profile,(n//4,n//5,n//20)):
        path.extend(_bezier(*seg,count)[:-1])
    path.append(Vector((0,-.505)))
    path.extend([Vector((-v.x,v.y)) for v in path[-2:0:-1]])
    # The top path runs clockwise. Start the loft at the front (-Y).
    left,right = min(v.x for v in path),max(v.x for v in path)
    bot,top = min(v.y for v in path),max(v.y for v in path)
    w,d,h = size
    rings=[]
    for j in range(k+1):
        t=pi*(j/k-.5)
        f=cos(t)**.75
        if j in (0,k):
            rings.append([b.v((0,.5*d*sin(t),0))])
        else:
            rings.append([b.v((w*f*v.x/(right-left),
                               d*.5*sin(t)*(1-.11*exp(-v.x**2/.017)*max(0.,v.y)*f),
                               h*f*(v.y-(bot+top)/2)/(top-bot))) for v in path])
    mark=len(b.uv)
    start=len(b.faces)
    b.skin(m,rings)
    if m=="Glow":
        b.uv[mark:]=[(.5+b.vertices[i][0]/w,.5+b.vertices[i][2]/h)
                     for face in b.faces[start:] for i in face]


def _big(b):
    b.metadata["grip"]="paired"
    _heart(b,"Crimson",(.425,.140,.380))


def _small(b):
    b.metadata["grip"]="light"
    _heart(b,"Glow",(.135,.058,.116))


def _spark(b,p,r):
    with b.at(p):
        b.turn("Flare",[(-1.28*r,0),(-.47*r,.17*r),(-.24*r,.28*r),(-.1*r,.56*r),
                        (0,r),(.1*r,.56*r),(.24*r,.28*r),(.47*r,.17*r),(1.28*r,0)],
               n=b.n(16,8),power=1.86)


def _drop(b):
    b.metadata["grip"]="head_float"
    profile = _bezier((-.101,0),(-.101,.037),(-.072,.062),(-.036,.062),b.n(14,8))
    profile += _bezier((-.036,.062),(.006,.062),(.046,.022),(.094,.005),b.n(16,8))[1:]
    profile += _bezier((.094,.005),(.100,.003),(.101,.003),(.101,0),4)[1:]
    b.turn("Sky",profile,n=b.n(44,24))
    with b.at((-.026,-.044,-.009),rx=-.3,ry=.27):
        b.dome("Shine",(0,0,0),(.007,.005,.028),12,6)
    b.dome("Shine",(-.033,-.048,-.047),(.006,)*3,10,6)


def _music(b):
    b.metadata["grip"]="head_float"
    for x,z,sz,a in ((-.070,.070,.135,.34),(.058,-.036,.139,-.30),(-.065,-.110,.092,.22)):
        with b.at((x,0,z),ry=a):
            _heart(b,"Rose",(sz,.38*sz,.88*sz))
    for x,z,s in ((.034,.056,1),(-.154,-.067,.87)):
        with b.at((x,0,z),ry=.14):
            for i in range(2 if s==1 else 1):
                with b.at((i*.058,0,0)):
                    b.turn("Gold",[(0,.0055),(.066*s,.0055)],12)
                    with b.at((-.010,0,0),ry=-.46):
                        b.dome("Gold",(0,0,0),(.020,.011,.013),14,8)
            if s==1:
                b.box("Gold",(.029,0,.063),(.069,.012,.021),.004)
            else:
                b.hose("Gold",_bezier((0,0,.057),(.026,0,.05),(.036,0,.039),(.033,0,.015),8),
                       [.009-i*.00076 for i in range(9)])
    for x,z,s in ((-.012,.15,.011),(.14,.037,.020),(-.006,-.126,.012),(-.067,-.03,.009)):
        _spark(b,(x,0,z),s)


def _trophy(b):
    b.metadata["grip"]="support"
    b.turn("Walnut",[(0,.079),(.003,.085),(.011,.085),(.015,.079),(.017,.074),
                     (.036,.071),(.039,.075),(.046,.075),(.049,.065)])
    b.turn("Antique",[(.014,.080),(.017,.080),(.019,.074)])
    b.turn("Gold",[(.046,.065),(.051,.067),(.056,.064),(.057,.055),
                   (.061,.055),(.066,.045),(.069,.039),(.077,.032),(.086,.026),
                   (.095,.023),(.109,.022),(.115,.024),(.117,.033),(.121,.036),
                   (.128,.036),(.131,.033),(.132,.027),(.139,.027)])
    profile = _bezier((.133,.020),(.147,.056),(.154,.090),(.211,.095),b.n(14,7))
    profile += _bezier((.211,.095),(.241,.098),(.288,.098),(.315,.101),b.n(10,5))[1:]
    # Rolled lip returning into a real hollow bowl.
    profile += [(.324,.105),(.330,.105),(.333,.102),(.334,.097),(.332,.093),
                (.328,.092),(.311,.092),(.275,.090),(.216,.086)]
    profile += _bezier((.216,.086),(.182,.082),(.161,.050),(.153,0),b.n(12,6))[1:]
    b.turn("Gold",profile,n=b.n(64,32))
    b.turn("Gold edge",[(.292,.098),(.293,.1012),(.297,.1012),(.298,.098)],loop=True)
    for sign in (-1,1):
        # Return scrolls carved separately from the cup. The two feet enter its wall.
        with b.at(rz=pi if sign<0 else 0):
            path = _bezier((.095,0,.280),(.111,0,.322),(.171,0,.315),(.158,0,.248),b.n(16,8))
            path += _bezier((.158,0,.248),(.144,0,.189),(.070,0,.178),(.065,0,.159),b.n(18,9))[1:]
            path += _bezier((.065,0,.159),(.061,0,.144),(.085,0,.141),(.078,0,.155),b.n(10,5))[1:]
            weights=[.0085+.0035*sin(pi*(i/(len(path)-1))+.63) for i in range(len(path))]
            b.hose("Gold",path,weights,b.n(16,8))
            b.dome("Gold edge",path[-1],(.008,)*3,12,8)
            path=_bezier((.097,0,.272),(.102,0,.297),(.136,0,.281),(.117,0,.267),b.n(14,7))
            b.hose("Gold",path,.0058)
            b.dome("Gold edge",path[-1],(.009,)*3,12,6)


def _stick(b, m, sign, small=False):
    s=.023 if small else .042
    b.turn("Graphite",[(-.121,s*.85),(-.119,s),(-.108,s*1.025),
                       (-.103,s),(.092,s),(.105,s*1.13)])
    b.turn("Black nickel",[(-.105,s),(-.103,s*1.028),(-.100,s*1.028),(-.099,s)])
    b.turn("Gold",[(.093,s),(.096,s*1.114),(.124,s*1.114),(.129,s*1.052)])
    b.turn("Gold edge",[(.105,s*1.114),(.106,s*1.14),(.111,s*1.14),(.112,s*1.114)])
    b.turn(m,[(.127,s*.942),(.131,s),(.341,s),(.349,s*.982),(.354,s*.88),(.357,s*.665),
              (.358,0)],n=b.n(36,20))
    # Lanyards return behind the palm. Flatten the strap across the strap width.
    if not small:
        with b.at((0,-s,.060),rx=pi/2):
            b.turn("Black nickel",[(0,.015),(.002,.016),(.004,.013)],20)
            b.turn("Graphite",[(.004,.010),(.005,.010)],16)
    path=_bezier((0,s*.8,-.109),(.067*sign,.064,-.10),(.080*sign,.122,.021),
                 (.026*sign,.125,.018),b.n(22,11))
    path+=_bezier(path[-1],(-.022*sign,.131,.014),(.039*sign,.086,-.106),
                  (0,s*.8,-.116),b.n(22,11))[1:]
    b.hose("Graphite",path,.006,6,flatten=.47)


def _gold_stick(b):
    b.metadata.update(grip="thick", diameter=.084)
    _stick(b,"Light gold",1)


def _red_stick(b):
    b.metadata.update(grip="thick", diameter=.084)
    _stick(b,"Light red",-1)


def _double_stick(b):
    b.metadata.update(grip="thick", diameter=.096)
    # Each side has its own grip centre, front/back stagger gives clearance.
    for sign, m in ((1,"Light gold"),(-1,"Light red")):
        with b.at((sign*.012,sign*.023,0),ry=sign*.234):
            _stick(b,m,sign,True)


def _popper(b):
    b.metadata.update(grip="thick", diameter=.087)
    b.turn("Claret",[(-.139,.024),(-.131,.032),(-.115,.040),(-.106,.043),
                     (.086,.043),(.102,.05)])
    b.turn("Gold",[(-.111,.043),(-.105,.044),(-.098,.044),(-.097,.043)])
    b.turn("Crimson",[(.078,.044),(.09,.048),(.286,.123),(.292,.124),
                      (.296,.121),(.294,.116),(.286,.114),(.11,.045),(.100,0.)])
    b.turn("Gold edge",[(.283,.120),(.286,.124),(.291,.125),(.293,.122),(.292,.119)],loop=True)
    for j in range(2):
        z=.114+j*.076
        b.turn("Gold",[(v,.049+.383*(v-.09)+delta)
                       for v,delta in ((z,-.003),(z,0),(z+.038,0),(z+.038,-.003))],loop=True)
    b.hose("Bamboo",_bezier((0,0,-.133),(.005,0,-.168),(-.050,0,-.153),
                             (-.061,0,-.180),b.n(16,8)),.0034)
    colors=["Gold","Blue","Rose","Crimson","Gold edge","Violet"]
    for i,(q,height,reach) in enumerate(((-1,.125,.202),(1,.122,.207),(-1,.213,.125),
                                         (1,.222,.103),(-1,.24,.028),(1,.173,.178))):
        path, rings=[],[]
        n=b.n(37,20)
        for j in range(n+1):
            u=j/n
            phase=tau*(1.42*u+i/6)
            x=q*(reach*u**1.32+.025*sin(phase))
            y=.039*cos(phase)+.032*(i%3-1)
            z=.235+height*(1-(1-u)**1.55)+.043*u**2
            path.append(Vector((x,y,z)))
        for j,mid in enumerate(path):
            u=j/n
            along=(path[min(n,j+1)]-path[max(j-1,0)]).normalized()
            a=Vector((1,0,0))
            a=(a-along*along.dot(a)).normalized()
            perp=along.cross(a)
            t=2*pi*(u*1.12+i/5)
            r=(a*cos(t)+perp*sin(t))*.010
            h=(-a*sin(t)+perp*cos(t))*.0012
            rings.append([b.v(mid+r+h),b.v(mid-r+h),b.v(mid-r-h),b.v(mid+r-h)])
        b.skin(colors[i],rings, smooth=False)
    rng=Random(318)
    for i in range(14):
        with b.at((rng.uniform(-.196,.196),rng.uniform(-.137,.130),rng.uniform(.357,.58)),
                  rx=rng.uniform(-.8,.82),ry=rng.uniform(-1.4,1.4),rz=rng.uniform(-.4,.8)):
            b.box(colors[i%5],(0,0,0),(.017,.003,.031),.0012)
    _spark(b,(-.058,-.083,.524),.017)
    _spark(b,(.118,-.079,.338),.020)


def _shades(b):
    b.metadata["grip"]="head"
    # Browline frame, satin gilded lower rims, domed smoke lenses and hinges.
    for sign in (-1,1):
        with b.at((sign*.202,.032,.009),rz=sign*.228):
            n=b.n(74,42)
            perimeter=[]
            for j in range(n):
                t=tau*j/n
                f=1+.15*sin(t)
                x=.149*_sp(cos(t),.899)*f
                z=.111*_sp(sin(t),.91)+.018*x*sign
                perimeter.append(Vector((x,.011*(x/.17)**2,z)))
            rings=[]
            # Lens front bulges toward the audience.
            for scale,y in ((0,-.030),(.32,-.028),(.63,-.023),(.85,-.014),
                            (.965,-.007),(1,-.003),(.985,.003),(.70,-.009),(0,-.021)):
                if not scale:
                    rings.append([b.v((0,y,0))])
                else:
                    rings.append([b.v((v.x*scale,v.y*scale+y,v.z*scale)) for v in perimeter])
            b.skin("Tea glass",list(reversed(rings)))
            b.hose("Gold",perimeter,.0115,n=b.n(12,8),loop=True,up=(0,1,0),flatten=.97)
            # Heavy acetate bridge-to-hinge sweep narrows into the lower metal rim.
            path,weights=[],[]
            for j in range(n//2+7):
                f=(j-3)/(n//2)
                path.append(perimeter[(j-3)%n] + Vector((0,-.003,.004)))
                weights.append(.013+.009*max(0,sin(pi*f))**.36)
            b.hose("Ink",path,weights,n=b.n(16,10),up=(0,1,0),flatten=1.09)
            b.box("Ink",(sign*.151,.001,.051),(.072,.045,.066),.016)
            b.dome("Gold edge",(sign*.163,-.022,.061),(.014,.006,.007),16,8)
            b.dome("Gold",(sign*.166,.026,.045),(.015,.016,.029),12,8)
        path = _bezier((sign*.355,.094,.061),(sign*.486,.154,.070),
                       (sign*.516,.337,.054),(sign*.511,.475,.044),b.n(24,12))
        path += _bezier(path[-1], (sign*.511,.557,.038),(sign*.490,.658,-.067),
                        (sign*.458,.684,-.080),b.n(12,6))[1:]
        b.hose("Ink",path,[.011+.005*abs(j/len(path)-.45)*2 for j in range(len(path))],
               n=b.n(16,8),up=(0,0,1),flatten=.76)
        b.dome("Ink",path[-1],(.014,.015,.016),12,6)
    for z,r in ((.010,.007),(.044,.016)):
        path=_bezier((-.058,.010,z),(-.034,-.004,z+.018),(.034,-.004,z+.018),
                     (.058,.010,z),b.n(20,10))
        b.hose("Gold",path,r,b.n(14,8),up=(0,1,0),flatten=.80)


def _band(b):
    b.metadata["grip"]="head"
    # Elliptical horizontal ring tangent to the head at z = 1.79.
    # The rope tracks the slope of the cranium rather than a vertical cylinder.
    turns=11
    n=turns*b.n(28,14)
    for s,mat in ((1,"Coral cord"),(-1,"Snow cord")):
        path=[]
        for i in range(n):
            t=tau*i/n
            c,si=cos(t),sin(t)
            r=s*.026*sin(t*turns+.42)
            z=s*.026*cos(t*turns+.42)
            path.append(((.371+r-.71*z-.007*c)*_sp(c,.81),
                         (.312+r-.52*z-.004*c-.003*si)*_sp(si,.81),z+.009*c))
        b.hose(mat,path,.031,b.n(16,10),loop=True,repeat=(1.,22.),
               up=(0,0,1))
    # Curled front badge, with a domed vermilion enamel sun.
    def bend(x,y,z,t,j):
        return x,y-.347+.48*x*x+.36*z,z
    b.turn("Linen",[(-.068,.090,.026),(-.066,.107,.032),(-.056,.112,.036),
                    (.055,.111,.036),(.066,.107,.032),(.068,.091,.026)],
           n=b.n(52,32),power=.24,shape=bend)
    with b.at((0,-.384,0),rx=-.345):
        b.dome("Washitsu",(0,0,0),(.047,.007,.047),b.n(44,24),b.n(18,10))
    # Offset ties around the back, visible from the side and in the turnaround.
    with b.at((.215,.245,.007),rz=-.67):
        b.dome("Linen",(0,.047,0),(.066,.054,.068),20,12,power=.64)
        for side,m in ((-1,"Snow cord"),(1,"Coral cord")):
            with b.at((side*.027,.056,0),rx=-.65,ry=side*.86):
                def curl(x,y,z,t,j):
                    return x+.014*sin(z*28),y+.006*sin(50*x)+.007*cos(z*40),z
                b.turn(m,[(.011,.024,.014),(.036,.033,.012),(.081,.039,.012),
                          (.138,.055,.013),(.156,.053,.009)],n=b.n(24,12),
                       power=.42,shape=curl)


def _matsuri(b):
    """Hand-lettered 祭, drawn as varying-width gilt brush strokes."""
    def brush(points, widths):
        path=[(x*.001,-.0085,.322+z*.001) for x,z in points]
        b.hose("Gold",path,[w*.001 for w in widths],b.n(14,9),up=(0,-1,0),flatten=1.25)
    brush([(-33,87),(-38,77),(-55,58),(-78,46)],[5,8,5,1])
    brush([(-40,68),(-26,69),(-12,71),(-6,70),(-16,47),(-40,21),(-67,6),(-91,-1)],
          [4,5,7,6,7,6,4,1])
    brush([(-51,57),(-40,53),(-35,49)],[1,5,3])
    brush([(-65,44),(-55,39),(-46,32)],[1,5,3])
    brush([(14,69),(37,70),(56,72),(62,70),(55,60),(37,46)],[3,5,6,6,5,1])
    brush([(2,83),(8,63),(28,37),(56,18),(82,11),(86,9)],[2,6,6,7,8,2])
    brush([(-29,20),(-8,20),(16,21),(29,23)],[4,5,5,4])
    brush([(-68,-4),(-43,-6),(-13,-5),(27,-4),(52,-3),(64,-6)],
          [2,5,6,6,7,3])
    brush([(2,-6),(3,-32),(2,-64),(-3,-77),(-12,-75),(-31,-66)],[7,7,7,6,4,1])
    brush([(-29,-22),(-38,-35),(-51,-48),(-74,-58)],[4,8,6,1])
    brush([(25,-24),(41,-31),(59,-45),(64,-58)],[1,6,8,3])


def _fan(b):
    b.metadata.update(grip="thin",diameter=.057)
    b.turn("Wood",[(-.118,.018),(-.114,.024),(-.104,.027),(-.096,.0285),
                   (.081,.0285),(.103,.022),(.128,.022),(.143,.026),(.152,.021)],
           n=b.n(34,20),power=.88)
    b.turn("Gold",[(.092,.026),(.094,.026),(.102,.025),(.104,.023)])
    n=b.n(96,64)
    steps=b.n(5,3)
    def fan(a,u):
        sn,cs=sin(a),cos(a)
        w,h,off=.184,.175,.136
        A=(sn/w)**2+(cs/h)**2
        B=-off*cs/h**2
        C=(off/h)**2-1
        end=(-B+sqrt(B*B-A*C))/A
        r=(.077+.023*a*a)*(1-u)+end*u
        x,z=r*sn,.127+r*cs
        y=.004*(x/.184)**2+.0018*cos(a*16*pi/1.105)-.002
        return Vector((x,y,z))
    # Build the pleated paper shell from radial strips. A bevel is wrapped on both rims.
    for side in (-1,1):
        grid=[]
        for i in range(n+1):
            a=1.105*(2*i/n-1)
            grid.append([b.v(fan(a,j/steps)+Vector((0,side*.004,0))) for j in range(steps+1)])
        for i in range(n):
            for j in range(steps):
                quad=(grid[i][j],grid[i+1][j],grid[i+1][j+1],grid[i][j+1])
                b.face("Washitsu",quad if side<0 else quad[::-1])
        if side<0:
            front=grid
    # Close all four boundary strips, face normals point outward.
    for i in range(n):
        b.face("Gold",(front[i+1][0],front[i][0],grid[i][0],grid[i+1][0]))
        b.face("Gold",(front[i][-1],front[i+1][-1],grid[i+1][-1],grid[i][-1]))
    for j in range(steps):
        b.face("Gold",(front[0][j],front[0][j+1],grid[0][j+1],grid[0][j]))
        b.face("Gold",(front[n][j+1],front[n][j],grid[n][j],grid[n][j+1]))
    for u in (0.,1.):
        b.hose("Gold",[fan(1.105*(2*i/n-1),u) for i in range(n+1)],.0046)
    b.hose("Bamboo",_bezier(fan(-1.105,0),( -.096,0,.074),(.096,0,.074),
                             fan(1.105,0),b.n(28,14)),.0045)
    for i in range(17):
        a=1.105*(2*i/16-1)
        p=fan(a,0)
        q=fan(a,1)
        path=[(0,0,.120),p,(p+q)*.5+Vector((0,.008,0)),q+Vector((0,.005,0))]
        b.hose("Bamboo",path,[.004,.0031,.0025,.002],b.n(8,5))
    # Rolled gold wave ornaments kept clear of the key glyph.
    for s in (-1,1):
        for i in range(3):
            p=_bezier((s*.146,-.009,.321+i*.012),(s*.130,-.011,.340+i*.012),
                      (s*.118,-.014,.300+i*.012),(s*.101,-.014,.316+i*.012),b.n(16,9))
            b.hose("Gold edge",[(v.x,-.0063,v.z) for v in p],.0023)
            for a,x in ((.379,.09),(.27,.100)):
                b.dome("Gold edge",(s*(x+i*.009),-.006,a+.007*sin(i*2)),(.0034,)*3,8,5)
        for j in range(2):
            u=.109-j*.017
            path=_bezier((s*u,-.009,.266),(s*(u+.025),-.007,.261),
                         (s*.109,-.01,.244),(s*.062,-.018,.228-j*.004),b.n(17,9))
            b.hose("Gold",[(v.x,-.006,v.z) for v in path],.0022)
    _matsuri(b)


def _grain(b, center, normal, size, angle, m="Rice"):
    """A curved grain with a swollen end and shallow longitudinal depression."""
    normal=Vector(normal).normalized()
    ref=Vector((0,0,1)) if abs(normal.z)<.90 else Vector((1,0,0))
    along=normal.cross(ref).normalized()
    along=along*cos(angle)+normal.cross(along)*sin(angle)
    other=normal.cross(along)
    frame=Matrix((along,other,normal)).transposed().to_4x4()
    frame.translation=Vector(center)
    l,w,h=size
    with b.at(matrix=frame):
        def shape(x,y,z,t,j):
            v=x/l
            return (x, y*(1-.12*v) + .16*w*(v*v-.2),
                    z*(1+.085*v) + h*(.075*v*v-.135*exp(-13*(y/w)**2)))
        detail=b.name in ("prop_hana_onigiri_snack","chopsticks","snack","chop")
        b.dome(m,(0,0,0),(l,w,h),b.n(12,8 if detail else 7),
               b.n(7,6 if detail else 4),.89,shape=shape)


def _wood_rod(b,scale=1):
    profile=[(-.168,.013),(-.166,.018),(-.161,.018),(-.150,.018),
             (.028,.0158),(.235,.011),(.341,.008),(.352,.0079),(.355,.0062)]
    b.turn("Wood",[(z*scale,r*scale) for z,r in profile],
           n=b.n(24,12),power=.68)
    for z in (-.151,-.134):
        r=.0186
        b.turn("Gold edge",[(z*scale,r*scale),((z+.006)*scale,r*scale)],
               n=b.n(24,12),power=.68)


def _chop(b):
    b.metadata.update(grip="chopsticks",spacing=.043)
    for side in (-1,1):
        with b.at((.0215*side,.013*side,0),rx=side*.046,ry=side*.052):
            _wood_rod(b)
    center=Vector((0,0,.322))
    b.dome("Rice",center,(.031,.032,.037),18,10,power=.86)
    rng=Random(819)
    count=b.n(92,54)
    for i in range(count):
        t=i*2.399963
        z=1-2*(i+.5)/count
        r=sqrt(1-z*z)
        x,y=cos(t)*r,sin(t)*r
        pos=center+Vector((.034*x,.037*y,.040*z))
        _grain(b,pos,(x,y,z),(.013,.0079,.0075),rng.random()*pi)


def _mist(b,height,span):
    for i in range(3):
        path, size=[],[]
        n=b.n(30,22)
        for j in range(n+1):
            u=j/n
            f=sin(pi*u)
            path.append(((i-1)*span*.28+.16*span*sin(7.75*u+i*1.32)*f,
                         .12*span*cos(i+u*tau),height+u*span*(.98 if i==1 else .74)))
            size.append(.001+.070*span*max(f,0.)**.75)
        b.hose("Mist",path,size,b.n(9,6),flatten=.78)


def _bowl(b, pair=False):
    b.metadata["grip"]="support"
    # Undercut foot and flared porcelain return at the lip.
    b.turn("Ivory",[(0,.063),(.003,.071),(.010,.072),(.021,.069),
                    (.026,.061),(.029,.060),(.032,.073)])
    b.turn("Indigo",[(.007,.072),(.009,.0728),(.015,.0728),(.017,.070)])
    sections=_bezier((.027,.057),(.043,.119),(.088,.157),(.157,.161),b.n(20,12))
    b.turn("Seigaiha",sections,n=b.n(86,48),repeat=(9,1.2))
    b.turn("Ivory",[(.151,.1607),(.153,.162),(.160,.162),
                    (.165,.1615),(.171,.161),(.174,.159),(.175,.155),
                    (.173,.151),(.162,.151),(.149,.149),(.137,.146)],
           n=b.n(76,48),loop=True)
    for z,d in ((.148,.004),(.162,.006)):
        b.turn("Indigo",[(z,.160),(z,.1624),(z+d,.1624),(z+d,.160)],
               n=b.n(76,48),loop=True)
    b.turn("Rice",[(.143,.150),(.164,.151),(.166,.144),(.189,.124),(.208,.091),
                   (.221,.058),(.225,.032),(.227,0)],n=b.n(52,28))
    count=b.n(245,139)
    rng=Random(282)
    for i in range(count):
        t=i*2.399963+rng.uniform(-.043,.043)
        r=.142*sqrt((i+.4)/count)
        x,y=cos(t)*r,sin(t)*r
        f=r/.148
        z=.228-.067*f*f+rng.uniform(-.002,.002)
        s=rng.uniform(.85,1.16)*b.n(1.,1.22)
        _grain(b,(x,y,z),(x*6.6,y*6.6,1),
               (.015*s,.0085*s,.008*s),t+.75+rng.uniform(-1.4,1.4),
               "Rice" if i%5 else "Rice ivory")
    if pair:
        for i in range(2):
            with b.at((-.034,-.096+i*.025,.205+i*.011),ry=pi/2-.125,rz=.25):
                _wood_rod(b,.767)
    _mist(b,.224,.151)


def _feast(b):
    _bowl(b,True)


def _tea(b):
    b.metadata["grip"]="support"
    def glaze(x,y,z,t,j):
        d=.008*sin(5*t+z*27)+.004*sin(9*t-z*39)
        f=min(1.,z*36)
        return x*(1+d*f),y*(1+d*f),z+f*(.0023*sin(t*3+.9)+.001*sin(t*5+z*20))
    profile=[(0,.055),(.004,.061),(.009,.064),(.017,.064),(.022,.074),
             (.032,.085),(.058,.097),(.065,.103),(.081,.103),(.101,.108),
             (.117,.107),(.125,.103),(.142,.110),(.160,.111),(.168,.107),
             (.189,.109),(.202,.108),(.210,.111),(.219,.111),(.226,.109),
             (.229,.105),(.230,.101),(.229,.097),(.224,.094),(.205,.093),
             (.186,.093),(.172,.092),(.145,.091),(.104,.088),(.059,.075),(.037,0)]
    b.turn("Wabi",profile,n=b.n(70,36),shape=glaze)
    b.turn("Matcha",[(.164,.091),(.216,.094),(.219,.094),(.216,.085),
                     (.215,.064),(.215,0)],n=b.n(54,32))
    # A narrow matcha foam crescent and scattered bubbles at the meniscus.
    rng=Random(907)
    count=b.n(95,35)
    for i in range(count):
        t=rng.uniform(0,tau)
        r=.088-rng.uniform(0,.018)*(1+sin(t))
        size=rng.uniform(.0013,.0043)
        b.dome("Matcha crema",(r*cos(t),r*sin(t),.216), (size,size,size*.53),
               b.n(9,6),b.n(5,3))
    _mist(b,.216,.142)
    _spark(b,(.112,0,.299),.018)


_RICE_FORM = [(0.,.101,.070),(.007,.124,.088),(.018,.136,.098),
              (.036,.146,.103),(.059,.148,.104),(.080,.145,.104),
              (.112,.136,.100),(.149,.120,.096),(.192,.098,.089),
              (.222,.080,.079),(.246,.060,.066),(.259,.044,.052),
              (.270,.022,.030),(.273,0.,0.)]


def _radius(z):
    for (a,x,y),(d,w,h) in zip(_RICE_FORM,_RICE_FORM[1:]):
        if z<=d:
            u=max(0,(z-a)/(d-a))
            return x+(w-x)*u,y+(h-y)*u
    return 0,0


def _mound(z,t,pad=0):
    x,y=_radius(z)
    return Vector(((x+pad)*_sp(cos(t),.79),(y+pad)*_sp(sin(t),.79),z))


def _wrap(b, golden):
    """Single U-fold strip around the foot, with separate front and back lips."""
    # Mirror the strip around the Y axis at the rear, preserving the foot contact.
    rows=[]
    half=.062
    height=.141
    for sign in (-1,1):
        zs=(height,.132,.108,.089,.058,.036,.018,.007,.004)
        frag=[]
        for z in zs:
            rx,ry=_radius(z)
            def strip(j,z=z,rx=rx,ry=ry,side=sign):
                x=half*(2*j-1)
                y=ry*(1-(abs(x)/rx)**(2/.79))**(.79/2)
                cover=(.023 if not golden else .005)
                return Vector((x,side*(y+cover),z if z>=.007 else .002))
            frag.append(strip)
        rows.extend(frag if sign<0 else frag[::-1])
    n=b.n(16,8)
    outer=[]
    for j,func in enumerate(rows):
        row=[]
        for i in range(n+1):
            p=func(i/n)
            if j in (8,9):
                p.z=0
            row.append(p)
        outer.append(row)
    _sheet(b,"Seaweed",outer[::-1],.006)


def _sheet(b,mat,outer,thickness,loop=False):
    """An unwrapped closed skin, with its four cut edges and independent UVs."""
    nj,ni=len(outer),len(outer[0])
    surfaces=[]
    for back in (False, True):
        grid=[]
        for j,row in enumerate(outer):
            pts=[]
            for i,p in enumerate(row):
                if loop and i==ni-1:
                    pts.append(pts[0])
                    continue
                a=(row[(i+1)%(ni-1)]-row[(i-1)%(ni-1)] if loop else
                   row[min(ni-1,i+1)]-row[max(i-1,0)])
                c=outer[min(nj-1,j+1)][i]-outer[max(0,j-1)][i]
                inward=a.cross(c).normalized()
                pts.append(b.v(p-inward*thickness if back else p))
            grid.append(pts)
        surfaces.append(grid)
        for j in range(nj-1):
            for i in range(ni-1):
                order=((j,i),(j,i+1),(j+1,i+1),(j+1,i))
                if back:
                    order=order[::-1]
                b.face(mat,tuple(grid[y][x] for y,x in order),
                       [(x/(ni-1),y/(nj-1)) for y,x in order])
    front,back=surfaces
    for j in range(nj-1):
        if not loop:
            b.face(mat,(front[j][0],front[j+1][0],back[j+1][0],back[j][0]))
            b.face(mat,(front[j+1][-1],front[j][-1],back[j][-1],back[j+1][-1]))
    for i in range(ni-1):
        b.face(mat,(front[0][i+1],front[0][i],back[0][i],back[0][i+1]))
        b.face(mat,(front[-1][i],front[-1][i+1],back[-1][i+1],back[-1][i]))


def _gold_rice(b):
    b.metadata["grip"]="support"
    rng=Random(135)
    n,k=b.n(74,36),b.n(48,22)
    rows=[]
    for i in range(k):
        z=.273*(1-(1-i/k)**1.45)
        row=[]
        for j in range(n):
            t=tau*j/n+pi/2
            wrinkle=(.0012*sin(t*16+.05*z)+.0015*rng.uniform(-1,1))*min(1.,(.273-z)/.008)
            p=_mound(z,t,wrinkle)
            p.z+=rng.uniform(-.001,.001) if i>0 and z<.268 else 0
            row.append(b.v(p))
        rows.append(row)
    rows.append([b.v((0,0,.273))])
    b.skin("Leaf",rows,repeat=(2,1))
    _wrap(b,True)


def _snack(b):
    b.metadata["grip"]="support"
    b.turn("Rice",_RICE_FORM,n=b.n(50,28),power=.79)
    rng=Random(2914)
    step=b.n(.0147,.0192)
    rowcount=round(.27/step)
    for j in range(rowcount):
        z=.012+j*.257/(rowcount-1)
        rx,ry=_radius(z)
        n=max(4,round(tau*sqrt((rx**2+ry**2)/2)/(step*1.39)))
        for i in range(n):
            t=tau*(i+.5*(j%2)+rng.uniform(-.20,.20))/n
            v=z+rng.uniform(-.003,.003)
            p=_mound(v,t)
            if (abs(p.x)<.058 and p.z<.127) or (
                    .061+.062*abs(cos(t))**.78 < v < .122+.065*abs(cos(t))**.78):
                continue
            tangent=_mound(v,t+.006)-_mound(v,t-.006)
            steep=_mound(v+.002,t)-_mound(v-.002,t)
            normal=tangent.cross(steep).normalized()
            sz=rng.uniform(.91,1.14)*b.n(1.,1.245)
            p+=normal*rng.uniform(.001,.003)
            if p.z<.021:
                p.z=.021
            _grain(b,p,normal,(.0163*sz,.0101*sz,.0078*sz),rng.uniform(.1,pi-.1),
                   "Rice" if rng.random()<.82 else "Rice ivory")
    surface=[]
    for j in range(7):
        row=[]
        for i in range(b.n(76,40)+1):
            t=tau*i/b.n(76,40)
            z=.040+.062*abs(cos(t))**.78+j*.0158
            row.append(_mound(z,t,.017))
        surface.append(row)
    _sheet(b,"Seaweed",surface,.007)
    _wrap(b,False)
    _spark(b,(.144,.01,.238),.023)
    _spark(b,(.183,.01,.208),.011)


BUILDERS = {
    "mic":_mic,
    "chopsticks":_chop,
    "bigHeart":_big,
    "glowHeart":_small,
    "prop_golden_onigiri":_gold_rice,
    "prop_trophy":_trophy,
    "prop_void_sweat":_drop,
    "prop_matsuri_fan":_fan,
    "prop_cheer_glowstick":_double_stick,
    "prop_headband_ganbatte":_band,
    "prop_feast_rice_chopsticks":_feast,
    "prop_hana_onigiri_snack":_snack,
    "prop_full_tea_cup":_tea,
    "prop_party_popper":_popper,
    "prop_party_shades":_shades,
    "prop_floating_hearts_notes":_music,
    "prop_glowstick_R":_red_stick,
    "prop_glowstick_L":_gold_stick,
    "prop_feast_bowl_plain":_bowl,
}


def build(lod=False):
    """Create the full set. Caller handles attachment, visibility and animation."""
    roots={}
    for name, make in BUILDERS.items():
        b=_Sculpt(name, lod)
        make(b)
        roots[name]=b.finish()
    return roots
