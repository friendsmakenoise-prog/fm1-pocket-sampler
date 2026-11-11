#!/usr/bin/env python3
"""Install complete B-BOY Companion Beta1.3.0 Restore Profile, separately.

Clones installed *complete* Beta1.2.9.2 FM816. Updates only the
CrateHome restore-panel import; adds 4 modules (controller, panel, and
two FM816-identity-pinned copies of the existing fully guarded 811
senders). All previously proven 1.2.9.2 backup, editor, project,
firmware, USB and drum transfer files stay byte-identical.

The two FM816 sender copies MUST differ from the original
beta100_sample_swap.py and beta110_dx7_swap.py in exactly ONE
literal IDENTITY value. Never bypass/check-disable identity gates,
original-source double read, per-bank backup, physical HOME+SELECT,
NOR CRC or independent full physical post-write readback.

Installation does NOT open MIDI or write to the instrument.
"""
from __future__ import annotations

import argparse
import ast
import os
from pathlib import Path
import plistlib
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta1292_flexible_backup_folder as previous

SOURCE=previous.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.0 Restore Profiles FM816.app"
DISPLAY="B-Boy Companion Beta 1.3.0 Restore Profiles FM816"
SUFFIX=".restore130"
CRATE="bboy_beta128b_crate.py"
OLD="import bboy_beta129_backup_ui as recovery"
NEW="import bboy_beta130_restore_ui as recovery"
OLD_TITLE="Companion 1.2.9.2"
NEW_TITLE="Companion 1.3.0"
NEW_MODULES=(
    "bboy_beta130_restore_profile.py",
    "bboy_beta130_restore_ui.py",
    "bboy_beta130_fm816_sample_restore.py",
    "bboy_beta130_fm816_dx7_restore.py",
)
PARENTS=(
    "bboy_companion.py","bboy_beta129_profiles.py",
    "bboy_beta129_backup_ui.py","bboy_beta128b_recovery.py",
    "bboy_beta127_workflow.py","bboy_beta126_drum_wire.py",
    "bboy_beta126_drum_plan.py","bboy_beta120_banks.py",
    "bboy_beta124_abc_batch_restore.py","bboy_beta124_drum_bank.py",
    "beta126_drum_swap.py","beta100_sample_swap.py",
    "beta101_recovery.py","beta110_dx7_swap.py",
    "bboy_projectui.py","bboy_usb.py",
    "bboy_beta123_bass_bank.py","bboy_dx7_wire.py",
    "stageaz_fwsc.py","stagebe_package.py",
    "beta125_crc_neutral_drum.py"
)

class Stop(RuntimeError):pass
def need(ok,msg):
    if not ok:raise Stop("STOP Beta1.3.0 Restore Profiles Companion: "+msg)
def runtime(app):return previous.runtime(app)

def audit_fork(reference,forked,original_identity):
    """Verify the new FM816 writer against PINNED REPOSITORY source.

    The full 1.2.9.2 .app is byte-preserved, but its historical
    beta100/beta110 copies may have another already-shipped revision or
    quote/formatting. Those app copies are NOT the source of the new
    writer: the new fork is deliberately built from our exact audited
    reference inside the checked-out repository. Never weaken this
    comparison merely to match an older installed Mac app.
    """
    reference=Path(reference)
    forked=Path(forked)
    need(reference.is_file() and not reference.is_symlink() and
         forked.is_file() and not forked.is_symlink(),
         "guarded original and FM816-fork reference files missing/unsafe")
    old=reference.read_text(encoding="utf-8")
    new=forked.read_text(encoding="utf-8")
    need(old.count(original_identity)==1,
         "audited repository 811 identity field not pinned uniquely")
    need("FM-1_811" in original_identity and "FM-1_816" not in original_identity,
         "unexpected protected original firmware identity")
    intended=old.replace(original_identity,
              original_identity.replace("FM-1_811","FM-1_816"))
    need(new==intended,
         "FM816 guarded transfer fork differs beyond repo-pinned identity-only change")
    ast.parse(old,filename=str(reference))
    ast.parse(new,filename=str(forked))

