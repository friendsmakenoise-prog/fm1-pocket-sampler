import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {supportedIdentity,packedWriteIdentity,drumWriteIdentity} from "../protocol.mjs";
import {requireSongFirmware} from "../archive.mjs";

test("B295 exact FM856 identity unlocks existing protocol with FM855 preserved",()=>{
  for(const valid of ["FM-1_855","FM-1_856"]){
    assert.equal(supportedIdentity(valid),true);
    assert.equal(packedWriteIdentity(valid),true);
    assert.equal(drumWriteIdentity(valid),true);
  }
  for(const invalid of ["FM-1_859","FM-1_856x","FM-1_85","FM-1_994",null,""]){
    assert.equal(supportedIdentity(invalid),false);
    assert.equal(packedWriteIdentity(invalid),false);
    assert.equal(drumWriteIdentity(invalid),false);
  }
});
test("B295 FM856 keeps sampler slice modes, forbids FM831-only gate extension",()=>{
  assert.doesNotThrow(()=>requireSongFirmware(
    {samplerModes:true,samplerGates:false},"FM-1_856"));
  assert.throws(()=>requireSongFirmware(
    {samplerModes:true,samplerGates:true},"FM-1_856"),/FM831/);
  assert.doesNotThrow(()=>requireSongFirmware(
    {samplerModes:true,samplerGates:false},"FM-1_855"));
});
test("B295 version and independent launcher do not advertise flashing",()=>{
  const page=readFileSync(new URL("../index.html",import.meta.url),"utf8");
  const launcher=readFileSync(new URL("../../scripts/start-bboy-companion-fm856.sh",import.meta.url),"utf8");
  assert.match(page,/B-BOY \/ WEB 0\.3\.36/);
  assert.match(page,/On FM855\/856\/857\/858, restore before pressing PLAY/);
  assert.match(launcher,/id==="FM-1_856"/);
  assert.match(launcher,/No firmware flash is offered/);
});
