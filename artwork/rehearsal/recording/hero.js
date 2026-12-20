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
   const t=1000*i/fps,live=mode!=='manual' && mode!=='greeting',auto=mode==='auto',locked=mode==='locked';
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
   let options={};
   if(mode==='greeting'){
     // A second, separately labelled take. All animation parameters go through
     // the normal Studio mesh path. Keep the standard test voice and timing.
     ids=t<170?initial:t<1840?normal:t<3980?initial:t<5130?low:t<8820?heart:t<9350?low:normal;
     const hello=pulse(t,10,350,1510,2000);
     const present=pulse(t,1600,2100,3310,3920);
     const drift=pulse(t,5140,6000,8410,8940);
     const thanks=pulse(t,7490,8130,8700,9640);
     const last=ramp(t,9040,9900);
     const glance=pulse(t,1440,1670,2930,3380);
     const breathe=Math.sin(t*.0026-.25);
     const dip=pulse(t,3080,3450,3500,3840);
     const spring=pulse(t,90,310,340,660);
     const pause=pulse(t,6200,6610,6780,7020);
     const lid=pulse(t,1730,1820,1860,1980)+pulse(t,4040,4140,4180,4320)+pulse(t,7370,7490,7580,7740);
     const wink=pulse(t,770,900,1035,1210);
     const thank=pulse(t,8040,8330,8360,8670);
     const blush=pulse(t,4690,5460,8660,9050);
     const bob=.047*breathe+.16*spring-.085*dip+.105*pause-.18*thank+.09*last;
     const laugh=pulse(t,5710,5990,6730,6960);
     const c=.115*Math.sin((t-5390)*.0032);
     for(const key of Object.keys(p))if(/^Arm/.test(key))delete p[key];
     Object.assign(p,{
       ParamArmL:hello*.77*Math.sin(t*.0108)+last*.45*Math.sin(t*.0126),
       ParamArmR:0,ParamCheek:.19+.07*spring+.33*blush,ParamCheekPuff:.065*pause,
       ParamEyeBallX:.18*hello-.44*glance+.16*drift*Math.sin((t-5900)*.0024)+.16*last,
       ParamEyeBallY:-.15*present+.09*pause,ParamBrowLY:.21*hello+.17*present+.18*drift-.14*thank,
       ParamBrowRY:.155*hello+.27*present+.14*drift-.12*thank,ParamEyeLSmile:.8,ParamEyeRSmile:.78,
       ParamEyeLOpen:1-lid-wink,ParamEyeROpen:1-lid-.085*wink,
       ParamAngleX:6*hello-8*present+drift*3*Math.sin((t-5850)*.0032)+3.9*last,
       ParamAngleY:1.8*spring-5.6*dip+4*pause-9*thank,ParamAngleZ:-4.8*hello+3.2*present+6*pause-3.8*last,
       ParamBodyY:bob,ParamBodyAngleZ:.86*breathe-2.2*hello+2.9*present+3.4*pause-1.1*thanks,
       ParamBodyAngleX:3*hello-5*present+drift*3.1*Math.sin((t-5780)*.0032),
       ParamBreath:.5+.32*breathe,ParamHatTilt:.023*Math.sin((t-80)*.011),
       ParamMouthForm:.48-.22*present+.21*drift,ParamMouthOpenY:Math.max(openness,.69*laugh),
       PaintSpeaking:openness>.03?1:0
     });
     if(t>=5130&&t<8820)Object.assign(p,{
       ArmLC:1, ArmRC:1, ArmLWX:.212+c, ArmRWX:-.212+c,
       ArmLWY:.36+.105*Math.cos((t-5500)*.003), ArmRWY:.36+.105*Math.cos((t-5500)*.003)
     });
   }
   const result=paint({ids,p,t,opt:options});
   const frame=result.frame;
   let jpg;
   if(image){
     if(mode==='greeting'){
       const bg=draw.createRadialGradient(backing.width*.48,backing.height*.44,10,backing.width*.5,backing.height*.46,backing.height*.73);
       bg.addColorStop(0,'#415777');
       bg.addColorStop(.6,'#223452');
       bg.addColorStop(1,'#0c182d');
       draw.fillStyle=bg;
     }else draw.fillStyle='#172438';
     draw.fillRect(0,0,backing.width,backing.height);
     draw.drawImage(api.cv,0,0);
     jpg=backing.toDataURL('image/png').split(',')[1];
   }
   return {frame,t,ids,p,reading,open:openness,jpg,err:result.err};
 };
 return {duration:analysis.durationMs,islands:analysis.islands};
}