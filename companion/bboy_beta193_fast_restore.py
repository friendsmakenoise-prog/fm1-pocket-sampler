"""FM823 checksum-first restore. No device action on import.
Standard mode only reads banks selected for replacement. Matching CRCs
are a probabilistic comparison, not byte-exact proof. Full audit/drum
changes retain existing B185 path. Legacy writer authorization is retained.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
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
                "unknown_banks":[k for i,k in enumerate(("sample_A","sample_B","sample_C","dx7_bass"))
                                 if k in self.selected and self.bank_crcs.get(i) is None]}

def prepare(project,chosen,port,backup_parent,progress=lambda *a:None,*,full_audit=False):
    runtime_gate();chosen=selection(chosen)
    if full_audit and chosen!=("song",):return full_restore.prepare(project,chosen,port,backup_parent,progress)
    parent=Path(backup_parent).expanduser()
    need(parent.is_dir() and not parent.is_symlink(),"choose ordinary backup directory")
    job=Path(tempfile.mkdtemp(prefix="B-Boy Selective Restore ",dir=parent))
    record,target,manifest=old.read_source(project,job)
    bank,drums=inventory(port,chosen,progress)
    changed,matched,drum_changed=compare(target,chosen,bank,drums)
    if drum_changed:
        progress("Drum change requires full independent backup",0,1)
        return full_restore.prepare(job/"source.bboyproj",chosen,port,parent,progress)
    prior=current_song(port,progress)
    if prior is not None:
        path=job/"Before Song.bboyproj"
        old.full.legacy.save_file(path,prior)
        need(old.full.legacy.open_file(path)[0]==prior,"saved song readback mismatch")
    if "song" in chosen:old.ram.preflight(port,port,record)
    return Prepared(port,chosen,changed,matched,prior,record,manifest["record_sha256"],job,
                    bank,drums,digest((job/"source.bboyproj").read_bytes()))

def write_sample(slot,source,port,expected,backup_root,confirm,progress,source_sha=None):
    """One legacy pre-read establishes existing firmware proof. One packed
    pre-read confirms exact old bytes; packed final read proves exact target.
    No new writer opcode; no replace-anyway path. Blank BEGIN still device gated.
    """
    data=ABC.prepare(source);w,u=ABC.modules()
    need(source_sha is None or digest(data)==source_sha,"sample source changed")
    u.list_ports();old.ram.trusted_ports(port,port);old.ram.trusted_identity(port,port)
    m=u._mido();idx="ABC".index(slot)
    with m.open_input(port) as rx,m.open_output(port) as tx:
        prev=ABC._read(rx,tx,m,w,slot,progress)
        if prev is not None:
            need(expected is None or checksum(prev)==expected,"sample changed since preview")
            need(packed_read(rx,tx,m,idx,progress)==prev,"old sample reads differ")
            ABC._save_backup(slot,prev,backup_root)
        else:need(expected is None,"previous valid sample disappeared")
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
        need(packed_read(rx,tx,m,idx,progress)==data,"final sample differs; stop, do not retry")
    old.ram.trusted_identity(port,port)
    return {"slot":slot,"sha256":digest(data),"readback_verified":True}

def write_dx(source,port,expected,backup_root,confirm,progress,source_sha=None):
    w,u=DX._wire_and_usb();data=w.read_bank(source)
    need(source_sha is None or digest(data)==source_sha,"synth source changed")
    old.ram.trusted_ports(port,port);old.ram.trusted_identity(port,port)
    m=u._mido()
    with m.open_input(port) as rx,m.open_output(port) as tx:
        prev=DX._read_bank(rx,tx,m,w,progress)
        if prev is not None:
            need(expected is None or checksum(prev)==expected,"synth bank changed since preview")
            need(packed_read(rx,tx,m,3,progress)==prev,"old synth reads differ")
            DX._save_backup(prev,backup_root,w)
        else:need(expected is None,"previous valid synth bank disappeared")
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
        need(packed_read(rx,tx,m,3,progress)==data,"final synth bank differs; stop")
    old.ram.trusted_identity(port,port)
    return {"sha256":digest(data),"readback_verified":True}

def execute(p,typed,*,confirm,progress=lambda *a:None,full_audit=False):
    if not isinstance(p,Prepared):
        return full_restore.execute(p,typed,confirm=confirm,progress=progress,full_audit=full_audit)
    runtime_gate();need(typed==CONSENT and callable(confirm),"explicit consent required")
    need(not full_audit or p.selected==("song",),"full audit must use full preparation")
    job=p.backup_path;clone=job/"source.bboyproj"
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
            need(receipt["readback_verified"] and receipt["sha256"]==next(iter(doc["component_sha256"][key].values())),"writer receipt mismatch")
            done.append(name)
    except Exception as exc:
        raise RuntimeError("Partial restore stopped; verified: "+", ".join(done or ["none"])+"; "+str(job)+"; "+str(exc)) from exc
    if done:
        return {"status":"SOUNDS_VERIFIED_REBOOT_REQUIRED","completed":done,
                "all_sound_components_readback_verified":False,"song_written":False,
                "song_pending":"song" in p.selected,
                "previous_song_may_need_recall_after_reboot":"song" not in p.selected and p.previous_song is not None,
                "backup":str(job)}
    if "song" in p.selected and p.song!=p.previous_song:
        old.ram.send_to_device(p.port,p.port,p.song,lambda a,b:progress("Song RAM recall",a,b))
        need(current_song(p.port)==p.song,"song final readback differs")
        return {"status":"SONG_RAM_RECALL_VERIFIED","song_written":True,"backup":str(job)}
    return {"status":"ALREADY_MATCHES","song_written":False,"backup":str(job)}
