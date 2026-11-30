// B197 offline drum planner. No MIDI, flash or firmware packaging.
import {crc32,crcHex,sha256,unzip} from "./archive.mjs";
export const SIZE=229376,SECTOR=4096,BASE=0x5a000;
export const KEY_TO_VOICE=[7,6,4,3,2,5,1,0,8,9,10,11,12,13,14,15];
export const RATES=[24000,24000,16000,24000,24000,16000,16000,16000,16000,16000,24000,16000,12000,24000,24000,16000];
export const CAPS=[2,3,2,4,1,3,2,2,5,2,2,3,13,6,2,2].map(n=>n*SECTOR);
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const equal=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
const dv=b=>new DataView(b.buffer,b.byteOffset,b.byteLength);
const ascii=b=>String.fromCharCode(...b);
const u32=(b,i)=>dv(b).getUint32(i,true);
const set=(b,i,v)=>dv(b).setUint32(i,v,true);
const metaCRC=b=>{const x=new Uint8Array(4092);x.set(b.subarray(0,28));x.set(b.subarray(32),28);return crc32(x);};
function seal(b){set(b,28,metaCRC(b));return b;}
export function cryptDrums(b){
  need(b instanceof Uint8Array&&b.length===SIZE,"Invalid drum region size");
  const out=new Uint8Array(SIZE);
  for(let i=0;i<SIZE;i+=32){
    let seed=0x980f^((BASE+i-0x4000)>>2);
    for(let j=0;j<32;j++){out[i+j]=b[i+j]^(seed&255);seed=((seed<<1)^((seed&0x8000)?0x1021:0))&65535;}
  }return out;
}
export function inspectDrums(b){
  need(b instanceof Uint8Array&&b.length===SIZE&&ascii(b.subarray(0,4))==="BBD1","Invalid BBD1 bank");
  const a=b.subarray(0,SECTOR),z=b.subarray(SECTOR,2*SECTOR);
  const neutral=ascii(a.subarray(36,40))==="BN25"||ascii(z.subarray(36,40))==="BN25";
  if(neutral)need(ascii(a.subarray(36,40))==="BN25"&&ascii(z.subarray(36,40))==="BN25"&&a.every((v,i)=>v===z[i]||(i>=28&&i<36)),"Inconsistent BN25 metadata");
  else need(equal(a,z),"Redundant metadata differs");
  need([0x31444242,1,16,2,54,SIZE].every((v,i)=>u32(a,i*4)===v)&&u32(a,28)===metaCRC(a)&&u32(z,28)===metaCRC(z),"BBD1 metadata CRC or geometry invalid");
  let off=8192;const pads=[];
  for(let i=0;i<16;i++){
    const pos=64+i*40,used=u32(a,pos+12),cap=CAPS[i];
    need(u32(a,pos)===i&&u32(a,pos+4)===off&&u32(a,pos+8)===cap&&used>0&&used<=cap&&u32(a,pos+16)===RATES[i],"Pad bounds or rate invalid");
    const audio=b.subarray(off,off+used),name=ascii(a.subarray(pos+24,pos+40)).replace(/\x00+$/,"");
    need(/^[\x20-\x7e]{1,16}$/.test(name)&&crc32(audio)===u32(a,pos+20)&&b.subarray(off+used,off+cap).every(v=>v===255),"Pad content, name or padding invalid: "+(i+1));
    pads.push({voice:i,key:KEY_TO_VOICE.indexOf(i)+1,name,off,cap,rate:RATES[i],audio:audio.slice()});off+=cap;
  }
  return {neutral,pads};
}
export async function inspectKit(raw){
  need(raw instanceof Uint8Array&&raw.length<=800000,"Invalid kit size");
  const m=await unzip(raw,800000),manifest=m.get("manifest.json");
  need(m.size===17&&manifest&&manifest.length<=100000,"Invalid kit members");
  const meta=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(manifest));
  const same=(a,b)=>Array.isArray(a)&&equal(a,b);
  need(meta.format==="BBOY-BETA124-DRUM-KIT-V1"&&meta.transfer_enabled===false&&meta.physical_nor_allocation===null&&same(meta.physical_key_to_internal_voice,KEY_TO_VOICE)&&meta.pads?.length===16&&meta.layout?.total_bytes===SIZE&&meta.layout.sector_bytes===SECTOR&&meta.layout.metadata_sectors===2&&same(meta.layout.fixed_pad_capacity,CAPS),"Kit manifest incompatible");
  const pads=[];
  for(let i=0;i<16;i++){
    const b=m.get("pads/"+String(i).padStart(2,"0")+".ulaw"),p=meta.pads[i];
    need(b&&b.length>0&&b.length<=CAPS[i]&&p.voice===i&&p.physical_key===KEY_TO_VOICE.indexOf(i)+1&&p.rate_hz===RATES[i]&&p.capacity===CAPS[i]&&p.length===b.length&&typeof p.name==="string"&&/^[\x20-\x7e]{1,16}$/.test(p.name)&&p.crc32===crcHex(b)&&p.sha256===await sha256(b),"Kit pad invalid: "+i);
    pads.push({voice:i,key:p.physical_key,name:p.name,audio:b});
  }return pads;
}
export async function validateArchivedDrums(sounds){
  const raw=sounds.get("drums_raw_encrypted.bin"),plain=sounds.get("drums.bbd1");
  need(raw&&plain&&equal(cryptDrums(raw),plain),"Archived encrypted/plain drum data mismatch");
  const actual=inspectDrums(plain).pads,kit=sounds.get("drums.bbdk");
  if(kit){const editable=await inspectKit(kit);need(actual.every((p,i)=>p.name===editable[i].name&&equal(p.audio,editable[i].audio)),"Editable kit differs from archived physical bank");}
  return actual;
}
const table=Uint16Array.from({length:256},(_,n)=>{let c=n<<8;for(let i=0;i<8;i++)c=((c<<1)^((c&0x8000)?0x1021:0))&65535;return c;});
export function crc16(b){let c=0;for(const x of b)c=((c<<8)^table[(c>>>8)^x])&65535;return c;}
function solve(effects,target){
  const pivots=new Map();
  for(let i=0;i<32;i++){
    let d=effects[i],mask=(1<<i)>>>0;
    while(d){const bit=31-Math.clz32(d);if(!pivots.has(bit)){pivots.set(bit,[d,mask]);break;}const [v,m]=pivots.get(bit);d^=v;mask=(mask^m)>>>0;}
  }
  let result=0;
  for(let bit=15;bit>=0;bit--)if(target&(1<<bit)){need(pivots.has(bit),"CRC-neutral matrix rank insufficient");const [v,m]=pivots.get(bit);target^=v;result=(result^m)>>>0;}
  need(target===0&&pivots.size===16,"CRC-neutral solution failed");return result;
}
export function planPad(oldRaw,target,key){
  need(Number.isInteger(key)&&key>=1&&key<=16,"Choose physical pad 1–16");
  const old=cryptDrums(oldRaw),pads=inspectDrums(old).pads,v=KEY_TO_VOICE[key-1],p=pads[v],t=target[v];
  need(t?.voice===v&&t.audio instanceof Uint8Array&&t.audio.length>0&&t.audio.length<=p.cap&&typeof t.name==="string"&&/^[\x20-\x7e]{1,16}$/.test(t.name),"Invalid target pad");
  if(equal(p.audio,t.audio)){need(p.name===t.name,"Name-only change not supported by current firmware");return {state:"unchanged",key};}
  const next=old.slice(),a=next.subarray(0,SECTOR),pos=64+v*40;
  next.fill(255,p.off,p.off+p.cap);next.set(t.audio,p.off);
  set(a,pos+12,t.audio.length);set(a,pos+20,crc32(t.audio));a.fill(0,pos+24,pos+40);a.set(new TextEncoder().encode(t.name),pos+24);
  // Python canonical first metadata: reserved bytes all FF, except BN25 marker.
  a.fill(255,24,28);a.fill(255,32,64);a.set(new TextEncoder().encode("BN25"),36);a.fill(255,704);seal(a);
  const second=next.subarray(SECTOR,2*SECTOR);
  const withNonce=n=>{second.set(a);set(second,32,n);seal(second);return crc16(next);};
  // Equal-length region CRC16 equality implies unchanged enclosing CRC16 for
  // ANY identical prefix/suffix. Independent of firmware application bytes.
  const before=crc16(old),zero=withNonce(0),effects=Array.from({length:32},(_,i)=>withNonce((1<<i)>>>0)^zero);
  const nonce=solve(effects,before^zero);need(withNonce(nonce)===before,"CRC16 not preserved");
  const checked=inspectDrums(next).pads;
  need(checked.every((x,i)=>i===v?x.name===t.name&&equal(x.audio,t.audio):x.name===pads[i].name&&equal(x.audio,pads[i].audio)),"Unselected pad changed");
  const nextRaw=cryptDrums(next),changes=[];
  for(let i=0;i<56;i++){
    const a=oldRaw.slice(i*SECTOR,(i+1)*SECTOR),b=nextRaw.slice(i*SECTOR,(i+1)*SECTOR);
    if(equal(a,b))continue;
    need(i<2||(i*SECTOR>=p.off&&(i+1)*SECTOR<=p.off+p.cap),"Sector outside selected pad");
    const oldCRC=crc32(a),newCRC=crc32(b);need(oldCRC!==newCRC,"Ambiguous sector CRC");
    changes.push({sector:i,oldCRC,newCRC,bytes:b});
  }
  changes.sort((a,b)=>(a.sector<2?a.sector+56:a.sector)-(b.sector<2?b.sector+56:b.sector));
  need(changes.length>=3&&changes.at(-2).sector===0&&changes.at(-1).sector===1&&crc32(old)!==crc32(next),"Firmware requires audio then both metadata sectors");
  return {state:"prepared",key,oldName:p.name,newName:t.name,oldCRC:crc32(old),newCRC:crc32(next),crc16:before,nonce,changes,plain:next,raw:nextRaw};
}

