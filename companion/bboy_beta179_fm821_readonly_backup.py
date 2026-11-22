"""B179 FM821 physical sound-profile backup for the EXISTING B-Boy Companion.

READ-ONLY firmware transport: device identity, A/B/C READ_BEGIN/READ/READ_END,
DX7+Bass READ_BEGIN/READ/READ_END, and drum 0x05 CAPS/READ ONLY.
NO BEGIN/SELECT/DATA/VERIFY/COMMIT/SEAL, no NOR or firmware changes.
Never changes the FM816 legacy backup implementation. The separate
project backup (BBP1/BBP2), bootloader and full-flash rescue are NOT included.

This backend is REVIEW-ONLY until owner FM821 physical READ verification and
the existing COMPLETE Companion's backup panel are wired/validated.
"""
from __future__ import annotations

from datetime import datetime,timezone
from pathlib import Path
import hashlib
import json
import os
import re
import secrets
import shutil
import tempfile
import time
import zlib

import bboy_usb as usb
import beta100_sample_swap as abc
import beta110_dx7_swap as dx7
import bboy_onecopy_wire as abc_wire
import bboy_dx7_wire as dx7_wire
import bboy_beta126_drum_wire as drum_wire
import bboy_beta129_profiles as legacy
import bboy_beta124_drum_bank as kit_lib
import bboy_beta127_workflow as drum_kit
import bboy_beta123_bass_bank as bass
import bboy_beta124_abc_batch_restore as four

IDENTITY="FM-1_821"
SCHEMA="BBOY-FM821-PHYSICAL-SOUND-BACKUP-V1"
MARKER=".bboy-fm821-readonly-backups.json"
LIBRARY_SCHEMA="BBOY-FM821-READONLY-LIBRARY-V1"
STAMP=re.compile(r"\d{8}T\d{12}Z")
NAME=re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,39}")
ALLOWED_DRUM_OPERATIONS=frozenset((drum_wire.CAPS,drum_wire.READ))
DRUM_SECTORS=56
CHUNKS_PER_SECTOR=128
CHUNK_BYTES=32
FILES={
    "A.ulaw":76800,"B.ulaw":76800,"C.ulaw":76800,
    "dx7_bass_bank.bin":8192,
    "drums_raw_encrypted.bin":drum_wire.SIZE,
    "drums.bbd1":drum_wire.SIZE,
}
PROJECTS_INCLUDED=False
FULL_BOOT_BACKUP_INCLUDED=False
FULL_COMPANION_UI_WIRED=False

class Stop(RuntimeError):
    pass

def need(ok,why):
    if not ok:raise Stop("STOP B179 FM821 read-only backup: "+why)

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def _progress(callback,label,done,total):
    if callback: callback(label,done,total)

def _drum_read_exchange(rx,tx,mido,op,nonce,*,sector=0,index=0):
    """Strict allowlisted MIDI SysEx: CAPS and READ only, no write requests."""
    need(op in ALLOWED_DRUM_OPERATIONS,"non-READ drum command forbidden")
    need(type(sector) is int and 0<=sector<DRUM_SECTORS and
         type(index) is int and 0<=index<CHUNKS_PER_SECTOR,
         "read outside 56 drum sectors")
    packet=drum_wire.packet(op,nonce,slot=sector,index=index)
    for attempt in range(2):
        if attempt==0:tuple(rx.iter_pending())
        tx.send(mido.Message("sysex",data=packet))
        deadline=time.monotonic()+4.0
        while time.monotonic()<deadline:
            for event in rx.iter_pending():
                if getattr(event,"type",None)!="sysex":
                    continue
                raw=bytes(event.data)
                if not raw.startswith(drum_wire.PFX+bytes((drum_wire.ACK,))):
                    continue
                if len(raw) not in (13,77):
                    raise Stop("malformed 0x05 read reply")
                if raw[5]!=op or raw[6:8]!=bytes((nonce&127,nonce>>7)) or \
                   raw[8]!=sector or raw[9:11]!=bytes((index,0)):
                    continue
                try:
                    status,data=drum_wire.parse_reply(
                        raw,op=op,nonce=nonce,slot=sector,index=index,
                        with_data=(op==drum_wire.READ))
                except drum_wire.DrumWireError as exc:
                    raise Stop("invalid 0x05 read reply: "+str(exc)) from exc
                expected=drum_wire.OK if op==drum_wire.CAPS else drum_wire.ACCEPT
                need(status==expected,
                     f"read refused for drum sector {sector} block {index} (status {status})")
                need((op==drum_wire.CAPS and data==b"") or
                     (op==drum_wire.READ and len(data)==CHUNK_BYTES),
                     "incorrect drum read payload size")
                return data
            time.sleep(0.006)
    raise Stop(f"drum READ timeout at sector {sector} block {index}; no writes attempted")

