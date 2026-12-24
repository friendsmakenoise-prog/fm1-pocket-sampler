// Local archive inspection only. No device write authorisation.
export const BANKS=["A.ulaw","B.ulaw","C.ulaw","dx7_bass_bank.bin"];
export const SOUND_FILES=[...BANKS,"drums_raw_encrypted.bin","drums.bbd1","drums.bbdk"];
const SIZES=[76800,76800,76800,8192,229376,229376];
const V2_NAMES=["project/song.bboyproj",...SOUND_FILES.map(n=>"sounds/"+n),"sounds/manifest.json","sounds/fm821_sound_backup.json"];
const MAX=5_000_000,MEMBER=2_000_000;
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const sameKeys=(obj,keys)=>obj&&typeof obj==="object"&&!Array.isArray(obj)&&Object.keys(obj).sort().join("|")===keys.slice().sort().join("|");
const decoder=new TextDecoder("utf-8",{fatal:true});
export const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,"0")).join("");
export async function sha256(b){return hex(new Uint8Array(await crypto.subtle.digest("SHA-256",b)));}
export function crc32(b){let c=0xffffffff;for(const v of b){c^=v;for(let i=0;i<8;i++)c=(c>>>1)^((c&1)?0xedb88320:0);}return (~c)>>>0;}
export const crcHex=b=>crc32(b).toString(16).padStart(8,"0");
function json(b){need(b&&b.length>0&&b.length<=100000,"Missing or oversized manifest");const x=JSON.parse(decoder.decode(b));need(x&&typeof x==="object"&&!Array.isArray(x),"Manifest must be object");return x;}
async function inflate(data,size){
  const reader=new Blob([data]).stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader();
  const result=new Uint8Array(size);let pos=0;
  try{for(;;){const {value,done}=await reader.read();if(done)break;need(pos+value.length<=size,"ZIP member expanded beyond declared size");result.set(value,pos);pos+=value.length;}}
  finally{await reader.cancel().catch(()=>{});}
  need(pos===size,"Truncated deflate member");return result;
}
export async function unzip(raw,limit=MAX){
  need(raw instanceof Uint8Array&&raw.length>=22&&raw.length<=limit,"Archive size invalid");
  const dv=new DataView(raw.buffer,raw.byteOffset,raw.byteLength);
  const u16=i=>dv.getUint16(i,true),u32=i=>dv.getUint32(i,true);
  // Existing Python archives use ordinary single-disk ZIP, no ZIP64/encryption.
  let end=-1;
  for(let i=raw.length-22;i>=Math.max(0,raw.length-65557);i--)if(u32(i)===0x06054b50&&i+22+u16(i+20)===raw.length){end=i;break;}
  need(end>=0,"ZIP end missing");
  const count=u16(end+10),start=u32(end+16),length=u32(end+12);
  need(u16(end+4)===0&&u16(end+6)===0&&u16(end+8)===count&&count>0&&count<=32&&start+length===end,"Unsupported ZIP directory");
  let pos=start,total=0;const members=new Map(),ranges=[];
  for(let i=0;i<count;i++){
    need(pos+46<=end&&u32(pos)===0x02014b50,"Invalid ZIP central entry");
    const flags=u16(pos+8),method=u16(pos+10),crc=u32(pos+16),packed=u32(pos+20),size=u32(pos+24);
    const n=u16(pos+28),extra=u16(pos+30),comment=u16(pos+32),offset=u32(pos+42);
    need((flags&~0x800)===0&&[0,8].includes(method)&&u16(pos+34)===0,"Unsupported ZIP encoding");
    need(n>0&&pos+46+n+extra+comment<=end&&size>0&&size<=MEMBER&&packed>0,"Invalid ZIP member size");
    const name=decoder.decode(raw.subarray(pos+46,pos+46+n));
    need(!name.includes("\\")&&!name.includes("\0")&&!name.split("/").some(p=>!p||p==="."||p==="..")&&!members.has(name),"Unsafe or duplicate ZIP member");
    total+=size;need(total<=limit,"Archive expanded size exceeds limit");
    need(offset+30<=start&&u32(offset)===0x04034b50,"Missing ZIP local header");
    const ln=u16(offset+26),le=u16(offset+28),begin=offset+30+ln+le,finish=begin+packed;
    need(finish<=start&&u16(offset+6)===flags&&u16(offset+8)===method&&u32(offset+14)===crc&&u32(offset+18)===packed&&u32(offset+22)===size&&ln===n&&decoder.decode(raw.subarray(offset+30,offset+30+ln))===name,"ZIP local/central mismatch");
    need(ranges.every(([a,b])=>finish<=a||offset>=b),"Overlapping ZIP entries");ranges.push([offset,finish]);
    const compressed=raw.subarray(begin,finish);
    const data=method===0?compressed.slice():await inflate(compressed,size);
    need(data.length===size&&crc32(data)===crc,"ZIP member CRC mismatch: "+name);
    members.set(name,data);pos+=46+n+extra+comment;
  }
  need(pos===end,"ZIP directory trailing data");return members;
}
function exactMembers(m,names){need(m.size===names.length&&names.every(n=>m.has(n)),"Unexpected or missing archive member");}
async function verifyRows(rows,names,get,withCRC=false){
  need(sameKeys(rows,names),"Manifest member set mismatch");
  for(const name of names){
    const b=get(name),row=rows[name];
    need(b&&row&&row.bytes===b.length&&row.sha256===await sha256(b),"Content SHA-256/size mismatch: "+name);
    if(withCRC)need(row.crc32===crcHex(b),"Content CRC32 mismatch: "+name);
  }
}
export function parseSong(raw){
  need(raw.length>=56&&raw.length<=7616&&decoder.decode(raw.subarray(0,4))==="BBP1","Invalid BBP1");
  const d=new DataView(raw.buffer,raw.byteOffset,raw.byteLength),u16=i=>d.getUint16(i,true),u32=i=>d.getUint32(i,true);
  need(u16(4)===1&&u16(6)===56&&u32(8)===raw.length&&u16(54)===0,"BBP1 header mismatch");
  const check=raw.slice();check.fill(0,16,20);need(crc32(check)===u32(16),"BBP1 CRC mismatch");
  const count=u16(52);need(count===7||count===8,"BBP1 section count invalid");
  let pos=56,fx=false,samplerModes=false,samplerGates=false;
  for(let i=1;i<=count;i++){
    need(pos+4<=raw.length&&u16(pos)===i,"BBP1 section order invalid");const n=u16(pos+2);pos+=4;
    need(n>0&&pos+n<=raw.length,"BBP1 section truncated");
    const b=raw.subarray(pos,pos+n);
    if(i===3&&n>1010){
      need((n===1050||n===1438)&&b[1010]===83&&b[1011]===77&&b[1012]===48&&b[1013]===49,"Unsupported sampler mode extension");
      const valid=m=>[0,1,2,3,6,7].includes(m);
      need(b.subarray(1014,1050).every(v=>valid(v&15)&&valid(v>>4)),"Invalid saved slice mode");
      samplerModes=true;
      if(n===1438){
        need(b[1050]===83&&b[1051]===71&&b[1052]===48&&b[1053]===49,"Invalid sampler gate extension");
        for(let j=1054;j<1438;j+=2)need((b[j]|b[j+1]<<8)<=6144,"Invalid saved gate duration");
        samplerGates=true;
      }
    }
    if(i===5){
      need(n===36||n===78,"Mixer section invalid");fx=n===78;
      if(fx){const v=b.subarray(36),signed=x=>x<128?x:x-256;
        need([...v.slice(0,6),...v.slice(38)].every(x=>Math.abs(signed(x))<=100)&&v.slice(6,30).every(x=>x<=100)&&v[30]<=5&&v[31]<=78&&v[32]<=100&&v[33]<=100&&v[34]<16&&v[35]<=250&&v[36]>=40&&v[36]<=250&&v[37]<=1,"FX values invalid");}
    }
    if(i===8){
      need(n>=12&&b[0]===1,"ARP header invalid");const f=b[1]|b[2]<<8,ba=b[3]|b[4]<<8;
      need(f<=256&&ba<=256&&n===12+5*f+4*ba&&b[5]<=6&&b.slice(6,12).every(x=>Math.abs(x<128?x:x-256)<=26),"ARP bounds invalid");
      let j=12;for(let k=0;k<f;k++,j+=5)need(b[j+2]<=26&&b[j+3]>0&&b[j+4]<=127,"FM ARP event invalid");
      for(let k=0;k<ba;k++,j+=4)need(b[j+2]<=26&&b[j+3]>0,"Bass ARP event invalid");
    }
    pos+=n;
  }
  need(pos===raw.length,"BBP1 trailing bytes");return {bankSha:hex(raw.subarray(20,52)),fx,generation:u32(12),...(samplerModes?{samplerModes:true}:{}),...(samplerGates?{samplerGates:true}:{})};
}
// Exact capabilities, never accept an unknown newer identity by numeric range.
export function requireSongFirmware(song,id){
  if(song?.samplerGates&&id!=="FM-1_831")throw Error("Recorded sampler gates require FM831-compatible firmware; no writes.");
  if(song?.samplerModes&&!["FM-1_830","FM-1_831","FM-1_832","FM-1_833","FM-1_834","FM-1_835","FM-1_836","FM-1_837","FM-1_838","FM-1_840","FM-1_841","FM-1_842","FM-1_843","FM-1_844","FM-1_845","FM-1_846","FM-1_849","FM-1_850","FM-1_851","FM-1_852","FM-1_853","FM-1_854","FM-1_855","FM-1_856","FM-1_857","FM-1_858"].includes(id))throw Error("Saved slice modes require FM830-compatible firmware; no writes.");
}
async function songArchive(m){
  const meta=json(m.get("manifest.json")),raw=m.get("song.bbp1");
  need(meta.format==="BBOY_PROJECT_V1"&&raw&&meta.record==="song.bbp1","Invalid song archive");
  const parsed=parseSong(raw);
  need(meta.song_sha256===await sha256(raw)&&meta.bank_sha256===parsed.bankSha,"Song digest mismatch");
  const assets=meta.assets_sha256;need(assets&&typeof assets==="object"&&!Array.isArray(assets),"Missing asset hashes");
  const names=Object.keys(assets),allowed=["A.ulaw","A.json","B.ulaw","B.json","C.ulaw","C.json","ABC_3track_14400_ulaw.bank","bank_manifest.json"].map(n=>"bank/"+n);
  exactMembers(m,["manifest.json","song.bbp1",...names]);
  for(const n of names)need(allowed.includes(n)&&assets[n]===await sha256(m.get(n)),"Embedded bank asset mismatch");
  if(meta.embedded_bank){need(sameKeys(assets,allowed),"Incomplete embedded bank");
    const bank=m.get("bank/ABC_3track_14400_ulaw.bank");need(bank.length===230400&&await sha256(bank)===parsed.bankSha,"Embedded bank digest mismatch");}
  return {...parsed,record:raw};
}
async function soundManifest(get,kind){
  const meta=json(get(kind==="physical"?"fm821_sound_backup.json":"profile_backup.json"));
  if(kind==="physical"){
    need(meta.schema==="BBOY-FM821-PHYSICAL-SOUND-BACKUP-V1"&&["FM-1_821","FM-1_822","FM-1_823","FM-1_824","FM-1_825","FM-1_826","FM-1_827","FM-1_828","FM-1_829","FM-1_830","FM-1_832","FM-1_833","FM-1_834","FM-1_835","FM-1_836","FM-1_837","FM-1_838","FM-1_840","FM-1_841","FM-1_842","FM-1_843","FM-1_844","FM-1_845","FM-1_846","FM-1_849","FM-1_850","FM-1_851","FM-1_852","FM-1_853","FM-1_854","FM-1_855","FM-1_856","FM-1_857","FM-1_858"].includes(meta.device_identity)&&["device_USB_03_04_05_read_only","device_USB_07_packed_read_only"].includes(meta.source)&&meta.physical_double_read_verified===true&&meta.pre_and_post_identity_matched===true&&meta.device_modified===false&&meta.firmware_and_drum_recovery_approved===false&&meta.project_snapshot_included===false&&meta.full_flash_bootloader_included===false,"Unsupported physical sound manifest");
  }else{
    need(meta.schema==="BBOY-FM816-PROFILE-BACKUP-V1"&&["FM-1_816","FM-1_821","FM-1_822","FM-1_823","FM-1_824","FM-1_825","FM-1_826","FM-1_827","FM-1_828","FM-1_829","FM-1_830","FM-1_832","FM-1_833","FM-1_834","FM-1_835","FM-1_836","FM-1_837","FM-1_838","FM-1_840","FM-1_841","FM-1_842","FM-1_843","FM-1_844","FM-1_845","FM-1_846","FM-1_849","FM-1_850","FM-1_851","FM-1_852","FM-1_853","FM-1_854","FM-1_855","FM-1_856","FM-1_857","FM-1_858"].includes(meta.firmware_identity)&&meta.hardware_modified===false&&meta.source==="physical_USB_read_only"&&meta.drum_restore_requires_fw_compatibility===true,"Unsupported legacy profile");
  }
  const names=Object.keys(meta.files||{});
  need(names.every(n=>SOUND_FILES.includes(n))&&["drums_raw_encrypted.bin","drums.bbd1","drums.bbdk"].every(n=>names.includes(n)),"Sound manifest member mismatch");
  if(kind==="physical")need(sameKeys(meta.files,SOUND_FILES),"Incomplete physical snapshot");
  await verifyRows(meta.files,names,get,kind==="physical");
  for(let i=0;i<SIZES.length;i++)if(names.includes(SOUND_FILES[i]))need(get(SOUND_FILES[i]).length===SIZES[i],"Sound bank size mismatch");
  if(kind==="physical"||meta.full_four_bank_archive_ready){
    const four=json(get("manifest.json"));
    need(four.schema==="BBOY-FM812-POSTRESTORE-NOR-BACKUP-V1"&&four.read_only===true&&four.device_modified===false&&four.physical_double_read_verified===true&&four.dx7_format==="BK11+BBS1"&&four.dx7_voices===50&&four.bass_voices===10,"Invalid four-bank manifest");
    await verifyRows(four.content,BANKS,get);
  }
  return {identity:meta.device_identity||meta.firmware_identity,sounds:new Map(names.map(n=>[n,get(n)]))};
}
export async function inspectProject(raw){
  const m=await unzip(raw),meta=json(m.get("manifest.json"));
  if(meta.format==="BBOY_PROJECT_V1")return {kind:"Song only",song:await songArchive(m),sounds:new Map()};
  need(meta.format==="BBOY_PROJECT_V2","Unsupported project format");
  exactMembers(m,["manifest.json",...V2_NAMES]);await verifyRows(meta.members,V2_NAMES,n=>m.get(n));
  need(["owner_selected_existing_archives","same_session_song_before_after_sound_capture"].includes(meta.pairing_provenance)&&meta.physical_restore_authorized===false&&meta.includes_bootloader_or_firmware===false&&meta.joint_live_capture_verified===false,"Invalid project provenance");
  const song=await songArchive(await unzip(m.get("project/song.bboyproj"),1048576));
  const result=await soundManifest(n=>m.get("sounds/"+n),"physical");
  need(meta.record_sha256===await sha256(song.record)&&meta.legacy_project_bank_tag===song.bankSha&&meta.fx_included===song.fx&&meta.sound_source_identity===result.identity&&meta.sound_snapshot_manifest_sha256===await sha256(m.get("sounds/fm821_sound_backup.json")),"Project summary disagrees with embedded content");
  const abc=new Uint8Array(230400);BANKS.slice(0,3).forEach((n,i)=>abc.set(result.sounds.get(n),i*76800));
  need(meta.actual_ABC_sha256===await sha256(abc),"Combined ABC digest mismatch");
  const comps={song:["project/song.bboyproj"],sample_A:["sounds/A.ulaw"],sample_B:["sounds/B.ulaw"],sample_C:["sounds/C.ulaw"],dx7_bass:["sounds/dx7_bass_bank.bin"],drums:["sounds/drums.bbdk","sounds/drums.bbd1","sounds/drums_raw_encrypted.bin"]};
  need(sameKeys(meta.component_sha256,Object.keys(comps)),"Component manifest mismatch");
  for(const [key,names] of Object.entries(comps)){need(sameKeys(meta.component_sha256[key],names),"Component member mismatch");for(const n of names)need(meta.component_sha256[key][n]===await sha256(m.get(n)),"Component digest mismatch");}
  return {kind:"Complete project",song,...result};
}
export async function inspectProfile(dir){
  const blobs=new Map();
  for(const n of [...SOUND_FILES,"manifest.json","profile_backup.json","fm821_sound_backup.json"]){
    let handle;try{handle=await dir.getFileHandle(n);}catch(e){if(e.name==="NotFoundError")continue;throw e;}
    const file=await handle.getFile();need(file.size>0&&file.size<=MEMBER,"Profile file size invalid");blobs.set(n,new Uint8Array(await file.arrayBuffer()));
  }
  if(blobs.has("fm821_sound_backup.json")||blobs.has("profile_backup.json")){
    const kind=blobs.has("fm821_sound_backup.json")?"physical":"legacy";
    return {kind:"Sound profile",song:null,...await soundManifest(n=>blobs.get(n),kind)};
  }
  need(blobs.has("manifest.json"),"No sound-backup manifest in this folder. Choose a snapshot or browse the library profiles.");
  const m=json(blobs.get("manifest.json"));
  if(m.schema==="BBOY-FM812-POSTRESTORE-NOR-BACKUP-V1"){
    need(m.read_only===true&&m.device_modified===false&&m.physical_double_read_verified===true&&m.dx7_format==="BK11+BBS1"&&m.dx7_voices===50&&m.bass_voices===10&&typeof m.firmware==="string"&&m.firmware.startsWith("FM-1_"),"Invalid four-bank manifest");
    await verifyRows(m.content,BANKS,n=>blobs.get(n));
    BANKS.forEach((n,i)=>need(blobs.get(n).length===SIZES[i],"Sound bank size mismatch"));
    return {kind:"Four-bank sound backup",song:null,identity:m.firmware,sounds:new Map(BANKS.map(n=>[n,blobs.get(n)]))};
  }
  if(m.schema==="BBOY-WEB-EDITED-BANK-V1"){
    const i=BANKS.indexOf(m.file),b=blobs.get(m.file);
    need(i>=0&&b&&b.length===SIZES[i]&&m.bytes===b.length&&m.sha256===await sha256(b)&&m.crc32===crcHex(b)&&m.device_modified===false&&m.physical_backup===false,"Invalid edited bank");
    return {kind:"Edited sound (local)",song:null,sounds:new Map([[m.file,b]])};
  }
  if(m.schema==="BBOY-WEB-DRUM-TEST-SOURCE-V1"){
    const names=["drums_raw_encrypted.bin","drums.bbd1"];
    need(m.source==="synthetic_test_tone"&&m.physical_backup===false&&m.device_modified===false&&Number.isInteger(m.physical_pad)&&m.physical_pad>=1&&m.physical_pad<=16&&typeof m.original_backup==="string"&&/^Backups\/[^/\\]+$/.test(m.original_backup)&&/^[0-9a-f]{64}$/.test(m.original_raw_sha256),"Invalid synthetic test source manifest");
    await verifyRows(m.files,names,n=>blobs.get(n),true);
    need(names.every(n=>blobs.get(n).length===229376),"Invalid test kit size");
    return {kind:"Synthetic test kit (not a hardware backup)",song:null,testPad:m.physical_pad,originalBackup:m.original_backup,sounds:new Map(names.map(n=>[n,blobs.get(n)]))};
  }
  if(m.schema==="BBOY-WEB-DRUM-EDITED-SOURCE-V1"){
    const names=["drums_raw_encrypted.bin","drums.bbd1"];
    need(m.source==="local_one_shot"&&m.physical_backup===false&&m.device_modified===false&&Number.isInteger(m.physical_pad)&&m.physical_pad>=1&&m.physical_pad<=16&&typeof m.original_backup==="string"&&/^Backups\/[^/\\]+$/.test(m.original_backup)&&/^[0-9a-f]{64}$/.test(m.original_raw_sha256),"Invalid edited one-shot manifest");
    await verifyRows(m.files,names,n=>blobs.get(n),true);
    need(names.every(n=>blobs.get(n).length===229376),"Invalid edited kit size");
    return {kind:"Prepared one-shot (local)",song:null,testPad:m.physical_pad,originalBackup:m.original_backup,sounds:new Map(names.map(n=>[n,blobs.get(n)]))};
  }
  if(m.schema==="BBOY-WEB-DRUM-CRC-BACKUP-V1"){
    const names=["drums_raw_encrypted.bin","drums.bbd1"];
    need(["FM-1_823","FM-1_824","FM-1_825","FM-1_826","FM-1_827","FM-1_828","FM-1_829","FM-1_830","FM-1_832","FM-1_833","FM-1_834","FM-1_835","FM-1_836","FM-1_837","FM-1_838","FM-1_840","FM-1_841","FM-1_842","FM-1_843","FM-1_844","FM-1_845","FM-1_846","FM-1_849","FM-1_850","FM-1_851","FM-1_852","FM-1_853","FM-1_854","FM-1_855","FM-1_856","FM-1_857","FM-1_858"].includes(m.firmware_identity)&&m.physical_reads===1&&m.device_crc_before_after_matched===true&&m.device_modified===false&&Array.isArray(m.sector_crcs)&&m.sector_crcs.length===56,"Invalid drum backup manifest");
    await verifyRows(m.files,names,n=>blobs.get(n),true);
    const raw=blobs.get(names[0]);need(names.every(n=>blobs.get(n).length===229376)&&m.sector_crcs.every((c,i)=>c===crcHex(raw.subarray(i*4096,(i+1)*4096))),"Drum backup sector mismatch");
    return {kind:"Drum backup",song:null,identity:m.firmware_identity,sounds:new Map(names.map(n=>[n,blobs.get(n)]))};
  }
  if(m.schema==="BBOY-WEB-CRC-BANK-BACKUP-V1"||m.format==="BBOY-B194-CRC-VERIFIED-BANK-BACKUP-V1"){
    const i=BANKS.indexOf(m.file);
    need(i>=0&&["FM-1_823","FM-1_824","FM-1_825","FM-1_826","FM-1_827","FM-1_828","FM-1_829","FM-1_830","FM-1_832","FM-1_833","FM-1_834","FM-1_835","FM-1_836","FM-1_837","FM-1_838","FM-1_840","FM-1_841","FM-1_842","FM-1_843","FM-1_844","FM-1_845","FM-1_846","FM-1_849","FM-1_850","FM-1_851","FM-1_852","FM-1_853","FM-1_854","FM-1_855","FM-1_856","FM-1_857","FM-1_858"].includes(m.firmware_identity)&&m.physical_reads===1,"Invalid single-bank backup manifest");
    const b=blobs.get(m.file);
    need(b&&b.length===SIZES[i]&&m.bytes===b.length&&m.sha256===await sha256(b)&&m.crc32===crcHex(b),"Single-bank backup digest mismatch");
    if(m.schema)need(m.packed_read_end_verified===true&&m.device_crc_before_after_matched===true&&m.device_modified===false,"Unverified packed backup");
    else need(m.physical_read_end_verified===true&&m.independent_device_crc_matched===true,"Unverified legacy backup");
    return {kind:"Single-bank backup",song:null,identity:m.firmware_identity,sounds:new Map([[m.file,b]])};
  }
  throw Error("This folder contains a different manifest type. Choose a sound snapshot.");
}
export function compareSounds(source,inventory){
  const rows=[];
  BANKS.forEach((n,i)=>{
    const b=source.sounds.get(n),live=inventory.find(r=>r.op===0x2e&&r.item===i);
    if(b)rows.push({name:["Sample A","Sample B","Sample C","DX7 + Bass"][i],bank:i,status:!live||live.unknown?"Unknown device state":crc32(b)===live.crc?"CRC match":"Different"});
  });
  const raw=source.sounds.get("drums_raw_encrypted.bin");
  if(raw){
    let unknown=0,different=0;
    for(let i=0;i<56;i++){const live=inventory.find(r=>r.op===0x2f&&r.item===i);if(!live||live.unknown)unknown++;else if(crc32(raw.subarray(i*4096,(i+1)*4096))!==live.crc)different++;}
    rows.push({name:"Drum kit",status:unknown?"Unknown device sectors":different?different+" raw sectors differ":"CRC match"});
  }
  return rows;
}
