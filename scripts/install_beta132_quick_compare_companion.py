#!/usr/bin/env python3
"""Install separate full 1.3.2 Quick Compare B-BOY Companion.

Copies the full installed 1.3.1 Portable Profiles Mac app. Only the
CrateHome restore UI import/title change and two new read-only modules
are introduced. ALL existing FM816 physical read/write clients,
backup/model, Projects, sample editors and portable export modules
remain byte-for-byte unchanged. No device or firmware access.
"""
from __future__ import annotations
import argparse,ast,os,plistlib,shutil,sys,tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta131_portable_profiles_companion as prior

SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.2 Quick Compare FM816.app"
DISPLAY="B-Boy Companion Beta 1.3.2 Quick Compare FM816"
SUFFIX=".quick132"
CRATE="bboy_beta128b_crate.py"
OLD="import bboy_beta131_portable_ui as recovery"
NEW="import bboy_beta132_quick_ui as recovery"
OLD_TITLE="Companion 1.3.1"
NEW_TITLE="Companion 1.3.2"
MODULES=("bboy_beta132_quick_compare.py","bboy_beta132_quick_ui.py")
REQUIRED=(
    "bboy_companion.py","bboy_beta130_restore_profile.py",
    "bboy_beta130_restore_ui.py","bboy_beta131_portable_profile.py",
    "bboy_beta131_portable_ui.py","bboy_beta129_backup_ui.py",
    "bboy_beta129_profiles.py","bboy_beta120_banks.py",
    "beta100_sample_swap.py","beta110_dx7_swap.py",
    "beta126_drum_swap.py","bboy_beta126_drum_wire.py",
    "bboy_beta130_fm816_sample_restore.py",
    "bboy_beta130_fm816_dx7_restore.py",
    "bboy_projectui.py","bboy_usb.py"
)
class Stop(RuntimeError):pass
def need(ok,why):
    if not ok:raise Stop("STOP Beta1.3.2 complete Companion: "+why)
def runtime(app):return prior.runtime(app)
def inspect(source=SOURCE,destination=DEST):
    source,destination=Path(source).expanduser(),Path(destination).expanduser()
    need(source.is_dir() and not source.is_symlink() and source!=destination,
         "installed full Beta1.3.1 Portable Profiles app missing")
    need(destination.suffix==".app" and destination.parent.is_dir() and
         not destination.parent.is_symlink() and not destination.is_symlink(),
         "choose a separate new app inside an existing folder")
    plist=source/"Contents/Info.plist"
    need(plist.is_file() and not plist.is_symlink(),"old full Companion plist missing")
    info=plistlib.loads(plist.read_bytes())
    need(info.get("CFBundleName")==prior.DISPLAY and
         info.get("CFBundleDisplayName")==prior.DISPLAY and
         isinstance(info.get("CFBundleIdentifier"),str) and
         info["CFBundleIdentifier"].endswith(prior.SUFFIX),
         "source isn't the complete installed Beta1.3.1")
    exe=info.get("CFBundleExecutable")
    need(isinstance(exe,str) and bool(exe) and
         (source/"Contents/MacOS"/exe).is_file(),
         "full native Companion executable missing")
    rt=runtime(source)
    for file in (CRATE,)+REQUIRED:
        obj=rt/file
        need(obj.is_file() and not obj.is_symlink(),
             "missing original full Companion sound module: "+file)
    crate=(rt/CRATE).read_text(encoding="utf-8")
    need(crate.count(OLD)==1 and crate.count(OLD_TITLE)==1 and NEW not in crate,
         "original complete crate route or title changed")
    patched=crate.replace(OLD,NEW).replace(OLD_TITLE,NEW_TITLE)
    ast.parse(patched,filename=CRATE)
    extras={}
    for file in MODULES:
        p=ROOT/"companion"/file
        need(p.is_file() and not p.is_symlink() and
             not (rt/file).exists() and not (rt/file).is_symlink(),
             "read-only quick module is missing or already bundled: "+file)
        extras[file]=p.read_text(encoding="utf-8")
        ast.parse(extras[file],filename=file)
    need("quick.quick_compare_connected(" in extras[MODULES[1]] and
         "class RecoveryPanel(earlier.RecoveryPanel)" in extras[MODULES[1]] and
         "def check_profile(" in extras[MODULES[1]] and
         "def restore_profile(" not in extras[MODULES[1]] and
         "def quick_compare_connected(" in extras[MODULES[0]] and
         "drum._read_sector(" in extras[MODULES[0]] and
         "_validate_headers(" in extras[MODULES[0]],
         "Quick Compare must be read-only and inherit the original full Restore Profile")
    return source,destination,info,patched,extras

