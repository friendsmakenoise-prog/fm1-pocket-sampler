"""B194 FM823 standard restore: checksum preview, one verified backup read,
existing physical upload and device CRC verification. Full independent audit
is explicit. No automatic full capture, no new firmware writer.
"""
from dataclasses import dataclass,replace
from pathlib import Path
import hashlib
import json
import os
import secrets
import tempfile
import time
import zlib

import bboy_beta184_selective_restore as old
import bboy_beta185_selective_restore as full_restore
import bboy_beta189_fm822_packed_reader as reader
import bboy_beta186_packed_bank_review as packed
import bboy_beta187_checksum_review as crc
import bboy_beta183_drum_bulk_wire as wire7

IDENTITY="FM-1_823"
ORDER=old.ORDER
CONSENT=old.CONSENT
PreparedSong=old.PreparedSong
selection=old.selection
prepare_song_only=old.prepare_song_only
execute_song_only=old.execute_song_only
ABC=old.engine.abc816
DX=old.engine.dx816
usb=old.usb

def need(ok,msg):
    if not ok:raise RuntimeError("STOP B193 fast restore: "+msg)
def runtime_gate():
    old.runtime_gate()
    need(old.IDENTITY==reader.IDENTITY==ABC.IDENTITY==DX.IDENTITY==IDENTITY,
         "requires signed FM823 runtime")
def traced(job,phase,progress):
    start=time.monotonic()
    path=job/"transfer-timing.jsonl"
    need(not path.is_symlink(),"unsafe timing log")
    def emit(stage,done,total):
        elapsed=round(time.monotonic()-start,3)
        event={"phase":phase,"stage":stage,"done":done,"total":total,"elapsed_seconds":elapsed}
        with path.open("a",encoding="utf-8") as f:
            f.write(json.dumps(event,sort_keys=True)+"\n")
        progress(f"{stage} ({elapsed:.1f}s)",done,total)
    return emit

def checksum(blob):return zlib.crc32(blob)&0xffffffff
def digest(blob):return hashlib.sha256(blob).hexdigest()
def compare(target,selected,bank_crcs,drum_crcs):
    """Only selected regions; None means unknown, NOT empty."""
    changed=[];matched=[]
    for i,key in enumerate(("sample_A","sample_B","sample_C","dx7_bass")):
        if key not in selected:continue
        blob=target["samples"]["ABC"[i]] if i<3 else target["dx7_bass"]
        (matched if bank_crcs[i]==checksum(blob) else changed).append(key)
    drum_changed=False
    if "drums" in selected:
        raw=target["drum_raw"]
        drum_changed=any(drum_crcs[i]!=checksum(raw[4096*i:4096*(i+1)]) for i in range(56))
        (changed if drum_changed else matched).append("drums")
    return tuple(changed),tuple(matched),drum_changed

def query(rx,tx,mido,op,item):
    """Strict CRC reply; authenticated IO refusal is unknown, never blank."""
    token=secrets.randbelow(16383)+1
    req=crc.packet(op,token,item)
    tuple(rx.iter_pending());tx.send(mido.Message("sysex",data=req))
    end=time.monotonic()+4.
    while time.monotonic()<end:
        for msg in rx.iter_pending():
            if getattr(msg,"type",None)!="sysex":continue
            raw=bytes(msg.data)
            if not wire7.belongs_to_session(raw,op=op,nonce=token,sector=item,index=0):continue
            if len(raw)==13 and all(x<128 for x in raw) and sum(raw)&127==127 and raw[11]==wire7.IO:
                return None
            return crc.parse(raw,op,token,item)
        time.sleep(.002)
    raise RuntimeError("Checksum query timed out; no retry or write")

def inventory(port,selected,progress):
    old.ram.trusted_ports(port,port);old.ram.trusted_identity(port,port)
    mido=usb._mido()
    bank={};drums={}
    keys=("sample_A","sample_B","sample_C","dx7_bass")
    todo=[(crc.BANK_CRC,i) for i,k in enumerate(keys) if k in selected]
    if "drums" in selected:todo.extend((crc.DRUM_CRC,i) for i in range(56))
    with mido.open_input(port) as rx,mido.open_output(port) as endpoint:
        tx=reader.ReadOnlyTx(endpoint)
        for j,(op,i) in enumerate(todo):
            (bank if op==crc.BANK_CRC else drums)[i]=query(rx,tx,mido,op,i)
            progress("Checking selected bank checksums",j+1,len(todo))
    old.ram.trusted_identity(port,port)
    return bank,drums

