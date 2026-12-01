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

export function decodeVoice(p){
  need(p instanceof Uint8Array&&p.length===128&&p.every(v=>v<128),"Invalid DX7 packed voice");
  const v=new Uint8Array(155);
  for(let op=0;op<6;op++){
    const a=op*17,b=op*21;v.set(p.subarray(a,a+11),b);
    v[b+11]=p[a+11]&3;v[b+12]=(p[a+11]>>2)&3;v[b+13]=p[a+12]&7;v[b+14]=p[a+13]&3;v[b+15]=(p[a+13]>>2)&7;v[b+16]=p[a+14];v[b+17]=p[a+15]&1;v[b+18]=(p[a+15]>>1)&31;v[b+19]=p[a+16];v[b+20]=(p[a+12]>>3)&15;
  }
  v.set(p.subarray(102,111),126);v[135]=p[111]&7;v[136]=(p[111]>>3)&1;v.set(p.subarray(112,116),137);
  v[141]=p[116]&1;v[142]=(p[116]>>1)&7;v[143]=(p[116]>>4)&7;v[144]=p[117];v.set(p.subarray(118,128),145);
  need(Array.from({length:6},(_,i)=>i).every(i=>OP_LIMITS.every((max,j)=>v[i*21+j]<=max))&&GLOBAL_LIMITS.every((max,j)=>v[126+j]<=max),"DX7 voice parameters out of range");return v;
}
export function parseSyx(raw){
  need(raw instanceof Uint8Array&&[4104,8208].includes(raw.length),"Choose one or two Yamaha DX7 32-voice bulk frames");
  const voices=[];
  for(let off=0;off<raw.length;off+=4104){
    const f=raw.subarray(off,off+4104),b=f.subarray(6,4102);
    need(f[0]===240&&f[1]===67&&f[2]<=15&&f[3]===9&&f[4]===32&&f[5]===0&&f[4103]===247&&f[4102]<128&&b.every(v=>v<128)&&((b.reduce((a,v)=>a+v,0)+f[4102])&127)===0,"Invalid Yamaha frame/checksum");
    for(let i=0;i<32;i++){const p=b.slice(i*128,(i+1)*128);decodeVoice(p);voices.push(p);}
  }return voices;
}
export const voiceName=(v,bass=false)=>String.fromCharCode(...v.subarray(bass?145:118,bass?155:128)).replace(/[^\x20-\x7e]/g," ").trim()||"(unnamed)";
export async function listPresets(bank){
  await inspectSynthBank(bank);const out=[];
  for(let i=0;i<128;i++){const s=bank[64+i];if(s!==255)out.push({id:i+1,kind:"DX7",name:voiceName(bank.subarray(192+s*128,320+s*128))});}
  for(let i=0;i<10;i++)out.push({id:i+1,kind:"Bass",name:voiceName(bank.subarray(6608+i*155,6763+i*155),true)});return out;
}
export async function editPreset(bank,kind,id,{voice,name,fromId}={}){
  await inspectSynthBank(bank);need(Number.isInteger(id)&&["DX7","Bass"].includes(kind),"Invalid preset");
  const out=bank.slice(),d=new DataView(out.buffer);
  const offset=n=>{need(Number.isInteger(n)&&n>=1&&n<=(kind==="DX7"?128:10),"Invalid preset ID");if(kind==="Bass")return 6608+(n-1)*155;const slot=bank[63+n];need(slot!==255,"Unmapped DX7 preset");return 192+slot*128;};
  const at=offset(id),len=kind==="DX7"?128:155;
  if(voice){const decoded=decodeVoice(voice);out.set(kind==="DX7"?voice:decoded,at);}
  else if(fromId!==undefined)out.set(bank.subarray(offset(fromId),offset(fromId)+len),at);
  if(name!==undefined){need(typeof name==="string"&&/^[\x20-\x7e]{1,10}$/.test(name),"Name must be 1–10 printable ASCII characters");out.fill(32,at+len-10,at+len);out.set(new TextEncoder().encode(name),at+len-10);}
  if(kind==="DX7"){d.setUint32(24,crc32(out.subarray(192,6592)),true);out.set(new Uint8Array(await crypto.subtle.digest("SHA-256",out.subarray(64,6592))),28);d.setUint32(60,crc32(out.subarray(0,60)),true);}
  else d.setUint32(6604,crc32(out.subarray(6608,8158)),true);
  await inspectSynthBank(out);return out;
}
