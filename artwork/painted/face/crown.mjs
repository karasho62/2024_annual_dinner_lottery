import { blend, smooth, mix, limit, oval, unmatte, pathMask } from './workshop.mjs';

// Lower tangent of the felt brim in 00. Values also determine which part of
// the crown must come from 09 when the hat is lifted.
function brimY(x) {
  const anchors=[[630,255],[640,281],[650,299],[675,329],[702,349],[732,367],[745,360],
    [790,376],[850,407],[910,435],[970,462],[995,475],[1000,488],[1020,489],
    [1085,512],[1135,535],[1195,559],[1240,577],[1255,595],[1285,601],[1316,606],[1335,605],[1365,594],[1398,561]];
  for(let i=1;i<anchors.length;i++){
    if(x<=anchors[i][0])return mix(anchors[i-1][1],anchors[i][1],
      (x-anchors[i-1][0])/(anchors[i][0]-anchors[i-1][0]));
  }
  return 555;
}
// Build an inpainting mask from the ink silhouette, including the white
// holes in the eyes. The distance feather is measured at plate resolution.
function repairMask(image) {
  const stride=900, u=410,v=553;
  const d=new Float32Array(stride*450).fill(40);
  for(let j=6;j<433;j++)for(let i=6;i<stride-6;i++){
    const x=i+u,y=j+v;
    const eye=Math.min(oval(x,y,665,795,68,82),oval(x,y,1065,796,69,81));
    const brow=y>596&&y<657&&(x>=625&&x<=732||x>=1005&&x<=1110);
    const lip=x>=769&&x<958&&y>=868&&y<966;
    if(!brow&&!lip&&eye>1.07)continue;
    const q=image(x,y);
    if(eye<.93||q[1]<(brow?121:172)||lip&&q[0]-q[1]>41)d[j*stride+i]=0;
  }
  for(const step of [1,-1])for(let j=1;j<449;j++)for(let i=1;i<stride-1;i++){
    const k=step===1?j*stride+i:d.length-1-j*stride-i;
    d[k]=Math.min(d[k],d[k-step]+1,d[k-stride*step]+1,
      d[k-stride*step-1]+Math.SQRT2,d[k-stride*step+1]+Math.SQRT2);
  }
  return (x,y)=>{
    if(x<u||y<v||x>=stride+u||y>=v+450)return 0;
    const blush=Math.min(oval(x,y,561,903,96,70),oval(x,y,1152,902,94,72));
    const nearLip=smooth(128,90,Math.abs(x-864))*smooth(840,875,y);
    return Math.max(smooth(1.21,.955,blush),smooth(13+nearLip*13,4+nearLip*7,d[(y-v)*stride+x-u]));
  };
}
export function cutCrown({sprite}, original, clean, bald, repair){
  const crop=[266,300,1183,878];
  const fixFace=repairMask(original);
  const mask=pathMask(crop,`M281 1009
   Q283 973 298 924 Q305 905 314 883 Q315 863 329 839
   Q342 804 352 785 Q357 766 379 735 Q385 727 392 716
   Q397 691 418 674 Q427 642 453 613 Q462 593 483 574
   Q498 546 528 525 Q536 501 560 490 Q581 458 607 439
   Q627 421 665 409 Q674 397 698 387 Q740 349 781 335
   Q818 316 849 317 Q904 311 930 331 Q974 334 996 356
   Q1050 367 1088 405 Q1123 423 1153 462
   Q1193 494 1207 530 Q1241 556 1256 596
   Q1267 611 1278 630 Q1292 642 1299 669
   Q1312 687 1326 709 Q1339 723 1339 747 Q1357 754 1361 777
   Q1377 794 1378 821 Q1394 840 1392 863 Q1408 876 1410 906
   Q1422 919 1417 945 Q1431 960 1434 985 L1435 1014
   L1428 1058 L1108 1151 L558 1141 L288 1054 Z`);
  // Follow the scalloped individual grains along the white backdrop. The
  // Bezier envelope is an anchor where JPEG edge values become ambiguous.
  const upper=(x,y)=>bald(x-37*smooth(847,1054,x)*smooth(661,468,y),y-4*smooth(910,990,x));
  const rim=[];
  for(let y=305;y<1015;y++){
    let l=853,r=855;
    for(let x=265;x<855;x++)if(mask(x,y)>.5){l=x;break}
    for(let x=1437;x>855;x--)if(mask(x,y)>.5){r=x;break}
    const locate=(x,sign)=>{
      const cheap=sign===1 ? y<386 : y<600;
      const src=cheap?upper:original;
      if(y>=995||y<354)return x;
      const farRight=sign===-1&&y<=602;
      const sweep=farRight?54:13;
      for(let k=-sweep;k<sweep;k++){
        const a=src(x+k*sign,y),b=src(x+(k+1)*sign,y);
        const min=Math.min(a[0],a[1],a[2]), next=Math.min(b[0],b[1],b[2]);
        if(min<(cheap?247:248)&&next<249){
          if(Math.max(...a.slice(0,3))<90 && Math.abs(k)>7)continue;
          const detected=x+sign*(k+limit((min-233)/20));
          return farRight ? mix(x,detected,smooth(354,379,y)*smooth(602,570,y)) : detected;
        }
      }
      return x;
    };
    rim[y]=[locate(l,1),locate(r,-1)];
  }
  const smoothed=rim.map(([l,r],y)=>{
    if(y<339 || y>995)return [l,r];
    const sum=[0,0];
    for(let j=-3;j<=3;j++)for(let d=0;d<2;d++)sum[d]+=rim[y+j][d]*(4-Math.abs(j))/16;
    return sum;
  });
  function edge(x,y){
    if(y<344||y>995)return mask(x,y);
    const [l,r]=smoothed[y];
    return smooth(l-.75,l+1.2,x)*smooth(r+.75,r-1.2,x);
  }
  function topWeight(x,y){
    if (y>700)return 0;
    const d=y-brimY(x);
    const noBrow=1-smooth(927,986,x)*smooth(1191,1127,x)*smooth(558,604,y);
    return smooth(151,16,d)*smooth(619,716,x)*smooth(704,603,y)*noBrow;
  }
  sprite('rice',crop,(x,y)=>{
    const a=edge(x,y); if(!a)return;
    let q=original(x,y);
    if(y>558&&y<995){
      const a=fixFace(x,y);
      if(a>0)q=blend(q,clean(x,y),a);
    }
    const top=topWeight(x,y);
    if(repair) repair(x,y,y>558&&y<995?fixFace(x,y):0,top,0,a);
    if(top>0)q=blend(q,upper(x,y),top);
    return [q[0],q[1],q[2],255*a];
  });
  const transition=new Map;
  for(let x=724;x<=1250;x++) {
    const expected=Math.round(brimY(x));
    let cut=expected;
    for(let y=expected-13;y<=expected+12;y++) {
      const q=original(x,y);
      if(q[0]+q[1]+q[2]>155) {cut=y;break;}
    }
    transition.set(x,cut);
  }
  const cuts=new Map(transition);
  for(let x=730;x<=1244;x++) {
    const median=[-2,-1,0,1,2].map(i=>cuts.get(x+i)).sort((a,b)=>a-b)[2];
    if(Math.abs(median-cuts.get(x))>1)transition.set(x,median);
  }
  sprite('hatShade',[647,309,662,419],(x,y)=>{
    const a=edge(x,y),cut=transition.get(x)??brimY(x),d=y-cut;
    if(!a||d< -10||x<718||x>1270)return;
    const soft=smooth(-10,-1,d)*smooth(176,74,d)*smooth(719,734,x)*smooth(1260,1248,x)*smooth(695,603,y)
      *(1-smooth(926,977,x)*smooth(1167,1120,x)*smooth(577,599,y));
    if(!soft)return;
    const q=original(x,Math.max(y,cut+2));
    return [q[0],q[1],q[2],255*soft*a];
  });
  const felt=[743,95,602,431],brim=[630,225,776,390];
  const crown=pathMask(felt,`M750 301 L786 227 Q789 217 800 219
   C841 116 854 95 915 105 C1052 130 1284 241 1325 291
   Q1341 307 1330 343 Q1316 397 1299 439 Q1307 449 1300 462
   L1277 521 C1090 454 912 368 750 301Z`);
  const shade=pathMask(brim,`M750 280
    C935 362 1110 446 1290 512 L1384 543
    C1421 562 1372 618 1296 603 Q1275 600 1254 592
    C1083 524 879 432 732 365 Q642 315 636 261 Q634 215 679 236 L750 280 Z`);
  sprite('hat',felt,(x,y)=>{
    const a=crown(x,y);if(!a)return;
    const q=original(x,y);
    if(y<217) return [q[0],q[1],q[2],255*a*smooth(129,49,Math.max(...q.slice(0,3)))];
    if(a===1&&crown(x-2,y)&&crown(x+2,y)&&crown(x,y-2))return q;
    const under=original(x+(x<1000?4:-4),y+5);
    return unmatte(q,under,a);
  });
  sprite('brim',brim,(x,y)=>{
    let a=shade(x,y);
    if(!a)return;
    const q=original(x,y),k=Math.max(...q.slice(0,3));
    // Bridge the tiny wedge between the gold band and right return. The
    // source's white backdrop used to cut a notch into the black felt when
    // the two atlas sprites were filtered separately over a dark stage.
    if(x>=1274 && x<=1287 && y>=507 && y<=521 && k>56) {
      const weight=smooth(56,136,k)*(1-crown(x,y));
      const cover=smooth(508+(x-1276)*.31,509+(x-1276)*.31,y);
      const f=blend(q,original(x,y+16),weight);
      return [f[0],f[1],f[2],255*a*cover];
    }
    const onLip=x>=727 && x<1267 && y>brimY(x)-24;
    if(onLip) {
      // The rice covered the underside of the brim in 00. Carry the black
      // felt under that overlap, following the same continuous lower arc.
      const offset=Math.round(brimY(x)-18);
      const d=Math.round(y-brimY(x));
      const sample=original(x-Math.round((d+15)*.23),offset+Math.round(3*Math.sin((d+x*.25)*.48)));
      const shade=smooth(brimY(x)-19,brimY(x)-10,y);
      const v=blend(q,sample,shade);
      return [v[0],v[1],v[2],a*255];
    }
    if(x<745 || x>1250) a*=smooth(136,56,k);
    return [q[0],q[1],q[2],255*a];
  });
}

