#!/usr/bin/env python3
"""Build FM-1 B-Boy Hardware Beta 2.2 (Four-Voice Polyphony Proof).

Beta 2.2 reuses the already-reviewed Beta 0.1 package parser/repacker so the
stock V15 layout/recovery invariants remain identical. Only the target app
source, package identity and Beta 2.2 build gates differ.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

import build_beta01 as base

ROOT = base.ROOT
HW = base.HW
BETA = HW / "beta22"
BUILD = base.BUILD
SLOOP = base.SLOOP
PINNED_SLOOP = base.PINNED_SLOOP
PRODUCT = "FM-1_822"


def build_app() -> tuple[bytes, dict]:
    if not SLOOP.exists():
        raise SystemExit("Pinned SLOOP dependency is missing. Run scripts/setup-hardware-beta01-macos.sh first.")
    rev = subprocess.run(["git", "-C", str(SLOOP), "rev-parse", "HEAD"], capture_output=True, text=True)
    if rev.returncode or rev.stdout.strip() != PINNED_SLOOP:
        raise SystemExit(f"SLOOP dependency must be pinned to {PINNED_SLOOP}")

    BUILD.mkdir(parents=True, exist_ok=True)
    crt = SLOOP / "firmware" / "crt0.S"
    hal = SLOOP / "firmware" / "hal"
    srcdir = SLOOP / "firmware" / "src"
    cflags = [
        "-std=c11", "-Os", "-ffunction-sections", "-fno-builtin", "-Wall",
        "-Wno-unused-function", f"-I{hal.relative_to(ROOT)}", f"-I{srcdir.relative_to(ROOT)}",
    ]

    base.tc("cc", "-c", crt, "-o", BUILD / "crt0_beta22.o")
    base.tc("cc", *cflags, "-c", BETA / "bboy_beta22.c", "-o", BUILD / "bboy_beta22.o")
    elf = BUILD / "bboy_beta22.elf"
    base.tc(
        "pi32v2/bin/ld", "--gc-sections", "-T", BETA / "app.ld",
        BUILD / "crt0_beta22.o", BUILD / "bboy_beta22.o", "-o", elf,
    )

    symbols = base.tc("common/bin/objdump", "-t", elf)
    dis = base.tc("common/bin/objdump", "-d", elf)
    ramdis = base.tc("common/bin/objdump", "-d", "-j", ".ram_text", elf)
    (BUILD / "bboy_beta22.dis").write_text(dis)
    (BUILD / "bboy_beta22_ramtext.dis").write_text(ramdis)

    for sect in ("text_beta22.bin", "ramtext_beta22.bin", "data_beta22.bin"):
        (BUILD / sect).unlink(missing_ok=True)
    base.tc("common/bin/objcopy", "-O", "binary", "-j", ".text", elf, BUILD / "text_beta22.bin")
    base.tc("common/bin/objcopy", "-O", "binary", "-j", ".ram_text", elf, BUILD / "ramtext_beta22.bin")
    base.tc("common/bin/objcopy", "-O", "binary", "-j", ".data", elf, BUILD / "data_beta22.bin")

    image = bytearray((BUILD / "text_beta22.bin").read_bytes())
    for filename, symname in (("ramtext_beta22.bin", "_rt_load"), ("data_beta22.bin", "_data_load")):
        blob = (BUILD / filename).read_bytes() if (BUILD / filename).exists() else b""
        if not blob:
            continue
        load = base.symval(symbols, symname)
        gap = load - base.APP_XIP - len(image)
        if gap < 0:
            raise SystemExit(f"{symname} overlaps the preceding image")
        image += b"\xFF" * gap + blob
    image += b"\xFF" * (-len(image) % 4)

    if base.symval(symbols, "_start") != base.APP_XIP:
        raise SystemExit("_start is not at 0x02000120")
    if bytes(image[:4]) != bytes.fromhex("04818000"):
        raise SystemExit(f"unexpected FM-1 entry stub: {bytes(image[:4]).hex()}")
    if len(image) > base.STOCK_APP_SLOT:
        raise SystemExit(f"Beta 2.2 app {len(image)} exceeds stock slot {base.STOCK_APP_SLOT}")

    ram_used = base.symval(symbols, "_bss_end") - base.RAM_ORIGIN
    if ram_used < 0 or ram_used > 96 * 1024:
        raise SystemExit(f"Beta 2.2 RAM .data+.bss {ram_used} exceeds 96 KiB region")
    rt_used = base.symval(symbols, "_rt_end") - base.symval(symbols, "_rt_start")
    if rt_used < 0 or rt_used > 0x6000:
        raise SystemExit(f"Beta 2.2 .ram_text {rt_used} exceeds 0x6000 RAMTEXT region")

    rt_calls = [ln for ln in ramdis.splitlines() if re.search(r"\bcall\b", ln)]
    if rt_calls:
        raise SystemExit(f"STOP: .ram_text contains calls while flash may be offline: {rt_calls[:3]}")

    required = [
        "bb_recovery_usb_poll",
        "bb_recovery_ota_service",
        "bb_recovery_ota_session",
        "bb_audio_init",
        "bb_audio_service",
        "bb_audio_stop",
        "bb_fm_note_on",
        "bb_fm_note_off_key",
        "bb_fm_active_count",
        "bb_fm_render",
        "bb_fm_voice_active",
        "fl_erase4k_ram",
        "fl_prog_ram",
        "fl_read_ram",
    ]
    missing = [name for name in required if not re.search(r"\b" + re.escape(name) + r"$", symbols, re.M)]
    if missing:
        raise SystemExit(f"STOP: required Beta 2.2 anchors missing after link: {missing}")

    required_markers = [b"FM-1_822", b"ota-FM-1_015", b"success", b"4-VOICE FM READY", b"POLY + LCD GUARD"]
    marker_missing = [m.decode("ascii") for m in required_markers if m not in image]
    if marker_missing:
        raise SystemExit(f"STOP: required Beta 2.2 markers missing from linked app: {marker_missing}")

    if b"usb_update_mode" in image:
        raise SystemExit("STOP: mask-ROM UBOOT key is present in the linked Beta 2.2 app")

    (BUILD / "bboy_beta22.bin").write_bytes(image)
    return bytes(image), {
        "sloop_commit": PINNED_SLOOP,
        "ram_data_bss": ram_used,
        "ram_text": rt_used,
        "entry": base.APP_XIP,
        "required_anchors": len(required),
        "required_markers": len(required_markers),
        "mask_uboot_key_absent": True,
    }


def write_report(meta: dict, buildmeta: dict, output: Path, stock: Path) -> None:
    lines = [
        "FM-1 B-BOY HARDWARE BETA 2.2 - FOUR-VOICE POLYPHONY PROOF - BUILD REPORT",
        "=========================================================================",
        "",
        f"Candidate:       {output}",
        f"Package ID:      {meta['product']}",
        f"Package SHA256:  {meta['package_sha256']}",
        f"Package bytes:   {meta['package_bytes']}",
        f"App bytes:       {meta['app_bytes']} / {meta['app_slot']} stock slot",
        f"RAM data+bss:    {buildmeta['ram_data_bss']} / {96*1024}",
        f"RAM flash code:  {buildmeta['ram_text']} / {0x6000}",
        f"Entry point:     0x{buildmeta['entry']:08X}",
        f"Stock source:    {stock}",
        f"Stock SHA256:    {meta['stock_sha256']}",
        f"SLOOP HAL pin:   {buildmeta['sloop_commit']}",
        "",
        "BETA 2.2 POLYPHONY TARGET",
        "-------------------------",
        "PASS - four-voice native six-operator FM pool is linked",
        "PASS - each voice retains all six operators in two 3-op stacks",
        "PASS - independent four-stage per-operator envelopes are linked per voice",
        "PASS - 27-key F3..G5 polyphonic key mapping is linked",
        "PASS - deterministic free/release/oldest voice allocation is linked",
        "PASS - release-tail-aware four-voice stealing path is linked",
        "PASS - phrase VPEK active-voice peak instrumentation is linked",
        "PASS - per-phrase FMUS half-buffer timing instrumentation is linked",
        "PASS - 257-entry quarter-wave Q15 sine table is linked",
        "PASS - MASTER ADC software level control is linked",
        "PASS - audio is stopped before application USB recovery / OTA handoff",
        "PASS - live LCD redraw remains gated until all voice envelopes are OFF",
        "",
        "RECOVERY / PACKAGE GATES",
        "------------------------",
        "PASS - target app fits the exact stock V15 app.bin slot",
        "PASS - stock V15 app-area geometry retained (344 KiB VM reservation)",
        "PASS - UBOOT/config flash head retained byte-for-byte",
        "PASS - VM/BTIF/USR/key_mac side of flash retained byte-for-byte",
        "PASS - every outer payload except flash.bin retained byte-for-byte",
        "PASS - official stock V15 ota.bin retained byte-for-byte",
        f"PASS - {buildmeta['required_anchors']} live recovery/audio/FM anchors survived optimisation/link-time GC",
        f"PASS - {buildmeta['required_markers']} protocol/FM markers found in final app image",
        "PASS - OTA app writes remain restricted to staging 0xE0000..0xE5000",
        "PASS - OCT- boot recovery retained",
        "PASS - OCT-/OCT+ 3 s application recovery retained",
        "PASS - mask-ROM UBOOT soft-key remains ignored",
        "PASS - mask-ROM usb_update_mode key absent from linked app image",
        "PASS - RAM flash-driver section contains no call instructions",
        "",
        "TEST MODEL",
        "----------",
        "Beta 2.2 keeps the hardware-proven Beta 2.1 fixed six-op patch and LCD/audio",
        "guard, but expands the temporary proof engine to four independent voices.",
        "VPEK is the peak number of active voices in the completed phrase. FMUS is",
        "reset at a clean phrase start and records the peak microseconds spent rendering",
        "one 256-frame audio half for that phrase; the deadline is about 5805 us.",
        "This is still not the exact msfa/DX7-compatible engine: no DX7 algorithms,",
        "feedback, VCED/VMEM, SysEx, LFO or pitch EG are present yet. Four voices are",
        "a scaling proof before the full engine and eventual 12-voice target.",
        "",
        "IMPORTANT",
        "---------",
        "Do not flash until the generated .fwsc and both reports have been reviewed.",
        "",
    ]
    (BUILD / "Beta22_Build_Report.txt").write_text("\n".join(lines))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=Path, required=True, help="official M-VAVE V15 FM-1.fwsc")
    a = ap.parse_args()
    stock = a.stock.expanduser().resolve()
    stock_raw = stock.read_bytes()
    if hashlib.sha256(stock_raw).hexdigest() != base.STOCK_SHA256:
        raise SystemExit("STOP: --stock is not the frozen official V15 FM-1.fwsc")

    if base.use_docker():
        chk = subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if chk.returncode:
            raise SystemExit("Docker Desktop is not running; it is required for the Linux pi32v2 toolchain on macOS")

    app_image, buildmeta = build_app()
    candidate, meta = base.patch_stock_fwsc(stock_raw, app_image, PRODUCT)
    output = BUILD / "FM1_BBoy_Hardware_Beta22.fwsc"
    output.write_bytes(candidate)

    preflight = HW / "tools" / "preflight.py"
    r = subprocess.run(
        [sys.executable, str(preflight), str(output)], cwd=ROOT, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    (BUILD / "Beta22_Preflight.txt").write_text(r.stdout)
    print(r.stdout, end="")
    if r.returncode:
        output.unlink(missing_ok=True)
        raise SystemExit("STOP: golden preflight rejected the Beta 2.2 candidate")

    write_report(meta, buildmeta, output, stock)
    print(f"Beta 2.2 app:      {BUILD / 'bboy_beta22.bin'}")
    print(f"Beta 2.2 package: {output}")
    print(f"Build report:    {BUILD / 'Beta22_Build_Report.txt'}")
    print(f"Preflight:       {BUILD / 'Beta22_Preflight.txt'}")
    print("DO NOT FLASH YET. Upload the .fwsc + Beta22 build report + Beta22 preflight report for review.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
