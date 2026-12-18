#!/usr/bin/env node
/**
 * B297 pre-FM856 offline COMPLETE B-Boy project backup inspector.
 *
 * Does NOT connect to FM-1, request MIDI, modify files or permit flash.
 * Reuses the EXISTING Companion archive parser, including every sound
 * member/manifest SHA and nested BBP1/CRC check. A valid local backup
 * is not proof it is fresh or equal to the currently attached device.
 */
import {readFile,stat} from "node:fs/promises";
import {createHash} from "node:crypto";
import {pathToFileURL} from "node:url";
import {resolve} from "node:path";
import {inspectProject} from "../web/archive.mjs";

export const REQUIRED_SOUNDS=[
  ["A.ulaw",76800],["B.ulaw",76800],["C.ulaw",76800],
  ["dx7_bass_bank.bin",8192],
  ["drums_raw_encrypted.bin",229376],["drums.bbd1",229376],
  ["drums.bbdk",null],
];
export const CANDIDATE_FM856_SHA="178024628fdf28d327d434feff31654a76fd7c38181e103614e7b95f9980d4dc";
export const FM854_ROLLBACK_SHA="6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf";
const digest=data=>createHash("sha256").update(data).digest("hex");
export function require_(yes,reason){
  if(!yes)throw Error("STOP B297: "+reason);
}
export async function checkCompleteBackup(raw,expectedIdentity="FM-1_855"){
  require_(raw instanceof Uint8Array && raw.length>0 && raw.length<=5_000_000,
          "missing or oversized project archive");
  require_(expectedIdentity==="FM-1_855",
          "this preflight is exclusively for a complete CURRENT FM855 backup");
  const result=await inspectProject(raw);
  require_(result.kind==="Complete project",
          "song-only .bboyproj is insufficient; save COMPLETE project with all sounds");
  require_(result.identity===expectedIdentity,
          "snapshot identity is not FM-1_855; cannot certify current device backup");
  require_(result.song && result.song.record?.length>=56,
          "no saved song data in complete project");
  require_(result.sounds instanceof Map,"archive contains no validated sound snapshot");
  const sounds={};
  for(const [name,exact] of REQUIRED_SOUNDS){
    const b=result.sounds.get(name);
    require_(b instanceof Uint8Array && b.length>0,
            "complete project is missing "+name);
    require_(exact===null||b.length===exact,
            "sound bank size mismatch "+name);
    sounds[name]={bytes:b.length,sha256:digest(b)};
  }
  return {
    status:"PASS B297 COMPLETE LOCAL FM855 PROJECT ARCHIVE INTEGRITY - READ ONLY",
    complete_archive_integrity_passed:true,
    stored_source_identity:result.identity,
    project_record_bytes:result.song.record.length,
    project_record_sha256:digest(result.song.record),
    complete_backup_file_sha256:digest(raw),
    complete_backup_bytes:raw.length,
    sound_members:sounds,
    checked_sound_member_count:Object.keys(sounds).length,
    candidate_FM856_sha256:CANDIDATE_FM856_SHA,
    exact_FM854_rollback_sha256:FM854_ROLLBACK_SHA,
    current_fm855_device_contents_match_proven:false,
    backup_was_captured_immediately_before_trial_proven:false,
    second_independent_backup_copy_verified:false,
    full_NOR_or_bootloader_backup_included:false,
    post_upgrade_restore_proven:false,
    flash_approved:false,device_access:false,firmware_generated:false,
  };
}

async function main(){
  require_(process.argv.length===3,
    'usage: node scripts/beta297_fm856_complete_backup_check.mjs "/path/to/complete-project.bboyproj"');
  const path=resolve(process.argv[2]);
  require_(path.endsWith(".bboyproj"),"select an existing .bboyproj complete archive");
  const s=await stat(path);
  require_(s.isFile() && s.size>0 && s.size<=5_000_000,
    "project path is not a valid readable complete backup");
  const b=new Uint8Array(await readFile(path));
  const result=await checkCompleteBackup(b);
  // Only read archive contents and print SHA/size evidence. Never copy
  // user music to GitHub or output new ROM/firmware/project files.
  process.stdout.write(JSON.stringify(result,null,2)+"\n");
  process.stdout.write("READ-ONLY validation. NO FLASH APPROVAL. Verify a second independent copy.\n");
}
if(process.argv[1] && pathToFileURL(resolve(process.argv[1])).href===import.meta.url){
  main().catch(e=>{console.error("STOP B297:",e.message);process.exitCode=1;});
}
