"""Build or verify the v2.4 armature on a frozen v2.3 character.

Only baking imports SciPy or reads private artwork. Both build and verification
use the checked-in v2.4 manifest. Neither path writes or updates a manifest.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile

import numpy as np
from PIL import Image, ImageDraw

if __package__:
    from . import build_onigiri_mc_rig as rig
else:
    import build_onigiri_mc_rig as rig

PROFILE = "v2.4"
VERSION = "2.4.0"
ATLAS = "armature.png"
MIC = "03_arm_R_mic.png"
REF = Path("artifacts/20261219_ref_pic")
PLATES = Path("artifacts/arm-repaint-v25-iso/plates")
# The archive includes the unused alternates as well as the actual bake inputs.
ARCHIVE = {
    "references": (REF, 13, r"Gemini_Generated_Image_[0-9a-f]{16}\.jpeg"),
    "plates": (PLATES, 11, r"iso_arm_[a-zA-Z_]+\.jpg"),
}
OBJECTS = {
    "prop_" + name: grip
    for grip, names in {
        "support": ("trophy", "golden_onigiri", "full_tea_cup", "feast_bowl_plain",
                    "feast_rice_chopsticks", "hana_onigiri_snack"),
        "thin": ("matsuri_fan",),
        "thick": ("glowstick_L", "glowstick_R", "cheer_glowstick", "party_popper"),
    }.items() for name in names
}
GRIPS = {"thin", "thick", "support", "mic"}
PAIRS = {"heart_hollow", "heart", "onigiri"}
LIGHTS = {"heart_light", "finger_heart_light", "mini_heart_light"}
# The renderer places these layers using their partner's transform.
REGISTERED_WITH = {"edge_L": "fold_L", "edge_R": "fold_R",
                   "loop_L": "prop_glowstick_L", "loop_R": "prop_glowstick_R"}
# These are public v2.3 part IDs and pose tags. The glowing heart reuses
# the hollow pair's span and has a separate light, not a fourth pair sprite.
POSE_TAGS = {
    "arm_L": "wave", "arm_L_idle": "idle", "arm_L_cheer": "cheer",
    "arm_L_thumbsup": "thumbsup", "arm_L_finger_heart": "finger_heart",
    "arm_L_mini_heart": "mini_heart",
    "arm_R": "mic", "arm_R_idle": "idle", "arm_R_cheer": "cheer",
    "arm_R_thumbsup": "thumbsup", "arm_R_wave": "wave", "arm_R_chopsticks": "chopsticks",
    "arm_both_heart": "both_heart", "arm_both_heart_hollow": "both_heart_hollow",
    "arm_both_heart_glow": "both_heart_glow", "arm_both_onigiri": "both_onigiri",
}
COMPONENTS = set(OBJECTS) | GRIPS | PAIRS | {name + "_front" for name in GRIPS} | {
    "wave", "idle", "cheer", "thumbsup", "finger_heart", "mini_heart",
    "fold_L", "fold_R", "mic_item", "chopsticks", "chopsticks_item", "chopsticks_front",
} | LIGHTS | set(REGISTERED_WITH)


def _json_sha(data):
    canonical = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _table(value, label):
    if not isinstance(value, dict):
        raise ValueError(f"Expected object for {label}")
    return value


def _rectangle(value, label, *, pixels=False):
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError(f"Invalid rectangle for {label}")
    for v in value:
        if pixels:
            rig._require_int(v, label, min_value=0)
        elif abs(rig._require_finite(v, label)) > 512:
            raise ValueError(f"Out of range model coordinates for {label}")
    if min(value[2:]) <= 0:
        raise ValueError(f"Non-positive size for {label}")
    return value


def _contains(rect, x, y):
    left, top, w, h = rect
    return left <= x < left + w and top <= y < top + h


def validate_model(model):
    """Check the public schema independently of both the pack and bake script."""
    model = _table(model, "armature")
    rig._require_int(model.get("schema"), "armature.schema", min_value=1, max_value=1)
    for field in ("revision", "registration"):
        if not isinstance(model.get(field), str) or not re.fullmatch("[0-9a-f]{16}", model[field]):
            raise ValueError("Invalid armature " + field)
    width, height = rig._dimensions(model, "width", "height", "armature")
    if width < 8 or max(width, height) > 4096:
        raise ValueError("Oversized armature")
    sprites = _table(model.get("sprites"), "sprites")
    if sprites.keys() != COMPONENTS:
        raise ValueError("Expected the 41 v2.4 armature components")
    occupied = []
    for name, entry in sprites.items():
        if not re.fullmatch("[a-z][A-Za-z_0-9]{0,47}", name) or (name.startswith("prop_") and name not in OBJECTS):
            raise ValueError("Invalid component name")
        uv = _rectangle(_table(entry, name).get("uv"), name + ".uv", pixels=True)
        x, y, w, h = uv
        if x + w > width or y + h > height:
            raise ValueError(f"{name} outside armature")
        if y == 0 and x < 8:
            raise ValueError(f"{name} overlaps the registration strip")
        if any(x < r and y < b and x + w > l and y + h > t for l, t, r, b in occupied):
            raise ValueError(f"{name} overlaps another component")
        occupied.append((x, y, x + w, y + h))
        rect = _rectangle(entry.get("rect"), name + ".rect")
        if name in OBJECTS and (rect[2:] != [w, h] or not _contains(rect, 0, 0)):
            raise ValueError(f"Invalid object registration for {name}")
        if name in LIGHTS and not _contains(rect, 0, 0):
            raise ValueError(f"Invalid light registration for {name}")
    for name, partner in REGISTERED_WITH.items():
        a, b = sprites[name], sprites[partner]
        if a["rect"] != b["rect"] or a["uv"][2:] != b["uv"][2:]:
            raise ValueError(f"Mismatched registration for {name} and {partner}")
    if model.get("objects") != OBJECTS:
        raise ValueError("Wrong hand-object mapping")
    grips = _table(model.get("grips"), "grips")
    if grips.keys() != GRIPS:
        raise ValueError("Unexpected grip names")
    for name, point in grips.items():
        x, y = rig._require_point(point, name + ".grip")
        if name not in sprites or max(abs(x), abs(y)) > 128 or not _contains(sprites[name]["rect"], x, y):
            raise ValueError(f"Grip outside palm for {name}")
    spans = _table(model.get("pairHalfSpan"), "pairHalfSpan")
    if spans.keys() != PAIRS:
        raise ValueError("Unexpected paired pose names")
    for name, span in spans.items():
        if name not in sprites or not 64 <= rig._require_finite(span, name + ".halfSpan") <= 128 or not all(
            _contains(sprites[name]["rect"], dx, 0) for dx in (-span, span)
        ):
            raise ValueError(f"Invalid cuff registration for {name}")
    return width, height


def validate_pixels(model, rgba):
    w, h = validate_model(model)
    if hashlib.sha256(rgba).hexdigest()[:16] != model["revision"]:
        raise ValueError("Armature RGBA revision mismatch")
    mark = bytes.fromhex(model["registration"])
    if rgba[:32] != bytes(c for v in mark for c in (v, v, v, 255)):
        raise ValueError("Armature registration strip mismatch")
    original = hashlib.sha256(bytes(32))
    original.update(memoryview(rgba)[32:])
    if original.hexdigest()[:16] != model["registration"]:
        raise ValueError("Armature registration does not match the unmarked atlas")
    image = np.frombuffer(rgba, np.uint8).reshape(h, w, 4)
    for name, component in model["sprites"].items():
        x, y, sw, sh = component["uv"]
        alpha = image[y:y + sh, x:x + sw, 3]
        if not alpha.any():
            raise ValueError(f"Empty armature component {name}")
        if name in OBJECTS:
            left, top, _, _ = component["rect"]
            ix, iy = int(-left), int(-top)
            if alpha[max(0, iy - 2):iy + 3, max(0, ix - 2):ix + 3].max() < 128:
                raise ValueError(f"Transparent object grip for {name}")
        if name in PAIRS:
            core = alpha[sh * 48 // 100:sh * 52 // 100 + 1, sw * 48 // 100:sw * 52 // 100 + 1]
            if name == "heart" and core.min() < 128:
                raise ValueError("Missing red heart")
            if name != "heart" and core.max() > 8:
                raise ValueError(f"Blocked central opening of {name}")
    return rig.png_rgba_digest((w, h), rgba)


def _hash_table(values, count, label, pattern):
    if len(_table(values, label)) != count or any(
        not re.fullmatch(pattern, k) or not isinstance(v, str) or not re.fullmatch("[a-f0-9]{64}", v)
        for k, v in values.items()
    ):
        raise ValueError(f"Expected {count} named SHA-256 entries in {label}")


def validate_manifest(doc):
    legacy, mode = rig._load_profile("v2.3")
    _table(doc, "v2.4 manifest")
    rig._require_int(doc.get("schema"), "manifest.schema", min_value=1, max_value=1)
    if (doc.get("profile"), doc.get("targetRigVersion"), doc.get("productDigestMode")) != (PROFILE, VERSION, mode):
        raise ValueError("Wrong v2.4 profile or digest mode")
    if doc.get("fallback") != {"profile": "v2.3", "manifestSha256": _json_sha(legacy)}:
        raise ValueError("Wrong v2.3 fallback manifest")
    if doc.get("sources") != legacy["sources"] or doc.get("geometry") != legacy["geometry"]:
        raise ValueError("Unexpected v2.3 source layers or geometry")
    expected = {meta["file"] for meta in legacy["armOverrides"].values()}
    if _table(doc.get("overrides"), "overrides").keys() != expected:
        raise ValueError("Wrong v2.3 arm override list")
    _hash_table(doc["overrides"], 15, "overrides", r"arm_[A-Za-z_]+\.png")
    inputs = {MIC: legacy["sources"][MIC]}
    for group, (_, count, pattern) in ARCHIVE.items():
        _hash_table(doc.get(group), count, group, pattern)
        inputs.update(doc[group])
    used = _table(doc.get("bakeInputs"), "bakeInputs")
    if (MIC not in used or not used.keys() & doc["references"].keys() or not used.keys() & doc["plates"].keys()
            or any(inputs.get(k) != v or k not in inputs for k, v in used.items())):
        raise ValueError("Wrong v2.4 bake inputs")
    _hash_table(doc.get("products"), 69, "products", r"(?:parts/)?[a-zA-Z0-9_]+\.(?:json|png)")
    if doc["products"].keys() != legacy["products"].keys() | {ATLAS}:
        raise ValueError("Expected v2.3 products and the companion atlas")
    for name, sha in legacy["products"].items():
        if name != "rig.json" and doc["products"][name] != sha:
            raise ValueError(f"Modified fallback product {name}")
    if doc["products"]["rig.json"] == legacy["products"]["rig.json"]:
        raise ValueError("Missing 2.4 rig metadata")
    validate_model(doc.get("armature"))


def load_manifest(path):
    doc = json.loads(rig._require_local_path(path, "v2.4 profile").read_text(encoding="utf-8"))
    validate_manifest(doc)
    return doc


def validate_pose_tags(parts):
    """Keep the public selector vocabulary separate from internal artwork."""
    if not isinstance(parts, list):
        raise ValueError("Expected rig parts for poseTag validation")
    seen = set()
    for part in parts:
        name = _table(part, "part").get("id")
        if not isinstance(name, str):
            raise ValueError("Invalid rig part ID")
        if name.startswith("arm_") or "poseTag" in part:
            if name in seen or name not in POSE_TAGS or part.get("poseTag") != POSE_TAGS[name]:
                raise ValueError(f"Unexpected arm poseTag for {name}")
            seen.add(name)
    if seen != POSE_TAGS.keys():
        raise ValueError("Expected all 16 arm poseTags")


def validate_fallback(spec, pack):
    legacy, _ = rig._load_profile("v2.3")
    model = _table(spec, "rig.json").get("armature")
    size = validate_model(model)
    if spec.get("version") != VERSION:
        raise ValueError("Expected 2.4.0 rig")
    validate_pose_tags(spec.get("parts"))
    fallback = {**spec, "version": "2.3.0"}
    del fallback["armature"]
    if _json_sha(fallback) != legacy["products"]["rig.json"]:
        raise ValueError("Armature must retain the complete v2.3 fallback rig")
    rig.validate_rig_invariants(fallback, pack, profile="v2.3")
    return fallback, model, size


def inspect_pack(target):
    """Verify everything except the two new fingerprints against frozen v2.3."""
    target = rig._require_local_path(target, "verify target").resolve(strict=True)
    legacy, mode = rig._load_profile("v2.3")
    fallback, model, size = validate_fallback(*rig._read_pack(target))
    folder = target / rig.PACK_REL
    parts = rig._require_local_path(folder / "parts", "parts")
    if ({p.name for p in folder.iterdir()} != {"parts", "avatar.png", "rig.json", ATLAS}
            or {p.name for p in parts.iterdir()} != {p["id"] + ".png" for p in fallback["parts"]}):
        raise ValueError("Unexpected files or incomplete public character pack")
    products = rig.product_fingerprints(target, mode=mode)
    atlas_sha = products.pop(ATLAS)
    rig.compare(legacy["products"], {**products, "rig.json": _json_sha(fallback)}, "v2.3 fallback")
    metrics = rig.validate_v23_arm_assets(target, fallback)
    _, _, rgba = rig.inspect_png_asset(folder / ATLAS, ATLAS, size)
    products[ATLAS] = validate_pixels(model, rgba)
    if products[ATLAS] != atlas_sha:
        raise ValueError("Atlas changed during verification")
    return products, model, metrics


def verify(target, manifest):
    products, model, metrics = inspect_pack(target)
    rig.compare(manifest["products"], products, "v2.4 character pack")
    if model != manifest["armature"]:
        raise ValueError("Armature registration differs from manifest")
    return {"profile": PROFILE, "verified": True, "products": products,
            "productDigestMode": rig.PRODUCT_DIGEST_RGBA, "parts": 65, "props": 15, "v23Metrics": metrics,
            "v24Metrics": {"revision": model["revision"], "registration": model["registration"],
                           "dimensions": [model["width"], model["height"]],
                           "components": len(model["sprites"]), "objects": len(model["objects"]),
                           "poseTags": dict(POSE_TAGS),
                           "pairedHalfSpans": model["pairHalfSpan"]}}

def private_inputs(source, arms=None):
    """Resolve a *single* archive. A backup cannot inherit missing plates from a checkout."""
    source = rig._require_local_path(source, "input root").resolve(strict=True)
    legacy, _ = rig._load_profile("v2.3")
    if arms is None:
        arms = source.parent / "v23_arms"
        if not rig._require_local_path(arms, "backup arms").exists():
            arms = source.parent / rig.DEFAULT_V23_ARMS_REL
    arms = rig._require_local_path(arms, "v2.3 arms").resolve(strict=True)
    overrides = rig.arm_override_files(arms, legacy["armOverrides"], profile="v2.3")
    tables = {"overrides": {p.name: rig.digest(p) for p, _ in overrides.values()}}
    layers = rig.input_files(source, legacy["sources"])
    for group, (relative, count, pattern) in ARCHIVE.items():
        folder = rig._require_local_path(source.parent / relative, group).resolve(strict=True)
        entries = {}
        for path in sorted(folder.iterdir()):
            if re.fullmatch(pattern, path.name):
                path = rig._require_local_path(path, group)
                if not path.is_file():
                    raise ValueError(f"Expected regular source {path.name}")
                entries[path.name] = rig.digest(path)
        _hash_table(entries, count, group, pattern)
        tables[group] = entries
    return arms, layers[MIC], tables


def bake(folder, root, mic):
    try:
        import scipy
        if __package__:
            from .onigiri_arm_atlas import ArmAtlas
        else:
            from onigiri_arm_atlas import ArmAtlas
    except ImportError as err:
        raise ValueError("v2.4 baking requires scripts/requirements-rig-v24.txt and onigiri_arm_atlas.py") from err
    art = ArmAtlas()
    image, model = art.bake(folder, root / REF, root / PLATES, mic)
    if image.mode != "RGBA" or image.size != validate_model(model):
        raise ValueError("Unexpected atlas format")
    validate_pixels(model, image.tobytes())
    return image, model, art.sources, scipy.__version__


def _copy_private_kit(root, backup, tables):
    for name in ("onigiri_rig_v24.py", "onigiri_arm_atlas.py", "requirements-rig-v24.txt",
                 rig.V24_PROFILE.name):
        source = rig._require_local_path(Path(__file__).with_name(name), "v2.4 kit file")
        shutil.copyfile(source, backup / "scripts" / name)
    for group, (relative, _, _) in ARCHIVE.items():
        (backup / relative).mkdir(parents=True)
        for name in tables[group]:
            source = rig._require_local_path(root / relative / name, group)
            shutil.copyfile(source, backup / relative / name)


def _qa(staging, image, model):
    # Both are offline diagnostics. Label the original contact sheet separately
    # so a human reviewer can distinguish it from a render with the armature.
    old = staging / "onigiri_mc_v23_8tile_qa.png"
    with Image.open(old) as im:
        labeled = Image.new("RGB", (im.width, im.height + 34), "#182231")
        labeled.paste(im, (0, 34))
    ImageDraw.Draw(labeled).text((12, 9), "v2.3  |  CLASSIC FALLBACK ONLY  |  OFFLINE PREVIEW", fill="white")
    labeled.save(staging / "v23_classic_fallback_qa.png")
    old.unlink()
    cols, tw, th = 5, 260, 220
    sheet = Image.new("RGB", (cols * tw, 34 + th * ((len(model["sprites"]) + cols - 1) // cols)), "#283445")
    pen = ImageDraw.Draw(sheet)
    pen.text((12, 9), "v2.4  |  COMPANION COMPONENTS  |  DEBUG ONLY  |  NO STAGE COMPOSITING", fill="white")
    for i, (name, meta) in enumerate(sorted(model["sprites"].items())):
        x, y, w, h = meta["uv"]
        thumb = image.crop((x, y, x + w, y + h))
        thumb.thumbnail((tw - 12, th - 32), Image.Resampling.LANCZOS)
        left, top = (i % cols) * tw, 34 + (i // cols) * th
        pen.rectangle((left + 2, top + 2, left + tw - 2, top + th - 2), fill="#738293")
        sheet.paste(thumb, (left + (tw - thumb.width) // 2, top + (th - thumb.height - 24) // 2), thumb)
        pen.text((left + 10, top + th - 20), f"{name}   {w} x {h}", fill="white")
    sheet.save(staging / "v24_companion_components_debug.png")


def build(manifest, source, output, reference, arms, *, backup_sources, qa):
    source = rig._require_local_path(source, "input root").resolve(strict=True)
    output = rig._require_local_path(output, "output")
    rig.validate_destination(output, source, reference, arm_overrides_dir=arms)
    arms, mic, tables = private_inputs(source, arms)
    roots = [arms, *(source.parent / rel for rel, _, _ in ARCHIVE.values())]
    if any(output.resolve().is_relative_to(p.resolve()) for p in roots):
        raise ValueError("Output must be outside private source directories")
    if backup_sources and any(p.name.casefold() == "public" and (p.parent / "package.json").is_file()
                              for p in output.parents):
        raise ValueError("Private backups must stay outside public web roots")
    for group, hashes in tables.items():
        rig.compare(manifest[group], hashes, "Private " + group)
    if reference:
        verify(reference, manifest)
    output.parent.mkdir(parents=True, exist_ok=True)
    # The nested v2.3 builder only publishes to a temporary directory. A failed
    # companion build must not leave a partial pack at the requested path.
    with tempfile.TemporaryDirectory(prefix=".onigiri-v24-", dir=output.parent) as temp:
        staging = Path(temp) / "verified"
        old = rig.build(source, staging, profile="v2.3", arm_overrides_dir=arms,
                        backup_sources=backup_sources, qa=qa)
        bake_root = source.parent
        if backup_sources:
            bake_root = staging / "private-backup"
            _copy_private_kit(source.parent, bake_root, tables)
            _, mic, copied = private_inputs(bake_root / "aimc")
            if copied != tables:
                raise ValueError("Private backup does not reproduce the input archive")
        folder = staging / rig.PACK_REL
        image, model, used, scipy_version = bake(folder, bake_root, mic)
        rig.compare(manifest["bakeInputs"], used, "Used atlas sources")
        if model != manifest["armature"]:
            raise ValueError("Atlas metadata differs from the accepted manifest")
        with (folder / ATLAS).open("xb") as stream:
            image.save(stream, format="PNG")
        current = folder / "rig.json"
        spec = json.loads(current.read_text(encoding="utf-8"))
        spec.update(version=VERSION, armature=model)
        current.write_text(json.dumps(spec, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                           encoding="utf-8", newline="\n")
        if qa:
            _qa(staging, image, model)
        report = verify(staging, manifest)
        if private_inputs(source, arms)[2] != tables:
            raise ValueError("Private source archive changed during rebuild")
        if backup_sources and private_inputs(bake_root / "aimc")[2] != tables:
            raise ValueError("Backup archive changed during rebuild")
        report.update(schema=1, fallback=manifest["fallback"], referenceChecked=bool(reference),
                      sources=old["sources"], geometry=old["geometry"], bakeInputs=used,
                      pngVerification=rig.PRODUCT_DIGEST_RGBA,
                      toolchain={**old["toolchain"], "scipy": scipy_version},
                      scriptSha256=old["scriptSha256"],
                      companionScripts={name: rig.digest(Path(__file__).with_name(name))
                                        for name in ("onigiri_arm_atlas.py", "onigiri_rig_v24.py")})
        receipt = staging / "verified-rig.json"
        receipt.unlink()
        rig.write_json(receipt, report)
        rig._publish_dir_exclusive(staging, output, "Expected a new isolated output directory")
    return report
