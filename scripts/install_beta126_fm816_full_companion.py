#!/usr/bin/env python3
"""Install FM816 drum sender into a NEW clone of the COMPLETE Beta 1.2.5 app.

The proven FM814 Beta 1.2.5 ABC batch app is the byte-preserved parent.
Only its Bank Transfer import for the Drum Kit page is redirected to
bboy_beta126_drum_ui, which extends (not replaces) the original offline
editor. All original A/B/C, DX7+Bass, Projects, storage, recording, USB
and ABC-batch functionality stays. New Python modules are SHA-verified
and copied into the cloned native Companion runtime. NO GUI launched,
USB opened, NOR written, firmware flashed or source .app overwritten.

--check inspects only; --install creates ONE independent ad-hoc signed
B-Boy Companion Beta 1.2.6 FM816 Drum Transfer Lab.app.
"""
from __future__ import annotations
import argparse,ast,hashlib,os
from pathlib import Path
import plistlib,shutil,sys,tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta124_fm813_companion as full
import install_beta124_fm814_abc_batch_companion as previous

SOURCE=previous.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.2.6 FM816 Drum Transfer Lab.app"
DISPLAY="B-Boy Companion Beta 1.2.6 FM816 Drum Transfer Lab"
SUFFIX=".fm816.drums126"
TAB="bboy_beta120_banks.py"
ORIGINAL="import bboy_beta124_drum_ui as drum_ui\n"
REPLACEMENT="import bboy_beta126_drum_ui as drum_ui\n"
OLD_DEVICE_ID="FM-1_814"
NEW_DEVICE_ID="FM-1_816"
IDENTITY_CLIENTS=("beta100_sample_swap.py","beta101_recovery.py",
                  "beta110_dx7_swap.py")
MODULES=(
    "bboy_beta126_drum_ui.py",
    "bboy_beta126_drum_plan.py",
    "bboy_beta126_drum_wire.py",
    "beta126_drum_swap.py",
    "beta125_crc_neutral_drum.py",
    "stageaz_fwsc.py",
    "stagebe_package.py",
    "stagebe_build.py"
)
class Stop(RuntimeError):pass
def need(ok,why):
    if not ok:raise Stop("STOP complete FM816 Drum Companion: "+why)
def sha(raw):return hashlib.sha256(raw).hexdigest()

def verify_installed_v125(src):
    """Trust the installed complete 1.2.5 app directly, NOT a missing 1.2.4.

    A previously built v1.2.5 is already a complete signed app; the
    archived FM813/FM814 parent .app bundles are not needed to inspect it.
    Verify its exact bundle lineage, unchanged ABC helper, transfer gates
    and all full Companion modules independently before cloning.
    """
    info=src/"Contents/Info.plist"
    need(info.is_file() and not info.is_symlink(),
         "installed v1.2.5 Companion Info.plist missing")
    meta=plistlib.loads(info.read_bytes())
    expected_suffix=(full.SUFFIX+previous.prior.SUFFIX+previous.SUFFIX)
    name=meta.get("CFBundleIdentifier")
    need(isinstance(name,str) and name.endswith(expected_suffix) and
         meta.get("CFBundleName")==previous.DISPLAY and
         meta.get("CFBundleDisplayName")==previous.DISPLAY,
         "installed Companion is not the verified FM813->FM814->ABC v1.2.5 lineage")
    exe=meta.get("CFBundleExecutable")
    need(isinstance(exe,str) and bool(exe) and
         (src/"Contents/MacOS"/exe).is_file() and
         not (src/"Contents/MacOS"/exe).is_symlink(),
         "installed complete Companion launcher missing")
    rt=full.runtime(src)
    need(rt.is_dir() and not rt.is_symlink(),
         "installed Companion runtime missing or symlinked")
    for module in previous.FULL_MODULES+(previous.MODULE, TAB):
        p=rt/module
        need(p.is_file() and not p.is_symlink(),
             "installed complete 1.2.5 Companion module missing: "+module)
    helper=rt/previous.MODULE
    source_helper=previous.MODULE_SOURCE
    need(source_helper.is_file() and not source_helper.is_symlink() and
         helper.read_bytes()==source_helper.read_bytes(),
         "A/B/C batch helper not byte-exact to retained audited source")
    main=(rt/"bboy_companion.py").read_text(encoding="utf-8")
    need("BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER" in main,
         "installed app is not the complete Companion with all tabs")
    bank=(rt/TAB).read_text(encoding="utf-8")
    required=(
        "class BankTransferTab:",
        "bass_ui.attach(self, dx)",
        "drum_ui.attach(self, drums)",
        "def send_sample(self):",
        "def recover_sample(self):",
        "def send_dx7(self):",
        "def restore_abc_batch_archive(self):",
        "def _confirm_at_device(self):",
        "self._run_job('Restoring A+B+C from verified backup', work)",
        "FM-1_814",
        previous.ui.MARKER,
    )
    need(all(x in bank for x in required) and
         bank.count(previous.ui.MARKER)==1 and
         bank.count(ORIGINAL)==1 and REPLACEMENT not in bank,
         "installed Bank Transfer tab lacks original ABC/DX7/Bass/16-drum controls")
    ast.parse(bank,filename=TAB)
    return meta


