async ({audio,mode,fps,width=1280,height=720})=>{
 const {paintedTrackingTake}=await import('/tests/paintedTrackingTake.mjs');
 const {ArmTracker,readArmObservation}=await import('/src/engine/armTracking.ts');
 const {analyzeAudioBuffer,sampleAudioFrame}=await import('/src/engine/audioLipSync.ts');
 const track=new ArmTracker(), ac=new OfflineAudioContext(1,441000,44100);
 const buffer=await ac.decodeAudioData(Uint8Array.from(atob(audio),c=>c.charCodeAt(0)).buffer);
 const analysis=analyzeAudioBuffer(buffer);
 const backing=document.createElement('canvas');backing.width=api.cv.width;backing.height=api.cv.height;
 const draw=backing.getContext('2d',{alpha:false});
 let openness=0;
 const ramp=(t,a,b)=>{const f=Math.max(0,Math.min(1,(t-a)/(b-a)));return f*f*(3-2*f)};
 const pulse=(t,a,b,c,d)=>ramp(t,a,b)-ramp(t,c,d);
 const initial=mode==='reverse'?['arm_both_heart_hollow']:['arm_L_idle','arm_R'];
 for(const t of [-1850,-940,-510,-150])paint({ids:initial,t});
 window.shot=(i,image)=>{
   const t=1000*i/fps,live=mode!=='manual',auto=mode==='auto',locked=mode==='locked';
   const {pose,face}=paintedTrackingTake(t,width/height);
   track.observePose(readArmObservation(pose.landmarks[0],width,height,false),t);
   const observed=track.sample(t);
   const reading=t>=2000&&t<4000;
   const smile=t<2050||t>=3900;
   const lid=pulse(t,860,975,1080,1230)+pulse(t,3440,3560,3590,3750)+pulse(t,7340,7460,7500,7660);
   const nod=pulse(t,6930,7190,7250,7480);
   const wave=pulse(t,240,640,1640,2010);
   const sample=sampleAudioFrame(analysis,t);
   const strength=sample.voiced?Math.min(1,.15+sample.energy*1.15)*(1-.48*sample.sibilant):0;
   openness+=(strength-openness)*(1-Math.exp(-(1000/fps)/(strength>openness?32:48)));
   const p={...(live&&!reading?observed:{}),ParamMouthOpenY:openness,ParamMouthForm:smile?.48:.25,
    ParamCheek:.22+.24*nod,ParamBreath:.5+.36*Math.sin(t/550),
    ParamEyeLOpen:1-lid,ParamEyeROpen:t<2000?1:1-lid,ParamEyeBallX:.24*wave,ParamAngleX:wave*7,
    ParamAngleY:-6*nod,ParamAngleZ:wave*-2+nod*2,ParamBodyAngleZ:Math.sin(t/730)*1.3,
    ParamArmL:live?0:wave*Math.sin(t*.012)*.8};
   const normal=['arm_L','arm_R'],low=['arm_L_idle','arm_R_idle'],heart=['arm_both_heart_hollow'];
   let ids=t<4000?normal:t<5200?['arm_L','arm_R_idle']:t<8000?heart:t<9200?low:normal;
   if(live){
     if(t<875)ids=['arm_L_idle','arm_R'];
     if(t>=4000&&t<5200)ids=low;
   }
   if(locked)ids=normal;
   if(auto&&t>=5200&&t<7000)ids=low;
   if(mode==='reverse')ids=t<2400?heart:t<3040?normal:t<3400?heart:t<4560?normal:t<5280?low:t<5560?heart:t<7020?low:t<7680?normal:heart;
   if(mode==='manual') {
     if(t<180)ids=initial;
     if(t>=4300&&t<5200)ids=low;
     if(t>=2000&&t<4000)p.ParamArmL=0;
   }
   const result=paint({ids,p,t});
   const frame=result.frame;
   let jpg;
   if(image){
     draw.fillStyle='#172438';draw.fillRect(0,0,backing.width,backing.height);
     draw.drawImage(api.cv,0,0);
     jpg=backing.toDataURL('image/png').split(',')[1];
   }
   return {frame,t,ids,p,reading,open:openness,jpg,err:result.err};
 };
 return {duration:analysis.durationMs,islands:analysis.islands};
}