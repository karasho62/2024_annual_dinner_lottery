// The four source PNGs are straight-alpha sheets. Coordinates below are the
// original rig's alpha > 16 horizontal clusters and alpha > 10 tight rows.
// Their native colours, fine edges and soft steam survive the registration.
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { createCanvas } from '@napi-rs/canvas';
import { PNG } from 'pngjs';

const files = [
  ['10a_props_lottery_cheer.png','f367b4dd536e18d62ade2ef8f8b408bfe6815c63e550371fe2fa5fbad1d84bb2'],
  ['10b_props_ganbatte_feast.png','ed23dffd45e67e2a3e47c3728db973c56f226f2e05690d2bdb810ab1bbbcad19'],
  ['10c_props_full_party.png','b033343434c8b82a90e540ab7fa0e52b71c5dcfe3e5a6c4ef7ea24d3f8cf4273'],
  ['10d_props_split_extras.png','99a5b67a2f47dd4d1a7207883877ca0060860f400d34efcce55bb1613fa44ada'],
];
// [sheet, crop left, top, width, height, registered width, height, CCW °].
// Keep the six original registration pixels on all four sides. This keeps
// grips in the same place even for expanded, rotated cutouts.
const plates = new Map(Object.entries({
  prop_golden_onigiri:       [0, 153,524,507,498,154,151],
  prop_trophy:               [0, 775,488,545,571,157,164],
  prop_void_sweat:           [0,1492,472,378,574, 68, 97],
  prop_matsuri_fan:          [0,2067,437,490,657,168,195,-16],
  prop_cheer_glowstick:      [1, 135,460,481,613,152,190],
  prop_headband_ganbatte:    [1, 740,583,574,370,195,130],
  prop_feast_rice_chopsticks:[1,1402,361,610,678,161,178],
  prop_hana_onigiri_snack:   [1,2092,505,492,497,155,156],
  prop_full_tea_cup:         [2, 153,467,389,568,115,162],
  prop_party_popper:         [2, 773,493,501,549,165,180],
  prop_party_shades:         [2,1410,668,581,222,258,106],
  prop_floating_hearts_notes:[2,2155,533,443,463,146,152],
  prop_glowstick_R:          [3, 327,187,377,1134,104,183,14],
  prop_glowstick_L:          [3,1077,186,373,1135,104,184,-14],
  prop_feast_bowl_plain:     [3,1672,154,847,1086,145,182],
}));

const raw = new Map();
function sheet(id) {
  if (!raw.has(id)) {
    const [name, expected] = files[id];
    const b = readFileSync(new URL('./plates/' + name, import.meta.url));
    if (createHash('sha256').update(b).digest('hex') !== expected) {
      throw new Error('Changed source plate: ' + name);
    }
    const png = PNG.sync.read(b);
    if (png.width !== 2720 || png.height !== 1530 || png.colorType !== 6) {
      throw new Error('Unexpected plate format: ' + name);
    }
    raw.set(id, png.data);
  }
  return raw.get(id);
}
const clamp = x => Math.max(0, Math.min(1, x));
const smooth = x => (x = clamp(x)) * x * (3 - 2 * x);
const neighbors = [-2721,-2720,-2719,-1,1,2719,2720,2721];

// Clear white matte only beside an opaque core. Samples with no core nearby
// are intentional translucency, e.g. rising steam, tinted glow or a glint.
function native(key, [id,x0,y0,w,h]) {
  const d = sheet(id), rgba = new Float32Array(w*h*4);
  const lamp = key.startsWith('prop_glowstick_'), cross = key === 'prop_cheer_glowstick';
  const lens = key === 'prop_party_shades';
  const steam = key==='prop_feast_bowl_plain' || key==='prop_feast_rice_chopsticks' || key==='prop_full_tea_cup';
  for (let y=0; y<h; ++y) for (let x=0; x<w; ++x) {
    const p = ((y+y0)*2720+x+x0)*4;
    const a = d[p+3];
    if (!a) continue;
    const i = (y*w+x)*4;
    let alpha = a/255;
    // Some old crops end in a finite glow. Let the halo die away smoothly.
    if (steam && y<42) alpha *= smooth((y+.5)/42);
    if (lamp && y<755) alpha *= smooth(Math.min(x+.5,w-x-.5,y+.5)/36);
    if (cross && y<276) alpha *= smooth(Math.min(x+.5,w-x-.5,y+.5)/21);
    const radiance = (lamp && y<694 || cross && y<296) && d[p]-d[p+2]>32;
    let mix=0, q=p;
    if (!radiance) {
      let lo=255, hi=0, offset=0;
      for (const delta of neighbors) {
        const j=p+4*delta, value=d[j+3];
        if (value<lo) lo=value;
        if (value>hi) {hi=value; offset=delta;}
      }
      if (lo<172 && hi>155 && hi-lo>110) {
        q = p+4*offset;
        // Follow the strongest rising alpha gradient to avoid crossing a
        // hollow detail. Do not borrow a colour across a narrow strand.
        if (d[q+4*offset+3]>=248 && hi>180) q+=4*offset;
        if (d[q+3]>213) {
          const haze = (Math.min(d[p]-d[q],d[p+1]-d[q+1],d[p+2]-d[q+2]));
          const rim = smooth((haze-13)/50)*(1-smooth((lo-44)/115));
          mix = Math.max(smooth((253-a)/140),rim*(lens?.89:.51));
          if (a>239 && !lens) mix*=.45;
        }
      }
    }
    for (let c=0; c<3; ++c) rgba[i+c]=(d[p+c]+mix*(d[q+c]-d[p+c]))*alpha;
    rgba[i+3]=alpha;
  }
  return rgba;
}

