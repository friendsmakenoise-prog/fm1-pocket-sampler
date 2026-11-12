#!/usr/bin/env python3
"""Beta124 / FM813 read-only DRUM IN APP-BIN bridge: experimental review.

A guarded, *statically packaged* BBD1 kit at physical 0x5A000..0x91FFF
is checked at boot and, when valid, selected for 16-drum playback. Every
invalid/missing kit retains the exact original FM812 ROM drums.

This is NOT independent NOR storage and offers NO live drum swap. A runtime
write would invalidate two JLFS CRC16 entries; it is deliberately blocked.
Link/package using the Mac's native JieLi tools; NEVER flash automatically.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
PARENT_SOURCE=Path("hardware/ac791n/build/beta123_dx7_bass_nor/BBOY_Beta_1_2_3_FM812_DX7_BASS_NOR_ONLY_SOURCE_ONLY.c")
PARENT_FW=Path("hardware/ac791n/build/beta123_dx7_bass_nor/BBOY_Beta_1_2_3_FM-1_812_DX7_BASS_NOR_REVIEW_ONLY_DO_NOT_FLASH.fwsc")
OUTPUT=Path("hardware/ac791n/build/beta124_fm813_readonly_drum_bridge")
SRC="BBOY_Beta_1_2_4_FM813_DRUM_APP_READONLY_SOURCE_ONLY.c"
FIRMWARE="BBOY_Beta_1_2_4_FM-1_813_DRUM_APP_READONLY_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
REPORT="Beta124_FM813_App_Drum_Review_Report.json"
PARENT_SOURCE_SHA="56f62bacac9f8caf948a82f01250e4983c79d17d887fcef5940533748c85d18f"
PARENT_FW_SHA="e62d47cb1456b1bee5dddda90947da79722d046e2bbff423e8d5b971655038aa"
NEW_ID="FM-1_813"
OLD_ID="FM-1_812"
BRIDGE_MARK=b"B124-FM813-DRUM-APP-TAIL-READONLY-ROM-FALLBACK"

# JLFS app.bin is FIXED at [0x4120, 0x920DC), regardless of linked length.
# Keep 8KiB of firmware growth reserve between linker output and BBD1.
APP_START=0x4120
APP_END=0x920dc
BBD1_BASE=0x5a000
BBD1_END=0x92000
LINK_RESERVE=8192
MAX_LINKED=BBD1_BASE-APP_START-LINK_RESERVE

class Stop(RuntimeError):pass

def need(v,msg):
    if not v:raise Stop("STOP FM813 app-tail bridge: "+msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()

def replace_one(src,a,b,why):
    need(src.count(a)==1,why+": expected unique anchor, found "+str(src.count(a)))
    return src.replace(a,b,1)

def transform(source):
    """Keep every original u-law ROM byte for silent/error-safe fallback."""
    a="static const uint8_t *const BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT] = {"
    b="static const uint32_t BB_SAMPLE_LENGTH[BB_SAMPLE_PAD_COUNT] = {"
    source=replace_one(source,a,
        "static const uint8_t *BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT] = {",
        "original 16-u-law voice pointers")
    source=replace_one(source,b,
        "static uint32_t BB_SAMPLE_LENGTH[BB_SAMPLE_PAD_COUNT] = {",
        "original drum lengths")
    name_re=(r'static const char \*const BB_SAMPLE_NAME\[BB_SAMPLE_PAD_COUNT\]'
             r' __attribute__\(\(used\)\) = \{\n.*?\n\};\n')
    names=list(re.finditer(name_re,source,flags=re.S))
    need(len(names)==1,"original 16 voice-name registry not unique")
    at=names[0].end()
    source=(source[:at]+
        '\n/* Only build-time FM813 uses the read-only app-tail BBD1 bridge. */\n'
        '#include "beta124_app_drum_bridge.c"\n'+source[at:])
    # The exact inherited FM807 -> FM812 startup sequence is a one-line
    # *guarded* statement. Never assume bk9_check_slots is a separate line:
    # keeping this guard preserves fl_plain_window_init() ordering and ROM
    # fallback on failed flash detection, all before DMA audio initialization.
    boot_guard="    if (flash_ok) { fl_plain_window_init(); bk9_check_slots_before_audio(); }"
    new_boot=(
        "    if (flash_ok) {\n"
        "        fl_plain_window_init();\n"
        "        bk9_check_slots_before_audio();\n"
        "        b124_drum_boot_mount(); /* valid BBD1 or original ROM drums */\n"
        "    }")
    source=replace_one(source,boot_guard,new_boot,
        "FM812 guarded pre-audio NOR boot service")
    # Make source-only generation fail closed if the mount escapes startup,
    # reaches recovery mode, or occurs after actual DMA audio initialization.
    entry="void fm1_cstart(void)"
    need(source.count(entry)==1,"FM812 startup entry not unique")
    startup=source.split(entry,1)[1]
    import re as _re
    audio_calls=list(_re.finditer(r"(?m)^[ \t]*bb_audio_init\(\);[ \t]*$",startup))
    need(len(audio_calls)==1,"original actual startup audio init not unique")
    guard_at=startup.find("    if (flash_ok) {\n")
    recovery_at=startup.find("if (boot_recovery_requested())")
    validate_at=startup.find("        bk9_check_slots_before_audio();")
    mount_at=startup.find("        b124_drum_boot_mount();")
    need(0<=recovery_at<guard_at<validate_at<mount_at<audio_calls[0].start(),
         "drum BBD1 mount not guarded after recovery and BK9 or before audio")
    need(source.count('#include "beta124_app_drum_bridge.c"')==1,
         "drum read-only module not included exactly once")
    need(source.count("b124_drum_boot_mount();")==1,
         "boot mount not hooked exactly once")
    for token in ("bk11k_boot_mount();","b123_sync_bass_labels();",
                  "bk11j_usb_service()", "beta101_abc_swap_service.c",
                  "stagebe_bbu_flash_adapter.c"):
        need(source.count(token)>=1,"required FM812 DX7/Bass/ABC/projects lost: "+token)
    return source

def verified_parent(root):
    candidate=root/PARENT_SOURCE
    need(candidate.is_file() and not candidate.is_symlink(),
         "generated FM812 C source missing. Rebuild audited Beta123 locally.")
    raw=candidate.read_bytes()
    need(sha(raw)==PARENT_SOURCE_SHA,
         "FM812 C source SHA mismatch; no approximate patching")
    return raw.decode("utf-8")

# FM812 was linked from TWO generated C files in the same build
# directory. FM813 inherits the generated BK11+BBS1 validator include,
# so native linking must stage its authenticated exact bytes locally.
FM812_VALIDATOR="Beta123_BK11B_DX7_BASS_VALIDATOR.c"


def stage_fm812_validator(root, out, source):
    """Copy the exact validated FM812 Bass/DX7 C dependency to FM813.

    Independently regenerate it from the SHA-pinned BK11B core and
    compare with the successful FM812 build artifact. Never modify the
    FM812 parent, any working app, any FWSC, or the attached FM-1.
    """
    root,out=Path(root),Path(out)
    include='#include "'+FM812_VALIDATOR+'"'
    need(source.count(include)==1,
         "expected exactly one FM812 generated DX7/Bass validator include")
    sys.path.insert(0,str(root/"scripts"))
    import beta123_fm812_with_bass as b123
    need(FM812_VALIDATOR==b123.INCLUDE,
         "parent-generated Bass validator name changed")
    core=root/"hardware/ac791n/project/bk11b_bank.c"
    need(core.is_file() and not core.is_symlink(),
         "SHA-pinned BK11B validator core missing")
    expected=b123.validator(core.read_text(encoding="utf-8")).encode("utf-8")
    parent=root/b123.OUT/b123.INCLUDE
    need(parent.is_file() and not parent.is_symlink(),
         "original FM812 generated validator missing: "+str(parent))
    actual=parent.read_bytes()
    need(actual==expected,
         "FM812 validator differs from SHA-pinned BK11B+BBS1 source")
    report=root/b123.OUT/"Beta123_Bass_Review_Report.json"
    need(report.is_file() and not report.is_symlink(),
         "original FM812 Bass review report missing")
    stored=json.loads(report.read_text(encoding="utf-8"))
    need(stored.get("generated_bk11_validator_sha256")==sha(actual),
         "original FM812 report does not authenticate the validator")
    destination=out/FM812_VALIDATOR
    need(not destination.is_symlink(),
         "unsafe symlink at FM813 generated validator destination")
    if destination.exists():
        need(destination.is_file() and destination.read_bytes()==actual,
             "stale/modified FM813 validator destination; refusing overwrite")
    else:
        with destination.open("xb") as handle:
            handle.write(actual)
    need(destination.read_bytes()==actual,
         "FM813 staged DX7/Bass validator byte-check failed")
    return sha(actual)


def boundaries():
    sys.path.insert(0,str(ROOT/"scripts"))
    import stagebe_package as be
    sys.path.insert(0,str(ROOT/"companion"))
    import bboy_beta124_drum_bank as drums
    need(be.APP==APP_START and be.CFG==APP_END and
         be.APP_LEN==APP_END-APP_START,
         "manufacturer JLFS app geometry changed")
    need(drums.TOTAL_BYTES==BBD1_END-BBD1_BASE==229376,
         "BBD1 physical bank size drift")
    need(BBD1_BASE%4096==BBD1_END%4096==0,
         "BBD1 app-tail bank not 4KiB aligned")
    need(MAX_LINKED==343776 and
         BBD1_BASE>=APP_START and BBD1_END<=APP_END,
         "FM813 app-tail geometry is not exact")
    return be,drums

def layout_app_image(linked,bank):
    """Build one exact-length JLFS app.bin payload, WITHOUT any FWSC access.

    Unit-test this separately before the owner Mac invokes the JieLi linker.
    """
    _,drums=boundaries()
    need(len(linked)%4==0 and linked[:4]==bytes.fromhex("04818000"),
         "native entry/word alignment failed")
    need(len(linked)<=MAX_LINKED,
         "linker output overlaps protected 8 KiB gap or BBD1 image")
    need(linked.count(b"FM-1_994")==2 and linked.count(BRIDGE_MARK)==1,
         "native read-only bridge/identity anchors not unique")
    need(len(bank)==drums.TOTAL_BYTES,"BBD1 bytes mismatch")
    drums.inspect_image(bank)
    modified=linked.replace(b"FM-1_994",NEW_ID.encode())
    pre=BBD1_BASE-APP_START
    tail=APP_END-BBD1_END
    app=(modified+b"\xff"*(pre-len(modified))+
         bank+b"\xff"*tail)
    need(len(app)==APP_END-APP_START and
         app[pre:pre+len(bank)]==bank,
         "app.bin bank not at exact fixed and CRC-covered offset")
    need(all(byte==255 for byte in app[len(modified):pre]) and
         app[pre+len(bank):]==b"\xff"*tail,
         "bank app slack/trailing padding not FF")
    return app

def package_review_metrics(parent,firmware,linked,bank):
    """Build a testable report from exact JLFS geometry, never a stale local.

    In particular, the 220-byte space after BBD1 is a separate
    APP_END - BBD1_END constant, NOT the local `tail` defined in
    layout_app_image(). Keep report construction covered by host tests.
    """
    need(0<len(linked)<=MAX_LINKED,
         "invalid linked application size for package metrics")
    need(len(bank)==BBD1_END-BBD1_BASE,
         "drum image length drift in package metrics")
    gap=BBD1_BASE-APP_START-len(linked)
    tail=APP_END-BBD1_END
    need(gap>=LINK_RESERVE and tail==220,
         "app-tail package report geometry changed")
    return {"parent_fm812_sha256":sha(parent),
        "fwsc_sha256":sha(firmware),"linked_sha256":sha(linked),
        "linked_bytes":len(linked),"max_linked_bytes":MAX_LINKED,
        "free_before_bbd1":gap,
        "free_after_bbd1":tail,"reserved_link_margin":LINK_RESERVE,
        "drum_bank_base":hex(BBD1_BASE),"drum_bank_end_exclusive":hex(BBD1_END),
        "drum_bank_bytes":len(bank),"drum_bank_sha256":sha(bank),
        "app_crc_covers_drum_bank":True,"runtime_drum_write_enabled":False,
        "fallback_rom_drums_retained":True,
        "oem_nonflash_members_preserved":True,
        "flash_approved":False,"device_access":False}


def package_parent(root,linked,bank):
    """Strict pure in-memory package rebuild; never operate on connected FM-1."""
    be,drums=boundaries()
    sys.path.insert(0,str(root/"scripts"))
    import stageaz_fwsc as fw
    parent_file=root/PARENT_FW
    need(parent_file.is_file() and not parent_file.is_symlink(),
         "exact owner-proven FM812 rollback package missing")
    parent=parent_file.read_bytes()
    need(sha(parent)==PARENT_FW_SHA,
         "owner-proven FM812 FWSC fingerprint mismatch")
    _,items=fw.parse(parent,OLD_ID)
    old=fw.decrypt_flash(items[0]["raw"])
    rows=be.section_rows(old)
    need(rows["app"]["offset"]==APP_START-0x4000 and
         rows["app"]["length"]==be.APP_LEN and
         rows["vm"]["offset"]==0x93000 and
         rows["vm"]["length"]==0x56000 and
         rows["cfg"]["offset"]==be.CFG-0x4000,
         "FM812 JLFS descriptor geometry changed")
    need(len(linked)%4==0 and linked[:4]==bytes.fromhex("04818000"),
         "native JieLi entry/alignment required")
    need(0<len(linked)<=MAX_LINKED,
         "linked firmware consumes the BBD1 bank / 8 KiB code margin")
    need(linked.count(b"FM-1_994")==2 and linked.count(BRIDGE_MARK)==1,
         "linked firmware identity/ROM fallback marker invalid")
    need(len(bank)==drums.TOTAL_BYTES,"BBD1 raw bank length changed")
    inspected=drums.inspect_image(bank)
    need(inspected["format"]=="BBD1-HOST-ONLY",
         "invalid host drum bank")
    pre=BBD1_BASE-APP_START
    app=layout_app_image(linked,bank)
    new=bytearray(old)
    new[be.APP:be.APP+be.APP_LEN]=app
    fw.set_jlfs_crc(new,0x4020,app)
    fw.set_jlfs_crc(new,0x4000,new[0x4020:be.CFG+be.CFG_LEN])
    nr=be.section_rows(new)
    for k in rows:
        for field in ("name","offset","length","attr"):
            need(rows[k][field]==nr[k][field],
                 "JLFS descriptor mutated outside two data CRCs: "+k+"."+field)
    need(fw.crc(app)==nr["app"]["data_crc"],
         "new app.bin CRC does not cover BBD1")
    need(fw.crc(new[0x4020:be.CFG+be.CFG_LEN])==nr["area"]["data_crc"],
         "new app-area CRC inconsistent")
    need(new[:0x4000]==old[:0x4000] and new[be.CFG:]==old[be.CFG:],
         "bootloader / CFG / OEM VM / user NOR changed")
    allow={0x4000,0x4001,0x4002,0x4003,
           0x4020,0x4021,0x4022,0x4023}
    need(all(i in allow or be.APP<=i<be.CFG
             for i,(a,b) in enumerate(zip(old,new)) if a!=b),
         "unapproved plaintext flash region changed")
    need(new[be.APP+pre:be.APP+pre+len(bank)]==bank,
         "drum image not byte-exact in packaged app")
    logical,_=fw.parse(parent,OLD_ID)
    firmware=fw.rewrap(parent,logical,fw.encrypt_flash(bytes(new)),NEW_ID)
    _,new_items=fw.parse(firmware,NEW_ID)
    plain=fw.decrypt_flash(new_items[0]["raw"])
    need(plain==bytes(new),"UFW decrypt/re-encrypt roundtrip changed flash")
    need([x["raw"] for x in items[1:]]==[x["raw"] for x in new_items[1:]],
         "OEM UFW non-flash members changed")
    need(fw.crc(plain[be.APP:be.APP+be.APP_LEN])==
         be.section_rows(plain)["app"]["data_crc"],
         "final decoded app.bin CRC failed")
    return firmware,package_review_metrics(parent,firmware,linked,bank)

def build(root=ROOT,*,link=False,package=False,kit_path=None):
    root=Path(root).resolve()
    be,drums=boundaries()
    source=verified_parent(root)
    changed=transform(source)
    out=root/OUTPUT
    need(not out.is_symlink(),"unsafe build folder symlink")
    out.mkdir(parents=True,exist_ok=True)
    src=out/SRC
    need(not src.is_symlink(),"unsafe source output symlink")
    src.write_text(changed,encoding="utf-8")
    # The original FM812 compiler found this generated include beside
    # its C file; FM813 compiles in a new folder and MUST stage it.
    validator_sha=stage_fm812_validator(root,out,changed)
    report={"stage":"Beta 1.2.4","firmware_identity":NEW_ID,
        "status":"SOURCE ONLY — NO PHYSICAL DRUM WRITES",
        "parent_source_sha256":PARENT_SOURCE_SHA,
        "generated_source_sha256":sha(changed.encode()),
        "staged_fm812_bass_validator_sha256":validator_sha,
        "staged_fm812_bass_validator":str(out/FM812_VALIDATOR),
        "read_only_boot_mount":True,"fallback_rom":True,
        "device_access":False,"flash_approved":False}
    if link:
        import stagebk9_factory_free as bk9
        result={}
        bk9.actual_link(root,out,src,result)
        need(result.get("result")=="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
             "native JieLi linker failed")
        app=(out/"StageBK9_FM808_APP_LINK_ONLY.bin").read_bytes()
        need(len(app)<=MAX_LINKED,
             "native JieLi output grew into the static BBD1 bank/8KiB reserve")
        need(app.count(BRIDGE_MARK)==1 and app.count(b"FM-1_994")==2,
             "drum mount linked marker or identity absent")
        need(result.get("ram_remaining",0)>=3072,
             "RAM remaining below 3KiB gate")
        report.update(status="NATIVE JIELI LINKED SOURCE REVIEW ONLY",
                      linked_app_sha256=sha(app),
                      linked_bytes=len(app),
                      linked_ram_free_bytes=result["ram_remaining"])
    if package:
        need(kit_path is not None,"--package-review-only requires --kit .bbdk")
        kit=drums.Kit.load(kit_path)
        image=drums.image_from_kit(kit)
        firmware,details=package_parent(root,app,image)
        target=out/FIRMWARE
        need(not target.is_symlink(),"unsafe candidate symlink")
        target.write_bytes(firmware)
        need(sha(target.read_bytes())==sha(firmware),
             "saved review FWSC differs from exact in-memory result")
        report.update(details)
        report.update(status="INDEPENDENT JLFS/UFW REVIEW PACKAGE; DO NOT FLASH",
                      output=str(target))
    (out/REPORT).write_text(json.dumps(report,indent=2)+"\n")
    print("PASS:",report["status"])
    print("App-tail BBD1: 0x5A000..0x91FFF | 229,376 B")
    if link:
        print("Linked app:",report["linked_bytes"],
              "| RAM remaining:",report["linked_ram_free_bytes"],
              "| bridge-to-bank gap:",BBD1_BASE-APP_START-report["linked_bytes"])
    if package:print("REVIEW ONLY — NOT FLASH APPROVED:",report["output"])
    print("NO MIDI / NO APP-RUNTIME NOR WRITES / NO M-UPGRADE")
    return report

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_mutually_exclusive_group()
    modes.add_argument("--source-only",action="store_true")
    modes.add_argument("--link-review",action="store_true")
    modes.add_argument("--package-review-only",action="store_true")
    p.add_argument("--kit",type=Path,help="A verified, unmodified or edited 16-sound .bbdk file")
    p.add_argument("--repo",type=Path,default=ROOT)
    args=p.parse_args(argv)
    try:
        need(not args.kit or args.package_review_only,
             "--kit only supported during review-only package generation")
        build(args.repo,link=args.link_review or args.package_review_only,
              package=args.package_review_only,kit_path=args.kit)
        return 0
    except (OSError,RuntimeError,ValueError,ImportError,KeyError) as e:
        print("STOP FM813:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
