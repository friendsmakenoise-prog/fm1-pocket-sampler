import test from "node:test";
import assert from "node:assert/strict";
import {checkCompleteBackup,require_,REQUIRED_SOUNDS,CANDIDATE_FM856_SHA,FM854_ROLLBACK_SHA} from "../../scripts/beta297_fm856_complete_backup_check.mjs";

test("B297 expects all seven current-project sound assets, not song-only",()=>{
  assert.deepEqual(REQUIRED_SOUNDS.map(x=>x[0]),[
    "A.ulaw","B.ulaw","C.ulaw","dx7_bass_bank.bin",
    "drums_raw_encrypted.bin","drums.bbd1","drums.bbdk",
  ]);
  assert.equal(REQUIRED_SOUNDS[0][1],76800);
  assert.equal(REQUIRED_SOUNDS[3][1],8192);
  assert.equal(REQUIRED_SOUNDS[4][1],229376);
});
test("B297 never approves flashing and pins one candidate and rollback",()=>{
  assert.equal(CANDIDATE_FM856_SHA,
    "178024628fdf28d327d434feff31654a76fd7c38181e103614e7b95f9980d4dc");
  assert.equal(FM854_ROLLBACK_SHA,
    "6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf");
  assert.throws(()=>require_(false,"unverified device"),/STOP B297/);
});
test("B297 rejects empty, oversized, invalid and incorrect-identity archives",async()=>{
  await assert.rejects(checkCompleteBackup(new Uint8Array(0)),/STOP B297/);
  await assert.rejects(checkCompleteBackup(new Uint8Array(5_000_001)),/STOP B297/);
  await assert.rejects(checkCompleteBackup(new Uint8Array([1,2,3]),"FM-1_854"),/STOP B297/);
  await assert.rejects(checkCompleteBackup(new Uint8Array([1,2,3]),"FM-1_856"),/STOP B297/);
  await assert.rejects(checkCompleteBackup(new Uint8Array([1,2,3])),/Archive size invalid/);
});
