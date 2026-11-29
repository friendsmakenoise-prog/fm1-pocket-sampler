import {ReadOnlyMidi,IDENTITY,BANK_CRC} from "./protocol.mjs";
import {inspectProject,inspectProfile,compareSounds} from "./archive.mjs";
import {remember,remembered,checkLibrary,projectLabel,saveBankBackup} from "./library.mjs";
const $=id=>document.getElementById(id);
let access,connection,busy=false,lib,source,savedHandle;
const projectHandles=new Map();
function status(t){$("state").textContent=t;}
function controls(){
  $("access").disabled=busy||!!access;
  $("in").disabled=busy||!access||!!connection;
  $("out").disabled=busy||!access||!!connection;
  $("connect").disabled=busy||!!connection||!$("in").value||!$("out").value;
  $("disconnect").disabled=busy||!connection;
  $("inventory").disabled=busy||connection?.identity!==IDENTITY;
  $("compare").disabled=busy||!source||connection?.identity!==IDENTITY;
  $("backup").disabled=busy||!lib||connection?.identity!==IDENTITY;
  $("openProject").disabled=busy||!$("projects").value;
  for(const id of ["library","reopen","projects","projectFile","profile","backupBank"])$(id).disabled=busy;
}
function listPorts(){
  if(!access||connection||busy)return;
  for(const [id,ports] of [["in",access.inputs],["out",access.outputs]]){
    const el=$(id);const last=el.value;el.replaceChildren(new Option("Choose MIDI port",""));
    const matches=[];
    for(const p of ports.values()){if(p.state!=="connected")continue;
      el.add(new Option(p.name||p.id,p.id));if(/felucca|fm-1|fm1|b-boy/i.test(p.name||""))matches.push(p.id);}
    if([...el.options].some(o=>o.value===last)&&last)el.value=last;
    else if(matches.length===1)el.value=matches[0];
  }
  controls();
}
async function task(fn){busy=true;controls();try{await fn();}catch(err){$("deviceInfo").textContent=err.message;status("Attention");}finally{busy=false;controls();}}
$("access").onclick=()=>task(async()=>{
  if(!navigator.requestMIDIAccess)throw Error("Web MIDI unavailable. Use Chrome or Edge on desktop over HTTPS or localhost.");
  access=await navigator.requestMIDIAccess({sysex:true});
  access.onstatechange=()=>{
    if(connection&&(connection.input.state!=="connected"||connection.output.state!=="connected")){
      connection.cancel();connection=null;status("Disconnected");$("deviceInfo").textContent="Device disconnected.";
    }
    listPorts();controls();
  };
  $("deviceInfo").textContent="MIDI permission granted. Choose the matching FM-1 endpoints.";status("MIDI enabled");
  busy=false;listPorts();
});
$("in").onchange=controls;$("out").onchange=controls;
$("connect").onclick=()=>task(async()=>{
  const input=access.inputs.get($("in").value),output=access.outputs.get($("out").value);
  if(!input||!output)throw Error("Select both MIDI ports");
  await input.open();await output.open();
  const candidate=new ReadOnlyMidi(input,output);
  try{
    const id=await candidate.identify();connection=candidate;
    status(id===IDENTITY?"FM823 connected":"Other firmware");
    $("deviceInfo").textContent=id===IDENTITY?"FM823 identified. Read-only inventory available.":id+" identified; sound inventory locked.";
  }catch(e){candidate.cancel();await Promise.allSettled([input.close(),output.close()]);throw e;}
});
$("disconnect").onclick=()=>task(async()=>{
  const c=connection;connection=null;c.cancel();await Promise.allSettled([c.input.close(),c.output.close()]);
  status("Disconnected");$("deviceInfo").textContent="MIDI ports closed.";busy=false;listPorts();
});
$("inventory").onclick=()=>task(async()=>{
  $("banks").replaceChildren();$("drums").textContent="";const start=performance.now();
  const rows=await connection.inventory((n,total)=>{$("progress").textContent=n+" / "+total+" checksums";});
  const format=r=>r.unknown?"Unknown / invalid":r.crc.toString(16).padStart(8,"0").toUpperCase();
  for(const r of rows.filter(r=>r.op===BANK_CRC)){
    const tr=document.createElement("tr");
    for(const value of [["Sample A","Sample B","Sample C","DX7 + Bass"][r.item],format(r)]){
      const td=document.createElement("td");td.textContent=value;tr.append(td);}
    $("banks").append(tr);
  }
  $("drums").textContent=rows.filter(r=>r.op!==BANK_CRC).map(r=>String(r.item).padStart(2,"0")+"  "+format(r)).join("\n");
  $("progress").textContent="Inventory complete in "+((performance.now()-start)/1000).toFixed(2)+" s. CRCs are not byte-exact backup proof.";
});
async function loadLibrary(handle){
  lib=await checkLibrary(handle);projectHandles.clear();
  $("projects").replaceChildren(new Option("Choose a project",""));$("recovery").replaceChildren();
  const items=[];
  for await(const entry of lib.projects.values())if(entry.kind==="file"&&entry.name.endsWith(".bboyproj"))items.push(entry);
  items.sort((a,b)=>a.name.localeCompare(b.name));
  let recoveryCount=0;
  for(const entry of items){
    const label=projectLabel(entry.name);projectHandles.set(entry.name,entry);
    const text=label.title+" · "+label.kind+(label.suffix?" · "+label.suffix:"");
    if(label.automatic){
      recoveryCount++;
      const li=document.createElement("li"),btn=document.createElement("button");btn.textContent=text;
      btn.onclick=()=>{if(!busy)loadProject(entry);};li.append(btn);$("recovery").append(li);
    }else $("projects").add(new Option(text,entry.name));
  }
  $("libStatus").textContent=handle.name+" · "+(items.length-recoveryCount)+" projects · "+recoveryCount+" recovery archives";
  $("reopen").hidden=true;
  try{await remember(handle);}catch(e){$("libStatus").textContent+=" · Could not remember permission";}
  controls();
}
$("library").onclick=()=>task(async()=>{
  if(!window.showDirectoryPicker)throw Error("Local folder access unavailable");
  try{const h=await window.showDirectoryPicker({mode:"read"});await loadLibrary(h);}catch(e){if(e.name!=="AbortError")$("libStatus").textContent=e.message;}
});
$("reopen").onclick=()=>task(async()=>{
  if(!savedHandle)return;
  if(await savedHandle.requestPermission({mode:"read"})!=="granted")throw Error("Library permission not granted");
  await loadLibrary(savedHandle);
});
function showSource(data,name){
  source=data;$("differences").replaceChildren();$("compareStatus").textContent="";
  $("sourceInfo").textContent= name+" · "+data.kind+" · archive hashes checked"+(data.song?" · "+(data.song.fx?"FX included":"Legacy mixer"):"")+(data.identity?" · source "+data.identity:"");
  controls();
}
async function inspectFile(file){
  source=null;$("differences").replaceChildren();$("sourceInfo").textContent="Checking archive...";
  if(file.size>5000000)throw Error("Project archive too large");
  showSource(await inspectProject(new Uint8Array(await file.arrayBuffer())),file.name);
}
function loadProject(handle){return task(async()=>{try{await inspectFile(await handle.getFile());}catch(e){source=null;$("sourceInfo").textContent="Archive rejected: "+e.message;}});}
$("projects").onchange=controls;
$("openProject").onclick=()=>loadProject(projectHandles.get($("projects").value));
$("projectFile").onchange=()=>task(async()=>{
  const file=$("projectFile").files[0];if(!file)return;
  try{await inspectFile(file);}catch(e){source=null;$("sourceInfo").textContent="Archive rejected: "+e.message;}
});
$("profile").onclick=()=>task(async()=>{
  try{const dir=await window.showDirectoryPicker({mode:"read"});source=null;$("differences").replaceChildren();showSource(await inspectProfile(dir),dir.name);}
  catch(e){if(e.name!=="AbortError"){source=null;$("sourceInfo").textContent="Profile rejected: "+e.message;}}
});
$("compare").onclick=()=>task(async()=>{
  $("differences").replaceChildren();const start=performance.now();
  try{
    const rows=await connection.inventory((n,t)=>{$("compareStatus").textContent=n+" / "+t+" checksums";});
    for(const r of compareSounds(source,rows)){
      const tr=document.createElement("tr");
      for(const val of [r.name,r.status]){const td=document.createElement("td");td.textContent=val;tr.append(td);}
      $("differences").append(tr);
    }
    $("compareStatus").textContent="Compared in "+((performance.now()-start)/1000).toFixed(2)+" s. "+(source.song?"Song present; RAM song comparison not implemented.":"Sound profile only.");
  }catch(e){$("compareStatus").textContent="Comparison stopped: "+e.message;}
});
$("backup").onclick=()=>task(async()=>{
  const bank=Number($("backupBank").value);
  try{
    if(await lib.root.requestPermission({mode:"readwrite"})!=="granted")throw Error("Library write permission required to save backup");
    const start=performance.now();
    const data=await connection.backupBank(bank,(n,t)=>{$("backupStatus").textContent="Packed read "+n+" / "+t;});
    const folder=await saveBankBackup(lib,bank,data);
    $("backupStatus").textContent="CRC-verified backup saved in Backups / "+folder+" · "+((performance.now()-start)/1000).toFixed(2)+" s. Device unchanged.";
  }catch(e){$("backupStatus").textContent="Backup stopped: "+e.message;}
});
controls();
(async()=>{
  try{savedHandle=await remembered();if(!savedHandle)return;
    if(await savedHandle.queryPermission({mode:"read"})==="granted")await loadLibrary(savedHandle);
    else $("reopen").hidden=false;
  }catch(e){$("libStatus").textContent="Choose library folder to reconnect.";}
})();
