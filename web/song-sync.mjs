// BB72 RAM-only song protocol from bboy_projectsync.py. No persistent flash writes.
import {parseSong,sha256,crc32,hex,inspectProject} from "./archive.mjs";
const P=[125,66,66,1],need=(ok,msg)=>{if(!ok)throw Error(msg);};
export const INFO=16,READ=17,BEGIN=18,WRITE=19,COMMIT=20,ABORT=21;
export function songPacket(op,n,index=0,data){
  need([16,17,18,19,20,21].includes(op)&&Number.isInteger(n)&&n>0&&n<16384,"Invalid song request");
  need(Number.isInteger(index)&&index>=0&&(op===BEGIN?index>=56&&index<=7616:op===READ||op===WRITE?index<238:index===0),"Invalid song index");
  const b=[...P,op,n&127,n>>7];
  if([READ,BEGIN,WRITE].includes(op))b.push(index&127,index>>7);
  if(op===WRITE){need(data instanceof Uint8Array&&data.length===32,"32-byte song block required");for(const v of data)b.push(v>>4,v&15);}
  else need(data===undefined,"Unexpected payload");
  b.push(127-(b.reduce((a,v)=>a+v,0)&127));return [240,...b,247];
}
export function songReply(frame,op,n,index=0){
  const b=Array.from(frame),head=[240,...P,op+64,n&127,n>>7];
  if(!head.every((v,i)=>b[i]===v))return null;
  need(b.length===77&&b[76]===247&&b.slice(1,-1).every(v=>v>=0&&v<128)&&(b.slice(1,-1).reduce((a,v)=>a+v,0)&127)===127&&b.slice(11,75).every(v=>v<16),"Malformed BB72 reply");
  const status=b[8],ack=b[9]|b[10]<<7;
  need(status===0||(op===INFO&&status===1),"Song request refused (status "+status+")");
  if(op===INFO)need(status===1?ack===0:ack>=56&&ack<=7616,"Invalid song length");
  if(op===READ||op===BEGIN||op===WRITE)need(ack===(op===WRITE?index+1:index),"Song acknowledgement index mismatch");
  return {ack,data:Uint8Array.from({length:32},(_,i)=>b[11+2*i]*16+b[12+2*i]),empty:status===1};
}
// Ordinary stored ZIP, compatible with the existing Python archive reader.
export function storedZip(entries){
  const enc=new TextEncoder(),parts=[],central=[];let offset=0,cs=0;
  for(const [name,data] of entries){
    const n=enc.encode(name),c=crc32(data),l=new Uint8Array(30+n.length),d=new DataView(l.buffer);
    d.setUint32(0,0x04034b50,true);d.setUint16(4,20,true);d.setUint16(10,0,true);d.setUint16(12,33,true);
    d.setUint32(14,c,true);d.setUint32(18,data.length,true);d.setUint32(22,data.length,true);d.setUint16(26,n.length,true);l.set(n,30);
    const z=new Uint8Array(46+n.length),v=new DataView(z.buffer);
    v.setUint32(0,0x02014b50,true);v.setUint16(4,20,true);v.setUint16(6,20,true);v.setUint16(14,33,true);
    v.setUint32(16,c,true);v.setUint32(20,data.length,true);v.setUint32(24,data.length,true);v.setUint16(28,n.length,true);v.setUint32(42,offset,true);z.set(n,46);
    parts.push(l,data);central.push(z);offset+=l.length+data.length;cs+=z.length;
  }
  const end=new Uint8Array(22),d=new DataView(end.buffer);d.setUint32(0,0x06054b50,true);d.setUint16(8,central.length,true);d.setUint16(10,central.length,true);d.setUint32(12,cs,true);d.setUint32(16,offset,true);
  const out=new Uint8Array(offset+cs+22);let pos=0;for(const b of [...parts,...central,end]){out.set(b,pos);pos+=b.length;}return out;
}
export async function songZip(raw){
  const p=parseSong(raw),manifest={format:"BBOY_PROJECT_V1",record:"song.bbp1",song_sha256:await sha256(raw),bank_sha256:p.bankSha,record_generation:p.generation,created_utc:new Date().toISOString(),embedded_bank:false,assets_sha256:{},desktop_extensions:{fx_schema:1,effects:[]},note:"RAM song snapshot saved by B-Boy Web; sound banks not embedded."};
  const z=storedZip([["song.bbp1",raw],["manifest.json",new TextEncoder().encode(JSON.stringify(manifest,null,2)+"\n")]]);
  need((await inspectProject(z)).song.record.every((v,i)=>v===raw[i]),"Song archive readback mismatch");return z;
}