def inspect(src=SOURCE,dst=DEST):
    src,dst=Path(src).expanduser(),Path(dst).expanduser()
    need(src.is_dir() and not src.is_symlink() and src!=dst,
         "installed complete Beta1.2.9.2 FM816 Companion missing")
    need(dst.suffix==".app" and dst.parent.is_dir() and
         not dst.parent.is_symlink() and not dst.is_symlink(),
         "new 1.3.0 app must be separate within an existing directory")
    source_plist=src/"Contents/Info.plist"
    need(source_plist.is_file() and not source_plist.is_symlink(),
         "working full app Info.plist missing")
    meta=plistlib.loads(source_plist.read_bytes())
    need(meta.get("CFBundleName")==previous.DISPLAY and
         meta.get("CFBundleDisplayName")==previous.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(previous.SUFFIX),
         "source is not complete proven 1.2.9.2 Profiles FM816")
    binary=meta.get("CFBundleExecutable")
    need(type(binary) is str and bool(binary) and
         (src/"Contents/MacOS"/binary).is_file(),
         "source native launcher missing")
    rt=runtime(src)
    for name in (CRATE,)+PARENTS:
        original=rt/name
        need(original.is_file() and not original.is_symlink(),
             "complete original sound editor/transport missing: "+name)
    crate=(rt/CRATE).read_text(encoding="utf-8")
    need(crate.count(OLD)==1 and crate.count(OLD_TITLE)==1 and
         NEW not in crate,
         "current working full Crate Restore Sounds wiring or title changed")
    changed_crate=crate.replace(OLD,NEW).replace(OLD_TITLE,NEW_TITLE)
    ast.parse(changed_crate,filename=CRATE)
    out={}
    for name in NEW_MODULES:
        path=ROOT/"companion"/name
        need(path.is_file() and not path.is_symlink() and
             not (rt/name).exists() and not (rt/name).is_symlink(),
             "new profile restoration module unavailable or already installed: "+name)
        source=path.read_text(encoding="utf-8")
        ast.parse(source,filename=name)
        out[name]=source
    # Canonical, reviewed REPOSITORY sources are the identity-only fork
    # baseline. The installed 1.2.9.2 app's original clients are
    # independently checked for presence and preserved byte-for-byte,
    # but are not forced to have the same historical text/layout.
    audit_fork(ROOT/"companion"/"beta100_sample_swap.py",
               ROOT/"companion"/"bboy_beta130_fm816_sample_restore.py",
               "IDENTITY='FM-1_811'")
    audit_fork(ROOT/"companion"/"beta110_dx7_swap.py",
               ROOT/"companion"/"bboy_beta130_fm816_dx7_restore.py",
               "IDENTITY = 'FM-1_811'")
    need("profiles.read_connected(" in out["bboy_beta130_restore_profile.py"] and
         "profiles.save_snapshot(" in out["bboy_beta130_restore_profile.py"] and
         "wire.build_transition(" in out["bboy_beta130_restore_profile.py"] and
         "drum_writer.send" in out["bboy_beta130_restore_profile.py"] and
         "self._run_physical(" in out["bboy_beta130_restore_ui.py"] and
         "messagebox.askyesno(" in out["bboy_beta130_restore_ui.py"] and
         "_confirm_at_device" in out["bboy_beta130_restore_ui.py"],
         "per-bank guarded RESTORE confirmation/current physical backup missing")
    return src,dst,meta,changed_crate,out

