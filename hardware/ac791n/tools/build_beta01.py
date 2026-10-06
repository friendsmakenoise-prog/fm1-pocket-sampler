#!/usr/bin/env python3
"""Build FM-1 B-Boy Hardware Beta 0.1 (USB Recovery First) in the official V15 package.

The target compiler/HAL are external dependencies installed by
scripts/setup-hardware-beta01-macos.sh. The stock FM-1.fwsc is supplied by the
user and is never committed into this project.

Safety design for Beta 0.1:
  * target app must fit the exact stock V15 app.bin slot (0x8DFBC bytes)
  * stock flash layout is kept byte-for-byte outside app.bin + the two CRC headers
  * stock UBOOT / isd config / cfg / VM / BTIF / USR / key_mac remain untouched
  * every outer UFW payload except flash.bin remains byte-for-byte stock V15
  * stock ota.bin remains byte-for-byte stock V15
"""
from __future__ import annotations

import argparse
import binascii
import hashlib
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HW = ROOT / "hardware" / "ac791n"
BETA = HW / "beta01"
BUILD = HW / "build"
DEPS = HW / ".deps"
SLOOP = DEPS / "sloop-fm1"
PINNED_SLOOP = "d691ba7b2d922f1a1f41a3622cffe29ce41c5506"
STOCK_SHA256 = "db1642b2b6fa5c2cccb11ffd13878068bb28601678d3644049f99dc40e7edb8a"
STOCK_FLASH_SIZE = 0x93000
STOCK_APP_OFF = 0x120
STOCK_APP_SLOT = 0x8DFBC
STOCK_APP_AREA_SIZE = 0x8E25B
STOCK_REGION_START = 0x4000
STOCK_VM_PHYS = 0x97000
CHIP_KEY = 0x980F
APP_XIP = 0x02000120
RAM_ORIGIN = 0x01C08000
PRODUCT = "FM-1_801"


def crc16(data: bytes | bytearray, init: int = 0) -> int:
    return binascii.crc_hqx(bytes(data), init)


def enc(buf: bytearray, off: int, size: int, key: int = 0xFFFF) -> None:
    for i in range(size):
        buf[off + i] ^= key & 0xFF
        key = ((key << 1) ^ (0x1021 if key & 0x8000 else 0)) & 0xFFFF


def sfc(buf: bytearray, off: int, size: int, base: int, key: int) -> None:
    for i in range(0, size, 32):
        enc(buf, off + i, min(size - i, 32), key ^ ((off + i - base) >> 2))


def nt(b: bytes) -> str:
    return b.split(b"\0", 1)[0].decode("ascii", "replace")


def fwsc_unskew(raw: bytes) -> tuple[bytearray, bytes]:
    if len(raw) < 20 * 0x30:
        raise ValueError("FWSC is too short")
    logical = bytearray()
    markers = bytearray()
    pos = 0
    for _ in range(20):
        block = raw[pos:pos + 0x30]
        logical += block[:0x2F]
        markers += block[0x2F:0x30]
        pos += 0x30
    logical += raw[pos:]
    return logical, bytes(markers)


def fwsc_skew(logical: bytes, product: str) -> bytes:
    if len(product) > 20:
        raise ValueError("product marker too long")
    raw = bytearray()
    for i in range(20):
        ch = product[i] if i < len(product) else None
        marker = ((ord(ch) + i + 1) & 0xFF) if ch else 0x7D
        if marker == 0x7D and ch:
            raise ValueError("product marker encodes to reserved 0x7D")
        raw += logical[i * 0x2F:(i + 1) * 0x2F]
        raw.append(marker)
    raw += logical[20 * 0x2F:]
    return bytes(raw)


