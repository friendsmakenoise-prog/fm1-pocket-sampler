import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {inspectSynthBank} from "../synth-bank.mjs";
import {ReadOnlyMidi,pack7,unpack128} from "../protocol.mjs";
import {crc32} from "../archive.mjs";
import {pack128,CAPS,BEGIN,DATA,FINISH,ABORT} from "../packed-restore-codec.mjs";
function mock({initial=null,identity="FM-1_824",foreign=false,failData=false,bankSize=76800}={}){
  const input=new EventTarget();input.state="connected";
  let content=initial,proof=null,writing=false,newBytes=null,next=0;
  const sent=[];
  const respond=b=>{b.push(127-(b.reduce((a,v)=>a+v,0)&127));const e=new Event("midimessage");e.data=Uint8Array.from([240,...b,247]);input.dispatchEvent(e);};
  const output={state:"connected",send(frame){
    const b=[...frame].slice(1,-1);
    if(b[0]!==125){sent.push("identity");proof=null;const n=Array(27).fill(0);n.splice(0,8,...Buffer.from(identity));const e=new Event("midimessage");e.data=Uint8Array.from([240,...pack7([0,89,17,27,0,0,...n,(~n.reduce((a,v)=>a+v,0))&255]),247]);input.dispatchEvent(e);return;}
    const op=b[4],idx=b[8]|b[9]<<7,bank=b[7];sent.push(op);
    const r=[125,66,66,7,96,op,b[5],b[6],bank,b[8],b[9],1];
    if(op===46){
      if(!content)r[11]=6;else{const c=crc32(content);for(let i=0;i<4;i++){const v=(c>>>(8*i))&255;r.push(v>>4,v&15);}}
    }else if(op===CAPS||op===42){r[11]=0;proof=null;}
    else if(op===43){assert.ok(content);proof=null;}
    else if(op===44){r.push(...pack128(content.subarray(idx*128,(idx+1)*128)));}
    else if(op===45){r[11]=9;proof={nonce:b[5]|b[6]<<7,crc:crc32(content)};}
    else if(op===BEGIN){
      if(foreign){r[11]=2;}else{
        if(content){assert.equal(b[10],10);assert.ok(proof);const d=[];for(let i=0;i<10;i++)d.push((b[11+2*i]<<4)|b[12+2*i]);assert.equal(d[8]|d[9]<<8,proof.nonce);assert.equal((d[4]|d[5]<<8|d[6]<<16|d[7]<<24)>>>0,proof.crc);}
        else assert.equal(b[10],4);
        proof=null;writing=true;newBytes=new Uint8Array(bankSize);next=0;
      }
    }else if(op===DATA){assert.ok(writing);assert.equal(idx,next++);if(failData){r[11]=6;}else newBytes.set(unpack128(b.slice(11,-1)),idx*128);}
    else if(op===FINISH){assert.equal(next,bankSize/128);content=newBytes;writing=false;r[11]=9;}
    else if(op===ABORT){writing=false;}
    else assert.fail("unexpected op "+op);
    respond(r);
  }};
  const c=new ReadOnlyMidi(input,output);c.identity=identity;return {c,sent,content:()=>content};
}
const source=new Uint8Array(76800).fill(42);
test("unknown bank uses erased-only BEGIN, never claims prior backup",async()=>{
  const m=mock();const result=await m.c.restoreSample(0,source,{saveBackup:()=>assert.fail(),confirm:info=>{assert.equal(info.unknown,true);return true;}});
  assert.equal(result.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
  assert.deepEqual(m.sent.slice(0,4),["identity",CAPS,46,BEGIN]);
});
test("occupied bank durable save precedes consent, proof remains live",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old});let saved=false;
  const result=await m.c.restoreSample(0,source,{saveBackup:async b=>{assert.deepEqual(b.bytes,old);assert.equal(b.identity,"FM-1_824");saved=true;return "backup";},confirm:info=>{assert.ok(saved);assert.equal(info.backupPath,"backup");assert.equal(info.unknown,false);return true;}});
  assert.equal(result.state,"verified");assert.equal(m.sent.filter(x=>x===44).length,600);
  assert.deepEqual(m.sent.slice(m.sent.indexOf(45),m.sent.indexOf(BEGIN)+1),[45,46,BEGIN]);
});
test("foreign bank refusal never sends DATA or retries BEGIN",async()=>{
  const m=mock({foreign:true});
  await assert.rejects(()=>m.c.restoreSample(0,source,{saveBackup:()=>assert.fail(),confirm:()=>true}),/Restore stopped/);
  assert.equal(m.sent.filter(x=>x===BEGIN).length,1);assert.ok(!m.sent.includes(DATA));
});
test("cancel and failed backup cannot erase; FM823 and DX7 locked",async()=>{
  const m=mock({initial:new Uint8Array(76800)});
  await assert.rejects(()=>m.c.restoreSample(0,source,{saveBackup:()=>{throw Error("disk full");},confirm:()=>assert.fail()}),/before BEGIN/);
  assert.ok(!m.sent.includes(BEGIN));
  const n=mock();assert.equal((await n.c.restoreSample(0,source,{saveBackup:()=>assert.fail(),confirm:()=>false})).state,"cancelled");assert.ok(!n.sent.includes(BEGIN));
  const o=mock({identity:"FM-1_823"});await assert.rejects(()=>o.c.restoreSample(0,source,{saveBackup:()=>{},confirm:()=>true}));assert.equal(o.sent.length,0);
  await assert.rejects(()=>n.c.restoreSample(3,new Uint8Array(8192),{saveBackup:()=>{},confirm:()=>true}));
});
test("DATA error halts without finish or retry",async()=>{
  const m=mock({failData:true});await assert.rejects(()=>m.c.restoreSample(0,source,{saveBackup:()=>assert.fail(),confirm:()=>true}));
  assert.equal(m.sent.filter(x=>x===DATA).length,1);assert.ok(!m.sent.includes(FINISH));assert.ok(m.sent.includes(ABORT));
});

