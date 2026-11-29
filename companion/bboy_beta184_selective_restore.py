"""B184 selected-sound planner + existing guarded profile executor.

No new physical writer. Song is a separate RAM recall phase because the
existing physical sound writers require a reboot. All inputs are verified
before planning; no unchecked component is passed to a writer. Actual
FM821 orchestration is separate from pure planning and synthetic tests.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import hashlib
import tempfile
import zipfile

import bboy_beta183_complete_project as full
import bboy_beta179_fm821_readonly_backup as backup
import bboy_beta182_fm821_drum_readonly as reader
import bboy_beta137_project_backup as song_reader
import bboy_beta130_restore_profile as engine
import bboy_beta129_profiles as profiles
import bboy_beta143_fm816_ram_restore as ram
import bboy_usb as usb

IDENTITY="FM-1_821"
CONSENT="RESTORE SELECTED PROJECT CONTENT"
ORDER=tuple(full.COMPONENTS)

def need(ok,msg):full.need(ok,"B184 "+msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()

def selection(items):
    need(isinstance(items,(list,tuple)) and all(type(k) is str for k in items)
         and len(set(items))==len(items) and set(items)<=set(ORDER)
         and len(items)>0,"choose at least one distinct known component")
    return tuple(k for k in ORDER if k in items)

def plan_sounds(folder,port,live,chosen,firmware=None):
    """Reuse exact original profile validation and CRC-neutral transition logic.

    Input is a real saved, verified B129-compatible archive of the whole
    source bank. Do not fabricate a hybrid snapshot to hide unselected edits.
    """
    chosen=selection(chosen)
    folder,report=engine._verified_snapshot(folder)
    need(isinstance(port,str) and bool(port.strip()),"select exact MIDI port")
    live_kit=profiles.validate_snapshot(live)
    need(live["firmware_identity"]==engine.IDENTITY,"live identity differs")
    saved=engine.drum_kit.Kit.load(folder/"drums.bbdk")
    target_bank=(folder/"drums.bbd1").read_bytes()
    from_bank=engine.current.kit_from_bank(target_bank)
    need(saved.samples==from_bank.samples and saved.names==from_bank.names,
         "saved kit differs from verified physical bank")
    changed=tuple(s for s in "ABC" if "sample_"+s in chosen and
                  (folder/(s+".ulaw")).read_bytes()!=live["samples"][s])
    dx="dx7_bass" in chosen and (folder/"dx7_bass_bank.bin").read_bytes()!=live["dx7_bass"]
    keys=[]
    if "drums" in chosen:
        for key in range(1,17):
            v=engine.drum_kit.KEY_TO_VOICE[key-1]
            audio=live_kit.samples[v]!=saved.samples[v]
            name=live_kit.names[v]!=saved.names[v]
            need(audio or not name,"pad %02d differs by LABEL ONLY; current writer cannot restore it"%key)
            if audio:keys.append(key)
    path=None;steps=[]
    if keys:
        path=engine.current.discover_firmware(firmware)
        plain=engine.drum_plan.firmware_plain(path)
        mounted=engine._verify_pinned_fwsc_current_bank(plain,live["drums"])
        evolving=live_kit
        for key in keys:
            v=engine.drum_kit.KEY_TO_VOICE[key-1]
            evolving=evolving.replace_key(key,saved.samples[v],saved.names[v])
            step=engine.wire.build_transition(mounted,evolving,key)
            need(step.key==key and step.old_bank==mounted[engine.wire.BASE:engine.wire.END]
                 and step.proof.get("crc16_unchanged") is True
                 and all(engine.wire.allowed(key,s.index) for s in step.modified)
                 and [s.index for s in step.modified[-2:]]==[0,1],
                 "unexpected drum transition")
            steps.append(step)
            mounted=mounted[:engine.wire.BASE]+step.new_bank+mounted[engine.wire.END:]
            engine._verify_pinned_fwsc_current_bank(plain,step.new_bank)
        final=engine.current.kit_from_bank(mounted[engine.wire.BASE:engine.wire.END])
        need(final.samples==saved.samples and final.names==saved.names,"planned kit differs")
    return engine.RestorePlan(folder=folder,port=port,report=report,current_capture=live,
            original_bank_sha256=sha(live["drums"]),target_bank_sha256=sha(target_bank),
            changed_abc=changed,change_dx7=bool(dx),drum_plans=tuple(steps),firmware=path)

def verify_scope(plan,chosen):
    chosen=selection(chosen)
    need(all("sample_"+s in chosen for s in plan.changed_abc) and
         (not plan.change_dx7 or "dx7_bass" in chosen) and
         (not plan.drum_plans or "drums" in chosen),
         "plan contains an unchecked component")

def verify_final(plan,after):
    """Check all six sound payloads, even those not selected, against expected."""
    old=plan.current_capture
    # Validate the exact pinned source again, not just the latest file bytes.
    _,report=engine._verified_snapshot(plan.folder)
    need(report["files"]==plan.report["files"],"source changed since planning")
    for slot in "ABC":
        expected=((plan.folder/(slot+".ulaw")).read_bytes()
                  if slot in plan.changed_abc else old["samples"][slot])
        need(after["samples"][slot]==expected,"post-restore Sample "+slot+" differs")
    expected=(plan.folder/"dx7_bass_bank.bin").read_bytes() if plan.change_dx7 else old["dx7_bass"]
    need(after["dx7_bass"]==expected,"post-restore DX7+Bass differs")
    expected=plan.drum_plans[-1].new_bank if plan.drum_plans else old["drums"]
    need(after["drums"]==expected,"post-restore drum bank differs")
    if not plan.drum_plans:
        need(after["drum_raw"]==old["drum_raw"],"unselected/unchanged raw drum sectors differ")
    return True

def runtime_gate():
    # Repo contains older FM816 source. Only the separately audited installed
    # full Companion runtime is retargeted to FM821. Never run writers from
    # a checkout just by editing IDENTITY.
    need(engine.IDENTITY==profiles.IDENTITY==ram.SUPPORTED_WRITE_IDENTITY==IDENTITY
         and engine.PHRASE=="RESTORE VERIFIED FM821 PROFILE",
         "requires audited installed FM821 full Companion runtime")

def read_source(project,work):
    """Copy exact V2 once into new private staging; validate all allowlisted members."""
    project=Path(project).expanduser()
    need(project.suffix==".bboyproj","select a complete .bboyproj")
    clone=work/"source.bboyproj";clone.write_bytes(full._read(project,full.MAX_ARCHIVE))
    manifest=full.verify(clone)
    sounds=work/"sounds";sounds.mkdir()
    with zipfile.ZipFile(clone) as z:
        for name in full.SOUND_FILES:(sounds/name).write_bytes(z.read("sounds/"+name))
        song=work/"song.bboyproj";song.write_bytes(z.read(full.PROJECT))
    backup.verify_snapshot(sounds)
    record,_=full.legacy.open_file(song)
    data={"firmware_identity":IDENTITY,"read_only_double_read_confirmed":True,
          "samples":{s:(sounds/(s+".ulaw")).read_bytes() for s in "ABC"},
          "dx7_bass":(sounds/"dx7_bass_bank.bin").read_bytes(),
          "drums":(sounds/"drums.bbd1").read_bytes(),
          "drum_raw":(sounds/"drums_raw_encrypted.bin").read_bytes()}
    backup.validate(data)
    return record,data,manifest

@dataclass(frozen=True)
class Prepared:
    plan:object
    selected:tuple
    song:bytes
    previous_song:bytes
    backup_path:Path
    source_digest:str
    song_change:bool

    def summary(self):
        verify_scope(self.plan,self.selected)
        actual=["sample_"+s for s in self.plan.changed_abc]
        if self.plan.change_dx7:actual.append("dx7_bass")
        if self.plan.drum_plans:actual.append("drums")
        if self.song_change:actual.append("song")
        return {"selected":list(self.selected),"changes":actual,
                "skip_identical":[k for k in self.selected if k not in actual],
                "preserve":[k for k in ORDER if k not in self.selected],
                "drum_pads":list(self.plan.drum_keys),
                "backup":str(self.backup_path),
                "reboot_between_sounds_and_song":self.plan.has_changes,
                "song_pending_after_reboot":self.plan.has_changes and "song" in self.selected,
                "physical_writes_started":False}

def prepare(project,chosen,port,backup_parent,progress=lambda *a:None):
    """Live READ ONLY: durable complete before-restore archive + exact plan."""
    runtime_gate();chosen=selection(chosen)
    parent=Path(backup_parent).expanduser()
    need(parent.is_dir() and not parent.is_symlink(),"choose an existing backup directory")
    # Persistent per-job directory; retains both target sound source and
    # previous-state backup, even if the user cancels or a transfer stops.
    job=Path(tempfile.mkdtemp(prefix="B-Boy Before Restore ",dir=parent))
    try:
        with tempfile.TemporaryDirectory(prefix="bboy-selected-source-") as tmp:
            record,target,manifest=read_source(project,Path(tmp))
            need(manifest["sound_source_identity"]==IDENTITY,"wrong source firmware")
            need(usb.probe_identity(port,port)==IDENTITY,"wrong connected FM821")
            old,bank=song_reader.get_from_device(port,port,
                       lambda a,b:progress("Previous song",a,b))
            live=reader.read_connected(port,port,progress)
            again,again_bank=song_reader.get_from_device(port,port,
                       lambda a,b:progress("Recheck previous song",a,b))
            need(old==again and bank==again_bank,"saved song changed during preflight")
            need(usb.probe_identity(port,port)==IDENTITY,"device identity changed")
            backup.validate(live)
            lib=job/"previous-sounds";lib.mkdir()
            snapshot=backup.save_snapshot(lib,"Before Restore",live)
            old_file=job/"previous-song.bboyproj";full.legacy.save_file(old_file,old)
            recovery=job/"Before Restore.bboyproj"
            full._create(old_file,snapshot,recovery,full.CAPTURE_PROVENANCE)
            # Convert a verified source snapshot into existing B129 format
            # without mixing target and live bytes or changing its audio.
            source_lib=job/"source-profile";source_lib.mkdir()
            folder=profiles.save_snapshot(source_lib,"Project Source",target)
            plan=plan_sounds(folder,port,live,chosen)
            verify_scope(plan,chosen)
            if "song" in chosen:ram.preflight(port,port,record)
            return Prepared(plan,chosen,record,old,recovery,
                            manifest["record_sha256"],"song" in chosen and record!=old)
    except Exception as exc:
        raise RuntimeError("B184 preflight stopped (no device writes); local job "+str(job)+": "+str(exc)) from exc

def execute(prepared,typed,*,confirm,progress=lambda *a:None):
    """Explicit commit, using ONLY existing FM821 write-capable backends.

    Sound writes stop at verified readback and return a reboot checkpoint.
    Never silently send a song before reboot or alter an unchecked song.
    """
    runtime_gate()
    need(isinstance(prepared,Prepared) and typed==CONSENT and callable(confirm),
         "explicit restore consent and physical confirmation required")
    p=prepared.plan;chosen=prepared.selected
    verify_scope(p,chosen)
    _,report=engine._verified_snapshot(p.folder)
    need(report["files"]==p.report["files"],"target sound source changed since preflight")
    full.verify(prepared.backup_path)
    need(sha(prepared.song)==prepared.source_digest,"target song changed")
    need(usb.probe_identity(p.port,p.port)==IDENTITY,"wrong live device")
    # Reconfirm current RAM record; user must not edit/swap after preflight.
    current,_=song_reader.get_from_device(p.port,p.port)
    need(current==prepared.previous_song,"saved song changed since preflight")
    if p.has_changes:
        report=engine.execute(p,engine.PHRASE,progress=progress,confirm=confirm)
        try:
            after=reader.read_connected(p.port,p.port,progress)
            verify_final(p,after)
        except Exception as exc:
            raise RuntimeError("Sound writes completed but full final readback failed; STOP. "
                "Before Restore: "+str(prepared.backup_path)+"; "+str(exc)) from exc
        return {"status":"SOUNDS_VERIFIED_REBOOT_REQUIRED","completed":report["completed"],
                "all_sound_components_readback_verified":True,
                "song_written":False,"song_pending":"song" in chosen,
                "previous_song_may_need_recall_after_reboot":"song" not in chosen,
                "backup":str(prepared.backup_path)}
    if prepared.song_change:
        need("song" in chosen,"unchecked song")
        ram.send_to_device(p.port,p.port,prepared.song,
                           lambda a,b:progress("Song RAM recall",a,b))
        actual,_=song_reader.get_from_device(p.port,p.port)
        need(actual==prepared.song,"song readback differs after recall; STOP, do not retry automatically")
        return {"status":"SONG_RAM_RECALL_VERIFIED","song_written":True,
                "backup":str(prepared.backup_path),"persistent_project_saved":False}
    return {"status":"ALREADY_MATCHES","song_written":False,"physical_writes":0,
            "backup":str(prepared.backup_path)}

@dataclass(frozen=True)
class PreparedSong:
    port:str
    song:bytes
    previous_song:bytes
    backup_path:Path
    source_digest:str
    previous_digest:str
    def summary(self):
        changed=self.song!=self.previous_song
        return {"selected":["song"],"changes":["song"] if changed else [],
                "skip_identical":[] if changed else ["song"],
                "preserve":[k for k in ORDER if k!="song"],
                "backup":str(self.backup_path),"reboot_between_sounds_and_song":False,
                "physical_writes_started":False}

def prepare_song_only(project,port,backup_parent,progress=lambda *a:None):
    """No full sound capture for a RAM-only recall; no sound writer is called."""
    runtime_gate()
    parent=Path(backup_parent).expanduser()
    need(parent.is_dir() and not parent.is_symlink(),"choose existing backup directory")
    with tempfile.TemporaryDirectory(prefix="bboy-song-source-") as tmp:
        record,_,manifest=read_source(project,Path(tmp))
    need(usb.probe_identity(port,port)==IDENTITY,"wrong connected FM821")
    old,_=song_reader.get_from_device(port,port,
                         lambda a,b:progress("Previous song",a,b))
    ram.preflight(port,port,record)
    job=Path(tempfile.mkdtemp(prefix="B-Boy Before Song Restore ",dir=parent))
    dest=job/"Before Restore.bboyproj"
    full.legacy.save_file(dest,old)
    prior,_=full.legacy.open_file(dest)
    need(prior==old,"prior song archive readback differs")
    return PreparedSong(port,record,old,dest,manifest["record_sha256"],sha(old))

def execute_song_only(prepared,typed,progress=lambda *a:None):
    runtime_gate()
    need(isinstance(prepared,PreparedSong) and typed==CONSENT,
         "explicit song recall consent required")
    p=prepared
    prior,_=full.legacy.open_file(p.backup_path)
    need(prior==p.previous_song and sha(prior)==p.previous_digest and
         sha(p.song)==p.source_digest,"source or previous song backup changed")
    need(usb.probe_identity(p.port,p.port)==IDENTITY,"wrong connected FM821")
    current,_=song_reader.get_from_device(p.port,p.port)
    need(current==p.previous_song,"current song changed since preview")
    if p.song==current:
        return {"status":"ALREADY_MATCHES","song_written":False,
                "physical_writes":0,"backup":str(p.backup_path)}
    ram.preflight(p.port,p.port,p.song)
    ram.send_to_device(p.port,p.port,p.song,lambda a,b:progress("Song RAM recall",a,b))
    actual,_=song_reader.get_from_device(p.port,p.port)
    need(actual==p.song,"song readback differs after recall; STOP, do not retry automatically")
    return {"status":"SONG_RAM_RECALL_VERIFIED","song_written":True,
            "backup":str(p.backup_path),"persistent_project_saved":False}