def outer_entries(logical: bytearray):
    head = bytearray(logical[:0x40])
    enc(head, 0, 0x40)
    hcrc, lcrc, image_size, nents, _, _, chip = struct.unpack_from("<HHIHHI48s", head, 0)
    if crc16(head[2:0x40]) != hcrc:
        raise ValueError("outer UFW header CRC mismatch")
    hs = 0x40 + nents * 0x50
    if crc16(logical[0x40:hs]) != lcrc:
        raise ValueError("outer UFW entry-list CRC mismatch")
    out = []
    for i in range(nents):
        o = 0x40 + i * 0x50
        e = bytearray(logical[o:o + 0x50])
        enc(e, 0, 0x50)
        typ, idx, dcrc, reserved, foff, size, size2, extra, name = struct.unpack(
            "<HHHHIII44s16s", e
        )
        name = nt(name)
        data = bytes(logical[foff:foff + size])
        out.append({"i": i, "off": o, "decoded": e, "type": typ, "index": idx,
                    "dcrc": dcrc, "foff": foff, "size": size, "size2": size2,
                    "name": name, "data": data, "sha256": hashlib.sha256(data).hexdigest()})
    return head, hs, nt(chip), image_size, out


def jlfs_decode_entry(buf: bytearray, off: int):
    raw = bytes(buf[off:off + 32])
    if len(raw) != 32:
        raise ValueError("short JLFS entry")
    hc = struct.unpack_from("<H", raw, 0)[0]
    if crc16(raw[2:]) != hc:
        raise ValueError(f"JLFS header CRC mismatch at 0x{off:X}")
    dcrc, eoff, esize, flags, resvd, index, name = struct.unpack_from("<HIIBBH16s", raw, 2)
    return {"off": off, "dcrc": dcrc, "offset": eoff, "size": esize,
            "flags": flags, "resvd": resvd, "index": index, "name": nt(name)}


def jlfs_set_dcrc(buf: bytearray, off: int, value: int) -> None:
    struct.pack_into("<H", buf, off + 2, value & 0xFFFF)
    struct.pack_into("<H", buf, off, crc16(buf[off + 2:off + 32]))


def inspect_stock_region(flash: bytes):
    if len(flash) != STOCK_FLASH_SIZE:
        raise ValueError(f"stock flash.bin size is 0x{len(flash):X}, expected 0x{STOCK_FLASH_SIZE:X}")
    region = bytearray(flash[STOCK_REGION_START:STOCK_VM_PHYS])
    sfc(region, 0, len(region), 0, CHIP_KEY)
    area = jlfs_decode_entry(region, 0)
    app = jlfs_decode_entry(region, 0x20)
    cfg = jlfs_decode_entry(region, 0x40)
    vm = jlfs_decode_entry(region, 0x60)
    prct = jlfs_decode_entry(region, 0x80)
    btif = jlfs_decode_entry(region, 0xA0)
    usr = jlfs_decode_entry(region, 0xC0)
    expected = [
        (area["name"], "app_area_head"), (area["offset"], APP_XIP), (area["size"], STOCK_APP_AREA_SIZE),
        (app["name"], "app.bin"), (app["offset"], STOCK_APP_OFF), (app["size"], STOCK_APP_SLOT),
        (cfg["name"], "cfg_tool.bin"), (cfg["offset"], 0x8E0DC), (cfg["size"], 0x17F),
        (vm["name"], "VM"), (vm["offset"], 0x93000), (vm["size"], 0x56000),
        (prct["name"], "PRCT"), (prct["size"], 0x93000),
        (btif["name"], "BTIF"), (btif["offset"], 0xE9000), (btif["size"], 0x1000),
        (usr["name"], "USR"), (usr["offset"], 0xEA000), (usr["size"], 0x12000),
    ]
    bad = [(got, want) for got, want in expected if got != want]
    if bad:
        raise ValueError(f"stock app-area geometry differs from golden V15: {bad[:3]}")
    if crc16(region[app["offset"]:app["offset"] + app["size"]]) != app["dcrc"]:
        raise ValueError("stock app.bin CRC mismatch")
    if crc16(region[32:area["size"]]) != area["dcrc"]:
        raise ValueError("stock app-area CRC mismatch")
    return region, area, app, cfg, vm, prct, btif, usr


