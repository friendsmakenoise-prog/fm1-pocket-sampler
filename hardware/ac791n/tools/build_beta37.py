#!/usr/bin/env python3
'''Build FM-1 B-Boy Hardware Beta 3.7 — Sampler Alpha.

Beta 3.7 freezes the hardware-proven Beta 3.6 / FM-1_860 DX path and adds:
- repository KICK_TIGHT WAV -> embedded 44.1 kHz mono PCM16;
- highest physical note key (G5 / key 26) as one-shot sample trigger;
- remaining 26 keys continue to play the selected A..E DX voice;
- sample+synth mixing before MASTER;
- short edge/retrigger fades for click protection.
'''
from __future__ import annotations

import argparse
import hashlib
import re
import struct
import subprocess
import sys
import wave
from pathlib import Path

THIS = Path(__file__).resolve()
ROOT = THIS.parents[3]
HW = ROOT / "hardware" / "ac791n"
TOOLS = HW / "tools"
B36_PATH = TOOLS / "build_beta36.py"
SAMPLE_PATH = ROOT / "assets" / "drums" / "prototype" / "01_KICK_TIGHT.wav"

PRODUCT = "FM-1_870"
EXPECTED_SAMPLE_GIT_BLOB = "a3075452994759031e89100f7f7756e4537ed5e5"
EXPECTED_SAMPLE_BYTES = 28280

def load_beta36_seed():
    if not B36_PATH.is_file():
        raise SystemExit("STOP: hardware/ac791n/tools/build_beta36.py is required")
    src = B36_PATH.read_text()
    for old, new in (
        ("BETA 3.6", "BETA 3.7"),
        ("Beta 3.6", "Beta 3.7"),
        ("Beta36", "Beta37"),
        ("beta36", "beta37"),
        ("FM-1_860", PRODUCT),
    ):
        src = src.replace(old, new)

    ns = {
        "__name__": "build_beta37_bank_seed",
        "__file__": str(B36_PATH),
        "__package__": None,
    }
    exec(compile(src, str(B36_PATH), "exec"), ns)
    needed = ("SEED", "materialise_beta37", "validate_bank_source", "base",
              "BUILD", "GEN", "HW")
    missing = [n for n in needed if n not in ns]
    if missing:
        raise SystemExit("STOP: transformed Beta 3.6 seed missing: " + ", ".join(missing))
    return ns

BANK = load_beta36_seed()
SEED = BANK["SEED"]
base = BANK["base"]
BUILD = BANK["BUILD"]
GEN = BANK["GEN"]
BANK_MATERIALISE = BANK["materialise_beta37"]

def git_blob_sha1(raw: bytes) -> str:
    hdr = f"blob {len(raw)}\0".encode("ascii")
    return hashlib.sha1(hdr + raw).hexdigest()

def read_sample_asset() -> dict:
    if not SAMPLE_PATH.is_file():
        raise SystemExit(f"STOP: sampler asset missing: {SAMPLE_PATH}")
    raw = SAMPLE_PATH.read_bytes()
    if len(raw) != EXPECTED_SAMPLE_BYTES:
        raise SystemExit(f"STOP: KICK_TIGHT WAV byte size changed: {len(raw)} != {EXPECTED_SAMPLE_BYTES}")
    blob = git_blob_sha1(raw)
    if blob != EXPECTED_SAMPLE_GIT_BLOB:
        raise SystemExit(
            "STOP: KICK_TIGHT WAV differs from frozen repository asset "
            f"({blob} != {EXPECTED_SAMPLE_GIT_BLOB})"
        )

    with wave.open(str(SAMPLE_PATH), "rb") as w:
        channels = w.getnchannels()
        width = w.getsampwidth()
        rate = w.getframerate()
        frames = w.getnframes()
        comptype = w.getcomptype()
        pcm = w.readframes(frames)

    if channels != 1 or width != 2 or rate != 44100 or comptype != "NONE":
        raise SystemExit(
            "STOP: KICK_TIGHT must be uncompressed 44.1 kHz mono PCM16 "
            f"(got ch={channels}, width={width}, rate={rate}, comp={comptype})"
        )
    if len(pcm) != frames * 2:
        raise SystemExit("STOP: KICK_TIGHT PCM payload length mismatch")
    if not (1000 <= frames <= 30000):
        raise SystemExit(f"STOP: KICK_TIGHT unexpected frame count: {frames}")

    samples = list(struct.unpack("<" + "h" * frames, pcm))
    peak = max(abs(x) for x in samples) if samples else 0
    if peak < 1000:
        raise SystemExit("STOP: KICK_TIGHT sample appears silent")

    return {
        "raw": raw,
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "blob_sha1": blob,
        "pcm": pcm,
        "pcm_sha256": hashlib.sha256(pcm).hexdigest(),
        "samples": samples,
        "frames": frames,
        "rate": rate,
        "peak": peak,
        "duration_ms": frames * 1000.0 / rate,
    }

