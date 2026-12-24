import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {supportedIdentity,packedWriteIdentity,drumWriteIdentity} from "../protocol.mjs";
import {requireSongFirmware} from "../archive.mjs";
import {completeZip} from "../complete-project.mjs";

test("B304 FM857 exact identity enables existing complete/packed project transfers",async()=>{
 for(const id of ["FM-1_855","FM-1_856","FM-1_857","FM-1_858"]){
  assert.equal(supportedIdentity(id),true);
  assert.equal(packedWriteIdentity(id),true);
  assert.equal(drumWriteIdentity(id),true);
  assert.doesNotThrow(()=>requireSongFirmware({samplerModes:true,samplerGates:false},id));
  assert.throws(()=>requireSongFirmware({samplerModes:true,samplerGates:true},id),/FM831/);
  const tiny=new Uint8Array([1,2,3]);
  await assert.rejects(completeZip({identity:id,record:tiny,recordAfter:tiny,
    first:new Map(),second:new Map()}),/Invalid BBP1/);
  await assert.rejects(completeZip({identity:id,record:tiny,recordAfter:new Uint8Array([1,2,4]),
    first:new Map(),second:new Map()}),/Song changed across capture/);
 }
 for(const id of ["FM-1_859","FM-1_994","FM-1_857x",null,""]){
  assert.equal(supportedIdentity(id),false);
  assert.equal(packedWriteIdentity(id),false);
  assert.equal(drumWriteIdentity(id),false);
 }
});

test("B304 Companion 0.3.36 displays correct compatibility and has NO flash",()=>{
 const page=readFileSync(new URL("../index.html",import.meta.url),"utf8");
 const launcher=readFileSync(new URL("../../scripts/start-bboy-companion-fm857.sh",import.meta.url),"utf8");
 const legacy=readFileSync(new URL("../../scripts/start-bboy-companion-fm856.sh",import.meta.url),"utf8");
 assert.match(page,/B-BOY \/ WEB 0\.3\.36/);
 assert.match(page,/FM855\/856\/857\/858, restore before pressing PLAY/);
 assert.match(page,/No firmware updater/);
 for(const s of [launcher,legacy]){
  assert.match(s,/id==="FM-1_856"\|\|id==="FM-1_857"/);
  assert.match(s,/No firmware flash/);
 }
});
