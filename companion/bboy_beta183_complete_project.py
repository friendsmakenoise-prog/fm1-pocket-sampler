"""Offline BBOY_PROJECT_V2 complete project archive prototype.

Preserves the original V1 project and verified FM821 sound snapshot verbatim.
Manual pairing of older files is NOT evidence of a joint physical capture.
No USB, restore execution, firmware packaging or bootloader operations.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import tempfile
import zipfile
import bboy_projectfile as legacy
import bboy_projectsync as sync
import bboy_fxproject_783 as fx
import bboy_beta179_fm821_readonly_backup as sounds

FORMAT="BBOY_PROJECT_V2"
PROVENANCE="owner_selected_existing_archives"
CAPTURE_PROVENANCE="same_session_song_before_after_sound_capture"
PROJECT="project/song.bboyproj"
MANIFEST="manifest.json"
SOUND_FILES=tuple(sorted(set(sounds.FILES)|{
    "drums.bbdk","manifest.json","fm821_sound_backup.json"}))
MEMBERS=(PROJECT,)+tuple("sounds/"+name for name in SOUND_FILES)
COMPONENTS={
    "song":(PROJECT,),
    "sample_A":("sounds/A.ulaw",),
    "sample_B":("sounds/B.ulaw",),
    "sample_C":("sounds/C.ulaw",),
    "drums":("sounds/drums.bbdk","sounds/drums.bbd1",
             "sounds/drums_raw_encrypted.bin"),
    "dx7_bass":("sounds/dx7_bass_bank.bin",),
}
MAX_MEMBER=2_000_000
MAX_ARCHIVE=5_000_000
class Stop(ValueError):pass
def need(ok,msg):
    if not ok:raise Stop("STOP complete project: "+msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def _read(path,limit=MAX_MEMBER):
    need(path.is_file() and not path.is_symlink() and
         0<path.stat().st_size<=limit,"missing/unsafe file "+str(path))
    return path.read_bytes()

def _inspect_members(blobs):
    # Exact allowlist; never extract arbitrary ZIP paths.
    need(set(blobs)==set(MEMBERS),"incomplete or unexpected project payload")
    with tempfile.TemporaryDirectory(prefix="bboy-project-verify-") as folder:
        root=Path(folder);(root/"project").mkdir();(root/"sounds").mkdir()
        for name,data in blobs.items():(root/name).write_bytes(data)
        record,meta=legacy.open_file(root/PROJECT)
        parsed=sync.parse_bbp1(record)
        effects=fx.inspect_record(record,parsed["sections"])
        manifest=sounds.verify_snapshot(root/"sounds")
    return {"record_sha256":parsed["sha256"],
            "legacy_project_bank_tag":parsed["bank_sha256"],
            "fx_included":effects["fx_included"],
            "sound_source_identity":manifest["device_identity"],
            "sound_snapshot_manifest_sha256":sha(blobs["sounds/fm821_sound_backup.json"]),
            "actual_ABC_sha256":sha(b"".join(blobs["sounds/"+s+".ulaw"] for s in "ABC")),
            "component_sha256":{k:{n:sha(blobs[n]) for n in v}
                                for k,v in COMPONENTS.items()}}

def _manifest(blobs,provenance=PROVENANCE):
    need(provenance in (PROVENANCE,CAPTURE_PROVENANCE),"unknown pairing provenance")
    return {"format":FORMAT,"pairing_provenance":provenance,
            "joint_live_capture_verified":False,"physical_restore_authorized":False,
            "includes_bootloader_or_firmware":False,
            "members":{name:{"bytes":len(data),"sha256":sha(data)}
                       for name,data in blobs.items()},
            **_inspect_members(blobs)}

def verify(path):
    path=Path(path).expanduser()
    need(path.suffix==".bboyproj","expected .bboyproj extension")
    raw=_read(path,MAX_ARCHIVE)
    import io
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        need(len(names)==len(set(names)) and set(names)==set(MEMBERS)|{MANIFEST},
             "duplicate, missing or unexpected archive entry")
        need(sum(i.file_size for i in infos)<=MAX_ARCHIVE and
             all(0<i.file_size<=MAX_MEMBER and not i.is_dir() for i in infos),
             "archive expanded size outside limit")
        manifest=json.loads(z.read(MANIFEST))
        blobs={name:z.read(name) for name in MEMBERS}
    need(isinstance(manifest,dict) and manifest==_manifest(blobs,manifest.get("pairing_provenance")),"manifest or actual project/sound content differs")
    return manifest

def create_from_existing(project,snapshot,destination):
    """Manual association only; never overwrite either original or output."""
    return _create(project,snapshot,destination,PROVENANCE)

def _create(project,snapshot,destination,provenance):
    project=Path(project).expanduser();snapshot=Path(snapshot).expanduser()
    target=Path(destination).expanduser()
    need(project.suffix==target.suffix==".bboyproj" and
         snapshot.is_dir() and not snapshot.is_symlink() and
         target.parent.is_dir() and not target.parent.is_symlink() and
         not target.exists() and not target.is_symlink(),"unsafe source/destination")
    blobs={PROJECT:_read(project)}
    blobs.update({"sounds/"+name:_read(snapshot/name) for name in SOUND_FILES})
    manifest=_manifest(blobs,provenance)
    # Stage and validate before atomic no-replace publication.
    with tempfile.TemporaryDirectory(prefix=".bboy-complete-",dir=target.parent) as folder:
        stage=Path(folder)/"review.bboyproj"
        with zipfile.ZipFile(stage,"x",zipfile.ZIP_DEFLATED) as z:
            for name,raw in blobs.items():z.writestr(name,raw)
            z.writestr(MANIFEST,json.dumps(manifest,sort_keys=True,indent=2)+"\n")
        need(verify(stage)==manifest,"local archive verification failed")
        os.link(stage,target)
    return manifest

def preview_selection(path,selected):
    """Only a declarative preview, never a physical transfer plan/permission."""
    doc=verify(path)
    need(isinstance(selected,(tuple,list)) and all(type(x) is str for x in selected)
         and len(selected)==len(set(selected)) and set(selected)<=set(COMPONENTS),
         "unknown or repeated restore selection")
    return {"selected":[k for k in COMPONENTS if k in selected],
            "preserve_on_device":[k for k in COMPONENTS if k not in selected],
            "selected_content_hashes":{k:doc["component_sha256"][k] for k in selected},
            "song_includes_mixer_fx_and_sequences":"song" in selected,
            "sound_pairing_provenance":doc["pairing_provenance"],
            "requires_live_preflight_and_explicit_consent":True,
            "physical_restore_authorized":False}