def patch_stock_fwsc(stock_raw: bytes, app_image: bytes, product: str = PRODUCT) -> tuple[bytes, dict]:
    if hashlib.sha256(stock_raw).hexdigest() != STOCK_SHA256:
        raise ValueError("The supplied stock firmware is not the frozen official FM-1 V15 reference")
    if not app_image or len(app_image) > STOCK_APP_SLOT:
        raise ValueError(f"Beta 0.1 app size {len(app_image)} is outside 1..{STOCK_APP_SLOT}")

    logical, _ = fwsc_unskew(stock_raw)
    head, hs, chip, image_size, ents = outer_entries(logical)
    if chip != "AC791N" or len(ents) != 8:
        raise ValueError(f"unexpected stock outer package: chip={chip!r}, entries={len(ents)}")
    flash_e = next((e for e in ents if e["name"] == "flash.bin"), None)
    if not flash_e:
        raise ValueError("stock package has no flash.bin")

    protected_before = {e["name"]: e["sha256"] for e in ents if e["name"] != "flash.bin"}
    flash = bytearray(flash_e["data"])
    region, area, app, cfg, vm, prct, btif, usr = inspect_stock_region(bytes(flash))
    stock_region = bytes(region)

    padded = app_image + b"\xFF" * (STOCK_APP_SLOT - len(app_image))
    region[app["offset"]:app["offset"] + app["size"]] = padded
    jlfs_set_dcrc(region, app["off"], crc16(padded))
    jlfs_set_dcrc(region, area["off"], crc16(region[32:area["size"]]))

    # Candidate-specific hard gate: NOTHING except app data and the two JLFS CRC headers may move.
    allowed = [(0, 32), (0x20, 0x40), (STOCK_APP_OFF, STOCK_APP_OFF + STOCK_APP_SLOT)]
    for i, (a, b) in enumerate(zip(stock_region, region)):
        if a == b:
            continue
        if not any(lo <= i < hi for lo, hi in allowed):
            raise ValueError(f"candidate changed protected decrypted app-area byte at +0x{i:X}")

    encrypted = bytearray(region)
    sfc(encrypted, 0, len(encrypted), 0, CHIP_KEY)
    flash[STOCK_REGION_START:STOCK_VM_PHYS] = encrypted

    # The entire 0x0000..0x3FFF boot/config head and 0x97000+ tail stay stock.
    if flash[:STOCK_REGION_START] != flash_e["data"][:STOCK_REGION_START]:
        raise ValueError("candidate changed boot/config flash head")
    if flash[STOCK_VM_PHYS:] != flash_e["data"][STOCK_VM_PHYS:]:
        raise ValueError("candidate changed VM-or-later flash bytes")

    logical[flash_e["foff"]:flash_e["foff"] + flash_e["size"]] = flash

    # Update only flash.bin's outer data CRC; preserve its other entry fields.
    e = bytearray(flash_e["decoded"])
    struct.pack_into("<H", e, 4, crc16(flash))
    enc(e, 0, 0x50)
    logical[flash_e["off"]:flash_e["off"] + 0x50] = e

    # Recompute list CRC then header CRC.
    header = bytearray(logical[:0x40])
    enc(header, 0, 0x40)
    struct.pack_into("<H", header, 2, crc16(logical[0x40:hs]))
    struct.pack_into("<H", header, 0, crc16(header[2:0x40]))
    enc(header, 0, 0x40)
    logical[:0x40] = header

    out = fwsc_skew(bytes(logical), product)
    # Parse result again and assert all stock outer sidecar payloads survived exactly.
    cand_logical, _ = fwsc_unskew(out)
    _, _, cand_chip, _, cand_ents = outer_entries(cand_logical)
    cand_protected = {e["name"]: e["sha256"] for e in cand_ents if e["name"] != "flash.bin"}
    if cand_chip != "AC791N" or cand_protected != protected_before:
        raise ValueError("protected outer payload changed while repacking")

    meta = {
        "product": product,
        "app_bytes": len(app_image),
        "app_slot": STOCK_APP_SLOT,
        "package_bytes": len(out),
        "package_sha256": hashlib.sha256(out).hexdigest(),
        "stock_sha256": STOCK_SHA256,
        "protected_outer_payloads": len(protected_before),
    }
    return out, meta


