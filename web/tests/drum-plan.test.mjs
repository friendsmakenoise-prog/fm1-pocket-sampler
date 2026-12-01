import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {cryptDrums,inspectDrums,inspectKit,planPad,crc16,makeTestDrumSource} from "../drum-plan.mjs";
import {drumReadRequest,parseDrumRead,ReadOnlyMidi,pack7} from "../protocol.mjs";
import {pack128} from "../packed-restore-codec.mjs";
import {crc32} from "../archive.mjs";
const load=async name=>new Uint8Array(await readFile(process.env.BBOY_WEB_DRUM_DIR+"/"+name));
test("Python CRC-neutral plan and cipher parity",async()=>{
  const raw=await load("drum-old.raw"),old=await load("drum-old.bbd1"),expected=await load("drum-next.bbd1");
  assert.deepEqual(cryptDrums(raw),old);assert.deepEqual(cryptDrums(old),raw);
  const kit=await inspectKit(await load("drum-target.bbdk")),plan=planPad(raw,kit,1);
  assert.deepEqual(plan.plain,expected);assert.deepEqual(plan.raw,await load("drum-next.raw"));
  assert.equal(crc16(old),crc16(plan.plain));
  assert.deepEqual(plan.changes.map(x=>x.sector).slice(-2),[0,1]);
  assert.equal(inspectDrums(plan.plain).pads[7].name,"NEW KICK");
  assert.equal(planPad(raw,kit,2).state,"unchanged");
  // second transition from BN25 must preserve CRC as well.
  const back=planPad(plan.raw,inspectDrums(old).pads,1);
  assert.equal(crc16(back.plain),crc16(old));
  const bad=raw.slice();bad[9000]^=1;assert.throws(()=>planPad(bad,kit,1));
});
test("read-only physical drum capture checks all 56 sectors twice",async()=>{
  const raw=await load("drum-old.raw"),input=new EventTarget();input.state="connected";let reads=0,checks=0;
  const output={state:"connected",send(frame){
    const b=[...frame].slice(1,-1);
    if(b[0]!==125){const n=Array(27).fill(0);n.splice(0,8,...Buffer.from("FM-1_825"));const e=new Event("midimessage");e.data=Uint8Array.from([240,...pack7([0,89,17,27,0,0,...n,(~n.reduce((a,v)=>a+v,0))&255]),247]);input.dispatchEvent(e);return;}
    const op=b[4],sector=b[7],idx=b[8],r=[125,66,66,7,96,op,b[5],b[6],sector,idx,0,op===40?0:1];
    if(op===47){checks++;const c=crc32(raw.subarray(sector*4096,(sector+1)*4096));for(let i=0;i<4;i++){const v=(c>>>(8*i))&255;r.push(v>>4,v&15);}}
    else if(op===41){reads++;r.push(...pack128(raw.subarray(sector*4096+idx*128,sector*4096+(idx+1)*128)));}
    else assert.equal(op,40);
    r.push(127-(r.reduce((a,v)=>a+v,0)&127));const e=new Event("midimessage");e.data=Uint8Array.from([240,...r,247]);input.dispatchEvent(e);
  }};
  const c=new ReadOnlyMidi(input,output);c.identity="FM-1_825";
  assert.deepEqual((await c.backupDrums()).raw,raw);assert.equal(reads,1792);assert.equal(checks,112);
  assert.throws(()=>drumReadRequest(41,1,56,0));assert.throws(()=>drumReadRequest(41,1,0,32));
});

test("synthetic test source changes exactly one pad, preserves old bytes and region CRC",async()=>{
  const raw=await load("drum-old.raw"),before=raw.slice(),old=inspectDrums(cryptDrums(raw)).pads;
  for(const key of [1,16]){
    const plan=makeTestDrumSource(raw,key),next=inspectDrums(plan.plain).pads;
    assert.deepEqual(raw,before);assert.equal(plan.state,"prepared");
    assert.equal(crc16(plan.plain),crc16(cryptDrums(raw)));
    assert.deepEqual(plan.changes.map(s=>s.sector).slice(-2),[0,1]);
    for(let i=0;i<16;i++){
      if(old[i].key===key){assert.equal(next[i].name,"TEST TONE");assert.notDeepEqual(next[i].audio,old[i].audio);assert.equal(next[i].audio.length,Math.round(old[i].rate*0.12));}
      else assert.deepEqual(next[i],old[i]);
    }
    const back=planPad(plan.raw,old,key);assert.equal(back.state,"prepared");
    assert.deepEqual(inspectDrums(back.plain).pads,old);
    assert.throws(()=>makeTestDrumSource(plan.raw,key),/already present/);
  }
});
