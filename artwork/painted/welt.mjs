/**
 * Finish the sleeve-facing edge of each painted bracelet after refineGrip.
 * Native, unscaled atlas pixels. u runs towards the palm, v across the wrist.
 * The lower and upper lip have distinct tangents in the original paintings.
 * Keep the gold roll and its shadow on the white glove. Only the former
 * sleeve and its baked-in contact shadow should disappear behind the band.
 */
const welt={
  // w, h, pin x/y, sleeve heading, ordered (v,u) samples along outer lip
  wave:[372,382,80.683,289.178,-36.9,
    [-91,16,-90,-4,-87,-11,-79,-16,-62,-21.3,-31,-26.2,0,-27.6,32,-25.9,62,-21,77,-17,84,-12,86,-6,87,14]],
  idle:[252,376,135.633,67.803,80.8,
    [-89,12,-87,-8,-82,-17.6,-68,-25,-46,-30,-16,-33.2,7,-33.5,34,-31.5,59,-27.5,73,-22.9,81,-17.3,85,-11,86.7,11]],
  finger_heart:[314,373,99.074,261.419,-36.1,
    [-91,16,-89,-6,-85,-13.6,-78,-18.6,-60,-24.1,-32,-28.7,-5,-30.3,23,-29,55,-24.9,72,-20.1,82,-14.6,85,-9.4,86.5,16]],
  mini_heart:[385,339,90.357,224.165,-28.3,
    [-93,15,-91,-10,-83,-17.8,-61,-23.6,-31,-27.5,1,-28.4,32,-27,61,-22.9,76,-19.1,83,-14,85,-8,86,14]],
  thumbsup:[316,361,76.074,247.617,-16.1,
    [-91.5,16,-90,-9,-85,-17.7,-72,-23,-52,-28,-19,-31.6,7,-31.2,34,-29.2,61,-23.4,76,-17.5,81,-13.2,83,-7,84,16]],
  cheer:[319,360,105.403,257.942,-47.2,
    [-88.5,13,-87,-10,-81,-20.9,-61,-28,-34,-32,-3,-33.6,29,-32.9,54,-30.3,76,-25.1,83,-19.6,85,-14,87,14]],
  thin:[327,355,101.247,252.009,-41.8,
    [-89,10,-88,-8,-82,-17.3,-68,-24.9,-45,-30,-12,-32.9,14,-32.4,43,-30,69,-23.9,80,-17.5,83,-12.6,85,12]],
  thick:[338,352,94.791,240.584,-33.5,
    [-92,12,-91,6,-86,.3,-77,-4.9,-60,-10.2,-35,-14.7,-5,-15.65,20,-14.5,43,-11.8,62,-8.6,77,-3.5,86,3.8,89,9,90,18]],
  support:[461,372,100.335,263.613,-39.1,
    [-91,15,-89,-8,-83,-13.2,-68,-19.3,-49,-24,-22,-25.9,9,-26.7,35,-25.3,56,-22.5,74,-17.2,83,-12,85.8,-7,86.7,12]],
  chopsticks:[340,368,133.758,240.846,-45,
    [-78,29,-72,4,-62,-30,-56,-41,-41,-54.9,-21,-64.9,0,-69.3,18,-70.6,39,-65.3,60,-57.4,75,-47,83,-35,89,-23,94,4,96,26]],
  // Joined illustrations are cut into halves later in makeEnsemble.
  heart:[731,376,63.618,242.502,0,
    [-82.3,32,-80,21,-72,6,-61,-6,-44,-18,-22,-27.1,3,-32.4,23,-33.9,42,-32.9,62,-28.9,77,-20.2,82,-14.5,89,3.9,96,21,101,28]],
  onigiri:[712,372,57.382,256.369,0,
    [-88,31,-85,15,-79,2,-65,-11.5,-51,-21.5,-31,-29.3,-10,-33.6,17,-33.8,40,-32.4,59,-26.7,74,-18,84,-3.5,89,16,95,43]]
};
const wideLip=[-92,11,-91,-3,-87,-15,-79,-22,-59,-30.2,-34,-34.4,
  -6,-35.6,19,-34.4,41,-31.7,63,-27.6,76,-22.4,84,-16.4,88,-7,90,18];

const clamp=x=>Math.max(0,Math.min(x,1));
function ease(a,b,x){
  const t=clamp((x-a)/(b-a));
  return t*t*(3-2*t);
}
function arc(knots,x){
  const n=knots.length-2;
  if(x<=knots[0])return knots[1];
  if(x>=knots[n])return knots[n+1];
  let i=0;
  while(x>knots[i+2])i+=2;
  const d=knots[i+2]-knots[i],t=(x-knots[i])/d;
  function slope(j){
    const prev=Math.max(0,j-2),next=Math.min(n,j+2);
    return (knots[next+1]-knots[prev+1])/(knots[next]-knots[prev]);
  }
  return knots[i+1]+(knots[i+3]-knots[i+1])*t*t*(3-2*t)
    +d*t*(1-t)*((1-t)*slope(i)-t*slope(i+2));
}

