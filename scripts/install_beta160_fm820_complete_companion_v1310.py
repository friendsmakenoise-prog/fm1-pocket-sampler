#!/usr/bin/env python3
"""B160: install a separately signed COMPLETE Companion 1.3.10 for FM820.

Clones the owner's full installed FM819 1.3.9. Only approved current
physical routes are re-pinned to FM-1_820; FM816-FM819 archives remain
readable OFFLINE. Bundles only the exact independently reviewed B159 FWSC.
Never opens USB/MIDI, writes NOR, flashes firmware, or overwrites older apps.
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
import install_beta157_fm819_complete_companion_v139 as prior
import stageaz_fwsc as fw
import stagebe_package as be

SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.10 FM820 Complete.app"
DISPLAY="B-Boy Companion Beta 1.3.10 FM820 Complete"
SUFFIX=".fm820complete1310"
OLD_ID="FM-1_819"
NEW_ID="FM-1_820"
OLD_VERSION="FM819"
NEW_VERSION="FM820"
FW_SHA="3ace31c3409134b10bfe6e89f8247ee74a69f808bca7922dbebeeec03cf43bb5"
FW_BYTES=699956
NATIVE_SHA="2fe577532a2568ea63345396d31a90369b63b5d5f45f74fe4e0b740d8ac3c3c4"
NATIVE_BYTES=346016
GAP=5952
BANK_SHA="93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db"
FW_NAME="FM820_Beta159_FX_Context_Sequencer_LED_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
ASSET_DIR="fm820_verified"
FW_DEFAULT=(ROOT/"hardware/ac791n/build/beta159_fm820_reviewed_package"/
            ("fwsc-"+FW_SHA)/FW_NAME)
CURRENT_DRUM_RECEIPTS="Beta160_FM820_Drum_Backups"
LEGACY_ARCHIVE_IDS=("FM-1_816","FM-1_817","FM-1_818","FM-1_819")
ARCHIVE_SCHEMA=prior.ARCHIVE_SCHEMA
ARCHIVE_CODEC=prior.ARCHIVE_CODEC
TRANSPORT_ABI=prior.TRANSPORT_ABI
LIVE=prior.LIVE
PATCHED=prior.PATCHED
REQUIRED=prior.REQUIRED


class Stop(RuntimeError):
    pass


def need(ok, why):
    if not ok:
        raise Stop("STOP FM820 complete Companion 1.3.10: "+why)


def once(source, old, new, why):
    need(source.count(old)==1,
         "source drift "+why+"; expected one occurrence, found "+
         str(source.count(old)))
    return source.replace(old,new,1)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def runtime(app):
    return prior.runtime(app)


def resource_path(app):
    return runtime(app)/ASSET_DIR/FW_NAME


def verified_firmware(path):
    """Check real uploaded FM820 bytes, not the B159 manifest alone."""
    path=Path(path).expanduser()
    need(path.is_file() and not path.is_symlink(),
         "exact B159 reviewed firmware missing or symlink: "+str(path))
    raw=path.read_bytes()
    need(len(raw)==FW_BYTES and sha(raw)==FW_SHA,
         "FM820 reviewed FWSC length or SHA-256 mismatch")
    _, parts=fw.parse(raw,NEW_ID)
    need(len(parts)==8 and len(parts[0]["raw"])==fw.FLASH,
         "FM820 UFW member shape/identity differs")
    plain=fw.decrypt_flash(parts[0]["raw"])
    app=plain[be.APP:be.APP+NATIVE_BYTES]
    need(len(app)==NATIVE_BYTES and app[:4]==bytes.fromhex("04818000") and
         app.count(NEW_ID.encode())==2 and
         app.count(OLD_ID.encode())==0 and
         sha(app.replace(NEW_ID.encode(),b"FM-1_994"))==NATIVE_SHA and
         plain[be.APP+NATIVE_BYTES:0x5A000]==b"\xff"*GAP,
         "FM820 native identity, JieLi-linked SHA or BBD1 gap mismatched")
    need(sha(plain[0x5A000:0x92000])==BANK_SHA,
         "original sixteen-pad BBD1 drum bank not unchanged")
    rows=be.section_rows(plain)
    need(all(rows[name]["offset"]==value for name,value in
             (("app",be.APP-0x4000),("cfg",be.CFG-0x4000),
              ("vm",0x93000))) and
         rows["app"]["length"]==be.CFG-be.APP and
         rows["vm"]["length"]==0x56000 and
         fw.crc(plain[be.APP:be.CFG])==rows["app"]["data_crc"] and
         fw.crc(plain[0x4020:be.CFG+be.CFG_LEN])==rows["area"]["data_crc"],
         "FM820 JLFS shape/app or area CRC differs")
    return raw


def patch_file(name, raw):
    """Change current FM819 physical identity, NEVER the archive schema."""
    need(name in PATCHED,"unapproved Companion module patch: "+name)
    text=raw
    # The inherited app is already complete and B157 audited. Its live
    # FM819 tags can only become FM820, never a multi-version write bypass.
    if name=="bboy_beta129_profiles.py":
        text=once(text,
          'info.get("device_identity") in ("FM-1_816","FM-1_817","FM-1_818",IDENTITY)',
          'info.get("device_identity") in ("FM-1_816","FM-1_817","FM-1_818","FM-1_819",IDENTITY)',name)
        text=once(text,
          'report.get("firmware_identity") in ("FM-1_816","FM-1_817","FM-1_818",IDENTITY)',
          'report.get("firmware_identity") in ("FM-1_816","FM-1_817","FM-1_818","FM-1_819",IDENTITY)',name)
        text=once(text,'IDENTITY="FM-1_819"','IDENTITY="FM-1_820"',name)
        # Historical strings inserted before retagging are NOT active identities.
        need('SCHEMA="'+ARCHIVE_SCHEMA+'"' in text and
             'data.get("firmware_identity")==IDENTITY' in text,
             "archive schema or current-device backup validation changed")
    elif name=="bboy_beta130_restore_profile.py":
        text=once(text,
          'report.get("firmware_identity") in ("FM-1_816","FM-1_817","FM-1_818",IDENTITY)',
          'report.get("firmware_identity") in ("FM-1_816","FM-1_817","FM-1_818","FM-1_819",IDENTITY)',name)
        text=once(text,'IDENTITY="FM-1_819"','IDENTITY="FM-1_820"',name)
        text=once(text,'PHRASE="RESTORE VERIFIED FM819 PROFILE"',
                       'PHRASE="RESTORE VERIFIED FM820 PROFILE"',name)
        text=once(text,'"I ACCEPT FM819 APP FLASH RISK"',
                       '"I ACCEPT FM820 APP FLASH RISK"',name)
        need('captured["firmware_identity"]==IDENTITY' in text and
             "profiles.save_snapshot(" in text and
             "current.discover_firmware(" in text and
             "drum_sender(item,plan.port," in text,
             "restore writer, consent or Before Restore snapshot lost")
    elif name=="bboy_beta126_drum_plan.py":
        text=once(text,'IDENTITY="FM-1_819"','IDENTITY="FM-1_820"',name)
        text=once(text,'FWSC_SHA256="'+prior.FW_SHA+'"',
                       'FWSC_SHA256="'+FW_SHA+'"',name)
        need('KICK_BBD1_SHA256="'+BANK_SHA+'"' in text and
             'receipt.get("firmware_identity")==IDENTITY' in text and
             'fw.parse(raw,IDENTITY)' in text,
             "drum SHA, source receipt or FM820 parser gate changed")
    elif name=="bboy_beta127_workflow.py":
        need(text.count("VERIFIED_FM819_FWSC")==2,
             "inherited drum FWSC definition/discovery drifted")
        text=text.replace("VERIFIED_FM819_FWSC","VERIFIED_FM820_FWSC")
        text=once(text,"VERIFIED_FM819_SHA256","VERIFIED_FM820_SHA256",name)
        text=once(text,repr(prior.FW_SHA),repr(FW_SHA),name)
        text=once(text,repr(prior.ASSET_DIR),repr(ASSET_DIR),name)
        text=once(text,repr(prior.FW_NAME),repr(FW_NAME),name)
        text=text.replace(prior.CURRENT_DRUM_RECEIPTS,CURRENT_DRUM_RECEIPTS)
        text=text.replace("verified FM819 firmware not found",
                          "verified FM820 firmware not found")
        need("FIRMWARE_CANDIDATES=(VERIFIED_FM820_FWSC,)" in text and
             "plan.firmware_plain(path)" in text and
             "plan._verified_prior_bank(newest)" in text and
             'REPO_ROOT/"hardware/ac791n/build' not in text and
             CURRENT_DRUM_RECEIPTS in text,
             "FM820 drum auto-discovery or rollback receipt isolation changed")
    elif name=="bboy_beta126_drum_ui.py":
        text=once(text,repr(prior.ASSET_DIR),repr(ASSET_DIR),name)
        text=once(text,repr(prior.FW_NAME),repr(FW_NAME),name)
        text=text.replace(OLD_ID,NEW_ID).replace(OLD_VERSION,NEW_VERSION)
        need('PHRASE="I ACCEPT FM820 APP FLASH RISK"' in text and
             "plan.firmware_plain(path)" in text and
             "return live.send(current,port,typed," in text,
             "advanced drum consent or physical readback path missing")
    elif name=="bboy_beta127_drum_ui.py":
        text=text.replace(OLD_ID,NEW_ID).replace(OLD_VERSION,NEW_VERSION)
        need('WRITER_CONSENT="I ACCEPT FM820 APP FLASH RISK"' in text and
             "workflow.prepare_wav(" in text and
             "return live.send(transition,port,WRITER_CONSENT," in text,
             "normal drum send/consent path lost")
    elif name=="beta126_drum_swap.py":
        text=text.replace(OLD_ID,NEW_ID)
        text=once(text,'typed=="I ACCEPT FM819 APP FLASH RISK"',
                       'typed=="I ACCEPT FM820 APP FLASH RISK"',name)
        text=text.replace(prior.CURRENT_DRUM_RECEIPTS,CURRENT_DRUM_RECEIPTS)
        need('IDENTITY="FM-1_820"' in text and
             "source_reads" in text and "readback_verified" in text and
             CURRENT_DRUM_RECEIPTS in text,
             "FM820 drum writer exact identity or readback missing")
    elif name=="bboy_beta131_portable_ui.py":
        text=text.replace(OLD_ID,NEW_ID).replace(OLD_VERSION,NEW_VERSION)
        need('firmware_identity="FM-1_820"' in text and
             'firmware_sha256=pinned.FWSC_SHA256' in text and
             'transport_abi="'+TRANSPORT_ABI+'"' in text,
             "portable target identity or inherited ABI changed")
    elif name=="bboy_beta128b_crate.py":
        text=text.replace("Companion 1.3.9","Companion 1.3.10")
        need("import bboy_beta132_quick_ui as recovery" in text or
             "import bboy_beta131_portable_ui as recovery" in text or
             "import bboy_beta130_restore_ui as recovery" in text,
             "Quick Compare/Restore navigation missing")
    elif name in ("bboy_beta129_backup_ui.py","bboy_beta130_restore_ui.py",
                  "bboy_beta120_banks.py","bboy_projectui.py",
                  "bboy_beta123_bass_ui.py","bboy_usb.py"):
        text=text.replace(OLD_ID,NEW_ID).replace(OLD_VERSION,NEW_VERSION)
        if name=="bboy_beta120_banks.py":
            need("def restore_abc_batch_archive(" in text and
                 "def send_sample(" in text and "def send_dx7(" in text and
                 'self.events.put(("ports", ports))' in text,
                 "ABC batch/DX7 send/MIDI worker lost")
        if name=="bboy_projectui.py":
            need("fm816_ram_restore.send_to_device(" in text and
                 "future_project_backup.get_from_device(" in text and
                 'self.queue.put(("ports",ports))' in text,
                 "BBP1 project RAM and background MIDI lost")
        if name=="bboy_usb.py":
            need("_PORT_SCAN_LOCK=threading.Lock()" in text and
                 "def list_ports()->MidiPorts:" in text,
                 "CoreMIDI serialization lock missing")
    elif name in LIVE:
        need(OLD_ID in text,"live source missing expected FM819 tag: "+name)
        text=text.replace(OLD_ID,NEW_ID)
    else:
        raise Stop("unmapped 1.3.9 module: "+name)
    ast.parse(text,filename=name)
    need(text!=raw or name in ("bboy_beta123_bass_ui.py",
                              "bboy_beta128b_crate.py","bboy_usb.py"),
         "module retarget produced no change: "+name)
    return text


def audit_runtime(folder, patched=None):
    folder=Path(folder)
    need(folder.is_dir() and not folder.is_symlink(),
         "complete runtime directory missing or symlinked")
    modules=sorted(folder.glob("*.py"))
    need(len(modules)>=40,"not the full Companion runtime")
    need(all((folder/n).is_file() for n in REQUIRED),
         "one or more required full-feature modules absent")
    for path in modules:
        need(path.is_file() and not path.is_symlink(),
             "runtime Python module is unsafe: "+path.name)
        ast.parse((patched or {}).get(path.name,path.read_text(encoding="utf-8")),
                  filename=path.name)
    def source(name):
        return (patched or {}).get(name,(folder/name).read_text(encoding="utf-8"))
    for name in LIVE:
        data=source(name)
        need(NEW_ID in data and
             'IDENTITY="FM-1_819"' not in data and
             'SUPPORTED_WRITE_IDENTITY="FM-1_819"' not in data,
             "unretargeted physical write module: "+name)
    profile=source("bboy_beta129_profiles.py")
    restore=source("bboy_beta130_restore_profile.py")
    history='"FM-1_816","FM-1_817","FM-1_818","FM-1_819",IDENTITY'
    need(('info.get("device_identity") in ('+history+')') in profile and
         ('report.get("firmware_identity") in ('+history+')') in profile and
         ('report.get("firmware_identity") in ('+history+')') in restore and
         'SCHEMA="'+ARCHIVE_SCHEMA+'"' in profile and
         '"device_identity":IDENTITY' in profile and
         'data.get("firmware_identity")==IDENTITY' in profile and
         'captured["firmware_identity"]==IDENTITY' in restore and
         'PHRASE="RESTORE VERIFIED FM820 PROFILE"' in restore and
         'profiles.save_snapshot(' in restore,
         "historical FM816-FM819 offline archive reader or live restore changed")
    plan=source("bboy_beta126_drum_plan.py")
    workflow=source("bboy_beta127_workflow.py")
    need('FWSC_SHA256="'+FW_SHA+'"' in plan and
         'KICK_BBD1_SHA256="'+BANK_SHA+'"' in plan and
         "FIRMWARE_CANDIDATES=(VERIFIED_FM820_FWSC,)" in workflow and
         "VERIFIED_FM820_SHA256="+repr(FW_SHA) in workflow and
         repr(ASSET_DIR) in workflow and repr(FW_NAME) in workflow and
         CURRENT_DRUM_RECEIPTS in workflow,
         "live FM820 drum writer firmware and isolated receipt gates missing")
    need('typed=="I ACCEPT FM820 APP FLASH RISK"' in
         source("beta126_drum_swap.py") and
         'WRITER_CONSENT="I ACCEPT FM820 APP FLASH RISK"' in
         source("bboy_beta127_drum_ui.py") and
         'PHRASE="I ACCEPT FM820 APP FLASH RISK"' in
         source("bboy_beta126_drum_ui.py"),
         "drum writer and UI physical consent phrases inconsistent")
    ram=source("bboy_beta143_fm816_ram_restore.py")
    need('SUPPORTED_WRITE_IDENTITY="FM-1_820"' in ram and
         "sync.parse_bbp1(record)" in ram and "sync._upload(" in ram and
         "trusted_identity(input_name,output_name)" in ram,
         "BBP1 project writer not strictly FM820 or parser missing")
    bank=source("bboy_beta120_banks.py")
    need("def restore_abc_batch_archive(" in bank and
         "BBOY_ABC_BATCH_RESTORE_V1" in bank and
         "def send_sample(" in bank and "def send_dx7(" in bank and
         'self.events.put(("ports", ports))' in bank and
         "_PORT_SCAN_LOCK=threading.Lock()" in source("bboy_usb.py"),
         "full bank/transport GUI or MIDI threading changed")
    portable=source("bboy_beta131_portable_ui.py")
    need(ARCHIVE_CODEC in source("bboy_beta131_portable_profile.py") and
         'transport_abi="'+TRANSPORT_ABI+'"' in portable and
         'firmware_identity="FM-1_820"' in portable,
         "portable archive codec/ABI or live target incorrect")
    need("bass.prepare_patch(" in source("bboy_beta123_bass_ui.py") and
         "physical writes require FM820 and HOME+SELECT." in
         source("bboy_beta123_bass_ui.py"),
         "Bass import physical identity help missing")
    return {
        "full_python_modules_ast_checked":len(modules),
        "live_transfer_modules":len(LIVE),
        "current_physical_identity":NEW_ID,
        "historical_sound_library_IDs":list(LEGACY_ARCHIVE_IDS),
        "current_drum_fwsc_sha256":FW_SHA,
        "complete_companion_features":
           "A/B/C, 3-slot batch, DX7+Bass, 16 drums, full restore, "
           "Quick Compare, portable, Projects, audio editor, recorder",
        "firmware_flashed":False,"device_accessed":False,
    }


def prepare_modules(folder):
    changed={}
    errors=[]
    for name in PATCHED:
        path=folder/name
        try:
            need(path.is_file() and not path.is_symlink(),
                 "missing/unsafe installed 1.3.9 module "+name)
            changed[name]=patch_file(name,path.read_text(encoding="utf-8"))
        except (Stop,OSError,ValueError,SyntaxError,UnicodeError) as exc:
            errors.append(name+": "+str(exc).replace("\n"," ")[:220])
    need(not errors,"1.3.9 source compatibility errors:\n  - "+
         "\n  - ".join(errors))
    return changed


def inspect(source=SOURCE, dest=DEST, firmware=FW_DEFAULT):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and source!=dest,
         "installed complete 1.3.9 FM819 Companion missing")
    need(dest.suffix==".app" and dest.parent.is_dir() and
         not dest.parent.is_symlink() and not dest.is_symlink(),
         "new 1.3.10 application destination unsafe")
    meta=plistlib.loads((source/"Contents/Info.plist").read_bytes())
    need(meta.get("CFBundleName")==prior.DISPLAY and
         meta.get("CFBundleDisplayName")==prior.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(prior.SUFFIX),
         "source must be *complete installed* FM819 Companion 1.3.9")
    executable=meta.get("CFBundleExecutable")
    need(type(executable) is str and bool(executable) and
         (source/"Contents/MacOS"/executable).is_file(),
         "native Mac Companion launcher absent")
    oldrt=runtime(source)
    baseline=prior.audit_runtime(oldrt)
    need(baseline["current_physical_identity"]==OLD_ID and
         baseline["historical_sound_library_IDs"]==
           ["FM-1_816","FM-1_817","FM-1_818"] and
         baseline["current_drum_fwsc_sha256"]==prior.FW_SHA,
         "complete source 1.3.9 runtime audit failed")
    for stage in (prior,prior.prior,prior.prior.prior):
        asset=stage.resource_path(source)
        need(asset.is_file() and not asset.is_symlink() and
             sha(asset.read_bytes())==stage.FW_SHA,
             "source lost historical FM817/818/819 FWSC: "+str(asset))
    changed=prepare_modules(oldrt)
    report=audit_runtime(oldrt,changed)
    raw=verified_firmware(firmware)
    return source,dest,meta,changed,raw,report


def verify(source,dest,meta,changes,firmware):
    source,dest=Path(source),Path(dest)
    need(dest.is_dir() and not dest.is_symlink(),"complete 1.3.10 app missing")
    fresh=plistlib.loads((dest/"Contents/Info.plist").read_bytes())
    need(fresh.get("CFBundleName")==DISPLAY and
         fresh.get("CFBundleDisplayName")==DISPLAY and
         fresh.get("CFBundleExecutable")==meta.get("CFBundleExecutable") and
         fresh.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX,
         "installed app identity or native launcher changed")
    oldrt,newrt=runtime(source),runtime(dest)
    for name,code in changes.items():
        path=newrt/name
        need(path.is_file() and not path.is_symlink() and
             path.read_text(encoding="utf-8")==code,
             "FM820 full Companion edited module mismatches: "+name)
    before={p.name:p.read_bytes() for p in oldrt.iterdir()
            if p.is_file() and not p.is_symlink() and p.name not in PATCHED}
    after={p.name:p.read_bytes() for p in newrt.iterdir()
           if p.is_file() and not p.is_symlink() and p.name not in PATCHED}
    need(before==after,
         "nonpatched complete Companion module changed unexpectedly")
    for stage in (prior,prior.prior,prior.prior.prior):
        old=stage.resource_path(source)
        kept=stage.resource_path(dest)
        need(kept.is_file() and not kept.is_symlink() and
             kept.read_bytes()==old.read_bytes() and
             sha(kept.read_bytes())==stage.FW_SHA,
             "original FM817/818/819 rollback FWSC altered")
    asset=resource_path(dest)
    need(asset.is_file() and not asset.is_symlink() and
         not asset.parent.is_symlink() and
         asset.read_bytes()==firmware and
         sha(asset.read_bytes())==FW_SHA and len(asset.read_bytes())==FW_BYTES,
         "new app-bundled FM820 firmware differs from reviewed B159 bytes")
    need((dest/"Contents/MacOS"/fresh["CFBundleExecutable"]).is_file(),
         "macOS Companion launcher not copied")
    return audit_runtime(newrt)


def install(source,dest,meta,changes,firmware):
    need(not dest.exists() and not dest.is_symlink(),
         "a 1.3.10 app already exists: NEVER overwrite")
    tmp=Path(tempfile.mkdtemp(prefix=".bboy-fm820-1310-",dir=dest.parent))
    staged=tmp/dest.name
    try:
        shutil.copytree(source,staged,symlinks=True)
        rt=runtime(staged)
        for name,code in changes.items():
            with (rt/name).open("w",encoding="utf-8") as out:
                out.write(code);out.flush();os.fsync(out.fileno())
        asset=resource_path(staged)
        asset.parent.mkdir(mode=0o755)
        with asset.open("xb") as out:
            out.write(firmware);out.flush();os.fsync(out.fileno())
        updated=dict(meta)
        updated["CFBundleName"]=updated["CFBundleDisplayName"]=DISPLAY
        updated["CFBundleIdentifier"]+=SUFFIX
        with (staged/"Contents/Info.plist").open("wb") as out:
            plistlib.dump(updated,out)
        # Same authenticated native-host signer used by the proven 1.3.9.
        prior.prior.prior.prior.prior.prior.previous.previous.prior.previous.previous.prior.base.codesign(staged)
        verify(source,staged,meta,changes,firmware)
        need(not dest.exists() and not dest.is_symlink(),
             "1.3.10 appeared while staging; refuse overwrite")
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
                        help="exact B159 SHA-checked FM820 FWSC file (not ZIP)")
    parser.add_argument("--source-app",type=Path,default=SOURCE)
    parser.add_argument("--destination-app",type=Path,default=DEST)
    args=parser.parse_args(argv)
    try:
        input_fw=args.firmware
        if args.check and args.firmware==FW_DEFAULT and args.destination_app.is_dir():
            input_fw=resource_path(args.destination_app)
        src,dst,meta,changes,raw,report=inspect(
            args.source_app,args.destination_app,input_fw)
        if args.install:
            install(src,dst,meta,changes,raw)
            print("PASS: complete FM820 Companion 1.3.10 separately installed:",dst)
        elif dst.exists():
            report=verify(src,dst,meta,changes,raw)
            print("PASS: installed Companion 1.3.10 and bundled FM820 FWSC verified")
        else:
            print("PASS: installed 1.3.9 + new FM820 1.3.10 compatibility PRECHECK")
        print("SOURCE PYTHON MODULES AST-AUDITED:",report["full_python_modules_ast_checked"])
        print("LIVE WRITE MODULES PINNED TO FM-1_820:",report["live_transfer_modules"])
        print("HISTORICAL LIBRARIES ACCEPTED: FM-1_816, FM-1_817, FM-1_818, FM-1_819, FM-1_820")
        print("EXACT FM820 FWSC SHA256:",FW_SHA)
        print("COMPLETE APP:",report["complete_companion_features"])
        print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO HARDWARE FLASH")
        return 0
    except (Stop,OSError,PermissionError,KeyError,ImportError,ValueError,
            RuntimeError,SyntaxError) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