def current_song(port,progress=lambda *a:None):
    old.ram.trusted_identity(port,port)
    midi=usb._mido()
    with midi.open_input(port) as rx,midi.open_output(port) as tx:
        tuple(rx.iter_pending())
        present,bank=old.ram.readonly_status(rx,tx)
    old.ram.trusted_identity(port,port)
    if not present:return None
    record,_=old.song_reader.get_from_device(port,port,lambda a,b:progress("Previous song",a,b))
    return record

def packed_read(rx,endpoint,mido,index,progress):
    tx=reader.ReadOnlyTx(endpoint)
    token=secrets.randbelow(16383)+1
    packed.exchange(rx,tx,mido,packed.CAPS,token)
    packed.exchange(rx,tx,mido,packed.OPEN,token,index)
    data=bytearray()
    for i in range(packed.COUNTS[index]):
        data.extend(packed.exchange(rx,tx,mido,packed.READ,token,index,i))
        if (i+1)%32==0 or i+1==packed.COUNTS[index]:
            progress("Packed read "+("ABC"[index] if index<3 else "DX7+Bass"),i+1,packed.COUNTS[index])
    packed.exchange(rx,tx,mido,packed.END,token,index)
    return bytes(data)

@dataclass(frozen=True)
class Prepared:
    port:str
    selected:tuple
    changed:tuple
    matched:tuple
    previous_song:bytes|None
    song:bytes
    source_digest:str
    backup_path:Path
    bank_crcs:dict
    drum_crcs:dict
    source_archive_sha:str
    def summary(self):
        actual=list(self.changed)
        if "song" in self.selected and self.song!=self.previous_song:actual.append("song")
        return {"changes":actual,"skip_identical":[k for k in self.selected if k not in actual],
                "preserve":[k for k in ORDER if k not in self.selected],
                "backup":str(self.backup_path),"drum_pads":[],
                "reboot_between_sounds_and_song":bool(self.changed),
                "song_pending_after_reboot":bool(self.changed) and "song" in self.selected,
                "comparison_scope":"CRC32 matches; no byte-exact proof for skipped sounds",
                "drum_audit_required":"drums" in self.changed,
                "unknown_banks":[k for i,k in enumerate(("sample_A","sample_B","sample_C","dx7_bass"))
                                 if k in self.selected and self.bank_crcs.get(i) is None]}

def without_drums(p):
    need(isinstance(p,Prepared) and "drums" in p.changed,"no pending drum difference")
    selected=tuple(k for k in p.selected if k!="drums")
    need(bool(selected),"no other selected components")
    return replace(p,selected=selected,changed=tuple(k for k in p.changed if k!="drums"),
                   matched=tuple(k for k in p.matched if k!="drums"),drum_crcs={})

def prepare(project,chosen,port,backup_parent,progress=lambda *a:None,*,full_audit=False):
    runtime_gate();chosen=selection(chosen)
    progress("B194 full audit (explicit)" if full_audit else "B194 fast checksum comparison",0,1)
    if full_audit and chosen!=("song",):return full_restore.prepare(project,chosen,port,backup_parent,progress)
    parent=Path(backup_parent).expanduser()
    need(parent.is_dir() and not parent.is_symlink(),"choose ordinary backup directory")
    job=Path(tempfile.mkdtemp(prefix="B-Boy Selective Restore ",dir=parent))
    progress=traced(job,"preview",progress)
    progress("Checking local project",0,1)
    record,target,manifest=old.read_source(project,job)
    bank,drums=inventory(port,chosen,progress)
    changed,matched,drum_changed=compare(target,chosen,bank,drums)
    prior=current_song(port,progress)
    if prior is not None:
        path=job/"Before Song.bboyproj"
        old.full.legacy.save_file(path,prior)
        need(old.full.legacy.open_file(path)[0]==prior,"saved song readback mismatch")
    if "song" in chosen:old.ram.preflight(port,port,record)
    progress("Checksum comparison ready",1,1)
    return Prepared(port,chosen,changed,matched,prior,record,manifest["record_sha256"],job,
                    bank,drums,digest((job/"source.bboyproj").read_bytes()))

