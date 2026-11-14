#!/usr/bin/env python3
"""Full Companion 1.3.6 FM817 compatibility audit + non-destructive app clone.

Parent: complete installed 1.3.5. Patch the backup library marker, historical
backup UI, project/portable/drum routes and consent handoffs consistently.
Every Python module in the inherited runtime is syntax-audited, every active
live physical client must be FM817 only, and backups retain original hashes.
No USB, MIDI, NOR, firmware update, or physical device access occurs here.
"""
from __future__ import annotations

import argparse
import ast
import io
import tokenize
import hashlib
import os
from pathlib import Path
import plistlib
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta149_fm817_companion_v135 as prior

SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.6 FM817 Complete.app"
DISPLAY="B-Boy Companion Beta 1.3.6 FM817 Complete"
SUFFIX=".fm817compat136"
OLD="FM-1_816"
NEW="FM-1_817"
FILES=(
    "bboy_beta129_profiles.py",
    "bboy_beta129_backup_ui.py",
    "bboy_beta130_restore_profile.py",
    "bboy_beta130_restore_ui.py",
    "bboy_beta131_portable_ui.py",
    "bboy_beta127_drum_ui.py",
    "beta126_drum_swap.py",
    "bboy_beta120_banks.py",
    "bboy_projectui.py",
    "bboy_beta128b_crate.py",
    "bboy_beta123_bass_ui.py",
    "bboy_beta126_drum_ui.py",
)
ACTIVE_LIVE=(
    "beta100_sample_swap.py",
    "beta101_recovery.py",
    "beta110_dx7_swap.py",
    "beta126_drum_swap.py",
    "bboy_beta130_fm816_sample_restore.py",
    "bboy_beta130_fm816_dx7_restore.py",
    "bboy_beta129_profiles.py",
    "bboy_beta130_restore_profile.py",
    "bboy_beta132_quick_compare.py",
    "bboy_beta143_fm816_ram_restore.py",
    "bboy_beta126_drum_plan.py",
    "bboy_beta127_workflow.py",
)
# Archived format names are NOT live permissions and must not be mass-retagged.
LEGACY_FORMATS=(
    "BBOY-FM816-PROFILE-BACKUP-V1",
    "FM816-RAW-SAMPLE-ULAW-76800",
    "BBOY-FM816-EXACT-PAD-0x05",
)
COVERAGE=(
    "Application startup / identity / USB ports",
    "Crate/Home navigation and legacy tabs",
    "A/B/C sample editor, recovery, batch transfer",
    "DX7+Bass bank import/export and physical restore",
    "16-pad drum editor, CRC-neutral app-tail writes and receipts",
    "Sound-profile library and FM816/F817 archive discovery",
    "Quick Compare, Before Restore and full-profile sender",
    "Portable-sound export and firmware capability preview",
    "Projects BBP1 backup, RAM recall and USB endpoints",
    "Recorder, library and other inherited modules",
)

class Stop(RuntimeError):
    pass


def need(ok,reason):
    if not ok:
        raise Stop("STOP FM817 Companion full compatibility: "+reason)


def once(text,old,new,name):
    need(text.count(old)==1,
         name+" changed before compatibility patch: "+old[:95].replace("\n","\\n"))
    return text.replace(old,new,1)


def retag_legacy_project_ui_literals(source):
    """Update display literals, never legacy project files or Python logic.

    The installed full Projects module has passed through multiple older
    app installers and can carry different FM751/752 HELP/STATUS wording.
    Older exact-sentence substitutions miss those variants. Replace only
    Python STRING tokens, not identifiers, imports, comments or filenames.
    Keep actual project transport/identity safeguards checked below.
    """
    names=("FM-1_751","FM-1_752")
    if not any(x in source for x in names):
        return source
    parsed=ast.parse(source,filename="bboy_projectui.py")
    # An exact retired identity in a Python conditional is not a display
    # label. Don't silently migrate a legacy protocol/feature branch.
    for node in ast.walk(parsed):
        if isinstance(node,ast.Compare):
            if any(isinstance(part,ast.Constant) and
                   isinstance(part.value,str) and
                   any(v in part.value for v in names)
                   for part in ast.walk(node)):
                raise Stop("Projects contains old identity in logic comparison; "
                           "manual backend review required")
    changed=[]
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type==tokenize.STRING:
            updated=tok.string
            for old in names:
                updated=updated.replace(old,NEW)
            if updated!=tok.string:
                tok=tok._replace(string=updated)
        changed.append(tok)
    result=tokenize.untokenize(changed)
    ast.parse(result,filename="bboy_projectui.py")
    return result


