/** Run after npm ci inside artwork/painted. Optional argument overrides face output. */
import { writeFileSync } from 'node:fs';
import { PNG } from 'pngjs';
import {resolve} from 'node:path';
import {master,exportSet,reference,workshop} from './workshop.mjs';
import {cutBody} from './body.mjs';
import {cutCrown} from './crown.mjs';
import {cutFeatures} from './features.mjs';
const output=process.argv[2] || resolve(workshop,'layers/face');
const layers=exportSet(output);
const original=await reference('references/00-original.jpeg');
const neutral=await reference('references/01-neutral-front.png',master);
const clean=await reference('generated/clean-rice.png',master);
const bald=await reference('references/09-hat-off.png',[-160,214,2414,2206]);
const expressions=await reference('references/10-face.png');
const proof=process.argv[3];
const mask=proof ? Buffer.alloc(1728*2364*4) : undefined;
const record=mask ? (x,y,face,crown,jacket,alpha)=>{
  const i=4*(x+y*1728);
  if(!face&&!crown&&!jacket)return;
  mask[i]=Math.round(255*face);mask[i+1]=Math.round(255*crown);mask[i+2]=Math.round(255*jacket);
  mask[i+3]=Math.round(255*alpha);
} : undefined;
cutBody(layers,original,neutral,record);
cutCrown(layers,original,clean,bald,record);
if(mask)writeFileSync(resolve(proof),PNG.sync.write({width:1728,height:2364,data:mask}));
cutFeatures(layers,original,clean,expressions);
layers.commit();

