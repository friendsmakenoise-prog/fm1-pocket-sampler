// Host parity with bboy_beta123_bass_bank.inspect_bank(require_bass=True).
import {crc32,sha256,hex} from "./archive.mjs";
const MAP_SHA="54ff3fd3367187c075022abebe66cccba15ad65bc30f5259666e8465ae5238c0";
const OP_LIMITS=[99,99,99,99,99,99,99,99,99,99,99,3,3,7,3,7,99,1,31,99,14];
const GLOBAL_LIMITS=[99,99,99,99,99,99,99,99,31,7,1,99,99,99,99,1,5,7,48];
function need(ok,message){if(!ok)throw Error(message);}
export async function inspectSynthBank(b){
  need(b instanceof Uint8Array&&b.length===8192,"Expected 8192-byte synth bank");
  const view=new DataView(b.buffer,b.byteOffset,b.byteLength),u32=i=>view.getUint32(i,true),u16=i=>view.getUint16(i,true);
  need(String.fromCharCode(...b.subarray(0,4))==="BK11"&&u32(4)===1&&u32(8)===50&&u32(12)===128&&u32(16)===6400,"Invalid BK11 header");
  const map=b.subarray(64,192),voices=b.subarray(192,6592);
  need(u32(20)===crc32(map)&&u32(24)===crc32(voices)&&u32(60)===crc32(b.subarray(0,60)),"BK11 CRC mismatch");
  need(await sha256(b.subarray(64,6592))===hex(b.subarray(28,60)),"BK11 SHA mismatch");
  need(await sha256(map)===MAP_SHA,"Original preset map mismatch");
  const slots=[...map].filter(n=>n!==255).sort((a,b)=>a-b);
  need(slots.length===50&&slots.every((n,i)=>n===i),"Invalid preset map");
  need(String.fromCharCode(...b.subarray(6592,6596))==="BBS1"&&u16(6596)===1&&u16(6598)===10&&u16(6600)===155&&u16(6602)===0,"Required BBS1 extension missing or malformed");
  need(u32(6604)===crc32(b.subarray(6608,8158))&&b.subarray(8158).every(v=>v===255),"BBS1 CRC or padding mismatch");
  for(let i=0;i<10;i++){
    const v=b.subarray(6608+i*155,6608+(i+1)*155);
    for(let op=0;op<6;op++)need(OP_LIMITS.every((max,j)=>v[op*21+j]<=max),"Bass operator field out of range");
    need(GLOBAL_LIMITS.every((max,j)=>v[126+j]<=max)&&v.subarray(145).every(n=>n<128),"Bass global field or name out of range");
  }
  return {format:"BK11+BBS1",dx7Voices:50,bassVoices:10};
}
