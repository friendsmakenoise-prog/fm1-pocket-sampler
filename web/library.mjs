// Persistent local directory handle, permission rechecked every session.
import {sha256,crcHex,crc32} from "./archive.mjs";
import {cryptDrums,inspectDrums} from "./drum-plan.mjs";
import {songZip} from "./song-sync.mjs";
import {completeZip} from "./complete-project.mjs";
function db(){return new Promise((resolve,reject)=>{
  const r=indexedDB.open("bboy-library",1);r.onupgradeneeded=()=>r.result.createObjectStore("settings");
  r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);
});}
export async function remember(handle){const d=await db();try{await new Promise((resolve,reject)=>{
  const t=d.transaction("settings","readwrite");t.objectStore("settings").put(handle,"library");
  t.oncomplete=resolve;t.onerror=()=>reject(t.error);t.onabort=()=>reject(t.error);
});}finally{d.close();}}
export async function remembered(){const d=await db();try{return await new Promise((resolve,reject)=>{
  const r=d.transaction("settings").objectStore("settings").get("library");r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);
});}finally{d.close();}}
export async function checkLibrary(handle){
  const projects=await handle.getDirectoryHandle("Projects"),backups=await handle.getDirectoryHandle("Backups");
  return {root:handle,projects,backups};
}
export function projectLabel(name){
  const base=name.replace(/\.bboyproj$/i,"");
  const m=base.match(/^(.*?) - (Complete|Song) - ([0-9a-f]{16})$/i);
  const title=m?m[1]:base;
  return {title,kind:m?m[2]:"Project",automatic:/^(before (restore|song)|before_)/i.test(title),suffix:m?m[3].slice(0,6):""};
}
// Use file metadata only, not ZIP decoding or filename guesses. A file
// whose metadata cannot be read stays visible, with unknown date last.
export async function listProjectsByDate(dir){
  const items=[];
  for await(const entry of dir.values()){
    if(entry.kind!=="file"||!entry.name.endsWith(".bboyproj"))continue;
    let modified=null;
    try{const stamp=(await entry.getFile()).lastModified;if(Number.isFinite(stamp)&&stamp>0&&stamp<=8640000000000000)modified=stamp;}catch{}
    items.push({entry,modified});
  }
  items.sort((a,b)=>(b.modified??0)-(a.modified??0)||a.entry.name.localeCompare(b.entry.name));
  return items;
}
export function projectDateLabel(modified){
  if(modified===null)return "Date unavailable";
  return new Intl.DateTimeFormat("en-GB",{day:"2-digit",month:"short",year:"numeric",hour:"2-digit",minute:"2-digit",hour12:false}).format(new Date(modified));
}
async function save(dir,name,bytes){
  const handle=await dir.getFileHandle(name,{create:true});const w=await handle.createWritable();
  try{await w.write(bytes);await w.close();}catch(e){await w.abort().catch(()=>{});throw e;}
  const disk=new Uint8Array(await (await handle.getFile()).arrayBuffer());
  if(await sha256(disk)!==await sha256(bytes))throw Error("Saved file checksum mismatch");
}
export async function saveBankBackup(lib,bank,result){
  if(!["FM-1_823","FM-1_824","FM-1_825","FM-1_826","FM-1_827","FM-1_828","FM-1_829","FM-1_830","FM-1_832","FM-1_833","FM-1_834","FM-1_835","FM-1_836","FM-1_837","FM-1_838","FM-1_840","FM-1_841","FM-1_842","FM-1_843","FM-1_844","FM-1_845","FM-1_846"].includes(result.identity))throw Error("Unsupported backup firmware identity");
  const names=["A.ulaw","B.ulaw","C.ulaw","dx7_bass_bank.bin"],labels=["Sample A","Sample B","Sample C","DX7 Bass"];
  if(!Number.isInteger(bank)||bank<0||bank>3||result.bytes.length!==(bank===3?8192:76800)||crcHex(result.bytes)!==result.crc.toString(16).padStart(8,"0"))throw Error("Invalid backup result");
  // A unique job name; not a reusable per-bank folder that could overwrite history.
  const stamp=new Date().toISOString().replace(/[-:]/g,"").replace("T","_").replace(".","_");
  const folderName=stamp+" - "+labels[bank]+" - "+crypto.randomUUID().slice(0,8);
  const dir=await lib.backups.getDirectoryHandle(folderName,{create:true});
  const name=names[bank];
  await save(dir,name,result.bytes);
  const manifest={schema:"BBOY-WEB-CRC-BANK-BACKUP-V1",firmware_identity:result.identity,bank:labels[bank],file:name,bytes:result.bytes.length,sha256:await sha256(result.bytes),crc32:crcHex(result.bytes),physical_reads:1,packed_read_end_verified:true,device_crc_before_after_matched:true,independent_double_read_verified:false,device_modified:false,created_utc:new Date().toISOString()};
  await save(dir,"manifest.json",new TextEncoder().encode(JSON.stringify(manifest,null,2)+"\n"));
  return folderName;
}