def format_pcm_array(samples: list[int], per_line: int = 16) -> str:
    lines = []
    for i in range(0, len(samples), per_line):
        lines.append("    " + ",".join(str(v) for v in samples[i:i+per_line]) + ",")
    return "\n".join(lines)

def sampler_source(meta: dict) -> str:
    frames = meta["frames"]
    return f'''/* ---------------------------------------------------------------------
 * Beta 3.7 Sampler Alpha: one embedded repository kick sample.
 * 44.1 kHz mono signed PCM16, mixed through the existing MASTER path.
 */
#define BB_SAMPLE_KEY 26u
#define BB_SAMPLE_KEY_MASK (1u << BB_SAMPLE_KEY)
#define BB_SAMPLE_FRAMES {frames}u
#define BB_SAMPLE_EDGE_FADE 32u
#define BB_SAMPLE_RETRIGGER_FADE 64u

static const char BB_SAMPLER_ALPHA_MARKER[] __attribute__((used)) = "SAMPLER ALPHA";
static const char BB_SAMPLE_ASSET_MARKER[] __attribute__((used)) = "KICK_TIGHT PCM16";
static const char BB_SAMPLE_KEY_MARKER[] __attribute__((used)) = "TOP KEY ONE SHOT";
static const char BB_SAMPLE_MIX_MARKER[] __attribute__((used)) = "SAMPLE + SYNTH MIX";
static const char BB_SAMPLE_FADE_MARKER[] __attribute__((used)) = "SAMPLE RETRIGGER FADE";
static const char BB_SAMPLE_FORMAT_MARKER[] __attribute__((used)) = "44100 MONO PCM16";

static const int16_t BB_KICK_TIGHT_PCM[BB_SAMPLE_FRAMES] = {{
{format_pcm_array(meta["samples"])}
}};
_Static_assert(sizeof(BB_KICK_TIGHT_PCM) / sizeof(BB_KICK_TIGHT_PCM[0]) == BB_SAMPLE_FRAMES,
               "KICK_TIGHT PCM frame count");

static volatile uint32_t bb_sample_pos;
static volatile uint32_t bb_sample_retrigger_rem;
static volatile uint8_t bb_sample_active;
static volatile uint8_t bb_sample_pending;
static uint32_t bb_sample_prev_notes;

static void bb_sample_start_now(void)
{{
    bb_sample_pos = 0u;
    bb_sample_retrigger_rem = 0u;
    bb_sample_pending = 0u;
    bb_sample_active = 1u;
}}

static void bb_sample_stop(void)
{{
    bb_sample_pos = 0u;
    bb_sample_retrigger_rem = 0u;
    bb_sample_active = 0u;
    bb_sample_pending = 0u;
    bb_sample_prev_notes = 0u;
}}

static __attribute__((noinline,used)) void bb_sample_trigger(void)
{{
    if (!bb_sample_active) {{
        bb_sample_start_now();
        return;
    }}
    if (!bb_sample_pending) {{
        bb_sample_pending = 1u;
        bb_sample_retrigger_rem = BB_SAMPLE_RETRIGGER_FADE;
    }}
}}

static __attribute__((noinline,used)) void bb_sample_from_keys(uint32_t notes)
{{
    uint32_t now = notes & BB_SAMPLE_KEY_MASK;
    uint32_t was = bb_sample_prev_notes & BB_SAMPLE_KEY_MASK;
    if (now && !was)
        bb_sample_trigger();
    bb_sample_prev_notes = notes;
}}

static int32_t bb_sample_mix_one(int32_t synth)
{{
    uint32_t pos, left;
    int32_t gain_q15 = 32767;
    int32_t x, sample24;
    uint8_t restart = 0u;

    if (!bb_sample_active)
        return synth;

    pos = bb_sample_pos;
    if (pos >= BB_SAMPLE_FRAMES) {{
        if (bb_sample_pending)
            bb_sample_start_now();
        else {{
            bb_sample_active = 0u;
            bb_sample_pos = 0u;
            return synth;
        }}
        pos = 0u;
    }}

    x = (int32_t)BB_KICK_TIGHT_PCM[pos];

    if (pos < BB_SAMPLE_EDGE_FADE)
        gain_q15 = (int32_t)(pos << 10);
    left = (BB_SAMPLE_FRAMES - 1u) - pos;
    if (left < BB_SAMPLE_EDGE_FADE) {{
        int32_t g = (int32_t)(left << 10);
        if (g < gain_q15) gain_q15 = g;
    }}

    if (bb_sample_pending) {{
        uint32_t r = bb_sample_retrigger_rem;
        int32_t rg;
        if (r > BB_SAMPLE_RETRIGGER_FADE) r = BB_SAMPLE_RETRIGGER_FADE;
        rg = (int32_t)(r << 9);
        gain_q15 = (int32_t)(((int64_t)gain_q15 * rg) >> 15);
        if (bb_sample_retrigger_rem)
            bb_sample_retrigger_rem--;
        if (!bb_sample_retrigger_rem)
            restart = 1u;
    }}

    sample24 = (int32_t)(((int64_t)x * gain_q15) >> 8);
    synth += sample24;

    pos++;
    if (restart) {{
        bb_sample_start_now();
    }} else if (pos >= BB_SAMPLE_FRAMES) {{
        if (bb_sample_pending)
            bb_sample_start_now();
        else {{
            bb_sample_active = 0u;
            bb_sample_pos = 0u;
        }}
    }} else {{
        bb_sample_pos = pos;
    }}
    return synth;
}}
'''