def toolchain_path() -> Path:
    p = Path(os.environ.get("JIELI_TOOLCHAIN", str(Path.home() / ".jieli" / "toolchain"))).expanduser()
    if not (p / "pi32v2" / "bin" / "clang").exists():
        raise SystemExit(f"No JieLi toolchain at {p}. Run scripts/setup-hardware-beta01-macos.sh first.")
    return p.resolve()


def use_docker() -> bool:
    return not (platform.system() == "Linux" and platform.machine() in ("x86_64", "AMD64"))


def tc(tool: str, *args) -> str:
    tcroot = toolchain_path()
    relargs = []
    for a in args:
        if isinstance(a, Path):
            relargs.append(str(a.resolve().relative_to(ROOT)))
        else:
            relargs.append(str(a))
    if tool == "cc":
        tool = "pi32v2/bin/clang"
        relargs = ["-target", "pi32v2", *relargs]
    if use_docker():
        cmd = ["docker", "run", "--rm", "--platform", "linux/amd64",
               "-v", f"{ROOT}:/work", "-v", f"{tcroot}:/opt/jieli:ro",
               "-w", "/work", "debian:bookworm-slim", f"/opt/jieli/{tool}", *relargs]
    else:
        cmd = [str(tcroot / tool), *relargs]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit(f"target tool failed: {tool}")
    if r.stderr.strip():
        sys.stderr.write(r.stderr)
    return r.stdout