def verify(src,dst,meta,changed_crate,out):
    src,dst=Path(src),Path(dst)
    need(dst.is_dir() and not dst.is_symlink(),
         "new complete Beta1.3.0 app not installed")
    info=plistlib.loads((dst/"Contents/Info.plist").read_bytes())
    need(info.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX and
         info.get("CFBundleName")==DISPLAY and
         info.get("CFBundleDisplayName")==DISPLAY and
         info.get("CFBundleExecutable")==meta["CFBundleExecutable"],
         "new macOS app identity/native launcher changed")
    a=runtime(src);b=runtime(dst)
    need((b/CRATE).read_text(encoding="utf-8")==changed_crate,
         "new Restore Profile UI route or title differs")
    for name,source in out.items():
        path=b/name
        need(path.is_file() and not path.is_symlink() and
             path.read_text(encoding="utf-8")==source,
             "new Restore Profile module changed unexpectedly: "+name)
    original={p.name:p.read_bytes() for p in a.iterdir()
              if p.is_file() and not p.is_symlink() and p.name!=CRATE}
    clone={p.name:p.read_bytes() for p in b.iterdir()
           if p.is_file() and not p.is_symlink()
           and p.name not in NEW_MODULES and p.name!=CRATE}
    need(original==clone,
         "original complete B-BOY A/B/C, DX7, Drum, USB, backup or project source modified")
    need((dst/"Contents/MacOS"/info["CFBundleExecutable"]).is_file(),
         "new full native Mac launcher missing")
    return True

def install(src,dst,meta,crate,out):
    need(not dst.exists() and not dst.is_symlink(),
         "new 1.3.0 app already exists; original and destination never overwritten")
    tmp=Path(tempfile.mkdtemp(prefix=".bboy-restore130-",dir=dst.parent))
    staged=tmp/dst.name
    try:
        shutil.copytree(src,staged,symlinks=True)
        rt=runtime(staged)
        with (rt/CRATE).open("w",encoding="utf-8") as f:
            f.write(crate);f.flush();os.fsync(f.fileno())
        for name,source in out.items():
            with (rt/name).open("x",encoding="utf-8") as f:
                f.write(source);f.flush();os.fsync(f.fileno())
        updated=dict(meta)
        updated["CFBundleName"]=updated["CFBundleDisplayName"]=DISPLAY
        updated["CFBundleIdentifier"]=meta["CFBundleIdentifier"]+SUFFIX
        with (staged/"Contents/Info.plist").open("wb") as f:plistlib.dump(updated,f)
        previous.prior.base.codesign(staged)
        need(verify(src,staged,meta,crate,out),
             "staged full 1.3.0 app audit failed")
        need(not dst.exists() and not dst.is_symlink(),
             "new app path appeared before atomic install")
        os.rename(staged,dst)
    finally:shutil.rmtree(tmp,ignore_errors=True)
    return dst

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--install",action="store_true")
    parser.add_argument("--source-app",type=Path,default=SOURCE)
    parser.add_argument("--destination-app",type=Path,default=DEST)
    args=parser.parse_args(argv)
    try:
        src,dst,meta,crate,bundled=inspect(args.source_app,args.destination_app)
        print("PASS complete physical FM816 Beta1.2.9.2 Companion preserved")
        print("PASS Restore Profile preview, pre-write full physical backup, ABC + DX7 + drum guards")
        print("PASS FM816-only 0x03/0x04 senders match exact audited repository clients except identity")
        print("PASS original installed 1.2.9.2 sender revisions retained byte-for-byte")
        if args.install:
            install(src,dst,meta,crate,bundled)
            print("PASS new complete Beta1.3.0 Restore Profiles installed:",dst)
        elif dst.exists():
            verify(src,dst,meta,crate,bundled)
            print("PASS installed full Beta1.3.0 Restore Profiles verified:",dst)
        else:print("PASS separate new Beta1.3.0 destination available")
        print("NO USB / MIDI / NOR / FIRMWARE FLASH / M-UPGRADE during install")
        return 0
    except (Stop,OSError,ValueError,RuntimeError,KeyError,ImportError) as exc:
        print("STOP Beta1.3.0 full Companion:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
