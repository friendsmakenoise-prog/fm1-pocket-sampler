// Original V2 archive schema. Capture routine must actually perform two complete
// physical reads of every sound and compare the song before/after.
import {BANKS,sha256,crcHex,parseSong,inspectProject} from "./archive.mjs";
import {songZip,storedZip} from "./song-sync.mjs";
import {inspectSynthBank} from "./synth-bank.mjs";
import {cryptDrums,inspectDrums,inspectKit,validateArchivedDrums,CAPS,KEY_TO_VOICE} from "./drum-plan.mjs";
const json=b=>new TextEncoder().encode(JSON.stringify(b,null,2)+"\n");
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const equal=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
export async function kitZip(plain){
  const {pads}=inspectDrums(plain),rows=[],entries=[];
  for(const p of pads){
    rows.push({voice:p.voice,physical_key:p.key,name:p.name,rate_hz:p.rate,length:p.audio.length,capacity:p.cap,sha256:await sha256(p.audio),crc32:crcHex(p.audio)});
    entries.push(["pads/"+String(p.voice).padStart(2,"0")+".ulaw",p.audio]);
  }
  const manifest={format:"BBOY-BETA124-DRUM-KIT-V1",firmware_target:"FM-1_812",transfer_enabled:false,physical_nor_allocation:null,source_c_sha256:null,physical_key_to_internal_voice:KEY_TO_VOICE,layout:{sector_bytes:4096,metadata_sectors:2,pad_sectors:54,total_bytes:229376,fixed_pad_capacity:CAPS},pads:rows};
  const zip=storedZip([["manifest.json",json(manifest)],...entries]);
  await inspectKit(zip);return zip;
}
export async function completeZip(capture){
  const {identity,record,recordAfter,first,second}=capture;
  need(["FM-1_824","FM-1_825","FM-1_826","FM-1_827","FM-1_828","FM-1_829","FM-1_830","FM-1_832","FM-1_833","FM-1_834","FM-1_835","FM-1_836","FM-1_837","FM-1_838","FM-1_840","FM-1_841","FM-1_842","FM-1_843","FM-1_844","FM-1_845","FM-1_846","FM-1_849","FM-1_850","FM-1_851","FM-1_852","FM-1_853","FM-1_854","FM-1_855"].includes(identity)&&record instanceof Uint8Array&&recordAfter instanceof Uint8Array&&equal(record,recordAfter),"Song changed across capture");
  const song=parseSong(record),assets=new Map();
  for(const name of [...BANKS,"drums_raw_encrypted.bin"]){
    const a=first.get(name),b=second.get(name);
    need(a instanceof Uint8Array&&b instanceof Uint8Array&&a.length===(name==="drums_raw_encrypted.bin"?229376:name===BANKS[3]?8192:76800)&&equal(a,b),"Double-read mismatch: "+name);
    assets.set(name,a);
  }
  await inspectSynthBank(assets.get(BANKS[3]));
  const plain=cryptDrums(assets.get("drums_raw_encrypted.bin"));
  assets.set("drums.bbd1",plain);assets.set("drums.bbdk",await kitZip(plain));
  await validateArchivedDrums(assets);
  const files={};for(const [n,b] of assets)files[n]={bytes:b.length,sha256:await sha256(b),crc32:crcHex(b)};
  const physical={schema:"BBOY-FM821-PHYSICAL-SOUND-BACKUP-V1",device_identity:identity,profile:"B-Boy Web complete project",timestamp_utc:new Date().toISOString().replace(/[-:.]/g,"").replace(/(\d{3})Z$/,(_,ms)=>ms+"000Z"),source:"device_USB_07_packed_read_only",physical_double_read_verified:true,pre_and_post_identity_matched:true,device_modified:false,drum_sectors:56,custom_kit_entire_229376_bytes_saved:true,project_snapshot_included:false,full_flash_bootloader_included:false,stock_or_alternate_boot_recovery_proven:false,full_companion_UI_wired:false,firmware_and_drum_recovery_approved:false,files};
  const four={schema:"BBOY-FM812-POSTRESTORE-NOR-BACKUP-V1",firmware:identity,read_only:true,device_modified:false,physical_double_read_verified:true,dx7_format:"BK11+BBS1",dx7_voices:50,bass_voices:10,content:Object.fromEntries(BANKS.map(n=>[n,files[n]]))};
  const payload=new Map([["project/song.bboyproj",await songZip(record)],...[...assets].map(([n,b])=>["sounds/"+n,b]),["sounds/manifest.json",json(four)],["sounds/fm821_sound_backup.json",json(physical)]]);
  const members={};for(const [n,b] of payload)members[n]={bytes:b.length,sha256:await sha256(b)};
  const groups={song:["project/song.bboyproj"],sample_A:["sounds/A.ulaw"],sample_B:["sounds/B.ulaw"],sample_C:["sounds/C.ulaw"],dx7_bass:["sounds/dx7_bass_bank.bin"],drums:["sounds/drums.bbdk","sounds/drums.bbd1","sounds/drums_raw_encrypted.bin"]};
  const abc=new Uint8Array(230400);BANKS.slice(0,3).forEach((n,i)=>abc.set(assets.get(n),i*76800));
  const manifest={format:"BBOY_PROJECT_V2",pairing_provenance:"same_session_song_before_after_sound_capture",joint_live_capture_verified:false,physical_restore_authorized:false,includes_bootloader_or_firmware:false,members,record_sha256:await sha256(record),legacy_project_bank_tag:song.bankSha,fx_included:song.fx,sound_source_identity:identity,sound_snapshot_manifest_sha256:members["sounds/fm821_sound_backup.json"].sha256,actual_ABC_sha256:await sha256(abc),component_sha256:Object.fromEntries(Object.entries(groups).map(([key,names])=>[key,Object.fromEntries(names.map(n=>[n,members[n].sha256]))]))};
  const out=storedZip([...payload,["manifest.json",json(manifest)]]);
  const checked=await inspectProject(out);
  need(equal(checked.song.record,record)&&checked.kind==="Complete project"&&[...assets].every(([n,b])=>equal(checked.sounds.get(n),b)),"Complete archive readback mismatch");
  return out;
}
