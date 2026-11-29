// Port of bboy_usb.py and bboy_beta187_checksum_review.py. Read-only allowlist.
export const IDENTITY="FM-1_823";
export const BANK_CRC=0x2e,DRUM_CRC=0x2f;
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
export function nonce(){const n=new Uint16Array(1);crypto.getRandomValues(n);return (n[0]%16383)+1;}
export class ReadOnlyMidi {
  constructor(input,output){this.input=input;this.output=output;this.active=null;this.identity=null;}
  // Listener is installed before send; only one outstanding request.
  request(frame,parse,timeout=4000){
    if(this.active)throw Error("A MIDI request is already active");
    // Enforce allowlist again at transport boundary, even if called directly.
    const b=body(frame);
    const allowed=equal(Array.from(frame),identityRequest())||
      (b?.length===12&&[BANK_CRC,DRUM_CRC].includes(b[4])&&
       equal(Array.from(frame),checksumRequest(b[4],b[5]|b[6]<<7,b[7])));
    if(!allowed)throw Error("Non-read-only MIDI command refused");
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
    if(this.identity!==IDENTITY)throw Error("Checksum inventory requires FM823");
    const rows=[];
    for(const [op,count] of [[BANK_CRC,4],[DRUM_CRC,56]]){
      for(let i=0;i<count;i++){
        const token=nonce();
        const value=await this.request(checksumRequest(op,token,i),frame=>parseChecksum(frame,op,token,i));
        rows.push({op,item:i,...value});progress(rows.length,60);
      }
    }
    if(await this.identify()!==IDENTITY)throw Error("Firmware identity changed");
    return rows;
  }
  cancel(){this.active?.();}
}
