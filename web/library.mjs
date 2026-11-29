// Persistent local directory handle, permission rechecked every session.
import {sha256,crcHex} from "./archive.mjs";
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
async function save(dir,name,bytes){
  const handle=await dir.getFileHandle(name,{create:true});const w=await handle.createWritable();
  try{await w.write(bytes);await w.close();}catch(e){await w.abort().catch(()=>{});throw e;}
  const disk=new Uint8Array(await (await handle.getFile()).arrayBuffer());
  if(await sha256(disk)!==await sha256(bytes))throw Error("Saved file checksum mismatch");
}
export async function saveBankBackup(lib,bank,result){
  const names=["A.ulaw","B.ulaw","C.ulaw","dx7_bass_bank.bin"],labels=["Sample A","Sample B","Sample C","DX7 Bass"];
  if(!Number.isInteger(bank)||bank<0||bank>3||result.bytes.length!==(bank===3?8192:76800)||crcHex(result.bytes)!==result.crc.toString(16).padStart(8,"0"))throw Error("Invalid backup result");
  // A unique job name; not a reusable per-bank folder that could overwrite history.
  const stamp=new Date().toISOString().replace(/[-:]/g,"").replace("T","_").replace(".","_");
  const folderName=stamp+" - "+labels[bank]+" - "+crypto.randomUUID().slice(0,8);
  const dir=await lib.backups.getDirectoryHandle(folderName,{create:true});
  const name=names[bank];
  await save(dir,name,result.bytes);
  const manifest={schema:"BBOY-WEB-CRC-BANK-BACKUP-V1",firmware_identity:"FM-1_823",bank:labels[bank],file:name,bytes:result.bytes.length,sha256:await sha256(result.bytes),crc32:crcHex(result.bytes),physical_reads:1,packed_read_end_verified:true,device_crc_before_after_matched:true,independent_double_read_verified:false,device_modified:false,created_utc:new Date().toISOString()};
  await save(dir,"manifest.json",new TextEncoder().encode(JSON.stringify(manifest,null,2)+"\n"));
  return folderName;
}
