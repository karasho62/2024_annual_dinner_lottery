"""For Blender background mode. Inspect the exported assets, never open or save a .blend.
blender --background --factory-startup --disable-autoexec --threads 3 \
 --python-exit-code 8 --python scripts/asset_test25.py -- [--tag <new_id>] [--fps 24]

Each raw motion key and each interval midpoint runs on the re-imported armature.
--fps additionally samples a regular timeline. This test imports no authoring scripts.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import sys
import time
import traceback

sys.dont_write_bytecode = True
for var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[var] = "1"

import bpy
from mathutils import Quaternion
from mathutils.bvhtree import BVHTree
import numpy as np

BASE = Path(__file__).resolve().parents[1]
MODEL = BASE / "exports" / "onigiri-v25.glb"
MOTION = BASE / "exports" / "motion-v25.json"
OUT = BASE / "reviews" / "asset_test"
SIDES = ("L", "R")
DIGITS = ("Index", "Middle", "Ring", "Thumb")
POSES = ("arm_L arm_R arm_L_idle arm_R_idle arm_R_wave arm_L_thumbsup arm_R_thumbsup "
         "arm_L_cheer arm_R_cheer arm_L_finger_heart arm_L_mini_heart arm_R_chopsticks "
         "arm_both_heart arm_both_heart_hollow arm_both_heart_glow arm_both_onigiri").split()
CLIPS = ("idle walk run turn introduce point bow expect surprise nervous jump celebrate "
         "bounce farewell salute host wave heart").split()
SUPPORT = ("prop_golden_onigiri prop_trophy prop_feast_rice_chopsticks "
           "prop_hana_onigiri_snack prop_full_tea_cup prop_feast_bowl_plain").split()
HOLD_L = "prop_matsuri_fan prop_cheer_glowstick prop_party_popper prop_glowstick_L".split()
WEAR = "prop_party_shades prop_void_sweat prop_floating_hearts_notes prop_headband_ganbatte".split()
PROPS = SUPPORT + HOLD_L + ["prop_glowstick_R"] + WEAR
EXTRA = ["mic", "chopsticks", "bigHeart", "glowHeart"]
MOUNTS = {**dict.fromkeys(SUPPORT + HOLD_L, "Grip_L"),
          **dict.fromkeys(["mic", "chopsticks", "prop_glowstick_R"], "Grip_R"),
          **dict.fromkeys(WEAR, "Head"), "bigHeart": "Body", "glowHeart": "Body"}
FACE = ["mouth_" + k for k in "open closed alt_cry_wavy alt_feast_drool pout".split()]
for side in SIDES:
    FACE.extend("eye_" + side + x for x in ("", "_closed", "_alt_cry", "_alt_heart",
                                            "_alt_money", "_alt_surprised", "_starry"))
    FACE.extend(["blush_" + side, "brow_" + side])
TREE = {"Root": None, "Body": "Root", "Head": "Body", "Hat": "Head"}
for side in SIDES:
    tree = {"Shoulder": "Body", "UpperArm": "Shoulder", "Forearm": "UpperArm",
            "Elbow": "UpperArm", "Hand": "Forearm", "Grip": "Hand", "Thigh": "Body",
            "Shin": "Thigh", "Foot": "Shin", "Toe": "Foot"}
    for digit in DIGITS:
        tree[digit + "1"] = "Hand"
        tree[digit + "2"] = digit + "1"
    TREE.update({b+"_"+side: p if p == "Body" else p+"_"+side for b, p in tree.items()})
TEXTURES = set("braid_n indigo_n indigo cypress kiln_n kiln foil_n nori_n nori grille_n grille sunrise".split())
ZERO = [0., 0., 0., 1., 0., 0., 0.]
NORM = np.linalg.norm
D = {"blender": bpy.app.version_string, "failures": [], "review": [], "frames": []}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def check(ok, detail):
    if not ok:
        D["failures"].append(detail)


def unpack_asset():
    raw = MODEL.read_bytes()
    magic, version, size, length, kind = struct.unpack_from("<4s4I", raw)
    require((magic, version, size, kind) == (b"glTF", 2, len(raw), 0x4E4F534A), "GLB header")
    doc = json.loads(raw[20:20+length])
    n, kind = struct.unpack_from("<II", raw, 20+length)
    payload = memoryview(raw)[28+length:]
    require(kind == 0x004E4942 and n == len(payload) and doc["asset"]["version"] == "2.0",
            "GLB binary length/version")
    require(len(doc["buffers"]) == 1 and 0 <= n-doc["buffers"][0]["byteLength"] <= 3,
            "GLB must have one BIN chunk")
    def local_only(t):
        if isinstance(t, dict):
            require("uri" not in t, "An embedded GLB cannot require URI resolution")
            for item in t.values():
                local_only(item)
        elif isinstance(t, list):
            for item in t:
                local_only(item)
    local_only(doc)
    for view in doc["bufferViews"]:
        off, length = view.get("byteOffset", 0), view["byteLength"]
        require(view["buffer"] == 0 and off >= 0 and 0 < length <= n-off, "BufferView bounds")
    images = {}
    for im in doc["images"]:
        view = doc["bufferViews"][im["bufferView"]]
        start = view.get("byteOffset", 0)
        data = payload[start:start+view["byteLength"]]
        require(im["mimeType"] == "image/png" and data[:8] == b"\x89PNG\r\n\x1a\n", im["name"])
        images[im["name"]] = {"size": list(struct.unpack_from(">II", data, 16)),
                             "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    check(TEXTURES <= set(images), "Missing prop maps " + repr(sorted(TEXTURES-set(images))))
    check({x["source"] for x in doc["textures"]} == set(range(len(images))), "Texture indices")
    D["package"] = dict(file_bytes=len(raw), textures=images, extensions=doc.get("extensionsUsed", []),
                        external_uris=0, materials=len(doc["materials"]), meshes=len(doc["meshes"]),
                        nodes=len(doc["nodes"]), skins=len(doc["skins"]))
    types = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
    widths = {"VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16, "SCALAR": 1}
    arrays = []
    for i, a in enumerate(doc["accessors"]):
        v = doc["bufferViews"][a["bufferView"]]
        dt, width = np.dtype(types[a["componentType"]]), widths[a["type"]]
        off, count = a.get("byteOffset", 0), a["count"]
        step = v.get("byteStride", dt.itemsize*width)
        require(step >= width*dt.itemsize and count > 0 and off >= 0 and
                off+(count-1)*step+width*dt.itemsize <= v["byteLength"], f"Accessor {i} bounds")
        arr = np.ndarray((count, width), dtype=dt, buffer=payload,
                         offset=v.get("byteOffset", 0)+off, strides=(step, dt.itemsize))
        require(np.isfinite(arr).all(), f"Non-finite GLB accessor {i}")
        arrays.append(arr)
    nodes = doc["nodes"]
    names = [n["name"] for n in nodes]
    check(len(set(names)) == len(names), "Node names are not unique")
    require(len(doc["skins"]) == 1, "Expected single rig")
    skin = doc["skins"][0]
    joints = [names[i] for i in skin["joints"]]
    require(set(TREE) <= set(joints) and len(set(joints)) == len(joints), "Bone names")
    inv = arrays[skin["inverseBindMatrices"]].reshape(-1, 4, 4).transpose(0, 2, 1)
    require(len(inv) == len(joints), "Inverse bind count")
    parent = {names[child]: n["name"] for n in nodes for child in n.get("children", [])}
    check(all(parent.get(n) == target for n, target in MOUNTS.items()), "GLB socket hierarchy")
    # Bootstrapping Blender from the GLB should leave these stable bone-local axes intact.
    for name in joints:
        node = nodes[names.index(name)]
        require(np.allclose(node.get("rotation", ZERO[:4]), ZERO[:4], atol=1e-5)
                and np.allclose(node.get("scale", [1.]*3), 1., atol=1e-5)
                and "matrix" not in node, "Noncanonical bone axes or scale " + name)
    skin_nodes = {x["name"] for x in nodes if "skin" in x}
    require({p + t for p in ("Sleeve.", "Glove.") for t in SIDES} <= skin_nodes, "Skinned limbs")
    report = {}
    for m in doc["meshes"]:
        triangles = tiny = 0
        for prim in m["primitives"]:
            attrs = prim["attributes"]
            a = arrays[attrs["POSITION"]]
            ix = arrays[prim["indices"]].reshape(-1, 3)
            require(prim.get("mode", 4) == 4 and ix.max() < len(a), "Mesh triangles "+m["name"])
            require(all(len(arrays[k]) == len(a) for k in attrs.values()), "Attribute shape")
            require(0 <= prim["material"] < len(doc["materials"]), "Material assignment")
            if "JOINTS_0" in attrs:
                ji, w = arrays[attrs["JOINTS_0"]], arrays[attrs["WEIGHTS_0"]]
                require(ji.max() < len(joints) and w.min() >= 0 and
                        np.max(abs(w.sum(1)-1.)) < 1.e-5, "Raw weights "+m["name"])
            triangles += len(ix)
            tiny += int(np.count_nonzero(area2(a.astype(float), ix) < 2.e-14))
        report[m["name"]] = dict(triangles=triangles, tiny=tiny)
    D["package"]["triangles"] = sum(r["triangles"] for r in report.values())
    D["package"]["tiny"] = {k: v["tiny"] for k, v in report.items() if v["tiny"]}
    check(not D["package"]["tiny"], "Raw triangles below 1e-14 m²")
    return report, dict(zip(joints, inv))


def area2(p, ix):
    return NORM(vnormal(p, ix), axis=1)


def vnormal(p, ix):
    a, b, c = ix.T
    return np.cross(p[b]-p[a], p[c]-p[a])


def points(obj, world=True):
    out = np.empty(len(obj.data.vertices)*3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", out)
    p = out.reshape(-1, 3)
    if not world:
        return p.astype(float)
    m = np.asarray(obj.matrix_world)
    return p @ m[:3, :3].T + m[:3, 3]


def triangles(obj):
    ix = np.empty(len(obj.data.loop_triangles)*3, dtype=np.int32)
    obj.data.loop_triangles.foreach_get("vertices", ix)
    return ix.reshape(-1, 3)


def topology(p, ix):
    # Weld coincident UV/normal seams for edge accounting only, leaving the import unchanged.
    idx = np.unique(p, axis=0, return_inverse=True)[1].ravel()[ix]
    edges = np.concatenate([idx[:, [i, (i+1) % 3]] for i in range(3)]).astype(np.int64)
    key = np.min(edges, axis=1)*len(p) + np.max(edges, axis=1)
    _, at, n = np.unique(key, return_counts=True, return_inverse=True)
    balance = np.bincount(at.ravel(), np.where(edges[:, 0] > edges[:, 1], 1, -1))
    return dict(boundary=int((n == 1).sum()), crowded=int((n > 2).sum()),
                reversed=int(((n == 2) & (balance != 0)).sum()))


def load_scene(manifest, inv):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    require(not bpy.data.objects, "Scene not empty")
    bpy.ops.import_scene.gltf(filepath=str(MODEL), bone_heuristic="BLENDER",
                              merge_vertices=False, import_pack_images=True,
                              disable_bone_shape=True)
    bpy.context.view_layer.update()
    rigs = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    require(len(rigs) == 1 and rigs[0].name == "AIMC25", "Reimported rig")
    rig = rigs[0]
    report = D["reimport"] = dict(rig=rig.name, bones=len(rig.pose.bones), sockets={},
                                  weights={}, shapes={}, topology={}, material_count=len(bpy.data.materials))
    require(set(inv) == set(rig.data.bones.keys()), "Imported joint set changed")
    axis = np.array([[1,0,0,0], [0,0,-1,0], [0,1,0,0], [0,0,0,1]], dtype=float)
    rest_err = []
    for b in rig.pose.bones:
        check(b.name not in TREE or (b.parent.name if b.parent else None) == TREE[b.name],
              "Unexpected bone parent: " + b.name)
        b.rotation_mode = "QUATERNION"
        rest_err.append(abs(np.asarray(b.bone.matrix_local) @ inv[b.name]-axis).max())
    report["bind_max_error"] = float(max(rest_err))
    check(report["bind_max_error"] < 1e-5, "Inverse bind mismatch")
    for name, bone in {**MOUNTS, "headdress_top_hat": "Hat", **dict.fromkeys(FACE, "Head")}.items():
        o = bpy.data.objects.get(name)
        require(o and o.type == "EMPTY" and o.parent == rig and o.parent_type == "BONE"
                and o.parent_bone == bone and o.children, name + " attachment")
        if name in MOUNTS:
            require(len(o.children) == 1 and o.children[0].type == "MESH", "Prop mesh " + name)
            report["sockets"][name] = dict(bone=bone, origin_m=list(o.matrix_world.translation))
        check(np.allclose(o.matrix_world.to_scale(), 1., atol=1e-5), "Attachment scale " + name)
    textures = D["package"]["textures"]
    for name, meta in textures.items():
        image = bpy.data.images.get(name)
        check(image and image.packed_file and list(image.size) == meta["size"]
              and hashlib.sha256(image.packed_file.data).hexdigest() == meta["sha256"],
              "Packed texture mismatch " + name)
    used = {node.image.name for mat in bpy.data.materials if mat.node_tree
            for node in mat.node_tree.nodes if node.type == "TEX_IMAGE" and node.image}
    check(set(textures) <= used, "Disconnected textures " + str(sorted(set(textures)-used)))
    count = total = 0
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        count += 1
        mesh = o.data
        p, ix = points(o, False), triangles(o)
        total += len(ix)
        check(mesh.name in manifest and len(ix) == manifest[mesh.name]["triangles"],
              "Reimport triangle count " + mesh.name)
        check(len(mesh.materials) and all(mesh.materials), "Missing material " + mesh.name)
        if any(node.type == "TEX_IMAGE" for mat in mesh.materials if mat and mat.node_tree
               for node in mat.node_tree.nodes):
            check(bool(mesh.uv_layers), "Mesh is missing UVs " + mesh.name)
        temp = mesh.copy()
        try:
            check(not temp.validate(verbose=False, clean_customdata=False), "Bad mesh " + mesh.name)
        finally:
            bpy.data.meshes.remove(temp)
        topology_record = topology(p, ix)
        if any(topology_record.values()):
            report["topology"][mesh.name] = topology_record
            if o.name.startswith(("Glove.", "Sleeve.")):
                check(False, "Skin topology " + mesh.name)
        if o.modifiers and any(m.type == "ARMATURE" for m in o.modifiers):
            arm = next(m for m in o.modifiers if m.type == "ARMATURE")
            require(arm.object == rig and not arm.use_deform_preserve_volume, "LBS mode " + o.name)
            names = set()
            nmax, err = 0, 0.
            for vertex in mesh.vertices:
                assign = [g for g in vertex.groups if g.weight > 0]
                names.update(o.vertex_groups[g.group].name for g in assign)
                nmax = max(nmax, len(assign))
                err = max(err, abs(sum(g.weight for g in assign)-1.))
            check(names <= set(inv) and nmax <= 4 and err < 1e-5, "Weight error " + o.name)
            report["weights"][o.name] = dict(vertices=len(p), max_influences=nmax,
                                              max_error=err, names=sorted(names))
    report.update(meshes=count, triangles=total)
    check(count == len(manifest) and total == D["package"]["triangles"], "Reimport mesh totals")
    for name in ("Glove.L", "Glove.R", "Sleeve.L", "Sleeve.R", "Rice • fitted curved grains",
                 "Steamed rice • core"):
        check(name in report["weights"], "Missing skin " + name)
    for name in ("mouth_cavity", "mouth_tongue"):
        o = bpy.data.objects[name]
        keys = o.data.shape_keys.key_blocks
        base = points(o, False)
        tests = report["shapes"][name] = {}
        for label in ("Round", "Sad"):
            key = keys[label]
            key.value = 1.
            bpy.context.view_layer.update()
            pos = points(o.evaluated_get(bpy.context.evaluated_depsgraph_get()), False)
            key.value = 0.
            delta = NORM(pos-base, axis=1)
            tests[label] = {"displaced": int((delta > 1e-6).sum()), "maximum_mm": 1000*float(delta.max())}
            check(np.isfinite(pos).all() and delta.max() > 1e-5, f"Inert shape {name} {label}")
    bpy.context.view_layer.update()
    return rig


def mix(a, b, amount):
    out = {}
    for name in sorted(set(a) | set(b)):
        first, last = a.get(name, ZERO), b.get(name, ZERO)
        qa, qb = (Quaternion((x[3], *x[:3])).normalized() for x in (first, last))
        q = qa.slerp(qb, amount)
        out[name] = [q.x, q.y, q.z, q.w] + [(1.-amount)*x+amount*y for x, y in zip(first[4:], last[4:])]
    return out


def replay(motion, fps):
    poses, clips = motion["poses"], motion["clips"]
    require(motion["version"] == 1 and set(CLIPS) <= set(clips), "Motion revision or clips")
    require(set(POSES+PROPS+EXTRA) <= set(poses), "Missing gesture or prop pose")
    for key, p in poses.items():
        for bone, v in p.items():
            require(bone in TREE and len(v) == 7 and np.isfinite(v).all() and NORM(v[:4]) > 0.,
                    f"Invalid channel {key} {bone}")
            # Keep measuring possible secondary failures even after a failed unit quaternion.
            check(abs(NORM(v[:4])-1.) < 1e-5, f"Non-unit rotation {key} {bone}")
    for a, b in zip(EXTRA, ["arm_R", "arm_R_chopsticks", "arm_both_heart", "arm_both_heart_glow"]):
        check(poses[a] == poses[b], "Prop pose alias " + a)
    for key in POSES + PROPS:
        p = poses[key]
        for side in SIDES:
            if key.startswith("arm_both_") or key.startswith("arm_"+side):
                required = ("Hand", "Elbow", "UpperArm", "Forearm") + tuple(d+n for d in DIGITS for n in "12")
                check(all(b+"_"+side in p for b in required), "Incomplete pose " + key)
        if key in PROPS and key not in WEAR:
            check(MOUNTS[key] in p, "Missing prop grip " + key)
    idle = poses["arm_L_idle"] | poses["arm_R_idle"]
    yield "idle_hands", None, idle, {}
    yield "host", None, poses["arm_L"] | poses["arm_R"], {"R": "mic"}
    for name in POSES+PROPS:
        prop = {"arm_R": "mic", "arm_R_chopsticks": "chopsticks",
                "arm_both_heart": "bigHeart", "arm_both_heart_glow": "glowHeart"}.get(name, name)
        grips = {}
        if prop in MOUNTS:
            if MOUNTS[prop].startswith("Grip_"):
                grips[MOUNTS[prop][-1]] = prop
            elif prop in ("bigHeart", "glowHeart"):
                grips = dict.fromkeys(SIDES, prop)
        if name == "prop_feast_bowl_plain":
            grips["R"] = "chopsticks"
        yield name, None, idle | poses[name], grips
    # The combinations keep unrelated arms active, unlike an isolated preset preview.
    for name in SUPPORT+HOLD_L:
        if name != "prop_feast_bowl_plain":
            yield "host+"+name, None, poses[name] | poses["mic"], {"L": name, "R": "mic"}
    for name in ("arm_L", "arm_L_cheer", "arm_L_thumbsup", "arm_L_finger_heart", "arm_L_mini_heart"):
        yield "chopsticks+"+name, None, poses[name] | poses["chopsticks"], {"R": "chopsticks"}
    D["clips"] = {}
    for name, clip in clips.items():
        keys = clip["keys"]
        times = [float(t) for t, _ in keys]
        require(len(keys) >= 2 and times == sorted(set(times)) and times[0] == 0
                and times[-1] == clip["duration"] and np.isfinite(times).all(), "Timeline " + name)
        samples = {t: "key" for t in times}
        for a, b in zip(times, times[1:]):
            samples[(a+b)/2] = "middle"
        if fps:
            for step in range(1, int(times[-1]*fps)+1):
                t = step / fps
                if t < times[-1] and all(abs(t-x)>1.e-6 for x in samples):
                    samples[t] = "grid"
        D["clips"][name] = dict(duration_s=times[-1], samples=dict(Counter(samples.values())))
        for t, phase in sorted(samples.items()):
            i = int(np.searchsorted(times, t))
            if phase == "key":
                p = poses[keys[i][1]]
            else:
                p = mix(poses[keys[i-1][1]], poses[keys[i][1]], (t-times[i-1])/(times[i]-times[i-1]))
            grips = {"R": "mic"} if name == "host" else {}
            yield name, (round(t, 7), phase), p, grips


def pose(rig, channels):
    for b in rig.pose.bones:
        x, y, z, w, *d = channels.get(b.name, ZERO)
        b.rotation_quaternion = Quaternion((w, x, y, z)).normalized()
        b.location = d
    bpy.context.view_layer.update()
    mats = {b.name: np.asarray(b.matrix @ b.bone.matrix_local.inverted()) for b in rig.pose.bones}
    r = np.asarray(list(mats.values()))[:, :3, :3]
    require(np.max(abs(r.transpose(0, 2, 1) @ r - np.eye(3))) < 2.e-5 and
            np.min(np.linalg.det(r)) > .99998, "Bone scaling or mirroring")
    return mats


class Geometry:
    """Topology/bind data are static. Each sample reads the actual evaluated vertices."""
    def __init__(self, name):
        self.name = name
        obj = bpy.data.objects[name]
        self.obj = obj.children[0] if obj.type == "EMPTY" else obj
        self.ix = triangles(self.obj)
        self.faces = self.ix.tolist()

    def get(self, dg):
        self.v = points(self.obj.evaluated_get(dg))
        self.tree = BVHTree.FromPolygons(self.v.tolist(), self.faces, all_triangles=True)
        return self

    def count(self, other):
        return len(self.tree.overlap(other.tree))


def lengths(p, edge):
    return NORM(p[edge[:, 0]]-p[edge[:, 1]], axis=1)


def volume(p, ix):
    return float(np.einsum("ij,ij->", p[ix[:, 0]], vnormal(p, ix))/6.)


class Skin(Geometry):
    def __init__(self, name, rig):
        super().__init__(name)
        self.is_hand = name.startswith("Glove")
        self.rest = x = points(self.obj)
        self.n0 = vnormal(x, self.ix)
        self.area0 = NORM(self.n0, axis=1)
        self.vol0 = volume(x, self.ix)
        edges = np.concatenate([self.ix[:, [i, (i+1)%3]] for i in range(3)])
        self.edges = np.unique(np.sort(edges, axis=1), axis=0)
        self.lengths0 = lengths(x, self.edges)
        w = np.zeros((len(x), len(self.obj.vertex_groups)))
        for v in self.obj.data.vertices:
            for g in v.groups:
                w[v.index, g.group] = g.weight
        used = np.flatnonzero(w.max(0) > 0.)
        self.bones = [self.obj.vertex_groups[i].name for i in used]
        self.w = w[:, used]
        self.wface = self.w[self.ix].mean(1)
        self.labels = [n.split("_")[0].rstrip("12") for n in self.bones]
        self.winner = self.wface.argmax(1)
        self.vertex_label = np.array(self.labels)[self.w.argmax(1)]
        self.rigid = np.max(self.w, axis=1) >= 1.-1e-7
        self.sections = []
        if self.is_hand:
            for col, b in enumerate(self.bones):
                vi = np.flatnonzero(self.w[:, col] >= 1.-1.e-7)
                require(len(vi) > 1, "Missing rigid hand section " + b)
                pts = x[vi]
                q = ((pts[:, None, :]-pts[None, :, :])**2).sum(2)
                i, j = np.unravel_index(q.argmax(), q.shape)
                self.sections.append([vi[i], vi[j]])
                D.setdefault("rigid_span_mm", {})[b] = float(np.sqrt(q[i, j])*1000.)
            self.span0 = lengths(x, np.asarray(self.sections))
        else:
            suffix = "_"+name[-1]
            a, b = (np.asarray(rig.data.bones[k+suffix].head_local) for k in ("UpperArm", "Forearm"))
            self.cap = ((x[self.ix].mean(1)-a) @ ((b-a)/NORM(b-a))) < .17

    def measure(self, mats):
        x = self.v
        transform = np.stack([mats[n][:3] for n in self.bones])
        per_v = (self.w @ transform.reshape(-1, 12)).reshape(-1, 3, 4)
        expected = np.einsum("ijk,ik->ij", per_v[:, :, :3], self.rest)+per_v[:, :, 3]
        per_f = (self.wface @ transform.reshape(-1, 12)).reshape(-1, 3, 4)
        expected_normal = np.einsum("ijk,ik->ij", per_f[:, :, :3], self.n0)
        n = vnormal(x, self.ix)
        area = NORM(n, axis=1)
        fold = (expected_normal*n).sum(1) < 0.
        ratio = area/self.area0
        length = lengths(x, self.edges)/self.lengths0
        info = dict(fold=int(fold.sum()), min_area_ratio=float(ratio.min()),
                    max_area_ratio=float(ratio.max()), area_below_10pct=int((ratio < .10).sum()),
                    min_edge_ratio=float(length.min()), max_edge_ratio=float(length.max()),
                    volume_ratio=volume(x, self.ix)/self.vol0,
                    lbs_residual_mm=1000.*float(NORM(x-expected, axis=1).max()))
        if self.is_hand:
            span = lengths(x, np.asarray(self.sections))
            info["rigid_size_error_mm"] = float(abs(span-self.span0).max())*1000.
        # No duplicated vertices in these skinned glove and sleeve meshes. Exclude
        # actual triangle neighbours, not all contacts between separate digits.
        pairs = np.array(self.tree.overlap(self.tree), dtype=np.int32).reshape(-1, 2)
        pairs = pairs[pairs[:, 0] < pairs[:, 1]]
        if len(pairs):
            neighbour = np.any(self.ix[pairs[:, 0], :, None] == self.ix[pairs[:, 1], None, :], axis=(1, 2))
            pairs = pairs[~neighbour]
        info["intersections"] = len(pairs)
        if len(pairs):
            info["triangle_example"] = pairs[0].tolist()
            if self.is_hand:
                groups = Counter("/".join(sorted((self.labels[i], self.labels[j])))
                                 for i, j in self.winner[pairs].tolist())
                info["pairs_by_region"] = dict(groups)
                info["same_region"] = sum(count for k, count in groups.items()
                                          if k.split("/")[0] == k.split("/")[1])
        return info


def crossing(a, b):
    pairs = np.asarray(a.tree.overlap(b.tree), dtype=np.int32).reshape(-1, 2)
    groups = Counter(a.labels[i] for i in a.winner[pairs[:, 0]].tolist())
    result = dict(crossing_pairs=len(pairs), region_counts=dict(groups))
    if not len(pairs):
        # Upper bound only: nearest vertex-to-triangle in either direction.
        result["sample_gap_mm"] = 1000.*min(
            min(b.tree.find_nearest(v)[3] for v in a.v), min(a.tree.find_nearest(v)[3] for v in b.v))
    else:
        result["sample_gap_mm"] = 0.
    return result


def pair_regions(a, b, body):
    """Identify separate contacts of the upper fingertips and lower thumbs."""
    result = {}
    for label in ("fingers", "thumb"):
        tags = ["Thumb"] if label == "thumb" else ["Index", "Middle", "Ring"]
        def part(s):
            mask = np.isin(np.array(s.labels)[s.winner], tags)
            ix = s.ix[mask]
            return s.v[np.unique(ix.ravel())], BVHTree.FromPolygons(
                s.v.tolist(), ix.tolist(), all_triangles=True)
        l, lt = part(a)
        r, rt = part(b)
        axis = body[:3, 0]
        # Positive projected distance proves a separation along the body X axis.
        mid = float((l @ axis).min()-(r @ axis).max())
        overlap = len(lt.overlap(rt))
        gap = 0. if overlap else min(min(lt.find_nearest(p)[3] for p in r),
                                     min(rt.find_nearest(p)[3] for p in l))
        result[label] = {"crossing_pairs": overlap, "x_clearance_mm": 1000.*mid,
                         "sample_gap_mm": 1000.*gap}
    return result


def grip_depth(hand, item, g):
    """Radial depth inside a known round section, independent of decoration or overlapping shells."""
    inv = np.asarray(item.obj.matrix_world.inverted())
    xyz = hand.v @ inv[:3, :3].T+inv[:3, 3]
    radial = []
    if g in ("mic", "prop_party_popper", "prop_matsuri_fan", "prop_glowstick_L", "prop_glowstick_R"):
        radius = .0285 if g == "prop_matsuri_fan" else .042 if g.startswith("prop_glowstick") else .043
        radial.append(radius-NORM(xyz[:, :2], axis=1))
    elif g == "prop_cheer_glowstick":
        for s in (-1, 1):
            dx = xyz[:, 0]-s*(.012+xyz[:, 2]*np.tan(.234))
            radial.append(.023-np.hypot(dx*np.cos(.234), xyz[:, 1]-s*.023))
    elif g == "chopsticks":
        for s in (-1, 1):
            # Conservative inner core of the tapered rod near the fingers.
            radial.append(.012-np.hypot(xyz[:, 0]-s*(.0215+.052*xyz[:, 2]),
                                        xyz[:, 1]-s*(.013-.046*xyz[:, 2])))
    if not radial:
        return {}
    limit = abs(xyz[:, 2]) <= .070
    d = np.where(limit, np.maximum.reduce(radial), 0.)
    return dict(radial_max_mm=1000.*max(0., float(d.max())), radial_vertices_gt_5mm=int((d>.005).sum()),
                inward_regions=dict(Counter(hand.vertex_label[d>.005].tolist())))


def measure_frames(rig, data, fps):
    skin = {n+t: Skin(n+t, rig) for n in ("Glove.", "Sleeve.") for t in SIDES}
    mounted = {k: Geometry(k) for k in MOUNTS}
    brim = Geometry("Brim • turned edge")
    other = {n+t: Geometry(n+t) for n in ("Frock • ", "Wrist • lining.", "Cuff • gold.",
                                           "Glove • rolled wrist.") for t in SIDES}
    sole = defaultdict(list)
    for o in bpy.data.objects:
        if o.type != "MESH" or not any(m.name.startswith("Sole") for m in o.data.materials):
            continue
        vertices = points(o)
        for t, sign in zip(SIDES, [1., -1.]):
            sel = np.flatnonzero(vertices[:, 0]*sign > 0.)
            if len(sel):
                sole[t].append((o, sel))
    require(len(sole) == 2, "Missing left or right sole")
    D["sole_objects"] = {t: [o.name for o, _ in values] for t, values in sole.items()}
    for name, stamp, channels, grips in replay(data, fps):
        mats = pose(rig, channels)
        dg = bpy.context.evaluated_depsgraph_get()
        frame = {"name": name, "seconds": stamp[0] if stamp else None,
                 "phase": stamp[1] if stamp else "static", "arms": {}}
        frame["sole_mm"] = {t: 1000.*min(float(points(o.evaluated_get(dg))[idx, 2].min())
                                          for o, idx in values) for t, values in sole.items()}
        for side in SIDES:
            hand, sleeve = (skin[n+side].get(dg) for n in ("Glove.", "Sleeve."))
            panel, lining, metal, roll = (other[n+side].get(dg) for n in (
                "Frock • ", "Wrist • lining.", "Cuff • gold.", "Glove • rolled wrist."))
            shoulder = sum(bool(sleeve.cap[i]) for i, j in sleeve.tree.overlap(panel.tree))
            chain = {"shoulder_panel": shoulder, "sleeve_cuff": sleeve.count(metal),
                     "sleeve_lining": sleeve.count(lining), "lining_roll": lining.count(roll),
                     "roll_palm": roll.count(hand)}
            row = frame["arms"][side] = {"chain": chain, "sleeve": sleeve.measure(mats),
                                           "glove": hand.measure(mats)}
            if side in grips:
                prop = grips[side]
                item = mounted[prop].get(dg)
                row["item"] = {"id": prop, **crossing(hand, item), **grip_depth(hand, item, prop)}
            if side == "L" and name == "salute" and stamp and 19/24-1e-6 <= stamp[0] <= 53/24+1e-6:
                row["hat_brim"] = crossing(hand, brim.get(dg))
        a, b = skin["Glove.L"], skin["Glove.R"]
        frame["hand_intersections"] = a.count(b)
        if name.startswith("arm_both_") or (name == "heart" and stamp and 21/24-1e-6 <= stamp[0] <= 45/24+1e-6):
            frame["pair"] = pair_regions(a, b, mats["Body"])
        D["frames"].append(frame)
        if len(D["frames"]) % 100 == 0:
            print("asset_test25 samples", len(D["frames"]), flush=True)


def ref(frame):
    return frame["name"] if frame["seconds"] is None else f"{frame['name']} @ {frame['seconds']:.6f}s"


def summarize():
    frames = D["frames"]
    require(bool(frames), "No replay samples")
    summary = D["summary"] = dict(samples=len(frames), phases=dict(Counter(f["phase"] for f in frames)),
                                  named_hands=len(POSES), named_props=len(PROPS), clips=len(D["clips"]))
    arms = [(ref(f)+" "+side, a) for f in frames for side, a in f["arms"].items()]
    def peak(path, mode=max):
        def value(x):
            for k in path.split("."):
                x = x.get(k, 0)
            return x
        sample, row = mode(arms, key=lambda pair: value(pair[1]))
        return {"value": value(row), "where": sample}
    summary["chain_min"] = {k: peak("chain."+k, min) for k in arms[0][1]["chain"]}
    for k, v in summary["chain_min"].items():
        check(v["value"] > 0, "Separated attachment "+k+" at "+v["where"])
    for m in ("sleeve", "glove"):
        rec = summary[m] = {}
        for k in ("fold", "intersections", "area_below_10pct", "lbs_residual_mm", "max_edge_ratio",
                  "max_area_ratio", "min_area_ratio", "min_edge_ratio", "volume_ratio"):
            rec[k] = peak(m+"."+k, min if k.startswith("min") or k == "volume_ratio" else max)
        for k in ("fold", "intersections", "area_below_10pct"):
            rec[k]["arm_samples"] = sum(1 for _, a in arms if a[m][k])
        check(rec["lbs_residual_mm"]["value"] < .01, "Skin does not match linear blend: " + m)
        check(rec["min_area_ratio"]["value"] > 1e-6 and rec["volume_ratio"]["value"] > 0.,
              "Collapsed or inverted mesh: " + m)
    summary["glove"]["rigid_size_error_mm"] = peak("glove.rigid_size_error_mm")
    check(summary["glove"]["rigid_size_error_mm"]["value"] < .01, "Glove span changed")
    check(not summary["sleeve"]["fold"]["value"], "Sleeve face inversion")
    check(not summary["sleeve"]["intersections"]["value"], "Sleeve self-intersection")
    if summary["glove"]["fold"]["value"]:
        D["review"].append("弯曲手套出现局部法线反向，见逐姿势明细。")
    if summary["glove"]["intersections"]["value"]:
        D["review"].append("指间、拇指根和掌心有面相交，需对照握拳近景。")
    summary["items"] = {}
    for where, arm in arms:
        if "item" not in arm:
            continue
        info = arm["item"]
        name = info["id"]
        rec = summary["items"].setdefault(name, dict(samples=0, max_gap_mm=0., max_inward_mm=None,
                                                       min_crossing_pairs=info["crossing_pairs"]))
        rec["samples"] += 1
        rec["max_gap_mm"] = max(rec["max_gap_mm"], info["sample_gap_mm"])
        rec["min_crossing_pairs"] = min(rec["min_crossing_pairs"], info["crossing_pairs"])
        if "radial_max_mm" in info and (rec["max_inward_mm"] is None
                                        or info["radial_max_mm"] > rec["max_inward_mm"]):
            rec.update(max_inward_mm=info["radial_max_mm"], worst=where)
    for item, row in summary["items"].items():
        if item != "glowHeart":
            check(row["max_gap_mm"] <= 2., "Held object contact gap " + item)
    inside = sorted(n for n, d in summary["items"].items() if (d["max_inward_mm"] or 0) > 5.)
    if inside:
        D["review"].append("握柄参考柱体内存在超过 5 mm 的手套顶点，涉及 " + "、".join(inside) + "。")
    pairs = [(ref(f), f["pair"]) for f in frames if "pair" in f and f["name"] != "arm_both_heart"]
    for tag in ("fingers", "thumb"):
        worst, info = max(pairs, key=lambda kv: kv[1][tag]["sample_gap_mm"])
        summary[tag+"_gap"] = dict(where=worst, mm=info[tag]["sample_gap_mm"])
        check(info[tag]["sample_gap_mm"] <= 2., "Bimanual gap " + tag + " " + worst)
    hat = [(w, a["hat_brim"]) for w, a in arms if "hat_brim" in a]
    require(hat, "Missing hat contact phase")
    worst, info = max(hat, key=lambda kv: kv[1]["sample_gap_mm"])
    summary["hat_gap"] = dict(where=worst, mm=info["sample_gap_mm"], samples=len(hat))
    check(info["sample_gap_mm"] <= 2., "Hat contact lost " + worst)
    accidental = [ref(f) for f in frames if f["hand_intersections"] and "pair" not in f]
    summary["other_hand_contacts"] = accidental
    if accidental:
        D["review"].append("合手保持段以外有双手接触，检查进出动作。")
    impact, lift = [], []
    for f in frames:
        lo = min(f["sole_mm"].values())
        impact.append((lo, ref(f)))
        if f["name"] not in ("jump", "run", "bounce", "celebrate"):
            lift.append((lo, ref(f)))
    summary["lowest_mm"] = min(impact)
    summary["highest_grounded_mm"] = max(lift)
    check(min(impact)[0] >= -2., "Sole penetration beyond 2 mm")
    check(max(lift)[0] <= 2., "Unexpected air gap beyond 2 mm")
    for name, item in D["clips"].items():
        subset = [f for f in frames if f["name"] == name and f["seconds"] is not None]
        levels = [(min(f["sole_mm"].values()), f["seconds"]) for f in subset]
        item.update(lowest_mm=min(levels), highest_mm=max(levels), sampled=len(levels))
        check(len(levels) == sum(item["samples"].values()), "Partial replay " + name)


def markdown(tag):
    lines = [
        "# 饭团司仪 v2.5 导出与动作回归",
        "",
        "结果为 **" + D["status"] + "**。本报告在空白 Blender 会话重读 GLB，未打开或改写制作工程。",
        "",
        f"- Blender {D['blender']}，测量用时 {D['elapsed_s']:.1f} 秒。[逐样本 JSON]({tag}.json)",
        "- 模型 SHA-256 为 \u0060" + D["sha256"]["onigiri-v25.glb"] + "\u0060",
        "- 动作 SHA-256 为 \u0060" + D["sha256"]["motion-v25.json"] + "\u0060",
    ]
    if D["failures"]:
        lines += ["", "## 未通过", ""] + ["- " + str(x) for x in D["failures"]]
    if D["review"]:
        lines += ["", "## 仍需复核", ""] + ["- " + str(x) for x in D["review"]]
    if not D.get("summary") or D.get("exception"):
        return "\n".join(lines)+"\n"
    s, p, r = D["summary"], D["package"], D["reimport"]
    phases = s["phases"]
    lines += [
        "", "## 文件与重导入", "",
        f"- {p['file_bytes']:,} 字节，{p['meshes']} 个网格，{p['materials']} 种材质。"
        f"原文件 {p['triangles']:,} 个三角面，重导入 {r['triangles']:,} 个，含未显示道具和备用表情。",
        f"- {r['bones']} 根骨骼，{len(r['weights'])} 件蒙皮，{len(r['sockets'])} 个道具挂点。"
        f"逆绑定矩阵最大绝对误差为 {r['bind_max_error']:.3g}。",
        f"- {len(p['textures'])} 张内嵌贴图，外部 URI 数为 {p['external_uris']}。"
        "核对图片摘要、尺寸和实际材质节点，检查带图材质所在网格的 UV。",
        "- 分别将口腔、舌头的 Round 与 Sad 调到 1，核对顶点位移。"
        "原始三角面小于 10⁻¹⁴ m² 的网格数为 " + str(len(p["tiny"])) + "。",
        "- 对导入副本执行网格校验。合并完全同坐标顶点后，含边界或特殊边的网格为 "
        + ("、".join(r["topology"]) or "无") + "。"
        "贴面或装饰带允许有开口，手套与袖管必须闭合。每件边界、非流形与绕序统计见 JSON。",
        "", "## 动作覆盖", "",
        f"覆盖 {s['named_hands']} 项手势、{s['named_props']} 项道具和 {s['clips']} 项动作。"
        f"共 {s['samples']} 个姿态，含 {phases['static']} 个静态组合、{phases['key']} 个关键帧、"
        f"{phases['middle']} 个帧间中点和 {phases.get('grid', 0)} 个额外采样。"
        "骨骼使用局部四元数球面插值，位移线性插值。"
        + (f"时间网格 {D['fps']} fps，距已有样本 1 微秒内去重。" if D["fps"] else "未额外补采固定帧率。"),
        "",
        "| 检查项 | 实测 |",
        "|---|---|",
        f"| 手掌与八段指节刚区最大跨度差 | {s['glove']['rigid_size_error_mm']['value']:.6f} mm |",
        f"| 肩根与衣片最少相交面配对 | {s['chain_min']['shoulder_panel']['value']} |",
        "| 袖管与金环、袖管与衬里、衬里与腕圈、腕圈与手掌最少相交面配对 | "
        + " / ".join(str(s["chain_min"][k]["value"]) for k in
                     ("sleeve_cuff","sleeve_lining","lining_roll","roll_palm")) + " |",
        f"| 空心、发光、饭团及合手保持段最大上 / 下缝 | {s['fingers_gap']['mm']:.3f} / {s['thumb_gap']['mm']:.3f} mm |",
        f"| 摘帽握边最大间距 | {s['hat_gap']['mm']:.3f} mm，{s['hat_gap']['samples']} 个样本 |",
        f"| 合手区间外双手相交姿态数 | {len(s['other_hand_contacts'])} |",
        f"| 鞋底最低点 | {s['lowest_mm'][0]:.3f} mm，{s['lowest_mm'][1]} |",
        f"| 非腾空动作最低点离地最大值 | {s['highest_grounded_mm'][0]:.3f} mm，{s['highest_grounded_mm'][1]} |",
        "", "## 局部形变", "",
        "|部件|法线反向臂次|单臂峰值面数|自交臂次|最小面积比|最大边长比|最低有向体积比|蒙皮最大误差 mm|",
        "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for key, name in [("sleeve", "袖管"), ("glove", "手套")]:
        a = s[key]
        lines.append(f"|{name}|{a['fold']['arm_samples']}|{a['fold']['value']}|"
                     f"{a['intersections']['arm_samples']}|{a['min_area_ratio']['value']:.4f}|"
                     f"{a['max_edge_ratio']['value']:.4f}|{a['volume_ratio']['value']:.4f}|"
                     f"{a['lbs_residual_mm']['value']:.6f}|")
    lines += ["", f"左右臂分别计数，共 {s['samples']*2} 臂次。"
              f"袖管最小面积比出现于 {s['sleeve']['min_area_ratio']['where']}，"
              f"手套最小面积比出现于 {s['glove']['min_area_ratio']['where']}，"
              f"手套最大边长比出现于 {s['glove']['max_edge_ratio']['where']}。",
              "", "## 持物接触", "",
              "|挂点|臂次|最少相交面配对|最大采样间距 mm|最大深入参考柄面 mm|",
              "|---|---:|---:|---:|---:|"]
    for k, rec in sorted(s["items"].items()):
        depth = "—" if rec["max_inward_mm"] is None else f"{rec['max_inward_mm']:.3f}"
        lines.append(f"|{k}|{rec['samples']}|{rec['min_crossing_pairs']}|{rec['max_gap_mm']:.3f}|{depth}|")
    lines += ["", "## 鞋底与地面", "",
              "|动作|样本|最低 mm|秒|最高 mm|秒|", "|---|---:|---:|---:|---:|---:|"]
    for name, item in D["clips"].items():
        (lo, t0), (hi, t1) = item["lowest_mm"], item["highest_mm"]
        lines.append(f"|{name}|{item['sampled']}|{lo:.3f}|{t0:.6f}|{hi:.3f}|{t1:.6f}|")
    lines += ["", "## 判读范围", "",
        "- 每个样本读取 Blender 求值后的顶点，并独立重算线性混合蒙皮。"
        "单骨权重为 1 的部分取静置状态最远的一对顶点，复测同一对顶点的距离。"
        "掌与指节刚区跨度差及每顶点蒙皮误差均要求低于 0.01 mm，弯折处另计面积和边长比。",
        "- BVH 相交对排除共享顶点的相邻面。不同指头、拇指根与掌面之间的接触也计入手套自交。"
        "法线反向指三角面法线与按三顶点平均骨权重旋转的静置法线夹角超过 90°，"
        "用于定位折叠风险。该数值无法单独证明某一折叠可从舞台正面看见。",
        "- 肩根、金袖口和腕部逐段核对面相交。相交只能证明两处相接，仍需多机位排查局部透缝。"
        "没有相交时报告双向顶点至对方三角面的最近距离上界。手持、双手保持段和摘帽的间距上限为 2 mm。"
        "发光心允许悬在双手之间。头部四件装饰仅核对挂载，未纳入握持。",
        "- 在握柄局部高度 ±70 mm 内统计手套顶点进入参考柱面的最大径向距离。"
        "麦和彩炮用半径 43 mm，单棒 42 mm，扇柄 28.5 mm，双棒各 23 mm，筷子内芯各 12 mm。"
        "超过 5 mm 记录复核项。这是近似体积诊断，未计截断端、挂绳及所有装饰。",
        "- 鞋底按 Sole 材质所在物体的顶点取双脚中最低点，地平面为 Z=0。"
        "入地不得超过 2 mm。跑步、跳跃、庆祝和弹跳允许双脚腾空，其余动作至少一脚须在 2 mm 内。"
        "未推断水平滑步，未叠加运行时 IK、动捕、视觉避让和脚底补偿。",
        "", "## 复跑", "",
        "在主仓根目录运行下列 PowerShell 命令。每次使用新的时间戳，旧证据将保留。",
        "", "\u0060\u0060\u0060powershell",
        "& 'C:/Program Files/Blender Foundation/Blender 5.3/blender.exe' --factory-startup --background "
        "--disable-autoexec --threads 3 --python-exit-code 8 --python blender/onigiri_v25/scripts/asset_test25.py --"
        + (" --fps " + str(D["fps"]) if D["fps"] else ""), "\u0060\u0060\u0060", ""]
    return "\n".join(lines)


def save(tag):
    D["status"] = "未通过" if D["failures"] else ("存在待复核项" if D["review"] else "通过")
    report = markdown(tag)
    with (OUT / (tag+".json")).open("x", encoding="utf8") as out:
        json.dump(D, out, indent=2, ensure_ascii=False, allow_nan=False, default=lambda v: v.item())
    with (OUT / (tag+".md")).open("x", encoding="utf8") as out:
        out.write(report)


def main():
    require(bpy.app.background, "Use an isolated Blender background process.")
    opts = argparse.ArgumentParser()
    opts.add_argument("--tag", default=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    opts.add_argument("--fps", type=int, default=0)
    opts.add_argument("--assets", default="exports")
    args = opts.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    require(0 <= args.fps <= 240 and re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", args.tag), "Invalid options")
    global MODEL, MOTION
    require(re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",args.assets), "Invalid asset folder")
    MODEL=BASE/args.assets/"onigiri-v25.glb"
    MOTION=BASE/args.assets/"motion-v25.json"
    OUT.mkdir(parents=True, exist_ok=True)
    require(not any((OUT/(args.tag+x)).exists() for x in (".md", ".json")), "Choose a new report tag.")
    t0 = time.monotonic()
    D.update(fps=args.fps, sha256={p.name: digest(p) for p in (MODEL, MOTION)})
    try:
        manifest, inv = unpack_asset()
        motion = json.loads(MOTION.read_text(encoding="utf8"))
        rig = load_scene(manifest, inv)
        measure_frames(rig, motion, args.fps)
        summarize()
        check(D["sha256"] == {p.name: digest(p) for p in (MODEL, MOTION)}, "Input changed during test")
    except Exception as e:
        D["exception"] = traceback.format_exc()
        D["failures"].append(repr(e))
    D["elapsed_s"] = round(time.monotonic()-t0, 3)
    save(args.tag)
    print("asset_test25", args.tag, "samples", len(D["frames"]), "failures", D["failures"],
          "manual review items", len(D["review"]), flush=True)
    if D["failures"]:
        raise RuntimeError(D["failures"][0])


if __name__ == "__main__":
    main()
