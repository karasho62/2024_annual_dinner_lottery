"""Register the eleven isolated Pass-2 plates to the GOLD body at native resolution."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_onigiri_mc_rig as rig_mod

GOLD = HERE.parent / "arm-repaint-v23/verified-v22-rollback"
FINAL = ROOT / rig_mod.DEFAULT_V23_ARMS_REL
SH_SUM_X = 639.5 + 225.9
# Plate origin on the rig, scale and vertical root correction in rig pixels.
# The correction falls to zero before the palm, preserving finger proportions.
SINGLES = {
    "arm_L": (576, 447, .238, -5),
    "arm_L_cheer": (553, 440, .253, -11),
    "arm_L_thumbsup": (575, 443, .216, 22),
    "arm_L_finger_heart": (560, 410, .282, -6),
    "arm_L_mini_heart": (564, 404, .249, 9),
    "arm_L_idle": (0, 547, .232, 0),
}
CHOP_ANGLE = 19
CHOP_ORIGIN = (139, 490)
CHOP_SCALE = .275
# Palm landmarks verified against the stage and raw hand-prop sweeps.
GRIPS = {"arm_L": [738., 532.], "arm_L_cheer": [726., 504.]}


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def suppress_spill(rgb):
    r, g, b = np.moveaxis(rgb, -1, 0)
    g[:] = np.minimum(g, np.maximum(r, b) + 10)
    b[:] = np.minimum(b, np.maximum(r, g) + 10)


def matte(path):
    """Use chroma for the trimap and project edge colors onto local B--F lines."""
    rgb = np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)
    corners = [rgb[y:y+48, x:x+48] for y in (0, len(rgb)-48)
               for x in (0, rgb.shape[1]-48)]
    bg = np.median(np.stack(corners), axis=(0, 1, 2))
    if np.max(abs(bg - (56, 104, 184))) > 12:
        raise ValueError(f"Unrecognized blue screen in {path}: {bg}")
    r, g, b = np.moveaxis(rgb, -1, 0)
    # Relative blue excess works on the red hearts as well as the charcoal.
    key = (b - .5 * (g + r)) / (bg[2] - .5 * (bg[1] + bg[0]))
    silhouette = key < .49
    core = ndi.minimum_filter(silhouette, 9)
    edge = ndi.maximum_filter(silhouette, 9) & ~core
    y, x = np.nonzero(edge)
    iy, ix = ndi.distance_transform_edt(~core, return_distances=False, return_indices=True)
    fg = rgb[iy[y, x], ix[y, x]]
    vector = fg - bg
    weight = np.sum((rgb[y, x] - bg) * vector, axis=1) / np.maximum(1, np.sum(vector**2, axis=1))
    # Bound the projection by chroma support at red/white and cuff junctions.
    support = np.clip(1 - key[y, x], 0, 1)
    a = np.clip(weight, support - .42, support + .42)
    alpha = core.astype(np.float32)
    alpha[y, x] = np.clip((a - .09) / .82, 0, 1)
    alpha = ndi.gaussian_filter(alpha, .72)
    # Regularize the unmixing toward nearby clean paint as coverage decreases.
    residual = rgb[y, x] - bg - a[:, None] * vector
    rgb[y, x] = fg + np.clip(residual, -12, 12) * np.clip(a[:, None], 0, 1)
    if "both" in path.name:
        # Match each sleeve to its own GOLD shoulder. Preserve the dark
        # cuff seam and the buttons below the shoulder, and lift glove shadows.
        x = np.arange(rgb.shape[1])[None, :]
        y = np.arange(rgb.shape[0])[:, None]
        material = smooth((365-np.minimum(x, 1344-x))/65) * smooth((480-y)/130)
        shoulder = np.where(x < 672, 41., 25.5)
        rgb += ((shoulder + .51*(rgb.mean(axis=2)-48) - rgb.mean(axis=2))*material)[..., None]
        glove = smooth((rgb.min(axis=2)-110)/48)*smooth((62-np.ptp(rgb, axis=2))/25)
        rgb += (glove * smooth((245-rgb.mean(axis=2))/53) * 12)[..., None]
    suppress_spill(rgb)
    rgba = np.dstack((rgb, alpha * 255)).round().clip(0, 255).astype(np.uint8)
    return Image.fromarray(rgba), bg.tolist()


def register(im, pid, mirror=False):
    """Inverse registration at full density. All transforms precede the one rig resize."""
    if pid == "arm_R_chopsticks":
        # Keep both sticks rigid and straight. Rotate about the sleeve cap.
        padded = Image.new("RGBA", (im.width, im.height+80))
        padded.paste(im, (0, 80))
        rotated = padded.rotate(CHOP_ANGLE, Image.Resampling.BICUBIC, center=(350, 272))
        return rotated, *CHOP_ORIGIN, CHOP_SCALE
    y, x = np.indices((im.height, im.width), dtype=np.float32)
    if pid in SINGLES:
        left, top, scale, dy = SINGLES[pid]
        if mirror:
            # Integer PNG bounds cannot carry the 0.4 px phase. Apply it
            # to the source grid before reflecting, never to a resized PNG.
            x += (SH_SUM_X-round(SH_SUM_X)) * im.width / round(im.width*scale)
        if pid == "arm_L_idle":
            # The hanging cuff moves outward below the elbow. Widen the hidden
            # side of the cap so the armpit remains filled down to the belly.
            left = 517
            drift = -16 * smooth((y-200)/270) + 28 * smooth((y-480)/155)
            y -= 42 * ((x-475)/100)**2 * smooth((270-y)/140)
            x = (x - drift/scale) * (scale/.279)
        else:
            y -= dy / scale * smooth((510-x)/290)
    else:
        left, top, scale = 120, 475, .465
        # Register the outer shoulders and wrists independently of the center.
        # Map each native column monotonically, preserving the real blue openings.
        d = np.abs(x - 673)
        chest = smooth((352-d)/176)
        sy = top + y * scale
        shoulder = 204 + (sy - 571)/.422
        if pid.endswith(("hollow", "onigiri")):
            # Room between the knot and first button narrows at the center.
            # Anchor the finger arch to the knot and the thumbs below button two.
            # Fit the upper contour around the underside of the bow tie.
            u = np.minimum(125, np.abs(x-658))
            x += 12*smooth((250-d)/155)*smooth((709-sy)/46)
            middle = smooth((81-u)/55)
            if pid.endswith("hollow"):
                lower = smooth((142-d)/126)
                knots = [0, 263, 385, 501, 568, 756]
                rows = [475, 648-16*middle, 669-25.5*middle, 696+24*lower, 749, 826]
            else:
                x += 3*smooth((200-d)/100)*smooth((710-sy)/50)
                lower = smooth((132-u)/108)
                knots = [0, 196, 350, 503, 563, 756]
                rows = [475, 631+.12*u, 645+.37*np.maximum(u-18,0), 712+1*lower, 741, 826]
            center = np.zeros_like(sy)
            for lo, hi, start, end in zip(knots, knots[1:], rows, rows[1:]):
                center += (hi-lo) * np.clip((sy-start)/(end-start), 0, 1)
        else:
            center = 268 + (sy - 646)/.345
        y = (shoulder + chest * (center-shoulder)).astype(np.float32)
    pm = np.asarray(im.convert("RGBa"))
    mapped = np.stack([ndi.map_coordinates(ch, (y, x), order=1)
                       for ch in np.moveaxis(pm, -1, 0)], axis=2)
    return Image.frombytes("RGBa", im.size, mapped.tobytes()).convert("RGBA"), left, top, scale


def downsample(im, left, top, scale):
    size = tuple(round(s * scale) for s in im.size)
    pixels = np.array(rig_mod.resize_lanczos(im, size))
    alpha = pixels[:, :, 3]
    # Remove separated Lanczos sidelobes and recover quantized low-alpha colors.
    alpha[alpha < 10] = 0
    # In the fully painted interior, suppress the negative Lanczos lobe
    # immediately inside high-contrast edges (especially narrow wood).
    interior = (ndi.minimum_filter(alpha, 3) > 100) & (alpha > 220)
    alpha[interior] = 255
    edge = (alpha > 0) & (alpha < 96)
    iy, ix = ndi.distance_transform_edt(alpha < 160, return_distances=False, return_indices=True)
    pixels[edge, :3] = pixels[iy[edge], ix[edge], :3]
    rgb = pixels[:, :, :3].astype(np.int16)
    suppress_spill(rgb)
    pixels[:, :, :3] = rgb
    pixels[alpha == 0] = 0
    im = Image.fromarray(pixels)
    x0, y0, x1, y1 = im.getbbox()
    pad = rig_mod.PART_PAD
    return im.crop((x0-pad, y0-pad, x1+pad, y1+pad)), left+x0-pad, top+y0-pad


def extract():
    plates, arms = {}, {}
    mirrors = {l: r for _, l, r in rig_mod.V22_PAIR_ARMS}
    for pid in [*SINGLES, "arm_R_chopsticks", *rig_mod.V23_PAIRED_BOTH_ARMS]:
        path = HERE / "plates" / ("iso_" + ("arm_L_wave" if pid == "arm_L" else pid) + ".jpg")
        im, bg = matte(path)
        plates[path.name] = {"size": im.size, "backgroundRGB": bg}
        part, x, y = downsample(*register(im, pid))
        arms[pid] = part, x, y
        if pid in mirrors:
            part, x, y = downsample(*register(im, pid, mirror=True))
            arms[mirrors[pid]] = (part.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
                                  round(SH_SUM_X - x - part.width), y)
    return arms, plates


def wood_stats(alpha):
    # Native centers between the rounded caps. Evaluate all crossed rig
    # pixels at source density, including the pinch and rice intersections.
    angle = np.deg2rad(CHOP_ANGLE)
    c, s = np.cos(angle), np.sin(angle)
    result = []
    for x0, y0, x1, y1 in ((190, 438, 927, 196), (212, 459, 940, 315)):
        x = np.arange(x0, x1+1)
        y = y0 + (x-x0)*(y1-y0)/(x1-x0)
        u = np.floor((350+c*(x-350)+s*(y-192))*round(1152*CHOP_SCALE)/1152 + CHOP_ORIGIN[0]).astype(int)
        v = np.floor((272-s*(x-350)+c*(y-192))*round(944*CHOP_SCALE)/944 + CHOP_ORIGIN[1]).astype(int)
        samples = alpha[v, u]
        result.append({"nativeLine": [x0, y0, x1, y1], "samples": len(x),
                       "minAlpha": int(samples.min()), "opaqueFrac": float(np.mean(samples >= 250))})
    return result


def on_canvas(im, x, y):
    canvas = Image.new("RGBA", (rig_mod.CANVAS_W, rig_mod.CANVAS_H))
    canvas.paste(im, (x, y))
    return canvas


def audit(arms, body, info):
    # 3.5x detail tiles for the 370% inspection, composed at rig resolution.
    tiles = []
    def tile(pid, box, backdrop):
        layer = on_canvas(*arms[pid]).crop(box)
        if backdrop == "GOLD":
            base = body.crop(box)
            layer = (Image.alpha_composite(layer, base) if pid in rig_mod.V23_REAR_SINGLES
                     else Image.alpha_composite(base, layer))
        if backdrop == "checker":
            y, x = np.indices((layer.height, layer.width))
            bg = Image.fromarray(np.uint8(185+52*((x//10+y//10)%2))).convert("RGB")
        else:
            bg = Image.new("RGB", layer.size, {"white": "white", "navy": "#181C26"}.get(backdrop, "#9DA8BB"))
        bg.paste(layer, mask=layer)
        label = f"{pid}    /    {backdrop}    /    z {info[pid]['zIndex']}"
        tiles.append((label, bg.resize(tuple(round(t*3.5) for t in bg.size), Image.Resampling.BICUBIC)))

    rows = []
    for pid, box, backgrounds in [
        ("arm_L_mini_heart", (630, 432, 804, 628), ("white", "navy", "checker")),
        ("arm_L_finger_heart", (625, 430, 807, 626), ("white", "navy")),
        ("arm_R_chopsticks", (164, 494, 426, 738), ("GOLD", "white", "navy")),
        ("arm_L_idle", (558, 536, 750, 784), ("GOLD",)),
        ("arm_R_idle", (114, 536, 306, 784), ("GOLD",)),
    ]:
        for bg in backgrounds:
            tile(pid, box, bg)
    rows.extend([tiles[:3], tiles[3:5]+tiles[8:10], tiles[5:8]])
    for pid in rig_mod.V23_PAIRED_BOTH_ARMS:
        tile(pid, (162, 523, 702, 775), "GOLD")
        rows.append([tiles[-1]])
    width = max(sum(im.width+22 for _, im in row) for row in rows)
    height = sum(max(im.height for _, im in row)+68 for row in rows)
    sheet = Image.new("RGB", (width+20, height+92), "#121927")
    draw = ImageDraw.Draw(sheet)
    draw.text((30, 22), "V25   /   370% AUDIT      |      Pass-2 isolated plates     /     3.5x details     /     GOLD body",
              font=ImageFont.load_default(size=34), fill="#F4CB80")
    y = 84
    for row in rows:
        x = (sheet.width-sum(im.width+22 for _, im in row))//2
        for label, im in row:
            draw.text((x+11, y), label, font=ImageFont.load_default(size=24), fill="#E0E8F4")
            sheet.paste(im, (x+11, y+36))
            x += im.width+22
        y += max(im.height for _, im in row)+68
    sheet.save(FINAL / "qa_v23_370zoom_audit.png")


def generate(sync_manifest):
    arms, plates = extract()
    manifest = json.loads(rig_mod.V23_PROFILE.read_text(encoding="utf-8"))
    overrides = {}
    grips = dict(GRIPS)
    for _, left, right in rig_mod.V22_PAIR_ARMS:
        if left in grips:
            gx, gy = grips[left]
            grips[right] = [round(SH_SUM_X-gx, 1), gy]
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        stage = Path(tmp)
        for pid, (im, x, y) in arms.items():
            meta = {"file": f"{pid}.png", "bounds": dict(x=x, y=y, w=im.width, h=im.height),
                    "pivot": manifest["geometry"]["pivots"][pid],
                    "zIndex": rig_mod.V23_EXPECTED_Z_INDEX[pid],
                    "rgbaSha256": rig_mod.png_rgba_digest(im.size, im.tobytes())}
            if pid in grips:
                meta["gripAnchor"] = grips[pid]
            im.save(stage / meta["file"])
            overrides[pid] = meta
        entries = rig_mod.arm_override_files(stage, overrides, profile="v2.3")
        sources = rig_mod.input_files(ROOT / "aimc", manifest["sources"])
        geometry = rig_mod.build_layers(sources, stage, False, profile_name="v2.3", arm_overrides=entries)
        if json.loads(json.dumps(geometry)) != manifest["geometry"]:
            raise ValueError("GOLD geometry changed")
        rig, pack = rig_mod._read_pack(stage)
        rig_mod.validate_rig_invariants(rig, pack, profile="v2.3")
        metrics = rig_mod.validate_v23_arm_assets(stage, rig)
        products = rig_mod.product_fingerprints(stage, mode=rig_mod.PRODUCT_DIGEST_RGBA)
        # Do not repin unrelated products, even on another Pillow build.
        baseline = json.loads(rig_mod.V22_PROFILE.read_text(encoding="utf-8"))["products"]
        changed = {"rig.json", "avatar.png"} | {f"parts/{pid}.png" for pid in overrides}
        if products.keys() != baseline.keys() or any(products[k] != baseline[k] for k in products.keys()-changed):
            raise ValueError("Unrelated products differ from GOLD")
    if max(metrics["semiAlphaFrac"].values()) >= .06:
        raise ValueError("Excessive edge coverage")
    if not all(40 <= depth <= 65 for depth in metrics["socketOverlapPx"].values()):
        raise ValueError("Rear sleeve depth outside the 40-65 px target")
    body_meta = next(p for p in rig["parts"] if p["id"] == "face_base")["bounds"]
    body = on_canvas(Image.open(GOLD / rig_mod.PACK_REL / "parts/face_base.png"),
                     body_meta["x"], body_meta["y"])
    info = {}
    for pid, meta in overrides.items():
        info[pid] = {**meta, **{k: v[pid] for k, v in metrics.items() if pid in v and k != "zIndices"}}
        canvas = np.asarray(on_canvas(*arms[pid]))
        if pid == "arm_R_chopsticks":
            lines = wood_stats(canvas[:, :, 3])
            info[pid]["woodCenterlines"] = lines
            info[pid]["woodCoreOpaqueFrac"] = min(line["opaqueFrac"] for line in lines)
            if info[pid]["woodCoreOpaqueFrac"] != 1:
                raise ValueError(lines)
        if pid in rig_mod.V23_PAIRED_BOTH_ARMS:
            worn = np.asarray(Image.alpha_composite(body, Image.fromarray(canvas)))
            contrast = {}
            for side, patch in (("R", worn[585:620, 208:244]), ("L", worn[582:610, 569:630])):
                luma = patch[:, :, :3] @ [.2126, .7152, .0722]
                contrast[side] = {"meanY": float(luma.mean()),
                                  "p95MinusP5": float(np.ptp(np.percentile(luma, [5, 95])))}
            info[pid]["sleeveContrast"] = contrast
    report = dict(plates=plates, arms=info, gripAnchors=grips, pairSymmetry=metrics["pairSymmetry"])
    import platform
    import PIL
    manifest["toolchain"].update(python=platform.python_version(), Pillow=PIL.__version__, numpy=np.__version__)
    manifest.update(armOverrides=overrides, products=products, gripAnchors=grips,
                    reachEnvelopes=rig_mod.V23_REACH_ENVELOPES,
                    notes="v25 supersampled Nano Banana Pass-2 isolates registered to the full-body poses. "
                          "Rear sleeves at z12/13, GOLD body and mic at 14/15, chopsticks at 16 and "
                          "arm-only paired gestures at 17-19. Badge visibility follows natural occlusion.")
    manifest["symmetryThresholds"].update(maxIdleHeightPx=218, minSocketOverlapPx=30,
                                           maxSemiAlphaFracExclusive=.08, maxBlueLeakPx=0)
    rig_mod._validate_manifest_consistency("v2.3", manifest)
    FINAL.mkdir(exist_ok=True)
    for pid, (im, _, _) in arms.items():
        im.save(FINAL / overrides[pid]["file"])
    audit(arms, body, info)
    def write(path, data):
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)+"\n",
                        encoding="utf-8", newline="\n")
    write(HERE / "extraction_report.json", report)
    if sync_manifest:
        write(rig_mod.V23_PROFILE, manifest)
    print(f"Validated {len(arms)} overrides and {len(products)} products")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sync-manifest", action="store_true", help="Repin the validated v2.3 candidate")
    generate(parser.parse_args().sync_manifest)
