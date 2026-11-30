import {crc32} from "./archive.mjs";
import * as write from "./packed-restore-codec.mjs";
import {inspectSynthBank} from "./synth-bank.mjs";
// Port of bboy_usb.py and bboy_beta187_checksum_review.py. Read-only allowlist.
export const IDENTITY="FM-1_823";
export const packedWriteIdentity=id=>id==="FM-1_824"||id==="FM-1_825";
export const supportedIdentity=id=>id==="FM-1_823"||packedWriteIdentity(id);
export const BANK_CRC=0x2e,DRUM_CRC=0x2f;
export const PACKED_CAPS=0x2a,PACKED_OPEN=0x2b,PACKED_READ=0x2c,PACKED_END=0x2d;
const COUNTS=[600,600,600,64];
const PREFIX=[0x7d,0x42,0x42,0x07];
const equal=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
export function pack7(bytes){
  let acc=0,n=0,out=[];
  for(const v of bytes){acc|=v<<n;n+=8;while(n>=7){out.push(acc&127);acc>>>=7;n-=7;}}
  if(n)out.push(acc&127);return out;
}
export function unpack7(bytes){
  let acc=0,n=0,out=[];
  for(const v of bytes){if(v>127||v<0)throw Error("Invalid SysEx byte");acc|=v<<n;n+=7;if(n>=8){out.push(acc&255);acc>>>=8;n-=8;}}
  return out;
}
export function identityRequest(){return [0xf0,...pack7([0,0x59,0x11,0,0,0,255]),0xf7];}
function body(frame){
  if(frame[0]!==0xf0||frame.at(-1)!==0xf7)return null;
  const raw=Array.from(frame.slice(1,-1));
  return raw.every(v=>Number.isInteger(v)&&v>=0&&v<128)?raw:null;
}
export function parseIdentity(frame){
  const b=body(frame);if(!b||b.length>80)return null;
  const raw=unpack7(b);
  if(raw.length!==34||!equal(raw.slice(0,6),[0,0x59,0x11,27,0,0]))return null;
  const name=raw.slice(6,33);
  if(raw[33]!==((~name.reduce((a,v)=>a+v,0))&255))return null;
  const end=name.indexOf(0);const bytes=end<0?name:name.slice(0,end);
  if(bytes.some(v=>v>127))return null;
  const id=String.fromCharCode(...bytes);
  return /^FM-1_[\x20-\x7e]+$/.test(id)?id:null;
}
function checkArgs(op,nonce,item){
  if(![BANK_CRC,DRUM_CRC].includes(op)||!Number.isInteger(nonce)||nonce<1||nonce>16383||
     !Number.isInteger(item)||item<0||item>=(op===BANK_CRC?4:56))throw Error("Invalid read-only checksum request");
}
function sum(b){return b.reduce((a,v)=>a+v,0)&127;}
export function checksumRequest(op,nonce,item){
  checkArgs(op,nonce,item);const b=[...PREFIX,op,nonce&127,nonce>>7,item,0,0,0];
  return [0xf0,...b,127-sum(b),0xf7];
}
export function parseChecksum(frame,op,nonce,item){
  checkArgs(op,nonce,item);const b=body(frame);
  if(!b||!equal(b.slice(0,11),[...PREFIX,0x60,op,nonce&127,nonce>>7,item,0,0]))return null;
  if(sum(b)!==127)throw Error("Invalid checksum reply");
  if(b.length===13&&b[11]===6)return {unknown:true};
  if(b.length!==21||b[11]!==1||b.slice(12,20).some(v=>v>15))throw Error("Device refused checksum or malformed reply");
  let crc=0;for(let i=0;i<4;i++)crc|=((b[12+2*i]<<4)|b[13+2*i])<<(8*i);
  return {crc:crc>>>0};
}
export function packedRequest(op,nonce,bank=0,index=0){
  if(![PACKED_CAPS,PACKED_OPEN,PACKED_READ,PACKED_END].includes(op)||!Number.isInteger(nonce)||nonce<1||nonce>16383||
     !Number.isInteger(bank)||bank<0||bank>3||!Number.isInteger(index)||index<0||
     (op===PACKED_CAPS?(bank!==0||index!==0):op===PACKED_READ?index>=COUNTS[bank]:index!==0))throw Error("Invalid packed read request");
  const b=[...PREFIX,op,nonce&127,nonce>>7,bank,index&127,index>>7,0];
  return [240,...b,127-sum(b),247];
}
export function unpack128(b){
  if(b.length!==147||b.some(v=>v<0||v>=128))throw Error("Invalid packed payload");
  const out=new Uint8Array(128);let p=0,i=0;
  while(i<128){const n=Math.min(7,128-i),mask=b[p++];if(mask>>n)throw Error("Noncanonical mask");
    for(let j=0;j<n;j++)out[i++]=b[p++]|(((mask>>j)&1)<<7);}
  return out;
}
export function parsePacked(frame,op,nonce,bank=0,index=0){
  packedRequest(op,nonce,bank,index);const b=body(frame);
  if(!b||!equal(b.slice(0,11),[...PREFIX,0x60,op,nonce&127,nonce>>7,bank,index&127,index>>7]))return null;
  const status=op===PACKED_CAPS?0:op===PACKED_END?9:1;
  if(sum(b)!==127||b[11]!==status||b.length!==(op===PACKED_READ?160:13))throw Error("Packed read refused or malformed");
  return op===PACKED_READ?unpack128(b.slice(12,-1)):true;
}
export const DRUM_PACK_CAPS=0x28,DRUM_PACK_READ=0x29;
export function drumReadRequest(op,token,sector=0,index=0){
  if(![DRUM_PACK_CAPS,DRUM_PACK_READ].includes(op)||!Number.isInteger(token)||token<1||token>16383||!Number.isInteger(sector)||sector<0||sector>=56||!Number.isInteger(index)||index<0||index>=32||(op===DRUM_PACK_CAPS&&(sector||index)))throw Error("Invalid packed drum read");
  const b=[...PREFIX,op,token&127,token>>7,sector,index,0,0];return [240,...b,127-sum(b),247];
}
export function parseDrumRead(frame,op,token,sector=0,index=0){
  drumReadRequest(op,token,sector,index);
  const b=body(frame);if(!b||!equal(b.slice(0,11),[...PREFIX,96,op,token&127,token>>7,sector,index,0]))return null;
  if(sum(b)!==127||b[11]!== (op===DRUM_PACK_CAPS?0:1)||b.length!==(op===DRUM_PACK_CAPS?13:160))throw Error("Packed drum read refused or malformed");
  return op===DRUM_PACK_CAPS?true:unpack128(b.slice(12,-1));
}
export function nonce(){const n=new Uint16Array(1);crypto.getRandomValues(n);return (n[0]%16383)+1;}
export class ReadOnlyMidi {
  #restoreInProgress=false;
  constructor(input,output){this.input=input;this.output=output;this.active=null;this.identity=null;}
  // Listener is installed before send; only one outstanding request.
  request(frame,parse,timeout=4000){
    if(this.#restoreInProgress)throw Error("Packed restore owns MIDI");
    return this.#readRequest(frame,parse,timeout);
  }
  #readRequest(frame,parse,timeout=4000){
    // Enforce allowlist again at transport boundary, even if called directly.
    const b=body(frame);
    const allowed=equal(Array.from(frame),identityRequest())||
      (b?.length===12&&[BANK_CRC,DRUM_CRC].includes(b[4])&&
       equal(Array.from(frame),checksumRequest(b[4],b[5]|b[6]<<7,b[7])))||
      (b?.length===12&&[PACKED_CAPS,PACKED_OPEN,PACKED_READ,PACKED_END].includes(b[4])&&
       equal(Array.from(frame),packedRequest(b[4],b[5]|b[6]<<7,b[7],b[8]|b[9]<<7)))||
      (b?.length===12&&[DRUM_PACK_CAPS,DRUM_PACK_READ].includes(b[4])&&equal(Array.from(frame),drumReadRequest(b[4],b[5]|b[6]<<7,b[7],b[8]|b[9]<<7)));
    if(!allowed)throw Error("Non-read-only MIDI command refused");
    return this.#exchange(frame,parse,timeout);
  }
  #exchange(frame,parse,timeout=4000){
    if(this.active)throw Error("A MIDI request is already active");
    if(this.input.state!=="connected"||this.output.state!=="connected")throw Error("MIDI disconnected");
    return new Promise((resolve,reject)=>{
      const finish=(err,value)=>{
        clearTimeout(timer);this.input.removeEventListener("midimessage",onMessage);
        this.active=null;err?reject(err):resolve(value);
      };
      const onMessage=e=>{try{const value=parse(e.data);if(value!==null)finish(null,value);}catch(err){finish(err);}};
      const timer=setTimeout(()=>finish(Error("MIDI response timed out; no automatic retry")),timeout);
      this.active=()=>finish(Error("MIDI request cancelled"));
      this.input.addEventListener("midimessage",onMessage);
      try{this.output.send(frame);}catch(err){finish(err);}
    });
  }
  async identify(){this.identity=await this.request(identityRequest(),parseIdentity);return this.identity;}
  async inventory(progress=()=>{}){
    const expected=this.identity;
    if(!supportedIdentity(expected))throw Error("Checksum inventory requires FM823, FM824 or FM825");
    if(await this.identify()!==expected)throw Error("Firmware identity changed");
    const rows=[];
    for(const [op,count] of [[BANK_CRC,4],[DRUM_CRC,56]]){
      for(let i=0;i<count;i++){
        const token=nonce();
        const value=await this.request(checksumRequest(op,token,i),frame=>parseChecksum(frame,op,token,i));
        rows.push({op,item:i,...value});progress(rows.length,60);
      }
    }
    if(await this.identify()!==expected)throw Error("Firmware identity changed");
    return rows;
  }
  async bankCRC(bank){
    if(!supportedIdentity(this.identity))throw Error("FM823, FM824 or FM825 required");
    const token=nonce();
    return this.request(checksumRequest(BANK_CRC,token,bank),f=>parseChecksum(f,BANK_CRC,token,bank));
  }
  async #bankCRC(bank){
    const token=nonce();
    return this.#readRequest(checksumRequest(BANK_CRC,token,bank),f=>parseChecksum(f,BANK_CRC,token,bank));
  }
  async #readBank(bank,expected,before,progress){
    if(before.unknown)throw Error("No valid bank; cannot back up");
    const token=nonce(),read=(op,b=0,i=0)=>this.#readRequest(packedRequest(op,token,b,i),f=>parsePacked(f,op,token,b,i));
    await read(PACKED_CAPS);await read(PACKED_OPEN,bank);
    const bytes=new Uint8Array(COUNTS[bank]*128);
    for(let i=0;i<COUNTS[bank];i++){
      bytes.set(await read(PACKED_READ,bank,i),i*128);
      if((i+1)%16===0||i+1===COUNTS[bank])progress(i+1,COUNTS[bank]);
    }
    await read(PACKED_END,bank);
    const after=await this.#bankCRC(bank);
    if(after.unknown||before.crc!==after.crc||crc32(bytes)!==before.crc)throw Error("Bank changed or read CRC mismatch");
    return {bytes,crc:before.crc,physicalReads:1,identity:expected,proof:{bank,nonce:token,crc:before.crc}};
  }
  async backupDrums(progress=()=>{}){
    if(this.#restoreInProgress||this.active||!supportedIdentity(this.identity))throw Error("MIDI busy or unsupported firmware");
    const expected=this.identity,token=nonce(),read=(op,sector=0,index=0)=>this.#readRequest(drumReadRequest(op,token,sector,index),f=>parseDrumRead(f,op,token,sector,index));
    this.#restoreInProgress=true;
    try{
      if(await this.#readRequest(identityRequest(),parseIdentity)!==expected)throw Error("Firmware identity changed");
      const checks=async()=>{const a=[];for(let i=0;i<56;i++){const n=nonce(),v=await this.#readRequest(checksumRequest(DRUM_CRC,n,i),f=>parseChecksum(f,DRUM_CRC,n,i));if(v.unknown)throw Error("Unknown drum sector "+i);a.push(v.crc);}return a;};
      const before=await checks(),raw=new Uint8Array(229376);
      await read(DRUM_PACK_CAPS);
      for(let s=0;s<56;s++){for(let j=0;j<32;j++)raw.set(await read(DRUM_PACK_READ,s,j),s*4096+j*128);progress(s+1,56);}
      const after=await checks();
      for(let s=0;s<56;s++)if(before[s]!==after[s]||crc32(raw.subarray(s*4096,(s+1)*4096))!==before[s])throw Error("Drum sector CRC changed: "+s);
      if(await this.#readRequest(identityRequest(),parseIdentity)!==expected)throw Error("Firmware identity changed");
      return {raw,identity:expected,sectorCRCs:before,physicalReads:1};
    }finally{this.#restoreInProgress=false;}
  }
  async backupBank(bank,progress=()=>{}){
    if(this.#restoreInProgress)throw Error("Packed restore owns MIDI");
    const expected=this.identity;
    if(!supportedIdentity(expected)||await this.identify()!==expected)throw Error("Firmware identity changed or unsupported");
    const result=await this.#readBank(bank,expected,await this.bankCRC(bank),progress);
    if(await this.identify()!==expected)throw Error("Firmware identity changed");
    const {proof,...backup}=result;return backup;
  }
  async restoreSample(bank,raw,options){
    if(!Number.isInteger(bank)||bank<0||bank>2)throw Error("A/B/C sample required");
    return this.restoreBank(bank,raw,options);
  }
  // Shared packed engine, explicit consent and firmware physical gate.
  async restoreBank(bank,raw,{saveBackup,confirm,progress=()=>{}}={}){
    if(this.#restoreInProgress||this.active)throw Error("MIDI is busy");
    const expected=this.identity;
    if(!packedWriteIdentity(expected)||!Number.isInteger(bank)||bank<0||bank>3||
       !(raw instanceof Uint8Array)||raw.length!==COUNTS[bank]*128||
       typeof saveBackup!=="function"||typeof confirm!=="function")throw Error("FM824 or FM825 and a validated bank source required");
    const bytes=raw.slice(),targetCRC=crc32(bytes),token=nonce();
    let attempted=false,finished=false,backupPath=null;
    this.#restoreInProgress=true;
    const send=(op,index=0,payload)=>this.#exchange(write.packet(op,token,op===write.CAPS?0:bank,index,payload),
      f=>write.parseReply(f,op,token,op===write.CAPS?0:bank,index),8000);
    try{
      if(bank===3)await inspectSynthBank(bytes);
      if(await this.#readRequest(identityRequest(),parseIdentity)!==expected)throw Error("Firmware identity changed");
      await send(write.CAPS);
      const before=await this.#bankCRC(bank);
      if(!before.unknown&&before.crc===targetCRC)return {state:"unchanged"};
      let proof;
      if(!before.unknown){
        const backup=await this.#readBank(bank,expected,before,(n,t)=>progress("Backing up",n,t));
        if(bank===3)await inspectSynthBank(backup.bytes);
        proof=backup.proof;
        backupPath=await saveBackup(backup);
        if(typeof backupPath!=="string"||!backupPath)throw Error("Backup was not saved");
      }
      // Unknown is NOT blank. The short BEGIN asks firmware to prove erased-only.
      // No identity, inventory or read restart between proof and BEGIN.
      if(await confirm({bank,unknown:!!before.unknown,backupPath,targetCRC})!==true)return {state:"cancelled",backupPath};
      attempted=true;
      progress("Authorising",0,COUNTS[bank]);
      await send(write.BEGIN,0,{newCRC:targetCRC,...(proof?{proof}:{})});
      for(let i=0;i<COUNTS[bank];i++){
        await send(write.DATA,i,bytes.subarray(i*128,(i+1)*128));
        if((i+1)%16===0||i+1===COUNTS[bank])progress("Uploading",i+1,COUNTS[bank]);
      }
      progress("Verifying flash",COUNTS[bank],COUNTS[bank]);
      await send(write.FINISH);finished=true;
      const after=await this.#bankCRC(bank);
      if(after.unknown||after.crc!==targetCRC)throw Error("Final device CRC mismatch");
      if(await this.#readRequest(identityRequest(),parseIdentity)!==expected)throw Error("Firmware identity changed after commit");
      return {state:"verified",crc:targetCRC,backupPath};
    }catch(e){
      if(attempted&&!finished){
        try{await send(write.ABORT);}catch{}
      }
      throw Error((attempted?"Restore stopped after BEGIN was attempted; bank state must be rechecked. ":"Restore stopped before BEGIN. ")+e.message+(backupPath?" Backup: "+backupPath:""));
    }finally{this.#restoreInProgress=false;}
  }
  cancel(){this.active?.();}
}