def inspect(source=SOURCE,destination=DEST):
    src,dst=Path(source).expanduser(),Path(destination).expanduser()
    need(src.is_dir() and not src.is_symlink() and src!=dst,
         "original complete Beta 1.2.5 installed app is missing")
    need(dst.suffix==".app" and dst.parent.is_dir() and
         not dst.parent.is_symlink() and not dst.is_symlink(),
         "new app destination must be a separate safe .app path")
    # A complete installed v1.2.5 is a valid parent BY ITSELF.
    # Previous .app generations need not remain installed.
    metadata=verify_installed_v125(src)
    rt=full.runtime(src)
    tab=rt/TAB
    need(tab.is_file() and not tab.is_symlink(),"Bank Transfer tab missing")
    original=tab.read_text(encoding="utf-8")
    need(original.count(ORIGINAL)==1 and
         REPLACEMENT not in original and
         original.count("drum_ui.attach(self, drums)")==1 and
         "BBOY_ABC_BATCH_RESTORE_V1" in original and
         "def restore_abc_batch_archive(self)" in original,
         "source is NOT exact full 1.2.5 Bank Transfer + 16-pad editor")
    need(original.count(OLD_DEVICE_ID)>=1 and NEW_DEVICE_ID not in original,
         "original Bank Transfer firmware identity changed unexpectedly")
    patched=original.replace(ORIGINAL,REPLACEMENT).replace(OLD_DEVICE_ID,NEW_DEVICE_ID)
    ast.parse(patched,filename=TAB)
    bundles={}
    # Preserve every existing function, but let the clone's proven
    # A/B/C, recovery and DX7 transport clients talk to FM-1_816.
    # The source v1.2.5 files stay untouched and remain FM-1_814.
    for name in IDENTITY_CLIENTS:
        path=rt/name
        need(path.is_file() and not path.is_symlink(),
             "complete physical transfer client missing: "+name)
        content=path.read_text(encoding="utf-8")
        need(content.count(OLD_DEVICE_ID)>=1 and NEW_DEVICE_ID not in content,
             "FM814 transfer-client identity changed before clone: "+name)
        replacement=content.replace(OLD_DEVICE_ID,NEW_DEVICE_ID)
        ast.parse(replacement,filename=name)
        bundles[name]=replacement.encode("utf-8")
    for name in MODULES:
        path=ROOT/("companion" if name in (
            "bboy_beta126_drum_ui.py","bboy_beta126_drum_plan.py",
            "bboy_beta126_drum_wire.py","beta126_drum_swap.py") else "scripts")/name
        need(path.is_file() and not path.is_symlink(),
             "new Companion helper missing or symlinked: "+name)
        need(not (rt/name).exists() and not (rt/name).is_symlink(),
             "source app already contains FM816 module: "+name)
        contents=path.read_bytes()
        ast.parse(contents.decode("utf-8"),filename=name)
        bundles[name]=contents
    need(b"PHRASE=" in bundles["bboy_beta126_drum_ui.py"] and
         b"def send(" in bundles["beta126_drum_swap.py"] and
         b"FWSC_SHA256" in bundles["bboy_beta126_drum_plan.py"],
         "new drum transfer is missing risk/identity gates")
    return src,dst,metadata,patched,bundles