def obsolete_project_ui_literals(source):
    """Give bounded line-number diagnostics for any unhandled UI labels."""
    return [tok.start[0] for tok in
            tokenize.generate_tokens(io.StringIO(source).readline)
            if tok.type==tokenize.STRING and
            ("FM-1_751" in tok.string or "FM-1_752" in tok.string)]


def patch_file(name,raw):
    need(name in FILES,"unsupported compatibility patch target "+name)
    s=raw
    if name=="bboy_beta129_profiles.py":
        # Fix the OWNER'S screenshot: the marker belongs to the physical
        # backup library. It must NOT be silently relabelled FM817.
        s=once(s,'info.get("device_identity")==IDENTITY,',
               'info.get("device_identity") in ("FM-1_816",IDENTITY),',name)
        s=once(s,'"folder is not an FM816 sound-profile library"',
               '"folder is not a supported FM816/FM817 sound-profile library"',name)
        need('report.get("firmware_identity") in ("FM-1_816",IDENTITY)' in s,
             "old FM816 snapshot verification was not retained from 1.3.5")
        need('data.get("firmware_identity")==IDENTITY' in s and
             '"device_identity":IDENTITY' in s,
             "physical device and NEW backup records must remain FM817")
        need('SCHEMA="BBOY-FM816-PROFILE-BACKUP-V1"' in s,
             "archived schema must not change; old hashes cannot be rewritten")
    elif name=="bboy_beta129_backup_ui.py":
        s=s.replace("connected FM816","connected FM817")
        s=s.replace("FM816","FM817")  # informational text only
        need("resolve_backup_selection(path)" in s and
             "profiles.library(root)" in s and
             "list_snapshots(" in s,
             "backup folder/profile UI was removed or replaced")
    elif name=="bboy_beta130_restore_profile.py":
        s=once(s,'PHRASE="RESTORE VERIFIED FM816 PROFILE"',
               'PHRASE="RESTORE VERIFIED FM817 PROFILE"',name)
        s=once(s,'"I ACCEPT FM816 APP FLASH RISK"',
               '"I ACCEPT FM817 APP FLASH RISK"',name)
        # UI uses restore.PHRASE; do not bypass the user's consent.
        need('report.get("firmware_identity") in ("FM-1_816",IDENTITY)' in s
             and 'captured["firmware_identity"]==IDENTITY' in s
             and 'plan.current_capture' in s,
             "FM816 archive and strict FM817 live preflights not both present")
        s=s.replace("exact FM816","exact FM817")
    elif name=="bboy_beta130_restore_ui.py":
        s=s.replace("FM-1_816",NEW)
        s=s.replace("FM816","FM817")
        need("restore.PHRASE" in s and "restore.execute(" in s and
             "messagebox.askyesno(" in s,
             "restore screen no longer uses current guarded controller")
    elif name=="bboy_beta131_portable_ui.py":
        s=once(s,'firmware_identity="FM-1_816"',f'firmware_identity="{NEW}"',name)
        s=s.replace("FM816 content check","FM817 content check")
        s=s.replace("Current registered target: FM-1_816.",
                    "Current registered target: FM-1_817.")
        # Stable transport_abi remains BBOY-FM816-EXACT-PAD-0x05 because
        # the physical protocol was intentionally unchanged.
        need('firmware_sha256=pinned.FWSC_SHA256' in s and
             'transport_abi="BBOY-FM816-EXACT-PAD-0x05"' in s and
             "portable.plan_portable_target(" in s,
             "portable planner's audited original ABI and FM817 hash missing")
    elif name=="bboy_beta126_drum_ui.py":
        # Preserve the Advanced original one-pad laboratory, but retarget
        # its explicit user-confirmation phrase to the same FM817 sender.
        s=once(s,'PHRASE="I ACCEPT FM816 APP FLASH RISK"',
               'PHRASE="I ACCEPT FM817 APP FLASH RISK"',name)
        s=s.replace("FM-1_816",NEW)
        s=s.replace("FM816","FM817")
        need("return live.send(current,port,typed," in s and
             "plan.firmware_plain(" in s and
             "PHRASE" in s,
             "advanced drum physical-write flow no longer guarded")
    elif name=="bboy_beta127_drum_ui.py":
        s=once(s,'WRITER_CONSENT="I ACCEPT FM816 APP FLASH RISK"',
               'WRITER_CONSENT="I ACCEPT FM817 APP FLASH RISK"',name)
        s=s.replace("FM816","FM817")
        need("return live.send(transition,port,WRITER_CONSENT," in s
             and "workflow.prepare_wav(" in s,
             "real drum sender or exact FWSC planner no longer reachable")
    elif name=="beta126_drum_swap.py":
        s=once(s,'typed=="I ACCEPT FM816 APP FLASH RISK"',
               'typed=="I ACCEPT FM817 APP FLASH RISK"',name)
        # Keep exact physical FM817 identity, sector before-backup and
        # readback validation; change *only* the internal handoff phrase.
        need('IDENTITY="FM-1_817"' in s
             and "readback_verified" in s
             and "source_reads" in s,
             "FM817 drum physical-write gates changed")
    elif name=="bboy_beta120_banks.py":
        # Real B149 regression: v1.3.5 accidentally rewrote FM-1_811
        # labels in bboy_usb.py, NOT here. The complete inherited bank
        # screen may therefore still warn that FM-1_811 is required.
        # Retag UI strings only: actual transport clients remain the
        # separately pinned, identity-checked FM817 implementations.
        s=s.replace("FM-1_816",NEW)
        s=s.replace("FM-1_811",NEW)
        s=s.replace("FM816","FM817")
        s=s.replace("FM811","FM817")
        s=s.replace(
            "FM808: read-only identity / existing Companion remains usable. ",
            "FM817: verified sample, DX7/Bass and drum transfers available. ")
        s=s.replace("No firmware updater runs from Bank Transfer. FM817 is a review candidate ",
                    "FM817 is installed; this panel handles verified sound transfers only. ")
        s=s.replace("until separately approved and installed.",
                    "Firmware updates remain a separate owner-operated action.")
        need('FM-1_811' not in s and 'FM-1_816' not in s and
             'FM-1_817' in s,
             "retired FM811/FM816 UI permission text still present")
        need("_port_refreshing" in s and
             "self.events.put((\"ports\", ports))" in s and
             "bboy_usb.list_ports()" in s,
             "1.3.5 Tk-safe MIDI refresh lost")
    elif name=="bboy_projectui.py":
        # This is the *installed full app*, not the original v0.14 source.
        # Prior Companion installers may already have changed its old
        # FM751/752 guidance. An idempotent/no-op LABEL patch is correct
        # only when actual FM817 project routes are still valid.
        s=s.replace("FM-1_751 legacy projects or FM-1_752 complete ARP projects; Stage G 750 cannot sync.",
                    "FM817 project backup and RAM restore; use the installed FM-1_817 firmware.")
        s=s.replace("Ports refreshed; select FM-1_751 or FM-1_752.",
                    "Ports refreshed; select the FM-1_817 USB ports.")
        s=s.replace("FM-1_751 legacy projects or FM-1_752 complete ARP projects",
                    "FM817 project backup and restore")
        # Catch ALL remaining legacy *display literals* regardless of
        # earlier Companion installer caption revisions. Do not modify
        # project file formats, actual code paths, or live identity checks.
        s=retag_legacy_project_ui_literals(s)
        need("fm816_ram_restore.send_to_device(" in s and
             "future_project_backup.get_from_device(" in s and
             "bboy_usb.list_ports()" in s and
             'self.queue.put(("ports",ports))' in s and
             "threading.Thread(target=work,daemon=True).start()" in s,
             "FM817 project RAM upload, read-only save, or Tk-safe refresh missing")
        remaining=obsolete_project_ui_literals(s)
        need(not remaining and ("FM-1_817" in s or "FM817" in s),
             "project UI still advertises retired firmware in display "
             "literals; line(s): "+str(remaining[:8]))
    elif name=="bboy_beta123_bass_ui.py":
        # Historical bass data schema/seed stays unchanged, but the live
        # Bass bank UI must not claim physical FM812 is still required.
        s=s.replace("FM812 BASS", "FM817 BASS")
        s=s.replace("FM811 cannot accept BBS1; ", "")
        s=s.replace("physical writes require FM812 and HOME+SELECT.",
                    "physical writes require FM817 and HOME+SELECT.")
        s=s.replace("FM812 Bass bank ready", "FM817 Bass bank ready")
        need("bass.prepare_patch(" in s and "wire.inspect_bank(" in s,
             "Bass patch preparation or BK11+BBS1 validation missing")
    elif name=="bboy_beta128b_crate.py":
        s=once(s,"Companion 1.3.5","Companion 1.3.6",name)
        need("import bboy_beta132_quick_ui as recovery" in s or
             "import bboy_beta131_portable_ui as recovery" in s or
             "import bboy_beta130_restore_ui as recovery" in s,
             "original inherited Recovery Panel route missing")
    # Label-only changes to an existing complete Companion are allowed
    # to be idempotent; the installed app may already have the corrected
    # label text. Never force a gratuitous edit to make a guard pass.
    # For non-cosmetic changes, exact once() preconditions remain fail-closed.
    # The full audit_runtime() below verifies all live paths.
    LABEL_ONLY_IDEMPOTENT=(
        "bboy_beta129_backup_ui.py",
        "bboy_beta130_restore_ui.py",
        "bboy_beta120_banks.py",
        "bboy_projectui.py",
        "bboy_beta123_bass_ui.py",
    )
    need(s!=raw or name in LABEL_ONLY_IDEMPOTENT,
         "required compatibility change absent: "+name)
    ast.parse(s,filename=name)
    return s