// Premultiplied sample. Never draw the baked black underlay into the lip.
function tap(src,w,h,x,y,d,i){
  const a=Math.floor(x),b=Math.floor(y);
  let W=0,R=0,G=0,B=0;
  for(let dy=0;dy<2;dy++)for(let dx=0;dx<2;dx++){
    const X=a+dx,Y=b+dy;
    if(X<0||Y<0||X>=w||Y>=h)continue;
    const j=4*(Y*w+X),t=(1-Math.abs(x-X))*(1-Math.abs(y-Y))*src[j+3];
    W+=t; R+=src[j]*t; G+=src[j+1]*t; B+=src[j+2]*t;
  }
  if(W>0){d[i]=R/W;d[i+1]=G/W;d[i+2]=B/W;}
  d[i+3]=W;
}

// The front finger is a separate cutout. Rejoin the two surviving points
// of the index knuckle with the half tone sampled from the same finger.
function finger(c) {
  const w=c.width,h=c.height;
  if(w!==273||h!==284)throw Error('chopsticks_front UV changed');
  const ctx=c.getContext('2d'),im=ctx.getImageData(0,0,w,h),d=im.data;
  for(let y=106;y<134;y++){
    const t=y-106,edge=72.7-1.24*t+.0165*t*t;
    for(let x=47;x<83;x++){
      const i=4*(y*w+x);
      if(x<edge-1){d[i+3]=0;continue;}
      const a=clamp(x+1-edge);
      const f=ease(106,115,y)*ease(134,124,y)*ease(80,edge,x);
      const source=4*(y*w+81);
      for(let k=0;k<3;k++){
        const dark=(24+19*ease(115,127,y))*ease(edge+16,edge,x);
        d[i+k]+=(d[source+k]-dark-d[i+k])*f;
      }
      d[i+3]=Math.min(255*a,Math.max(d[i+3],255*f));
    }
  }
  ctx.putImageData(im,0,0);
  return c;
}

export function refineWelt(key,c){
  if(key==='chopsticks_front')return finger(c);
  if(!Object.hasOwn(welt,key))return c;
  const [w,h,ox,oy,t,knots]=welt[key];
  if(c.width!==w||c.height!==h)throw Error('Unexpected bracelet UV for '+key);
  const C=Math.cos(t*Math.PI/180),S=Math.sin(t*Math.PI/180);
  const ctx=c.getContext('2d'),data=ctx.getImageData(0,0,w,h),d=data.data;
  const thick=key==='thick',pair=key==='heart'||key==='onigiri';
  const src=d.slice();
  const rim=v=>arc(knots,v);
  // The wide-grip plate lost the outside of its gold cuff. Draw out the
  // existing satin middle section only. Leave the highlight at the wrist,
  // the inside shadows, laid-over fingers and object pivot untouched.
  const width=v=>thick?Math.max(0,rim(v)-arc(wideLip,v)):0;
  const edge=v=>rim(v)-width(v);
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    const i=4*(y*w+x);
    if(!thick&&!src[i+3])continue;
    const side=pair&&x>=w/2?-1:1;
    const lateral=side===1?x+.5:w-x-.5;
    // Keep the red heart's top glint and tuck the two small lower corner
    // spurs back into the rolled lip. Resample the original inner shadow.
    if(key==='heart'&&lateral>82&&lateral<128){
      const t=ease(82,99,lateral)*ease(126,104,lateral);
      if(y<164)d[i+3]=Math.min(d[i+3],255*clamp(y+1-(162.2+.7*t)));
      if(y>326){
        const pull=6.8*ease(93,106,lateral)*ease(126,108,lateral)*ease(326,342,y);
        if(pull)tap(src,w,h,x,y+pull,d,i);
      }
    }
    const X=lateral-ox,Y=y+.5-oy;
    const u=X*C+Y*S,v=Y*C-X*S;
    if(u>=(pair?41:31))continue;
    const left=edge(v),l=u-left;
    const m=edge(v+.5)-edge(v-.5);
    const cover=clamp(.5+l/Math.hypot(1,m));
    if(cover<=0){d[i+3]=0;continue;}
    const extra=width(v);
    if(extra>0){
      const stop=13;
      const distance=l-extra;
      if(distance<stop){
        const pos=Math.max(.9,l*stop/(stop+extra));
        const shift=pos-distance;
        tap(src,w,h,x+C*shift,y+S*shift,d,i);
      }
    }
    d[i+3]=Math.min(d[i+3],255*cover);
  }
  ctx.putImageData(data,0,0);
  return c;
}