def verify(dest,metadata,patched,bundles):
    dest=Path(dest)
    need(dest.is_dir() and not dest.is_symlink(),"FM816 full app not installed")
    meta=plistlib.loads((dest/"Contents/Info.plist").read_bytes())
    need(meta.get("CFBundleIdentifier")==metadata["CFBundleIdentifier"]+SUFFIX and
         meta.get("CFBundleName")==DISPLAY and
         meta.get("CFBundleDisplayName")==DISPLAY,
         "new FM816 macOS bundle identity invalid")
    rt=full.runtime(dest)
    need((rt/TAB).read_text(encoding="utf-8")==patched,
         "Bank Transfer tabs or FM816 drum hook changed")
    for name,data in bundles.items():
        path=rt/name
        need(path.is_file() and not path.is_symlink() and
             path.read_bytes()==data,
             "FM816 runtime helper changed/missing: "+name)
    for name in previous.FULL_MODULES+(previous.MODULE,):
        need((rt/name).is_file() and not (rt/name).is_symlink(),
             "original complete 1.2.5 module missing: "+name)
    original_tab=patched.replace(REPLACEMENT,ORIGINAL).replace(
        NEW_DEVICE_ID,OLD_DEVICE_ID)
    need(original_tab.count(ORIGINAL)==1 and
         previous.ui.MARKER in original_tab and
         "FM-1_816" in patched and
         all(NEW_DEVICE_ID.encode() in bundles[name]
             and OLD_DEVICE_ID.encode() not in bundles[name]
             for name in IDENTITY_CLIENTS) and
         "drum_ui.attach(self, drums)" in patched and
         "bass_ui.attach(self, dx)" in patched and
         "def restore_abc_batch_archive(self)" in patched,
         "FM816 clone no longer includes ABC+DX7+Bass and 16-pad editor")
    need((dest/"Contents/MacOS"/meta["CFBundleExecutable"]).is_file(),
         "full native Companion launcher missing")
    return True

def install(src,dest,metadata,patched,bundles):
    src,dest=Path(src),Path(dest)
    need(not dest.exists() and not dest.is_symlink(),
         "new FM816 .app destination already exists; never overwrite")
    staging=Path(tempfile.mkdtemp(prefix=".bboy-fm816-drums-",dir=dest.parent))
    output=staging/dest.name
    try:
        shutil.copytree(src,output,symlinks=True)
        rt=full.runtime(output)
        need(not (rt/TAB).is_symlink(),"cloned bank transfer tab is symlink")
        (rt/TAB).write_text(patched,encoding="utf-8")
        for name,contents in bundles.items():
            target=rt/name
            if name in IDENTITY_CLIENTS:
                need(target.is_file() and not target.is_symlink(),
                     "original transfer client not safe to update in clone")
                with target.open("wb") as file:
                    file.write(contents);file.flush();os.fsync(file.fileno())
            else:
                with target.open("xb") as file:
                    file.write(contents);file.flush();os.fsync(file.fileno())
        meta=dict(metadata)
        meta["CFBundleIdentifier"]=metadata["CFBundleIdentifier"]+SUFFIX
        meta["CFBundleName"]=DISPLAY
        meta["CFBundleDisplayName"]=DISPLAY
        with (output/"Contents/Info.plist").open("wb") as file:
            plistlib.dump(meta,file)
        full.codesign(output)
        need(verify(output,metadata,patched,bundles),
             "cloned full FM816 app verification failed")
        need(not dest.exists() and not dest.is_symlink(),
             "new app destination appeared while staging")
        os.rename(output,dest)
    finally:
        shutil.rmtree(staging,ignore_errors=True)
    return dest

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    choices=parser.add_mutually_exclusive_group(required=True)
    choices.add_argument("--check",action="store_true")
    choices.add_argument("--install",action="store_true")
    parser.add_argument("--source-app",type=Path,default=SOURCE)
    parser.add_argument("--destination-app",type=Path,default=DEST)
    args=parser.parse_args(argv)
    try:
        src,dst,meta,patched,bundles=inspect(args.source_app,args.destination_app)
        print("PASS: authenticated COMPLETE Beta 1.2.5 ABC Companion + original drums")
        print("PASS: original A/B/C, DX7+Bass, recording, projects and all other tabs retained")
        print("PASS: new clone's A/B/C + DX7 identity gates retargeted to FM-1_816")
        print("PASS: isolated FM816 one-pad transfer UI + exact SHA-gated planner prepared")
        if args.install:
            need(not dst.exists(),"new FM816 Companion already installed; --check instead")
            install(src,dst,meta,patched,bundles)
            print("PASS: NEW complete Beta 1.2.6 FM816 Drum Transfer Lab installed:",dst)
        elif dst.exists():
            need(verify(dst,meta,patched,bundles),"installed full FM816 clone invalid")
            print("PASS: complete installed FM816 clone verified:",dst)
        else:
            print("PASS: clean new FM816 .app destination available:",dst)
        print("FM816 planner SHA256:",sha(bundles["bboy_beta126_drum_plan.py"]))
        print("FM816 sender SHA256:",sha(bundles["beta126_drum_swap.py"]))
        print("NO MIDI / NO NOR / NO FIRMWARE FLASH / NO M-UPGRADE / NO APP LAUNCH")
        return 0
    except (Stop,RuntimeError,OSError,ValueError,KeyError,ImportError) as exc:
        print("STOP FM816 complete Companion install:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