test("Python combined bank validates and uploads exactly 64 blocks",async()=>{
  const raw=new Uint8Array(await readFile(process.env.BBOY_WEB_SYNTH_FIXTURE));
  assert.deepEqual(await inspectSynthBank(raw),{format:"BK11+BBS1",dx7Voices:50,bassVoices:10});
  const m=mock({bankSize:8192});
  assert.equal((await m.c.restoreBank(3,raw,{saveBackup:()=>assert.fail(),confirm:()=>true})).state,"verified");
  assert.equal(m.sent.filter(x=>x===DATA).length,64);assert.deepEqual(m.content(),raw);
  const invalid=raw.slice();invalid[6608]=255;
  const n=mock({bankSize:8192});
  await assert.rejects(()=>n.c.restoreBank(3,invalid,{saveBackup:()=>assert.fail(),confirm:()=>assert.fail()}),/BBS1 CRC/);
  assert.equal(n.sent.length,0);
  new DataView(invalid.buffer).setUint32(6604,crc32(invalid.subarray(6608,8158)),true);
  await assert.rejects(()=>inspectSynthBank(invalid),/Bass operator/);
  const old=raw.slice();old[8158]=0;
  await assert.rejects(()=>inspectSynthBank(old),/padding/);
});
test("combined bank replacement backs up 64 reads before 64 writes",async()=>{
  const raw=new Uint8Array(await readFile(process.env.BBOY_WEB_SYNTH_FIXTURE));
  const old=raw.slice();old[6608]=1;new DataView(old.buffer).setUint32(6604,crc32(old.subarray(6608,8158)),true);
  const m=mock({initial:old,bankSize:8192});
  let saved=false;
  assert.equal((await m.c.restoreBank(3,raw,{saveBackup:async b=>{assert.deepEqual(b.bytes,old);saved=true;return "synth backup";},confirm:()=>saved})).state,"verified");
  assert.equal(m.sent.filter(x=>x===44).length,64);assert.equal(m.sent.filter(x=>x===DATA).length,64);
});

test("FM825 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_825"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_825");assert.deepEqual(b.bytes,old);saved=true;return "FM825 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM826 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_826"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_826");assert.deepEqual(b.bytes,old);saved=true;return "FM826 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM827 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_827"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_827");assert.deepEqual(b.bytes,old);saved=true;return "FM827 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM828 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_828"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_828");assert.deepEqual(b.bytes,old);saved=true;return "FM828 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM829 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_829"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_829");assert.deepEqual(b.bytes,old);saved=true;return "FM829 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM830 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_830"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_830");assert.deepEqual(b.bytes,old);saved=true;return "FM830 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM832 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_832"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_832");assert.deepEqual(b.bytes,old);saved=true;return "FM832 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM833 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_833"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_833");assert.deepEqual(b.bytes,old);saved=true;return "FM833 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM834 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_834"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_834");assert.deepEqual(b.bytes,old);saved=true;return "FM834 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM835 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_835"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_835");assert.deepEqual(b.bytes,old);saved=true;return "FM835 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM836 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_836"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_836");assert.deepEqual(b.bytes,old);saved=true;return "FM836 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM837 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_837"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_837");assert.deepEqual(b.bytes,old);saved=true;return "FM837 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM838 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_838"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_838");assert.deepEqual(b.bytes,old);saved=true;return "FM838 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM840 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_840"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_840");assert.deepEqual(b.bytes,old);saved=true;return "FM840 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM841 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_841"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_841");assert.deepEqual(b.bytes,old);saved=true;return "FM841 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM842 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_842"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_842");assert.deepEqual(b.bytes,old);saved=true;return "FM842 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM843 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_843"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_843");assert.deepEqual(b.bytes,old);saved=true;return "FM843 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM844 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_844"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_844");assert.deepEqual(b.bytes,old);saved=true;return "FM844 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM845 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_845"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_845");assert.deepEqual(b.bytes,old);saved=true;return "FM845 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM846 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_846"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_846");assert.deepEqual(b.bytes,old);saved=true;return "FM846 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM849 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_849"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_849");assert.deepEqual(b.bytes,old);saved=true;return "FM849 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM850 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_850"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_850");assert.deepEqual(b.bytes,old);saved=true;return "FM850 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM851 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_851"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_851");assert.deepEqual(b.bytes,old);saved=true;return "FM851 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM852 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_852"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_852");assert.deepEqual(b.bytes,old);saved=true;return "FM852 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM853 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_853"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_853");assert.deepEqual(b.bytes,old);saved=true;return "FM853 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM854 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_854"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_854");assert.deepEqual(b.bytes,old);saved=true;return "FM854 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});

test("FM855 occupied sample replacement preserves actual firmware identity",async()=>{
  const old=new Uint8Array(76800).fill(17),m=mock({initial:old,identity:"FM-1_855"});
  let saved=false;
  const got=await m.c.restoreBank(0,source,{saveBackup:async b=>{assert.equal(b.identity,"FM-1_855");assert.deepEqual(b.bytes,old);saved=true;return "FM855 backup";},confirm:()=>saved});
  assert.equal(got.state,"verified");assert.deepEqual(m.content(),source);assert.equal(m.sent.filter(x=>x===DATA).length,600);
});
