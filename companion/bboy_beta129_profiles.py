"""B-BOY FM816 first-use sound profiles: physical READ-ONLY backups.

Pick an EMPTY destination folder or a previously initialized B-BOY
profile library. A first run creates <folder>/profiles/<profile>/
snapshots/<UTC>/ with FULL current A/B/C (when present), DX7+Bass
(when present), 56 encrypted current drum NOR sectors plus a validated
16-voice .bbdk. Repeat to create additional named or dated profiles.

No BEGIN / SELECT / DATA / VERIFY / COMMIT / SEAL / ABORT or M-UPGRADE
requests are sent. The instrument must expose FM-1_816 identity plus
read-only USB 0x03, 0x04 and 0x05 services. This cannot back up
unmodified factory firmware lacking those protocols *before* flashing.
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

import bboy_usb as usb
import beta100_sample_swap as abc
import beta110_dx7_swap as dx7
import beta126_drum_swap as drum
import bboy_onecopy_wire as abc_wire
import bboy_dx7_wire as dx_wire
import bboy_beta126_drum_wire as drum_wire
import bboy_beta124_drum_bank as drum_bank
import bboy_beta127_workflow as current
import bboy_beta123_bass_bank as bass
import beta125_crc_neutral_drum as neutral
import stageaz_fwsc as fw
import bboy_beta124_abc_batch_restore as four

MARKER=".bboy-profile-library.json"
PROFILE_MANIFEST="profile_backup.json"
SCHEMA="BBOY-FM816-PROFILE-BACKUP-V1"
LIBRARY_SCHEMA="BBOY-PROFILE-LIBRARY-V1"
NAME_PATTERN=re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,39}")
IDENTITY="FM-1_816"
class Stop(RuntimeError):pass
def need(ok,why):
    if not ok:raise Stop("STOP B-BOY sound backup: "+why)
def sha(raw):return hashlib.sha256(raw).hexdigest()

def profile_name(name):
    need(type(name) is str and NAME_PATTERN.fullmatch(name) is not None and
         name not in (".","..") and name.strip()==name and
         name[-1] not in (" ","."),"profile name needs 1–40 safe characters")
    return name

def library(root):
    """Only a *blank* folder or an already initialized library is allowed."""
    p=Path(root).expanduser()
    need(p.is_dir() and not p.is_symlink(),"choose an existing, ordinary folder")
    # Finder may create metadata in an otherwise intentionally blank folder.
    # Leave those files untouched, but reject any other pre-existing content.
    entries=[]
    for child in p.iterdir():
        if child.name in (".DS_Store",".localized"):
            need(child.is_file() and not child.is_symlink() and
                 child.stat().st_size<=65536,
                 "unsafe macOS folder metadata file")
        else:
            entries.append(child)
    if not entries:return p,False
    marker=p/MARKER
    need(marker.is_file() and not marker.is_symlink() and
         marker.stat().st_size<4096,
         "folder is not empty or a B-BOY backup library; choose a blank folder")
    info=json.loads(marker.read_text(encoding="utf-8"))
    need(info.get("schema")==LIBRARY_SCHEMA and
         info.get("device_identity")==IDENTITY,
         "folder is not an FM816 sound-profile library")
    # An initialized library may share a folder with unrelated files.
    # Never rewrite, scan as snapshots or delete that unrelated content.
    # The marker + safe profiles/ directory are what identify a library.
    prof=p/"profiles"
    need(prof.is_dir() and not prof.is_symlink(),
         "existing profile directory missing or unsafe")
    return p,True

# Normal folder pickers can select a backup library, an individual
# profile, or a folder that already contains ordinary user files.
# Resolve these to ONE dedicated library without changing anything.
LIBRARY_SUBFOLDER="B-BOY Profiles"
SNAPSHOT_NAME_PATTERN=re.compile(r"\\d{8}T\\d{12}Z")

def resolve_backup_selection(selected):
    """Return (library path, existing library, selected profile, needs mkdir).

    No I/O writes. A nested Main folder resolves to its owning library.
    Other non-empty folders use a *new dedicated child* rather than
    modifying or claiming unrelated files as existing sound backups.
    """
    p=Path(selected).expanduser()
    need(p.is_dir() and not p.is_symlink(),
         "select an existing local folder, not a link")
    for ancestor in (p,*p.parents):
        marker=ancestor/MARKER
        if not marker.exists() and not marker.is_symlink():
            continue
        # Existing marker must be genuine. Never fall back to another
        # library or silently turn corrupt/foreign backups into new ones.
        root,existing=library(ancestor)
        need(existing,"existing B-BOY profile library marker invalid")
        relative=p.relative_to(root).parts
        chosen=None
        if relative:
            need(relative[0]=="profiles" and len(relative)<=4,
                 "select the B-BOY library or a profile/snapshot within it")
            if len(relative)>=2:
                chosen=profile_name(relative[1])
            if len(relative)>=3:
                need(relative[2]=="snapshots",
                     "unrecognized folder under selected B-BOY profile")
            if len(relative)==4:
                need(SNAPSHOT_NAME_PATTERN.fullmatch(relative[3]) is not None,
                     "unrecognized snapshot folder name")
                report=verify_snapshot(p)
                need(report.get("profile")==chosen,
                     "selected snapshot belongs to a different profile")
            walk=root
            for part in relative:
                walk=walk/part
                need(walk.is_dir() and not walk.is_symlink(),
                     "linked or missing B-BOY profile subfolder")
        return root,True,chosen,False

    try:
        root,existing=library(p)
        return root,existing,None,False
    except Stop as exc:
        # A non-empty, non-library destination is legitimate, but it
        # must not be modified in place. Use a clear child library.
        if "not empty or a B-BOY backup library" not in str(exc):
            raise
    child=p/LIBRARY_SUBFOLDER
    need(not child.is_symlink(),
         "suggested backup subfolder is a link; choose another location")
    if child.exists():
        need(child.is_dir(),
             "suggested backup subfolder contains a non-folder; choose another location")
        root,existing=library(child)
        return root,existing,None,False
    return child,False,None,True

def decrypt_drum_raw(ciphertext):
    """Recover live BBD1 without an .fwsc: flash cipher seed is address-based."""
    need(isinstance(ciphertext,bytes) and len(ciphertext)==drum_wire.SIZE,
         "incomplete 56-sector physical drum NOR capture")
    plain=bytearray(len(ciphertext))
    for offset in range(0,len(ciphertext),32):
        address=drum_wire.BASE+offset
        seed=fw.KEY^((address-0x4000)>>2)
        raw=ciphertext[offset:offset+32]
        dec=fw.crypt(raw,seed)
        need(fw.crypt(dec,seed)==raw,"raw drum encryption roundtrip failed")
        plain[offset:offset+32]=dec
    bank=bytes(plain)
    try:
        validated=neutral.inspect_compatible(bank)
    except (neutral.Stop,drum_bank.DrumError) as exc:
        raise Stop("current physical drum-bank CRC, BN25 or padding invalid: "+str(exc)) from exc
    need(len(validated["pads"])==16,
         "current drum BN25/BBD1 header or 16 sample CRCs invalid")
    return bank

def _progress(callback,phase,done,total):
    if callback:callback(phase,done,total)

def read_connected(port,progress=None):
    """Live device READ commands only; returns verified in-memory snapshot."""
    need(isinstance(port,str) and bool(port),"choose the connected FM-1 MIDI port")
    endpoints=usb.list_ports()
    need(port in endpoints.inputs and port in endpoints.outputs,
         "chosen FM-1 port not present as both input and output")
    identity=usb.probe_identity(port,port,timeout=4.0)
    need(identity==IDENTITY,
         "connected firmware "+repr(identity)+" cannot make a full live backup; "
         "initial firmware versions may lack the readback protocols")
    mido=usb._mido()
    result={"firmware_identity":identity,"samples":{},
            "dx7_bass":None,"drum_raw":None}
    with mido.open_input(port) as rx,mido.open_output(port) as tx:
        abc_codec,_=abc.modules()
        need(abc_codec.PFX==b"\x7d\x42\x42\x03" and
             abc_codec.BYTES==76800,
             "A/B/C read-only wire protocol changed")
        for number,slot in enumerate("ABC",1):
            _progress(progress,"Reading Sample "+slot,number-1,4)
            one=abc._read(rx,tx,mido,abc_codec,slot)
            two=abc._read(rx,tx,mido,abc_codec,slot)
            need(one==two,
                 "Sample "+slot+" changed during physical double read")
            if one is not None:
                need(len(one)==abc_wire.BYTES,
                     "short physical A/B/C sample "+slot)
            result["samples"][slot]=one
        _progress(progress,"Reading DX7 + Bass",3,4)
        codec,_=dx7._wire_and_usb()
        need(codec.PFX==b"\x7d\x42\x42\x04" and codec.SIZE==8192,
             "DX7+Bass read-only wire protocol changed")
        one=dx7._read_bank(rx,tx,mido,codec)
        two=dx7._read_bank(rx,tx,mido,codec)
        need(one==two,"DX7+Bass bank changed during double read")
        if one is not None:
            checked=bass.inspect_bank(one,require_bass=True)
            need(checked["dx7_voices"]==50 and checked["bass_voices"]==10,
                 "current bank does not contain full DX7 + Bass presets")
        result["dx7_bass"]=one
        _progress(progress,"Reading drum bank",0,drum_wire.SIZE//drum_wire.SECTOR)
        nonce=secrets.randbelow(16383)+1
        status,_=drum._exchange(rx,tx,mido,drum_wire.CAPS,nonce)
        need(status==drum_wire.OK,
             "FM816 did not accept read-only drum CAPS")
        sectors=[]
        for idx in range(drum_wire.SIZE//drum_wire.SECTOR):
            first=drum._read_sector(rx,tx,mido,idx,nonce)
            second=drum._read_sector(rx,tx,mido,idx,nonce)
            need(first==second and len(first)==drum_wire.SECTOR,
                 "drum NOR sector "+str(idx)+" did not double-read consistently")
            sectors.append(first)
            _progress(progress,"Reading drum bank",idx+1,56)
        raw=b"".join(sectors)
        bank=decrypt_drum_raw(raw)
        result["drum_raw"]=raw
        result["drums"]=bank
    _progress(progress,"Readback verified",4,4)
    return result

def validate_snapshot(data):
    """No files/device; fail before saving an invalid or mixed snapshot."""
    need(isinstance(data,dict) and data.get("firmware_identity")==IDENTITY,
         "wrong actual device identity")
    samples=data.get("samples")
    need(isinstance(samples,dict) and set(samples)==set("ABC"),
         "need exact A/B/C capture report")
    for slot in "ABC":
        raw=samples[slot]
        need(raw is None or
             (isinstance(raw,bytes) and len(raw)==abc_wire.BYTES),
             "invalid physical sample "+slot)
    shared=data.get("dx7_bass")
    need(shared is None or
         (isinstance(shared,bytes) and
          bass.inspect_bank(shared,require_bass=True)["bass_voices"]==10),
         "invalid physical DX7+Bass")
    raw=data.get("drum_raw")
    drums=data.get("drums")
    need(isinstance(raw,bytes) and
         isinstance(drums,bytes) and drums==decrypt_drum_raw(raw),
         "drum bank bytes are not exact decrypted physical NOR data")
    kit=current.kit_from_bank(drums)
    need(len(kit.samples)==16,"not a full 16-drum bank")
    return kit

def _write_new(path,blob):
    path=Path(path)
    need(not path.exists() and not path.is_symlink(),
         "backup destination already exists")
    with path.open("xb") as f:
        f.write(blob)
        f.flush();os.fsync(f.fileno())
    need(path.read_bytes()==blob,"local backup write/readback failed")
    return {"bytes":len(blob),"sha256":sha(blob)}

def save_snapshot(root,name,data,now=None):
    """Create a new archive under a chosen empty/existing library.

    Device readback has finished before directory commit. No original
    user data is overwritten; a new unique UTC snapshot is created.
    """
    root,initialized=library(root)
    name=profile_name(name)
    kit=validate_snapshot(data)
    stamp=(now or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ")
    need(re.fullmatch(r"\d{8}T\d{12}Z",stamp) is not None,
         "invalid UTC snapshot date")
    profile=root/"profiles"/name
    target=profile/"snapshots"/stamp
    need(not target.exists() and not target.is_symlink(),
         "profile snapshot already exists")
    if initialized:
        need(not (root/"profiles").is_symlink() and
             (not profile.exists() or
              (profile.is_dir() and not profile.is_symlink())),
             "profile directory unsafe")
    stage=Path(tempfile.mkdtemp(prefix=".bboy-backup-",dir=root))
    try:
        saved={}
        for slot in "ABC":
            raw=data["samples"][slot]
            if raw is not None:saved[slot+".ulaw"]=_write_new(stage/(slot+".ulaw"),raw)
        if data["dx7_bass"] is not None:
            saved["dx7_bass_bank.bin"]=_write_new(
                stage/"dx7_bass_bank.bin",data["dx7_bass"])
        saved["drums_raw_encrypted.bin"]=_write_new(
            stage/"drums_raw_encrypted.bin",data["drum_raw"])
        saved["drums.bbd1"]=_write_new(stage/"drums.bbd1",data["drums"])
        kit.save(stage/"drums.bbdk")
        saved["drums.bbdk"]={"bytes":(stage/"drums.bbdk").stat().st_size,
                            "sha256":sha((stage/"drums.bbdk").read_bytes())}
        complete=set(("A.ulaw","B.ulaw","C.ulaw","dx7_bass_bank.bin")).issubset(saved)
        if complete:
            old={"schema":four.SCHEMA,"firmware":IDENTITY,
                 "read_only":True,"device_modified":False,
                 "physical_double_read_verified":True,
                 "dx7_format":"BK11+BBS1","dx7_voices":50,"bass_voices":10,
                 "content":{fn:saved[fn] for fn in four.FILES}}
            _write_new(stage/"manifest.json",(json.dumps(old,indent=2,sort_keys=True)+"\n").encode())
            four.verify_archive(stage)
        descriptor={"schema":SCHEMA,"profile":name,"timestamp_utc":stamp,
                    "firmware_identity":IDENTITY,
                    "source":"physical_USB_read_only",
                    "hardware_modified":False,"all_present_banks_double_read":True,
                    "full_four_bank_archive_ready":complete,
                    "missing_banks":[file for file in ("A.ulaw","B.ulaw","C.ulaw",
                                                       "dx7_bass_bank.bin") if file not in saved],
                    "drums_source":"56 raw physical 4KiB sectors double-read",
                    "drum_restore_requires_fw_compatibility":True,
                    "files":saved}
        _write_new(stage/PROFILE_MANIFEST,(json.dumps(descriptor,indent=2,sort_keys=True)+"\n").encode())
        # All files independently verified before exposing this as a backup.
        for filename,row in saved.items():
            p=stage/filename
            need(p.is_file() and not p.is_symlink() and
                 p.stat().st_size==row["bytes"] and sha(p.read_bytes())==row["sha256"],
                 "backup local file changed: "+filename)
        root_profiles=root/"profiles"
        root_profiles.mkdir(exist_ok=True)
        need(root_profiles.is_dir() and not root_profiles.is_symlink(),
             "profiles directory unsafe")
        profile.mkdir(exist_ok=True)
        need(profile.is_dir() and not profile.is_symlink(),"named profile unsafe")
        parent=profile/"snapshots"
        parent.mkdir(exist_ok=True)
        need(parent.is_dir() and not parent.is_symlink(),
             "snapshot container unsafe")
        need(not target.exists() and not target.is_symlink(),
             "a snapshot with this timestamp already exists")
        os.rename(stage,target)
        if not initialized:
            _write_new(root/MARKER,(json.dumps({
               "schema":LIBRARY_SCHEMA,"device_identity":IDENTITY,
               "created_utc":stamp,"profiles_directory":"profiles"},
               indent=2,sort_keys=True)+"\n").encode())
        return target
    finally:
        if stage.exists():shutil.rmtree(stage)

def verify_snapshot(folder):
    folder=Path(folder).expanduser()
    need(folder.is_dir() and not folder.is_symlink(),"profile snapshot unavailable")
    p=folder/PROFILE_MANIFEST
    need(p.is_file() and not p.is_symlink() and p.stat().st_size<20000,
         "snapshot report missing/too large")
    report=json.loads(p.read_text())
    need(report.get("schema")==SCHEMA and
         report.get("firmware_identity")==IDENTITY and
         report.get("hardware_modified") is False and
         report.get("source")=="physical_USB_read_only" and
         report.get("drum_restore_requires_fw_compatibility") is True,
         "invalid verified sound backup report")
    files=report.get("files")
    need(isinstance(files,dict) and
         set(("drums_raw_encrypted.bin","drums.bbd1","drums.bbdk")).issubset(files),
         "current drum data absent from snapshot")
    for filename,row in files.items():
        need(filename in ("A.ulaw","B.ulaw","C.ulaw","dx7_bass_bank.bin",
                         "drums_raw_encrypted.bin","drums.bbd1","drums.bbdk") and
             isinstance(row,dict) and
             type(row.get("bytes")) is int and row["bytes"]>0 and
             isinstance(row.get("sha256"),str) and len(row["sha256"])==64,
             "unsafe profile snapshot manifest entry")
        path=folder/filename
        need(path.is_file() and not path.is_symlink() and
             path.stat().st_size==row["bytes"] and
             sha(path.read_bytes())==row["sha256"],
             "profile backup file damaged: "+filename)
    bank=decrypt_drum_raw((folder/"drums_raw_encrypted.bin").read_bytes())
    need(bank==(folder/"drums.bbd1").read_bytes(),
         "raw encrypted and saved drum BBD1 disagree")
    kit=current.kit_from_bank(bank)
    disk_kit=drum_bank.Kit.load(folder/"drums.bbdk")
    need(disk_kit.samples==kit.samples and disk_kit.names==kit.names,
         "editable drum kit differs from physical snapshot")
    ready=report.get("full_four_bank_archive_ready")
    if ready:
        four.verify_archive(folder)
    else:
        need(not (folder/"manifest.json").exists(),
             "incomplete backup should not claim four-bank restore eligibility")
    return report