def save_backup(root,label,blob,expected):
    """One device CRC-verified stream, not two independent byte reads."""
    need(expected is not None and checksum(blob)==expected,"backup CRC differs from device")
    folder=Path(tempfile.mkdtemp(prefix="Before "+label+" ",dir=root))
    name=label+".ulaw" if label in "ABC" else "dx7_bass_bank.bin"
    payload=folder/name
    def save(path,data):
        with path.open("xb") as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        need(path.read_bytes()==data,"backup disk readback differs")
    save(payload,blob)
    manifest={"format":"BBOY-B194-CRC-VERIFIED-BANK-BACKUP-V1",
              "firmware_identity":IDENTITY,"bank":label,"file":name,
              "bytes":len(blob),"sha256":digest(blob),"crc32":f"{expected:08x}",
              "physical_read_end_verified":True,"independent_device_crc_matched":True,
              "physical_reads":1,"double_read_verified":False}
    save(folder/"manifest.json",(json.dumps(manifest,indent=2)+"\n").encode())
    return folder

def write_sample(slot,source,port,expected,backup_root,confirm,progress,source_sha=None):
    """Existing READ_END proof, one CRC-verified disk backup, legacy upload,
    firmware VERIFY + COMMIT and fresh device CRC; no full final download.
    """
    data=ABC.prepare(source);w,u=ABC.modules()
    need(source_sha is None or digest(data)==source_sha,"sample source changed")
    u.list_ports();old.ram.trusted_ports(port,port);old.ram.trusted_identity(port,port)
    m=u._mido();idx="ABC".index(slot)
    with m.open_input(port) as rx,m.open_output(port) as tx:
        prev=ABC._read(rx,tx,m,w,slot,progress)
        if prev is not None:
            actual=query(rx,reader.ReadOnlyTx(tx),m,crc.BANK_CRC,idx)
            need(expected is not None and expected==actual==checksum(prev),"sample changed since preview or backup CRC differs")
            save_backup(backup_root,slot,prev,actual)
        else:need(expected is None,"previous valid sample disappeared")
        progress("Awaiting physical confirmation",0,1)
        confirm()
        nonce=secrets.randbelow(16383)+1
        status,_=ABC._exchange(rx,tx,m,w,slot,w.CAPS,nonce)
        need(status==w.STATUSES["ok"],"CAPS refused")
        if prev is None:
            status,_=ABC._exchange(rx,tx,m,w,slot,w.BEGIN,nonce,data=checksum(data).to_bytes(4,"little"),timeout=15)
        else:
            status,_=ABC._exchange(rx,tx,m,w,slot,w.BEGIN,nonce,data=data,mode="backup-replace",timeout=15)
        need(status==w.STATUSES["accepted"],"BEGIN refused; no DATA sent")
        for i in range(w.COUNT):
            status,_=ABC._exchange(rx,tx,m,w,slot,w.DATA,nonce,index=i,data=data[i*32:(i+1)*32],retry=True)
            need(status==w.STATUSES["accepted"],"DATA refused")
            if (i+1)%120==0:progress("Sending "+slot,i+1,w.COUNT)
        for op in (w.VERIFY,w.COMMIT):
            status,_=ABC._exchange(rx,tx,m,w,slot,op,nonce,timeout=15)
            need(status==w.STATUSES["verified"],"VERIFY/COMMIT refused")
        progress("Verifying Sample "+slot+" on device (CRC32)",0,1)
        need(query(rx,reader.ReadOnlyTx(tx),m,crc.BANK_CRC,idx)==checksum(data),"final sample CRC differs; stop, do not retry")
        progress("Sample "+slot+" CRC verified",1,1)
    old.ram.trusted_identity(port,port)
    return {"slot":slot,"source_sha256":digest(data),"physical_crc_verified":True,"byte_exact_readback":False}

def write_dx(source,port,expected,backup_root,confirm,progress,source_sha=None):
    w,u=DX._wire_and_usb();data=w.read_bank(source)
    need(source_sha is None or digest(data)==source_sha,"synth source changed")
    old.ram.trusted_ports(port,port);old.ram.trusted_identity(port,port)
    m=u._mido()
    with m.open_input(port) as rx,m.open_output(port) as tx:
        prev=DX._read_bank(rx,tx,m,w,progress)
        if prev is not None:
            actual=query(rx,reader.ReadOnlyTx(tx),m,crc.BANK_CRC,3)
            need(expected is not None and expected==actual==checksum(prev),"synth bank changed since preview or backup CRC differs")
            save_backup(backup_root,"DX7+Bass",prev,actual)
        else:need(expected is None,"previous valid synth bank disappeared")
        progress("Awaiting physical confirmation",0,1)
        confirm()
        nonce=secrets.randbelow(16383)+1
        status,_=DX._exchange(rx,tx,m,w,w.CAPS,nonce)
        need(status==w.OK,"DX CAPS refused")
        status,_=DX._exchange(rx,tx,m,w,w.BEGIN,nonce,payload=checksum(data).to_bytes(4,"little"),timeout=18.)
        need(status==w.ACCEPT,"DX BEGIN refused")
        for i in range(w.CHUNKS):
            status,_=DX._exchange(rx,tx,m,w,w.DATA,nonce,index=i,payload=data[i*32:(i+1)*32],retry=True)
            need(status==w.ACCEPT,"DX DATA refused")
            if (i+1)%16==0:progress("Sending DX7+Bass",i+1,w.CHUNKS)
        status,_=DX._exchange(rx,tx,m,w,w.VERIFY,nonce,timeout=18.)
        need(status==w.VERIFIED,"DX VERIFY refused")
        progress("Verifying DX7+Bass on device (CRC32)",0,1)
        need(query(rx,reader.ReadOnlyTx(tx),m,crc.BANK_CRC,3)==checksum(data),"final synth CRC differs; stop")
        progress("DX7+Bass CRC verified",1,1)
    old.ram.trusted_identity(port,port)
    return {"source_sha256":digest(data),"physical_crc_verified":True,"byte_exact_readback":False}

