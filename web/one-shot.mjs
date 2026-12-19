// Local one-shot preparation: fixed physical pad rate/capacity, no device access.
import {installAudioDrop} from "./audio-drop.mjs";
import {checkSourceFile,checkDecodedSource,makePeaks,waveExtrema} from "./audio-preview.mjs";
import {KEY_TO_VOICE,RATES,CAPS} from "./drum-plan.mjs";
import {encodeMuLaw,decodeMuLaw} from "./sample-edit.mjs";
export function padSpec(key){if(!Number.isInteger(key)||key<1||key>16)throw Error("Choose pad 1–16");const voice=KEY_TO_VOICE[key-1];return {voice,rate:RATES[voice],cap:CAPS[voice]};}
export function prepareOneShot(mono,rate,start,end,key,{fade=2,normalize=false}={}){
 const p=padSpec(key);
 if(!(mono instanceof Float32Array)||!Number.isFinite(rate)||rate<=0||!Number.isInteger(start)||!Number.isInteger(end)||start<0||end>mono.length||end<=start||!Number.isFinite(fade)||fade<0||fade>100)throw Error("Invalid one-shot selection");
 const n=Math.round((end-start)*p.rate/rate);if(n<1||n>p.cap)throw Error("Trim the selection to "+(p.cap/p.rate).toFixed(3)+" seconds or less for this pad.");
 let peak=0;for(let i=start;i<end;i++){if(!Number.isFinite(mono[i]))throw Error("Invalid audio");peak=Math.max(peak,Math.abs(mono[i]));}
 const ratio=rate/p.rate,gain=normalize&&peak?0.95/peak:1,out=new Uint8Array(n),frames=fade*p.rate/1000;
 for(let i=0;i<n;i++){const a=start+i*ratio,b=Math.min(end,a+ratio);let v=0;if(ratio>1){let w=0;for(let j=Math.floor(a);j<Math.ceil(b)&&j<end;j++){const z=Math.max(0,Math.min(j+1,b)-Math.max(j,a));v+=mono[j]*z;w+=z;}v=w?v/w:0;}else{const j=Math.min(end-1,Math.floor(a)),f=a-j;v=mono[j]*(1-f)+mono[Math.min(end-1,j+1)]*f;}
 out[i]=encodeMuLaw(v*gain*(frames?Math.min(1,i/frames,(n-1-i)/frames):1));}
 return {...p,audio:out};
}
export function installOneShot({run,save,canSave}){
 const $=id=>document.getElementById(id);let ctx,player,mono,peaks,rate,filename;
 const key=()=>Number($("drumPad").value);const info=t=>$("drumEditStatus").textContent=t;
 const stop=()=>{if(player){try{player.stop();}catch{}player=null;}};
 const selection=()=>{if(!mono)throw Error("Choose an audio file first");const a=Number($("drumStart").value),b=Number($("drumEnd").value);return [Math.round(a*rate),Math.round(b*rate)];};
 function draw(){const c=$("drumWave"),g=c.getContext("2d"),w=c.width,h=c.height;g.fillStyle="#171522";g.fillRect(0,0,w,h);if(!mono)return;
 const a=Number($("drumStart").value)*rate/mono.length*w,b=Number($("drumEnd").value)*rate/mono.length*w;g.fillStyle="#a9edc822";g.fillRect(a,0,b-a,h);g.strokeStyle="#a9edc8";g.beginPath();for(let x=0;x<w;x++){const s=Math.floor(x*mono.length/w),e=Math.max(s+1,Math.floor((x+1)*mono.length/w));let [lo,hi]=waveExtrema(mono,peaks,s,Math.min(e,mono.length));g.moveTo(x,h/2+lo*h*.46);g.lineTo(x,h/2+hi*h*.46);}g.stroke();}
 const build=()=>{const [a,b]=selection();return prepareOneShot(mono,rate,a,b,key(),{fade:Number($("drumFade").value),normalize:$("drumNorm").checked});};
 const refresh=()=>{const p=padSpec(key());$("drumLimit").textContent="Pad "+String(key()).padStart(2,"0")+" · max "+(p.cap/p.rate).toFixed(3)+" s";for(const b of document.querySelectorAll("[data-pad]"))b.setAttribute("aria-pressed",String(Number(b.dataset.pad)===key()));draw();};
 for(const b of document.querySelectorAll("[data-pad]"))b.onclick=()=>{if(b.disabled)return;$("drumPad").value=b.dataset.pad;$("drumPad").dispatchEvent(new Event("change"));};
 $("drumPad").addEventListener("change",refresh);
 for(const id of ["drumStart","drumEnd"])$(id).oninput=draw;
 const importAudio=f=>run(async()=>{try{stop();mono=null;peaks=null;draw();if(!f)return;checkSourceFile(f);ctx??=new AudioContext();const d=await ctx.decodeAudioData(await f.arrayBuffer());checkDecodedSource(d);rate=d.sampleRate;mono=new Float32Array(d.length);for(let ch=0;ch<d.numberOfChannels;ch++){const a=d.getChannelData(ch);for(let i=0;i<a.length;i++)mono[i]+=a[i]/d.numberOfChannels;}peaks=makePeaks(mono);filename=f.name;$("drumName").value=f.name.replace(/\.[^.]+$/,"").replace(/[^\x20-\x7e]/g," ").trim().slice(0,16)||"One shot";$("drumStart").value=0;$("drumEnd").value=Math.min(mono.length/rate,padSpec(key()).cap/padSpec(key()).rate);draw();info("Source preview up to 5:00. Trim any region to this pad\u2019s original capacity, audition, then prepare. No device write.");}catch(e){mono=null;peaks=null;draw();info(e.message);}});
 installAudioDrop({zone:$("drumDrop"),input:$("oneShotFile"),load:importAudio,report:info});
 $("drumAudition").onclick=()=>run(async()=>{try{stop();const p=build();ctx??=new AudioContext();await ctx.resume();const b=ctx.createBuffer(1,p.audio.length,p.rate);b.copyToChannel(Float32Array.from(p.audio,decodeMuLaw),0);player=ctx.createBufferSource();player.buffer=b;player.connect(ctx.destination);player.start();info("Auditioning prepared one-shot · "+(p.audio.length/p.rate).toFixed(3)+" s");}catch(e){info(e.message);}});
 $("drumStop").onclick=stop;
 $("drumSaveShot").onclick=()=>run(async()=>{try{stop();if(!canSave())throw Error("Connect FM825 and choose a library first");const p=build(),name=$("drumName").value.trim();if(!/^[\x20-\x7e]{1,16}$/.test(name))throw Error("Enter a name of 1–16 ASCII characters");await save(key(),name,p.audio,filename);info("One-shot prepared and selected. Use Send selected pad to FM-1 when ready.");}catch(e){info(e.message);}});
 refresh();
}
