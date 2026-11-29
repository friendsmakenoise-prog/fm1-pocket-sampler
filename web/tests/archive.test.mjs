import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {crc32,inspectProject,inspectProfile,compareSounds,unzip,sha256,crcHex} from "../archive.mjs";
import {packedRequest,parsePacked,unpack128,PACKED_READ,PACKED_OPEN,ReadOnlyMidi} from "../protocol.mjs";
import {projectLabel,discoverProfiles,snapshotLabel} from "../library.mjs";
test("CRC32 known vector and comparison",()=>{
  assert.equal(crc32(new TextEncoder().encode("123456789")),0xcbf43926);
  const b=new Uint8Array(76800);
  assert.deepEqual(compareSounds({sounds:new Map([["A.ulaw",b]])},[{op:46,item:0,crc:crc32(b)}]),[{name:"Sample A",bank:0,status:"CRC match"}]);
  assert.equal(compareSounds({sounds:new Map([["A.ulaw",b]])},[{op:46,item:0,unknown:true}])[0].status,"Unknown device state");
});
test("packed read reply and mask constraints",()=>{
  const raw=Array.from({length:128},(_,i)=>255-i),packed=[];
  for(let p=0;p<raw.length;p+=7){const g=raw.slice(p,p+7);packed.push(g.reduce((m,v,i)=>m|((v>>7)<<i),0),...g.map(v=>v&127));}
  assert.deepEqual([...unpack128(packed)],raw);
  const b=[125,66,66,7,96,PACKED_READ,1,0,0,0,0,1,...packed];b.push(127-(b.reduce((a,v)=>a+v,0)&127));
  assert.deepEqual([...parsePacked([240,...b,247],PACKED_READ,1)],raw);
  assert.throws(()=>packedRequest(PACKED_READ,1,3,64));
  assert.throws(()=>packedRequest(PACKED_OPEN,1,0,1));
  packed[144]=127;assert.throws(()=>unpack128(packed));
});
test("catalog display labels do not rename files",()=>{
  assert.deepEqual(projectLabel("Before Restore - Complete - 1234567890abcdef.bboyproj"),{title:"Before Restore",kind:"Complete",automatic:true,suffix:"123456"});
});
test("Python-produced V2 archive and corrupted archive",async()=>{
  const path=process.env.BBOY_WEB_FIXTURE;assert.ok(path,"fixture path missing");
  const raw=new Uint8Array(await readFile(path));
  const project=await inspectProject(raw);
  assert.equal(project.kind,"Complete project");assert.equal(project.sounds.get("A.ulaw").length,76800);
  const bad=raw.slice();bad[0]=0;await assert.rejects(()=>inspectProject(bad));
});

function fakeFolder(name,children){
  return {kind:"directory",name,async *values(){yield* Object.values(children);},async getFileHandle(n){
    if(!children[n]||children[n].kind!=="file"){const e=Error("missing");e.name="NotFoundError";throw e;}return children[n];}};
}
function fakeFile(name,bytes){return {kind:"file",name,async getFile(){return new Blob([bytes]);}};}
test("nested sound snapshots discovered and single-bank backup inspected",async()=>{
  const b=new Uint8Array(76800).fill(17);
  const m={schema:"BBOY-WEB-CRC-BANK-BACKUP-V1",file:"A.ulaw",firmware_identity:"FM-1_823",physical_reads:1,bytes:b.length,sha256:await sha256(b),crc32:crcHex(b),packed_read_end_verified:true,device_crc_before_after_matched:true,device_modified:false};
  const snapshot=fakeFolder("snapshot",{ "manifest.json":fakeFile("manifest.json",JSON.stringify(m)),"A.ulaw":fakeFile("A.ulaw",b)});
  const root=fakeFolder("library",{Backups:fakeFolder("Backups",{snapshot})});
  const found=await discoverProfiles(root);assert.equal(found.profiles.length,1);assert.equal(found.profiles[0].path,"Backups/snapshot");
  const src=await inspectProfile(found.profiles[0].handle);
  assert.equal(src.kind,"Single-bank backup");assert.deepEqual(src.sounds.get("A.ulaw"),b);
  await assert.rejects(()=>inspectProfile(root),/No sound-backup manifest/);
  m.sha256="bad";
  const damaged=fakeFolder("damaged",{"manifest.json":fakeFile("manifest.json",JSON.stringify(m)),"A.ulaw":fakeFile("A.ulaw",b)});
  await assert.rejects(()=>inspectProfile(damaged),/digest mismatch/);
});

test("snapshot labels preserve meaningful context without full path",()=>{
  assert.equal(snapshotLabel("Legacy Imports/01 - Old/profiles/Studio/snapshots/20261129T120000000000Z","Legacy sound profile"),"Studio / 20261129T120000000000Z · Legacy sound profile");
  assert.equal(snapshotLabel("Backups/Before A","Single-bank backup"),"Before A · Single-bank backup");
});
