import {ReadOnlyMidi,IDENTITY,BANK_CRC} from "./protocol.mjs";
const $=id=>document.getElementById(id);
let access,connection,busy=false;
function status(t){$("state").textContent=t;}
function controls(){
  $("access").disabled=busy||!!access;
  $("in").disabled=busy||!access||!!connection;
  $("out").disabled=busy||!access||!!connection;
  $("connect").disabled=busy||!!connection||!$("in").value||!$("out").value;
  $("disconnect").disabled=busy||!connection;
  $("inventory").disabled=busy||connection?.identity!==IDENTITY;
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
$("library").onclick=async()=>{
  try{
    if(!window.showDirectoryPicker)throw Error("Local folder access unavailable in this browser.");
    const dir=await window.showDirectoryPicker({mode:"read"});
    const projects=await dir.getDirectoryHandle("Projects");$("projects").replaceChildren();
    const names=[];for await(const entry of projects.values())if(entry.kind==="file"&&entry.name.endsWith(".bboyproj"))names.push(entry.name);
    for(const name of names.sort()){const li=document.createElement("li");li.textContent=name;$("projects").append(li);}
    $("libStatus").textContent=dir.name+" · "+names.length+" project archives (not yet validated)";
  }catch(err){if(err.name!=="AbortError")$("libStatus").textContent=err.message;}
};
controls();