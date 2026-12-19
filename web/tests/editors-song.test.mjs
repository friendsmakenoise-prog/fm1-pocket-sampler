import test from "node:test";
import assert from "node:assert/strict";
import {readFile,writeFile} from "node:fs/promises";
import {inspectProject,crc32} from "../archive.mjs";
import {songZip,songPacket,INFO,READ,BEGIN,WRITE,COMMIT,ABORT} from "../song-sync.mjs";
import {ReadOnlyMidi,pack7} from "../protocol.mjs";
import {prepareSample,encodeMuLaw,decodeMuLaw,CAP} from "../sample-edit.mjs";
import {inspectSynthBank,parseSyx,editPreset,listPresets,decodeVoice} from "../synth-bank.mjs";
const fixture=async()=> (await inspectProject(new Uint8Array(await readFile(process.env.BBOY_WEB_FIXTURE)))).song.record;
function changeSong(raw){const b=raw.slice(),d=new DataView(b.buffer);d.setUint32(12,d.getUint32(12,true)+1,true);b.fill(0,16,20);d.setUint32(16,crc32(b),true);return b;}
function mockSong(original,bank,{empty=false,fail=false}={}){
  let record=empty?null:original.slice(),stage=null,next=0,token=0;const sent=[],input=new EventTarget();input.state="connected";
  const respond=b=>{const e=new Event("midimessage");e.data=Uint8Array.from([240,...b,247]);input.dispatchEvent(e);};
  const output={state:"connected",send(frame){
    const b=[...frame].slice(1,-1);
    if(b[0]!==125){const n=Array(27).fill(0);n.splice(0,8,...Buffer.from("FM-1_825"));respond(pack7([0,89,17,27,0,0,...n,(~n.reduce((a,v)=>a+v,0))&255]));return;}
    assert.deepEqual(b.slice(0,4),[125,66,66,1]);const op=b[4],nonce=b[5]|b[6]<<7,idx=b[7]|b[8]<<7;sent.push(op);
    let status=0,ack=0,data=new Uint8Array(32);
    if(op===INFO){ack=record?.length||0;status=record?0:1;data=bank;}
    else if(op===READ){ack=idx;data.set(record.subarray(idx*32,(idx+1)*32));}
    else if(op===BEGIN){token=nonce;stage=new Uint8Array(idx);next=0;record=null;ack=idx;}
    else if(op===WRITE){assert.equal(nonce,token);assert.equal(idx,next);if(fail)status=5;else {for(let i=0;i<32&&idx*32+i<stage.length;i++)stage[idx*32+i]=b[9+i*2]*16+b[10+i*2];next++;}ack=next;}
    else if(op===COMMIT){assert.equal(nonce,token);record=stage;stage=null;ack=next;}
    else if(op===ABORT){stage=null;}
    else assert.fail("Unknown song command");
    const res=[125,66,66,1,op+64,b[5],b[6],status,ack&127,ack>>7,...Array.from(data).flatMap(v=>[v>>4,v&15])];res.push(127-(res.reduce((a,v)=>a+v,0)&127));respond(res);
  }};
  const c=new ReadOnlyMidi(input,output);c.identity="FM-1_825";return {c,sent,record:()=>record};
}
test("song archive is byte-exact and compatible with original format",async()=>{
  const raw=await fixture(),z=await songZip(raw),p=await inspectProject(z);
  assert.deepEqual(p.song.record,raw);assert.equal(p.kind,"Song only");assert.equal(z[0],80);
  if(process.env.BBOY_WEB_DRUM_DIR)await writeFile(process.env.BBOY_WEB_DRUM_DIR+"/web-song.bboyproj",z);
});
test("song recall backs up original before BEGIN and verifies exact snapshot",async()=>{
  const old=await fixture(),raw=changeSong(old),m=mockSong(old,old.slice(20,52));let saved=false;
  assert.deepEqual((await m.c.captureSong()).record,old);
  const got=await m.c.restoreSong(raw,{saveBackup:async b=>{assert.deepEqual(b,old);saved=true;return "old song";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.record(),raw);
  assert.equal(m.sent.filter(x=>x===WRITE).length,Math.ceil(raw.length/32));
  assert.throws(()=>songPacket(BEGIN,1,7617));
});
test("song wrong bank, cancel, disk failure and write failure are bounded",async()=>{
  const old=await fixture(),raw=changeSong(old);
  for(const mode of ["mismatch","cancel","disk","fail","empty"]){
    const bank=old.slice(20,52);if(mode==="mismatch")bank[0]^=1;
    const m=mockSong(old,bank,{empty:mode==="empty",fail:mode==="fail"});
    const op=m.c.restoreSong(raw,{saveBackup:async()=>{if(mode==="disk")throw Error("disk full");assert.notEqual(mode,"empty");return "saved";},confirm:()=>mode!=="cancel"});
    if(mode==="cancel")assert.equal((await op).state,"cancelled");
    else if(mode==="empty")assert.equal((await op).state,"verified");
    else await assert.rejects(()=>op);
    if(["mismatch","cancel","disk"].includes(mode))assert.ok(!m.sent.includes(BEGIN));
    if(mode==="fail"){assert.ok(m.sent.includes(ABORT));assert.ok(!m.sent.includes(COMMIT));}
  }
});
test("sample editor capacity, padding, normalization and non-destructive input",()=>{
  const mono=Float32Array.from({length:4800},(_,i)=>0.3*Math.sin(i/20)),old=mono.slice();
  const p=prepareSample(mono,48000,0,4800,{normalize:true,fade:0.005});
  assert.equal(p.used,1440);assert.equal(p.bytes.length,CAP);assert.ok(p.bytes.subarray(1440).every(v=>v===255));assert.deepEqual(mono,old);
  assert.equal(encodeMuLaw(0),255);assert.equal(decodeMuLaw(255),0);assert.ok(decodeMuLaw(encodeMuLaw(.5))>.45);
  assert.throws(()=>prepareSample(new Float32Array(90000),14400,0,90000),/trim/);
});
test("synth rename, duplicate and Yamaha voice import preserve unselected bytes",async()=>{
  const base=new Uint8Array(await readFile(process.env.BBOY_WEB_SYNTH_FIXTURE)),old=base.slice(),list=await listPresets(base),id=list.find(x=>x.kind==="DX7").id;
  assert.equal(list.length,60);
  const renamed=await editPreset(base,"DX7",id,{name:"WEB TEST"}),after=await listPresets(renamed);
  assert.equal(after.find(x=>x.kind==="DX7"&&x.id===id).name,"WEB TEST");
  assert.deepEqual(renamed.slice(6592),base.slice(6592));assert.deepEqual(renamed.slice(64,192),base.slice(64,192));
  const v=new Uint8Array(128);v.set(new TextEncoder().encode("NEW VOICE "),118);decodeVoice(v);
  const f=new Uint8Array(4104);f.set([240,67,0,9,32,0]);for(let i=0;i<32;i++)f.set(v,6+i*128);f[4102]=(128-(f.slice(6,4102).reduce((a,b)=>a+b,0)&127))&127;f[4103]=247;
  const imported=parseSyx(f);assert.equal(imported.length,32);
  const bass=await editPreset(renamed,"Bass",1,{voice:imported[0]});assert.deepEqual(bass.slice(0,6592),renamed.slice(0,6592));
  assert.equal((await listPresets(bass)).find(x=>x.kind==="Bass"&&x.id===1).name,"NEW VOICE");
  const copy=await editPreset(bass,"Bass",2,{fromId:1});assert.deepEqual(copy.slice(6608,6763),copy.slice(6763,6918));await inspectSynthBank(copy);
  assert.deepEqual(base,old);f[4102]^=1;assert.throws(()=>parseSyx(f));
});

test("complete V2 archive includes independently matched captures, refuses altered second read",async()=>{
  const {completeZip}=await import("../complete-project.mjs"),raw=await fixture();
  const synth=new Uint8Array(await readFile(process.env.BBOY_WEB_SYNTH_FIXTURE)),drums=new Uint8Array(await readFile(process.env.BBOY_WEB_DRUM_DIR+"/drum-old.raw"));
  const first=new Map([["A.ulaw",new Uint8Array(76800).fill(1)],["B.ulaw",new Uint8Array(76800).fill(2)],["C.ulaw",new Uint8Array(76800).fill(3)],["dx7_bass_bank.bin",synth],["drums_raw_encrypted.bin",drums]]);
  const second=new Map([...first].map(([k,v])=>[k,v.slice()]));
  const capture={identity:"FM-1_825",record:raw,recordAfter:raw.slice(),first,second};
  const z=await completeZip(capture),got=await inspectProject(z);
  assert.equal(got.kind,"Complete project");assert.deepEqual(got.song.record,raw);assert.deepEqual(got.sounds.get("dx7_bass_bank.bin"),synth);
  const next=await inspectProject(await completeZip({...capture,identity:"FM-1_826"}));assert.equal(next.kind,"Complete project");assert.deepEqual(next.song.record,raw);
  const fm827=await inspectProject(await completeZip({...capture,identity:"FM-1_827"}));assert.equal(fm827.kind,"Complete project");assert.deepEqual(fm827.song.record,raw);
  const fm828=await inspectProject(await completeZip({...capture,identity:"FM-1_828"}));assert.equal(fm828.kind,"Complete project");assert.deepEqual(fm828.song.record,raw);
  const fm829=await inspectProject(await completeZip({...capture,identity:"FM-1_829"}));assert.equal(fm829.kind,"Complete project");assert.deepEqual(fm829.song.record,raw);
  const fm830=await inspectProject(await completeZip({...capture,identity:"FM-1_830"}));assert.equal(fm830.kind,"Complete project");assert.deepEqual(fm830.song.record,raw);
  const fm832=await inspectProject(await completeZip({...capture,identity:"FM-1_832"}));assert.equal(fm832.kind,"Complete project");assert.deepEqual(fm832.song.record,raw);
  const fm833=await inspectProject(await completeZip({...capture,identity:"FM-1_833"}));assert.equal(fm833.kind,"Complete project");assert.deepEqual(fm833.song.record,raw);
  const fm834=await inspectProject(await completeZip({...capture,identity:"FM-1_834"}));assert.equal(fm834.kind,"Complete project");assert.deepEqual(fm834.song.record,raw);
  const fm835=await inspectProject(await completeZip({...capture,identity:"FM-1_835"}));assert.equal(fm835.kind,"Complete project");assert.deepEqual(fm835.song.record,raw);
  const fm836=await inspectProject(await completeZip({...capture,identity:"FM-1_836"}));assert.equal(fm836.kind,"Complete project");assert.deepEqual(fm836.song.record,raw);
  const fm837=await inspectProject(await completeZip({...capture,identity:"FM-1_837"}));assert.equal(fm837.kind,"Complete project");assert.deepEqual(fm837.song.record,raw);
  const fm838=await inspectProject(await completeZip({...capture,identity:"FM-1_838"}));assert.equal(fm838.kind,"Complete project");assert.deepEqual(fm838.song.record,raw);
  const fm840=await inspectProject(await completeZip({...capture,identity:"FM-1_840"}));assert.equal(fm840.kind,"Complete project");assert.deepEqual(fm840.song.record,raw);
  const fm841=await inspectProject(await completeZip({...capture,identity:"FM-1_841"}));assert.equal(fm841.kind,"Complete project");assert.deepEqual(fm841.song.record,raw);
  const fm842=await inspectProject(await completeZip({...capture,identity:"FM-1_842"}));assert.equal(fm842.kind,"Complete project");assert.deepEqual(fm842.song.record,raw);
  const fm843=await inspectProject(await completeZip({...capture,identity:"FM-1_843"}));assert.equal(fm843.kind,"Complete project");assert.deepEqual(fm843.song.record,raw);
  const fm844=await inspectProject(await completeZip({...capture,identity:"FM-1_844"}));assert.equal(fm844.kind,"Complete project");assert.deepEqual(fm844.song.record,raw);
  const fm845=await inspectProject(await completeZip({...capture,identity:"FM-1_845"}));assert.equal(fm845.kind,"Complete project");assert.deepEqual(fm845.song.record,raw);
  const fm846=await inspectProject(await completeZip({...capture,identity:"FM-1_846"}));assert.equal(fm846.kind,"Complete project");assert.deepEqual(fm846.song.record,raw);
  // FM847 is deliberately unsupported and must fail the firmware gate first.
  await assert.rejects(()=>completeZip({...capture,identity:"FM-1_847"}),/Unsupported firmware for complete project capture/);
  // Keep a separate genuine altered-record check on an accepted identity.
  const altered=raw.slice();altered[20]^=1;
  await assert.rejects(()=>completeZip({...capture,recordAfter:altered}),/Song changed across capture/);
  second.get("A.ulaw")[0]^=1;await assert.rejects(()=>completeZip(capture),/Double-read mismatch/);
});
