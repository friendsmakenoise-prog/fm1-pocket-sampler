import {ReadOnlyMidi,supportedIdentity,packedWriteIdentity,BANK_CRC} from "./protocol.mjs";
import {inspectProject,inspectProfile,compareSounds,BANKS} from "./archive.mjs";
import {remember,remembered,checkLibrary,projectLabel,saveBankBackup,discoverProfiles,snapshotLabel,saveDrumBackup,saveTestDrumSource} from "./library.mjs";
import {validateArchivedDrums,inspectDrums,cryptDrums,planPad,makeTestDrumSource} from "./drum-plan.mjs";
const $=id=>document.getElementById(id);
let access,connection,busy=false,lib,source,savedHandle,sourceName="",drumRecoveryLock=false;
const projectHandles=new Map(),profileHandles=new Map();
function status(t){$("state").textContent=t;}
function controls(){
  $("access").disabled=busy||!!access;
  $("in").disabled=busy||!access||!!connection;
  $("out").disabled=busy||!access||!!connection;
  $("connect").disabled=busy||!!connection||!$("in").value||!$("out").value;
  $("disconnect").disabled=busy||!connection;
  $("inventory").disabled=busy||!supportedIdentity(connection?.identity);
  $("compare").disabled=busy||!source?.sounds.size||!supportedIdentity(connection?.identity);
  $("openProfile").disabled=busy||!$("profiles").value;
  $("backup").disabled=busy||!lib||!supportedIdentity(connection?.identity);
  $("openProject").disabled=busy||!$("projects").value;
  $("restoreSample").disabled=busy||!lib||!packedWriteIdentity(connection?.identity)||!source?.sounds.has(BANKS[Number($("restoreBank").value)]);
  $("restoreBank").disabled=busy;
  $("drumPrepare").disabled=busy||!lib||connection?.identity!=="FM-1_825"||!source?.sounds.has("drums.bbd1");
  $("drumPad").disabled=busy;
  $("drumRestore").disabled=$("drumPrepare").disabled||(source?.testPad!==undefined&&source.testPad!==Number($("drumPad").value));
  $("drumTestSource").disabled=busy||!lib||connection?.identity!=="FM-1_825";
  for(const id of ["library","reopen","projects","projectFile","profile","profiles","backupBank"])$(id).disabled=busy;
  if(drumRecoveryLock||connection?.drumRecoveryRequired){for(const el of document.querySelectorAll("main button,main select,main input"))el.disabled=true;}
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
async function task(fn){if(drumRecoveryLock||connection?.drumRecoveryRequired)return;busy=true;controls();try{await fn();}catch(err){$("deviceInfo").textContent=err.message;status("Attention");}finally{busy=false;controls();}}
$("access").onclick=()=>task(async()=>{
  if(!navigator.requestMIDIAccess)throw Error("Web MIDI unavailable. Use Chrome or Edge on desktop over HTTPS or localhost.");
  access=await navigator.requestMIDIAccess({sysex:true});
  access.onstatechange=()=>{
    if(connection&&(connection.input.state!=="connected"||connection.output.state!=="connected")){
      if(connection.drumRecoveryRequired||drumRecoveryLock){drumRecoveryLock=true;status("Drum recovery required");$("deviceInfo").textContent="Connection lost during drum recovery. Keep device powered; report error.";controls();return;}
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
    status(supportedIdentity(id)?id.replace("FM-1_","FM")+" connected":"Other firmware");
    $("deviceInfo").textContent=supportedIdentity(id)?id+" identified. "+(packedWriteIdentity(id)?"Packed bank restore available.":"Read-only inventory available."):id+" identified; sound inventory locked.";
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
function clearSource(message){
  source=null;sourceName="";$("restoreStatus").textContent="";$("drumStatus").textContent="";$("differences").replaceChildren();$("compareStatus").textContent="";$("sourceInfo").textContent=message;controls();
}
async function listProfiles(handle){
  const result=await discoverProfiles(handle);
  profileHandles.clear();$("profiles").replaceChildren(new Option("Choose a sound snapshot",""));
  for(const p of result.profiles){profileHandles.set(p.path,p.handle);const opt=new Option(snapshotLabel(p.path,p.kind),p.path);opt.title=p.path;$("profiles").add(opt);}
  $("profilePath").textContent="";
  $("profileStatus").textContent=result.profiles.length+" sound snapshots found"+(result.truncated?" (scan limit reached)":"");
  controls();return result;
}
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
  await listProfiles(handle);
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
  source=data;sourceName=name;if(data.testPad!==undefined)$("drumPad").value=String(data.testPad);$("restoreStatus").textContent="";$("drumStatus").textContent="";$("differences").replaceChildren();$("compareStatus").textContent=data.sounds.size?"Ready to compare sound banks.":"Song only: no sound banks to compare. Song recall is not implemented yet.";
  $("sourceInfo").textContent= name+" · "+data.kind+" · archive hashes checked"+(data.song?" · "+(data.song.fx?"FX included":"Legacy mixer"):"")+(data.identity?" · source "+data.identity:"");
  controls();
}
async function inspectFile(file){
  clearSource("Checking archive...");
  if(file.size>5000000)throw Error("Project archive too large");
  showSource(await inspectProject(new Uint8Array(await file.arrayBuffer())),file.name);
}
function loadProject(handle){return task(async()=>{try{await inspectFile(await handle.getFile());}catch(e){clearSource("Archive rejected: "+e.message);}});}
$("projects").onchange=controls;
$("openProject").onclick=()=>{$("projectFile").value="";$("profiles").value="";$("profilePath").textContent="";loadProject(projectHandles.get($("projects").value));};
$("projectFile").onchange=()=>task(async()=>{
  const file=$("projectFile").files[0];if(!file)return;
  $("projects").value="";$("profiles").value="";$("profilePath").textContent="";
  try{await inspectFile(file);}catch(e){clearSource("Archive rejected: "+e.message);}
});
async function openProfile(dir){
  clearSource("Checking sound snapshot...");
  $("projects").value="";$("projectFile").value="";
  try{showSource(await inspectProfile(dir),dir.name);}
  catch(e){clearSource("Profile rejected: "+e.message);}
}
$("profiles").onchange=()=>{$("profilePath").textContent=$("profiles").value;controls();};
$("openProfile").onclick=()=>task(async()=>openProfile(profileHandles.get($("profiles").value)));
$("profile").onclick=()=>task(async()=>{
  try{
    const dir=await window.showDirectoryPicker({mode:"read"});
    clearSource("Finding sound snapshots...");
    $("projects").value="";$("projectFile").value="";
    const result=await listProfiles(dir);
    if(result.profiles.length===1){
      $("profiles").value=result.profiles[0].path;$("profilePath").textContent=result.profiles[0].path;await openProfile(result.profiles[0].handle);
    }else clearSource(result.profiles.length?"Choose one of the discovered snapshots and click Inspect sound snapshot.":"No supported sound snapshots found. Choose a parent folder containing backups.");
  }catch(e){if(e.name!=="AbortError")clearSource("Profile scan stopped: "+e.message);}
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
    try{await listProfiles(lib.root);}catch(e){$("profileStatus").textContent="Backup saved; refresh library to list it."; }
  }catch(e){$("backupStatus").textContent="Backup stopped: "+e.message;}
});
$("restoreBank").onchange=()=>{$("restoreStatus").textContent="";controls();};
$("restoreSample").onclick=()=>task(async()=>{
  const bank=Number($("restoreBank").value),label=["Sample A","Sample B","Sample C","DX7 + Bass"][bank],c=connection,selected=source,library=lib,name=sourceName;
  $("restoreStatus").textContent="Preparing "+label+"...";
  $("differences").replaceChildren();$("compareStatus").textContent="Comparison needs refreshing after restore.";
  try{
    if(await library.root.requestPermission({mode:"readwrite"})!=="granted")throw Error("Library write permission required");
    const started=performance.now();
    const result=await c.restoreBank(bank,selected.sounds.get(BANKS[bank]),{
      saveBackup:b=>saveBankBackup(library,bank,b),
      confirm:info=>{
        const context=info.unknown?"Current bank is UNKNOWN. Firmware must independently prove the whole slot erased; foreign or invalid occupied data will be refused. No prior bank backup is possible.":"Current bank backed up to Backups / "+info.backupPath+".";
        return window.confirm("Load "+label+" from "+name+"?\n\n"+context+"\n\nSingle-copy flash write: interruption may leave the slot unusable. Stop transport, release all musical keys, return to HOME. Hold HOME + SELECT on FM-1, then click OK while holding. Release the chord once upload begins. Cancel to leave the bank untouched.");
      },
      progress:(phase,n,t)=>{$("restoreStatus").textContent=phase+" "+n+" / "+t+" · "+label;}
    });
    if(result.state==="verified")$("restoreStatus").textContent=label+" restored; physical CRC "+result.crc.toString(16).padStart(8,"0").toUpperCase()+" verified · "+((performance.now()-started)/1000).toFixed(2)+" s including confirmation. Reboot before playback.";
    else $("restoreStatus").textContent=result.state==="unchanged"?"CRC match: no write needed.":"Cancelled; no write requested.";
    try{await listProfiles(library.root);}catch{}
  }catch(e){$("restoreStatus").textContent=e.message;}
});
for(let i=1;i<=16;i++)$("drumPad").add(new Option("Pad "+String(i).padStart(2,"0"),String(i)));
$("drumPad").onchange=()=>{$("drumStatus").textContent="";controls();};
$("drumTestSource").onclick=()=>task(async()=>{
  const key=Number($("drumPad").value),c=connection,library=lib;
  try{
    if(await library.root.requestPermission({mode:"readwrite"})!=="granted")throw Error("Library write permission required");
    $("drumStatus").textContent="Capturing original drum bank for a synthetic test source...";
    const current=await c.backupDrums((n,t)=>{$("drumStatus").textContent="Reading original kit "+n+" / "+t+" sectors";});
    const original=await saveDrumBackup(library,current);
    const plan=makeTestDrumSource(current.raw,key);
    const created=await saveTestDrumSource(library,current,plan,original);
    const checked=await inspectProfile(created.dir);
    await validateArchivedDrums(checked.sounds);
    await listProfiles(library.root);
    $("projects").value="";$("projectFile").value="";
    $("profiles").value=created.path;$("profilePath").textContent=created.path;
    showSource(checked,created.dir.name);
    $("drumStatus").textContent="Test source ready and selected: Pad "+key+" → TEST TONE · "+plan.changes.length+" sectors. Original saved in Backups/"+original+". No device writes. To restore the original later, select that Drum backup and the same pad.";
  }catch(e){$("drumStatus").textContent="Test source creation stopped: "+e.message;}
});
$("drumPrepare").onclick=()=>task(async()=>{
  const key=Number($("drumPad").value),c=connection,library=lib,selected=source;
  try{
    $("drumStatus").textContent="Validating source drum kit...";
    // Obtain permission before expensive read, while browser gesture remains valid.
    if(await library.root.requestPermission({mode:"readwrite"})!=="granted")throw Error("Library write permission required");
    const target=await validateArchivedDrums(selected.sounds);
    const started=performance.now();
    const current=await c.backupDrums((n,t)=>{$("drumStatus").textContent="Reading current kit "+n+" / "+t+" sectors";});
    inspectDrums(cryptDrums(current.raw));
    const saved=await saveDrumBackup(library,current);
    const elapsed=((performance.now()-started)/1000).toFixed(2);
    const actual=inspectDrums(cryptDrums(current.raw)).pads;
    const changed=actual.filter((p,i)=>p.name!==target[i].name||p.audio.length!==target[i].audio.length||!p.audio.every((v,j)=>v===target[i].audio[j])).map(p=>String(p.key).padStart(2,"0")).sort();
    const plan=planPad(current.raw,target,key);
    $("drumStatus").textContent=(plan.state==="unchanged"?"Pad already matches.":plan.oldName+" → "+plan.newName+" · "+plan.changes.length+" sectors · "+(plan.changes.length*32)+" packed data packets · CRC16 preserved.")+" Full drum backup saved in "+saved+" · "+elapsed+" s capture/save. Different pads: "+(changed.join(", ")||"none")+". No device writes.";
    try{await listProfiles(library.root);}catch{}
  }catch(e){$("drumStatus").textContent="Preparation stopped: "+e.message;}
});
$("drumRestore").onclick=()=>task(async()=>{
  const key=Number($("drumPad").value),c=connection,library=lib,selected=source;
  const started=performance.now();
  $("drumStatus").textContent="Validating and preparing pad "+key+"...";
  const preventUnload=e=>{e.preventDefault();e.returnValue="";};
  let protectedWrite=false;
  try{
    if(await library.root.requestPermission({mode:"readwrite"})!=="granted")throw Error("Library write permission required");
    const result=await c.restoreDrumPad(key,selected.sounds,{
      saveBackup:(b,p)=>saveDrumBackup(library,b,p),
      confirm:info=>{
        const ok=window.confirm("FM825 experimental drum write — Pad "+key+"\n"+info.oldName+" → "+info.newName+"\n"+info.sectors+" sectors, full original and planned bank saved:\nBackups / "+info.backupPath+"\n\nKeep stable power and USB connected. A failed/interrupted drum write may prevent boot; independent boot recovery is not proven. Do not close this page, switch firmware or power off. Stop playback, release musical keys, return HOME. Hold HOME + SELECT and click OK, then release the chord once writing begins.");
        if(ok){window.addEventListener("beforeunload",preventUnload);protectedWrite=true;}
        return ok;
      },
      progress:(phase,n,t)=>{$("drumStatus").textContent=phase+" "+n+" / "+t+" · Pad "+key;},
    });
    $("drumStatus").textContent=result.state==="verified"?"Pad "+key+" restored: "+result.name+" · "+result.sectors+" sectors · exact full-bank readback and firmware boot CRC checks passed · "+((performance.now()-started)/1000).toFixed(2)+" s including backup, confirmation and verification. Test playback before reboot.":result.state==="unchanged"?"Pad already matches. No device writes.":"Cancelled. No device writes. Backup retained.";
    if(result.state==="verified"){$("differences").replaceChildren();$("compareStatus").textContent="Comparison needs refreshing after restore.";}
    try{await listProfiles(library.root);}catch{}
  }catch(e){$("drumStatus").textContent=e.message;if(c.drumRecoveryRequired){drumRecoveryLock=true;status("Drum recovery required");$("deviceInfo").textContent="Do not power off, disconnect or reboot. Preserve recovery files and report the error.";}}
  finally{if(protectedWrite&&!c.drumRecoveryRequired)window.removeEventListener("beforeunload",preventUnload);}
});
controls();
(async()=>{
  try{savedHandle=await remembered();if(!savedHandle)return;
    if(await savedHandle.queryPermission({mode:"read"})==="granted")await loadLibrary(savedHandle);
    else $("reopen").hidden=false;
  }catch(e){$("libStatus").textContent="Choose library folder to reconnect.";}
})();