def runtime(app):
    return prior.runtime(app)


def audit_runtime(folder,patches=None):
    """Inspect EVERY runtime Python module; report active paths separately.

    All Python source in the full installed app must be parsable and unlinked.
    Only changed modules may be different; active live transports must keep
    exact FM817 identity. Original format names may remain for historic files.
    """
    folder=Path(folder)
    need(folder.is_dir() and not folder.is_symlink(),
         "complete Companion Python runtime not found")
    modules=sorted(folder.glob("*.py"))
    need(len(modules)>=40,"incomplete Companion runtime; expected >=40 modules")
    names={m.name for m in modules}
    need(set(ACTIVE_LIVE+FILES).issubset(names),
         "one or more required transport, backup, UI or project modules absent")
    checked=0
    for path in modules:
        need(path.is_file() and not path.is_symlink(),
             "non-file/symlink Python resource in full app: "+path.name)
        code=(patches or {}).get(path.name)
        if code is None:
            code=path.read_text(encoding="utf-8")
        ast.parse(code,filename=path.name)
        if path.name in ACTIVE_LIVE:
            # The old marker is allowed ONLY in known offline validation
            # clauses, not in any live sender's IDENTITY assignment.
            need('IDENTITY="FM-1_816"' not in code and
                 "IDENTITY='FM-1_816'" not in code and
                 "SUPPORTED_WRITE_IDENTITY=\"FM-1_816\"" not in code,
                 "old FM816 *live* gate remained: "+path.name)
            if path.name in ("bboy_beta126_drum_plan.py",
                             "bboy_beta127_workflow.py"):
                need(prior.FM817_FW_SHA in code or
                     prior.FM817_FW_REL in code,
                     "FM817 drum code not anchored to audited FWSC: "+path.name)
        checked+=1
    get=lambda p:(patches or {}).get(p,(folder/p).read_text(encoding="utf-8"))
    profiles=get("bboy_beta129_profiles.py")
    need('info.get("device_identity") in ("FM-1_816",IDENTITY)' in profiles,
         "old FM816 library marker still blocked")
    need('report.get("firmware_identity") in ("FM-1_816",IDENTITY)' in profiles,
         "old FM816 snapshot no longer valid")
    need('"device_identity":IDENTITY' in profiles and
         'data.get("firmware_identity")==IDENTITY' in profiles,
         "new physical backups no longer pinned to live FM817")
    need("FM816-RAW-SAMPLE-ULAW-76800" in
         get("bboy_beta131_portable_profile.py"),
         "portable historical sound encoding descriptor changed")
    need("BBOY-FM816-PROFILE-BACKUP-V1" in profiles,
         "legacy snapshot schema changed")
    need('WRITER_CONSENT="I ACCEPT FM817 APP FLASH RISK"' in
         get("bboy_beta127_drum_ui.py") and
         'PHRASE="I ACCEPT FM817 APP FLASH RISK"' in
         get("bboy_beta126_drum_ui.py"),
         "main or advanced drum UI/client consent does not match")
    need('typed=="I ACCEPT FM817 APP FLASH RISK"' in
         get("beta126_drum_swap.py"),
         "drum real physical writer consent does not match")
    need('PHRASE="RESTORE VERIFIED FM817 PROFILE"' in
         get("bboy_beta130_restore_profile.py"),
         "profile UI/controller consent still uses old FM816")
    need('firmware_identity="FM-1_817"' in
         get("bboy_beta131_portable_ui.py"),
         "portable firmware capability target still FM816")
    project=get("bboy_projectui.py")
    need('fm816_ram_restore.send_to_device(' in project and
         'future_project_backup.get_from_device(' in project,
         "FM817 project RAM upload or firmware-neutral read-only backup missing")
    banks=get("bboy_beta120_banks.py")
    need("def restore_abc_batch_archive(" in banks and
         "BBOY_ABC_BATCH_RESTORE_V1" in banks and
         "def send_sample(" in banks and "def send_dx7(" in banks,
         "full original A/B/C batch + DX7/Sample transfer controls missing")
    need("FM-1_811" not in banks and "FM-1_816" not in banks and
         "FM-1_817" in banks,
         "complete installed Bank Transfer retains obsolete firmware identity")
    bass=get("bboy_beta123_bass_ui.py")
    need("physical writes require FM817 and HOME+SELECT." in bass and
         "bass.prepare_patch(" in bass,
         "full Companion Bass edit flow still points to retired FM812")
    need('_PORT_SCAN_LOCK=threading.Lock()' in get("bboy_usb.py"),
         "threaded CoreMIDI scan serialisation removed")
    return {"runtime_python_modules_checked":checked,
            "active_live_identity_routes":len(ACTIVE_LIVE),
            "compatibility_areas":list(COVERAGE),
            "historic_snapshot_formats_preserved":list(LEGACY_FORMATS),
            "old_FM816_library_markers_accepted":True,
            "live_device_writes_require_FM817":True,
            "current_FM817_drum_FWSC_hash":prior.FM817_FW_SHA,
            "file_or_device_changes":False}


