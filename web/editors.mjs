import {installAudioDrop} from "./audio-drop.mjs";
import {checkSourceFile,checkDecodedSource,makePeaks,waveExtrema} from "./audio-preview.mjs";
import {prepareSample,decodeMuLaw,RATE,CAP,tempoRatio} from "./sample-edit.mjs";
import {inspectSynthBank,listPresets,editPreset,parseSyx,voiceName} from "./synth-bank.mjs";
export function installEditors({getSource,saveEdited,run}){
  const $=id=>document.getElementById(id);
  let ac,player,mono,peaks,rate,original,filename,prepared,synth,voices=[],viewStart=0;
  const audio=()=>ac??=new AudioContext();
  function stop(){if(player){try{player.stop();}catch{}player=null;}}
  async function play(data,sr){
    stop();const ctx=audio();await ctx.resume();
    const b=ctx.createBuffer(1,data.length,sr);b.copyToChannel(data,0);
    player=ctx.createBufferSource();player.buffer=b;const g=ctx.createGain();g.gain.value=0.6;player.connect(g).connect(ctx.destination);player.start();
  }
  function range(){
    if(!mono)throw Error("Import audio first");
    const a=Math.round(Number($("sampleStart").value)*rate),b=Math.round(Number($("sampleEnd").value)*rate);
    if(!Number.isFinite(a)||!Number.isFinite(b)||a<0||b>mono.length||b<=a)throw Error("Choose valid start and end points");
    return [a,b];
  }
  function visible(){
    const zoom=Number($("sampleZoom").value)||1,span=Math.max(1,Math.ceil(mono.length/zoom));
    viewStart=Math.round((mono.length-span)*Number($("samplePan").value)/100);
    return [viewStart,span];
  }
  function draw(){
    const canvas=$("waveform"),ctx=canvas.getContext("2d"),w=canvas.width,hh=canvas.height;
    ctx.fillStyle="#111914";ctx.fillRect(0,0,w,hh);if(!mono)return;
    const [off,span]=visible();ctx.strokeStyle="#a7c3a9";ctx.beginPath();
    for(let x=0;x<w;x++){
      const a=Math.min(mono.length-1,off+Math.floor(x*span/w)),b=Math.min(mono.length,Math.max(a+1,off+Math.ceil((x+1)*span/w)));
      const [lo,hi]=waveExtrema(mono,peaks,a,b);
      ctx.moveTo(x,(1-hi)*hh/2);ctx.lineTo(x,(1-lo)*hh/2);
    }ctx.stroke();
    try{const [a,b]=range();ctx.fillStyle="rgba(236,171,95,.24)";ctx.fillRect((a-off)*w/span,0,(b-a)*w/span,hh);ctx.strokeStyle="#ecab5f";for(const q of [a,b]){const x=(q-off)*w/span;ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,hh);ctx.stroke();}}catch{}
  }
  const invalid=()=>{prepared=null;draw();};
  for(const id of ["sampleStart","sampleEnd","sampleGain","sampleNormalize","sampleFade","sampleStretch","sampleSourceBpm","sampleTargetBpm"])$(id).oninput=invalid;
  for(const id of ["sampleZoom","samplePan"])$(id).oninput=draw;
  $("waveform").oncontextmenu=e=>e.preventDefault();
  $("waveform").onpointerdown=e=>{
    if(!mono||![0,2].includes(e.button))return;
    const rect=$("waveform").getBoundingClientRect(),[off,span]=visible();
    const point=Math.max(0,Math.min(mono.length,Math.round(off+span*(e.clientX-rect.left)/rect.width)));
    $(e.button===0?"sampleStart":"sampleEnd").value=(point/rate).toFixed(6);invalid();
  };
  const importAudio=f=>run(async()=>{
    try{
      stop();prepared=null;mono=null;peaks=null;original=null;draw();
      if(!f)return;
      checkSourceFile(f);
      original=new Uint8Array(await f.arrayBuffer());filename=f.name;
      const decoded=await audio().decodeAudioData(original.slice().buffer);
      checkDecodedSource(decoded);
      rate=decoded.sampleRate;mono=new Float32Array(decoded.length);
      for(let c=0;c<decoded.numberOfChannels;c++){const a=decoded.getChannelData(c);for(let i=0;i<a.length;i++)mono[i]+=a[i]/decoded.numberOfChannels;}
      peaks=makePeaks(mono);
      $("sampleStart").value="0";$("sampleEnd").value=String(Math.min(mono.length/rate,CAP/RATE));$("sampleZoom").value="1";$("samplePan").value="0";draw();
      $("sampleEditStatus").textContent=filename+" · "+decoded.duration.toFixed(3)+" s of up to 300 s source preview · "+rate+" Hz. Select any region; prepared sample still limited to "+(CAP/RATE).toFixed(3)+" s per hardware bank.";
    }catch(e){mono=null;peaks=null;original=null;draw();$("sampleEditStatus").textContent=e.message;}
  });
  installAudioDrop({zone:$("sampleDrop"),input:$("sampleFile"),load:importAudio,report:t=>$("sampleEditStatus").textContent=t});
  function stretch(){return $("sampleStretch").checked?tempoRatio(Number($("sampleSourceBpm").value),Number($("sampleTargetBpm").value)):1;}
  function build(){const [a,b]=range();prepared=prepareSample(mono,rate,a,b,{gain:Number($("sampleGain").value),normalize:$("sampleNormalize").checked,fade:Number($("sampleFade").value)/1000,stretch:stretch()});return prepared;}
  $("sampleAudition").onclick=()=>run(async()=>{try{const [a,b]=range();await play(mono.subarray(a,b),rate);}catch(e){$("sampleEditStatus").textContent=e.message;}});
  $("sampleEncoded").onclick=()=>run(async()=>{try{const p=build();await play(Float32Array.from(p.bytes.subarray(0,p.used),decodeMuLaw),RATE);$("sampleEditStatus").textContent=(p.used/RATE).toFixed(3)+" s prepared · "+(CAP-p.used)+" silence padding bytes.";}catch(e){$("sampleEditStatus").textContent=e.message;}});
  $("sampleStop").onclick=stop;
  $("sampleSave").onclick=()=>run(async()=>{try{stop();const p=build(),[a,b]=range();await saveEdited(Number($("sampleTarget").value),p.bytes,filename,original,{original_filename:filename,source_rate:rate,start_seconds:a/rate,end_seconds:b/rate,encoded_frames:p.used,rate:RATE,gain:Number($("sampleGain").value),normalize:$("sampleNormalize").checked,fade_ms:Number($("sampleFade").value),stretch_ratio:stretch(),stretch_algorithm:$("sampleStretch").checked?"WSOLA":"none",source_bpm:$("sampleStretch").checked?Number($("sampleSourceBpm").value):null,target_bpm:$("sampleStretch").checked?Number($("sampleTargetBpm").value):null});$("sampleEditStatus").textContent="Prepared sample saved and selected in library. Restore through the existing sound panel.";}catch(e){$("sampleEditStatus").textContent=e.message;}});
  function selection(){const [kind,id]=$("synthTarget").value.split(":");return {kind,id:Number(id)};}
  async function refresh(){
    const old=$("synthTarget").value,presets=await listPresets(synth);$("synthTarget").replaceChildren();
    for(const p of presets)$("synthTarget").add(new Option(p.kind+" "+p.id+" · "+p.name,p.kind+":"+p.id));
    if([...$("synthTarget").options].some(o=>o.value===old))$("synthTarget").value=old;updateName();
  }
  function updateName(){
    if(!synth)return;const {kind,id}=selection(),slot=kind==="DX7"?synth[63+id]:id-1,at=kind==="DX7"?192+slot*128:6608+slot*155;
    $("synthName").value=voiceName(synth.subarray(at,at+(kind==="DX7"?128:155)),kind==="Bass").slice(0,10);
    $("synthCopy").replaceChildren();
    for(const opt of $("synthTarget").options)if(opt.value.startsWith(kind+":"))$("synthCopy").add(new Option(opt.text,opt.value.split(":")[1]));
  }
  $("synthTarget").onchange=updateName;
  $("synthLoad").onclick=()=>run(async()=>{try{const b=getSource()?.sounds.get("dx7_bass_bank.bin");if(!b)throw Error("Inspect a project or snapshot containing a synth bank");await inspectSynthBank(b);synth=b.slice();await refresh();$("synthStatus").textContent="50 DX7 + 10 Bass voices loaded locally. Edits do not change source files.";}catch(e){$("synthStatus").textContent=e.message;}});
  $("synthSyx").onchange=()=>run(async()=>{try{const f=$("synthSyx").files[0];if(!f||![4104,8208].includes(f.size))throw Error("Choose a 32/64-voice DX7 .syx");voices=parseSyx(new Uint8Array(await f.arrayBuffer()));$("synthVoice").replaceChildren();voices.forEach((v,i)=>$("synthVoice").add(new Option((i+1)+" · "+voiceName(v),String(i))));$("synthStatus").textContent=voices.length+" imported voices validated.";}catch(e){voices=[];$("synthVoice").replaceChildren();$("synthStatus").textContent=e.message;}});
  const edit=opts=>run(async()=>{try{if(!synth)throw Error("Load a base bank first");const {kind,id}=selection();synth=await editPreset(synth,kind,id,opts());await refresh();$("synthStatus").textContent="Edited "+kind+" "+id+" locally. Save edited bank when ready.";}catch(e){$("synthStatus").textContent=e.message;}});
  $("synthRename").onclick=()=>edit(()=>({name:$("synthName").value.trim()}));
  $("synthReplace").onclick=()=>edit(()=>{const v=voices[Number($("synthVoice").value)];if(!v)throw Error("Import a DX7 voice first");return {voice:v};});
  $("synthDuplicate").onclick=()=>edit(()=>({fromId:Number($("synthCopy").value)}));
  $("synthSave").onclick=()=>run(async()=>{try{if(!synth)throw Error("Load a bank first");await inspectSynthBank(synth);await saveEdited(3,synth,"Edited synth bank");$("synthStatus").textContent="Edited DX7 + Bass bank saved and selected. Restore through the existing sound panel.";}catch(e){$("synthStatus").textContent=e.message;}});
}
