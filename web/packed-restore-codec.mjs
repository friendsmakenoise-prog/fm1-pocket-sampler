// B195 host-only codec, deliberately NOT imported into live browser UI.
// Current FM823 does not support these write opcodes. No MIDI access here.
import {crc32} from "./archive.mjs";
export const CAPS=0x30,BEGIN=0x31,DATA=0x32,FINISH=0x33,ABORT=0x34;
export const COUNTS=[600,600,600,64];
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const le32=n=>[n&255,(n>>>8)&255,(n>>>16)&255,(n>>>24)&255];
const validCrc=n=>Number.isInteger(n)&&n>=0&&n<=0xffffffff;
const prefix=[125,66,66,7];
const checksum=b=>127-(b.reduce((a,v)=>a+v,0)&127);
export function pack128(raw){
  need(raw instanceof Uint8Array&&raw.length===128,"128 raw bytes required");
  const b=[];
  for(let p=0;p<raw.length;p+=7){const g=[...raw.subarray(p,p+7)];b.push(g.reduce((a,v,i)=>a|((v>>7)<<i),0),...g.map(v=>v&127));}
  need(b.length===147,"Packed payload size");return b;
}
export function packet(op,nonce,bank=0,index=0,payload){
  need([CAPS,BEGIN,DATA,FINISH,ABORT].includes(op)&&Number.isInteger(nonce)&&nonce>=1&&nonce<=16383,"Invalid packed restore op/nonce");
  need(Number.isInteger(bank)&&bank>=0&&bank<4&&Number.isInteger(index)&&index>=0&&
    (op===CAPS?bank===0&&index===0:op===DATA?index<COUNTS[bank]:index===0),"Invalid bank/index");
  let count=0,encoded=[];
  if(op===DATA){encoded=pack128(payload);}
  else if(op===BEGIN){
    need(payload&&validCrc(payload.newCRC),"Missing new CRC");
    const b=le32(payload.newCRC);
    if(payload.proof!==undefined){
      const p=payload.proof;need(p&&validCrc(p.crc)&&Number.isInteger(p.nonce)&&p.nonce>=1&&p.nonce<=16383&&p.bank===bank,"Invalid packed read proof");
      b.push(...le32(p.crc),p.nonce&255,p.nonce>>8);
    }
    count=b.length;encoded=b.flatMap(v=>[v>>4,v&15]);
  }else need(payload===undefined,"Unexpected payload");
  const body=[...prefix,op,nonce&127,nonce>>7,bank,index&127,index>>7,count,...encoded];
  return Uint8Array.from([240,...body,checksum(body),247]);
}
export function parseReply(frame,op,nonce,bank=0,index=0){
  const b=Array.from(frame);
  const expected=[240,...prefix,96,op,nonce&127,nonce>>7,bank,index&127,index>>7];
  if(!expected.every((v,i)=>b[i]===v))return null;
  need(b.length===15&&b[14]===247&&b.slice(1,-1).every(v=>v>=0&&v<128)&&checksum(b.slice(1,13))===b[13],"Malformed packed write reply");
  const want=op===CAPS?0:op===FINISH?9:1;
  need(b[12]===want,"Packed write refused (status "+b[12]+")");
  return true;
}
export function buildOfflinePlan(bank,raw,proof){
  need(Number.isInteger(bank)&&bank>=0&&bank<4&&raw instanceof Uint8Array&&raw.length===COUNTS[bank]*128,"Invalid bank bytes");
  return {bank,blocks:COUNTS[bank],newCRC:crc32(raw),proof,physicalApprovalRequired:true};
}