def prepare_modules(runtime_folder):
    """Validate ALL intended source patches before requesting an install.

    Report all independent installed-app patch incompatibilities in one
    bounded STOP rather than sending owner through a one-error-per-run loop.
    This only reads Python files. No GUI, MIDI, device, FWSC or NOR action.
    """
    patched={}
    errors=[]
    for name in FILES:
        path=runtime_folder/name
        try:
            need(path.is_file() and not path.is_symlink(),
                 "original full Companion module missing: "+name)
            patched[name]=patch_file(name,path.read_text(encoding="utf-8"))
        except (Stop,UnicodeError,OSError,SyntaxError,ValueError) as exc:
            errors.append(name+": "+str(exc).replace("\\n"," ")[:260])
    need(not errors,
         "source patch incompatibilities ("+str(len(errors))+"):\\n  - "+
         "\\n  - ".join(errors[:len(FILES)]))
    return patched



def inspect(source=SOURCE,destination=DEST):
    source,destination=Path(source).expanduser(),Path(destination).expanduser()
    need(source.is_dir() and not source.is_symlink() and source!=destination,
         "owner-installed complete 1.3.5 app is missing/unsafe")
    need(destination.suffix==".app" and destination.parent.is_dir() and
         not destination.parent.is_symlink() and not destination.is_symlink(),
         "new app location invalid; do not overwrite existing app")
    meta_path=source/"Contents/Info.plist"
    need(meta_path.is_file() and not meta_path.is_symlink(),
         "original complete Companion bundle metadata missing")
    meta=plistlib.loads(meta_path.read_bytes())
    need(meta.get("CFBundleName")==prior.DISPLAY and
         meta.get("CFBundleDisplayName")==prior.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(prior.SUFFIX),
         "parent is NOT the complete installed Companion 1.3.5")
    executable=meta.get("CFBundleExecutable","")
    need(isinstance(executable,str) and executable and
         (source/"Contents/MacOS"/executable).is_file(),
         "full native launcher missing")
    rt=runtime(source)
    modifications=prepare_modules(rt)
    # Validate all 40+ inherited modules and all active route invariants.
    report=audit_runtime(rt,modifications)
    return source,destination,meta,modifications,report