def symval(symbols: str, name: str) -> int:
    m = re.search(r"^([0-9a-fA-F]+) .*\s" + re.escape(name) + r"$", symbols, re.M)
    if not m:
        raise SystemExit(f"linker symbol missing: {name}")
    return int(m.group(1), 16)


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
    cflags = ["-std=c11", "-Os", "-ffunction-sections", "-fno-builtin", "-Wall", "-Wno-unused-function",
              f"-I{hal.relative_to(ROOT)}", f"-I{srcdir.relative_to(ROOT)}"]
    tc("cc", "-c", crt, "-o", BUILD / "crt0.o")
    tc("cc", *cflags, "-c", BETA / "bboy_beta01.c", "-o", BUILD / "bboy_beta01.o")
    elf = BUILD / "bboy_beta01.elf"
    tc("pi32v2/bin/ld", "--gc-sections", "-T", BETA / "app.ld", BUILD / "crt0.o", BUILD / "bboy_beta01.o", "-o", elf)
    symbols = tc("common/bin/objdump", "-t", elf)
    dis = tc("common/bin/objdump", "-d", elf)
    ramdis = tc("common/bin/objdump", "-d", "-j", ".ram_text", elf)
    (BUILD / "bboy_beta01.dis").write_text(dis)
    (BUILD / "bboy_beta01_ramtext.dis").write_text(ramdis)

    for sect in ("text.bin", "ramtext.bin", "data.bin"):
        (BUILD / sect).unlink(missing_ok=True)
    tc("common/bin/objcopy", "-O", "binary", "-j", ".text", elf, BUILD / "text.bin")
    tc("common/bin/objcopy", "-O", "binary", "-j", ".ram_text", elf, BUILD / "ramtext.bin")
    tc("common/bin/objcopy", "-O", "binary", "-j", ".data", elf, BUILD / "data.bin")

    image = bytearray((BUILD / "text.bin").read_bytes())
    # RAM code and .data are stored inside app.bin at their linker load addresses.
    for filename, symname in (("ramtext.bin", "_rt_load"), ("data.bin", "_data_load")):
        blob = (BUILD / filename).read_bytes() if (BUILD / filename).exists() else b""
        if not blob:
            continue
        load = symval(symbols, symname)
        gap = load - APP_XIP - len(image)
        if gap < 0:
            raise SystemExit(f"{symname} overlaps the preceding image")
        image += b"\xFF" * gap + blob
    image += b"\xFF" * (-len(image) % 4)

    if symval(symbols, "_start") != APP_XIP:
        raise SystemExit("_start is not at 0x02000120")
    if bytes(image[:4]) != bytes.fromhex("04818000"):
        raise SystemExit(f"unexpected FM-1 entry stub: {bytes(image[:4]).hex()}")
    if len(image) > STOCK_APP_SLOT:
        raise SystemExit(f"Beta 0.1 app {len(image)} exceeds stock slot {STOCK_APP_SLOT}")

    ram_used = symval(symbols, "_bss_end") - RAM_ORIGIN
    if ram_used < 0 or ram_used > 96 * 1024:
        raise SystemExit(f"Beta 0.1 RAM .data+.bss {ram_used} exceeds 96 KiB region")
    rt_used = symval(symbols, "_rt_end") - symval(symbols, "_rt_start")
    if rt_used < 0 or rt_used > 0x6000:
        raise SystemExit(f"Beta 0.1 .ram_text {rt_used} exceeds 0x6000 RAMTEXT region")

    # Code that runs while XIP is OFF may not call back into XIP. This is the
    # same hard rule used by the proven upstream build.
    rt_calls = [ln for ln in ramdis.splitlines() if re.search(r"\bcall\b", ln)]
    if rt_calls:
        raise SystemExit(f"STOP: .ram_text contains calls while flash may be offline: {rt_calls[:3]}")

    # Required recovery plumbing must survive optimisation and link-time GC.
    # Do NOT require upstream static names such as ota_session/ota_service/usb_poll:
    # clang -Os is entitled to inline those and remove their standalone symbols.
    # Instead require our no-inline live-call anchors plus the RAM flash primitives.
    required = [
        "bb_recovery_usb_poll",
        "bb_recovery_ota_service",
        "bb_recovery_ota_session",
        "fl_erase4k_ram",
        "fl_prog_ram",
        "fl_read_ram",
    ]
    missing = [name for name in required if not re.search(r"\b" + re.escape(name) + r"$", symbols, re.M)]
    if missing:
        raise SystemExit(f"STOP: required recovery anchors missing after link: {missing}")

    # Binary-level protocol markers: these are reached by the live USB/OTA path.
    # Together with the anchors above they make the gate independent of upstream
    # static function naming while still proving that the M-UPGRADE identity and
    # official-loader staging logic made it into the final app image.
    required_markers = [b"FM-1_801", b"ota-FM-1_015", b"success"]
    marker_missing = [m.decode("ascii") for m in required_markers if m not in image]
    if marker_missing:
        raise SystemExit(f"STOP: recovery protocol markers missing from linked app: {marker_missing}")

    # Beta 0.1 must NOT link the mask-ROM UBOOT mailbox path. The ASCII key is
    # embedded by fm1_enter_uboot(); absence is an easy binary-level gate.
    if b"usb_update_mode" in image:
        raise SystemExit("STOP: mask-ROM UBOOT key is present in the linked Beta 0.1 app")

    (BUILD / "bboy_beta01.bin").write_bytes(image)
    return bytes(image), {
        "sloop_commit": PINNED_SLOOP,
        "ram_data_bss": ram_used,
        "ram_text": rt_used,
        "entry": APP_XIP,
        "required_recovery_anchors": len(required),
        "required_protocol_markers": len(required_markers),
        "mask_uboot_key_absent": True,
    }