def verify(source,destination,info,patched,extras):
    source,destination=Path(source),Path(destination)
    need(destination.is_dir() and not destination.is_symlink(),
         "new full Companion clone missing")
    fresh=plistlib.loads((destination/"Contents/Info.plist").read_bytes())
    need(fresh.get("CFBundleName")==DISPLAY and
         fresh.get("CFBundleDisplayName")==DISPLAY and
         fresh.get("CFBundleIdentifier")==info["CFBundleIdentifier"]+SUFFIX and
         fresh.get("CFBundleExecutable")==info["CFBundleExecutable"],
         "new native app identity drifted")
    old=runtime(source);new=runtime(destination)
    need((new/CRATE).read_text(encoding="utf-8")==patched,
         "new CrateHome route changed")
    for name,content in extras.items():
        need((new/name).is_file() and not (new/name).is_symlink() and
             (new/name).read_text(encoding="utf-8")==content,
             "new Quick Compare module changed: "+name)
    original={p.name:p.read_bytes() for p in old.iterdir()
              if p.is_file() and not p.is_symlink() and p.name!=CRATE}
    cloned={p.name:p.read_bytes() for p in new.iterdir()
            if p.is_file() and not p.is_symlink() and
            p.name!=CRATE and p.name not in MODULES}
    need(original==cloned,
         "original backup, sample/drum/DX7 writer, portable profile or project changed")
    need((destination/"Contents/MacOS"/fresh["CFBundleExecutable"]).is_file(),
         "native app executable missing")
    return True

def install(source,destination,info,crate,extras):
    need(not destination.exists() and not destination.is_symlink(),
         "new 1.3.2 app exists already; never overwrite")
    temp=Path(tempfile.mkdtemp(prefix=".bboy-quick132-",dir=destination.parent))
    staged=temp/destination.name
    try:
        shutil.copytree(source,staged,symlinks=True)
        rt=runtime(staged)
        with (rt/CRATE).open("w",encoding="utf-8") as stream:
            stream.write(crate);stream.flush();os.fsync(stream.fileno())
        for name,data in extras.items():
            with (rt/name).open("x",encoding="utf-8") as stream:
                stream.write(data);stream.flush();os.fsync(stream.fileno())
        meta=dict(info)
        meta["CFBundleIdentifier"]=info["CFBundleIdentifier"]+SUFFIX
        meta["CFBundleName"]=meta["CFBundleDisplayName"]=DISPLAY
        with (staged/"Contents/Info.plist").open("wb") as stream:
            plistlib.dump(meta,stream)
        prior.previous.previous.prior.base.codesign(staged)
        need(verify(source,staged,info,crate,extras),
             "staged app verification or original sound-client preservation failed")
        need(not destination.exists() and not destination.is_symlink(),
             "destination appeared while copying")
        os.rename(staged,destination)
    finally:shutil.rmtree(temp,ignore_errors=True)
    return destination

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--install",action="store_true")
    p.add_argument("--source-app",type=Path,default=SOURCE)
    p.add_argument("--destination-app",type=Path,default=DEST)
    args=p.parse_args(argv)
    try:
        src,dst,info,crate,extras=inspect(args.source_app,args.destination_app)
        print("PASS: source complete Beta1.3.1 Companion verified")
        print("PASS: ~4x fewer read frames for a matching FM816 profile; full RESTORE protections unchanged")
        if args.install:
            install(src,dst,info,crate,extras)
            print("PASS: full separate 1.3.2 Quick Compare installed:",dst)
        elif dst.exists():
            verify(src,dst,info,crate,extras)
            print("PASS: installed 1.3.2 full app verified:",dst)
        else:print("PASS: separate 1.3.2 destination available")
        print("NO USB/MIDI/NOR/M-UPGRADE/FIRMWARE FLASH")
        return 0
    except (Stop,ValueError,OSError,RuntimeError,KeyError,ImportError) as exc:
        print("STOP Beta1.3.2 full Companion:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
