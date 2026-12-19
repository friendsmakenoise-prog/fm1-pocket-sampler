// Five-minute LOCAL source-audio preview, NOT five-minute FM-1 sample storage.
// The device still accepts exactly 76,800 bytes / 5.333 s per A/B/C bank.
// Keep source decoding and waveform bins bounded for desktop browsers.
export const MAX_SOURCE_SECONDS=300;
export const MAX_SOURCE_BYTES=128*1024*1024;
export const MAX_DECODED_FRAMES=30_000_000;
export const PEAK_BLOCK=256;

export function checkSourceFile(file){
  if(!file||!Number.isSafeInteger(file.size)||file.size<=0)
    throw Error("Choose a non-empty local audio file.");
  if(file.size>MAX_SOURCE_BYTES)
    throw Error("Audio source exceeds 128 MiB. Export a smaller MP3, FLAC or WAV before importing.");
}
export function checkDecodedSource(decoded){
  if(!decoded||!Number.isFinite(decoded.duration)||!Number.isFinite(decoded.sampleRate)||
     !Number.isSafeInteger(decoded.length)||!Number.isInteger(decoded.numberOfChannels)||
     decoded.sampleRate<=0||decoded.length<=0||decoded.numberOfChannels<1||decoded.numberOfChannels>2)
    throw Error("Import a valid mono or stereo audio file.");
  if(decoded.duration>MAX_SOURCE_SECONDS||decoded.length>MAX_DECODED_FRAMES)
    throw Error("Source audio preview supports up to 5 minutes (300 s) and 30 million decoded frames; trim or downsample longer files first.");
  if(decoded.length/decoded.sampleRate>MAX_SOURCE_SECONDS+1/decoded.sampleRate)
    throw Error("Decoded audio exceeds five minutes.");
}
export function makePeaks(mono,block=PEAK_BLOCK){
  if(!(mono instanceof Float32Array)||!mono.length||!Number.isInteger(block)||block<1||block>4096)
    throw Error("Invalid waveform source.");
  const count=Math.ceil(mono.length/block),low=new Float32Array(count),high=new Float32Array(count);
  for(let k=0;k<count;k++){
    let lo=Infinity,hi=-Infinity;
    for(let i=k*block,e=Math.min(mono.length,(k+1)*block);i<e;i++){
      const v=mono[i];
      if(!Number.isFinite(v))throw Error("Audio contains invalid sample values.");
      if(v<lo)lo=v;if(v>hi)hi=v;
    }
    low[k]=lo;high[k]=hi;
  }
  return {low,high,block,length:mono.length};
}
// Exact min/max of the requested source-frame range; cache whole blocks,
// inspect only at most two partial edge blocks per canvas column.
export function waveExtrema(mono,peaks,start,end){
  if(!(mono instanceof Float32Array)||!peaks||peaks.length!==mono.length||
     !Number.isInteger(start)||!Number.isInteger(end)||start<0||end>mono.length||end<=start)
    throw Error("Invalid waveform range.");
  let lo=Infinity,hi=-Infinity,i=start;
  while(i<end){
    if(i%peaks.block===0&&end-i>=peaks.block){
      const bin=i/peaks.block;
      lo=Math.min(lo,peaks.low[bin]);hi=Math.max(hi,peaks.high[bin]);
      i+=peaks.block;
    }else{
      const v=mono[i++];
      lo=Math.min(lo,v);hi=Math.max(hi,v);
    }
  }
  return [lo,hi];
}
