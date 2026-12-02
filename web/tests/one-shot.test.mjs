import test from "node:test";import assert from "node:assert/strict";import {padSpec,prepareOneShot} from "../one-shot.mjs";import {KEY_TO_VOICE,CAPS,RATES} from "../drum-plan.mjs";
test("all physical pads use actual mapping and capacity",()=>{for(let k=1;k<=16;k++){const v=KEY_TO_VOICE[k-1];assert.deepEqual(padSpec(k),{voice:v,cap:CAPS[v],rate:RATES[v]});const p=padSpec(k);const a=new Float32Array(p.cap).fill(.2);assert.equal(prepareOneShot(a,p.rate,0,a.length,k,{fade:0}).audio.length,p.cap);assert.throws(()=>prepareOneShot(new Float32Array(p.cap+1),p.rate,0,p.cap+1,k),/Trim/);}});
test("resampling, selection and fade are bounded and not padded",()=>{const a=new Float32Array(4800).fill(.5),p=prepareOneShot(a,48000,100,2500,1);assert.equal(p.audio.length,Math.round(2400*p.rate/48000));assert.equal(p.audio[0],255);assert.equal(p.audio.at(-1),255);assert.notEqual(p.audio[20],255);assert.throws(()=>prepareOneShot(a,48000,100,5000,1),/Invalid/);});

import {readFile} from "node:fs/promises";import {cryptDrums,inspectDrums,planPad,crc16} from "../drum-plan.mjs";import {inspectProfile,sha256,crcHex} from "../archive.mjs";
test("prepared audio enters unchanged guarded planner and local manifest is pad-bound",async()=>{
 const raw=new Uint8Array(await readFile(process.env.BBOY_WEB_DRUM_DIR+"/drum-old.raw")),old=inspectDrums(cryptDrums(raw)).pads,key=3;
 const a=new Float32Array(2400).fill(.37),p=prepareOneShot(a,24000,0,a.length,key),target=old.map(x=>x.key===key?{...x,name:"MY SNARE",audio:p.audio}:x),plan=planPad(raw,target,key);
 const next=inspectDrums(plan.plain).pads;assert.deepEqual(next,target);assert.equal(crc16(plan.plain),crc16(cryptDrums(raw)));assert.deepEqual(plan.changes.map(s=>s.sector).slice(-2),[0,1]);
 const blobs=new Map([["drums.bbd1",plan.plain],["drums_raw_encrypted.bin",plan.raw]]),rows={};
 for(const [n,b] of blobs)rows[n]={bytes:b.length,sha256:await sha256(b),crc32:crcHex(b)};
 const manifest={schema:"BBOY-WEB-DRUM-EDITED-SOURCE-V1",source:"local_one_shot",physical_backup:false,device_modified:false,physical_pad:key,original_backup:"Backups/Original",original_raw_sha256:await sha256(raw),files:rows};
 blobs.set("manifest.json",new TextEncoder().encode(JSON.stringify(manifest)));
 const dir={async getFileHandle(n){if(!blobs.has(n)){const e=new Error();e.name="NotFoundError";throw e;}const b=blobs.get(n);return {async getFile(){return {size:b.length,arrayBuffer:async()=>b.slice().buffer};}};}};
 const checked=await inspectProfile(dir);assert.equal(checked.testPad,key);assert.equal(checked.kind,"Prepared one-shot (local)");assert.deepEqual(checked.sounds.get("drums.bbd1"),plan.plain);
});
