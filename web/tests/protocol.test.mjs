import test from "node:test";
import assert from "node:assert/strict";
import {identityRequest,pack7,unpack7,parseIdentity,checksumRequest,parseChecksum,BANK_CRC,DRUM_CRC,ReadOnlyMidi,supportedIdentity,packedWriteIdentity} from "../protocol.mjs";
test("identity matches Python request",()=>{
  assert.deepEqual(identityRequest(),[240,0,50,69,0,0,0,64,127,247]);
  const b=Array(27).fill(0);b.splice(0,8,...Buffer.from("FM-1_823"));
  const raw=[0,89,17,27,0,0,...b,(~b.reduce((a,v)=>a+v,0))&255];
  const reply=[240,...pack7(raw),247];
  assert.equal(parseIdentity(reply),"FM-1_823");
  assert.equal(parseIdentity(reply.slice(0,-1)),null);
  assert.deepEqual(unpack7(pack7(raw)),raw);
});
test("canonical CRC frame and unsigned reply",()=>{
  const req=checksumRequest(BANK_CRC,129,0);
  assert.equal(req.length,14);assert.equal(req.slice(1,-1).reduce((a,v)=>a+v,0)&127,127);
  const b=[125,66,66,7,96,BANK_CRC,1,1,0,0,0,1,7,8,5,6,3,4,9,2];
  b.push(127-(b.reduce((a,v)=>a+v,0)&127));
  const reply=[240,...b,247];
  assert.deepEqual(parseChecksum(reply,BANK_CRC,129,0),{crc:0x92345678});
  assert.equal(parseChecksum(reply,BANK_CRC,130,0),null);
  assert.throws(()=>checksumRequest(DRUM_CRC,1,56));
  assert.throws(()=>checksumRequest(0x21,1,0));
});
test("transport refuses non-read-only messages before send",()=>{
  let sends=0;
  const c=new ReadOnlyMidi({state:"connected"},{state:"connected",send(){sends++;}});
  assert.throws(()=>c.request([240,125,66,66,3,0x21,247],()=>null));
  assert.equal(sends,0);
});
test("read-only preview supports only reviewed identities",()=>{
  assert.equal(supportedIdentity("FM-1_823"),true);assert.equal(supportedIdentity("FM-1_824"),true);
  assert.equal(supportedIdentity("FM-1_994"),false);assert.equal(supportedIdentity(null),false);
});

test("FM825 uses reviewed bank protocol; unknown identities remain locked",()=>{assert.equal(supportedIdentity("FM-1_825"),true);assert.equal(packedWriteIdentity("FM-1_825"),true);assert.equal(packedWriteIdentity("FM-1_823"),false);assert.equal(packedWriteIdentity("FM-1_826"),true);assert.equal(supportedIdentity("FM-1_826"),true);assert.equal(packedWriteIdentity("FM-1_827"),true);assert.equal(supportedIdentity("FM-1_827"),true);assert.equal(packedWriteIdentity("FM-1_828"),true);assert.equal(supportedIdentity("FM-1_828"),true);assert.equal(packedWriteIdentity("FM-1_829"),true);assert.equal(supportedIdentity("FM-1_829"),true);assert.equal(packedWriteIdentity("FM-1_830"),true);assert.equal(supportedIdentity("FM-1_830"),true);assert.equal(packedWriteIdentity("FM-1_831"),false);assert.equal(packedWriteIdentity("FM-1_832"),true);assert.equal(supportedIdentity("FM-1_832"),true);assert.equal(packedWriteIdentity("FM-1_833"),true);assert.equal(supportedIdentity("FM-1_833"),true);assert.equal(packedWriteIdentity("FM-1_834"),true);assert.equal(supportedIdentity("FM-1_834"),true);assert.equal(packedWriteIdentity("FM-1_835"),true);assert.equal(supportedIdentity("FM-1_835"),true);assert.equal(packedWriteIdentity("FM-1_836"),true);assert.equal(supportedIdentity("FM-1_836"),true);assert.equal(packedWriteIdentity("FM-1_837"),true);assert.equal(supportedIdentity("FM-1_837"),true);assert.equal(packedWriteIdentity("FM-1_838"),true);assert.equal(supportedIdentity("FM-1_838"),true);assert.equal(packedWriteIdentity("FM-1_839"),false);});


test("FM840–846 exact reviewed identities; rejected FM839 and unknown FM847 stay locked",()=>{
 for(const n of [840,841,842,843,844,845,846]){const id="FM-1_"+n;assert.equal(supportedIdentity(id),true);assert.equal(packedWriteIdentity(id),true);}
 for(const id of ["FM-1_839","FM-1_847","FM-1_842x","FM-1_999"]){assert.equal(supportedIdentity(id),false);assert.equal(packedWriteIdentity(id),false);}
});

test("FM849 through FM857 exact experimental identities only",()=>{
 assert.equal(supportedIdentity("FM-1_849"),true);assert.equal(packedWriteIdentity("FM-1_849"),true);
 assert.equal(supportedIdentity("FM-1_850"),true);assert.equal(packedWriteIdentity("FM-1_850"),true);
 assert.equal(supportedIdentity("FM-1_851"),true);assert.equal(packedWriteIdentity("FM-1_851"),true);
 assert.equal(supportedIdentity("FM-1_852"),true);assert.equal(packedWriteIdentity("FM-1_852"),true);
 assert.equal(supportedIdentity("FM-1_853"),true);assert.equal(packedWriteIdentity("FM-1_853"),true);
 assert.equal(supportedIdentity("FM-1_854"),true);assert.equal(packedWriteIdentity("FM-1_854"),true);
 assert.equal(supportedIdentity("FM-1_855"),true);assert.equal(packedWriteIdentity("FM-1_855"),true);assert.equal(supportedIdentity("FM-1_856"),true);assert.equal(packedWriteIdentity("FM-1_856"),true);assert.equal(supportedIdentity("FM-1_857"),true);assert.equal(packedWriteIdentity("FM-1_857"),true);
 for(const id of ["FM-1_847","FM-1_848","FM-1_858","FM-1_856x","FM-1_849x","FM-1_850x","FM-1_851x","FM-1_852x","FM-1_853x","FM-1_854x","FM-1_855x"]){assert.equal(supportedIdentity(id),false);assert.equal(packedWriteIdentity(id),false);}
});