def _read_drum_sector(rx,tx,mido,nonce,sector):
    need(0<=sector<DRUM_SECTORS,"invalid sector index")
    audio=bytearray()
    for index in range(CHUNKS_PER_SECTOR):
        audio.extend(_drum_read_exchange(rx,tx,mido,drum_wire.READ,nonce,
                                         sector=sector,index=index))
    need(len(audio)==drum_wire.SECTOR,"incomplete 4KiB sector")
    return bytes(audio)

def capture_from_readers(read_sample,read_dx7,read_drum,progress=None):
    """Pure injection boundary to test identical physical double-read behaviour.

    Readers are called twice for EACH BANK/SECTOR. They must not return data
    produced by any write command. The physical adapter above supplies only
    read-only backend functions.
    """
    out={"firmware_identity":IDENTITY,"samples":{},
         "dx7_bass":None,"drum_raw":None,"drums":None,
         "read_only_double_read_confirmed":False}
    for n,slot in enumerate("ABC"):
        _progress(progress,"Read sample "+slot,n,61)
        first=read_sample(slot)
        second=read_sample(slot)
        need(isinstance(first,bytes) and len(first)==abc_wire.BYTES and
             first==second,"physical sample "+slot+" missing, changed, or incomplete")
        out["samples"][slot]=first
    _progress(progress,"Read DX7+Bass",3,61)
    a=read_dx7();b=read_dx7()
    need(isinstance(a,bytes) and len(a)==dx7_wire.SIZE and a==b,
         "physical DX7+Bass absent or double-read mismatch")
    inspected=bass.inspect_bank(a,require_bass=True)
    need(inspected["dx7_voices"]==50 and inspected["bass_voices"]==10,
         "not a complete 50 DX7 and 10 Bass bank")
    out["dx7_bass"]=a
    sector_data=[]
    for sector in range(DRUM_SECTORS):
        _progress(progress,"Read BBD1 16-pad kit",4+sector,61)
        one=read_drum(sector);two=read_drum(sector)
        need(isinstance(one,bytes) and len(one)==drum_wire.SECTOR and
             one==two,"physical drum sector "+str(sector)+" double-read mismatch")
        sector_data.append(one)
    raw=b"".join(sector_data)
    need(len(raw)==drum_wire.SIZE,"incomplete raw 56-sector drum image")
    try:
        decrypted=legacy.decrypt_drum_raw(raw)
        kit=drum_kit.kit_from_bank(decrypted)
    except (legacy.Stop,kit_lib.DrumError,ValueError) as exc:
        raise Stop("decrypted 16-pad drum bank invalid: "+str(exc)) from exc
    need(len(kit.samples)==16,"not a complete installed 16-voice drum kit")
    out["drum_raw"]=raw
    out["drums"]=decrypted
    out["read_only_double_read_confirmed"]=True
    _progress(progress,"Readback verified",61,61)
    return out

def read_connected(input_name,output_name=None,progress=None):
    """Reads FM821 from the complete Companion USB ports. Does NOT save files.

    No M-Flasher or conventional bootloader commands. Does NOT send any
    write-capable 0x05 opcode. The user must choose exact connected ports.
    """
    output_name=output_name or input_name
    need(isinstance(input_name,str) and bool(input_name) and
         isinstance(output_name,str) and bool(output_name),
         "select exact FM821 MIDI input/output")
    ports=usb.list_ports()
    need(input_name in ports.inputs and output_name in ports.outputs,
         "FM821 input and output endpoints not both available")
    first=usb.probe_identity(input_name,output_name,timeout=4.0)
    need(first==IDENTITY,"connected identity "+repr(first)+" is not installed FM821")
    codec,_=abc.modules()
    need(codec.PFX==b"\x7d\x42\x42\x03" and codec.BYTES==76800 and
         abc_wire.BYTES==76800,"sample READ contract changed")
    dxcodec,_=dx7._wire_and_usb()
    need(dxcodec.PFX==b"\x7d\x42\x42\x04" and dxcodec.SIZE==8192,
         "DX7 READ contract changed")
    need(drum_wire.SIZE==229376 and drum_wire.SECTOR==4096 and
         drum_wire.PFX==b"\x7d\x42\x42\x05" and
         ALLOWED_DRUM_OPERATIONS==frozenset((0x20,0x27)),
         "BBD1 READ contract changed")
    mido=usb._mido()
    with mido.open_input(input_name) as rx,mido.open_output(output_name) as tx:
        nonce=secrets.randbelow(16383)+1
        # Existing FM821 USB05 only acknowledges CAPS when the service exists.
        _drum_read_exchange(rx,tx,mido,drum_wire.CAPS,nonce)
        result=capture_from_readers(
            lambda slot:abc._read(rx,tx,mido,codec,slot),
            lambda:dx7._read_bank(rx,tx,mido,dxcodec),
            lambda sector:_read_drum_sector(rx,tx,mido,nonce,sector),
            progress)
    after=usb.probe_identity(input_name,output_name,timeout=4.0)
    need(after==first,"FM821 identity changed during backup")
    return result

