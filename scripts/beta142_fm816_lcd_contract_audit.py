#!/usr/bin/env python3
"""Beta142: independent read-only audit of Beta141's exact SPI1 lcd_blit ABI.

Checks physical-source provenance in the PINNED local Sloop FM1 HAL, not
just the static name/signature of an arbitrary vendor library. Confirms
the original driver's nonzero x, variable width and tightly packed DMA
contract, plus verifies the owner's Beta141 ELF report/native BIN/source
are byte-exact to the claimed SHA-256 before interpreting link totals.

NO compilation, no firmware package, no hardware, no MIDI/USB/NOR writes.
This audit does not measure LCD speed or approve device flashing.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
SYSROOT=ROOT/"hardware/ac791n/.deps/sloop-fm1"
OUT=ROOT/"hardware/ac791n/build/beta141_fm816_narrow_home_review"
LINK="Beta141_Narrow_Home_Link_Review.json"
SOURCE="B141_FM816_Narrow_Home_REVIEW_ONLY_DO_NOT_FLASH.c"
NATIVE="StageBK9_FM808_APP_LINK_ONLY.bin"
ELF="StageBK9_FM808_REVIEW_ONLY.elf"
PIN="d691ba7b2d922f1a1f41a3622cffe29ce41c5506"
PARENT_HASH="220c3ce6dba6512e12baaca9151b623ff9d8ceec1ccd805119b1bca84576ac14"
FM816_HASH="d759b76f6b5699ba5e9d4db2420e6a237b5ea271ec5873aceeb59034b4814c61"
B141_NATIVE_HASH="34d6a1e62f03dc37116edf0df6711e76c2cdbfdfa2b87d5424dda49c1b1f2aa6"
B141_SOURCE_HASH="483343d482067cee1bd399f0cb724dbb65b1f169acd43389ab2873f38d66cd1b"
# Git blob SHA-1 for the exact PUBLIC pinned sources, not hypothetical vendor code.
DRIVER_BLOB="a337a3cbc4c81a7faa1cd1b6705b62500e1f3bdb"
HAL_BLOB="72e0f2db0ac1767f88fd1488144710d27bb4fe6b"


class Stop(RuntimeError):
    pass


def need(ok, why):
    if not ok:
        raise Stop("STOP B142 LCD ABI audit: "+why)


def blob_sha1(data: bytes) -> str:
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()


def file_sha256(path:Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_lcd_contract(root=ROOT, *, git_head=None):
    """The local JieLi linker must use exactly the pinned Sloop LCD code."""
    deps=Path(root)/"hardware/ac791n/.deps/sloop-fm1"
    driver=deps/"firmware/src/lcd.c"
    hal=deps/"firmware/hal/fm1_lcd_hw.h"
    need(driver.is_file() and not driver.is_symlink()
         and hal.is_file() and not hal.is_symlink(),
         "pinned local Sloop lcd.c / HAL header missing")
    if git_head is None:
        p=subprocess.run(
            ["git","-C",str(deps),"rev-parse","HEAD"],capture_output=True,
            text=True,timeout=10,check=False)
        need(p.returncode==0, "cannot identify pinned local Sloop commit")
        git_head=p.stdout.strip()
    need(git_head==PIN,"local Sloop commit differs from reviewed LCD ABI")
    raw1=driver.read_bytes();raw2=hal.read_bytes()
    need(blob_sha1(raw1)==DRIVER_BLOB and blob_sha1(raw2)==HAL_BLOB,
         "LCD driver or SPI1 HAL content differs from reviewed pinned source")
    source=raw1.decode("utf-8")
    # Reconfirm geometry *in addition to* exact blob hash so a reviewer
    # can understand what makes a narrow x > 0 transfer safe.
    checks=(
        "static void lcd_blit(uint32_t x, uint32_t y, uint32_t w, uint32_t h, const uint16_t *px)",
        "lcd_window(x, y, x + w - 1u, y + h - 1u);",
        "lcd_data(px, w * h * 2u);",
        "lcd_cmd(0x2A);",
        "lcd_cmd(0x2B);",
        "lcd_cmd(0x2C);",
        "lcd_sync();",
        "lcd_busy = 1;",
    )
    for anchor in checks:
        need(source.count(anchor)>=1,"LCD variable-rectangle semantics missing: "+anchor)
    header=raw2.decode("utf-8")
    need("#define FM1_LCD_SPI_CON (*(volatile uint32_t *)0x11D00u)" in header
         and "#define FM1_LCD_SPI_CNT (*(volatile uint32_t *)0x11D10u)" in header,
         "SPI1 DMA register geometry differs from expected hardware")
    return {
        "sloop_commit":git_head, "lcd_driver_blob_sha1":blob_sha1(raw1),
        "lcd_hal_blob_sha1":blob_sha1(raw2),
        "rectangle_window_x_supported":True,
        "rectangle_window_y_supported":True,
        "dma_bytes_equal_width_times_height_times_two":True,
        "strictly_read_only":True,
    }


def verify_link_report(report: dict, out:Path=OUT):
    """Require matching actual source and native bytes, not JSON-only claims."""
    for field, expected in (
        ("firmware_identity","FM-1_816"),
        ("stage","BETA141-NARROW-HOME"),
        ("status","MAC JIELI LINK PASS; NARROW HOME REVIEW ONLY; NOT FLASH APPROVED"),
        ("parent_beta138_native_sha256",PARENT_HASH),
        ("baseline_fm816_native_sha256",FM816_HASH),
        ("lcd_double_buffer_bytes",15360),
        ("lcd_band_rows",16),
        ("protected_functions_byte_exact",15),
        ("native_app_bytes",345184),
        ("linked_static_ram_free",11152),
        ("app_to_BBD1_gap_bytes",6784),
        ("delta_app_vs_beta138",400),
        ("delta_free_ram_vs_beta138",-32),
    ):
        need(report.get(field)==expected,
             "linked report field drift "+field)
    for field in ("flash_approved","device_access","physical_writes"):
        need(report.get(field) is False,
             "candidate attempts/claims firmware/device use: "+field)
    need(report.get("double_buffered") is True,
         "LCD buffers no longer double buffered")
    need(report.get("full_width_fallback")==
         "every ordinary redraw including waveforms and sequencers",
         "legacy full-width waveform/sequencer protection absent")
    need(report.get("narrow_event")=="HOME START/STOP ONLY: x184..239, y0..31",
         "Home event scope differs from reviewed source")
    sections=report.get("elf_sections")
    need(isinstance(sections,dict)
         and sections.get(".bss")==86784
         and sections.get(".data")==356
         and sections.get(".ram_text")==9500
         and sections.get(".text")==335328,
         "linked ELF sections changed from reviewed measurements")
    need(report.get("source_sha256")==B141_SOURCE_HASH
         and report.get("native_sha256")==B141_NATIVE_HASH,
         "Beta141 actual generated source/native fingerprint differs from owner result")
    for field in ("source_sha256","native_sha256"):
        need(isinstance(report.get(field),str)
             and re.fullmatch("[0-9a-f]{64}",report[field]) is not None,
             "invalid SHA-256 report field "+field)
    out=Path(out)
    for file,field in ((SOURCE,"source_sha256"),(NATIVE,"native_sha256")):
        candidate=out/file
        need(candidate.is_file() and not candidate.is_symlink(),
             "review artifact missing for independent byte check: "+file)
        need(file_sha256(candidate)==report[field],
             "local link artifact SHA-256 mismatch: "+file)
    need((out/NATIVE).stat().st_size==report["native_app_bytes"],
         "native binary size differs from linked report")
    native_data=(out/NATIVE).read_bytes()
    need(native_data.count(b"FM-1_994")==2,
         "linked FM816 program version markers are missing")
    candidate_source=(out/SOURCE).read_text(encoding="utf-8")
    need(candidate_source.count("bb141_home_transport_dirty();")==2
         and candidate_source.count("bb141_pack_strip(buf,bb141_prepared_x,bb141_prepared_w);")==1
         and candidate_source.count("bb141_full_physical((uint16_t)bit)")==1,
         "narrow-only Home and DMA cancellation markers differ")
    elf=out/ELF
    need(elf.is_file() and not elf.is_symlink(),
         "original native reviewed ELF missing or corrupt")
    with elf.open("rb") as handle:
        magic=handle.read(4)
    need(magic==b"\x7fELF", "ELF header does not match linked format")
    need(345184+6784==351968
         and 344784+7184==351968,
         "BBD1 boundary calculation inconsistent")
    return {
        "linked_native_bytes":report["native_app_bytes"],
        "linked_free_static_ram":report["linked_static_ram_free"],
        "delta_native_vs_beta138":report["delta_app_vs_beta138"],
        "delta_free_static_ram_vs_beta138":report["delta_free_ram_vs_beta138"],
        "app_gap_to_BBD1":report["app_to_BBD1_gap_bytes"],
        "lcd_double_buffer_bytes":report["lcd_double_buffer_bytes"],
        "min_app_margin_passed":report["app_to_BBD1_gap_bytes"]>=4096,
        "min_static_ram_reserve_passed":report["linked_static_ram_free"]>=3072,
        "actual_C_and_BIN_sha256_match_report":True,
        "native_elf_header_valid":True,
        "flash_approved":False,
    }


def audit(root=ROOT):
    hal=verify_lcd_contract(root)
    out=Path(root)/OUT.relative_to(ROOT)
    path=out/LINK
    need(path.is_file() and not path.is_symlink(),
         "missing linked Beta141 JSON report")
    details=json.loads(path.read_text(encoding="utf-8"))
    native=verify_link_report(details,out)
    return {"lcd_hal":hal,"native_report":native}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--review-only",action="store_true",
                    help="required: verify exact local HAL and real B141 BIN/C/ELF")
    args=ap.parse_args()
    if not args.review_only:
        ap.error("pass --review-only; this never links/flashes")
    try:
        data=audit()
        print("PASS B142: pinned local Sloop SPI1 LCD source + owner B141 link audited")
        print("  Sloop:",data["lcd_hal"]["sloop_commit"])
        print("  LCD: x/y offsets, variable width and tightly packed w*h*2 byte DMA")
        print("  Native app:",data["native_report"]["linked_native_bytes"],
              "vs B138:",data["native_report"]["delta_native_vs_beta138"])
        print("  Free static RAM:",data["native_report"]["linked_free_static_ram"],
              "vs B138:",data["native_report"]["delta_free_static_ram_vs_beta138"])
        print("  Source and native app SHA-256 match owner linked report")
        print("  Safe reserve gates PASS; physical speed and LED benefit UNTESTED")
        print("NO MIDI / NO USB / NO NOR / NO RE-LINK / NO FWSC / NO FLASH")
        return 0
    except (Stop,ValueError,KeyError,OSError,RuntimeError,subprocess.TimeoutExpired) as e:
        print("STOP:",e,file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
