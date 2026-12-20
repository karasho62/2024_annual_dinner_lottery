"""Onigiri arm plate registration. No network, no model downloads.

Coordinates before registration are in the unmodified plates. One model unit is
one pixel of the original 864 x 1152 stage. A bracelet, glove and all its grip
layers are rigid in the renderer. The black cloth alone changes length.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

# Native gold-band centre, direction along the sleeve, model units per source
# pixel. Wave reproduces the 0.238 registration of the v2.3 master. Resting
# hands use the non-stretched source; no horizontal skew or chest/bow warp.
@dataclass(frozen=True)
class Plate:
    source: str
    x: float
    y: float
    angle: float
    scale: float


SINGLES = {
    "wave": Plate("iso_arm_L_wave", 517, 566, -36.9, .238),
    "idle": Plate("iso_arm_L_idle", 589, 574, 80.8, .257),
    "cheer": Plate("iso_arm_L_cheer", 611, 477, -47.2, .233),
    "thumbsup": Plate("iso_arm_L_thumbsup", 593, 581, -16.1, .217),
    "finger_heart": Plate("iso_arm_L_finger_heart", 526, 577, -36.1, .266),
    "mini_heart": Plate("iso_arm_L_mini_heart", 543, 661, -28.3, .262),
    "chopsticks": Plate("iso_arm_R_chopsticks", 341, 592, -45, .249),
    "thin": Plate("ad2a1caae13b67c7", 1084, 1217, -41.8, .152),
    "thick": Plate("54659382681bc90f", 1083, 1198, -33.5, .126),
    "support": Plate("2cca3e9e20ad780b", 852, 1310, -39.1, .129),
}
# Both cuffs of one pose have one rigid transform. x is the leftmost band
# centre (viewer's left); the central line preserves the actual fingertip join.
PAIRS = {
    "heart_hollow": (Plate("377726d062f542bf", 486, 1198, -1.4, .1765), 1024),
    "onigiri": (Plate("8429eaf2031d192e", 603, 921, 4.9, .110), 1508),
    "heart": (Plate("b72ddca796fd5507", 531, 1264, 15.2, .204), 1024),
}
GLOW = "3e207bcb96a6cfbe"
MIC = "03_arm_R_mic.png"
MAX_DENSITY = 3.0
ATLAS_WIDTH = 2048
# Model coordinates in the original public item textures. A grip pins a
# physical point inside opaque material (excludes transparent steam & sparkles).
PROPS = {
    "golden_onigiri": ("support", 77, 140),
    "trophy": ("support", 78.5, 150),
    "feast_rice_chopsticks": ("support", 75.5, 167),
    "hana_onigiri_snack": ("support", 77, 145),
    "full_tea_cup": ("support", 57, 151),
    "feast_bowl_plain": ("support", 72, 171),
    "matsuri_fan": ("thin", 77, 121),
    "party_popper": ("thick", 42, 139),
    "glowstick_L": ("thick", 37, 121),
    "glowstick_R": ("thick", 52, 123),
    "cheer_glowstick": ("thick", 76, 108),
}


def step(t):
    v = np.clip(t, 0., 1.)
    return v*v*(3.-2.*v)


def raster(rgb, alpha):
    result = np.empty((*alpha.shape, 4), np.uint8)
    result[:, :, :3] = np.clip(np.rint(rgb), 0, 255)
    result[:, :, 3] = np.clip(np.rint(alpha*255.), 0, 255)
    result[result[:, :, 3] < 2] = 0
    return Image.fromarray(result)


def matte(path: Path):
    """Blue-key with a locally estimated opaque colour, in native pixels."""
    with Image.open(path) as im:
        if im.size not in ((2048, 2048), (3024, 1344), (1024, 1024), (1152, 864)):
            raise ValueError(f"Unknown plate dimensions for {path.name}")
        rgb = np.array(im.convert("RGB"), np.float32)
    corners = [rgb[y:y+48, x:x+48] for y in (0, len(rgb)-48)
               for x in (0, rgb.shape[1]-48)]
    bg = np.median(np.stack(corners), axis=(0, 1, 2))
    if np.max(abs(bg - (56, 102, 180))) > 18:
        raise ValueError(f"Unknown backing colour for {path.name}")
    r, g, b = np.moveaxis(rgb, -1, 0)
    key = (b-.5*(g+r))/(bg[2]-.5*(bg[1]+bg[0]))
    obj = key < .49
    core = nd.minimum_filter(obj, 9)
    edge = nd.maximum_filter(obj, 9) & ~core
    y, x = np.nonzero(edge)
    iy, ix = nd.distance_transform_edt(~core, return_distances=False, return_indices=True)
    fg = rgb[iy[y, x], ix[y, x]]
    vector = fg-bg
    weight = np.sum((rgb[y, x]-bg)*vector, axis=1)/np.maximum(1, np.sum(vector**2, axis=1))
    support = np.clip(1-key[y, x], 0., 1.)
    a = np.clip(weight, support-.42, support+.42)
    alpha = core.astype(np.float32, copy=False)
    alpha[y, x] = np.clip((a-.09)/.82, 0., 1.)
    alpha = nd.gaussian_filter(alpha, .72)
    residual = rgb[y, x]-bg-a[:, None]*vector
    rgb[y, x] = fg + np.clip(residual, -12, 12)*np.clip(a[:, None], 0., 1.)
    # Suppress only the blue/green excess. Red hearts and gold retain hue.
    g[:] = np.minimum(g, np.maximum(r, b)+7)
    b[:] = np.minimum(b, np.maximum(r, g)+7)
    return rgb, alpha


def polygon(size, points, blur=1.25):
    im = Image.new("L", (size[1], size[0]), 0)
    ImageDraw.Draw(im).polygon(points, 255)
    return nd.gaussian_filter(np.asarray(im, np.float32)/255, blur)


def plane(shape):
    return np.ogrid[:shape[0], :shape[1]]


def sleeve_cut(rgb, alpha, plate, centre=None):
    """Cut only the free cloth, retain the undercut and contact under gold."""
    y, x = plane(alpha.shape)
    ang = np.deg2rad(plate.angle)
    u = x if centre is None else centre-np.abs(x-centre)
    t = ((u-plate.x)*np.cos(ang)+(y-plate.y)*np.sin(ang))*plate.scale
    across = (-(u-plate.x)*np.sin(ang)+(y-plate.y)*np.cos(ang))*plate.scale
    bright = (rgb[..., 0] > 92) | (rgb[..., 1] > 86)
    # A small feather in already opaque black wool, well under the cuff.
    edge = step((t+20.)/11.)*step((36.-abs(across))/5.)
    cloth = np.maximum(edge, step((t+10.)/8.))
    preserve = bright & (t>-13.) & ((rgb[..., 0]-rgb[..., 2] > 21) | (rgb[..., 1]>113))
    keep = np.where(preserve, 1., cloth)
    keep *= np.maximum(preserve, step((t+16.)/7.)*step((32.-abs(across))/3.))
    keep *= np.where((t<0)&~preserve, step((t+13.)/9.)*step((32.-abs(across))/6.),1.)
    # Trim a floating shoulder above the tips in the bent forearm plate.
    if plate.source.endswith("chopsticks"):
        # Trace the complete metal ellipse before gradually cutting the cloth.
        # A rectangular cut across the dark side of the ring leaves a notch.
        r, g, b = np.moveaxis(rgb, -1, 0)
        gold = (r-b>17) & (r>73) & (x>220) & (x<536) & (y>453)
        glove = (r>123) & (np.ptp(rgb, axis=2)<38) & (x>280)
        rods = ((r-b>25) & (y<512.-.19*x) & (x>171)) | (x>681)
        edge = nd.distance_transform_edt(~(gold | glove))
        fade = step((33.-edge)/28.) * step((y-443.)/38.)*step((x-278.)/55.+(y-497.)/54.)
        keep = np.maximum(fade, nd.gaussian_filter((rods|glove).astype(np.float32), .65))
    if centre is not None:
        keep *= step((u-plate.x+16./plate.scale)*plate.scale/9.)
    return (alpha*keep).astype(np.float32)


def add_support(a, rgb, alpha, plate):
    y, x = plane(alpha.shape)
    r, g, b = np.moveaxis(rgb, -1, 0)
    # Discard the dummy dais. A rounded palm-side contact fills the hidden
    # sliver between rear fingers; the actual item is drawn above that surface.
    wood = (x > 963) & (y < 919) & (r-b > 24) & (r-g > 12)
    fingers = alpha*(1.-nd.gaussian_filter(nd.maximum_filter(wood, 5).astype(np.float32), 1.15))
    # Fit the thumb using its visible outer arc above and below the dais.
    # The hidden lip is 17 source pixels wide at the deepest point.
    thumb = np.interp(y,[730,742,752,764,781,795,820,846,869,893,906],
                       [973,981,986,991,995,997,1000,1003,1009,1020,1034])
    edge = np.minimum(816.+.0046*(x-1577.)**2,803.+.007*(x-1662.)**2)
    fingers *= np.where(x<1060,1.,np.where(x<1475,step((y-837.)/6.),step((y-edge+3.)/5.)))
    fingers *= 1.-step((r-b-11.)/7.)*((y<897)&(x>1000))
    region = (x>938)&(x<1062)&(y<885)
    pad = step((thumb-x)/4.)
    tone = 174.+45.*step((thumb-x)/56.)-14.*step((y-795.)/70.)
    fill = np.stack((tone+5.,tone+2.,tone),axis=2)
    amt = step((x-933.)/44.)*step((y-739.)/28.)*step((888.-y)/37.)*region
    rgb = rgb*(1.-amt[...,None])+fill*amt[...,None]
    fill_top = step((y-741.)/12.)*step((882.-y)/29.)*region
    fingers = fingers*(1.-fill_top)+pad*fill_top
    # The other end of the dais hides the tip of the far finger.
    outer = step((y-edge+2.)/4.)*step((x-1587.)/34.)*step((1664.-x)/17.)*step((869.-y)/16.)
    amt = outer*step((.97-fingers)/.45)
    skin = rgb[np.minimum(y+30, len(rgb)-1),x]
    neutral = (np.ptp(skin,axis=2)<29)&(skin[...,1]>106)
    rgb = rgb*(1.-amt[...,None])+np.where(neutral[...,None],skin,199.)*amt[...,None]
    fingers = np.maximum(fingers,outer)
    # Complete the far finger's contour with its own untouched underside.
    contour = step((y-802.0-.0062*(x-1660.)**2)/4.)
    ridge = step((x-1608.)/26.)*step((1700.-x)/28.)*step((863.-y)/19.)
    fingers = fingers*(1.-ridge) + contour*ridge
    line = np.maximum(0., y-803.-.004*(x-1664.)**2)
    tone = 191.+16.*np.exp(-((line-14.)/21.)**2) - 24.*step((line-12.)/45.)-22.*step((1651.-x)/24.)
    blend = (ridge*contour)[...,None]
    rgb = rgb*(1.-blend)+np.stack((tone+4,tone+1,tone),axis=2)*blend
    palm = step((1.-((x-1298)/227.)**2-((y-972)/92.)**2)*21.)
    color = 183.+38.*step((y-893.)/128.)-16.*step((x-1330.)/225.)
    patch = np.stack((color+3, color, color-2), axis=2)
    back = np.where(((palm > 0.) & (fingers < .65))[..., None], patch, rgb)
    a.put("support", back, np.maximum(fingers, palm), plate)
    # Near finger pads curl over the physical base. Index and little finger
    # fall behind the tray, and do not cover the front of the cup.
    front = polygon(alpha.shape, [(1207,829),(1270,826),(1316,863),(1353,912),
                                  (1390,994),(1410,1030),(1330,1140),(1242,991),(1205,943)])
    a.put("support_front", rgb, fingers*front, plate)
    a.grip["support"] = [round((1312-plate.x)*plate.scale, 4), round((899-plate.y)*plate.scale, 4)]


def add_grip(a, key, rgb, alpha, plate):
    """Recover a continuous palm in the dowel hole, retaining the painted pads."""
    y, x = plane(alpha.shape)
    r, g, b = np.moveaxis(rgb, -1, 0)
    thin = key == "thin"
    cx, cy, slope, half = (1283, 914, .264, 32) if thin else (1411, 924, .174, 55)
    axis = cx+(y-cy)*slope
    offset = x-axis
    wood = (abs(offset)<half+14) & (r-b>25) & (r-g>9) & (y<1450)
    # The sleeve and the far pinky were split by a temporary wooden cylinder.
    # Trace the palm's real lower contour across that gap, not across the cuff.
    low = 1206.-.38*(x-1312) if thin else 1257.-.43*(x-1410)
    top = 799.-.86*(x-1199) if thin else 711.-.75*(x-1303)
    mx = 1002 if thin else 1110
    blank = (abs(offset)<half+6)&((y>low-18.)|(y<top))
    blocked = nd.maximum_filter(wood, 5) | blank
    w = nd.gaussian_filter(blocked.astype(np.float32), 1.4)
    palm_outline = step((low-y)/4.)*step((y-top+6.)/4.)
    # Continue the underlying warm ivory gradient, including the contact
    # shadow under the last fingertip and the dark underside of the palm.
    u = step((offset+half+7)/(2*half+14))
    left = np.clip(np.rint(axis-half-8).astype(int), 0, alpha.shape[1]-1)
    far = np.clip(np.rint(axis+half+8).astype(int), 0, alpha.shape[1]-1)
    yl = np.minimum(y,1208 if thin else 1253)
    yr = np.minimum(y,1160 if thin else 1198)
    paint = rgb[yl, left]*(1.-u[...,None])+rgb[yr,far]*u[...,None]
    shade = 183. + 30.*step((y-mx)/90.) - 29.*step((y-low+75.)/75.)
    continuation = np.stack([shade+3.,shade,shade-2.],axis=2)
    clean = (np.ptp(paint,axis=2)<32.) & (paint[...,0]>118.)
    paint = np.where(clean[...,None], paint, continuation)
    top_pad = step((y-top)/24.)
    paint = np.where((y<mx)[...,None], 228.+top_pad[...,None]*5., paint)
    # Under the flexed fingertips the original post no longer casts a
    # white vertical strip. Feather the reflected shadow into the palm.
    cast = 1.-step((y-(1015 if thin else 1104))/82.)
    under = (174.-56.*cast+30.*step((-offset+half)/82.))-31.*step((y-low+46.)/46.)
    light = np.stack((under+6.,under+2.,under),axis=2)
    curtain = step((y-896.)/52.)*step((offset+half+13.)/42.)
    paint = paint*(1.-curtain[...,None])+light*curtain[...,None]
    ink = rgb*(1.-w[...,None])+paint*w[...,None]
    opaque = (alpha*(1.-w)+palm_outline*w)
    opaque *= (y > (692 if thin else 579)) * ((y < 1290) | (abs(offset)>half+7))
    # An explicit rounded fill joins the far side of the holder to the
    # outer hand contour when removing the test post exposes the backdrop.
    opaque *= np.where((y>mx)&(abs(offset)<half+9),palm_outline,1.)
    a.put(key, ink, opaque, plate)
    if thin:
        path = [(990,716),(1505,597),(1600,1040),(1480,1146),(1365,1101),
                (1333,1065),(1321,1030),(1285,1011),(1238,975),(1140,992),(1020,975)]
    else:
        path = [(1040,663),(1640,525),(1720,1020),(1525,1159),(1410,1117),
                (1372,1084),(1374,1013),(1298,989),(1230,953),(1080,907)]
    front = polygon(alpha.shape, path, 3.2)
    a.put(key+"_front", ink, opaque*front, plate)
    a.grip[key] = [round((cx-plate.x)*plate.scale, 4), round((cy-plate.y)*plate.scale, 4)]


def add_chopsticks(a, rgb, alpha, plate):
    y, x = plane(alpha.shape)
    r, g, b = np.moveaxis(rgb, -1, 0)
    # Keep only the real wood and rice, using the blue-key coverage at
    # outer edges. Restore the two occluded cores from their visible shaft
    # cross sections. The thumb is behind both, the index is in front.
    material = (r-b>24) & (g-b>5) & (y<512.-.19*x) & (x>171)
    obj = material | (x>681)
    wood = nd.gaussian_filter(obj.astype(np.float32), .66)
    color = rgb.copy()
    solid = alpha*wood
    for axis, slope, half in ((368.,-.321,15.),(409.,-.18,15.)):
        dy = y-(axis+(x-425.)*slope)
        patch = step((half-np.abs(dy))/1.45)*step((x-302.)/22.)*step((587.-x)/18.)
        ky = np.rint(axis+165.*slope+np.clip(dy,-11,11)).astype(int)
        # Interpolate luminance along the shaft, not across the fingertips.
        repl = rgb[ky,590]
        amt = patch*(1.-wood)
        color = color*(1.-amt[...,None])+repl*amt[...,None]
        solid = np.maximum(solid,patch)
    top = polygon(alpha.shape, [(270,483),(359,425),(425,363),(490,329),(535,311),
                                (568,313),(592,318),(604,353),(588,379),(567,399),
                                (591,404),(637,439),(617,514),(485,619),(330,641)])
    cover = (1.-wood)*alpha
    cover *= np.where(y<460., step((x-327.)/22.),1.)
    a.put("chopsticks", rgb, cover, plate)
    a.put("chopsticks_item", color, solid, plate)
    a.put("chopsticks_front", rgb, cover*top, plate)


def add_bent_cloth(a, rgb, alpha):
    """Register real folds, edge lighting and buttons from both sides of 8429.

    Only the black material is extended. Columns are strictly monotone from
    shoulder to cuff. One shared rest width, independent R/L surface colours.
    """
    from scipy.interpolate import PchipInterpolator
    px = [-59,-48,-42,-27,-12,0,22,48,62,77,94,103,119]
    ux = [  0, 46, 81,161,221,252,288,321,366,425,478,497,535]
    x, y = np.meshgrid(np.arange(-59.,119.,.33333333333333337),
                       np.arange(-45.,105.,.33333333333333337))
    sx = PchipInterpolator(px, ux)(x)
    crest = np.interp(x, [-59,-40,-20,0,20,45,75,103,119],
                      [   7,  3,  4,8,13,19,24, 25, 25])
    hem = np.interp(x, [-59,-40,-20,0,20,45,75,103,119],
                    [  65, 63, 68,76,82,87,88, 83, 82])
    # Preserve the volume of the outer elbow and taper into the bracelet.
    bottom = np.interp(x, [-59,-40,-20,0,20,45,75,103,119],
                       [1000,1000,1020,1040,1065,1085,1125,1155,1169])
    sy = 551. + (y-crest)*np.where(y<crest, 7.5, (bottom-551.)/(hem-crest))
    yk = [575,648,665,710,760,810,860,910,960,1010,1060,1110,1160,1225]
    # Stop sampling before the existing gold ring. The last clean fabric
    # extends a little underneath the new wrist, avoiding gold-on-gold seams.
    stop = np.interp(sy, yk, [529,610,620,564,530,507,494,485,482,484,494,513,549,610])
    sx = np.minimum(sx, stop)
    for sign, key in [(1, "fold_R"), (-1, "fold_L")]:
        u = sx if sign > 0 else rgb.shape[1]-1-sx
        uv = np.array([sy, u], dtype=np.float32)
        coverage = nd.map_coordinates(alpha, uv, order=1)
        cloth = np.stack([nd.map_coordinates(rgb[..., i], uv, order=1) for i in range(3)],axis=2)
        # A subtle localized lift in the shadow side preserves the weave.
        if sign < 0:
            cloth = (cloth*.80 + np.array([2.1,2.8,5.2],np.float32))
        else:
            cloth = cloth*.83 + np.array([5.,5.,5.],np.float32)
        coverage *= step((116.-x)/8.)*step((104.-y)/6.)
        bounds = (-59.,-45.,178.,150.)
        a.store(key, raster(cloth, coverage), bounds)
        # One scalar distance field for the transitional surface. The full
        # sleeve returns to its original material and alpha at rest.
        inside = coverage >= .5
        signed = (nd.distance_transform_edt(~inside)-nd.distance_transform_edt(inside))
        signed = (signed-.5*np.sign(signed))/3.
        level = np.uint8(np.clip(np.rint(128.+signed*2.), 0., 255.))
        a.store("edge_"+key[-1], Image.fromarray(level).convert("RGBA"), bounds)


def add_microphone(a, path):
    # Read the original numbered layer, not a resampled studio screenshot.
    with Image.open(path) as im:
        rgba = np.array(im.crop((700, 600, 1150, 1200)), np.float32)
    rgb, alpha = rgba[..., :3], rgba[..., 3]/255.
    alpha[alpha < .06] = 0.
    y, x = plane(alpha.shape)
    y, x = y+600, x+700
    # Microphone badge and grille use the historic 0.44 mapping. Restore the
    # occluded stem from the clean cross section directly under the glove.
    left = np.interp(y, [600, 734, 740, 750, 891, 905, 921, 945], [890, 890, 892, 888, 848, 856, 872, 898])
    badge = step((x-left+1.2)/2.2)*step((932.+(x-903)*.19-y)/1.9)
    # Continue the dark underside across the portion originally hidden by
    # the hand. Keep the actual grille and every printed pixel on the plaque.
    underside = 916.+(x-902.)*.20
    tint = 6.+21.*step((908.-x)/38.)+6.*step((x-935.)/50.)
    dark = np.stack(np.broadcast_arrays(tint+2,tint,tint+4), axis=2)
    fill = step((y-underside+2.)/9.)*step((992.-x)/30.)
    plaque = rgb*(1.-fill[...,None])+dark*fill[...,None]
    # The shaft follows the actual taper where its foot becomes visible.
    axis = 958.-.278*(y-1000)
    offset = x-axis
    section = rgb[481, np.clip(np.rint(930.+offset).astype(int)-700,193,264)]
    source = step((y-1084.)/20.) * step((x-879.)/7.)*step((49.-np.abs(offset))/3.)
    width = 42.5 + 1.5*step((y-1060.)/32.)
    handle = step((width-np.abs(offset))/2.2)*(y>=916)*(y<1110)
    foot = alpha * step((50.-np.abs(offset))/3.) * step((y-1106.)/3.)
    stem = np.maximum(handle*(1.-source)+alpha*source,foot)
    # Remove the small piece of the original outer cuff below the thumb.
    stem *= np.where(y<1107,step((x-axis+46.)/1.75),1.)
    head = alpha*badge
    blend = np.maximum(source,foot)
    metal = rgb*blend[...,None]+section*(1.-blend[...,None])
    metal = metal*(1.-.45*step((1007.-y[..., None])/65.))
    item = plaque*head[...,None]+metal*(1.-head[...,None])
    item_a = np.maximum(head, stem)
    # Barely visible white finger around the far edge of the shaft.
    far = (x>990)&(y>=964)&(y<=1027)&(rgb[..., 1]>74)
    # Preserve all three front finger pads as painted, incl. collar buttons.
    white = (x>811)&(x<992)&(y>920)&(y<1092)&(rgb[..., 1]>91)&(np.ptp(rgb,axis=2)<53)
    cuff = ((x-850.)/64.)**2+((y-1016.)/90.)**2 < 1.
    fabric = (x<886)&(y>924)&(y<1113)&cuff
    white *= (x>834) | (y<1060)
    white &= (y<=1071) | (x<889)
    front = alpha*nd.gaussian_filter((white & (x>837)).astype(np.float32), .68)
    backing = alpha*nd.gaussian_filter((white|far|fabric).astype(np.float32), .8)
    band = Plate(MIC, 814.5, 1015, 6.4, .371)
    # Align shafts at the shared palm centre without resizing the logo.
    dx, dy = (952-band.x)*band.scale, (998-band.y)*band.scale
    a.put("mic", rgb, backing, Plate(MIC, band.x-700, band.y-600, band.angle, band.scale))
    a.put("mic_item", item, item_a, Plate(MIC, 252-dx/.44, 398-dy/.44, 0, .44))
    a.put("mic_front", rgb, front, Plate(MIC, band.x-700, band.y-600, band.angle, band.scale))
    a.grip["mic"] = [round(dx, 4), round(dy, 4)]


# Registration of the painted cuff, white wrist welt and palm root. Factors
# were measured on the original full-scale plates along a normal to each
# bracelet. Angled and wrapped palms retain their foreshortening. All values
# are baked once. Never attach them to runtime pose parameters or UV scale.
#                  metal  wrist  heel   q centre
WRIST_PROFILE = {
    "idle":        (.97,  1.103, 1.138,   0),
    "cheer":       (.94,  1.056, 1.01,  -1),
    "thumbsup":    (.96,  1.075, 1.05,  -1),
    "finger_heart":(.97,  1.09,  1.055, -1),
    "mini_heart":  (1.,   1.085, 1.05,  -2),
    "thin":        (.97,  1.057, 1.03,  -1),
    "thick":       (1.05, 1.023,  .902, -2),
    "support":     (1.05, 1.06,  1.035, -1),
    "heart_hollow":(.943, 1.147,  .952,  -2),
    "onigiri":     (.97,  1.135, 1.,    -1),
    "heart":       (.94,  1.154, 1.081,  -2),
    "chopsticks":  (.945, 1.05,  1.,     1),
    "mic":         (.925, 1.086, 1.04,   0),
}


# The same thumb pad seen from the front. Location (t,q), local distal
# axis, and width correction measured 14-16 units back from the tip. No
# estimates for fingers hidden inside a fist or behind a handheld object.
THUMB_PADS = {
    "thumbsup":     (49.6, -50., .35, -1., 1.022),
    "support":      (49.4, -48., .35, -1., 1.040),
    "heart_hollow": (81.,   14.,  1.,  .6, 1.024),
    "onigiri":      (85.,   1.3,  1.,  0.,  .904),
}


def register_wrist(base, rgb, alpha, plate, x0, y0):
    """Sample in plate space, before the one premultiplied mip-base resize.

    Cuff, heel and thumb corrections share a single inverse lookup. Keep
    the fingertip joins and real items intact. Use the identical coordinate
    field for the rear palm and the foreground finger.
    """
    if base not in WRIST_PROFILE:
        return rgb, alpha
    band, welt, heel, centre = WRIST_PROFILE[base]
    pair = PAIRS.get(base)
    p = pair[0] if pair else plate
    y, x = plane(alpha.shape)
    dy = (y+y0-p.y)*p.scale
    px = x+x0
    side = np.where(px < plate.x, 1, -1) if pair else 1
    u = plate.x - np.abs(px-plate.x) if pair else px
    dx = (u-p.x)*p.scale
    c, s = np.cos(np.deg2rad(p.angle)), np.sin(np.deg2rad(p.angle))
    t = dx*c + dy*s
    q = -dx*s + dy*c - centre
    pad = THUMB_PADS.get(base)
    area = (t > -24) & (t < 47) & (np.abs(q) < 59)
    if pad:
        area |= (np.abs(t-pad[0]) < 31) & (np.abs(q+centre-pad[1]) < 31)
    ids = np.nonzero(area)
    t, q = t[ids], q[ids]
    k = band + (welt-band)*step((t-4.)/11.) + (heel-welt)*step((t-17.)/11.)
    # The outside lip of the metal is broader and nearer the camera than
    # the wrist, particularly on the paired hands. Keep its original arc.
    rim = step((np.abs(q)-25.8)/5.2)*step((25.-t)/7.)
    k += (band-k)*rim
    weight = step((t+24.)/14.)*step((47.-t)/18.)*step((59.-np.abs(q))/13.)
    if base == "mic":
        # A tilted arm shows the whole ellipse. Use a smooth projected
        # cross section on that band rather than squeezing a visible arc.
        k = 1.08-.165*step((np.abs(q)-21.)/10.)
        lower = 1.16-.245*step((q-24.5)/6.5)
        k = np.where(q>0,lower,k)
        weight = step((52.-t)/32.)
    change = q*(1./k-1.)*weight
    iy, ix = ids
    sx = ix - s*change*(side[0, ix] if pair else 1)/p.scale
    sy = iy + c*change/p.scale
    if pad:
        tx, ty, ax, ay, factor = pad
        norm = np.hypot(ax, ay)
        ax, ay = ax/norm, ay/norm
        along = (t-tx)*ax + (q+centre-ty)*ay
        normal = -(t-tx)*ay + (q+centre-ty)*ax
        mix = step((19.-np.abs(along))/11.) * step((22.-np.abs(normal))/9.)
        if pair:
            # Do not move the contact or the centreline between the gloves.
            mix *= step((np.abs(px[0, ix]-plate.x)*p.scale-4.)/6.)
        delta = normal*(1./factor-1.)*mix/p.scale
        sx -= delta*(ay*c+ax*s)*(side[0, ix] if pair else 1)
        sy += delta*(ax*c-ay*s)
    loc = np.asarray((sy, sx), dtype=np.float32)
    old = alpha.astype(np.float32)
    moved = nd.map_coordinates(old, loc, order=1)
    colors = rgb.copy()
    new = old.copy()
    new[ids] = moved
    for j in range(3):
        src = rgb[..., j].astype(np.float32)*old
        colors[..., j][ids] = nd.map_coordinates(src, loc, order=1)/np.maximum(.0001, moved)
    return colors, new


def split_tether(image, name):
    """The loose wrist cord hangs behind a closed fist. Both layers keep
    the same physical post origin even when two sticks share one grip."""
    pixels = np.array(image.convert("RGBA"))
    y, x = plane(pixels.shape[:2])
    if name.endswith("_R"):
        edge = 65.+(y-127)*.25
    else:
        edge = 49.-(y-125)*.235
    strap = (x > edge) & (y > 108)
    band = pixels.copy()
    band[~strap] = 0
    pixels[strap] = 0
    return Image.fromarray(pixels), Image.fromarray(band)


class ArmAtlas:
    """The atlas is internal to the renderer. No extra public prop toggles."""

    def __init__(self):
        self.sprites = {}
        self.grip = {}
        self.pairs = {}
        self.sources = {}

    def put(self, key, rgb, alpha, plate):
        # Disconnected JPEG specks are excluded, legitimate detached hearts
        # and small internal pieces remain. Estimate at the original resolution.
        mask, count = nd.label(alpha>.04)
        if not count:
            raise ValueError("Empty layer "+key)
        sizes = np.bincount(mask.ravel())
        keep = (sizes >= 25) & (np.arange(len(sizes)) != 0)
        mask = keep[mask]
        y, x = np.nonzero(mask)
        if not len(x):
            raise ValueError("Missing opaque core "+key)
        base = key.removesuffix('_front')
        pad = 4+int(6/plate.scale) if base in WRIST_PROFILE else 3
        left, right = max(0, x.min()-pad), min(alpha.shape[1], x.max()+pad+1)
        top, bottom = max(0, y.min()-pad), min(alpha.shape[0], y.max()+pad+1)
        crop = np.s_[top:bottom, left:right]
        ink, opacity = register_wrist(base, rgb[crop], alpha[crop]*nd.maximum_filter(mask[crop], 5),
                                      plate, left, top)
        c = raster(ink, opacity)
        w, h = c.width*plate.scale, c.height*plate.scale
        scale = min(1., MAX_DENSITY*plate.scale)
        if scale < 1.:
            size = (max(1, round(scale*c.width)), max(1, round(scale*c.height)))
            c = c.convert("RGBa").resize(size, Image.Resampling.LANCZOS).convert("RGBA")
        self.store(key, c, ((left-plate.x)*plate.scale, (top-plate.y)*plate.scale, w, h))

    def store(self, key, im, bounds):
        if key in self.sprites:
            raise ValueError("Duplicate component "+key)
        self.sprites[key] = (im, [round(float(t), 4) for t in bounds])

    def bake(self, products: Path, reference: Path, plates: Path, mic: Path, debug=None):
        def record(path):
            self.sources[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
            return path

        def source(name):
            path = plates/(name+".jpg") if name.startswith("iso_") else reference/("Gemini_Generated_Image_"+name+".jpeg")
            return matte(record(path))

        for key, p in SINGLES.items():
            rgb, alpha = source(p.source)
            alpha = sleeve_cut(rgb, alpha, p)
            if key in ("finger_heart", "mini_heart"):
                # The decorative heart remains upright above the fingertip
                # as the glove turns. Both bounds lie in the blue gap.
                height = 268 if key == "finger_heart" else 402
                cx, cy = (694,190) if key == "finger_heart" else (748,289)
                cut = alpha.copy()
                cut[height:] = 0.
                self.put(key+"_light",rgb,cut,Plate(p.source,cx,cy,0,p.scale))
                alpha[:height] = 0.
                self.put(key,rgb,alpha,p)
            elif key == "support":
                add_support(self, rgb, alpha, p)
            elif key in ("thin","thick"):
                add_grip(self, key, rgb, alpha, p)
            elif key == "chopsticks":
                add_chopsticks(self, rgb, alpha, p)
            else:
                self.put(key, rgb, alpha, p)
        for key, (p, centre) in PAIRS.items():
            rgb, alpha = source(p.source)
            if key=="onigiri":
                add_bent_cloth(self, rgb, alpha)
            alpha = sleeve_cut(rgb, alpha, p, centre)
            self.put(key, rgb, alpha, Plate(p.source, centre, p.y, 0, p.scale))
            self.pairs[key] = round((centre-p.x)*p.scale, 4)
        # A separate luminous core behind an unchanged hollow gesture.
        rgb, alpha = source(GLOW)
        self.put("heart_light", rgb, alpha, Plate(GLOW, 1024, 1047, 0, .054))
        add_microphone(self, record(mic))
        for key, (_, x, y) in PROPS.items():
            with Image.open(products/"parts"/("prop_"+key+".png")) as im:
                layer = im.convert("RGBA")
                rect = (-x, -y, im.width, im.height)
                if key in ("glowstick_L","glowstick_R"):
                    layer, cord = split_tether(layer,key)
                    self.store("loop_"+key[-1], cord, rect)
                self.store("prop_"+key, layer, rect)
        if debug:
            debug.mkdir(parents=True, exist_ok=True)
            for key, (im, _) in self.sprites.items():
                im.save(debug/(key+".png"))
        return self.pack()

    def pack(self):
        pad = 14
        shelves = []
        positions = {}
        height = 0
        # Pack by height, stable name tiebreaker. Gutter for stage mipmaps.
        for key, (im, rect) in sorted(self.sprites.items(), key=lambda i:(-i[1][0].height, i[0])):
            if im.width+2*pad>ATLAS_WIDTH:
                raise ValueError("Oversize sprite "+key)
            for shelf in shelves:
                if shelf[0]+im.width+2*pad<=ATLAS_WIDTH:
                    break
            else:
                shelf = [0, height]
                shelves.append(shelf)
                height += im.height+2*pad
            uv = [shelf[0]+pad, shelf[1]+pad, im.width, im.height]
            positions[key] = {"uv":uv, "rect":rect}
            shelf[0] += im.width+2*pad
        height = (height+3)//4*4
        if height>4096:
            raise ValueError("Atlas exceeded WebGL2 budget")
        atlas = Image.new("RGBA", (ATLAS_WIDTH, height))
        for key, (im, _) in self.sprites.items():
            atlas.paste(im, tuple(positions[key]["uv"][:2]))
        # Fingerprint in the unused gutter. The renderer can reject a stale
        # same-size image on load without reading back an entire GPU texture.
        registration = hashlib.sha256(atlas.tobytes()).hexdigest()[:16]
        for x, value in enumerate(bytes.fromhex(registration)):
            atlas.putpixel((x, 0), (value, value, value, 255))
        revision = hashlib.sha256(atlas.tobytes()).hexdigest()[:16]
        return atlas, {"schema":1,"revision": revision,"registration":registration,"width":atlas.width,"height":atlas.height,
                       "sprites":positions, "grips":self.grip,"pairHalfSpan":self.pairs,
                       "objects":{"prop_"+key:val[0] for key,val in PROPS.items()}}