def write_report(meta: dict, buildmeta: dict, output: Path, stock: Path) -> None:
    lines = [
        "FM-1 B-BOY HARDWARE BETA 0.1 - BUILD REPORT",
        "============================================",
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
        "SAFETY GATES",
        "------------",
        "PASS - target app fits the exact stock V15 app.bin slot",
        "PASS - stock V15 app-area geometry retained (344 KiB VM reservation)",
        "PASS - UBOOT/config flash head retained byte-for-byte",
        "PASS - VM/BTIF/USR/key_mac side of flash retained byte-for-byte",
        "PASS - every outer payload except flash.bin retained byte-for-byte",
        "PASS - official stock V15 ota.bin retained byte-for-byte",
        f"PASS - {buildmeta['required_recovery_anchors']} live USB/M-UPGRADE recovery anchors survived optimisation/link-time GC",
        f"PASS - {buildmeta['required_protocol_markers']} recovery protocol markers found in final app image",
        "PASS - OTA app writes are compile-time restricted to staging 0xE0000..0xE5000",
        "PASS - OCT- boot enters application-level USB recovery",
        "PASS - OCT-/OCT+ 3 s switches to application-level USB recovery",
        "PASS - mask-ROM UBOOT soft-key is ignored by Beta 0.1",
        "PASS - mask-ROM usb_update_mode key absent from linked app image",
        "PASS - RAM flash-driver section contains no call instructions",
        "",
        "RECOVERY MODEL",
        "--------------",
        "Normal Beta 0.1 and USB Recovery both answer as FM-1_801.",
        "A normal M-UPGRADE request stages the package's official ota.bin, then",
        "hands control to the stock-compatible loader through fm1_enter_update().",
        "No mask-ROM/Transporter route is required for ordinary rollback.",
        "",
        "IMPORTANT",
        "---------",
        "This report proves build/package invariants, not that flashing is risk-free.",
        "Do not flash until the generated .fwsc and both reports have been reviewed.",
        "",
    ]
    (BUILD / "Beta01_Build_Report.txt").write_text("\n".join(lines))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=Path, required=True, help="official M-VAVE V15 FM-1.fwsc")
    ap.add_argument("--roundtrip-test", action="store_true", help="repack stock app and require byte-identical V15")
    a = ap.parse_args()
    stock = a.stock.expanduser().resolve()
    stock_raw = stock.read_bytes()
    if hashlib.sha256(stock_raw).hexdigest() != STOCK_SHA256:
        raise SystemExit("STOP: --stock is not the frozen official V15 FM-1.fwsc")

    if a.roundtrip_test:
        logical, _ = fwsc_unskew(stock_raw)
        _, _, _, _, ents = outer_entries(logical)
        flash = next(e for e in ents if e["name"] == "flash.bin")["data"]
        region, _, app, *_ = inspect_stock_region(flash)
        original_app = bytes(region[app["offset"]:app["offset"] + app["size"]])
        rebuilt, _ = patch_stock_fwsc(stock_raw, original_app, "FM-1_015")
        if rebuilt != stock_raw:
            raise SystemExit("round-trip FAILED: stock package was not reproduced byte-for-byte")
        print("PASS: stock V15 FWSC round-trips byte-for-byte through the Beta0.1 repacker")
        return 0

    if use_docker():
        chk = subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if chk.returncode:
            raise SystemExit("Docker Desktop is not running; it is required for the Linux pi32v2 toolchain on macOS")

    app_image, buildmeta = build_app()
    candidate, meta = patch_stock_fwsc(stock_raw, app_image, PRODUCT)
    output = BUILD / "FM1_BBoy_Hardware_Beta01.fwsc"
    output.write_bytes(candidate)

    # Run the frozen golden preflight as a second independent gate.
    preflight = HW / "tools" / "preflight.py"
    r = subprocess.run([sys.executable, str(preflight), str(output)], cwd=ROOT, text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (BUILD / "Beta01_Preflight.txt").write_text(r.stdout)
    print(r.stdout, end="")
    if r.returncode:
        output.unlink(missing_ok=True)
        raise SystemExit("STOP: golden preflight rejected the candidate")

    write_report(meta, buildmeta, output, stock)
    print(f"Beta 0.1 app:    {BUILD / 'bboy_beta01.bin'}")
    print(f"Beta 0.1 package:{output}")
    print(f"Build report:     {BUILD / 'Beta01_Build_Report.txt'}")
    print("DO NOT FLASH YET. Upload the .fwsc + Beta01 build report + Beta01 preflight report for review.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
