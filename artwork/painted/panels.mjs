/** Separate patterns for the outside, hanging and short inward reach.
 * The panels are cut ONLY from the original host and jacket studies. */
import { createCanvas, loadImage, Path2D } from '@napi-rs/canvas';
import { fileURLToPath } from 'node:url';
const close=await loadImage(fileURLToPath(new URL('./references/11-grip.png',import.meta.url)));
function cut(picture,box,path,extend){
  const [x,y,w,h]=box;
  const c=createCanvas(w,h),p=c.getContext('2d');
  p.translate(-x,-y);p.clip(new Path2D(path));
  p.drawImage(picture,0,0);
  if(extend)extend(p);
  return c;
}
export function addPanels(save){
  // Anatomical right hand. Reference 11 is a close-up of the identical
  // grip: index, two curled fingers and the thumb behind the original flag.
  // Store grip-local coordinates. No resampling, wordmarks stay readable.
  const grip=(name,box,path,ext)=>{
    const c=cut(close,box,path,ext);
    save(name,c,box[0]-440,box[1]-853);
  };
  grip('hostPalm',[342,577,512,465],
    'M350 861 C352 774 402 671 463 677 L529 683 Q550 681 555 690 C582 625 622 589 672 589 C714 589 754 621 791 668 C856 764 796 862 702 938 C675 965 616 994 592 981 Q568 1038 520 1031 L431 1035 C380 1025 346 949 350 861Z',
    p=>{
      p.save();
      p.clip(new Path2D('M595 632 L615 580 L767 571 L806 682 Q693 654 607 682Z'));
      // Continue the actual satin around the back of the mic. Give the thumb
      // a warm contact shadow below its exposed crest, without a hard slice.
      p.drawImage(close,564,686,130,88,586,575,229,125);
      const occlusion=p.createLinearGradient(677,591,696,656);
      occlusion.addColorStop(0,'rgba(112,80,68,0)');
      occlusion.addColorStop(.66,'rgba(112,80,68,.08)');
      occlusion.addColorStop(.91,'rgba(112,80,68,.30)');
      occlusion.addColorStop(1,'rgba(112,80,68,.13)');
      p.fillStyle=occlusion;p.fillRect(581,575,226,130);
      p.restore();
    });
  grip('hostMic',[607,62,360,1092],
    'M679 290 Q666 271 669 235 Q656 227 666 196 L678 179 C696 112 754 61 825 72 C899 80 945 145 947 216 Q960 225 950 258 L939 260 Q933 296 914 321 L949 326 Q962 327 959 344 L931 583 Q927 604 892 607 L836 611 L755 1123 Q749 1159 661 1137 Q616 1130 620 1108 L685 591 L619 563 Q612 561 615 541 L643 327 Q646 309 677 290Z',
    p=>{ // Reconstruct only the hidden portion of the handle, behind the fingers.
      p.drawImage(close,681,600,148,20,678,616,148,22);
      p.save();
      p.transform(1,0,-.143,1,0,0);
      p.drawImage(close,640,993,127,28,760,627,173,327);
      p.restore();
    });
  grip('hostFingers',[496,624,394,368],
    'M549 702 C595 638 719 617 815 644 C891 661 909 744 848 771 C872 801 857 850 827 865 C853 922 809 973 769 965 Q696 944 647 967 Q640 970 631 975 C509 994 478 789 549 702Z');
}
