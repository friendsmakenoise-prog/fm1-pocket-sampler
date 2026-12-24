import test from "node:test";
import assert from "node:assert/strict";
import {completeZip} from "../complete-project.mjs";
import {packedWriteIdentity} from "../protocol.mjs";

const tiny=new Uint8Array([1,2,3]);
const base=(identity,record=tiny,recordAfter=tiny)=>({
  identity,record,recordAfter,first:new Map(),second:new Map(),
});

test("B298 FM855 and FM856 both pass exact firmware gate in complete-project exporter",async()=>{
  for(const identity of ["FM-1_855","FM-1_856","FM-1_857","FM-1_858"]){
    assert.equal(packedWriteIdentity(identity),true);
    // Intentionally malformed record reaches the BBP1 parser, proving the
    // exporter no longer mistakes FM856 identity for a changed song.
    await assert.rejects(completeZip(base(identity)),/Invalid BBP1/);
  }
});

test("B298 independently preserves real before/after capture consistency guard",async()=>{
  for(const identity of ["FM-1_855","FM-1_856","FM-1_857","FM-1_858"]){
    await assert.rejects(
      completeZip(base(identity,tiny,new Uint8Array([1,2,4]))),
      /Song changed across capture/
    );
  }
});

test("B298 bad firmware and missing records return distinct explanatory errors",async()=>{
  for(const identity of ["FM-1_859","FM-1_994","FM-1_856x",null]){
    await assert.rejects(
      completeZip(base(identity)),
      /Unsupported firmware for complete project capture/
    );
  }
  await assert.rejects(
    completeZip(base("FM-1_856",null,tiny)),
    /Missing before\/after song capture/
  );
  await assert.rejects(
    completeZip(base("FM-1_856",tiny,null)),
    /Missing before\/after song capture/
  );
});