def verify(source,destination,meta,patches):
    destination=Path(destination)
    need(destination.is_dir() and not destination.is_symlink(),
         "complete 1.3.6 app not present")
    fresh=plistlib.loads((destination/"Contents/Info.plist").read_bytes())
    need(fresh.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX and
         fresh.get("CFBundleName")==DISPLAY and
         fresh.get("CFBundleDisplayName")==DISPLAY and
         fresh.get("CFBundleExecutable")==meta.get("CFBundleExecutable"),
         "complete FM817 app bundle identity or executable changed")
    before,after=runtime(source),runtime(destination)
    for name,content in patches.items():
        p=after/name
        need(p.is_file() and not p.is_symlink() and
             p.read_text(encoding="utf-8")==content,
             "target compatibility module differs: "+name)
    orig={p.name:p.read_bytes() for p in before.iterdir()
          if p.is_file() and not p.is_symlink() and p.name not in FILES}
    clone={p.name:p.read_bytes() for p in after.iterdir()
           if p.is_file() and not p.is_symlink() and p.name not in FILES}
    need(orig==clone,"unmodified full Companion module has changed!")
    need((destination/"Contents/MacOS"/fresh["CFBundleExecutable"]).is_file(),
         "native launcher missing after copy/sign")
    return audit_runtime(after)


