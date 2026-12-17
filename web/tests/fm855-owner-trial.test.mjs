import test from "node:test";
import assert from "node:assert/strict";
import {supportedIdentity,packedWriteIdentity,drumWriteIdentity} from "../protocol.mjs";
import {requireSongFirmware} from "../archive.mjs";

test("FM855 owner trial: exact identity opens existing sample, song and pad gates",()=>{
  assert.equal(supportedIdentity("FM-1_855"),true);
  assert.equal(packedWriteIdentity("FM-1_855"),true);
  assert.equal(drumWriteIdentity("FM-1_855"),true);
  for(const wrong of ["FM-1_856","FM-1_855x","FM-1_847","FM-1_848",null,""]){
    assert.equal(supportedIdentity(wrong),false);
    assert.equal(packedWriteIdentity(wrong),false);
    assert.equal(drumWriteIdentity(wrong),false);
  }
});
test("FM855 owner trial: slice modes allowed but FM831-only sampler gates stay locked",()=>{
  assert.doesNotThrow(()=>requireSongFirmware({samplerModes:true,samplerGates:false},"FM-1_855"));
  assert.throws(()=>requireSongFirmware({samplerModes:true,samplerGates:true},"FM-1_855"),/FM831/);
  assert.throws(()=>requireSongFirmware({samplerModes:true},"FM-1_856"),/FM830/);
});
