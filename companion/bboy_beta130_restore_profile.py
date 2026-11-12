"""FM816 COMPLETE PROFILE RESTORE: pinned, preflighted, auditable controller.

The user's B-BOY profile snapshot is read-only and SHA-verified first.
Actual A/B/C, DX7+Bass and ALL 56 drum sectors are independently
double-read from the CONNECTED FM816. Only changed banks are written.

Before the first physical write, take another complete real, verified
physical "Before Restore" snapshot in the user's own library. Each
destructive sample, bank and selected drum pad transfer uses the EXISTING
guarded sender with physical HOME+SELECT per transaction, original NOR
backup, CRC, post-write physical readback. On any error, STOP with exact
completed components; never continue a partially completed batch.

Drum bank restore: the current full physical BN25 bank is mounted into
the independently SHA-pinned FM816 FWSC app image and validated against
the original JLFS app+area CRCs. All needed SINGLE-PAD transitions are
constructed OFFLINE before BEGIN. No arbitrary raw BBD1 upload, flash
geometry changes, title-only rewrite or unknown firmware permitted.

WARNING: FM816 multi-sector app-tail drum writes remain NON-ATOMIC and
power-loss recovery has not been independently proven. This code NEVER
executes M-UPGRADE or FLASHES firmware and cannot promise recovery from
a corrupted boot image.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from contextlib import contextmanager
import tempfile
import os
import hashlib

import bboy_beta129_profiles as profiles
import bboy_beta127_workflow as current
import bboy_beta126_drum_plan as drum_plan
import bboy_beta126_drum_wire as wire
import bboy_beta124_drum_bank as drum_kit
import beta125_crc_neutral_drum as neutral
import stageaz_fwsc as fw
import stagebe_package as pkg
import bboy_beta130_fm816_sample_restore as abc816
import bboy_beta130_fm816_dx7_restore as dx816
import beta126_drum_swap as drum_writer

IDENTITY="FM-1_816"
PHRASE="RESTORE VERIFIED FM816 PROFILE"
BEFORE_RESTORE_PROFILE="Before Restore"
class Stop(RuntimeError):pass
def need(condition,message):
    if not condition:raise Stop("STOP FM816 profile restore: "+message)
def sha(raw):return hashlib.sha256(raw).hexdigest()

@dataclass(frozen=True)
class RestorePlan:
    folder:Path
    port:str
    report:dict
    current_capture:dict
    original_bank_sha256:str
    target_bank_sha256:str
    changed_abc:tuple[str,...]
    change_dx7:bool
    drum_plans:tuple[wire.DrumTransition,...]
    firmware:Path|None

    @property
    def drum_keys(self)->tuple[int,...]:
        return tuple(p.key for p in self.drum_plans)

    @property
    def has_changes(self)->bool:
        return bool(self.changed_abc or self.change_dx7 or self.drum_plans)

    def describe(self):
        return {
            "snapshot":str(self.folder),
            "firmware_identity":IDENTITY,
            "sample_slots_to_restore":list(self.changed_abc),
            "dx7_bass_bank_to_restore":self.change_dx7,
            "physical_drum_keys_to_restore":list(self.drum_keys),
            "current_drum_sha256":self.original_bank_sha256,
            "saved_drum_sha256":self.target_bank_sha256,
            "firmware_geometry_approved":self.firmware is not None or not self.drum_plans,
            "planned_operations":len(self.changed_abc)+int(self.change_dx7)+len(self.drum_plans),
            "pre_restore_physical_full_backup_required":True,
            "physical_home_select_confirmation_per_changed_bank":True,
            "power_loss_atomic":False,
            "device_modified":False,
        }

def _verified_snapshot(folder):
    path=Path(folder).expanduser()
    report=profiles.verify_snapshot(path)
    need(report.get("firmware_identity")==IDENTITY,
         "saved profile is not from exact FM816")
    need(report.get("full_four_bank_archive_ready") is True,
         "profile lacks a complete A/B/C + DX7/Bass backup; "
         "partial banks cannot be restored automatically")
    need(report.get("all_present_banks_double_read") is True and
         report.get("hardware_modified") is False,
         "snapshot was not a verified physical double-read backup")
    need(path.is_dir() and not path.is_symlink(),
         "verified profile snapshot folder missing")
    return path,report

def _verify_pinned_fwsc_current_bank(plain,bank):
    need(len(plain)==fw.FLASH and len(bank)==wire.SIZE,
         "FM816 app or physical drum bank size does not match pinned geometry")
    mounted=plain[:wire.BASE]+bank+plain[wire.END:]
    rows=pkg.section_rows(plain)
    need(fw.crc(mounted[pkg.APP:pkg.CFG])==rows["app"]["data_crc"] and
         fw.crc(mounted[0x4020:pkg.CFG+pkg.CFG_LEN])==
         rows["area"]["data_crc"],
         "connected physical BBD1/BN25 no longer matches immutable FM816 JLFS "
         "app+area CRCs; no safe drum restore from this firmware")
    neutral.inspect_compatible(bank)
    return mounted

def prepare_from_capture(folder,port,captured,firmware=None):
    """OFFLINE ONLY: no device writes. Precompute EVERY pad update first."""
    folder,report=_verified_snapshot(folder)
    need(type(port) is str and bool(port.strip()),
         "select an exact connected FM-1 port")
    live_kit=profiles.validate_snapshot(captured)  # real raw NOR -> BN25
    need(captured["firmware_identity"]==IDENTITY,
         "connected instrument is not exact FM816")
    saved=drum_kit.Kit.load(folder/"drums.bbdk")
    need(saved.samples==profiles.current.kit_from_bank(
         (folder/"drums.bbd1").read_bytes()).samples and
         saved.names==profiles.current.kit_from_bank(
         (folder/"drums.bbd1").read_bytes()).names,
         "saved editable drums mismatch physical snapshot BBD1")
    target_samples={}
    change_abc=[]
    for slot in "ABC":
        p=folder/(slot+".ulaw")
        need(p.is_file() and not p.is_symlink(),
             "full verified profile missing Sample "+slot)
        data=p.read_bytes()  # independently SHA checked by verify_snapshot
        need(len(data)==76800,"saved Sample "+slot+" length differs")
        target_samples[slot]=data
        if data!=captured["samples"][slot]:
            change_abc.append(slot)
    target_dx=(folder/"dx7_bass_bank.bin").read_bytes()
    need(len(target_dx)==8192,"saved DX7+Bass bank length differs")
    change_dx=target_dx!=captured["dx7_bass"]

    keys=[]
    for key in range(1,17):
        voice=drum_kit.KEY_TO_VOICE[key-1]
        sound_change=live_kit.samples[voice]!=saved.samples[voice]
        name_change=live_kit.names[voice]!=saved.names[voice]
        if not sound_change and name_change:
            raise Stop("Pad %02d differs by LABEL ONLY; the guarded FM816 "
                       "one-pad physical writer requires changed audio. "
                       "No destructive restore is allowed for this profile."%key)
        if sound_change:keys.append(key)

    firmware_path=None
    plans=[]
    if keys:
        # Never accept a merely similar FM816 version. Exact SHA-pinned
        # parent FWSC + physical JLFS CRC16 must match the running bank.
        firmware_path=current.discover_firmware(firmware)
        plain=drum_plan.firmware_plain(firmware_path)
        mounted=_verify_pinned_fwsc_current_bank(plain,captured["drums"])
        evolving=live_kit
        for key in keys:
            voice=drum_kit.KEY_TO_VOICE[key-1]
            evolving=evolving.replace_key(
                key,saved.samples[voice],saved.names[voice])
            step=wire.build_transition(mounted,evolving,key)
            need(step.key==key and step.old_bank==mounted[wire.BASE:wire.END] and
                 step.proof.get("crc16_unchanged") is True and
                 all(wire.allowed(key,s.index) for s in step.modified) and
                 [s.index for s in step.modified[-2:]]==[0,1],
                 "restore plan changed unrelated drum sectors or firmware CRC")
            plans.append(step)
            mounted=mounted[:wire.BASE]+step.new_bank+mounted[wire.END:]
            # Every intermediate step must remain a boot-valid
            # CRC-neutral app image, not just the final bank.
            _verify_pinned_fwsc_current_bank(plain,step.new_bank)
        final=current.kit_from_bank(mounted[wire.BASE:wire.END])
        need(final.samples==saved.samples and final.names==saved.names,
             "planned final 16-drum kit differs from selected profile")
    return RestorePlan(
        folder=folder,port=port,report=report,current_capture=captured,
        original_bank_sha256=sha(captured["drums"]),
        target_bank_sha256=sha((folder/"drums.bbd1").read_bytes()),
        changed_abc=tuple(change_abc),change_dx7=change_dx,
        drum_plans=tuple(plans),firmware=firmware_path)

def preview_connected(folder,port,progress=None,firmware=None):
    """The only physical operations are actual bank READs, done twice."""
    folder,_=_verified_snapshot(folder)  # no USB if snapshot damaged
    captured=profiles.read_connected(port,progress=progress)
    return prepare_from_capture(folder,port,captured,firmware)

def _pre_restore_library(folder):
    path,initialized,selected,create=profiles.resolve_backup_selection(folder)
    need(initialized and not create and path.is_dir(),
         "profile snapshot is outside a valid existing backup library")
    return path

@contextmanager
def _staged_verified_source(folder,filename,expected_digest,root):
    """Use a NEW local immutable-ish copy for each write-capable sender.

    Never hand the physical writer a mutable user profile filename.
    Exact selected profile SHA is checked before copying and reread.
    No original backup is overwritten. Temp copy removed on exit.
    """
    need(filename in ("A.ulaw","B.ulaw","C.ulaw","dx7_bass_bank.bin"),
         "unrecognised physical restore source")
    original=folder/filename
    need(original.is_file() and not original.is_symlink(),
         "original selected profile file missing or symlinked")
    raw=original.read_bytes()
    need(sha(raw)==expected_digest,
         "source changed after profile preview: "+filename)
    with tempfile.TemporaryDirectory(prefix=".bboy-restore-source-",dir=root) as scratch:
        copied=Path(scratch)/filename
        with copied.open("xb") as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        need(copied.read_bytes()==raw and sha(copied.read_bytes())==expected_digest,
             "local staged restore source failed verification: "+filename)
        yield copied

def execute(plan,typed,*,progress=None,confirm=None,
            sample_sender=None,dx_sender=None,drum_sender=None,
            before_restore_profile=BEFORE_RESTORE_PROFILE):
    """Explicit user-opt-in RESTORE. Never called merely by preview.

    Three independent physical firmware services, each with its
    original protective confirmations and readbacks. No auto retry
    after a partial write. Completed banks named in STOP on failure.
    """
    need(isinstance(plan,RestorePlan) and plan.port and
         typed==PHRASE,"exact user restore consent is required")
    need(callable(confirm),"physical HOME+SELECT confirmation is required")
    folder,report=_verified_snapshot(plan.folder)
    need(report["files"]==plan.report["files"],
         "profile source files changed since preview")
    need(profiles.validate_snapshot(plan.current_capture).samples,
         "not a complete before-restore physical snapshot")
    need(sha(plan.current_capture["drums"])==plan.original_bank_sha256,
         "current physical bank source drifted")
    need(plan.drum_keys==tuple(s.key for s in plan.drum_plans),
         "drum target mismatch")
    if not plan.has_changes:
        return {"result":"ALREADY_MATCHES","changed":False,
                "snapshot":str(folder),"physical_writes":0,
                "before_restore_backup":None}
    need(not plan.drum_plans or
         (plan.firmware is not None and
          drum_plan.firmware_plain(plan.firmware)),
         "physical drum restore requires exact audited FM816 FWSC")
    # Make immutable real previous-state backup BEFORE any BEGIN.
    # On full USB failure or a damaged profile: no sound is modified.
    root=_pre_restore_library(folder)
    before=profiles.save_snapshot(root,
              profiles.profile_name(before_restore_profile),
              plan.current_capture)
    need(profiles.verify_snapshot(before)["firmware_identity"]==IDENTITY,
         "before-restore current sound backup failed local verification")
    if progress:progress("Current FM-1 sounds backed up",0,len(plan.changed_abc)+int(plan.change_dx7)+len(plan.drum_plans))
    if sample_sender is None:sample_sender=abc816.send
    if dx_sender is None:dx_sender=dx816.send
    if drum_sender is None:drum_sender=drum_writer.send
    need(callable(sample_sender) and callable(dx_sender) and callable(drum_sender),
         "one or more guarded physical senders missing")
    done=[]
    total=len(plan.changed_abc)+int(plan.change_dx7)+len(plan.drum_plans)
    try:
        for slot in plan.changed_abc:
            # Additional exact local hash at time of send, in case source
            # was modified between devices' two independent transactions.
            _verified_snapshot(folder)
            if progress:progress("Restoring Sample "+slot,len(done),total)
            with _staged_verified_source(
                  folder,slot+".ulaw",
                  plan.report["files"][slot+".ulaw"]["sha256"],root) as source:
                result=sample_sender(slot,source,plan.port,
                   "backup-replace","BACK UP AND REPLACE "+slot,
                   progress=progress,begin_confirm=confirm)
                need(isinstance(result,dict) and
                     result.get("slot")==slot and
                     result.get("sha256")==plan.report["files"][slot+".ulaw"]["sha256"] and
                     result.get("readback_verified") is True,
                     "physical sample "+slot+" readback did not match source")
            done.append("Sample "+slot)
        if plan.change_dx7:
            _verified_snapshot(folder)
            if progress:progress("Restoring DX7 + Bass",len(done),total)
            with _staged_verified_source(
                  folder,"dx7_bass_bank.bin",
                  plan.report["files"]["dx7_bass_bank.bin"]["sha256"],root) as source:
                receipt=dx_sender(source,plan.port,
                     "REPLACE DX7 BANK",progress=progress,confirm=confirm)
                need(isinstance(receipt,dict) and
                     receipt.get("result")=="DX7_BANK_BYTE_EXACT_VERIFIED" and
                     receipt.get("firmware")==IDENTITY and
                     receipt.get("sha256")==plan.report["files"]["dx7_bass_bank.bin"]["sha256"],
                     "physical DX7+Bass readback not verified")
            done.append("DX7 + Bass")
        for item in plan.drum_plans:
            _verified_snapshot(folder)
            if progress:progress("Restoring Drum %02d"%item.key,len(done),total)
            final_dir,receipt=drum_sender(item,plan.port,
                 "I ACCEPT FM816 APP FLASH RISK",progress=progress,
                 confirm=confirm,source_reads=2)
            need(isinstance(receipt,dict) and
                 receipt.get("firmware_identity")==IDENTITY and
                 receipt.get("physical_key")==item.key and
                 receipt.get("new_bbd1_sha256")==sha(item.new_bank) and
                 receipt.get("all_changed_raw_sectors_readback_verified") is True,
                 "physical Drum %02d readback not verified"%item.key)
            done.append("Drum %02d"%item.key)
            if progress:progress("Drum %02d readback verified"%item.key,len(done),total)
    except Exception as exc:
        raise Stop("PARTIAL RESTORE STOPPED: "+
                   ", ".join(done or ["no sound bank completed"])+
                   "; original sounds backed up at "+str(before)+
                   ". Do not assume any remaining bank changed. "
                   "Avoid automatic retry after an interrupted drum write. "+
                   str(exc)) from exc
    return {
       "result":"PROFILE_COMPONENTS_PHYSICALLY_READBACK_VERIFIED",
       "snapshot":str(folder),"completed":done,"completed_count":len(done),
       "changed":True,"physical_writes":len(done),
       "before_restore_backup":str(before),
       "reboot_required":True,
       "drum_final_bank_sha256":sha(plan.drum_plans[-1].new_bank)
            if plan.drum_plans else plan.original_bank_sha256,
       "not_power_loss_atomic":True,
    }
