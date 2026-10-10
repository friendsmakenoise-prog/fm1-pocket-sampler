#!/usr/bin/env python3
"""B-Boy Beta 5.5 FIX3: safe one-file installer for FM note-on linker retention.

Requires Beta 5.5 FIX2, as committed to GitHub 2026-10-10. Makes a backup
and patches only hardware/ac791n/tools/build_beta55.py. Existing firmware,
Beta 5.4 rollback, linker templates, and all other source remain unchanged.
"""
from __future__ import annotations
import hashlib
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "hardware/ac791n/tools/build_beta55.py"
BACKUP = ROOT / "hardware/ac791n/tools/build_beta55.py.before_fix3"
EXPECTED_BLOB = "1b1a053b44d6e73a88747a115e05b711cb968686"

HELPER = r'''
def retain_bb_fm_note_on_linker(linker_path:Path)->str:
    """Retain the inherited real mono note-on entry after 5.5's allocator
    stops referencing it directly. The validated legacy linker symbol gate
    stays active; no C voice logic, old builder, or firmware is modified.
    """
    src=linker_path.read_text()
    original="        KEEP(*(.text.crt0))\n        *(.text*)"
    new="        KEEP(*(.text.crt0))\n        KEEP(*(.text.bb_fm_note_on))\n        *(.text*)"
    if src.count(original)!=1 or "KEEP(*(.text.bb_fm_note_on))" in src:
        raise SystemExit("STOP: Beta55 linker layout changed or FM note-on already retained")
    patched=src.replace(original,new,1)
    if patched.count("KEEP(*(.text.bb_fm_note_on))")!=1:
        raise SystemExit("STOP: Beta55 FM note-on linker retention failed")
    linker_path.write_text(patched)
    return hashlib.sha256(linker_path.read_bytes()).hexdigest()
'''

ANCHOR = "\n_old_mat=base.SEED['materialise_beta43']\ndef materialise_beta55():"
OLD = """    main=base.GEN/'bboy_beta43.c';src=patch_source(main.read_text());main.write_text(src)
    core=base.GEN/'bboy_msfa_core.c'"""
NEW = """    main=base.GEN/'bboy_beta43.c';src=patch_source(main.read_text());main.write_text(src)
    # Legacy Beta 4.3.2's post-link symbol validation requires this original
    # function. Beta 5.5's four-voice allocator now calls bb_fm_start_now()
    # directly, so --gc-sections would otherwise discard bb_fm_note_on().
    # Preserve it as a real compiled function, not a placeholder or bypass.
    if src.count('static __attribute__((noinline,used)) void bb_fm_note_on(uint32_t key)')!=1:
        raise SystemExit('STOP: Beta55 original mono note-on function lost or ambiguous')
    hashes['app.ld']=retain_bb_fm_note_on_linker(base.GEN/'app.ld')
    core=base.GEN/'bboy_msfa_core.c'"""


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()


def apply(original: str) -> str:
    if original.count(ANCHOR) != 1 or original.count(OLD) != 1:
        raise SystemExit("STOP: Beta55 FIX2 source patch anchors changed; refusing installation")
    if "def retain_bb_fm_note_on_linker(" in original:
        raise SystemExit("STOP: Beta55 FIX3 already partly applied")
    updated = original.replace(ANCHOR, "\n" + HELPER + ANCHOR, 1)
    updated = updated.replace(OLD, NEW, 1)
    compile(updated, str(TARGET), "exec")
    if updated.count("KEEP(*(.text.bb_fm_note_on))") != 3:
        raise SystemExit("STOP: Beta55 FIX3 linker safety gate missing")
    return updated


def main() -> int:
    if not TARGET.is_file():
        raise SystemExit(f"STOP: Beta55 builder not found: {TARGET}")
    data = TARGET.read_bytes()
    if b"def retain_bb_fm_note_on_linker(" in data and b"hashes['app.ld']=retain_bb_fm_note_on_linker(" in data:
        print("Beta 5.5 FIX3 is already installed; no changes needed.")
        return 0
    sha = git_blob_sha(data)
    if sha != EXPECTED_BLOB:
        raise SystemExit(
            f"STOP: unexpected Beta 5.5 builder (Git blob {sha}).\n"
            f"Expected FIX2 {EXPECTED_BLOB}. No files changed."
        )
    if BACKUP.exists():
        if BACKUP.read_bytes() != data:
            raise SystemExit("STOP: existing FIX2 backup differs; refusing overwrite")
    else:
        shutil.copy2(TARGET, BACKUP)
    updated = apply(data.decode("utf-8")).encode("utf-8")
    with tempfile.NamedTemporaryFile(mode="wb", dir=TARGET.parent, prefix=".beta55_fix3_", delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(updated)
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        os.chmod(temp, TARGET.stat().st_mode)
        os.replace(temp, TARGET)
    finally:
        temp.unlink(missing_ok=True)
    print("Beta 5.5 FIX3 installed successfully.")
    print(f"Builder: {TARGET.relative_to(ROOT)}")
    print(f"FIX2 backup: {BACKUP.relative_to(ROOT)}")
    print("Unchanged: Beta 5.4, boot/recovery, DSP, sampler, drums and mixer.")
    print("Hardware build not yet verified. DO NOT FLASH before review.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
