"""Beta 1.2.4: immutable 16-pad drum kit archive and sector-aligned BBD1 image.

OFFLINE ONLY. No MIDI/USB, no firmware reflash, no NOR erase/write, and no
physical base address. The BBD1 image is a host inspection fixture, NOT an
installer/OTA image. Importing WAVs changes only one INTERNAL voice slot:
physical keys are mapped through the original non-identity 16-key table.
"""
from __future__ import annotations
import hashlib
import io
import json
import unicodedata
import math
from pathlib import Path
import re
import struct
import wave
import zipfile
import zlib

SAMPLE_NAMES = (
    "RIM","SHAKER","CONGA","OHH","CHH","CLAP","SNARE","KICK",
    "K SUB","S THICK","CHH LOFI","BONGO","CRASH","RIDE","TRI","THUMBS")
SOURCE_SYMBOLS = (
    "BB_DRUM_RIM","BB_DRUM_SHAKER","BB_DRUM_CONGA","BB_DRUM_OHH",
    "BB_DRUM_CHH","BB_DRUM_CLAP","BB_DRUM_SNARE","BB_DRUM_KICK",
    "BB_DRUM_KICK_SUB","BB_DRUM_SNARE_THICK","BB_DRUM_CHH_LOFI",
    "BB_DRUM_BONGO","BB_DRUM_CRASH","BB_DRUM_RIDE","BB_DRUM_TRIANGLE",
    "BB_DRUM_THUMBS")
RATES = (24000,24000,16000,24000,24000,16000,16000,16000,
         16000,16000,24000,16000,12000,24000,24000,16000)
ORIGINAL_LENGTHS = (6563,9617,5740,16080,1611,9622,5274,5122,
                    16832,7946,7658,10393,49879,21286,7619,7256)