// Catalogue only candidate directories; full content verification happens on open.
// Do not recurse through a selected snapshot's audio files or arbitrary disks.
export async function discoverProfiles(root,{maxDirs=3000,maxDepth=14}={}){
  const profiles=[];let visited=0,truncated=false;
  async function walk(dir,path,depth){
    if(visited>=maxDirs||depth>maxDepth){truncated=true;return;}
    visited++;
    const entries=[];for await(const e of dir.values())entries.push(e);
    const files=new Map(entries.filter(e=>e.kind==="file").map(e=>[e.name,e]));
    let kind=null;
    if(files.has("fm821_sound_backup.json"))kind="Physical sound snapshot";
    else if(files.has("profile_backup.json"))kind="Legacy sound profile";
    else if(files.has("manifest.json")){
      const f=await files.get("manifest.json").getFile();
      if(f.size>0&&f.size<=100000)try{
        const m=JSON.parse(await f.text());
        if(m.schema==="BBOY-FM812-POSTRESTORE-NOR-BACKUP-V1")kind="Four-bank backup";
        else if(m.schema==="BBOY-WEB-DRUM-CRC-BACKUP-V1")kind="Drum backup";
        else if(m.schema==="BBOY-WEB-DRUM-TEST-SOURCE-V1")kind="Synthetic test kit";
        else if(m.schema==="BBOY-WEB-DRUM-EDITED-SOURCE-V1")kind="Prepared one-shot";
        else if(m.schema==="BBOY-WEB-EDITED-BANK-V1")kind="Edited sound";
        else if(m.schema==="BBOY-WEB-CRC-BANK-BACKUP-V1"||m.format==="BBOY-B194-CRC-VERIFIED-BANK-BACKUP-V1")kind="Single-bank backup";
      }catch(e){if(!(e instanceof SyntaxError))throw e;}
    }
    if(kind)profiles.push({path:path||dir.name,kind,handle:dir});
    for(const e of entries.filter(e=>e.kind==="directory").sort((a,b)=>a.name.localeCompare(b.name))){
      if(visited>=maxDirs){truncated=true;break;}
      await walk(e,path?path+"/"+e.name:e.name,depth+1);
    }
  }
  await walk(root,"",0);
  return {profiles,visited,truncated};
}

// Short display label only; the exact path remains the option key.
export function snapshotLabel(path,kind){
  const parts=path.split("/").filter(Boolean);
  const leaf=parts.at(-1)||"Snapshot";
  const parent=parts.at(-2);
  const context=parent==="snapshots"?parts.at(-3):parent;
  return (context&&context!=="Backups"?context+" / ":"")+leaf+" · "+kind;
}

