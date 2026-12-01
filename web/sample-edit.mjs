// Local sample editor DSP. FM1 stores 76800 bytes of 14.4kHz mono mu-law.
export const RATE=14400,CAP=76800;
export function encodeMuLaw(sample){
  let s=Math.round(Math.max(-1,Math.min(1,sample))*32767),x=Math.min(32635,Math.abs(s))+132,e=7,m=16384;
  while(e>0&&!(x&m)){e--;m>>=1;}return (~((s<0?128:0)|(e<<4)|((x>>(e+3))&15)))&255;
}
export function decodeMuLaw(v){const u=(~v)&255,t=(((u&15)<<3)+132)<<((u>>4)&7);return ((u&128)?132-t:t-132)/32768;}
export function prepareSample(mono,rate,start,end,{gain=1,normalize=false,fade=0}={}){
  if(!(mono instanceof Float32Array)||!Number.isFinite(rate)||rate<=0||!Number.isInteger(start)||!Number.isInteger(end)||start<0||end>mono.length||end<=start||!Number.isFinite(gain)||gain<0||gain>4||!Number.isFinite(fade)||fade<0||fade>1)throw Error("Invalid sample selection");
  const n=Math.round((end-start)*RATE/rate);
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
