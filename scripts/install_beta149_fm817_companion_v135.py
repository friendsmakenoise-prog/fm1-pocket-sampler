#!/usr/bin/env python3
"""Install COMPLETE 1.3.5 FM817 Companion from owner's COMPLETE 1.3.4.

No device actions. Preserve the entire Crate/Projects/record/sampler app.
Patch only exact firmware identity, independently hashed FM817 drum package,
FM816 verified historical backup acceptance, and Tk-safe MIDI port refresh.

Never overwrite the installed FM816 1.3.4 app or any backup/archive.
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
import install_beta143_fm816_project_recovery_companion as prior

SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.5 FM817 LED Stable.app"
DISPLAY="B-Boy Companion Beta 1.3.5 FM817 LED Stable"
SUFFIX=".fm817led135"
OLD_ID="FM-1_816"
NEW_ID="FM-1_817"
FM817_FW_SHA="d6b9f2ea38d4061d6c703129841b036af50c7f70017f826018e48864dcbd1b19"
ORIGINAL_FM816_FW_SHA="059ed626b03004e5e3bef67d9cfa5c3f4c9f99655b1e28cd7607c0f29a5cf840"
FM817_FW_REL=("hardware/ac791n/build/beta148_fm817_led_ui_trial/"
              "fwsc-"+FM817_FW_SHA+"/"
              "FM817_Beta148_LED_UI_OWNER_MANUAL_TRIAL_CANDIDATE.fwsc")
ID_MODULES=(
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
)
PRESENTATION_MODULES=(
    "bboy_beta128b_crate.py",
    "bboy_beta129_backup_ui.py",
    "bboy_beta130_restore_ui.py",
    "bboy_beta126_drum_ui.py",
    "bboy_projectui.py",
)
BANK="bboy_beta120_banks.py"
WORKFLOW="bboy_beta127_workflow.py"
USB="bboy_usb.py"
PATCHED=ID_MODULES+PRESENTATION_MODULES+(BANK,WORKFLOW,USB)


class Stop(RuntimeError):
    pass


def need(ok,why):
    if not ok:
        raise Stop("STOP FM817 complete Companion: "+why)


def once(text,old,new,name):
    need(text.count(old)==1,
         name+": exact patch anchor missing or duplicated ("+
         old[:95].replace("\n","\\n")+")")
    return text.replace(old,new,1)


def patch_bank(text):
    """Never enumerate CoreMIDI from a Tk callback / main-thread widget."""
    text=once(text,
              "        self.running = False\n        self._closed = False",
              "        self.running = False\n        self._port_refreshing = False\n        self._closed = False",
              BANK)
    begin=text.index("    def refresh_ports(self):")
    end=text.index("    def probe(self):",begin)
    old=text[begin:end]
    need("bboy_usb.list_ports()" in old and old.count("bboy_usb.list_ports()")==2
         and "self.port_select['values'] = available" in old,
         "original Tk synchronous MIDI polling differs")
    new='''    def refresh_ports(self):
        # Tk widgets and StringVar are MAIN THREAD ONLY.
        # RtMidi/CoreMIDI construction on the Tk callback path caused the
        # macOS 15/Python3.13 PyEval_RestoreThread crash in owner report.
        if self.running or self._port_refreshing:
            return
        self._port_refreshing = True
        self.status.set("Checking MIDI ports in background…")
        def work():
            try:
                ports = bboy_usb.list_ports()
                self.events.put(("ports", ports))
            except Exception as exc:
                self.events.put(("ports_error", str(exc)))
        threading.Thread(target=work, daemon=True).start()

    def _selected_port(self):
        # Only use cached UI values here. Never call mido/rtmidi from Tk.
        if self._port_refreshing:
            raise ValueError("MIDI refresh is still running; try again after it finishes.")
        port = self.port.get()
        known = tuple(self.port_select["values"])
        if not port or port not in known:
            raise ValueError("Press Refresh, then select the exact FM-1 MIDI port.")
        return port

'''
    text=text[:begin]+new+text[end:]
    anchor="                if kind == 'confirm':\n"
    insertion='''                if kind in ("ports", "ports_error"):
                    self._port_refreshing = False
                    if kind == "ports":
                        ports = value
                        available = sorted(set(ports.inputs).intersection(ports.outputs))
                        self.port_select["values"] = available
                        if self.port.get() not in available:
                            pair = bboy_usb.likely_pair(ports)
                            choice = (pair[0] if pair and pair[0] == pair[1]
                                      else available[0] if len(available) == 1 else "")
                            self.port.set(choice)
                        self.status.set("USB ports refreshed. Select the exact FM-1 port.")
                    else:
                        self.status.set("USB ports unavailable: "+str(value))
                elif kind == 'confirm':
'''
    text=once(text,anchor,insertion,BANK)
    need(text.count("bboy_usb.list_ports()")==1 and
         "threading.Thread(target=work, daemon=True).start()" in text,
         "port scan still runs on Tk callback")
    return text



def patch_project_ui(text):
    """Move Project Sync CoreMIDI enumeration off Tk callbacks as well.

    Full Companion has TWO independent refresh buttons/timers. Fixing Bank
    Transfer alone does not remove this second Tk->RtMidi reentrancy.
    """
    text=once(text,
              "self.queue=queue.Queue();self.working=False",
              "self.queue=queue.Queue();self.working=False;self._port_refreshing=False",
              "bboy_projectui.py")
    a=text.index("    def refresh(self):")
    b=text.index("    def _begin(self,action,worker):",a)
    old=text[a:b]
    need("bboy_usb.list_ports()" in old and
         "self.inbox['values']=ports.inputs" in old,
         "old synchronous Project Sync MIDI refresh differs")
    replacement='''    def refresh(self):
        if self.working or self._port_refreshing:
            return
        self._port_refreshing=True
        self.status.set("Checking FM-1 MIDI ports in background…")
        def work():
            try:
                ports=bboy_usb.list_ports()
                self.queue.put(("ports",ports))
            except Exception as exc:
                self.queue.put(("ports_error",str(exc)))
        threading.Thread(target=work,daemon=True).start()

'''
    text=text[:a]+replacement+text[b:]
    marker="                if kind=='progress':\n"
    revised='''                if kind in ("ports","ports_error"):
                    self._port_refreshing=False
                    if kind=="ports":
                        ports=payload
                        self.inbox["values"]=ports.inputs
                        self.outbox["values"]=ports.outputs
                        pair=bboy_usb.likely_pair(ports)
                        if self.in_var.get() not in ports.inputs:
                            self.in_var.set(pair[0] if pair else "")
                        if self.out_var.get() not in ports.outputs:
                            self.out_var.set(pair[1] if pair else "")
                        self.status.set("FM817 MIDI ports refreshed; choose FM-1 IN/OUT.")
                    else:
                        self.status.set("MIDI port refresh failed: "+str(payload))
                elif kind=='progress':
'''
    text=once(text,marker,revised,"bboy_projectui.py")
    need(text.count("bboy_usb.list_ports()")==1 and
         'threading.Thread(target=work,daemon=True).start()' in text,
         "Project Sync MIDI enumeration still unsafe on main Tk thread")
    return text



def patch_usb(text):
    """Serialise simultaneous startup Project/Bank Transfer port refreshes.

    This intentionally does not rewrite actual MIDI physical I/O paths.
    """
    text=once(text,
              "import dataclasses\nimport time\n",
              "import dataclasses\nimport time\nimport threading\n",
              USB)
    before="""def list_ports()->MidiPorts:
    mido=_mido()
    return MidiPorts(tuple(mido.get_input_names()),tuple(mido.get_output_names()))
