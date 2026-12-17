import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {ReadOnlyMidi,pack7,unpack128} from "../protocol.mjs";
import {pack128} from "../packed-restore-codec.mjs";
import * as w from "../drum-write-codec.mjs";
import {crc32} from "../archive.mjs";
import {crc16,cryptDrums,planPad,inspectDrums,inspectKit} from "../drum-plan.mjs";
const load=async n=>new Uint8Array(await readFile(process.env.BBOY_WEB_DRUM_DIR+"/"+n));
async function setup(opts={}){
  const initial=await load("drum-old.raw"),expected=await load("drum-next.raw"),target=new Map([["drums_raw_encrypted.bin",expected],["drums.bbd1",await load("drum-next.bbd1")],["drums.bbdk",await load("drum-target.bbdk")]]);
  let raw=initial.slice(),sector=-1,next=0,active=false,started=false,sealed=[],consented=false,saved=false;
  const sent=[],input=new EventTarget();input.state="connected";
  const respond=b=>{b.push(127-(b.reduce((a,v)=>a+v,0)&127));const e=new Event("midimessage");e.data=Uint8Array.from([240,...b,247]);input.dispatchEvent(e);};
  const output={state:"connected",send(frame){
    const b=[...frame].slice(1,-1);
    if(b[0]!==125){
      assert.equal(active,false);const n=Array(27).fill(0);n.splice(0,8,...Buffer.from(opts.identity||"FM-1_825"));const e=new Event("midimessage");e.data=Uint8Array.from([240,...pack7([0,89,17,27,0,0,...n,(~n.reduce((a,v)=>a+v,0))&255]),247]);input.dispatchEvent(e);return;
    }
    const op=b[4],s=b[7],idx=b[8]|b[9]<<7,r=[125,66,66,7,96,op,b[5],b[6],s,b[8],b[9],1];
    sent.push([op,s,idx]);
    const crc=i=>crc32(raw.subarray(i*4096,(i+1)*4096));
    const pair=()=>{assert.equal(b[10],8);const v=Uint8Array.from({length:8},(_,i)=>b[11+2*i]*16+b[12+2*i]);const d=new DataView(v.buffer);return [d.getUint32(0,true),d.getUint32(4,true)];};
    if(op===47){assert.equal(active,false);const c=crc(s);for(let i=0;i<4;i++){const v=(c>>>(8*i))&255;r.push(v>>4,v&15);}}
    else if(op===40||op===w.CAPS){assert.equal(active,false);r[11]=0;}
    else if(op===41){assert.equal(active,false);r.push(...pack128(raw.subarray(s*4096+idx*128,s*4096+(idx+1)*128)));}
    else if(op===w.BEGIN){assert.ok(saved&&consented);assert.equal(s,1);assert.deepEqual(pair(),[crc32(cryptDrums(raw)),crc32(cryptDrums(expected))]);active=true;started=true;}
    else if(op===w.SELECT){assert.ok(active);assert.equal(sector,-1);assert.deepEqual(pair(),[crc(s),crc32(expected.subarray(s*4096,(s+1)*4096))]);sector=s;next=0;raw.fill(255,s*4096,(s+1)*4096);}
    else if(op===w.DATA){assert.ok(active);assert.equal(s,sector);assert.equal(idx,next++);if(opts.failData){r[11]=6;active=false;}else raw.set(unpack128(b.slice(11,-1)),s*4096+128*idx);}
    else if(op===w.SEAL){assert.equal(next,32);assert.equal(s,sector);assert.equal(crc(s),crc32(expected.subarray(s*4096,(s+1)*4096)));sealed.push(s);sector=-1;r[11]=9;}
    else if(op===w.VERIFY){assert.deepEqual(sealed.slice(-2),[0,1]);assert.deepEqual(raw,expected);assert.equal(crc16(cryptDrums(raw)),crc16(cryptDrums(initial)));active=false;r[11]=9;if(opts.corruptAfter)raw[8192]^=1;}
    else if(op===w.ABORT){active=false;}
    else assert.fail("Unexpected opcode "+op);
    respond(r);
  }};
  const c=new ReadOnlyMidi(input,output);c.identity=opts.identity||"FM-1_825";
  const callbacks={
    saveBackup:async (b,p)=>{assert.equal(b.identity,opts.identity||"FM-1_825");assert.deepEqual(b.raw,initial);assert.deepEqual(p.raw,expected);assert.equal(p.key,1);assert.equal(p.sectors.at(-1).sector,1);if(opts.diskFail)throw Error("disk full");saved=true;if(opts.stale)raw[10000]^=1;return "verified backup";},
    confirm:()=>{assert.ok(saved);consented=true;return !opts.cancel;}
  };
  return {c,sent,target,callbacks,initial,expected,raw:()=>raw,started:()=>started};
}
test("drum wire canonical geometry and statuses",()=>{
  const b=w.packet(w.BEGIN,11,1,0,{oldCRC:0x12345678,newCRC:0x87654321});
  assert.equal(b.length,30);assert.deepEqual([...b.slice(12,-2)],[7,8,5,6,3,4,1,2,2,1,4,3,6,5,8,7]);
  assert.equal(w.packet(w.DATA,11,55,31,new Uint8Array(128)).length,161);
  assert.throws(()=>w.packet(w.DATA,11,56,0,new Uint8Array(128)));assert.throws(()=>w.packet(w.BEGIN,11,0,0,{oldCRC:1,newCRC:2}));
  assert.throws(()=>w.packet(w.SELECT,11,0,0,{oldCRC:1,newCRC:1}));
  const r=[125,66,66,7,96,w.VERIFY,11,0,0,0,0,9];r.push(127-(r.reduce((a,v)=>a+v,0)&127));
  assert.equal(w.reply([240,...r,247],w.VERIFY,11),true);assert.equal(w.reply([240,...r,247],w.VERIFY,12),null);
});
test("packed pad restore saves recovery plan, writes only expected sectors, exact full readback",async()=>{
  const m=await setup(),plan=planPad(m.initial,await inspectKit(await load("drum-target.bbdk")),1);
  const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);
  assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);
  assert.deepEqual(m.sent.filter(x=>x[0]===w.SELECT).map(x=>x[1]),plan.changes.map(x=>x.sector));
  assert.equal(m.sent.filter(x=>x[0]===w.DATA).length,plan.changes.length*32);
  assert.equal(m.sent.filter(x=>x[0]===41).length,3584);
  assert.equal(m.c.drumRecoveryRequired,false);
});
test("cancel, disk failure, changed backup and wrong firmware never send BEGIN",async()=>{
  for(const opts of [{cancel:true},{diskFail:true},{stale:true},{identity:"FM-1_824"}]){
    const m=await setup(opts);
    if(opts.cancel)assert.equal((await m.c.restoreDrumPad(1,m.target,m.callbacks)).state,"cancelled");
    else await assert.rejects(()=>m.c.restoreDrumPad(1,m.target,m.callbacks));
    assert.ok(!m.sent.some(x=>x[0]===w.BEGIN));assert.equal(m.c.drumRecoveryRequired,false);
  }
});
test("unchanged pad does not request write or save new backup",async()=>{
  const m=await setup();assert.equal((await m.c.restoreDrumPad(2,m.target,{saveBackup:()=>assert.fail(),confirm:()=>assert.fail()})).state,"unchanged");
  assert.ok(!m.sent.some(x=>x[0]===w.BEGIN));
});
test("DATA error and final mismatch latch recovery and prevent further MIDI",async()=>{
  for(const opts of [{failData:true},{corruptAfter:true}]){
    const m=await setup(opts);await assert.rejects(()=>m.c.restoreDrumPad(1,m.target,m.callbacks),/DRUM RECOVERY REQUIRED/);
    assert.equal(m.c.drumRecoveryRequired,true);
    if(opts.failData){assert.equal(m.sent.filter(x=>x[0]===w.DATA).length,1);assert.ok(!m.sent.some(x=>x[0]===w.VERIFY));assert.ok(m.sent.some(x=>x[0]===w.ABORT));}
    const count=m.sent.length;await assert.rejects(()=>m.c.inventory());await assert.rejects(()=>m.c.backupDrums());await assert.rejects(()=>m.c.restoreDrumPad(1,m.target,m.callbacks));assert.equal(m.sent.length,count);
  }
});