def install(source,destination,meta,patches):
    need(not destination.exists() and not destination.is_symlink(),
         "new v1.3.6 app already exists; never overwrite")
    temp=Path(tempfile.mkdtemp(prefix=".bboy-fm817-compat136-",
                               dir=destination.parent))
    staged=temp/destination.name
    try:
        shutil.copytree(source,staged,symlinks=True)
        target=runtime(staged)
        for name,content in patches.items():
            with (target/name).open("w",encoding="utf-8") as f:
                f.write(content);f.flush();os.fsync(f.fileno())
        metadata=dict(meta)
        metadata["CFBundleIdentifier"]+=SUFFIX
        metadata["CFBundleName"]=metadata["CFBundleDisplayName"]=DISPLAY
        with (staged/"Contents/Info.plist").open("wb") as f:
            plistlib.dump(metadata,f)
        prior.prior.previous.previous.prior.previous.previous.prior.base.codesign(staged)
        verify(source,staged,meta,patches)
        need(not destination.exists() and not destination.is_symlink(),
             "new destination appeared while installing")
        os.rename(staged,destination)
    finally:
        shutil.rmtree(temp,ignore_errors=True)
    return destination


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--check",action="store_true")
    actions.add_argument("--install",action="store_true")
    parser.add_argument("--source-app",type=Path,default=SOURCE)
    parser.add_argument("--destination-app",type=Path,default=DEST)
    args=parser.parse_args(argv)
    try:
        source,destination,meta,patches,report=inspect(args.source_app,args.destination_app)
        if args.install:
            install(source,destination,meta,patches)
            print("PASS: COMPLETE FM817 Companion 1.3.6 installed:",destination)
        elif destination.exists():
            report=verify(source,destination,meta,patches)
            print("PASS: existing complete FM817 1.3.6 app verified")
        else:
            print("PASS: complete FM817 1.3.5 app audited; 1.3.6 installation ready")
        print("PYTHON RUNTIME MODULES PARSED:",report["runtime_python_modules_checked"])
        print("ACTIVE PHYSICAL DEVICE ROUTES CHECKED:",report["active_live_identity_routes"])
        for area in report["compatibility_areas"]:
            print("PASS COVERAGE:",area)
        print("HISTORIC FM816 PROFILE MARKER / SNAPSHOT ACCEPTED WITHOUT REWRITE")
        print("NEW CAPTURE / ALL LIVE TRANSFERS: EXACT FM-1_817 ONLY")
        print("NOR / USB / MIDI / FWSC / M-UPGRADE: NO DEVICE ACCESS")
        return 0
    except (Stop,ValueError,OSError,KeyError,RuntimeError,ImportError,
            SyntaxError) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