# Source's physical KEY 1-16 maps to internal voice 0-15:
KEY_TO_VOICE = (7,6,4,3,2,5,1,0,8,9,10,11,12,13,14,15)
SECTOR=4096
HEADER_SECTORS=2
MAGIC=b'BBD1'
HEADER_BYTES=HEADER_SECTORS*SECTOR
CAPACITY=tuple(((n+SECTOR-1)//SECTOR)*SECTOR for n in ORIGINAL_LENGTHS)
TOTAL_BYTES=HEADER_BYTES+sum(CAPACITY)
assert len(SAMPLE_NAMES)==len(SOURCE_SYMBOLS)==len(RATES)==len(ORIGINAL_LENGTHS)==len(KEY_TO_VOICE)==16
assert sorted(KEY_TO_VOICE)==list(range(16))
assert sum(ORIGINAL_LENGTHS)==188498 and sum(CAPACITY)==221184
assert TOTAL_BYTES==229376
ARCHIVE_FORMAT="BBOY-BETA124-DRUM-KIT-V1"
HEADER_RECORD="<IIIIII16s"
MAX_FILE_BYTES=800_000

class DrumError(ValueError):pass

def pad_display_label(text,max_chars=16):
    """User-facing SOUND label, never a pad identity or drum category.

    Physical pads 01..16 retain their original MIDI/sequencer routing.
    Names are FREE TEXT: duplicate "SNARE", "HAT" etc. are allowed.
    Current FM816 BBD1 metadata accepts only printable ASCII (16 chars);
    Mac filenames may contain Unicode, so fold them safely to ASCII.
    The complete source filename itself is not preserved by FM816 NOR.
    """
    need(type(max_chars) is int and 1<=max_chars<=16,
         "invalid device sound-label size")
    normalized=unicodedata.normalize("NFKD",str(text))
    printable=normalized.encode("ascii","ignore").decode("ascii")
    printable=" ".join("".join(ch for ch in printable
                      if " "<=ch<="~").split())
    return (printable[:max_chars].rstrip() or "SAMPLE")[:max_chars]

def filename_pad_label(wav_path):
    """Default edit label from chosen WAV, not from old fixed drum type."""
    return pad_display_label(Path(wav_path).stem)

def pad_menu_labels(kit=None):
    """Always show fixed pad IDs; no implied KICK/SNARE/HI-HAT-only slots.

    A real loaded kit may supply its current mutable labels. Until then,
    use generic names: NEVER present the original ROM categories as pad
    restrictions.
    """
    labels=None if kit is None else kit.names
    need(labels is None or len(labels)==16,
         "pad menu needs exactly 16 current sound labels")
    return tuple(
        f"{key:02d}  {labels[KEY_TO_VOICE[key-1]] if labels is not None else f'PAD {key:02d}'}"
        for key in range(1,17))

def need(ok,why):
    if not ok:raise DrumError(why)
def sha(blob):return hashlib.sha256(blob).hexdigest()
def crc(blob):return zlib.crc32(blob)&0xffffffff

def canonical_samples(source):
    """Extract the actual u-law drum ROM from the pinned FM793 C reference.

    FM812 is derived from this code and has not removed the drum arrays.
    Verify names, lengths, rates and physical-key mapping instead of
    assuming the 16 visual pads correspond to C array indices.
    """
    p=Path(source).expanduser()
    need(p.is_file() and not p.is_symlink(),"missing/symlinked C reference")
    text=p.read_text(encoding="utf-8")
    def numbers(name):
        m=re.search(r"\bstatic const (?:uint8_t|uint32_t) "+re.escape(name)+
                    r"\[[^\]]+\]\s*=\s*\{([^}]*)\};",text)
        need(m is not None and len(re.findall(r"\bstatic const (?:uint8_t|uint32_t) "+re.escape(name)+r"\[",text))==1,
             "unique source array absent: "+name)
        return tuple(int(x) for x in re.findall(r"\b(\d+)u?\b",m.group(1)))
    need(numbers("BB53_DRUM_RATE")==RATES,"ROM drum playback rates changed")
    need(numbers("BB_SAMPLE_LENGTH")==ORIGINAL_LENGTHS,"ROM drum lengths changed")
    mapped=re.search(r"static const uint8_t \*const BB_SAMPLE_DATA\[[^\]]+\]\s*=\s*\{([^}]+)\};",text)
    need(mapped is not None,"physical ROM voice pointer table missing")
    need(tuple(re.findall(r"BB_DRUM_[A-Z_]+",mapped.group(1)))==SOURCE_SYMBOLS,
         "ROM internal slot routing changed")
    result=[]
    for i,(symbol,length) in enumerate(zip(SOURCE_SYMBOLS,ORIGINAL_LENGTHS)):
        m=re.search(r"\bstatic const uint8_t "+re.escape(symbol)+
                    r"\[(\d+)\]\s*=\s*\{([^}]*)\};",text)
        need(m is not None,"missing ROM drum array "+symbol)
        values=tuple(int(x) for x in re.findall(r"\b\d+\b",m.group(2)))
        need(int(m.group(1))==length and len(values)==length and
             all(0<=v<=255 for v in values),"ROM drum size/content drift "+symbol)
        result.append(bytes(values))
    return Kit(tuple(result),SAMPLE_NAMES,sha(p.read_bytes()))

class Kit:
    def __init__(self, samples, names=SAMPLE_NAMES, source_sha=None):
        self.samples=tuple(bytes(b) for b in samples)
        self.names=tuple(str(n) for n in names)
        self.source_sha=source_sha
        need(len(self.samples)==len(self.names)==16,"exactly 16 drum sounds required")
        for i,raw in enumerate(self.samples):
            need(0<len(raw)<=CAPACITY[i],"drum voice exceeds its fixed sector capacity: "+str(i))
            need(0<len(self.names[i])<=16 and
                 all(32<=ord(c)<127 for c in self.names[i]),
                 "drum label must be printable ASCII, maximum 16 chars")
    def manifest(self):
        return {"format":ARCHIVE_FORMAT,"firmware_target":"FM-1_812",
                "transfer_enabled":False,"physical_nor_allocation":None,
                "source_c_sha256":self.source_sha,
                "physical_key_to_internal_voice":list(KEY_TO_VOICE),
                "layout":{"sector_bytes":SECTOR,"metadata_sectors":HEADER_SECTORS,
                          "pad_sectors":sum(CAPACITY)//SECTOR,
                          "total_bytes":TOTAL_BYTES,"fixed_pad_capacity":list(CAPACITY)},
                "pads":[{"voice":i,"physical_key":KEY_TO_VOICE.index(i)+1,
                         "name":self.names[i],"rate_hz":RATES[i],
                         "length":len(raw),"capacity":CAPACITY[i],
                         "sha256":sha(raw),"crc32":f"{crc(raw):08x}"}
                        for i,raw in enumerate(self.samples)]}
    def replace_voice(self,voice,encoded,name=None):
        need(type(voice) is int and 0<=voice<16,"voice 0..15 required")
        new=list(self.samples);new[voice]=bytes(encoded)
        labels=list(self.names)
        if name is not None:labels[voice]=pad_display_label(name)
        out=Kit(new,labels,self.source_sha)
        need(all(out.samples[i]==self.samples[i] and out.names[i]==self.names[i]
                 for i in range(16) if i!=voice),
             "unselected drum changed")
        return out
    def replace_key(self,key,encoded,name=None):
        need(type(key) is int and 1<=key<=16,"physical key must be 1..16")
        return self.replace_voice(KEY_TO_VOICE[key-1],encoded,name)
    def replace_wav(self,key,wav_path,start=0.0,duration=None,name=None,fade_ms=5):
        need(type(key) is int and 1<=key<=16,"physical drum key 1..16 required")
        voice=KEY_TO_VOICE[key-1]
        audio=wav_to_ulaw(wav_path,RATES[voice],CAPACITY[voice],
                          start=start,duration=duration,fade_ms=fade_ms)
        return self.replace_voice(voice,audio,
                                  filename_pad_label(wav_path) if name is None or
                                  not str(name).strip() else pad_display_label(name))
    def save(self,path):
        path=Path(path).expanduser()
        need(path.suffix.lower()==".bbdk" and path.parent.is_dir() and
             not path.exists() and not path.is_symlink(),
             "choose a NEW .bbdk filename in existing folder")
        payload=json.dumps(self.manifest(),indent=2)+"\n"
        # ZIP member names are fixed, and are NEVER extracted to a destination.
        with path.open("xb") as f:
            with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_DEFLATED) as z:
                z.writestr("manifest.json",payload)
                for i,raw in enumerate(self.samples):
                    z.writestr(f"pads/{i:02}.ulaw",raw)
        need(Kit.load(path).samples==self.samples,
             "post-save kit verification failed")
        return path
    @staticmethod
    def load(path):
        path=Path(path).expanduser()
        need(path.is_file() and not path.is_symlink() and
             path.stat().st_size<=MAX_FILE_BYTES,"missing/symlinked/oversize drum kit")
        with zipfile.ZipFile(path) as z:
            expected={"manifest.json"}|{f"pads/{i:02}.ulaw" for i in range(16)}
            need(set(z.namelist())==expected and len(z.namelist())==17,
                 "unexpected or duplicate archive members")
            need(z.getinfo("manifest.json").file_size<=100_000,
                 "oversize kit manifest")
            manifest=json.loads(z.read("manifest.json"))
            need(manifest.get("format")==ARCHIVE_FORMAT and
                 manifest.get("transfer_enabled") is False and
                 manifest.get("physical_nor_allocation") is None and
                 manifest.get("physical_key_to_internal_voice")==list(KEY_TO_VOICE),
                 "drum archive compatibility or hardware safety contract changed")
            pads=manifest.get("pads",[])
            need(len(pads)==16,"wrong metadata voice count")
            data=[];names=[]
            for i in range(16):
                row=pads[i]
                need(z.getinfo(f"pads/{i:02}.ulaw").file_size<=CAPACITY[i],
                     "oversize pad member")
                raw=z.read(f"pads/{i:02}.ulaw")
                need(row.get("voice")==i and
                     row.get("physical_key")==KEY_TO_VOICE.index(i)+1 and
                     row.get("rate_hz")==RATES[i] and
                     row.get("length")==len(raw) and
                     row.get("capacity")==CAPACITY[i] and
                     row.get("sha256")==sha(raw) and
                     row.get("crc32")==f"{crc(raw):08x}",
                     "corrupt drum slot "+str(i))
                data.append(raw);names.append(row.get("name"))
            result=Kit(data,names,manifest.get("source_c_sha256"))
            layout=manifest.get("layout",{})
            need(layout.get("total_bytes")==TOTAL_BYTES and
                 layout.get("fixed_pad_capacity")==list(CAPACITY) and
                 layout.get("sector_bytes")==SECTOR and
                 layout.get("metadata_sectors")==HEADER_SECTORS,
                 "unexpected bank geometry")
            return result

def wav_to_ulaw(path,rate,capacity,start=0.0,duration=None,fade_ms=5):
    """Bounded stdlib PCM WAV conversion, mono mix, linear resample, µ-law.

    The original FM812 drum engine already uses 12/16/24k mixed sample
    rates. No 14.4k phrase conversion or sequencer/pad remapping occurs.
    """
    p=Path(path).expanduser()
    need(p.is_file() and not p.is_symlink(),"missing or symlinked source WAV")
    need(p.suffix.lower()==".wav" and p.stat().st_size<=60_000_000,
         "select a bounded PCM WAV file")
    need(rate in (12000,16000,24000),"unrecognised FM812 drum sample rate")
    need(fade_ms in (0,2,5,10,20),"choose a supported fade")
    need(math.isfinite(start) and start>=0,"invalid sample start")
    with wave.open(str(p),"rb") as wav:
        sr=wav.getframerate();width=wav.getsampwidth();channels=wav.getnchannels()
        frames=wav.getnframes()
        need(wav.getcomptype()=="NONE" and 1<=channels<=2 and width in (1,2,3,4)
             and 8000<=sr<=192000 and 0<frames<=sr*60,
             "PCM WAV must be mono/stereo, <=60 seconds, 8/16/24/32 bit")
        total=frames/sr
        need(start<total,"sample start is past WAV end")
        if duration is None:duration=total-start
        need(math.isfinite(duration) and 0<duration<=total-start+1e-8,
             "invalid sample duration")
        count=round(duration*rate)
        need(0<count<=capacity,
             f"sample requires {count:,} bytes, exceeds this pad's {capacity:,}-byte fixed capacity")
        frame0=round(start*sr);end=min(frames,frame0+math.ceil(duration*sr)+2)
        wav.setpos(frame0)
        pcm=wav.readframes(end-frame0)
    need(len(pcm)==(end-frame0)*channels*width,"WAV truncated")
    def pcm16(off):
        chunk=pcm[off:off+width]
        if width==1:return (chunk[0]-128)*256
        n=int.from_bytes(chunk,'little',signed=True)
        return n>>(8*(width-2)) if width>2 else n
    mono=[]
    for i in range(0,len(pcm),channels*width):
        mono.append(round(sum(pcm16(i+k*width) for k in range(channels))/channels))
    from bboy_swap_staging import ulaw_sample
    fade=round(fade_ms*rate/1000)
    encoded=bytearray()
    for j in range(count):
        pos=j*sr/rate
        a=int(pos);frac=pos-a
        v=round(mono[a]*(1-frac)+mono[min(a+1,len(mono)-1)]*frac)
        if fade:
            v=round(v*min(1.,j/fade,(count-1-j)/fade))
        encoded.append(ulaw_sample(v))
    need(len(encoded)==count,"WAV encode mismatch")
    return bytes(encoded)

def image_from_kit(kit):
    """Host-only image with two redundant metadata sectors and 54 pad sectors.

    No NOR base address and no USB writer. The two metadata copies are
    IDENTICAL in this offline generation; firmware transaction logic has
    NOT been designed or approved yet. This MUST NOT be flashed.
    """
    need(isinstance(kit,Kit),"Kit required")
    meta=bytearray(b"\xff"*SECTOR)
    struct.pack_into("<6I",meta,0,0x31444242,1,16,HEADER_SECTORS,
                     sum(CAPACITY)//SECTOR,TOTAL_BYTES)
    pos=HEADER_BYTES
    for i,raw in enumerate(kit.samples):
        struct.pack_into(HEADER_RECORD,meta,64+i*40,i,pos,CAPACITY[i],
                         len(raw),RATES[i],crc(raw),
                         kit.names[i].encode("ascii").ljust(16,b"\0")[:16])
        pos+=CAPACITY[i]
    need(pos==TOTAL_BYTES,"sector layout mismatch")
    struct.pack_into("<I",meta,28,crc(meta[:28]+meta[32:]))
    out=bytearray(meta+meta)
    for i,raw in enumerate(kit.samples):
        out.extend(raw)
        out.extend(b"\xff"*(CAPACITY[i]-len(raw)))
    need(len(out)==TOTAL_BYTES,"image length mismatch")
    inspect_image(bytes(out))
    return bytes(out)

def inspect_image(image):
    """Validate offline bank bytes independent of any archive."""
    need(len(image)==TOTAL_BYTES and image[:4]==MAGIC,
         "BBD1 host image size/magic mismatch")
    need(image[:SECTOR]==image[SECTOR:HEADER_BYTES],
         "redundant metadata copies disagree in original host fixture")
    meta=image[:SECTOR]
    need(struct.unpack_from("<6I",meta,0)==(
         0x31444242,1,16,HEADER_SECTORS,sum(CAPACITY)//SECTOR,TOTAL_BYTES),
         "BBD1 metadata geometry changed")
    stored=struct.unpack_from("<I",meta,28)[0]
    need(stored==crc(meta[:28]+meta[32:]),"BBD1 metadata CRC failed")
    pads=[];off=HEADER_BYTES
    for i,capacity in enumerate(CAPACITY):
        index,base,cap,used,rate,checksum,name=struct.unpack_from(
            HEADER_RECORD,meta,64+i*40)
        need(index==i and base==off and cap==capacity and
             0<used<=capacity and rate==RATES[i],
             "BBD1 pad bounds/rate invalid")
        chunk=image[off:off+cap];raw=chunk[:used]
        need(crc(raw)==checksum and all(v==255 for v in chunk[used:]),
             "BBD1 pad CRC/erased padding invalid: "+str(i))
        pads.append({"voice":i,"name":name.rstrip(b"\0").decode("ascii"),
                     "length":used,"crc32":f"{checksum:08x}",
                     "sha256":sha(raw),"rate_hz":rate})
        off+=cap
    need(off==len(image),"BBD1 bank end drift")
    return {"format":"BBD1-HOST-ONLY","total_bytes":TOTAL_BYTES,
            "physical_allocation":None,"transfer_enabled":False,
            "pads":pads,"sha256":sha(image)}