def execute(p,typed,*,confirm,progress=lambda *a:None,full_audit=False):
    if not isinstance(p,Prepared):
        return full_restore.execute(p,typed,confirm=confirm,progress=progress,full_audit=full_audit)
    runtime_gate();need(typed==CONSENT and callable(confirm),"explicit consent required")
    need(not full_audit or p.selected==("song",),"full audit must use full preparation")
    need("drums" not in p.changed,"drum differences require explicit full audit or deselection")
    job=p.backup_path;clone=job/"source.bboyproj"
    progress=traced(job,"restore",progress)
    progress("Verifying source and selected state",0,1)
    need(digest(clone.read_bytes())==p.source_archive_sha,"source archive changed")
    doc=old.full.verify(clone)
    need(digest(p.song)==doc["record_sha256"]==p.source_digest,"song source changed")
    # Authenticate the extracted exact files against the verified archive.
    for key in p.changed:
        need(key in p.selected and key in ("sample_A","sample_B","sample_C","dx7_bass"),"invalid change scope")
        for name,sha in doc["component_sha256"][key].items():
            need(digest((job/name).read_bytes())==sha,"staged sound changed")
    if p.previous_song is not None:
        need(old.full.legacy.open_file(job/"Before Song.bboyproj")[0]==p.previous_song,"previous song backup changed")
    need(current_song(p.port)==p.previous_song,"previous song changed since preview")
    bank,drums=inventory(p.port,p.selected,progress)
    need(bank==p.bank_crcs and drums==p.drum_crcs,"selected checksums changed since preview; reopen restore")
    done=[]
    try:
        for key in p.changed:
            if key.startswith("sample_"):
                slot=key[-1];idx="ABC".index(slot);path=job/"sounds"/(slot+".ulaw")
                receipt=write_sample(slot,path,p.port,bank[idx],job,confirm,progress,
                    doc["component_sha256"][key]["sounds/"+slot+".ulaw"])
                name="Sample "+slot
            else:
                path=job/"sounds/dx7_bass_bank.bin"
                receipt=write_dx(path,p.port,bank[3],job,confirm,progress,
                    doc["component_sha256"][key]["sounds/dx7_bass_bank.bin"])
                name="DX7 + Bass"
            need(receipt["physical_crc_verified"] is True and receipt["source_sha256"]==next(iter(doc["component_sha256"][key].values())),"writer receipt mismatch")
            done.append(name)
    except Exception as exc:
        raise RuntimeError("Partial restore stopped; verified: "+", ".join(done or ["none"])+"; "+str(job)+"; "+str(exc)) from exc
    if done:
        progress("Changed sounds verified; restore complete",1,1)
        return {"status":"SOUNDS_VERIFIED_REBOOT_REQUIRED","completed":done,
                "all_sound_components_readback_verified":False,"changed_components_crc_verified":True,"song_written":False,
                "song_pending":"song" in p.selected,
                "previous_song_may_need_recall_after_reboot":"song" not in p.selected and p.previous_song is not None,
                "backup":str(job)}
    if "song" in p.selected and p.song!=p.previous_song:
        old.ram.send_to_device(p.port,p.port,p.song,lambda a,b:progress("Song RAM recall",a,b))
        need(current_song(p.port)==p.song,"song final readback differs")
        return {"status":"SONG_RAM_RECALL_VERIFIED","song_written":True,"backup":str(job)}
    return {"status":"ALREADY_MATCHES","song_written":False,"backup":str(job)}
