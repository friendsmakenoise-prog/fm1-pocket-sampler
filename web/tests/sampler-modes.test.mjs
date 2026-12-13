import test from "node:test";
import assert from "node:assert/strict";
import {crc32,parseSong} from "../archive.mjs";

function make(n,extension=true){
  const sections=Array.from({length:7},(_,i)=>new Uint8Array(i===2?n:i===4?36:1));
  if(extension&&n>=1050){sections[2].set([83,77,48,49],1010);sections[2].fill(0x76,1014);}
  let pos=56;const raw=new Uint8Array(56+sections.reduce((a,b)=>a+4+b.length,0)),v=new DataView(raw.buffer);
  raw.set([66,66,80,49]);v.setUint16(4,1,true);v.setUint16(6,56,true);v.setUint32(8,raw.length,true);v.setUint16(52,7,true);
  sections.forEach((b,i)=>{v.setUint16(pos,i+1,true);v.setUint16(pos+2,b.length,true);pos+=4;raw.set(b,pos);pos+=b.length;});
  v.setUint32(16,crc32(raw),true);return raw;
}
function seal(raw){raw.fill(0,16,20);new DataView(raw.buffer).setUint32(16,crc32(raw),true);}
test("legacy sampler section and validated saved mode trailer",()=>{
  assert.equal(parseSong(make(1010,false)).samplerModes,undefined);
  const extended=make(1050);assert.equal(parseSong(extended).samplerModes,true);
  const off=56+5+5+4;
  extended[off+1014]=0x45;seal(extended);
  assert.throws(()=>parseSong(extended),/Invalid saved slice mode/);
  assert.throws(()=>parseSong(make(1049,false)),/Unsupported sampler mode extension/);
  assert.throws(()=>parseSong(make(1050,false)),/Unsupported sampler mode extension/);
});
