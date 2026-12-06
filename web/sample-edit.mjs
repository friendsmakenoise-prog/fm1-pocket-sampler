// Local sample editor DSP. FM1 stores 76800 bytes of 14.4kHz mono mu-law.
export const RATE=14400,CAP=76800;
export function encodeMuLaw(sample){
  let s=Math.round(Math.max(-1,Math.min(1,sample))*32767),x=Math.min(32635,Math.abs(s))+132,e=7,m=16384;
  while(e>0&&!(x&m)){e--;m>>=1;}return (~((s<0?128:0)|(e<<4)|((x>>(e+3))&15)))&255;
}
export function decodeMuLaw(v){const u=(~v)&255,t=(((u&15)<<3)+132)<<((u>>4)&7);return ((u&128)?132-t:t-132)/32768;}
// Bounded offline WSOLA-style overlap/add. Correlation selects nearby
// source grains; grain sample spacing stays unchanged (pitch preserved
// approximately). No hardware DSP, no hidden truncation, no writes.
export function stretchMono(input,factor){
  if(!(input instanceof Float32Array)||!Number.isFinite(factor)||factor<0.5||factor>2)throw Error("Stretch ratio must be 0.5–2.0");
  const n=Math.round(input.length*factor);
  if(n<1||n>CAP)throw Error("Stretched selection must fit 5.333 seconds");
  if(factor===1)return input.slice();
  if(input.length<1152)throw Error("Select at least 80 ms for pitch-preserving stretch");
  const window=576,hop=288,search=120,maxStart=input.length-window;
  const output=new Float32Array(n);output.set(input.subarray(0,Math.min(window,n)));
  for(let o=hop;o<n;o+=hop){
    const overlap=Math.min(hop,n-o);
    if(overlap<=0)break;
    const nominal=Math.max(0,Math.min(maxStart,Math.round(o/factor)));
    let best=nominal,bestScore=-Infinity,energy=0;
    for(let j=0;j<overlap;j+=2)energy+=output[o+j]*output[o+j];
    if(energy>1e-12){
      const lo=Math.max(0,nominal-search),hi=Math.min(maxStart,nominal+search);
      for(let k=lo;k<=hi;k+=2){
        let dot=0,e=0;
        for(let j=0;j<overlap;j+=2){const x=input[k+j];dot+=x*output[o+j];e+=x*x;}
        const score=e>1e-12?dot/Math.sqrt(e*energy)-0.001*Math.abs(k-nominal)/search:-2;
        if(score>bestScore){bestScore=score;best=k;}
      }
    }
    for(let j=0;j<Math.min(window,n-o);j++){
      const x=input[best+j];
      if(j<overlap){const mix=(j+1)/(hop+1);output[o+j]=output[o+j]*(1-mix)+x*mix;}
      else output[o+j]=x;
    }
  }
  return output;
}
export function tempoRatio(source,target){
  if(!Number.isFinite(source)||!Number.isFinite(target)||source<40||source>240||target<40||target>240)throw Error("Enter source and target BPM from 40–240");
  const ratio=source/target;
  if(ratio<0.5||ratio>2)throw Error("Stretch ratio must be 0.5–2.0");
  return ratio;
}
export function prepareSample(mono,rate,start,end,{gain=1,normalize=false,fade=0,stretch=1}={}){
  if(!(mono instanceof Float32Array)||!Number.isFinite(rate)||rate<=0||!Number.isInteger(start)||!Number.isInteger(end)||start<0||end>mono.length||end<=start||!Number.isFinite(gain)||gain<0||gain>4||!Number.isFinite(fade)||fade<0||fade>1)throw Error("Invalid sample selection");
  const n=Math.round((end-start)*RATE/rate);
  if(!Number.isFinite(stretch)||stretch<0.5||stretch>2)throw Error("Stretch ratio must be 0.5–2.0");
  if(stretch!==1){
    if(n<1152||Math.round(n*stretch)>CAP||n>2*CAP)throw Error("Stretched selection must fit 5.333 seconds and contain at least 80 ms of source");
    const resampled=new Float32Array(n),ratio=rate/RATE;
    for(let i=0;i<n;i++){
      const a=start+i*ratio,b=Math.min(end,a+ratio);let value=0;
      if(ratio>1){let weight=0;for(let j=Math.floor(a);j<Math.ceil(b)&&j<end;j++){const w=Math.max(0,Math.min(j+1,b)-Math.max(j,a));value+=mono[j]*w;weight+=w;}value=weight?value/weight:0;}
      else{const j=Math.min(end-1,Math.floor(a)),frac=a-j;value=mono[j]*(1-frac)+mono[Math.min(end-1,j+1)]*frac;}
      resampled[i]=value;
    }
    const shifted=stretchMono(resampled,stretch);
    return prepareSample(shifted,RATE,0,shifted.length,{gain,normalize,fade});
  }
  if(n<1||n>CAP)throw Error("Selection must fit 5.333 seconds; trim before preparing");
  let peak=0;for(let i=start;i<end;i++)peak=Math.max(peak,Math.abs(mono[i]));
  const level=gain*(normalize&&peak>0?0.95/peak:1),out=new Uint8Array(CAP).fill(255);
  // Weighted box resampling when downsampling; linear interpolation otherwise.
  const ratio=rate/RATE;
  for(let i=0;i<n;i++){
    const a=start+i*ratio,b=Math.min(end,a+ratio);let value=0;
    if(ratio>1){let weight=0;for(let j=Math.floor(a);j<Math.ceil(b)&&j<end;j++){const w=Math.max(0,Math.min(j+1,b)-Math.max(j,a));value+=mono[j]*w;weight+=w;}value=weight?value/weight:0;}
    else{const j=Math.min(end-1,Math.floor(a)),f=a-j;value=mono[j]*(1-f)+mono[Math.min(end-1,j+1)]*f;}
    const frames=fade*RATE,env=frames?Math.min(1,i/frames,(n-1-i)/frames):1;
    out[i]=encodeMuLaw(value*level*env);
  }
  return {bytes:out,used:n};
}
