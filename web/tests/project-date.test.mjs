import test from "node:test";
import assert from "node:assert/strict";
import {listProjectsByDate,projectDateLabel,projectLabel} from "../library.mjs";
test("project catalogue newest first, exact names, deterministic ties and unavailable dates",async()=>{
 const file=(name,stamp)=>({kind:"file",name,async getFile(){if(stamp===null)throw Error("missing metadata");return {lastModified:stamp,arrayBuffer(){throw Error("must not read ZIP");}};}});
 const items=[file("A.bboyproj",1000),file("Z.bboyproj",3000),file("B.bboyproj",3000),file("Before Restore - Song - 1234567890abcdef.bboyproj",4000),file("Unknown.bboyproj",null),file("Bad.bboyproj",NaN),file("Skip.txt",5000),{kind:"directory",name:"Other.bboyproj"}];
 const got=await listProjectsByDate({async *values(){yield* items;}});
 assert.deepEqual(got.map(x=>x.entry.name),["Before Restore - Song - 1234567890abcdef.bboyproj","B.bboyproj","Z.bboyproj","A.bboyproj","Bad.bboyproj","Unknown.bboyproj"]);
 assert.ok(projectLabel(got[0].entry.name).automatic);
 assert.equal(got[0].entry,items[3]);assert.equal(got.at(-1).modified,null);
 assert.match(projectDateLabel(Date.UTC(2026,11,7,12)),/2026/);
 assert.equal(projectDateLabel(null),"Date unavailable");
});
