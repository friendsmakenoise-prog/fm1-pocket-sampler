// B197/FM825 packed drum writer wire format; no MIDI access.
import {pack128} from "./packed-restore-codec.mjs";
export const CAPS=0x35,BEGIN=0x36,SELECT=0x37,DATA=0x38,SEAL=0x39,VERIFY=0x3a,ABORT=0x3b;
const prefix=[125,66,66,7];
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const sum=b=>127-(b.reduce((a,v)=>a+v,0)&127);
const valid=n=>Number.isInteger(n)&&n>=0&&n<=0xffffffff;
const le32=n=>[n&255,(n>>>8)&255,(n>>>16)&255,(n>>>24)&255];
export function packet(op,nonce,sector=0,index=0,payload){
  need([CAPS,BEGIN,SELECT,DATA,SEAL,VERIFY,ABORT].includes(op)&&Number.isInteger(nonce)&&nonce>=1&&nonce<=16383,"Invalid drum op/nonce");
  need(Number.isInteger(sector)&&Number.isInteger(index)&&index>=0&&
    (op===BEGIN?sector>=1&&sector<=16:[SELECT,DATA,SEAL].includes(op)?sector>=0&&sector<56:sector===0)&&
    (op===DATA?index<32:index===0),"Invalid drum pad/sector/index");
  let count=0,encoded=[];
  if(op===DATA)encoded=pack128(payload);
  else if(op===BEGIN||op===SELECT){
    need(payload&&valid(payload.oldCRC)&&valid(payload.newCRC)&&payload.oldCRC!==payload.newCRC,"Invalid drum transition CRCs");
    count=8;encoded=[...le32(payload.oldCRC),...le32(payload.newCRC)].flatMap(v=>[v>>4,v&15]);
  }else need(payload===undefined,"Unexpected drum payload");
  const b=[...prefix,op,nonce&127,nonce>>7,sector,index&127,index>>7,count,...encoded];
  return Uint8Array.from([240,...b,sum(b),247]);
}
export function reply(frame,op,nonce,sector=0,index=0){
  const b=Array.from(frame),head=[240,...prefix,96,op,nonce&127,nonce>>7,sector,index&127,index>>7];
  if(!head.every((v,i)=>b[i]===v))return null;
  need(b.length===15&&b[14]===247&&b.slice(1,-1).every(v=>Number.isInteger(v)&&v>=0&&v<128)&&sum(b.slice(1,13))===b[13],"Malformed drum write reply");
  const expected=op===CAPS?0:op===SEAL||op===VERIFY?9:1;
  need(b[12]===expected,"Drum write refused (status "+b[12]+")");
  return true;
}
