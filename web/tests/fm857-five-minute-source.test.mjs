import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {readFile} from "node:fs/promises";
import {crc32} from "../archive.mjs";
import {saveBankBackup,saveDrumBackup} from "../library.mjs";
import {supportedIdentity,packedWriteIdentity,drumWriteIdentity} from "../protocol.mjs";
import {MAX_SOURCE_SECONDS,MAX_SOURCE_BYTES,MAX_DECODED_FRAMES,
        checkSourceFile,checkDecodedSource,makePeaks,waveExtrema} from "../audio-preview.mjs";
import {prepareSample,CAP,RATE} from "../sample-edit.mjs";

class FakeDir{
  constructor(name="Library"){this.name=name;this.dirs=new Map();this.files=new Map();}
  async getDirectoryHandle(name,{create=false}={}){
    if(!this.dirs.has(name)){
      if(!create)throw Error("missing directory");
      this.dirs.set(name,new FakeDir(name));
    }
    return this.dirs.get(name);
  }
  async getFileHandle(name,{create=false}={}){
    if(!this.files.has(name)){
      if(!create)throw Error("missing file");
      this.files.set(name,{bytes:null});
    }
    const file=this.files.get(name);
    return {
      async createWritable(){
        return {async write(bytes){file.bytes=new Uint8Array(bytes);},
          async close(){},async abort(){file.bytes=null;}};
      },
      async getFile(){return {async arrayBuffer(){return file.bytes.slice().buffer;}};}
    };
  }
}
test("Web 0.3.36 occupied Sample C local backup accepts exact FM857 before any restore",async()=>{
  const backup=new FakeDir("Backups"),bytes=new Uint8Array(76800).fill(0xab);
  const saved=await saveBankBackup({backups:backup},2,{identity:"FM-1_857",bytes,crc:crc32(bytes)});
  const folder=backup.dirs.get(saved);
  assert.ok(folder,"verified device bank was saved to a unique folder");
  assert.deepEqual(folder.files.get("C.ulaw").bytes,bytes);
  const m=JSON.parse(new TextDecoder().decode(folder.files.get("manifest.json").bytes));
  assert.equal(m.firmware_identity,"FM-1_857");
  assert.equal(m.file,"C.ulaw");
  assert.equal(m.bytes,76800);
  assert.equal(m.device_modified,false);
  assert.equal(m.packed_read_end_verified,true);
  for(const bad of ["FM-1_859","FM-1_857x","FM-1_839","FM-1_994",null]){
    await assert.rejects(
      saveBankBackup({backups:backup},2,{identity:bad,bytes,crc:crc32(bytes)}),
      /Unsupported backup firmware identity/);
  }
  assert.equal(backup.dirs.size,1,"unsupported firmware made no folder");
});
test("Web 0.3.36 drum backup accepts FM857, keeping sector CRC and physical-read proof",async()=>{
  const file=process.env.BBOY_WEB_DRUM_DIR+"/drum-old.raw";
  const raw=new Uint8Array(await readFile(file));
  const sectorCRCs=Array.from({length:56},(_,i)=>crc32(raw.subarray(i*4096,(i+1)*4096)));
  const backups=new FakeDir("Backups");
  const saved=await saveDrumBackup({backups},
      {identity:"FM-1_857",raw,sectorCRCs,physicalReads:1});
  assert.ok(backups.dirs.get(saved).files.get("manifest.json").bytes);
  assert.equal(backups.dirs.get(saved).files.get("drums_raw_encrypted.bin").bytes.length,229376);
  await assert.rejects(saveDrumBackup({backups},
      {identity:"FM-1_859",raw,sectorCRCs,physicalReads:1}),/Invalid drum backup/);
});
test("FM857 transfer and backups share exact gates, not an FM number range",()=>{
  for(const id of ["FM-1_855","FM-1_856","FM-1_857"]){
    assert.equal(supportedIdentity(id),true);
    assert.equal(packedWriteIdentity(id),true);
    assert.equal(drumWriteIdentity(id),true);
  }
  for(const id of ["FM-1_859","FM-1_839","FM-1_847","FM-1_848","FM-1_857extra"]){
    assert.equal(supportedIdentity(id),false);
    assert.equal(packedWriteIdentity(id),false);
    assert.equal(drumWriteIdentity(id),false);
  }
});
test("Five-minute source preview is independent of fixed A/B/C device bank length",()=>{
  assert.equal(MAX_SOURCE_SECONDS,300);
  assert.equal(MAX_SOURCE_BYTES,128*1024*1024);
  assert.equal(MAX_DECODED_FRAMES,30_000_000);
  assert.doesNotThrow(()=>checkSourceFile({size:MAX_SOURCE_BYTES}));
  assert.throws(()=>checkSourceFile({size:MAX_SOURCE_BYTES+1}),/128 MiB/);
  assert.doesNotThrow(()=>checkDecodedSource(
      {duration:300,sampleRate:48000,length:14_400_000,numberOfChannels:2}));
  assert.doesNotThrow(()=>checkDecodedSource(
      {duration:300,sampleRate:96000,length:28_800_000,numberOfChannels:2}));
  assert.throws(()=>checkDecodedSource(
      {duration:300.001,sampleRate:48000,length:14_400_048,numberOfChannels:2}),/5 minutes/);
  assert.throws(()=>checkDecodedSource(
      {duration:300,sampleRate:192000,length:57_600_000,numberOfChannels:2}),/30 million/);
  const short=new Float32Array(Math.ceil(5.334*RATE));
  assert.throws(()=>prepareSample(short,RATE,0,short.length),/5.333 seconds/);
  assert.equal(CAP,76800);
});
test("Cached waveform extrema equal direct scan for zoom/pan, and no values are lost",()=>{
  const pcm=Float32Array.from({length:17777},(_,i)=>
      i===12111?-.96:i===16700?.97:Math.sin(i*.053)*.5);
  const cache=makePeaks(pcm);
  for(let i=0;i<pcm.length;i+=137){
    const end=Math.min(pcm.length,i+1+(i%1900));
    const segment=pcm.subarray(i,end);
    assert.deepEqual(waveExtrema(pcm,cache,i,end),
      [Math.min(...segment),Math.max(...segment)]);
  }
  assert.throws(()=>waveExtrema(pcm,cache,0,pcm.length+1),/Invalid waveform/);
});
test("No-cache loopback launcher, visible version and explicit five-minute source notice",()=>{
  const page=readFileSync(new URL("../index.html",import.meta.url),"utf8");
  const start=readFileSync(new URL("../../scripts/start-bboy-companion-fm857.sh",import.meta.url),"utf8");
  const srv=readFileSync(new URL("../../scripts/serve-bboy-companion.py",import.meta.url),"utf8");
  assert.match(page,/B-BOY \/ WEB 0\.3\.36/);
  assert.match(page,/Preview source songs up to 5:00/);
  assert.match(page,/5\.333 seconds for an FM-1 sample slot/);
  assert.match(page,/src="app.mjs\?v=0\.3\.36"/);
  assert.match(start,/No firmware flashing/);
  assert.match(start,/serve-bboy-companion.py/);
  assert.match(srv,/127\.0\.0\.1/);
  assert.match(srv,/no-store, max-age=0/);
});
