import { blend, smooth, limit, oval, unmatte, pathMask } from './workshop.mjs';

// A 01 full-size registration closely matches 00. Interpolate only where
// the clasp hides cloth, preserving the lapels, gold reflections and hem of 00.
export function cutBody({sprite}, original, neutral, repair) {
  const torso=[243,985,1230,934];
  const jacket=pathMask(torso,`M281 997 Q268 996 264.5 1007.5 L251 1054 Q249 1067 256 1076
    Q310 1160 300 1430 L297 1760 Q295 1795 309 1807
    C346 1846 483 1884 648 1909 Q658 1910 663 1905
    C679 1876 693 1818 725 1729 Q851 1741 987 1729 L1044 1902 Q1046 1911 1060 1909
    C1198 1888 1357 1849 1401 1813 Q1414 1800 1412 1760
    L1412 1430 Q1400 1160 1458 1077 Q1468 1066 1462 1056 L1447 1008
    Q1444 999 1435 997 C1436 1041 1332 1079 1157 1115 L1094 1132
    C1086 1065 1084 1023 1040 1009 C1001 997 804 996 727 999
    C647 1002 655 1051 636 1132 L552 1115 C414 1082 281 1049 281 997 Z`);
  sprite('torso',torso,(x,y)=>{
    const k=jacket(x,y);
    if(!k)return;
    const s=original(x,y);
    const edge=smooth(1225,1292,y)*smooth(1755,1698,y);
    // The shirt is revealed all the way up to the bottom of the tie knot.
    const centre=smooth(290,165,Math.abs(x-855))*smooth(1210,1247,y)*smooth(1700,1645,y);
    const arm=Math.max(0,Math.min(1,Math.max(edge,centre)));
    const u=x<850?Math.max(x,321+.25*(x-310)):Math.min(x,1393+.25*(x-1400));
    // Keep the two studs actually visible in 00. Plate 01 has a
    // third one just inside the heart notch. Continue the same placket
    // between the knot and the first exposed button in every pose.
    let linen=neutral(u,y);
    if(y>=1267 && y<=1364 && Math.abs(x-855)<43){
      const w=smooth(43,28,Math.abs(x-855))*smooth(1267,1286,y)*smooth(1364,1346,y);
      if(w>0)linen=blend(linen,blend(neutral(u,1276),neutral(u,1356),smooth(1276,1356,y)),w);
    }
    let rgb=blend(s,linen,arm);
    // A short cloth return under the sleeve cap. Use contiguous lining
    // samples only. Do not leave the hanging sleeve of plate 01 in the cut.
    let returnMix=0;
    if(y>1098 && y<1595 && (x<365 || x>1352)){
      const left=x<855, inner=left ? 366 : 1343;
      const f=smooth(1098,1200,y)*smooth(1625,1475,y)*smooth(0,42,Math.abs(x-inner));
      returnMix=f;
      const q=neutral(left?332+(x-299)*.5:1364+(x-1340)*.38,y);
      const falloff=1-.24*smooth(10,82,Math.abs(x-inner));
      rgb=blend(rgb,[q[0]*falloff,q[1]*falloff,q[2]*falloff,255],f);
    }
    if(repair) repair(x,y,0,0,arm+(1-arm)*returnMix,k);
    if(y<1090 && (x<279||x>1438) && x>244 && x<1467){
      const q=original(x+(x<800?5:-5),y+4);
      return unmatte(rgb,q,k);
    }
    if (y>1650&&y<1810&&(x<303||x>1406)) {
      const z=original(x<303?305:1405,y);
      if (rgb[0]>100 && z[0]<65) rgb=z;
    }
    return [rgb[0],rgb[1],rgb[2],k*255];
  });

  // The shorts extend behind both jacket tails. The overlap is deliberate
  // and allows subtle vertical separation between the legs and torso.
  const trousers=[417,1678,887,366];
  const shorts=pathMask(trousers,`M427 1690 L1294 1690 L1286 1866
   C1261 1936 1257 1945 1250 2000 Q1249 2013 1195 2023
   C1126 2040 994 2042 938 2017 Q927 2013 926 1997 Q924 1974 916 1961
   Q910 1952 859 1952 Q809 1952 805 1962 Q797 1976 795 2003 Q795 2016 771 2021
   C712 2041 562 2040 494 2013 Q471 2007 470 1999
   Q462 1932 433 1864 Z`);
  sprite('shorts',trousers,(x,y)=>{
    const k=shorts(x,y);
    if(!k)return;
    let q=original(x,y);
    if(y<1916 && (x<715 || x>991)){
      const left=x<850;
      const yEdge=left?1863+(x-429)*.212:1862+(1286-x)*.216;
      if(y<yEdge+26||q[0]>170){
        const fill=original(limit(x,462,1255),1920);
        const k=q[0]>100 ? 1 : smooth(yEdge+26,yEdge+7,y);
        q=blend(q,fill,k);
      }
    }
    return unmatte(q,original(x+(x<620||x>858&&x<1100?5:-5),y-4),k);
  });

  const boots=[
    ['R',[553,1982,202,167],`M570 1990 L739 1990 Q750 2040 741 2054 L738 2102 L734 2138 L566 2138
      Q577 2093 572 2069 Q563 2040 570 1990 Z`,
     [443,2071,326,235],`M570 2095 Q573 2077 608 2077 Q646 2075 658 2110
     C673 2116 703 2130 719 2125 Q730 2122 736 2103 Q747 2103 747 2126
     L757 2209 Q761 2228 755 2244 Q737 2266 623 2292
     Q537 2304 470 2287 Q446 2281 449 2233 Q457 2193 500 2164
     L526 2139 L544 2119 L557 2102 Z`],
    ['L',[966,1982,198,167],`M983 1990 L1146 1990 Q1158 2037 1147 2057 L1146 2143 L984 2143
      L980 2060 Q969 2037 983 1990 Z`,
     [958,2071,324,235],`M986 2102 Q991 2125 1011 2127 Q1035 2123 1066 2109
     Q1079 2075 1116 2079 Q1142 2076 1150 2098 Q1168 2102 1168 2117
     C1190 2134 1210 2158 1236 2181 Q1268 2206 1271 2237
     L1271 2266 Q1270 2287 1233 2292 C1153 2302 1075 2288 983 2253
     Q959 2244 966 2206 L974 2121 Q977 2103 986 2102 Z`],
  ];
  for (const [side,sr,sp,br,bp] of boots){
    const leg=pathMask(sr,sp),shoe=pathMask(br,bp);
    sprite('sock'+side,sr,(x,y)=>{
      const k=leg(x,y);if(!k)return;
      const q=original(x,limit(y,2037,2075));
      const edge=smooth(1984,2040,y)*smooth(2128,2075,y);
      const rgb=blend(q,original(x,y),edge);
      return [rgb[0],rgb[1],rgb[2],k*255];
    });
    sprite('shoe'+side,br,(x,y)=>{
      const k=shoe(x,y);if(!k)return;
      const p=original(x,y);
      if(k<1||!shoe(x+2,y)||!shoe(x-2,y))return unmatte(p,original(x+(x<br[0]+150?3:-3),y<2145?y+3:y-2),k);
      return p;
    });
  }
  sprite('floor',[265,2104,1285,255],(x,y)=>{
    const q=(cx,cy,w,h)=>Math.exp(-Math.pow(oval(x,y,cx,cy,w,h),2));
    const alpha=.16*q(966,2205,315,51)+.08*q(1186,2190,242,38)
      +.24*q(592,2280,122,15)+.24*q(1131,2282,120,17)
      +.07*q(557,2280,166,35)+.06*q(1196,2279,176,34);
    return [45,28,23,255*limit(alpha)*smooth(2106,2145,y)*smooth(1547,1478,x)];
  });
}