def validate(data):
    need(type(data) is dict and data.get("firmware_identity")==IDENTITY and
         data.get("read_only_double_read_confirmed") is True,
         "unverified FM821 read-only capture")
    samples=data.get("samples")
    need(type(samples) is dict and set(samples)==set("ABC"),
         "A/B/C must all be present")
    for slot in "ABC":
        raw=samples[slot]
        need(type(raw) is bytes and len(raw)==abc_wire.BYTES,
             "wrong size physical A/B/C sample "+slot)
    bank=data.get("dx7_bass")
    need(type(bank) is bytes and len(bank)==dx7_wire.SIZE and
         bass.inspect_bank(bank,require_bass=True)["bass_voices"]==10,
         "invalid DX7/Bass bank")
    raw=data.get("drum_raw");plain=data.get("drums")
    need(type(raw) is bytes and len(raw)==drum_wire.SIZE and
         type(plain) is bytes and plain==legacy.decrypt_drum_raw(raw),
         "encrypted/decrypted 56-sector BBD1 mismatch")
    kit=drum_kit.kit_from_bank(plain)
    need(len(kit.samples)==16,"current 16-pad drum kit invalid")
    return kit

def _folder(root):
    root=Path(root).expanduser()
    need(root.is_dir() and not root.is_symlink(),
         "choose an existing non-symlinked backup folder")
    marker=root/MARKER
    entries=[p for p in root.iterdir() if p.name not in (".DS_Store",".localized")]
    if not entries:
        return root,False
    need(marker.is_file() and not marker.is_symlink() and
         marker.stat().st_size<4096,
         "backup folder is not empty or a dedicated FM821 backup library")
    info=json.loads(marker.read_text(encoding="utf-8"))
    need(info.get("schema")==LIBRARY_SCHEMA and
         info.get("device_identity")==IDENTITY,
         "backup folder is not an FM821 backup library")
    need((root/"profiles").is_dir() and not (root/"profiles").is_symlink(),
         "existing profile directory unsafe")
    return root,True

def _new_file(path,raw):
    need(not path.exists() and not path.is_symlink(),
         "backup already exists: "+path.name)
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    need(path.read_bytes()==raw,
         "backup local readback failed: "+path.name)
    return {"bytes":len(raw),"sha256":sha(raw),
            "crc32":f"{zlib.crc32(raw)&0xffffffff:08x}"}