// Inverse-map each output pixel directly into the source plate. The three
// rotated props use the expanded bounds of the old rig, with no intermediate
// rotated raster. A single low-pass filter works on premultiplied samples.
const lut = Float64Array.from({length:12289},(_,i)=>{
  if (i===0) return 1;
  const x=i*Math.PI/4096;
  return Math.sin(x)*Math.sin(x/3)*3/(x*x);
});
function weights(row, center, scale, limit) {
  const left=Math.ceil(center-3*scale), right=Math.floor(center+3*scale);
  let sum=0;
  for (let i=left;i<=right;++i) {
    const q=lut[Math.round(Math.abs(i-center)*(4096/scale))];
    sum+=q;
    if (i>=0 && i<limit) row[i]=q;
  }
  return sum;
}
const braid=[[4,208],[8,205],[12,200],[16,197],[24,192],[30,191],[44,190],[54,191],[60,193],
             [68,197],[76,201],[84,208],[91,215],[100,216],[450,216],[465,214],[469,199],[473,190],
             [481,184],[489,181],[501,177],[509,176],[517,176],[525,179],[533,182],[541,188],
             [549,196],[553,201],[557,209],[561,220],[570,230]];
function split(x,y,k) {
  // Cut through the overlaps of the braided strands, clear of the emblem.
  if (k==='prop_headband_ganbatte') {
    for(let i=1;i<braid.length;i++) if(x<braid[i][0]) {
      const [u,v]=braid[i-1], [s,t]=braid[i];
      return y-v-(t-v)*clamp((x-u)/(s-u));
    }
    return y-230;
  }
  // Cords pass behind the palm. Stop at the actual cable grommet on the grip.
  return y<755 ? 100 : (k==='prop_glowstick_R'?209:206)-x;
}
function sample(k,part,plate) {
  const [,,,w,h,baseW,baseH,deg=0]=plate;
  // The lens plate is 581 px wide. Avoid billing interpolated pixels as
  // detail by matching its real resolution in the six-pixel padded frame.
  const factor=k==='prop_party_shades'?w/(baseW-12):3;
  const width=Math.round(baseW*factor),height=Math.round(baseH*factor);
  const canvas=createCanvas(width,height), c=canvas.getContext('2d');
  const img=c.createImageData(width,height), dst=img.data, src=native(k,plate);
  const rad=deg*Math.PI/180, cs=Math.cos(rad), sn=Math.sin(rad);
  const extent=(a,b)=>a+2*Math.ceil((a*cs+b*Math.abs(sn)-a)/2);
  const dx=extent(w,h)*baseW/((baseW-12)*width);
  const dy=extent(h,w)*baseH/((baseH-12)*height);
  const sx=Math.max(1,dx),sy=Math.max(1,dy);
  let wx=new Float64Array(w),wy=new Float64Array(h);
  for (let y=0;y<height;++y) {
    const uy=(y+.5-height/2)*dy;
    for (let x=0;x<width;++x) {
      const ux=(x+.5-width/2)*dx;
      const px=ux*cs-uy*sn+w/2-.5, py=ux*sn+uy*cs+h/2-.5;
      if (px<-3*sx || py<-3*sy || px>=w+3*sx || py>=h+3*sy) continue;
      const norm=weights(wx,px,sx,w)*weights(wy,py,sy,h);
      const xmin=Math.max(0,Math.ceil(px-3*sx)), xmax=Math.min(w-1,Math.floor(px+3*sx));
      const ymin=Math.max(0,Math.ceil(py-3*sy)), ymax=Math.min(h-1,Math.floor(py+3*sy));
      let r=0,g=0,b=0,a=0;
      for (let j=ymin;j<=ymax;++j) for (let i=xmin;i<=xmax;++i) {
        const t=wx[i]*wy[j],q=(j*w+i)*4;
        r+=t*src[q];g+=t*src[q+1];b+=t*src[q+2];a+=t*src[q+3];
      }
      if (a<.002*norm) continue;
      let alpha=clamp(a/norm);
      // 03 is photographed closed on a table. In the worn view both temple
      // tips run behind the cheek silhouette. Trace the outside gold rims
      // at source density, leaving the two reflected highlights unchanged.
      if(k==='prop_party_shades' && y>=153 && x>=0){
        const v=y-155;
        const border=49.9+.29*v+.0042*v*v+.000107*Math.max(0,v-28)**3;
        alpha*=smooth(.5+(Math.min(x,width-1-x)-border)/1.6);
      }
      if (part) {
        // Compositing front over back recovers the complete unsplit sprite,
        // including partially transparent edge pixels at the seam.
        const f=smooth(.5+split(px,py,k)/(1.7*Math.max(dx,dy)));
        alpha=part==='front'?alpha*f:(f===1?0:alpha*(1-f)/(1-alpha*f));
      }
      const i=(y*width+x)*4;
      dst[i]=r/a; dst[i+1]=g/a; dst[i+2]=b/a; dst[i+3]=alpha*255;
    }
  }
  c.putImageData(img,0,0);
  return canvas;
}

/** Returns a native-density replacement retaining the original display rect.
 * Headband accepts the complete key or matching _front / _back keys. */
export async function refineProp(key, canvas) {
  let name=key,part='';
  if (key==='loop_R' || key==='loop_L') {
    name='prop_glowstick_'+key.at(-1);part='back';
  } else if (key==='prop_glowstick_R' || key==='prop_glowstick_L') {
    part='front';
  } else if (key==='prop_headband_ganbatte_front' || key==='prop_headband_ganbatte_back') {
    name='prop_headband_ganbatte';part=key.slice(name.length+1);
  }
  const plate=plates.get(name);
  if (!plate) return canvas;
  if (canvas.width!==plate[5] || canvas.height!==plate[6]) throw new Error('Registration changed: '+key);
  return sample(name,part,plate);
}