"""
    after="""_PORT_SCAN_LOCK=threading.Lock()

def list_ports()->MidiPorts:
    # Two GUI pages refresh from workers on initial startup. RtMidi
    # enumeration is serialised, and never driven from a Tk callback.
    with _PORT_SCAN_LOCK:
        mido=_mido()
        return MidiPorts(tuple(mido.get_input_names()),
                         tuple(mido.get_output_names()))
"""
    text=once(text,before,after,USB)
    need(text.count("def list_ports()->MidiPorts:")==1 and
         text.count("_PORT_SCAN_LOCK=threading.Lock()")==1,
         "USB port enumerator changed unexpectedly")
    return text


def patch_file(name,content):
    need(name in PATCHED,"unapproved Companion source mutation: "+name)
    src=content
    if name in ID_MODULES:
        need(src.count(OLD_ID)>=1 and NEW_ID not in src,
             "expected FM816 identity absent in "+name)
        src=src.replace(OLD_ID,NEW_ID)
    elif name in PRESENTATION_MODULES:
        # UI-only labels: no version gates or module file names changed.
        src=src.replace(OLD_ID,NEW_ID)
    elif name==BANK:
        src=patch_bank(src)
    elif name==USB:
        src=patch_usb(src)
        # Update old hard-coded warning strings, not the wire protocol.
        src=src.replace("FM-1_811",NEW_ID)
    elif name==WORKFLOW:
        need("FIRMWARE_CANDIDATES=(" in src and
             "REPO_ROOT/" in src,
             "drum FWSC discovery no longer recognised")
        p=src.index("FIRMWARE_CANDIDATES=(")
        q=src.index("\n\nclass Stop(",p)
        src=(src[:p]+
             "FIRMWARE_CANDIDATES=(REPO_ROOT/"+repr(FM817_FW_REL)+",)"+
             src[q:])
        src=src.replace("FM-1_816",NEW_ID)
        src=src.replace("verified FM816 firmware not found",
                        "verified FM817 firmware not found")
        src=src.replace('Beta126_Drum_Backups','Beta148_FM817_Drum_Backups')

    if name=="bboy_beta126_drum_plan.py":
        src=once(src,'FWSC_SHA256="'+ORIGINAL_FM816_FW_SHA+'"',
                 'FWSC_SHA256="'+FM817_FW_SHA+'"',name)
        need("KICK_BBD1_SHA256=" in src,
             "original FM814 BBD1 bank checksum missing")
    if name=="beta126_drum_swap.py":
        src=src.replace("Beta126_Drum_Backups","Beta148_FM817_Drum_Backups")
    if name=="bboy_beta129_profiles.py":
        # Existing FM816 backup archives contain genuine, SHA-verified
        # sounds and can be RESTORED to the identical FM817 wire protocols.
        # Only file-reader validation accepts historical firmware identity.
        before='report.get("firmware_identity")==IDENTITY and'
        after='report.get("firmware_identity") in ("FM-1_816",IDENTITY) and'
        src=once(src,before,after,name)
    if name=="bboy_beta130_restore_profile.py":
        src=once(src,'report.get("firmware_identity")==IDENTITY,',
                 'report.get("firmware_identity") in ("FM-1_816",IDENTITY),',name)
        # The risk acceptance phrase is deliberately unchanged: this
        # string is wired to the parent 1.3.4 restore UI code path.
        need('PHRASE="RESTORE VERIFIED FM816 PROFILE"' in src,
             "profile restore consent contract changed")
    if name=="bboy_projectui.py":
        src=patch_project_ui(src)
        src=src.replace("FM816 project recalled to RAM.",
                        "FM817 project recalled to RAM.")
    if name=="bboy_beta128b_crate.py":
        src=src.replace("Companion 1.3.4","Companion 1.3.5")
    if name=="bboy_beta126_drum_ui.py":
        src=src.replace("FM816 drum","FM817 drum")
    if name=="bboy_beta130_restore_ui.py":
        src=src.replace("Reading physical FM816 sound banks twice.",
                        "Reading physical FM817 sound banks twice.")
    ast.parse(src,filename=name)
    return src


def runtime(app):
    return prior.runtime(app)


def inspect(source=SOURCE,destination=DEST):
    source,destination=Path(source).expanduser(),Path(destination).expanduser()
    need(source.is_dir() and not source.is_symlink() and
         source != destination and not destination.is_symlink(),
         "original complete 1.3.4 FM816 app missing or unsafe")
    need(destination.suffix==".app" and destination.parent.is_dir() and
         not destination.parent.is_symlink(),
         "destination must be separate .app under existing folder")
    info_path=source/"Contents/Info.plist"
    need(info_path.is_file() and not info_path.is_symlink(),
         "source Companion Info.plist missing")
    info=plistlib.loads(info_path.read_bytes())
    need(info.get("CFBundleName")==prior.DISPLAY and
         info.get("CFBundleDisplayName")==prior.DISPLAY and
         isinstance(info.get("CFBundleIdentifier"),str) and
         info["CFBundleIdentifier"].endswith(prior.SUFFIX),
         "source isn't the complete installed Companion 1.3.4")
    exe=info.get("CFBundleExecutable","")
    need(bool(exe) and (source/"Contents/MacOS"/exe).is_file(),
         "native Mac launcher missing")
    directory=runtime(source)
    need(directory.is_dir() and not directory.is_symlink(),
         "full Companion runtime missing")
    all_required=PATCHED+("bboy_companion.py","bboy_projectsync.py",
                          "bboy_beta132_quick_ui.py",
                          "bboy_beta131_portable_profile.py",
                          "bboy_beta124_abc_batch_restore.py",
                          "bboy_usb.py","bboy_beta126_drum_wire.py",
                          "bboy_beta137_project_backup.py")
    for name in all_required:
        p=directory/name
        need(p.is_file() and not p.is_symlink(),
             "complete Companion functionality missing: "+name)
    need("BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER" in
         (directory/"bboy_companion.py").read_text(),
         "this is not the full Companion with Bank Transfer")
    modified={}
    for name in PATCHED:
        src=(directory/name).read_text(encoding="utf-8")
        updated=patch_file(name,src)
        need(updated != src,"unexpected no-op on required patch "+name)
        modified[name]=updated
    return source,destination,info,modified


def verify(source,destination,info,modified):
    source,destination=Path(source),Path(destination)
    need(destination.is_dir() and not destination.is_symlink(),
         "FM817 Companion clone absent")
    meta=plistlib.loads((destination/"Contents/Info.plist").read_bytes())
    need(meta.get("CFBundleIdentifier")==info["CFBundleIdentifier"]+SUFFIX and
         meta.get("CFBundleName")==DISPLAY and
         meta.get("CFBundleDisplayName")==DISPLAY and
         meta.get("CFBundleExecutable")==info.get("CFBundleExecutable"),
         "FM817 clone metadata changed unexpectedly")
    sr,dr=runtime(source),runtime(destination)
    for name,text in modified.items():
        target=dr/name
        need(target.is_file() and not target.is_symlink() and
             target.read_text(encoding="utf-8")==text,
             "patched identity/GUI/firmware file mismatch: "+name)
    before={x.name:x.read_bytes() for x in sr.iterdir()
            if x.is_file() and not x.is_symlink() and x.name not in PATCHED}
    after={x.name:x.read_bytes() for x in dr.iterdir()
           if x.is_file() and not x.is_symlink() and x.name not in PATCHED}
    need(before==after,"unrelated full Companion sound/project module modified")
    need((destination/"Contents/MacOS"/meta["CFBundleExecutable"]).is_file(),
         "native Companion executable missing")
    return True


def install(source,destination,info,modified):
    need(not destination.exists() and not destination.is_symlink(),
         "FM817 clone already exists; never overwrite any installed Companion")
    tmp=Path(tempfile.mkdtemp(prefix=".bboy-fm817-v135-",dir=destination.parent))
    staged=tmp/destination.name
    try:
        shutil.copytree(source,staged,symlinks=True)
        rt=runtime(staged)
        for name,content in modified.items():
            with (rt/name).open("w",encoding="utf-8") as output:
                output.write(content)
                output.flush()
                os.fsync(output.fileno())
        meta=dict(info)
        meta["CFBundleIdentifier"]+=SUFFIX
        meta["CFBundleName"]=meta["CFBundleDisplayName"]=DISPLAY
        with (staged/"Contents/Info.plist").open("wb") as output:
            plistlib.dump(meta,output)
        prior.previous.previous.prior.previous.previous.prior.base.codesign(staged)
        verify(source,staged,info,modified)
        need(not destination.exists() and not destination.is_symlink(),
             "new destination appeared during install")
        os.rename(staged,destination)
    finally:
        shutil.rmtree(tmp,ignore_errors=True)
    return destination


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    g=parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--check",action="store_true")
    g.add_argument("--install",action="store_true")
    parser.add_argument("--source-app",type=Path,default=SOURCE)
    parser.add_argument("--destination-app",type=Path,default=DEST)
    args=parser.parse_args(argv)
    try:
        source,destination,info,modified=inspect(args.source_app,args.destination_app)
        if args.install:
            install(source,destination,info,modified)
            print("PASS: complete FM817 Companion 1.3.5 separately installed:",destination)
        elif destination.exists():
            verify(source,destination,info,modified)
            print("PASS: complete FM817 Companion 1.3.5 installed clone verified")
        else:
            print("PASS: current full FM816 1.3.4 app verified; FM817 clone ready")
        print("FM817: A/B/C, DX7/Bass, drum, sound-backup and BBP1 RAM project identity patched")
        print("HISTORIC FM816: only SHA-verified sound backups may be reused")
        print("DRUM: requires exact SHA-pinned FM817 candidate, not prior FM816 app")
        print("GUI: RtMidi port refresh executes in worker, never in Tk callback")
        print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO DEVICE WRITES")
        return 0
    except (Stop,ValueError,OSError,KeyError,ImportError,RuntimeError) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