export async function saveDrumBackup(lib,result,plan=null){
  if(!["FM-1_823","FM-1_824","FM-1_825","FM-1_826","FM-1_827","FM-1_828","FM-1_829","FM-1_830","FM-1_832","FM-1_833","FM-1_834","FM-1_835","FM-1_836","FM-1_837","FM-1_838","FM-1_840","FM-1_841","FM-1_842","FM-1_843","FM-1_844","FM-1_845","FM-1_846"].includes(result.identity)||result.raw.length!==229376||result.sectorCRCs.length!==56||result.physicalReads!==1)throw Error("Invalid drum backup");
  const raw=result.raw,plain=cryptDrums(raw);inspectDrums(plain);
  if(!result.sectorCRCs.every((c,i)=>c===crc32(raw.subarray(i*4096,(i+1)*4096))))throw Error("Drum backup CRC mismatch");
  const name=new Date().toISOString().replace(/[-:.]/g,"")+" - Drum backup - "+crypto.randomUUID().slice(0,8);
  const dir=await lib.backups.getDirectoryHandle(name,{create:true}),files={};
  for(const [n,b] of [["drums_raw_encrypted.bin",raw],["drums.bbd1",plain]]){await save(dir,n,b);files[n]={bytes:b.length,sha256:await sha256(b),crc32:crcHex(b)};}
  const manifest={schema:"BBOY-WEB-DRUM-CRC-BACKUP-V1",firmware_identity:result.identity,files,physical_reads:1,sector_crcs:result.sectorCRCs.map(c=>c.toString(16).padStart(8,"0")),device_crc_before_after_matched:true,independent_double_read_verified:false,device_modified:false};
  if(plan){
    if(!Number.isInteger(plan.key)||plan.key<1||plan.key>16||plan.raw.length!==229376||plan.plain.length!==229376||
      crc32(plain)!==plan.oldCRC||crc32(plan.plain)!==plan.newCRC||!cryptDrums(plan.raw).every((v,i)=>v===plan.plain[i]))throw Error("Invalid recovery plan");
    inspectDrums(plan.plain);
    const proposed={};
    for(const [n,b] of [["planned_drums_raw_encrypted.bin",plan.raw],["planned_drums.bbd1",plan.plain]]){await save(dir,n,b);proposed[n]={bytes:b.length,sha256:await sha256(b),crc32:crcHex(b)};}
    const journal={schema:"BBOY-WEB-DRUM-WRITE-PLAN-V1",firmware_identity:result.identity,key:plan.key,old_name:plan.oldName,new_name:plan.newName,old_crc32:plan.oldCRC,new_crc32:plan.newCRC,region_crc16:plan.crc16,sectors:plan.sectors,original:files,planned:proposed,status:"prepared only — not evidence of write or completion"};
    await save(dir,"planned-restore.json",new TextEncoder().encode(JSON.stringify(journal,null,2)+"\n"));
  }
  await save(dir,"manifest.json",new TextEncoder().encode(JSON.stringify(manifest,null,2)+"\n"));return name;
}

export async function saveTestDrumSource(lib,result,plan,originalPath){
  if(!["FM-1_825","FM-1_826","FM-1_827","FM-1_828","FM-1_829","FM-1_830","FM-1_832","FM-1_833","FM-1_834","FM-1_835","FM-1_836","FM-1_837","FM-1_838","FM-1_840","FM-1_841","FM-1_842","FM-1_843","FM-1_844","FM-1_845","FM-1_846"].includes(result.identity)||!originalPath||plan.state!=="prepared"||!Number.isInteger(plan.key)||plan.key<1||plan.key>16||result.raw.length!==229376||plan.raw.length!==229376||plan.plain.length!==229376||
    crc32(cryptDrums(result.raw))!==plan.oldCRC||crc32(plan.plain)!==plan.newCRC||!cryptDrums(plan.raw).every((v,i)=>v===plan.plain[i]))throw Error("Invalid test kit");
  inspectDrums(plan.plain);
  const kits=await lib.root.getDirectoryHandle("Drum Kits",{create:true});
  const name="TEST ONLY - Pad "+String(plan.key).padStart(2,"0")+" - "+crypto.randomUUID();
  const dir=await kits.getDirectoryHandle(name,{create:true}),files={};
  for(const [n,b] of [["drums_raw_encrypted.bin",plan.raw],["drums.bbd1",plan.plain]]){
    await save(dir,n,b);files[n]={bytes:b.length,sha256:await sha256(b),crc32:crcHex(b)};
  }
  const manifest={schema:"BBOY-WEB-DRUM-TEST-SOURCE-V1",source:"synthetic_test_tone",physical_backup:false,device_modified:false,physical_pad:plan.key,original_backup:"Backups/"+originalPath,original_raw_sha256:await sha256(result.raw),files};
  await save(dir,"manifest.json",new TextEncoder().encode(JSON.stringify(manifest,null,2)+"\n"));
  return {dir,path:"Drum Kits/"+name};
}

