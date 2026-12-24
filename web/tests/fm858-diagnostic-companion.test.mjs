import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {readFile} from "node:fs/promises";
import {supportedIdentity,packedWriteIdentity,drumWriteIdentity} from "../protocol.mjs";
import {requireSongFirmware,crc32} from "../archive.mjs";
import {completeZip} from "../complete-project.mjs";
import {saveBankBackup,saveDrumBackup} from "../library.mjs";

class FakeDir{
  constructor(){this.dirs=new Map();this.files=new Map();}
  async getDirectoryHandle(n,{create=false}={}){
    if(!this.dirs.has(n)){
      if(!create)throw Error("No such directory");
      this.dirs.set(n,new FakeDir());
    }
    return this.dirs.get(n);
  }
  async getFileHandle(n,{create=false}={}){
    if(!this.files.has(n)){
      if(!create)throw Error("No such file");
      this.files.set(n,{data:null});
    }
    const f=this.files.get(n);
    return {async createWritable(){return {
        async write(data){f.data=new Uint8Array(data);},async close(){},
        async abort(){f.data=null;}
      };},
      async getFile(){return {async arrayBuffer(){return f.data.slice().buffer;}};}
    };
  }
}
test("B318 exact FM858 allowlists preserve older FM857 and fail-closed unknowns",()=>{
  for(const id of ["FM-1_855","FM-1_856","FM-1_857","FM-1_858"]){
    assert.equal(supportedIdentity(id),true);
    assert.equal(packedWriteIdentity(id),true);
    assert.equal(drumWriteIdentity(id),true);
    assert.doesNotThrow(()=>requireSongFirmware({samplerModes:true,samplerGates:false},id));
    assert.throws(()=>requireSongFirmware({samplerModes:true,samplerGates:true},id),/FM831/);
  }
  for(const id of ["FM-1_859","FM-1_858x","FM-1_858 ","FM-1_85","FM-1_839",
                   "FM-1_847","FM-1_848","FM-1_994",null,""]){
    assert.equal(supportedIdentity(id),false);
    assert.equal(packedWriteIdentity(id),false);
    assert.equal(drumWriteIdentity(id),false);
  }
});
test("B318 FM858 complete-project capture still checks matched song and valid record",async()=>{
  const raw=new Uint8Array([1,2,3]);
  const capture={identity:"FM-1_858",record:raw,recordAfter:raw,
                 first:new Map(),second:new Map()};
  await assert.rejects(completeZip(capture),/Invalid BBP1/);
  await assert.rejects(completeZip({...capture,recordAfter:new Uint8Array([1,2,4])}),
                       /Song changed across capture/);
  await assert.rejects(completeZip({...capture,identity:"FM-1_859"}),
                       /Unsupported firmware for complete project capture/);
});
test("B318 FM858 physical Sample C backup retains original bytes and matched CRC",async()=>{
  const root=new FakeDir();
  const data=new Uint8Array(76800).fill(0xc3);
  const path=await saveBankBackup({backups:root},2,
      {identity:"FM-1_858",bytes:data,crc:crc32(data)});
  const archive=root.dirs.get(path);
  assert.ok(archive);
  assert.deepEqual(archive.files.get("C.ulaw").data,data);
  const manifest=JSON.parse(new TextDecoder().decode(archive.files.get("manifest.json").data));
  assert.equal(manifest.firmware_identity,"FM-1_858");
  assert.equal(manifest.packed_read_end_verified,true);
  assert.equal(manifest.device_modified,false);
  await assert.rejects(saveBankBackup({backups:root},2,
       {identity:"FM-1_859",bytes:data,crc:crc32(data)}),
       /Unsupported backup firmware identity/);
});
test("B318 FM858 read-only drum backup preserves 56 physical sector CRCs",async()=>{
  const input=process.env.BBOY_WEB_DRUM_DIR;
  assert.ok(input,"B318 offline drum fixture must be configured");
  const raw=new Uint8Array(await readFile(input+"/drum-old.raw"));
  const sectorCRCs=Array.from({length:56},(_,i)=>crc32(raw.subarray(i*4096,(i+1)*4096)));
  const root=new FakeDir();
  const saved=await saveDrumBackup({backups:root},
     {identity:"FM-1_858",raw,sectorCRCs,physicalReads:1});
  const dir=root.dirs.get(saved);
  assert.ok(dir);
  const manifest=JSON.parse(new TextDecoder().decode(dir.files.get("manifest.json").data));
  assert.equal(manifest.firmware_identity,"FM-1_858");
  assert.equal(manifest.device_modified,false);
  assert.deepEqual(manifest.sector_crcs.map(s=>s.toLowerCase()),
       sectorCRCs.map(s=>s.toString(16).padStart(8,"0")), "Sector CRC archive proves 56 sectors");
  await assert.rejects(saveDrumBackup({backups:root},
      {identity:"FM-1_859",raw,sectorCRCs,physicalReads:1}),
      /Invalid drum backup/);
});
test("B318 existing Web 0.3.36 and FM858 review launcher never contain a flash uploader",()=>{
  const page=readFileSync(new URL("../index.html",import.meta.url),"utf8");
  const app=readFileSync(new URL("../app.mjs",import.meta.url),"utf8");
  const runner=readFileSync(new URL("../../scripts/start-bboy-companion-fm858.sh",import.meta.url),"utf8");
  const srv=readFileSync(new URL("../../scripts/serve-bboy-companion.py",import.meta.url),"utf8");
  assert.match(page,/B-BOY \/ WEB 0\.3\.36/);
  assert.match(page,/FM849–858 packed restore/);
  assert.match(page,/No firmware updater/);
  assert.match(page,/src="app.mjs\?v=0\.3\.36"/);
  assert.match(app,/FM855\/856\/857\/858 trial/);
  assert.match(runner,/FM-1_857/);
  assert.match(runner,/FM-1_858/);
  assert.match(runner,/No firmware flashing/);
  assert.match(runner,/serve-bboy-companion\.py/);
  assert.match(srv,/127\.0\.0\.1/);
  assert.match(srv,/no-store, max-age=0/);
});
