import test from "node:test";
import assert from "node:assert/strict";
import {stretchMono,prepareSample,tempoRatio,RATE,CAP} from "../sample-edit.mjs";
import {parseSong,crc32,requireSongFirmware} from "../archive.mjs";
function sine(n){return Float32Array.from({length:n},(_,i)=>0.7*Math.sin(2*Math.PI*440*i/RATE));}
function hz(a){let n=0;for(let i=1200;i<a.length-1200;i++)if(a[i-1]<=0&&a[i]>0)n++;return n*RATE/(a.length-2400);}
test("stretch preserves approximate tone pitch and exact requested duration",()=>{
 for(const ratio of [.5,.75,1,1.25,2]){
  const x=sine(14400),y=stretchMono(x,ratio);
  assert.equal(y.length,Math.round(x.length*ratio));
  assert.ok(Math.abs(hz(y)-440)<15,"frequency "+hz(y)+" factor "+ratio);
  assert.ok(y.every(Number.isFinite));
 }
});
test("encoded stretch, padding, no-op, limits and BPM",()=>{
 const x=sine(14400),a=prepareSample(x,RATE,0,x.length),b=prepareSample(x,RATE,0,x.length,{stretch:1});
 assert.deepEqual(a,b);const c=prepareSample(x,RATE,0,x.length,{stretch:1.5});
 assert.equal(c.used,21600);assert.equal(c.bytes.length,CAP);assert.ok(c.bytes.subarray(c.used).every(x=>x===255));
 assert.equal(tempoRatio(120,80),1.5);
 assert.throws(()=>tempoRatio(240,40),/ratio/);
 assert.throws(()=>prepareSample(sine(50000),RATE,0,50000,{stretch:2}),/fit/);
 assert.throws(()=>stretchMono(sine(100),1.2),/80 ms/);
 const z=stretchMono(new Float32Array(14400),1.5);assert.ok(z.every(v=>v===0));
});
function record(n){
 const sections=Array.from({length:7},(_,i)=>new Uint8Array(i===2?n:i===4?36:1));
 if(n>=1050)sections[2].set([83,77,48,49],1010);
 if(n===1438){sections[2].set([83,71,48,49],1050);sections[2][1054]=60;}
 let pos=56;const a=new Uint8Array(56+sections.reduce((a,b)=>a+4+b.length,0)),v=new DataView(a.buffer);
 a.set([66,66,80,49]);v.setUint16(4,1,true);v.setUint16(6,56,true);v.setUint32(8,a.length,true);v.setUint16(52,7,true);
 sections.forEach((b,i)=>{v.setUint16(pos,i+1,true);v.setUint16(pos+2,b.length,true);pos+=4;a.set(b,pos);pos+=b.length;});
 v.setUint32(16,crc32(a),true);return a;
}
test("gate archive exact identity and malformed durations",()=>{
 const g=parseSong(record(1438));assert.equal(g.samplerGates,true);
 assert.throws(()=>requireSongFirmware(g,"FM-1_830"),/FM831/);
 assert.throws(()=>requireSongFirmware(g,"FM-1_832"),/FM831/);
 assert.throws(()=>requireSongFirmware(g,"FM-1_833"),/FM831/);
 assert.throws(()=>requireSongFirmware(g,"FM-1_834"),/FM831/);
 assert.throws(()=>requireSongFirmware(g,"FM-1_835"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_835"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_836"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_836"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_837"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_837"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_838"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_838"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_840"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_840"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_841"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_841"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_842"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_842"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_843"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_843"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_844"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_844"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_845"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_845"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_846"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_846"));
 assert.throws(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_847"),/FM830/);
 assert.throws(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_848"),/FM830/);
 assert.throws(()=>requireSongFirmware(g,"FM-1_849"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_849"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_850"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_850"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_851"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_851"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_852"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_852"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_853"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_853"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_854"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_854"));
 assert.throws(()=>requireSongFirmware(g,"FM-1_855"),/FM831/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_855"));
 assert.throws(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_856"),/FM830/);
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_834"));
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_833"));
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_832"));
 assert.doesNotThrow(()=>requireSongFirmware(g,"FM-1_831"));
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1050)),"FM-1_830"));
 assert.doesNotThrow(()=>requireSongFirmware(parseSong(record(1010)),"FM-1_829"));
 const a=record(1438);a[56+5+5+4+1055]=255;a.fill(0,16,20);new DataView(a.buffer).setUint32(16,crc32(a),true);
 assert.throws(()=>parseSong(a),/Invalid saved gate duration/);
});