export async function saveEditedDrumSource(lib,result,plan,originalPath,filename){
  if(!["FM-1_825","FM-1_826","FM-1_827","FM-1_828","FM-1_829","FM-1_830","FM-1_832","FM-1_833","FM-1_834","FM-1_835","FM-1_836","FM-1_837","FM-1_838","FM-1_840","FM-1_841","FM-1_842","FM-1_843","FM-1_844","FM-1_845","FM-1_846"].includes(result.identity)||!originalPath||plan.state!=="prepared"||!Number.isInteger(plan.key)||plan.key<1||plan.key>16||result.raw.length!==229376||plan.raw.length!==229376||plan.plain.length!==229376||
    crc32(cryptDrums(result.raw))!==plan.oldCRC||crc32(plan.plain)!==plan.newCRC||!cryptDrums(plan.raw).every((v,i)=>v===plan.plain[i]))throw Error("Invalid edited kit");
  inspectDrums(plan.plain);
  const kits=await lib.root.getDirectoryHandle("Drum Kits",{create:true});
  const name="Pad "+String(plan.key).padStart(2,"0")+" - "+plan.newName.replace(/[^a-zA-Z0-9 _-]/g," ").trim()+" - "+crypto.randomUUID();
  const dir=await kits.getDirectoryHandle(name,{create:true}),files={};
  for(const [n,b] of [["drums_raw_encrypted.bin",plan.raw],["drums.bbd1",plan.plain]]){
    await save(dir,n,b);files[n]={bytes:b.length,sha256:await sha256(b),crc32:crcHex(b)};
  }
  const manifest={schema:"BBOY-WEB-DRUM-EDITED-SOURCE-V1",source:"local_one_shot",original_filename:String(filename||"").slice(0,255),physical_backup:false,device_modified:false,physical_pad:plan.key,original_backup:"Backups/"+originalPath,original_raw_sha256:await sha256(result.raw),files};
  await save(dir,"manifest.json",new TextEncoder().encode(JSON.stringify(manifest,null,2)+"\n"));
  return {dir,path:"Drum Kits/"+name};
}

export async function saveSong(lib,raw,name="Song"){
  const title=String(name).replace(/[^a-zA-Z0-9 _-]/g," ").trim().slice(0,60)||"Song";
  const file=title+" - "+new Date().toISOString().replace(/[:.]/g,"")+" - "+crypto.randomUUID().slice(0,8)+".bboyproj";
  await save(lib.projects,file,await songZip(raw));return file;
}
export async function saveEditedBank(lib,bank,bytes,name,original=null,metadata=null){
  const file=["A.ulaw","B.ulaw","C.ulaw","dx7_bass_bank.bin"][bank];
  if(!file||bytes.length!==(bank===3?8192:76800))throw Error("Edited bank size invalid");
  const root=await lib.root.getDirectoryHandle(bank===3?"Synth Banks":"Samples",{create:true});
  const title=String(name).replace(/[^a-zA-Z0-9 _-]/g," ").trim().slice(0,50)||"Edited bank";
  const dir=await root.getDirectoryHandle(title+" - "+crypto.randomUUID(),{create:true});
  await save(dir,file,bytes);
  const manifest={schema:"BBOY-WEB-EDITED-BANK-V1",device_modified:false,physical_backup:false,file,bytes:bytes.length,sha256:await sha256(bytes),crc32:crcHex(bytes)};
  if(original){await save(dir,"source-audio.bin",original);manifest.original_sha256=await sha256(original);}
  if(metadata)manifest.sample_preparation=metadata;
  await save(dir,"manifest.json",new TextEncoder().encode(JSON.stringify(manifest,null,2)+"\n"));
  return dir;
}

export async function saveCompleteProject(lib,capture,name){
  const title=String(name).replace(/[^a-zA-Z0-9 _-]/g," ").trim().slice(0,60)||"Project";
  const file=title+" - Complete - "+crypto.randomUUID().replace(/-/g,"").slice(0,16)+".bboyproj";
  await save(lib.projects,file,await completeZip(capture));return file;
}