def replace_once(src: str, old: str, new: str, why: str) -> str:
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"STOP: Beta 3.7 {why} anchor count is {n}, expected 1")
    return src.replace(old, new, 1)

def validate_sampler_source(src: str, meta: dict) -> None:
    required = [
        "#define BB_SAMPLE_KEY 26u",
        f"#define BB_SAMPLE_FRAMES {meta['frames']}u",
        "BB_KICK_TIGHT_PCM[BB_SAMPLE_FRAMES]",
        "bb_sample_trigger",
        "bb_sample_from_keys(notes);",
        "bb_fm_from_keys(notes & ~BB_SAMPLE_KEY_MASK);",
        "bb_sample_mix_one(s);",
        "BB_SAMPLE_RETRIGGER_FADE 64u",
        '"SAMPLER ALPHA"',
        '"KICK_TIGHT PCM16"',
        '"SAMPLE + SYNTH MIX"',
        '"TOP KEY ONE SHOT"',
    ]
    missing = [x for x in required if x not in src]
    if missing:
        raise SystemExit(f"STOP: Beta 3.7 sampler source gates missing: {missing}")

    m = re.search(
        r"static const int16_t BB_KICK_TIGHT_PCM\[BB_SAMPLE_FRAMES\] = \{(.*?)\n\};",
        src, re.S,
    )
    if not m:
        raise SystemExit("STOP: Beta 3.7 embedded PCM array missing")
    vals = [int(x) for x in re.findall(r"-?\d+", m.group(1))]
    if len(vals) != meta["frames"]:
        raise SystemExit(f"STOP: Beta 3.7 embedded PCM count {len(vals)} != {meta['frames']}")
    packed = struct.pack("<" + "h" * len(vals), *vals)
    if packed != meta["pcm"]:
        raise SystemExit("STOP: Beta 3.7 embedded PCM differs from KICK_TIGHT WAV payload")

def materialise_beta37():
    hashes = BANK_MATERIALISE()
    meta = read_sample_asset()
    main_path = GEN / "bboy_beta37.c"
    main = main_path.read_text()

    anchor = "static void bb_irq_quiet(void)"
    if main.count(anchor) != 1:
        raise SystemExit("STOP: Beta 3.7 IRQ/source insertion anchor missing or ambiguous")
    main = main.replace(anchor, sampler_source(meta) + "\n" + anchor, 1)

    old_stop = (
        "static __attribute__((noinline,used)) void bb_audio_stop(void)\n"
        "{\n"
        "    uint32_t i;"
    )
    new_stop = (
        "static __attribute__((noinline,used)) void bb_audio_stop(void)\n"
        "{\n"
        "    uint32_t i;\n"
        "    bb_sample_stop();"
    )
    main = replace_once(main, old_stop, new_stop, "audio-stop")

    old_master = "            s = (int32_t)(((int64_t)s * master) >> 12);"
    new_master = (
        "            s = bb_sample_mix_one(s);\n"
        "            s = (int32_t)(((int64_t)s * master) >> 12);"
    )
    main = replace_once(main, old_master, new_master, "sample-mix")

    old_keys = (
        "        notes=fm1_in.notes & 0x07FFFFFFu;\n"
        "        bb_fm_from_keys(notes);"
    )
    new_keys = (
        "        notes=fm1_in.notes & 0x07FFFFFFu;\n"
        "        bb_sample_from_keys(notes);\n"
        "        bb_fm_from_keys(notes & ~BB_SAMPLE_KEY_MASK);"
    )
    main = replace_once(main, old_keys, new_keys, "key-routing")

    main_path.write_text(main)
    BANK["validate_bank_source"](main)
    validate_sampler_source(main, meta)

    hashes["bboy_beta37.c"] = hashlib.sha256(main_path.read_bytes()).hexdigest()
    hashes["sample_asset_raw_sha256"] = meta["raw_sha256"]
    hashes["sample_pcm_sha256"] = meta["pcm_sha256"]
    return hashes

