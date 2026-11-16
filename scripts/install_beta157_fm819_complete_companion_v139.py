#!/usr/bin/env python3
"""B157: full Companion 1.3.9 with exact FM819 firmware and sound restore.

Clones the COMPLETE owner-installed, working 1.3.8 FM818 app. No lab app.
Preserves the prior app, user projects, SHA-verified FM816/FM817/FM818 sound
archives and all existing sample/DX7/Bass/drum/project transports.

NEW LIVE PHYSICAL writes require FM-1_819 and exact B156 FWSC hash;
archived FM816/FM817/FM818 profile metadata is accepted OFFLINE only.
B156 FWSC is embedded in the new app to avoid macOS ~/Documents TCC.
No firmware flash, USB, MIDI or device writes occur in this installer.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import os
from pathlib import Path
import plistlib
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta154_fm818_complete_companion_v138 as prior
import stageaz_fwsc as fw
import stagebe_package as be
import install_beta149_fm817_companion_v135 as b149
import install_beta150_fm817_companion_v136 as b150

SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.9 FM819 Complete.app"
DISPLAY="B-Boy Companion Beta 1.3.9 FM819 Complete"
SUFFIX=".fm819complete139"

OLD_ID="FM-1_818"
NEW_ID="FM-1_819"
OLD_VERSION="FM818"
NEW_VERSION="FM819"
FW_SHA="cbf4b11587cdd7b1f0f5fec336cc38b71ffc33f9dadb2d99447dcc31cc68dec3"
FW_BYTES=699956
NATIVE_SHA="5c6815c8efbb40065f630cf0566c48ea4701f1347b113023473e981938d9e9c7"
NATIVE_BYTES=346000
BANK_SHA="93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db"
FW_NAME="FM819_Beta156_FX_Return_Brighter_Glow_MANUAL_TRIAL_CANDIDATE.fwsc"
ASSET_DIR="fm819_verified"
FW_DEFAULT=(ROOT/"hardware/ac791n/build/beta156_fm819_reviewed_package"/
            ("fwsc-"+FW_SHA)/FW_NAME)
CURRENT_DRUM_RECEIPTS="Beta157_FM819_Drum_Backups"
LEGACY_ARCHIVE_IDS=("FM-1_816","FM-1_817","FM-1_818")
ARCHIVE_SCHEMA="BBOY-FM816-PROFILE-BACKUP-V1"
ARCHIVE_CODEC="FM816-RAW-SAMPLE-ULAW-76800"
TRANSPORT_ABI="BBOY-FM816-EXACT-PAD-0x05"  # protocol unchanged
OLD_FW_NAME=prior.FW_NAME

LIVE=prior.LIVE
EXTRA=(
    "bboy_beta127_workflow.py",
    "bboy_beta126_drum_ui.py",
    "bboy_beta127_drum_ui.py",
    "bboy_beta129_backup_ui.py",
    "bboy_beta130_restore_ui.py",
    "bboy_beta131_portable_ui.py",
    "bboy_beta120_banks.py",
    "bboy_projectui.py",
    "bboy_beta123_bass_ui.py",
    "bboy_beta128b_crate.py",
    "bboy_usb.py",
)
PATCHED=prior.PATCHED
REQUIRED=prior.REQUIRED

class Stop(RuntimeError):
    pass


def need(ok,why):
    if not ok:
        raise Stop("STOP FM819 complete Companion 1.3.9: "+why)


def once(source,old,new,why):
    need(source.count(old)==1,
         "source drift "+why+"; expected one occurrence, found "+
         str(source.count(old)))
    return source.replace(old,new,1)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def runtime(app):
    return prior.runtime(app)


def resource_path(app):
    return runtime(app)/ASSET_DIR/FW_NAME


def verified_firmware(path):
    """Exact uploaded/owner-generated B156 FWSC, never an arbitrary image."""
    p=Path(path).expanduser()
    need(p.is_file() and not p.is_symlink(),
         "B156 reviewed FM819 firmware not found or is a symlink: "+str(p))
    try:
        raw=p.read_bytes()
    except PermissionError as exc:
        raise Stop("macOS denied Terminal reading FM819 firmware at "+
                   str(p)+"; pass an accessible verified copy with --firmware") from exc
    need(len(raw)==FW_BYTES and sha(raw)==FW_SHA,
         "FM819 B156 FWSC length or SHA-256 mismatch")
    _,parts=fw.parse(raw,NEW_ID)
    need(len(parts)==8 and len(parts[0]["raw"])==fw.FLASH,
         "FM819 UFW wrapper geometry does not match reviewed firmware")
    plain=fw.decrypt_flash(parts[0]["raw"])
    app=plain[0x4120:0x4120+NATIVE_BYTES]
    need(len(app)==NATIVE_BYTES and app.count(NEW_ID.encode())==2 and
         app.count(OLD_ID.encode())==0 and
         sha(app.replace(NEW_ID.encode(),b"FM-1_994"))==NATIVE_SHA and
         plain[0x4120+NATIVE_BYTES:0x5A000]==b"\xff"*5968,
         "FM819 source-linked native or protected app gap differs")
    need(sha(plain[0x5A000:0x92000])==BANK_SHA,
         "known-good BBD1 drums not preserved in FM819 FWSC")
    rows=be.section_rows(plain)
    need(fw.crc(plain[be.APP:be.CFG])==rows["app"]["data_crc"] and
         fw.crc(plain[0x4020:be.CFG+be.CFG_LEN])==rows["area"]["data_crc"],
         "FM819 JLFS application or area CRC invalid")
    return raw


def patch_file(name,raw):
    """Retarget active FM818 routes; deliberately preserve archive formats."""
    need(name in PATCHED,"unapproved complete Companion edit: "+name)
    s=raw
    if name=="bboy_beta129_profiles.py":
        s=once(s,'IDENTITY="FM-1_818"','IDENTITY="FM-1_819"',name)
        s=once(s,'info.get("device_identity") in ("FM-1_816","FM-1_817",IDENTITY)',
               'info.get("device_identity") in ("FM-1_816","FM-1_817","FM-1_818",IDENTITY)',name)
        s=once(s,'report.get("firmware_identity") in ("FM-1_816","FM-1_817",IDENTITY)',
               'report.get("firmware_identity") in ("FM-1_816","FM-1_817","FM-1_818",IDENTITY)',name)
        need('SCHEMA="'+ARCHIVE_SCHEMA+'"' in s and
             '"device_identity":IDENTITY' in s and
             'data.get("firmware_identity")==IDENTITY' in s,
             "archive schema, new FM819 backup or device-only validation changed")
    elif name=="bboy_beta130_restore_profile.py":
        s=once(s,'IDENTITY="FM-1_818"','IDENTITY="FM-1_819"',name)
        s=once(s,'PHRASE="RESTORE VERIFIED FM818 PROFILE"',
               'PHRASE="RESTORE VERIFIED FM819 PROFILE"',name)
        s=once(s,'report.get("firmware_identity") in ("FM-1_816","FM-1_817",IDENTITY)',
               'report.get("firmware_identity") in ("FM-1_816","FM-1_817","FM-1_818",IDENTITY)',name)
        s=once(s,'"I ACCEPT FM818 APP FLASH RISK"',
               '"I ACCEPT FM819 APP FLASH RISK"',name)
        need('captured["firmware_identity"]==IDENTITY' in s and
             "current.discover_firmware(" in s and
             "profiles.save_snapshot(" in s and
             "drum_sender(item,plan.port," in s,
             "live FM819 identity, pre-restore backup or actual guarded sender missing")
    elif name=="bboy_beta126_drum_plan.py":
        s=once(s,'IDENTITY="FM-1_818"','IDENTITY="FM-1_819"',name)
        s=once(s,'FWSC_SHA256="'+prior.FW_SHA+'"',
               'FWSC_SHA256="'+FW_SHA+'"',name)
        need('KICK_BBD1_SHA256="'+BANK_SHA+'"' in s and
             'receipt.get("firmware_identity")==IDENTITY' in s and
             'fw.parse(raw,IDENTITY)' in s,
             "pinned BBD1, receipt identity or actual FWSC validation missing")
    elif name=="bboy_beta127_workflow.py":
        # B151 uses this symbol TWICE: definition and auto-discovery
        # tuple. Both must change or an FM818 default can survive.
        need(s.count("VERIFIED_FM818_FWSC")==2,
             "installed workflow's verified FWSC definition/discovery drifted")
        s=s.replace("VERIFIED_FM818_FWSC","VERIFIED_FM819_FWSC")
        s=once(s,"VERIFIED_FM818_SHA256","VERIFIED_FM819_SHA256",name)
        s=once(s,repr(prior.FW_SHA),repr(FW_SHA),name)
        s=once(s,repr(prior.ASSET_DIR),repr(ASSET_DIR),name)
        s=once(s,repr(prior.FW_NAME),repr(FW_NAME),name)
        s=s.replace("Beta154_FM818_Drum_Backups",CURRENT_DRUM_RECEIPTS)
        s=s.replace("verified FM818 firmware not found",
                    "verified FM819 firmware not found")
        need("FIRMWARE_CANDIDATES=(VERIFIED_FM819_FWSC,)" in s and
             "plan.firmware_plain(path)" in s and
             "plan._verified_prior_bank(newest)" in s and
             'REPO_ROOT/"hardware/ac791n/build' not in s and
             CURRENT_DRUM_RECEIPTS in s,
             "automatic FM819 drum discovery, receipt isolation or FWSC SHA guard missing")
    elif name=="bboy_beta126_drum_ui.py":
        s=once(s,repr(prior.ASSET_DIR),repr(ASSET_DIR),name)
        s=once(s,repr(prior.FW_NAME),repr(FW_NAME),name)
        s=s.replace(OLD_ID,NEW_ID).replace(OLD_VERSION,NEW_VERSION)
        need('PHRASE="I ACCEPT FM819 APP FLASH RISK"' in s and
             "plan.firmware_plain(path)" in s and
             "return live.send(current,port,typed," in s and
             repr(ASSET_DIR) in s and repr(FW_NAME) in s,
             "advanced drum UI consent, image, or physical writer route missing")
    elif name=="bboy_beta127_drum_ui.py":
        s=s.replace(OLD_ID,NEW_ID).replace(OLD_VERSION,NEW_VERSION)
        need('WRITER_CONSENT="I ACCEPT FM819 APP FLASH RISK"' in s and
             "workflow.prepare_wav(" in s and
             "return live.send(transition,port,WRITER_CONSENT," in s,
             "normal drum UI or physical transfer consent mismatch")
    elif name=="beta126_drum_swap.py":
        s=s.replace(OLD_ID,NEW_ID)
        s=once(s,'typed=="I ACCEPT FM818 APP FLASH RISK"',
               'typed=="I ACCEPT FM819 APP FLASH RISK"',name)
        s=s.replace("Beta154_FM818_Drum_Backups",CURRENT_DRUM_RECEIPTS)
        need('IDENTITY="FM-1_819"' in s and
             "source_reads" in s and "readback_verified" in s and
             CURRENT_DRUM_RECEIPTS in s,
             "drum NOR writer no longer pinned to FM819/physical readback")
    elif name=="bboy_beta131_portable_ui.py":
        s=s.replace(OLD_ID,NEW_ID).replace(OLD_VERSION,NEW_VERSION)
        need('firmware_identity="FM-1_819"' in s and
             'firmware_sha256=pinned.FWSC_SHA256' in s and
             'transport_abi="'+TRANSPORT_ABI+'"' in s and
             "portable.plan_portable_target(" in s,
             "portable target or firmware-specific capability selection drift")
    elif name=="bboy_beta128b_crate.py":
        s=s.replace("Companion 1.3.8","Companion 1.3.9")
        s=s.replace("Companion 1.3.7","Companion 1.3.9")
        need("import bboy_beta132_quick_ui as recovery" in s or
             "import bboy_beta131_portable_ui as recovery" in s or
             "import bboy_beta130_restore_ui as recovery" in s,
             "full Restore Sounds/Quick Compare navigation removed")
    elif name in ("bboy_beta129_backup_ui.py","bboy_beta130_restore_ui.py",
                  "bboy_beta120_banks.py","bboy_projectui.py",
                  "bboy_beta123_bass_ui.py","bboy_usb.py"):
        # Only CURRENT firmware texts. Never modify filenames, project
        # protocols, archive codecs or inherited Tk-threading helpers.
        s=s.replace(OLD_ID,NEW_ID).replace(OLD_VERSION,NEW_VERSION)
        if name=="bboy_beta120_banks.py":
            need('FM-1_818' not in s and
                 "def restore_abc_batch_archive(" in s and
                 "def send_sample(" in s and "def send_dx7(" in s and
                 "self.events.put((\"ports\", ports))" in s,
                 "bank-transfer GUI lost ABC batch, DX7 or background MIDI")
        if name=="bboy_projectui.py":
            need("fm816_ram_restore.send_to_device(" in s and
                 "future_project_backup.get_from_device(" in s and
                 'self.queue.put(("ports",ports))' in s,
                 "FM819 BBP1 project RAM send/backup or background MIDI changed")
        if name=="bboy_usb.py":
            need("_PORT_SCAN_LOCK=threading.Lock()" in s and
                 "def list_ports()->MidiPorts:" in s,
                 "shared CoreMIDI worker thread lock missing")
    elif name in LIVE:
        # All other *physical* clients were exact-live-ID pinned in the
        # last complete Companion. No broad bypass of their device probe.
        need(OLD_ID in s,"expected exact FM818 live identity missing in "+name)
        s=s.replace(OLD_ID,NEW_ID)
    else:
        raise Stop("unmapped complete Companion route: "+name)

    ast.parse(s,filename=name)
    need(s!=raw or name in ("bboy_beta123_bass_ui.py",
                           "bboy_beta128b_crate.py","bboy_usb.py"),
         "active firmware compatibility patch did not change "+name)
    return s


def audit_runtime(folder,patched=None):
    """Audit every installed module, *then* all real FM819 live routes."""
    folder=Path(folder)
    need(folder.is_dir() and not folder.is_symlink(),
         "complete app runtime missing or unsafe")
    paths=sorted(folder.glob("*.py"))
    need(len(paths)>=40,"incomplete Companion: fewer than 40 runtime modules")
    missing=[n for n in REQUIRED if not (folder/n).is_file()]
    need(not missing,"full Companion feature modules missing: "+str(missing[:10]))
    for path in paths:
        need(path.is_file() and not path.is_symlink(),
             "symlink or invalid Python runtime module: "+path.name)
        src=(patched or {}).get(path.name)
        if src is None:src=path.read_text(encoding="utf-8")
        ast.parse(src,filename=path.name)
    def source(name):
        return (patched or {}).get(name,(folder/name).read_text(encoding="utf-8"))
    for name in LIVE:
        text=source(name)
        need(NEW_ID in text,"live FM819 identity absent in "+name)
        need('IDENTITY="FM-1_818"' not in text and
             "IDENTITY='FM-1_818'" not in text and
             "SUPPORTED_WRITE_IDENTITY=\"FM-1_818\"" not in text and
             'IDENTITY="FM-1_816"' not in text and
             "IDENTITY='FM-1_816'" not in text,
             "unsafe obsolete physical write identity in "+name)
    profiles=source("bboy_beta129_profiles.py")
    restore=source("bboy_beta130_restore_profile.py")
    for marker in (
        'info.get("device_identity") in ("FM-1_816","FM-1_817","FM-1_818",IDENTITY)',
        'report.get("firmware_identity") in ("FM-1_816","FM-1_817","FM-1_818",IDENTITY)',
        'SCHEMA="'+ARCHIVE_SCHEMA+'"',
        '"device_identity":IDENTITY',
        'data.get("firmware_identity")==IDENTITY',
    ):
        need(marker in profiles,"FM816/FM817/FM818 verified backup support lost: "+marker)
    need('report.get("firmware_identity") in ("FM-1_816","FM-1_817","FM-1_818",IDENTITY)' in restore and
         'captured["firmware_identity"]==IDENTITY' in restore and
         'PHRASE="RESTORE VERIFIED FM819 PROFILE"' in restore and
         'profiles.save_snapshot(' in restore,
         "historical restore reader vs live FM819 and Before Restore validation missing")
    planner=source("bboy_beta126_drum_plan.py")
    work=source("bboy_beta127_workflow.py")
    need('FWSC_SHA256="'+FW_SHA+'"' in planner and
         'KICK_BBD1_SHA256="'+BANK_SHA+'"' in planner and
         "FIRMWARE_CANDIDATES=(VERIFIED_FM819_FWSC,)" in work and
         "VERIFIED_FM819_SHA256="+repr(FW_SHA) in work and
         repr(ASSET_DIR) in work and repr(FW_NAME) in work and
         CURRENT_DRUM_RECEIPTS in work,
         "full FM819 drum SHA, bundled firmware or isolated receipt source missing")
    need('typed=="I ACCEPT FM819 APP FLASH RISK"' in
         source("beta126_drum_swap.py") and
         'WRITER_CONSENT="I ACCEPT FM819 APP FLASH RISK"' in
         source("bboy_beta127_drum_ui.py") and
         'PHRASE="I ACCEPT FM819 APP FLASH RISK"' in
         source("bboy_beta126_drum_ui.py"),
         "FM819 drum sender/UI consent mismatch")
    need("fm816_ram_restore.send_to_device(" in
         source("bboy_projectui.py") and
         "future_project_backup.get_from_device(" in
         source("bboy_projectui.py") and
         'self.queue.put(("ports",ports))' in
         source("bboy_projectui.py"),
         "complete Project Sync read, FM819 RAM send or Tk worker missing")
    ram=source("bboy_beta143_fm816_ram_restore.py")
    need('SUPPORTED_WRITE_IDENTITY="FM-1_819"' in ram and
         "sync.parse_bbp1(record)" in ram and
         "sync._upload(" in ram and
         "trusted_identity(input_name,output_name)" in ram,
         "RAM project writer lost validated BBP1 parser or gated upload")
    banks=source("bboy_beta120_banks.py")
    need("def restore_abc_batch_archive(" in banks and
         "BBOY_ABC_BATCH_RESTORE_V1" in banks and
         "def send_sample(" in banks and "def send_dx7(" in banks and
         "FM-1_818" not in banks,
         "full ABC batch/DX7/Bank Transfer FM819 screen unavailable")
    need("_PORT_SCAN_LOCK=threading.Lock()" in source("bboy_usb.py") and
         "self.events.put((\"ports\", ports))" in banks,
         "Tk-safe serial CoreMIDI refresh lost")
    need(ARCHIVE_CODEC in source("bboy_beta131_portable_profile.py") and
         'transport_abi="'+TRANSPORT_ABI+'"' in
         source("bboy_beta131_portable_ui.py") and
         'firmware_identity="FM-1_819"' in
         source("bboy_beta131_portable_ui.py"),
         "historical portable codec or new FM819 capability preview broken")
    need("bass.prepare_patch(" in source("bboy_beta123_bass_ui.py") and
         "physical writes require FM819 and HOME+SELECT." in
         source("bboy_beta123_bass_ui.py"),
         "Bass UI wrongly tied to previous firmware")
    return {"full_python_modules_ast_checked":len(paths),
            "live_transfer_modules":len(LIVE),
            "complete_companion_features":
                "A/B/C, 3-slot batch, DX7+Bass, 16 drums, full restore, "
                "Quick Compare, portable, Projects, audio editor, recorder",
            "historical_sound_library_IDs":list(LEGACY_ARCHIVE_IDS),
            "current_physical_identity":NEW_ID,
            "current_drum_fwsc_sha256":FW_SHA,
            "firmware_flashed":False,
            "device_accessed":False}


def prepare_modules(folder):
    changes={}
    errors=[]
    for name in PATCHED:
        p=folder/name
        try:
            need(p.is_file() and not p.is_symlink(),
                 "full Companion module missing or symlink: "+name)
            changes[name]=patch_file(name,p.read_text(encoding="utf-8"))
        except (Stop,OSError,ValueError,SyntaxError,UnicodeError) as exc:
            errors.append(name+": "+str(exc).replace("\n"," ")[:230])
    need(not errors,"installed 1.3.8 compatibility mismatches ("+
         str(len(errors))+"):\n  - "+"\n  - ".join(errors))
    return changes


def inspect(source=SOURCE,dest=DEST,firmware=FW_DEFAULT):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and source!=dest,
         "installed complete Companion 1.3.8 missing/unsafe")
    need(dest.suffix==".app" and dest.parent.is_dir() and
         not dest.parent.is_symlink() and not dest.is_symlink(),
         "new 1.3.9 app location unsafe")
    meta=plistlib.loads((source/"Contents/Info.plist").read_bytes())
    need(meta.get("CFBundleName")==prior.DISPLAY and
         meta.get("CFBundleDisplayName")==prior.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(prior.SUFFIX),
         "source must be complete installed 1.3.8 FM818, not older/partial lab")
    exe=meta.get("CFBundleExecutable")
    need(type(exe) is str and bool(exe) and
         (source/"Contents/MacOS"/exe).is_file(),
         "full Companion native launcher not found")
    rt=runtime(source)
    old=prior.audit_runtime(rt)
    need(old["current_physical_identity"]==OLD_ID and
         old["historical_sound_library_IDs"]==["FM-1_816","FM-1_817"] and
         old["current_drum_fwsc_sha256"]==prior.FW_SHA,
         "installed complete 1.3.8 full-runtime FM818 audit failed")
    asset=prior.resource_path(source)
    need(asset.is_file() and not asset.is_symlink() and
         len(asset.read_bytes())==prior.FW_BYTES and
         sha(asset.read_bytes())==prior.FW_SHA,
         "full 1.3.8 lacks its verified original B153 firmware resource")
    changes=prepare_modules(rt)
    report=audit_runtime(rt,changes)
    raw=verified_firmware(firmware)
    return source,dest,meta,changes,raw,report


def verify(source,dest,meta,changes,firmware):
    source,dest=Path(source),Path(dest)
    need(dest.is_dir() and not dest.is_symlink(),
         "1.3.9 complete app missing")
    fresh=plistlib.loads((dest/"Contents/Info.plist").read_bytes())
    need(fresh.get("CFBundleName")==DISPLAY and
         fresh.get("CFBundleDisplayName")==DISPLAY and
         fresh.get("CFBundleExecutable")==meta.get("CFBundleExecutable") and
         fresh.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX,
         "new app identity/native launcher changed")
    oldrt,newrt=runtime(source),runtime(dest)
    for name,code in changes.items():
        target=newrt/name
        need(target.is_file() and not target.is_symlink() and
             target.read_text(encoding="utf-8")==code,
             "installed FM819 runtime patch differs: "+name)
    before={p.name:p.read_bytes() for p in oldrt.iterdir()
            if p.is_file() and not p.is_symlink() and p.name not in PATCHED}
    after={p.name:p.read_bytes() for p in newrt.iterdir()
           if p.is_file() and not p.is_symlink() and p.name not in PATCHED}
    need(before==after,
         "unmodified Companion runtime module byte content changed")
    oldasset=prior.resource_path(source)
    originalasset=prior.resource_path(dest)
    need(originalasset.is_file() and not originalasset.is_symlink() and
         originalasset.read_bytes()==oldasset.read_bytes(),
         "retained original FM818 firmware rollback resource changed")
    # Preserve the older known-good FM817 reference too: it remains
    # available in the inherited COMPLETE app, but never becomes
    # the current FM819 auto-discovery target.
    older=prior.prior.resource_path(source)
    oldercopy=prior.prior.resource_path(dest)
    need(older.is_file() and not older.is_symlink() and
         oldercopy.is_file() and not oldercopy.is_symlink() and
         oldercopy.read_bytes()==older.read_bytes() and
         sha(older.read_bytes())==prior.prior.FW_SHA,
         "retained original FM817 firmware reference changed")
    asset=resource_path(dest)
    need(asset.is_file() and not asset.is_symlink() and
         not asset.parent.is_symlink() and
         len(asset.read_bytes())==FW_BYTES and
         sha(asset.read_bytes())==FW_SHA and
         asset.read_bytes()==firmware,
         "new app-bundled exact FM819 FWSC differs from independently verified")
    need((dest/"Contents/MacOS"/fresh["CFBundleExecutable"]).is_file(),
         "full Companion native executable missing")
    return audit_runtime(newrt)


def install(source,dest,meta,changes,firmware):
    need(not dest.exists() and not dest.is_symlink(),
         "1.3.9 already exists; never overwrite any installed Companion")
    tmp=Path(tempfile.mkdtemp(prefix=".bboy-fm818-complete138-",dir=dest.parent))
    staged=tmp/dest.name
    try:
        shutil.copytree(source,staged,symlinks=True)
        rt=runtime(staged)
        for name,code in changes.items():
            with (rt/name).open("w",encoding="utf-8") as f:
                f.write(code);f.flush();os.fsync(f.fileno())
        asset=resource_path(staged)
        asset.parent.mkdir(mode=0o755)
        with asset.open("xb") as f:
            f.write(firmware);f.flush();os.fsync(f.fileno())
        updated=dict(meta)
        updated["CFBundleName"]=updated["CFBundleDisplayName"]=DISPLAY
        updated["CFBundleIdentifier"]+=SUFFIX
        with (staged/"Contents/Info.plist").open("wb") as f:
            plistlib.dump(updated,f)
        # Reuse the owner-tested 1.3.8 native-host signing function,
        # after modifying app resources, not before.
        prior.prior.prior.prior.prior.previous.previous.prior.previous.previous.prior.base.codesign(staged)
        verify(source,staged,meta,changes,firmware)
        need(not dest.exists() and not dest.is_symlink(),
             "new 1.3.9 app appeared during staging; refuse overwrite")
        os.rename(staged,dest)
    finally:
        shutil.rmtree(tmp,ignore_errors=True)
    return dest


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check",action="store_true")
    modes.add_argument("--install",action="store_true")
    parser.add_argument("--firmware",type=Path,default=FW_DEFAULT,
                        help="exact SHA-pinned B156 FM819 .fwsc (not ZIP)")
    parser.add_argument("--source-app",type=Path,default=SOURCE)
    parser.add_argument("--destination-app",type=Path,default=DEST)
    args=parser.parse_args(argv)
    try:
        fw_input=args.firmware
        if args.check and args.firmware==FW_DEFAULT and args.destination_app.is_dir():
            fw_input=resource_path(args.destination_app)
        src,dst,meta,changes,firmware,report=inspect(
            args.source_app,args.destination_app,fw_input)
        if args.install:
            install(src,dst,meta,changes,firmware)
            print("PASS: complete FM819 Companion 1.3.9 separately installed:",dst)
        elif dst.exists():
            report=verify(src,dst,meta,changes,firmware)
            print("PASS: complete installed 1.3.9 and bundled FM819 FWSC verified")
        else:
            print("PASS: complete FM818 1.3.8 source + FM819 1.3.9 compatibility PRECHECK")
        print("SOURCE PYTHON MODULES AST-AUDITED:",report["full_python_modules_ast_checked"])
        print("LIVE WRITE MODULES PINNED TO FM-1_819:",report["live_transfer_modules"])
        print("HISTORICAL LIBRARIES ACCEPTED: FM-1_816, FM-1_817, FM-1_818 and FM-1_819")
        print("EXACT FM819 FWSC SHA256:",FW_SHA)
        print("COMPLETE APP:",report["complete_companion_features"])
        print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO HARDWARE FLASH")
        return 0
    except (Stop,OSError,PermissionError,KeyError,ImportError,ValueError,
            RuntimeError,SyntaxError) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
