import {crc32,parseSong,hex,BANKS,requireSongFirmware} from "./archive.mjs";
import * as song from "./song-sync.mjs";
import * as write from "./packed-restore-codec.mjs";
import {inspectSynthBank} from "./synth-bank.mjs";
import * as drum from "./drum-write-codec.mjs";
import {validateArchivedDrums,planPad,cryptDrums,inspectDrums} from "./drum-plan.mjs";
// Port of bboy_usb.py and bboy_beta187_checksum_review.py. Read-only allowlist.
export const IDENTITY="FM-1_823";
export const drumWriteIdentity=id=>id==="FM-1_825"||id==="FM-1_826"||id==="FM-1_827"||id==="FM-1_828"||id==="FM-1_829"||id==="FM-1_830"||id==="FM-1_832"||id==="FM-1_833"||id==="FM-1_834"||id==="FM-1_835"||id==="FM-1_836"||id==="FM-1_837"||id==="FM-1_838"||id==="FM-1_840"||id==="FM-1_841"||id==="FM-1_842"||id==="FM-1_843"||id==="FM-1_844"||id==="FM-1_845"||id==="FM-1_846"||id==="FM-1_849"||id==="FM-1_850"||id==="FM-1_851"||id==="FM-1_852"||id==="FM-1_853"||id==="FM-1_854"||id==="FM-1_855"||id==="FM-1_856"||id==="FM-1_857"||id==="FM-1_858";
export const packedWriteIdentity=id=>id==="FM-1_824"||drumWriteIdentity(id);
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
  #drumRecoveryRequired=false;
  get drumRecoveryRequired(){return this.#drumRecoveryRequired;}
  constructor(input,output){this.input=input;this.output=output;this.active=null;this.identity=null;}
  // Listener is installed before send; only one outstanding request.
  request(frame,parse,timeout=4000){
    if(this.#drumRecoveryRequired)throw Error("Drum recovery required; keep power connected");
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
    const songRead=b&&b[0]===125&&b[1]===66&&b[2]===66&&b[3]===1&&[song.INFO,song.READ].includes(b[4])&&equal(Array.from(frame),song.songPacket(b[4],b[5]|b[6]<<7,b[4]===song.READ?(b[7]|b[8]<<7):0));
    if(!allowed&&!songRead)throw Error("Non-read-only MIDI command refused");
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
    if(!supportedIdentity(expected))throw Error("Checksum inventory requires FM823–830 or FM832–838 or FM840–846 / FM849–858");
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
    if(!supportedIdentity(this.identity))throw Error("FM823–830 or FM832–838 or FM840–846 / FM849–858 required");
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
  async #readSong(expected,progress=()=>{}){
    if(await this.#readRequest(identityRequest(),parseIdentity)!==expected)throw Error("Firmware identity changed");
    const token=nonce(),read=(op,index=0)=>this.#readRequest(song.songPacket(op,token,index),f=>song.songReply(f,op,token,index));
    const info=await read(song.INFO),bankSha=hex(info.data);
    if(info.empty)return {record:null,bankSha};
    const raw=new Uint8Array(Math.ceil(info.ack/32)*32);
    for(let i=0;i<raw.length/32;i++){raw.set((await read(song.READ,i)).data,i*32);progress(Math.min((i+1)*32,info.ack),info.ack);}
    const record=raw.slice(0,info.ack);
    if(parseSong(record).bankSha!==bankSha)throw Error("Song bank tag mismatch");
    if(await this.#readRequest(identityRequest(),parseIdentity)!==expected)throw Error("Firmware identity changed");
    return {record,bankSha};
  }
  async captureComplete(progress=()=>{}){
    const expected=this.identity;
    if(this.#drumRecoveryRequired||this.#restoreInProgress||this.active||!packedWriteIdentity(expected))throw Error("FM824–830 or FM832–838 or FM840–846 / FM849–858 and idle MIDI required");
    this.#restoreInProgress=true;
    try{
      const start=await this.#readSong(expected);
      if(!start.record)throw Error("No valid RAM snapshot; capture with onboard SAVE first");
      const rounds=[];
      for(let round=1;round<=2;round++){
        const assets=new Map();
        for(let i=0;i<4;i++){
          if(await this.#readRequest(identityRequest(),parseIdentity)!==expected)throw Error("Firmware identity changed");
          const data=await this.#readBank(i,expected,await this.#bankCRC(i),(n,t)=>progress("Pass "+round+"/2 · "+BANKS[i],n,t));
          assets.set(BANKS[i],data.bytes);
          if(round===2&&!equal(data.bytes,rounds[0].get(BANKS[i])))throw Error("Sound changed between reads: "+BANKS[i]);
        }
        const d=await this.#captureDrums(expected,(n,t)=>progress("Pass "+round+"/2 · Drums",n,t));
        assets.set("drums_raw_encrypted.bin",d.raw);
        if(round===2&&!equal(d.raw,rounds[0].get("drums_raw_encrypted.bin")))throw Error("Drum bank changed between reads");
        rounds.push(assets);
      }
      const end=await this.#readSong(expected);
      if(!end.record||!equal(start.record,end.record)||start.bankSha!==end.bankSha)throw Error("Song changed during complete capture");
      // Recheck all device sound CRCs against the captured bytes at the end.
      for(let i=0;i<4;i++){const c=await this.#bankCRC(i);if(c.unknown||c.crc!==crc32(rounds[0].get(BANKS[i])))throw Error("Bank changed before capture completed");}
      const crc=await this.#drumChecks(),raw=rounds[0].get("drums_raw_encrypted.bin");
      if(crc.some((c,i)=>c!==crc32(raw.subarray(i*4096,(i+1)*4096))))throw Error("Drums changed before capture completed");
      if(await this.#readRequest(identityRequest(),parseIdentity)!==expected)throw Error("Firmware identity changed");
      return {identity:expected,record:start.record,recordAfter:end.record,first:rounds[0],second:rounds[1]};
    }finally{this.#restoreInProgress=false;}
  }
  async captureSong(progress=()=>{}){
    if(this.#drumRecoveryRequired||this.#restoreInProgress||this.active||!packedWriteIdentity(this.identity))throw Error("FM824–830 or FM832–838 or FM840–846 / FM849–858 and idle MIDI required");
    this.#restoreInProgress=true;
    try{return await this.#readSong(this.identity,progress);}finally{this.#restoreInProgress=false;}
  }
  async restoreSong(raw,{saveBackup,confirm,progress=()=>{}}={}){
    const expected=this.identity;
    if(this.#drumRecoveryRequired||this.#restoreInProgress||this.active||!packedWriteIdentity(expected)||!(raw instanceof Uint8Array)||typeof saveBackup!=="function"||typeof confirm!=="function")throw Error("Song restore unavailable");
    const record=raw.slice(),parsed=parseSong(record),token=nonce();
    requireSongFirmware(parsed,expected);
    this.#restoreInProgress=true;let begun=false,backupPath=null;
    const send=(op,index=0,data)=>this.#exchange(song.songPacket(op,token,index,data),f=>song.songReply(f,op,token,index),8000);
    try{
      const prior=await this.#readSong(expected);
      if(prior.bankSha!==parsed.bankSha)throw Error("Device project bank tag differs; no RAM write");
      if(prior.record&&equal(prior.record,record))return {state:"unchanged"};
      if(prior.record){backupPath=await saveBackup(prior.record.slice());if(typeof backupPath!=="string"||!backupPath)throw Error("Previous song not saved");}
      if(await confirm({backupPath,empty:!prior.record})!==true)return {state:"cancelled",backupPath};
      const check=await this.#readSong(expected);
      if(check.bankSha!==prior.bankSha||!!check.record!==!!prior.record||(check.record&&!equal(check.record,prior.record)))throw Error("RAM snapshot changed since backup");
      begun=true;await send(song.BEGIN,record.length);
      const blocks=Math.ceil(record.length/32);
      for(let i=0;i<blocks;i++){const b=new Uint8Array(32);b.set(record.subarray(i*32,(i+1)*32));await send(song.WRITE,i,b);progress(Math.min((i+1)*32,record.length),record.length);}
      if((await send(song.COMMIT)).ack!==blocks)throw Error("COMMIT count mismatch");
      const got=await this.#readSong(expected);
      if(!got.record||!equal(got.record,record))throw Error("Song exact readback mismatch");
      return {state:"verified",backupPath};
    }catch(e){if(begun){try{await send(song.ABORT);}catch{}}
      throw Error((begun?"RAM recall failed; previous saved snapshot may need restoring. ":"No song BEGIN sent. ")+e.message+(backupPath?" Backup: "+backupPath:""));
    }finally{this.#restoreInProgress=false;}
  }
  async #drumChecks(){
    const a=[];
    for(let i=0;i<56;i++){
      const n=nonce(),v=await this.#readRequest(checksumRequest(DRUM_CRC,n,i),f=>parseChecksum(f,DRUM_CRC,n,i));
      if(v.unknown)throw Error("Unknown drum sector "+i);a.push(v.crc);
    }
    return a;
  }
  async #captureDrums(expected,progress){
    const token=nonce(),read=(op,sector=0,index=0)=>this.#readRequest(drumReadRequest(op,token,sector,index),f=>parseDrumRead(f,op,token,sector,index));
    if(await this.#readRequest(identityRequest(),parseIdentity)!==expected)throw Error("Firmware identity changed");
    const before=await this.#drumChecks(),raw=new Uint8Array(229376);
    await read(DRUM_PACK_CAPS);
    for(let s=0;s<56;s++){for(let j=0;j<32;j++)raw.set(await read(DRUM_PACK_READ,s,j),s*4096+j*128);progress(s+1,56);}
    const after=await this.#drumChecks();
    for(let s=0;s<56;s++)if(before[s]!==after[s]||crc32(raw.subarray(s*4096,(s+1)*4096))!==before[s])throw Error("Drum sector CRC changed: "+s);
    if(await this.#readRequest(identityRequest(),parseIdentity)!==expected)throw Error("Firmware identity changed");
    return {raw,identity:expected,sectorCRCs:before,physicalReads:1};
  }
  async backupDrums(progress=()=>{}){
    if(this.#drumRecoveryRequired||this.#restoreInProgress||this.active||!supportedIdentity(this.identity))throw Error("MIDI busy, recovery required or unsupported firmware");
    this.#restoreInProgress=true;
    try{return await this.#captureDrums(this.identity,progress);}
    finally{this.#restoreInProgress=false;}
  }
  // Plan internally from fresh physical bytes. Never accept a caller-supplied
  // raw flash plan, never send archived encrypted sectors as an upload.
  async restoreDrumPad(key,sounds,{saveBackup,confirm,progress=()=>{}}={}){
    if(this.#drumRecoveryRequired||this.#restoreInProgress||this.active)throw Error("MIDI busy or drum recovery required");
    const expected=this.identity;
    if(!drumWriteIdentity(expected)||!Number.isInteger(key)||key<1||key>16||typeof saveBackup!=="function"||typeof confirm!=="function")throw Error("FM825–830 or FM832–838 or FM840–846 / FM849–858, physical pad and backup/confirmation callbacks required");
    this.#restoreInProgress=true;
    const token=nonce();
    let beginAttempted=false,eraseAttempted=false,finishAck=false,backupPath=null;
    const send=(op,sector=0,index=0,payload)=>this.#exchange(drum.packet(op,token,sector,index,payload),f=>drum.reply(f,op,token,sector,index),op===drum.VERIFY||op===drum.BEGIN?15000:8000);
    try{
      const target=await validateArchivedDrums(sounds);
      const current=await this.#captureDrums(expected,(n,t)=>progress("Backing up current kit",n,t));
      const plan=planPad(current.raw,target,key);
      if(plan.state==="unchanged")return {state:"unchanged",key};
      // Independent copies to the storage callback: cannot mutate our plan.
      backupPath=await saveBackup({...current,raw:current.raw.slice(),sectorCRCs:[...current.sectorCRCs]},
        {key,oldName:plan.oldName,newName:plan.newName,oldCRC:plan.oldCRC,newCRC:plan.newCRC,crc16:plan.crc16,raw:plan.raw.slice(),plain:plan.plain.slice(),sectors:plan.changes.map(s=>({sector:s.sector,oldCRC:s.oldCRC,newCRC:s.newCRC}))});
      if(typeof backupPath!=="string"||!backupPath)throw Error("Recovery files not saved");
      // Recheck after potentially slow local I/O, before asking for physical consent.
      if(await this.#readRequest(identityRequest(),parseIdentity)!==expected)throw Error("Firmware identity changed");
      const now=await this.#drumChecks();
      if(now.some((c,i)=>c!==current.sectorCRCs[i]))throw Error("Drum bank changed since backup");
      await send(drum.CAPS);
      if(await confirm({key,oldName:plan.oldName,newName:plan.newName,sectors:plan.changes.length,backupPath})!==true)return {state:"cancelled",backupPath};
      beginAttempted=true;progress("Authorising pad",0,plan.changes.length);
      await send(drum.BEGIN,key,0,{oldCRC:plan.oldCRC,newCRC:plan.newCRC});
      let done=0;
      for(const s of plan.changes){
        eraseAttempted=true; // SELECT can erase even if its ACK is lost.
        progress("Writing sector "+s.sector,done,plan.changes.length*32);
        await send(drum.SELECT,s.sector,0,{oldCRC:s.oldCRC,newCRC:s.newCRC});
        for(let i=0;i<32;i++){
          await send(drum.DATA,s.sector,i,s.bytes.subarray(i*128,(i+1)*128));
          done++;if(i%8===7)progress("Writing sector "+s.sector,done,plan.changes.length*32);
        }
        await send(drum.SEAL,s.sector);
      }
      progress("Verifying bank and boot CRCs",0,1);
      await send(drum.VERIFY);finishAck=true;
      // Full exact physical readback, not CRC-only, for first drum write trials.
      const after=await this.#captureDrums(expected,(n,t)=>progress("Reading back verified kit",n,t));
      if(!equal(after.raw,plan.raw))throw Error("Final physical byte comparison failed");
      inspectDrums(cryptDrums(after.raw));
      return {state:"verified",key,name:plan.newName,sectors:plan.changes.length,crc:plan.newCRC,backupPath};
    }catch(e){
      // No retry of BEGIN/SELECT or DATA, no legacy fallback. ABORT never repairs
      // erased flash. If SELECT may have run, lock out all other commands.
      if(beginAttempted&&!finishAck){try{await send(drum.ABORT);}catch{}}
      if(eraseAttempted)this.#drumRecoveryRequired=true;
      const warning=eraseAttempted?"DRUM RECOVERY REQUIRED — keep FM-1 powered and USB connected. Do not reboot, flash, retry or play. ":
        beginAttempted?"Stopped before any SELECT was sent; no drum erase requested, mount state may have changed. ":"Stopped before BEGIN; no drum write requested. ";
      throw Error(warning+e.message+(backupPath?" Recovery files: "+backupPath:""));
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
    if(this.#drumRecoveryRequired||this.#restoreInProgress||this.active)throw Error("MIDI is busy or drum recovery required");
    const expected=this.identity;
    if(!packedWriteIdentity(expected)||!Number.isInteger(bank)||bank<0||bank>3||
       !(raw instanceof Uint8Array)||raw.length!==COUNTS[bank]*128||
       typeof saveBackup!=="function"||typeof confirm!=="function")throw Error("FM824–830 or FM832–838 or FM840–846 / FM849–858 and a validated bank source required");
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