test("FM826 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_826"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_826");});

test("FM827 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_827"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_827");});

test("FM828 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_828"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_828");});

test("FM829 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_829"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_829");});

test("FM830 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_830"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_830");});

test("FM832 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_832"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_832");});

test("FM833 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_833"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_833");});

test("FM834 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_834"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_834");});

test("FM835 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_835"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_835");});

test("FM836 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_836"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_836");});

test("FM837 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_837"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_837");});

test("FM838 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_838"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_838");});

test("FM840 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_840"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_840");});
test("FM841 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_841"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_841");});
test("FM842 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_842"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_842");});

test("FM843 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_843"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_843");});

test("FM844 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_844"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_844");});

test("FM845 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_845"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_845");});

test("FM846 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_846"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_846");});

test("FM849 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_849"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_849");});

test("FM850 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_850"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_850");});

test("FM851 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_851"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_851");});

test("FM852 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_852"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_852");});

test("FM853 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_853"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_853");});

test("FM854 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_854"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_854");});

test("FM855 pad write preserves actual identity and exact readback",async()=>{const m=await setup({identity:"FM-1_855"});const got=await m.c.restoreDrumPad(1,m.target,m.callbacks);assert.equal(got.state,"verified");assert.deepEqual(m.raw(),m.expected);assert.equal(m.c.identity,"FM-1_855");});