def save_snapshot(root,name,data,now=None):
    """Create NEW FM821 profile, never overwrite, never mix with FM816 library."""
    kit=validate(data)
    root,initialized=_folder(root)
    need(type(name) is str and NAME.fullmatch(name) is not None and
         name.strip()==name and name not in (".","..") and name[-1] not in (" ","."),
         "unsafe profile name")
    stamp=(now or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ")
    need(STAMP.fullmatch(stamp) is not None,"unsafe timestamp")
    target=root/"profiles"/name/"snapshots"/stamp
    need(not target.exists() and not target.is_symlink(),
         "snapshot date already exists")
    stage=Path(tempfile.mkdtemp(prefix=".bboy-fm821-readonly-",dir=root))
    try:
        files={}
        for slot in "ABC":
            files[slot+".ulaw"]=_new_file(stage/(slot+".ulaw"),data["samples"][slot])
        files["dx7_bass_bank.bin"]=_new_file(
            stage/"dx7_bass_bank.bin",data["dx7_bass"])
        files["drums_raw_encrypted.bin"]=_new_file(
            stage/"drums_raw_encrypted.bin",data["drum_raw"])
        files["drums.bbd1"]=_new_file(stage/"drums.bbd1",data["drums"])
        kit.save(stage/"drums.bbdk")
        archive=stage/"drums.bbdk"
        files[archive.name]={"bytes":archive.stat().st_size,
                             "sha256":sha(archive.read_bytes()),
                             "crc32":f"{zlib.crc32(archive.read_bytes())&0xffffffff:08x}"}
        # Reuse existing A/B/C + DX7 archive verifier, but NEVER call its sender.
        four_meta={"schema":four.SCHEMA,"firmware":IDENTITY,
                   "read_only":True,"device_modified":False,
                   "physical_double_read_verified":True,
                   "dx7_format":"BK11+BBS1","dx7_voices":50,"bass_voices":10,
                   "content":{file:files[file] for file in four.FILES}}
        _new_file(stage/"manifest.json",
                  (json.dumps(four_meta,indent=2,sort_keys=True)+"\n").encode())
        four.verify_archive(stage)
        manifest={
            "schema":SCHEMA,"device_identity":IDENTITY,
            "profile":name,"timestamp_utc":stamp,
            "source":"device_USB_03_04_05_read_only",
            "physical_double_read_verified":True,
            "pre_and_post_identity_matched":True,
            "device_modified":False,
            "drum_sectors":DRUM_SECTORS,
            "custom_kit_entire_229376_bytes_saved":True,
            "project_snapshot_included":PROJECTS_INCLUDED,
            "full_flash_bootloader_included":FULL_BOOT_BACKUP_INCLUDED,
            "stock_or_alternate_boot_recovery_proven":False,
            "full_companion_UI_wired":FULL_COMPANION_UI_WIRED,
            "firmware_and_drum_recovery_approved":False,
            "files":files}
        _new_file(stage/"fm821_sound_backup.json",
                  (json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode())
        verify_snapshot(stage)
        # Only publish a completed snapshot by one directory rename.
        base=root/"profiles"
        if not initialized:
            need(not base.exists() and not base.is_symlink(),
                 "new FM821 library already has profiles folder")
        base.mkdir(exist_ok=True)
        need(base.is_dir() and not base.is_symlink(),"unsafe profiles folder")
        profile=base/name
        profile.mkdir(exist_ok=True)
        need(profile.is_dir() and not profile.is_symlink(),"unsafe profile folder")
        snaps=profile/"snapshots"
        snaps.mkdir(exist_ok=True)
        need(snaps.is_dir() and not snaps.is_symlink(),"unsafe snapshot folder")
        need(not target.exists() and not target.is_symlink(),
             "snapshot now exists; refusing to overwrite")
        os.rename(stage,target)
        if not initialized:
            _new_file(root/MARKER,(json.dumps({
                "schema":LIBRARY_SCHEMA,"device_identity":IDENTITY,
                "profiles_directory":"profiles",
                "created_utc":stamp},indent=2,sort_keys=True)+"\n").encode())
        return target
    finally:
        if stage.exists():shutil.rmtree(stage)

def verify_snapshot(folder):
    folder=Path(folder).expanduser()
    need(folder.is_dir() and not folder.is_symlink(),
         "backup snapshot not an ordinary folder")
    manifest_path=folder/"fm821_sound_backup.json"
    need(manifest_path.is_file() and not manifest_path.is_symlink() and
         0<manifest_path.stat().st_size<24000,
         "FM821 backup manifest missing or unsafe")
    d=json.loads(manifest_path.read_text(encoding="utf-8"))
    need(d.get("schema")==SCHEMA and d.get("device_identity")==IDENTITY and
         d.get("source")=="device_USB_03_04_05_read_only" and
         d.get("physical_double_read_verified") is True and
         d.get("pre_and_post_identity_matched") is True and
         d.get("device_modified") is False and
         d.get("firmware_and_drum_recovery_approved") is False and
         d.get("project_snapshot_included") is False and
         d.get("full_flash_bootloader_included") is False,
         "unsafe/unexpected FM821 backup manifest")
    files=d.get("files")
    need(type(files) is dict and set(files)==set(FILES)|{"drums.bbdk"},
         "missing or unrecognised backed-up sound files")
    for name,item in files.items():
        path=folder/name
        need(path.is_file() and not path.is_symlink() and
             type(item) is dict and type(item.get("bytes")) is int and
             item["bytes"]==(FILES.get(name) if name in FILES else path.stat().st_size) and
             path.stat().st_size==item["bytes"] and
             sha(path.read_bytes())==item.get("sha256") and
             f"{zlib.crc32(path.read_bytes())&0xffffffff:08x}"==item.get("crc32"),
             "backed-up file content/size/checksum mismatch: "+name)
    original=(folder/"drums_raw_encrypted.bin").read_bytes()
    decrypted=(folder/"drums.bbd1").read_bytes()
    need(legacy.decrypt_drum_raw(original)==decrypted,
         "physical encrypted drum data differs from BBD1 backup")
    rehydrated=drum_kit.kit_from_bank(decrypted)
    saved=kit_lib.Kit.load(folder/"drums.bbdk")
    need(saved.samples==rehydrated.samples and saved.names==rehydrated.names,
         "editable drum kit doesn't match installed physical pad sounds")
    four.verify_archive(folder)
    return d