// A deliberately short, low-level synthetic tone; never modifies the source.
// Standard G.711 mu-law encoding, with the pad's existing sample rate.
export function makeTestDrumSource(raw,key){
  need(Number.isInteger(key)&&key>=1&&key<=16,"Choose physical pad 1–16");
  const pads=inspectDrums(cryptDrums(raw)).pads,v=KEY_TO_VOICE[key-1],p=pads[v];
  const n=Math.min(p.cap,Math.round(p.rate*0.12));
  const audio=Uint8Array.from({length:n},(_,i)=>{
    const t=i/p.rate,envelope=Math.min(1,t/0.005)*Math.exp(-t/0.035)*Math.min(1,(n-i)/(p.rate*0.008));
    const sample=Math.round(5500*envelope*Math.sin(2*Math.PI*330*t));
    let x=Math.min(32635,Math.abs(sample))+132,exponent=7,mask=0x4000;
    while(exponent>0&&!(x&mask)){exponent--;mask>>=1;}
    return (~((sample<0?128:0)|(exponent<<4)|((x>>(exponent+3))&15)))&255;
  });
  need(!equal(audio,p.audio),"Test sound already present; restore the original backup first or choose another pad");
  const target=pads.map((x,i)=>i===v?{...x,name:"TEST TONE",audio}:x);
  const plan=planPad(raw,target,key);
  need(plan.state==="prepared","Test plan did not change the selected pad");
  return plan;
}
