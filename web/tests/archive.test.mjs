import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {crc32,inspectProject,compareSounds,unzip} from "../archive.mjs";
import {packedRequest,parsePacked,unpack128,PACKED_READ,PACKED_OPEN,ReadOnlyMidi} from "../protocol.mjs";
import {projectLabel} from "../library.mjs";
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