SEED["materialise_beta37"] = materialise_beta37

def write_report(meta: dict, buildmeta: dict, samplemeta: dict, output: Path, stock: Path) -> None:
    sh = buildmeta["source_hashes"]
    lines = [
        "FM-1 B-BOY HARDWARE BETA 3.7 - SAMPLER ALPHA - BUILD REPORT",
        "==========================================================",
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
        f"Dexed/msfa ref:  {BANK['SEED']['DEXED_REF']}",
        "",
        "GENERATED SOURCE / SAMPLE SNAPSHOT",
        "----------------------------------",
        f"bboy_beta37.c SHA256:            {sh['bboy_beta37.c']}",
        f"bboy_msfa_core.c SHA256:         {sh['bboy_msfa_core.c']}",
        f"bboy_msfa_core.h SHA256:         {sh['bboy_msfa_core.h']}",
        f"bboy_msfa_pitch_tables.h SHA256: {sh['bboy_msfa_pitch_tables.h']}",
        "Sample asset:                     assets/drums/prototype/01_KICK_TIGHT.wav",
        f"Sample Git blob SHA1:             {samplemeta['blob_sha1']}",
        f"Sample raw SHA256:                {samplemeta['raw_sha256']}",
        f"Sample PCM SHA256:                {samplemeta['pcm_sha256']}",
        f"Sample frames:                    {samplemeta['frames']}",
        f"Sample format:                    {samplemeta['rate']} Hz / mono / PCM16",
        f"Sample duration:                  {samplemeta['duration_ms']:.3f} ms",
        f"Sample peak abs:                  {samplemeta['peak']} / 32768",
        "Source snapshot directory: hardware/ac791n/build/beta37_src/",
        "",
        "BETA 3.7 SAMPLER ALPHA TARGET",
        "-----------------------------",
        "PASS - complete hardware-proven Beta 3.6 / FM-1_860 five-voice DX baseline retained",
        "PASS - exact pinned-Dexed ratio fine/detune path retained",
        "PASS - signed falling-gain release fix retained",
        "PASS - hardware-proven 64-sample clean mono handoff retained",
        "PASS - PRESETS encoder A..E patch bank retained",
        "PASS - repository KICK_TIGHT WAV validated by exact Git blob identity",
        "PASS - WAV decoded at build time as 44.1 kHz mono signed PCM16",
        "PASS - exact WAV PCM payload embedded in linked application image",
        "PASS - highest physical key G5 / key index 26 reserved as sample one-shot trigger",
        "PASS - remaining 26 physical note keys continue to feed the DX engine",
        "PASS - sample and synth mixed together before MASTER scaling",
        "PASS - 32-sample sample-edge fades retained",
        "PASS - 64-sample click-safe pending retrigger fade retained",
        "PASS - sample state resets whenever audio/recovery stops",
        "PASS - FMUS render timing instrumentation still measures the combined renderer",
        "PASS - normal-mode LCD redraw remains disabled after audio starts",
        "",
        "RECOVERY / PACKAGE GATES",
        "------------------------",
        "PASS - target app fits the exact stock V15 app.bin slot",
        "PASS - stock V15 app-area geometry retained",
        "PASS - UBOOT/config flash head retained byte-for-byte",
        "PASS - VM/BTIF/USR/key_mac side of flash retained byte-for-byte",
        "PASS - official stock V15 ota.bin retained byte-for-byte",
        "PASS - OTA app writes remain restricted to staging 0xE0000..0xE5000",
        "PASS - OCT- boot recovery retained",
        "PASS - OCT-/OCT+ 3 s application recovery retained",
        "PASS - mask-ROM UBOOT soft-key remains ignored",
        "PASS - mask-ROM usb_update_mode key absent from linked app image",
        "PASS - RAM flash-driver section contains no call instructions",
        "",
        "HARDWARE TEST MODEL",
        "-------------------",
        "1. Boot normally; updater identity should be FM-1_870.",
        "2. Lower 26 keys should still play the current PRESETS-selected DX voice.",
        "3. Highest physical key (G5) should play KICK_TIGHT once per press.",
        "4. Hold a lower synth key and strike G5: kick and synth should sound together.",
        "5. MASTER should scale both synth and sample.",
        "6. Rapidly retrigger G5: no large discontinuity/click should appear.",
        "7. PRESETS should still cycle A..E for the synth keys.",
        "8. Ordinary synth release/overlap should remain free of the old clicks.",
        "",
        "NOT IN THIS ALPHA",
        "-----------------",
        "No sample pitching/interpolation, trim, chop markers, multiple sample slots,",
        "sample upload, recording, looping, layers or sample UI are enabled yet.",
        "",
        "IMPORTANT",
        "---------",
        "Do not flash until the generated .fwsc and both reports have been reviewed.",
        "",
    ]
    (BUILD / "Beta37_Build_Report.txt").write_text("\n".join(lines))

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=Path, required=True, help="official M-VAVE V15 FM-1.fwsc")
    args = ap.parse_args()

    stock = args.stock.expanduser().resolve()
    stock_raw = stock.read_bytes()
    if hashlib.sha256(stock_raw).hexdigest() != base.STOCK_SHA256:
        raise SystemExit("STOP: --stock is not the frozen official V15 FM-1.fwsc")

    samplemeta = read_sample_asset()

    if base.use_docker():
        chk = subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if chk.returncode:
            raise SystemExit("Docker Desktop is not running; it is required for the Linux pi32v2 toolchain on macOS")

    app_image, buildmeta = SEED["build_app"]()

    src = (GEN / "bboy_beta37.c").read_text()
    BANK["validate_bank_source"](src)
    validate_sampler_source(src, samplemeta)

    bank_markers = [
        b"PATCH BANK 5", b"PRESETS PATCH SELECT", b"FIXED 316HZ",
        b"ALG5 MULTISTACK", b"REF F50D14", b"FM STACK  ",
        b"FEEDBACK  ", b"FIXED316  ", b"MULTI ALG5",
    ]
    missing_bank = [m.decode("ascii") for m in bank_markers if m not in app_image]
    if missing_bank:
        raise SystemExit(f"STOP: Beta 3.7 inherited patch-bank markers missing: {missing_bank}")

    sampler_markers = [
        b"SAMPLER ALPHA", b"KICK_TIGHT PCM16", b"TOP KEY ONE SHOT",
        b"SAMPLE + SYNTH MIX", b"SAMPLE RETRIGGER FADE", b"44100 MONO PCM16",
    ]
    missing_sampler = [m.decode("ascii") for m in sampler_markers if m not in app_image]
    if missing_sampler:
        raise SystemExit(f"STOP: Beta 3.7 sampler markers missing from linked app: {missing_sampler}")

    if samplemeta["pcm"] not in app_image:
        raise SystemExit("STOP: exact KICK_TIGHT PCM payload not found in linked app image")

    elf = BUILD / "bboy_beta37.elf"
    symbols = base.tc("common/bin/objdump", "-t", elf)
    for sym in ("bb_patch_select_steps", "bb_sample_trigger", "bb_sample_from_keys"):
        if not re.search(r"\b" + re.escape(sym) + r"$", symbols, re.M):
            raise SystemExit(f"STOP: Beta 3.7 required linked anchor missing: {sym}")

    candidate, pkgmeta = base.patch_stock_fwsc(stock_raw, app_image, PRODUCT)
    output = BUILD / "FM1_BBoy_Hardware_Beta37.fwsc"
    output.write_bytes(candidate)

    preflight = HW / "tools" / "preflight.py"
    result = subprocess.run(
        [sys.executable, str(preflight), str(output)], cwd=ROOT, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    (BUILD / "Beta37_Preflight.txt").write_text(result.stdout)
    print(result.stdout, end="")
    if result.returncode:
        output.unlink(missing_ok=True)
        raise SystemExit("STOP: golden preflight rejected the Beta 3.7 candidate")

    write_report(pkgmeta, buildmeta, samplemeta, output, stock)
    print(f"Beta 3.7 source:   {GEN}")
    print(f"Beta 3.7 app:      {BUILD / 'bboy_beta37.bin'}")
    print(f"Beta 3.7 package:  {output}")
    print(f"Build report:      {BUILD / 'Beta37_Build_Report.txt'}")
    print(f"Preflight:         {BUILD / 'Beta37_Preflight.txt'}")
    print("DO NOT FLASH YET. Upload the .fwsc + Beta37 build report + Beta37 preflight report for review.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
