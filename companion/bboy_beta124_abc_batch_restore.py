"""B-BOY: restore A+B+C from ONE verified physical snapshot folder.

Part of the COMPLETE Companion's Bank Transfer tab, not a separate app.
One explicit user action, but 3 INDEPENDENT protected USB/NOR sessions:
each slot requires its own physical HOME+SELECT BEGIN confirmation and
complete post-write physical byte-exact readback. On any failure stop;
never erase/replace another slot and never touch the DX7+Bass bank.

This module is totally OFFLINE unless restore_three() is called with
the user's exact typed confirmation; import and verify_archive() are
strictly local. It does NOT auto-launch a device writer.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

SCHEMA="BBOY-FM812-POSTRESTORE-NOR-BACKUP-V1"
SLOT_NAMES="ABC"
SAMPLE_BYTES=76800
BANK_BYTES=8192
FILES={"A.ulaw":SAMPLE_BYTES,"B.ulaw":SAMPLE_BYTES,
       "C.ulaw":SAMPLE_BYTES,"dx7_bass_bank.bin":BANK_BYTES}
PHRASE="RESTORE A B C"

class Stop(RuntimeError):
    pass

def need(ok,message):
    if not ok:
        raise Stop("STOP ABC batch restore: "+message)

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def verified_file(path,size,digest):
    path=Path(path)
    need(path.is_file() and not path.is_symlink() and
         path.stat().st_size==size,
         "missing, symlinked or wrong-size file: "+str(path))
    data=path.read_bytes()
    need(len(data)==size and sha(data)==digest,
         "local SHA-256 changed before transfer: "+str(path))
    return data

def verify_archive(folder):
    """Inspect physical double-read A/B/C+BBS1 snapshot; NO USB or file writes."""
    folder=Path(folder).expanduser()
    need(folder.is_dir() and not folder.is_symlink(),
         "choose the original physical four-bank backup FOLDER")
    manifest_path=folder/"manifest.json"
    need(manifest_path.is_file() and not manifest_path.is_symlink() and
         manifest_path.stat().st_size<=20_000,
         "double-read physical backup manifest missing/unsafe")
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    identity=manifest.get("firmware")
    need(manifest.get("schema")==SCHEMA and
         isinstance(identity,str) and identity.startswith("FM-1_") and
         manifest.get("read_only") is True and
         manifest.get("device_modified") is False and
         manifest.get("physical_double_read_verified") is True,
         "not a validated physical double-read sound archive")
    content=manifest.get("content")
    need(isinstance(content,dict) and set(content)==set(FILES),
         "archive must contain exactly the A/B/C + DX7/Bass bank manifest")
    results={}
    for filename,size in FILES.items():
        row=content[filename]
        need(isinstance(row,dict) and row.get("bytes")==size and
             isinstance(row.get("sha256"),str) and
             len(row["sha256"])==64,
             "invalid physical snapshot manifest digest: "+filename)
        data=verified_file(folder/filename,size,row["sha256"])
        results[filename]={
            "source":str(folder/filename),
            "bytes":len(data),
            "sha256":row["sha256"]
        }
    need(manifest.get("dx7_format")=="BK11+BBS1" and
         manifest.get("dx7_voices")==50 and
         manifest.get("bass_voices")==10,
         "physical snapshot lacks the full preserved DX7+10-Bass bank")
    return {"schema":"BBOY-ABC-BATCH-RESTORE-V1",
            "backup_firmware":identity,
            "snapshot":str(folder),
            "slots":{slot:results[slot+".ulaw"] for slot in SLOT_NAMES},
            "dx7_bass_preserved":True,
            "all_source_hashes_verified":True,
            "physical_operations_performed":False}

def restore_three(folder,port,typed,*,sender=None,confirm=None,
                  progress=None,on_verified=None):
    """Explicit batch, with 3 separately confirmed/verified physical sends.

    Existing Beta100 protected sender is used UNMODIFIED, preserving its
    per-slot read-before-write, double-read backup when occupied, physical
    HOME+SELECT gate, VERIFY, COMMIT and byte-exact NOR readback. A failure
    can leave a PARTIALLY completed batch; the error names completed slots.
    """
    need(typed==PHRASE,"type exactly "+PHRASE+" to begin")
    need(isinstance(port,str) and port.strip(),
         "select a specific USB MIDI IN/OUT port")
    need(callable(confirm),
         "a separate physical confirmation callback for EACH slot is required")
    validated=verify_archive(folder)
    if sender is None:
        import beta100_sample_swap as samples
        sender=samples.send
    need(callable(sender),"protected per-slot USB sender missing")
    completed={}
    for slot in SLOT_NAMES:
        row=validated["slots"][slot]
        source=Path(row["source"])
        if progress:
            progress("ABC batch: checking Sample "+slot,len(completed),3)
        try:
            # Validate immediately before opening this slot's USB session:
            # a source could change after the preceding bank succeeds.
            # Keep this INSIDE the failure handler so a stopped batch
            # always reports which earlier slots were verified.
            verified_file(source,SAMPLE_BYTES,row["sha256"])
            def begin(slot=slot):
                return confirm(slot)
            result=sender(slot,source,port,"backup-replace",
                          "BACK UP AND REPLACE "+slot,
                          progress=progress,
                          begin_confirm=begin)
            need(isinstance(result,dict) and
                 result.get("slot")==slot and
                 result.get("sha256")==row["sha256"] and
                 result.get("readback_verified") is True,
                 "Sample "+slot+" did not return exact physical NOR readback receipt")
        except Exception as exc:
            done=", ".join(completed) if completed else "none"
            raise Stop(
                "HALTED AT SAMPLE "+slot+
                "; verified completed slots: "+done+
                ". Do not assume later slots were transferred. "+
                str(exc)
            ) from exc
        completed[slot]={"sha256":result["sha256"],
                         "readback_verified":True,
                         "requires_reboot":True}
        if on_verified:
            on_verified(slot,dict(completed[slot]))
        if progress:
            progress("ABC batch: "+slot+" verified",len(completed),3)
    return {"result":"ABC_BATCH_THREE_PHYSICAL_READBACKS_VERIFIED",
            "slots":completed,
            "count":3,"requires_reboot":True,
            "dx7_bass_bank_untouched_by_batch":True}
