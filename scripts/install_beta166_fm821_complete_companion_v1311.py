#!/usr/bin/env python3
"""B166: separately install the COMPLETE B-Boy Companion 1.3.11 for FM821.

Clones only the owner's already installed, full FM820 1.3.10 app.
Preserves exact FM817/818/819/820 firmware resources and offline
FM816-820 archive readers, retargets LIVE physical writers to ONLY
FM-1_821, preserves 3-bank A/B/C, DX7/Bass, 16 drums, Projects and
Quick Compare, and bundles only the SHA-pinned B165 reviewed FWSC.

The B165 FWSC is REVIEW ONLY and is never flashed by this installer.
No USB/MIDI/NOR/M-UPGRADE/device call; an app install is NOT consent
to install or write FM821 firmware on the hardware.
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
import install_beta160_fm820_complete_companion_v1310 as prior
import beta165_fm821_reviewed_package as b165
import stageaz_fwsc as fw
import stagebe_package as be

SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.11 FM821 Complete.app"
DISPLAY="B-Boy Companion Beta 1.3.11 FM821 Complete"
SUFFIX=".fm821complete1311"
OLD_ID="FM-1_820"
NEW_ID="FM-1_821"
OLD_VERSION="FM820"
NEW_VERSION="FM821"
FW_SHA=b165.NEW_FWSC_SHA
FW_BYTES=b165.FWSC_LEN
NATIVE_SHA=b165.NEW_NATIVE_SHA
NATIVE_BYTES=b165.NEW_NATIVE_LEN
GAP=b165.GAP
BANK_SHA=b165.BBD1_SHA
FW_NAME=b165.TRIAL_NAME
ASSET_DIR="fm821_verified"
FW_DEFAULT=b165.DEST/("fwsc-"+FW_SHA)/FW_NAME
CURRENT_DRUM_RECEIPTS="Beta166_FM821_Drum_Backups"
LEGACY_ARCHIVE_IDS=("FM-1_816","FM-1_817","FM-1_818","FM-1_819","FM-1_820")
ARCHIVE_SCHEMA=prior.ARCHIVE_SCHEMA
ARCHIVE_CODEC=prior.ARCHIVE_CODEC
TRANSPORT_ABI=prior.TRANSPORT_ABI
LIVE=prior.LIVE
PATCHED=prior.PATCHED
REQUIRED=prior.REQUIRED
RETAINED_STAGES=(prior,prior.prior,prior.prior.prior,prior.prior.prior.prior)

class Stop(RuntimeError):pass

def need(ok,why):
    if not ok:raise Stop("STOP FM821 complete Companion 1.3.11: "+why)

def once(text,old,new,why):
    need(text.count(old)==1,
         "source drift "+why+"; expected one anchor, got "+str(text.count(old)))
    return text.replace(old,new,1)

def sha(data):return hashlib.sha256(data).hexdigest()

def runtime(app):
    return prior.runtime(app)

def resource_path(app):
    return runtime(app)/ASSET_DIR/FW_NAME

def verified_firmware(path):
    """Independent complete UFW/native/JLFS/BBD1 audit, not trust in label."""
    path=Path(path).expanduser()
    need(path.is_file() and not path.is_symlink(),
         "exact B165 FM821 FWSC missing or symlinked: "+str(path))
    raw=path.read_bytes()
    need(len(raw)==FW_BYTES and sha(raw)==FW_SHA,
         "FM821 FWSC size or SHA-256 differs from independent B165")
    _,parts=fw.parse(raw,NEW_ID)
    need(len(parts)==8 and len(parts[0]["raw"])==fw.FLASH,
         "reviewed FM821 UFW geometry/identity changed")
    plain=fw.decrypt_flash(parts[0]["raw"])
    app=plain[be.APP:be.APP+NATIVE_BYTES]
    need(app[:4]==bytes.fromhex("04818000") and
         app.count(NEW_ID.encode())==2 and app.count(OLD_ID.encode())==0 and
         sha(app.replace(NEW_ID.encode(),b"FM-1_994"))==NATIVE_SHA and
         plain[be.APP+NATIVE_BYTES:b165.BASE]==b"\xff"*GAP,
         "FM821 Mac-linked app identity, native SHA or FF bank gap changed")
    need(sha(plain[b165.BASE:b165.BANK_END])==BANK_SHA,
         "FM821 original 16-pad BBD1 bank SHA mismatch")
    rows=be.section_rows(plain)
    need(all(rows[name]["offset"]==address for name,address in
             (("app",be.APP-0x4000),("cfg",be.CFG-0x4000),("vm",0x93000))) and
         rows["app"]["length"]==be.CFG-be.APP and
         rows["vm"]["length"]==0x56000 and
         fw.crc(plain[be.APP:be.CFG])==rows["app"]["data_crc"] and
         fw.crc(plain[0x4020:be.CFG+be.CFG_LEN])==rows["area"]["data_crc"],
         "FM821 preserved JLFS descriptors or checksum invalid")
    return raw

def patch_file(name,raw):
    """Adapt only known full FM820 LIVE routes and historical readers."""
    need(name in PATCHED,"unapproved complete-app module: "+name)
    text=raw
    if name=="bboy_beta129_profiles.py":
        old='"FM-1_816","FM-1_817","FM-1_818","FM-1_819",IDENTITY'
        new='"FM-1_816","FM-1_817","FM-1_818","FM-1_819","FM-1_820",IDENTITY'
        text=once(text,'info.get("device_identity") in ('+old+')',
                       'info.get("device_identity") in ('+new+')',name)
        text=once(text,'report.get("firmware_identity") in ('+old+')',
                       'report.get("firmware_identity") in ('+new+')',name)
        text=once(text,'IDENTITY="FM-1_820"','IDENTITY="FM-1_821"',name)
        need('SCHEMA="'+ARCHIVE_SCHEMA+'"' in text and
             'data.get("firmware_identity")==IDENTITY' in text,
             "historical backup reader or current live capture identity changed")
    elif name=="bboy_beta130_restore_profile.py":
        old='"FM-1_816","FM-1_817","FM-1_818","FM-1_819",IDENTITY'
        new='"FM-1_816","FM-1_817","FM-1_818","FM-1_819","FM-1_820",IDENTITY'
        text=once(text,'report.get("firmware_identity") in ('+old+')',
                       'report.get("firmware_identity") in ('+new+')',name)
        text=once(text,'IDENTITY="FM-1_820"','IDENTITY="FM-1_821"',name)
        text=once(text,'PHRASE="RESTORE VERIFIED FM820 PROFILE"',
                       'PHRASE="RESTORE VERIFIED FM821 PROFILE"',name)
        text=once(text,'"I ACCEPT FM820 APP FLASH RISK"',
                       '"I ACCEPT FM821 APP FLASH RISK"',name)
        need('captured["firmware_identity"]==IDENTITY' in text and
             "profiles.save_snapshot(" in text and
             "current.discover_firmware(" in text and
             "drum_sender(item,plan.port," in text,
             "historical archives, pre-restore snapshot or live sender changed")
    elif name=="bboy_beta126_drum_plan.py":
        text=once(text,'IDENTITY="FM-1_820"','IDENTITY="FM-1_821"',name)
        text=once(text,'FWSC_SHA256="'+prior.FW_SHA+'"',
                       'FWSC_SHA256="'+FW_SHA+'"',name)
        need('KICK_BBD1_SHA256="'+BANK_SHA+'"' in text and
             'receipt.get("firmware_identity")==IDENTITY' in text and
             'fw.parse(raw,IDENTITY)' in text,
             "drum bank SHA, receipt or firmware parser safety changed")
    elif name=="bboy_beta127_workflow.py":
        need(text.count("VERIFIED_FM820_FWSC")==2,
             "unexpected full companion firmware discovery symbols")
        text=text.replace("VERIFIED_FM820_FWSC","VERIFIED_FM821_FWSC")
        text=once(text,"VERIFIED_FM820_SHA256","VERIFIED_FM821_SHA256",name)
        text=once(text,repr(prior.FW_SHA),repr(FW_SHA),name)
        text=once(text,repr(prior.ASSET_DIR),repr(ASSET_DIR),name)
        text=once(text,repr(prior.FW_NAME),repr(FW_NAME),name)
        text=text.replace(prior.CURRENT_DRUM_RECEIPTS,CURRENT_DRUM_RECEIPTS)
        text=text.replace("verified FM820 firmware not found",
                          "verified FM821 firmware not found")
        need("FIRMWARE_CANDIDATES=(VERIFIED_FM821_FWSC,)" in text and
             "plan.firmware_plain(path)" in text and
             "plan._verified_prior_bank(newest)" in text and
             'REPO_ROOT/"hardware/ac791n/build' not in text and
             CURRENT_DRUM_RECEIPTS in text,
             "live drum firmware source or rollback receipt isolation changed")
    elif name=="bboy_beta126_drum_ui.py":
        text=once(text,repr(prior.ASSET_DIR),repr(ASSET_DIR),name)
        text=once(text,repr(prior.FW_NAME),repr(FW_NAME),name)
        text=text.replace(OLD_ID,NEW_ID).replace(OLD_VERSION,NEW_VERSION)
        need('PHRASE="I ACCEPT FM821 APP FLASH RISK"' in text and
             "plan.firmware_plain(path)" in text and
             "return live.send(current,port,typed," in text,
             "Advanced drum consent/verified readback changed")
    elif name=="bboy_beta127_drum_ui.py":
        text=text.replace(OLD_ID,NEW_ID).replace(OLD_VERSION,NEW_VERSION)
        need('WRITER_CONSENT="I ACCEPT FM821 APP FLASH RISK"' in text and
             "workflow.prepare_wav(" in text and
             "return live.send(transition,port,WRITER_CONSENT," in text,
             "normal drum writer or consent changed")
    elif name=="beta126_drum_swap.py":
        text=text.replace(OLD_ID,NEW_ID)
        text=once(text,'typed=="I ACCEPT FM820 APP FLASH RISK"',
                       'typed=="I ACCEPT FM821 APP FLASH RISK"',name)
        text=text.replace(prior.CURRENT_DRUM_RECEIPTS,CURRENT_DRUM_RECEIPTS)
        need('IDENTITY="FM-1_821"' in text and
             "source_reads" in text and "readback_verified" in text and
             CURRENT_DRUM_RECEIPTS in text,
             "actual drum identity, strict receipt or readback lost")
    elif name=="bboy_beta131_portable_ui.py":
        text=text.replace(OLD_ID,NEW_ID).replace(OLD_VERSION,NEW_VERSION)
        need('firmware_identity="FM-1_821"' in text and
             'firmware_sha256=pinned.FWSC_SHA256' in text and
             'transport_abi="'+TRANSPORT_ABI+'"' in text,
             "portable transfer ABI or FM821 SHA pin missing")
    elif name=="bboy_beta128b_crate.py":
        text=text.replace("Companion 1.3.10","Companion 1.3.11")
        need("import bboy_beta132_quick_ui as recovery" in text or
             "import bboy_beta131_portable_ui as recovery" in text or
             "import bboy_beta130_restore_ui as recovery" in text,
             "Quick Compare/Restore workflow missing")
    elif name in ("bboy_beta129_backup_ui.py","bboy_beta130_restore_ui.py",
                  "bboy_beta120_banks.py","bboy_projectui.py",
                  "bboy_beta123_bass_ui.py","bboy_usb.py"):
        text=text.replace(OLD_ID,NEW_ID).replace(OLD_VERSION,NEW_VERSION)
        if name=="bboy_beta120_banks.py":
            need("def restore_abc_batch_archive(" in text and
                 "def send_sample(" in text and "def send_dx7(" in text and
                 'self.events.put(("ports", ports))' in text,
                 "A/B/C batch, DX7, threaded CoreMIDI bank UI changed")
        if name=="bboy_projectui.py":
            need("fm816_ram_restore.send_to_device(" in text and
                 "future_project_backup.get_from_device(" in text and
                 'self.queue.put(("ports",ports))' in text,
                 "project RAM restore, backup or UI queue lost")
        if name=="bboy_usb.py":
            need("_PORT_SCAN_LOCK=threading.Lock()" in text and
                 "def list_ports()->MidiPorts:" in text,
                 "CoreMIDI port scanner locking changed")
    elif name in LIVE:
        need(OLD_ID in text,
             "full FM820 live device identity missing from "+name)
        text=text.replace(OLD_ID,NEW_ID)
    else:
        raise Stop("unexpected full FM820 module: "+name)
    ast.parse(text,filename=name)
    need(text!=raw or name in ("bboy_beta123_bass_ui.py",
                              "bboy_beta128b_crate.py","bboy_usb.py"),
         "live module not retargeted: "+name)
    return text

def audit_runtime(folder,patched=None):
    folder=Path(folder)
    need(folder.is_dir() and not folder.is_symlink(),
         "full Companion Python runtime missing/symlinked")
    modules=sorted(folder.glob("*.py"))
    need(len(modules)>=40 and all((folder/n).is_file() for n in REQUIRED),
         "full inherited A/B/C+drum+DX7+Bass+Projects runtime incomplete")
    for path in modules:
        need(path.is_file() and not path.is_symlink(),
             "Python runtime contains symlink or non-file: "+path.name)
        ast.parse((patched or {}).get(path.name,path.read_text(encoding="utf-8")),
                  filename=path.name)
    def code(name):
        return (patched or {}).get(name,(folder/name).read_text(encoding="utf-8"))
    for name in LIVE:
        raw=code(name)
        need(NEW_ID in raw and
             'IDENTITY="FM-1_820"' not in raw and
             'SUPPORTED_WRITE_IDENTITY="FM-1_820"' not in raw,
             "LIVE writer still targets installed FM820: "+name)
    hist='"FM-1_816","FM-1_817","FM-1_818","FM-1_819","FM-1_820",IDENTITY'
    profiles=code("bboy_beta129_profiles.py")
    restore=code("bboy_beta130_restore_profile.py")
    need('info.get("device_identity") in ('+hist+')' in profiles and
         'report.get("firmware_identity") in ('+hist+')' in profiles and
         'report.get("firmware_identity") in ('+hist+')' in restore and
         'SCHEMA="'+ARCHIVE_SCHEMA+'"' in profiles and
         '"device_identity":IDENTITY' in profiles and
         'data.get("firmware_identity")==IDENTITY' in profiles and
         'captured["firmware_identity"]==IDENTITY' in restore and
         'PHRASE="RESTORE VERIFIED FM821 PROFILE"' in restore and
         "profiles.save_snapshot(" in restore,
         "FM816-820 offline archive support or exact current restore absent")
    plan=code("bboy_beta126_drum_plan.py")
    workflow=code("bboy_beta127_workflow.py")
    need('FWSC_SHA256="'+FW_SHA+'"' in plan and
         'KICK_BBD1_SHA256="'+BANK_SHA+'"' in plan and
         "FIRMWARE_CANDIDATES=(VERIFIED_FM821_FWSC,)" in workflow and
         "VERIFIED_FM821_SHA256="+repr(FW_SHA) in workflow and
         repr(ASSET_DIR) in workflow and
         repr(FW_NAME) in workflow and
         CURRENT_DRUM_RECEIPTS in workflow,
         "live FM821 drum writer image SHA, BBD1 and receipts drifted")
    need('typed=="I ACCEPT FM821 APP FLASH RISK"' in
         code("beta126_drum_swap.py") and
         'WRITER_CONSENT="I ACCEPT FM821 APP FLASH RISK"' in
         code("bboy_beta127_drum_ui.py") and
         'PHRASE="I ACCEPT FM821 APP FLASH RISK"' in
         code("bboy_beta126_drum_ui.py"),
         "drum NOR writer consent not synced to FM821")
    ram=code("bboy_beta143_fm816_ram_restore.py")
    need('SUPPORTED_WRITE_IDENTITY="FM-1_821"' in ram and
         "sync.parse_bbp1(record)" in ram and "sync._upload(" in ram and
         "trusted_identity(input_name,output_name)" in ram,
         "BBP1 project RAM writer not exact FM821")
    banks=code("bboy_beta120_banks.py")
    need("def restore_abc_batch_archive(" in banks and
         "BBOY_ABC_BATCH_RESTORE_V1" in banks and
         "def send_sample(" in banks and "def send_dx7(" in banks and
         'self.events.put(("ports", ports))' in banks and
         "_PORT_SCAN_LOCK=threading.Lock()" in code("bboy_usb.py"),
         "batch samples/DX7 and serialized CoreMIDI UI missing")
    portable=code("bboy_beta131_portable_ui.py")
    need(ARCHIVE_CODEC in code("bboy_beta131_portable_profile.py") and
         'transport_abi="'+TRANSPORT_ABI+'"' in portable and
         'firmware_identity="FM-1_821"' in portable,
         "portable archive codec or live identity drift")
    need("bass.prepare_patch(" in code("bboy_beta123_bass_ui.py") and
         "physical writes require FM821 and HOME+SELECT." in
         code("bboy_beta123_bass_ui.py"),
         "Bass UI or FM821 live identity advice changed")
    return {
        "full_python_modules_ast_checked":len(modules),
        "live_transfer_modules":len(LIVE),
        "current_physical_identity":NEW_ID,
        "historical_sound_library_IDs":list(LEGACY_ARCHIVE_IDS),
        "current_drum_fwsc_sha256":FW_SHA,
        "complete_companion_features":
          "A/B/C, 3-slot batch, DX7+Bass, 16 drums, full restore, "
          "Quick Compare, portable, Projects, audio editor, recorder",
        "hardware_accessed":False,"firmware_flashed":False,
    }

def prepare_modules(folder):
    changed={}
    errors=[]
    for name in PATCHED:
        path=folder/name
        try:
            need(path.is_file() and not path.is_symlink(),
                 "missing or symlinked full FM820 module: "+name)
            changed[name]=patch_file(name,path.read_text(encoding="utf-8"))
        except (Stop,OSError,ValueError,SyntaxError,UnicodeError) as exc:
            errors.append(name+": "+str(exc).replace("\n"," ")[:220])
    need(not errors,"complete source 1.3.10 module mismatch:\n - "+
         "\n - ".join(errors))
    return changed

def confirm_parent_firmware(oldfw,newfw):
    """Byte-compare actual B165 package against installed FM820 parent."""
    old=prior.verified_firmware(oldfw)
    candidate=verified_firmware(newfw)
    _,parts=fw.parse(candidate,NEW_ID)
    plain=fw.decrypt_flash(parts[0]["raw"])
    raw_native=plain[be.APP:be.APP+NATIVE_BYTES].replace(
        NEW_ID.encode(),b"FM-1_994")
    rebuilt,manifest=b165.package(old,raw_native)
    need(rebuilt==candidate and manifest["candidate_fwsc_sha256"]==FW_SHA and
         manifest["original_16pad_BBD1_sha256"]==BANK_SHA and
         manifest["preserved_other_ufw_members"]==7 and
         manifest["flash_approved"] is False,
         "FM821 candidate not EXACT FM820-parent app+CRC differential")
    return candidate

def inspect(source=SOURCE,dest=DEST,firmware=FW_DEFAULT):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and source!=dest,
         "installed full FM820 Companion 1.3.10 missing/symlinked")
    need(dest.suffix==".app" and dest.parent.is_dir() and
         not dest.parent.is_symlink() and not dest.is_symlink(),
         "new 1.3.11 destination unsafe")
    meta=plistlib.loads((source/"Contents/Info.plist").read_bytes())
    need(meta.get("CFBundleName")==prior.DISPLAY and
         meta.get("CFBundleDisplayName")==prior.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(prior.SUFFIX),
         "source app is not authentic complete FM820 Companion 1.3.10")
    exe=meta.get("CFBundleExecutable")
    need(type(exe) is str and bool(exe) and
         (source/"Contents/MacOS"/exe).is_file(),
         "complete native Mac Companion launcher absent")
    original_rt=runtime(source)
    original=prior.audit_runtime(original_rt)
    need(original["current_physical_identity"]==OLD_ID and
         original["historical_sound_library_IDs"]==
         ["FM-1_816","FM-1_817","FM-1_818","FM-1_819"] and
         original["current_drum_fwsc_sha256"]==prior.FW_SHA,
         "source full FM820 runtime or live writer contract changed")
    for stage in RETAINED_STAGES:
        path=stage.resource_path(source)
        need(path.is_file() and not path.is_symlink() and
             sha(path.read_bytes())==stage.FW_SHA and
             len(path.read_bytes())==stage.FW_BYTES,
             "FM817-820 original FWSC resource missing or changed: "+str(path))
    changed=prepare_modules(original_rt)
    report=audit_runtime(original_rt,changed)
    firmware=confirm_parent_firmware(prior.resource_path(source),firmware)
    return source,dest,meta,changed,firmware,report

def verify(source,dest,meta,changes,firmware):
    source,dest=Path(source),Path(dest)
    need(dest.is_dir() and not dest.is_symlink(),
         "separately installed FM821 Companion missing or symlinked")
    fresh=plistlib.loads((dest/"Contents/Info.plist").read_bytes())
    need(fresh.get("CFBundleName")==fresh.get("CFBundleDisplayName")==DISPLAY and
         fresh.get("CFBundleExecutable")==meta.get("CFBundleExecutable") and
         fresh.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX,
         "new full app bundle display/launcher/identifier drift")
    original_rt,new_rt=runtime(source),runtime(dest)
    for name,code in changes.items():
        target=new_rt/name
        need(target.is_file() and not target.is_symlink() and
             target.read_text(encoding="utf-8")==code,
             "retargeted FM821 full app module differs: "+name)
    old_unchanged={p.name:p.read_bytes() for p in original_rt.iterdir()
                   if p.is_file() and not p.is_symlink() and p.name not in PATCHED}
    new_unchanged={p.name:p.read_bytes() for p in new_rt.iterdir()
                   if p.is_file() and not p.is_symlink() and p.name not in PATCHED}
    need(old_unchanged==new_unchanged,
         "one or more nonpatched full Companion modules changed")
    for stage in RETAINED_STAGES:
        old=stage.resource_path(source)
        kept=stage.resource_path(dest)
        need(kept.is_file() and not kept.is_symlink() and
             kept.read_bytes()==old.read_bytes() and
             sha(kept.read_bytes())==stage.FW_SHA,
             "historical rollback/archived FWSC not preserved: "+str(old))
    newfw=resource_path(dest)
    need(newfw.is_file() and not newfw.is_symlink() and
         not newfw.parent.is_symlink() and
         newfw.read_bytes()==firmware and
         sha(newfw.read_bytes())==FW_SHA,
         "bundled FM821 exact B165 FWSC SHA or bytes differ")
    need((dest/"Contents/MacOS"/fresh["CFBundleExecutable"]).is_file(),
         "full Mac Companion native launcher not copied")
    return audit_runtime(new_rt)

def signer():
    # Identical known Mac signing function as B160, one inheritance level up.
    fn=(prior.prior.prior.prior.prior.prior.prior.previous.previous.prior
        .previous.previous.prior.base.codesign)
    need(callable(fn),"original complete Companion Mac native signer missing")
    return fn

def install(source,dest,meta,changes,firmware):
    need(not dest.exists() and not dest.is_symlink(),
         "destination 1.3.11 already exists; NEVER overwrite")
    tmp=Path(tempfile.mkdtemp(prefix=".bboy-fm821-1311-",dir=dest.parent))
    staged=tmp/dest.name
    try:
        shutil.copytree(source,staged,symlinks=True)
        rt=runtime(staged)
        for name,code in changes.items():
            with (rt/name).open("w",encoding="utf-8") as output:
                output.write(code);output.flush();os.fsync(output.fileno())
        asset=resource_path(staged)
        need(not asset.exists() and not asset.is_symlink(),
             "unexpected FM821 firmware asset already exists")
        asset.parent.mkdir(mode=0o755)
        with asset.open("xb") as output:
            output.write(firmware);output.flush();os.fsync(output.fileno())
        updated=dict(meta)
        updated["CFBundleName"]=updated["CFBundleDisplayName"]=DISPLAY
        updated["CFBundleIdentifier"]+=SUFFIX
        with (staged/"Contents/Info.plist").open("wb") as output:
            plistlib.dump(updated,output)
        signer()(staged)
        verify(source,staged,meta,changes,firmware)
        need(not dest.exists() and not dest.is_symlink(),
             "FM821 1.3.11 app appeared while staging: no overwrite")
        os.rename(staged,dest)
    finally:
        shutil.rmtree(tmp,ignore_errors=True)
    return dest

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check",action="store_true")
    group.add_argument("--install",action="store_true")
    parser.add_argument("--firmware",type=Path,default=FW_DEFAULT,
                        help="exact B165 FM821 reviewed .fwsc, not ZIP")
    parser.add_argument("--source-app",type=Path,default=SOURCE)
    parser.add_argument("--destination-app",type=Path,default=DEST)
    args=parser.parse_args(argv)
    try:
        input_fw=args.firmware
        if args.check and args.firmware==FW_DEFAULT and args.destination_app.is_dir():
            input_fw=resource_path(args.destination_app)
        src,dst,meta,changes,fwsc,report=inspect(
            args.source_app,args.destination_app,input_fw)
        if args.install:
            install(src,dst,meta,changes,fwsc)
            print("PASS: new complete FM821 Companion 1.3.11 separately installed:",dst)
        elif dst.exists():
            report=verify(src,dst,meta,changes,fwsc)
            print("PASS: installed FM821 Companion 1.3.11 and B165 resource verified")
        else:
            print("PASS: full installed FM820 1.3.10 to new FM821 1.3.11 PRECHECK")
        print("COMPLETE PYTHON MODULES AST-CHECKED:",report["full_python_modules_ast_checked"])
        print("LIVE DEVICE WRITE MODULES PINNED TO FM-1_821:",report["live_transfer_modules"])
        print("LEGACY FM816-FM820 OFFLINE LIBRARIES PRESERVED:",
              ", ".join(LEGACY_ARCHIVE_IDS))
        print("VERIFIED NEW FWSC SHA256:",FW_SHA)
        print("COMPLETE APP:",report["complete_companion_features"])
        print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO HARDWARE FLASH")
        return 0
    except (Stop,b165.Stop,prior.Stop,OSError,PermissionError,KeyError,
            ImportError,ValueError,RuntimeError,SyntaxError) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
