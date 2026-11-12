"""B-BOY 1.3.1: portable SOUND CONTENT, independent of firmware flash.

Offline-only export from verified owner FM816 backups. The resulting
profile stores all 16 physical drum pads as G.711 u-law sources PLUS
independently decoded standard PCM16 WAVs, three A/B/C raw sample
payloads, and the BK11+BBS1 DX7/Bass patch bank. Only source **content**,
names, playback rates and provenance are saved. NO encrypted NOR sectors,
JLFS offsets, hardware firmware image or assumed app CRC.

The portable bundle is not automatically deployable: a target firmware
must publish a separately audited compatibility/capability contract,
and execution still requires a supported physical transfer adapter.
This module does no MIDI, firmware, nor write or arbitrary FWSC patch.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile
import wave

import bboy_beta124_drum_bank as drums
import bboy_beta129_profiles as old_profiles

FORMAT="BBOY-PORTABLE-SOUNDS-V1"
MANIFEST="portable_sounds.json"
ALLOWED_SLOTS="ABC"
MAX_MANIFEST=32_768
MAX_SAMPLE=384_000
MAX_BANK=128_000
MAX_WAV=384_000
MAX_NAME=16
MAX_PORTABLE_FILES=40

class Stop(ValueError):pass

def need(ok,message):
    if not ok:raise Stop("STOP portable B-BOY sounds: "+message)

def sha(raw):return hashlib.sha256(raw).hexdigest()

def ulaw_to_pcm16(source:bytes)->bytes:
    """Direct G.711 u-law expansion (no dependency on removed audioop).

    The original u-law bytes are kept separately for byte-exact
    restoration to matching firmware. PCM16 WAV is a future transport/
    transcoding source, not a promise of lossless source WAV recovery.
    """
    need(isinstance(source,bytes) and len(source)>0,"no G.711 u-law audio")
    decoded=bytearray()
    for byte in source:
        u=(~byte)&255
        amount=(((u&15)<<3)+0x84)<<((u>>4)&7)
        amount-=0x84
        if u&0x80:amount=-amount
        need(-32768<=amount<=32767,"G.711 decode overflow")
        decoded.extend(struct.pack("<h",amount))
    return bytes(decoded)

def wav_from_ulaw(source:bytes,rate:int)->bytes:
    need(type(rate) is int and 8000<=rate<=48000,
         "unsupported source pad playback sample rate")
    with io.BytesIO() as memory:
        with wave.open(memory,"wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(rate)
            out.writeframes(ulaw_to_pcm16(source))
        return memory.getvalue()

def _spec(raw):
    return {"bytes":len(raw),"sha256":sha(raw)}

def _write_new(path,raw):
    need(path.parent.is_dir() and not path.exists() and not path.is_symlink(),
         "portable output file already exists or parent missing: "+str(path))
    with path.open("xb") as output:
        output.write(raw)
        output.flush();os.fsync(output.fileno())
    need(path.read_bytes()==raw,
         "portable output file did not pass local readback: "+str(path))
    return _spec(raw)

def _files_for_snapshot(snapshot):
    path=Path(snapshot).expanduser()
    report=old_profiles.verify_snapshot(path)
    need(report["source"]=="physical_USB_read_only" and
         report["all_present_banks_double_read"] is True,
         "only verified physical capture snapshots may be exported")
    need(report.get("full_four_bank_archive_ready") is True,
         "this portable profile requires complete A/B/C and DX7+Bass")
    kit=drums.Kit.load(path/"drums.bbdk")
    need(len(kit.samples)==16 and len(kit.names)==16,
         "not a complete verified drum kit")
    return path,report,kit

def export(snapshot,destination):
    """Never modifies the original snapshot; creates a NEW portable folder."""
    source,report,kit=_files_for_snapshot(snapshot)
    target=Path(destination).expanduser()
    need(not target.exists() and not target.is_symlink() and
         target.parent.is_dir() and not target.parent.is_symlink(),
         "choose a NEW empty portable-profile destination folder")
    stage=Path(tempfile.mkdtemp(prefix=".bboy-portable-",dir=target.parent))
    try:
        (stage/"drums").mkdir()
        files={}
        pads=[]
        for slot in ALLOWED_SLOTS:
            name="samples_"+slot+".ulaw"
            raw=(source/(slot+".ulaw")).read_bytes()
            need(len(raw)==76800,"old A/B/C sample size mismatch")
            files[name]=_write_new(stage/name,raw)
        bank=(source/"dx7_bass_bank.bin").read_bytes()
        need(len(bank)==8192,"old combined DX7+Bass bank size mismatch")
        files["dx7_bass_bank.bin"]=_write_new(stage/"dx7_bass_bank.bin",bank)
        for key in range(1,17):
            voice=drums.KEY_TO_VOICE[key-1]
            encoded=kit.samples[voice]
            rate=drums.RATES[voice]
            need(0<len(encoded)<=drums.CAPACITY[voice],
                 "invalid selected source pad bytes: "+str(key))
            raw_name="drums/pad_%02d.ulaw"%key
            wav_name="drums/pad_%02d.wav"%key
            files[raw_name]=_write_new(stage/raw_name,encoded)
            wav=wav_from_ulaw(encoded,rate)
            files[wav_name]=_write_new(stage/wav_name,wav)
            pads.append({
                "physical_key":key,
                "name":kit.names[voice],
                "source_codec":"g711-ulaw",
                "rate_hz":rate,
                "sample_count":len(encoded),
                "duration_ms":round(1000*len(encoded)/rate,3),
                "audio_ulaw":raw_name,
                "audio_wav_pcm16":wav_name,
                "original_firmware_voice":voice,
            })
        manifest={
            "format":FORMAT,"content_schema_version":1,
            "profile":report["profile"],
            "source_firmware_identity":report["firmware_identity"],
            "source_snapshot_utc":report["timestamp_utc"],
            "flash_addresses_in_profile":False,
            "device_modified":False,
            "samples":{
                slot:{"format":"FM816-RAW-SAMPLE-ULAW-76800",
                      "path":"samples_"+slot+".ulaw"}
                for slot in ALLOWED_SLOTS
            },
            "synth_bank":{
                "format":"BK11+BBS1",
                "dx7_voice_count":50,"bass_voice_count":10,
                "path":"dx7_bass_bank.bin"
            },
            "drum_pads":pads,
            "files":files
        }
        raw=json.dumps(manifest,indent=2,sort_keys=True).encode("utf-8")+b"\n"
        need(len(raw)<=MAX_MANIFEST,"portable profile manifest exceeded limit")
        _write_new(stage/MANIFEST,raw)
        verify(stage)
        need(not target.exists() and not target.is_symlink(),
             "portable destination appeared during verification")
        os.rename(stage,target)
        return target
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def _read_member(base,name,record):
    need(type(name) is str and name not in ("",".","..") and
         "\\" not in name and not name.startswith("/") and
         all(x not in (".","..") for x in name.split("/")),
         "unsafe portable file path")
    need(type(record) is dict and type(record.get("bytes")) is int and
         0<record["bytes"]<=MAX_WAV and
         type(record.get("sha256")) is str and len(record["sha256"])==64,
         "invalid portable file metadata")
    path=base/name
    need(path.is_file() and not path.is_symlink() and
         path.stat().st_size==record["bytes"],
         "portable file missing/size mismatch: "+name)
    data=path.read_bytes()
    need(sha(data)==record["sha256"],
         "portable file changed/failed SHA-256: "+name)
    return data

def verify(folder):
    """Independent manifest/content check with no device or source FWSC."""
    root=Path(folder).expanduser()
    need(root.is_dir() and not root.is_symlink(),"portable folder unavailable")
    meta=root/MANIFEST
    need(meta.is_file() and not meta.is_symlink() and
         0<meta.stat().st_size<=MAX_MANIFEST,
         "portable manifest missing/too large")
    obj=json.loads(meta.read_text(encoding="utf-8"))
    need(type(obj) is dict and obj.get("format")==FORMAT and
         obj.get("content_schema_version")==1 and
         obj.get("flash_addresses_in_profile") is False and
         obj.get("device_modified") is False,
         "unknown portable sound profile version")
    report=obj.get("files")
    need(type(report) is dict and len(report)==36,
         "portable sound files must contain A/B/C, one bank and 16 drum WAV/uLaw pairs")
    expected={"samples_"+x+".ulaw" for x in ALLOWED_SLOTS}
    expected.add("dx7_bass_bank.bin")
    for key in range(1,17):
        expected.add("drums/pad_%02d.ulaw"%key)
        expected.add("drums/pad_%02d.wav"%key)
    need(set(report)==expected,"unexpected or missing portable members")
    # Fail closed on unreported files, links or nested folders.
    members=[]
    for item in root.iterdir():
        if item.name=="drums":
            need(item.is_dir() and not item.is_symlink(),
                 "portable drums folder replaced by symlink")
            members.extend("drums/"+x.name for x in item.iterdir())
        elif item.name!=MANIFEST:
            members.append(item.name)
    need(set(members)==expected,"portable folder has unreported member(s)")
    blobs={name:_read_member(root,name,report[name]) for name in expected}
    need(all(len(blobs["samples_"+slot+".ulaw"])==76800
             for slot in ALLOWED_SLOTS) and
         len(blobs["dx7_bass_bank.bin"])==8192,
         "source A/B/C or DX7+Bass bank length invalid")
    pads=obj.get("drum_pads")
    need(type(pads) is list and len(pads)==16,"portable pad count is not 16")
    for key,pad in enumerate(pads,1):
        need(type(pad) is dict and
             pad.get("physical_key")==key and
             pad.get("source_codec")=="g711-ulaw" and
             type(pad.get("rate_hz")) is int and
             8000<=pad["rate_hz"]<=48000 and
             type(pad.get("name")) is str and
             0<len(pad["name"])<=MAX_NAME and
             all(32<=ord(x)<127 for x in pad["name"]) and
             type(pad.get("sample_count")) is int and
             pad["sample_count"]==len(blobs["drums/pad_%02d.ulaw"%key]) and
             pad.get("audio_ulaw")=="drums/pad_%02d.ulaw"%key and
             pad.get("audio_wav_pcm16")=="drums/pad_%02d.wav"%key,
             "malformed portable pad metadata: "+str(key))
        wav=blobs["drums/pad_%02d.wav"%key]
        with wave.open(io.BytesIO(wav),"rb") as reader:
            need(reader.getnchannels()==1 and reader.getsampwidth()==2 and
                 reader.getframerate()==pad["rate_hz"] and
                 reader.getnframes()==pad["sample_count"] and
                 reader.readframes(pad["sample_count"])==
                 ulaw_to_pcm16(blobs["drums/pad_%02d.ulaw"%key]),
                 "portable PCM16 WAV differs from saved uLaw audio")
    need(obj.get("samples")=={
            slot:{"format":"FM816-RAW-SAMPLE-ULAW-76800",
                  "path":"samples_"+slot+".ulaw"}
            for slot in ALLOWED_SLOTS},
         "unsupported source sample descriptors")
    need(obj.get("synth_bank")=={
            "format":"BK11+BBS1","dx7_voice_count":50,
            "bass_voice_count":10,"path":"dx7_bass_bank.bin"},
         "unsupported original synth bank descriptor")
    return obj

@dataclass(frozen=True)
class TargetCapabilities:
    """Audited future firmware contract, not a trusted user preference."""
    firmware_identity:str
    firmware_sha256:str
    drum_codec:str
    physical_key_to_voice:tuple[int,...]
    rates_hz:tuple[int,...]
    capacities_bytes:tuple[int,...]
    abcs_bytes:int
    synth_format:str
    transport_abi:str

def plan_portable_target(folder,target:TargetCapabilities):
    """OFFLINE content check; never authorizes an actual physical write.

    The installer still needs a separate AUDITED firmware adapter,
    actual connected-device capabilities and intact app/NOR checks.
    No unapproved address or CRC changes are permitted.
    """
    doc=verify(folder)
    need(isinstance(target,TargetCapabilities),"target firmware contract missing")
    need(type(target.firmware_identity) is str and
         type(target.firmware_sha256) is str and
         len(target.firmware_sha256)==64 and
         all(x in "0123456789abcdef" for x in target.firmware_sha256),
         "target firmware lacks pinned build identity")
    mapping=target.physical_key_to_voice
    need(len(mapping)==16 and set(mapping)==set(range(16)) and
         len(target.rates_hz)==16 and len(target.capacities_bytes)==16,
         "target firmware has no independently defined 16-pad layout")
    need(type(target.abcs_bytes) is int and
         target.abcs_bytes>0 and type(target.synth_format) is str,
         "target A/B/C or synth capability unknown")
    reencode=[]
    too_large=[]
    for pad in doc["drum_pads"]:
        key=pad["physical_key"]
        voice=mapping[key-1]
        if target.rates_hz[voice]!=pad["rate_hz"]:
            reencode.append(key)
        # Use duration to assess capacity when resampling. Never
        # silently truncate a sample longer than the new pad.
        needed=(pad["sample_count"]*target.rates_hz[voice]+pad["rate_hz"]-1)//pad["rate_hz"]
        if needed>target.capacities_bytes[voice]:
            too_large.append(key)
    sample_ready=target.abcs_bytes==76800
    synth_ready=target.synth_format=="BK11+BBS1"
    return {
        "source_firmware_identity":doc["source_firmware_identity"],
        "target_firmware_identity":target.firmware_identity,
        "target_build_sha256":target.firmware_sha256,
        "all_16_pads_mapped":True,
        "drum_exact_source_rates":not reencode,
        "pads_needing_conversion":reencode,
        "pads_exceeding_target_capacity":too_large,
        "abc_directly_compatible":sample_ready,
        "dx7_bass_directly_compatible":synth_ready,
        "physical_transfer_authorized":False,
        "action":"NEEDS_CONVERSION_OR_REVIEW"
            if (reencode or too_large or not sample_ready or not synth_ready)
            else "READY_FOR_VERIFIED_FIRMWARE_ADAPTER",
        "note":"No physical write allowed without audited matching adapter, live "
               "capability verification, old-bank backup, and readback",
    }
