#!/usr/bin/env python3
"""Beta 5.5 FIX4: restore complete A/B/C + drum + click signal path.

Applies only to the prior FIX3 patched Beta5.5 builder. The entire frozen
Beta5.4 source, stock reference, samples, preflight and linked-image strict
validation remain unchanged. NO firmware is built or approved here.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "hardware/ac791n/tools/build_beta55.py"
BACKUP = ROOT / "hardware/ac791n/tools/build_beta55.py.before_fix4"
EXPECTED_FIX3_GIT_BLOBS = {
    "2105bf318ee2c930bfa3aa98fa9ee85637cc9a2b",  # Exact Beta55 FIX3 builder
}

# FIX3's complete new four-voice FM renderer accidentally skipped all of the
# previously proven post-synth audio buses. As the first drum payload (RIM)
# became unreferenced, --gc-sections removed it and correctly stopped the
# existing strict binary sample-bank validation.
#
# FM sum stays 64 bit until saturated. AFTER the per-FM channel level it must
# go through every retained mixer, then the shared master and final clip.
PREVIOUS_RENDER_TAIL = '''            sum=(sum*(int64_t)master)>>12;
            if(sum>0x7FFFFFLL)sum=0x7FFFFFLL;
            if(sum<(-0x800000LL))sum=-0x800000LL;
            out[2u*pos]=(int32_t)sum;
            out[2u*pos+1u]=(int32_t)sum;'''

RESTORED_RENDER_TAIL = '''            /* Keep the full original five-bus audio route. Only the FM
             * voice sum above differs from Beta5.4; each other source uses
             * its inherited synthesis/mixer/level and mute implementation. */
            if(sum>0x7FFFFFLL)sum=0x7FFFFFLL;
            if(sum<(-0x800000LL))sum=-0x800000LL;
            int32_t s=bb53_gain_i32((int32_t)sum,3u);
            s=bb_sample_mix_one(s);
            s=bb440_click_mix_one(s);
            s=bb_chop_mix_one(s);
            s=bb40_preview_mix_one(s);
            s=(int32_t)(((int64_t)s*(int64_t)master)>>12);
            s=bb_clip24(s);
            out[2u*pos]=s;
            out[2u*pos+1u]=s;'''

VALIDATOR_ANCHOR = '''    rendered=src[render_start:render_end]
    if rendered.count('BB_MONO_XFADE_SAMPLES - i')!=1 or \\
'''

VALIDATOR_EXPANSION = '''    rendered=src[render_start:render_end]
    # Validate the *final* Beta5.5 renderer, not just the earlier source
    # inheritance checks: replacing a whole function must keep ALL audio buses.
    audio_path=(
        'bb53_gain_i32((int32_t)sum,3u)',
        's=bb_sample_mix_one(s);',
        's=bb440_click_mix_one(s);',
        's=bb_chop_mix_one(s);',
        's=bb40_preview_mix_one(s);',
        's=(int32_t)(((int64_t)s*(int64_t)master)>>12);',
        's=bb_clip24(s);',
    )
    if any(rendered.count(tok)!=1 for tok in audio_path) or \\
       list(map(rendered.index,audio_path))!=sorted(map(rendered.index,audio_path)):
        raise SystemExit('STOP: Beta55 final 5-bus audio mix path missing or reordered')
    if rendered.count('out[2u*pos]=s;')!=1 or rendered.count('out[2u*pos+1u]=s;')!=1:
        raise SystemExit('STOP: Beta55 final audio output does not use full mix')
    if rendered.count('BB_MONO_XFADE_SAMPLES - i')!=1 or \\
'''


def git_blob_sha(data:bytes)->str:
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii")+data).hexdigest()


def patch(original:str)->str:
    if original.count(PREVIOUS_RENDER_TAIL)!=1:
        raise SystemExit("STOP: unexpected Beta55 four-voice renderer; no changes made")
    if original.count(VALIDATOR_ANCHOR)!=1:
        raise SystemExit("STOP: inherited Beta55 source validator has changed; no changes made")
    if "def retain_bb_fm_note_on_linker(" not in original or \
       "hashes['app.ld']=retain_bb_fm_note_on_linker(" not in original:
        raise SystemExit("STOP: Beta55 FIX3 linker retention is not installed")
    if "for hit in b53._encoded53:" not in original or \
       "app.count(hit['coded'])!=1" not in original:
        raise SystemExit("STOP: strict 16-drum linked payload validator changed")
    if original.count("bb55_sat_add")<2:
        raise SystemExit("STOP: four-voice FM DSP saturation code missing")
    updated=original.replace(PREVIOUS_RENDER_TAIL,RESTORED_RENDER_TAIL,1)
    updated=updated.replace(VALIDATOR_ANCHOR,VALIDATOR_EXPANSION,1)
    if updated.count("s=bb_sample_mix_one(s);")!=2: # final renderer + source validator literal
        raise SystemExit("STOP: Beta55 drum mixer structural check failed")
    compile(updated,str(TARGET),"exec")
    return updated


def main()->int:
    if not TARGET.is_file():raise SystemExit(f"STOP: Beta55 builder missing: {TARGET}")
    content=TARGET.read_bytes()
    if b"STOP: Beta55 final 5-bus audio mix path missing or reordered" in content:
        current=content.decode("utf-8")
        if current.count(RESTORED_RENDER_TAIL)!=1 or \
           current.count(VALIDATOR_EXPANSION)!=1:
            raise SystemExit("STOP: incomplete or unfamiliar FIX4 install; refusing")
        print("Beta55 FIX4 is already installed; no changes needed.")
        return 0
    sha=git_blob_sha(content)
    # A ZIP-installed FIX3 may have slightly different wrapper whitespace to
    # the equivalent Git branch. Permit it only when every old live renderer,
    # FIX3 symbol-retention and inherited payload guard matches EXACTLY.
    if sha not in EXPECTED_FIX3_GIT_BLOBS:
        print("Source differs from the Git-branch FIX3; checking exact FIX3 functional anchors.")
    replacement=patch(content.decode("utf-8")).encode("utf-8")
    if BACKUP.exists():
        if BACKUP.read_bytes()!=content:
            raise SystemExit("STOP: conflicting FIX4 backup; no files changed")
    else:
        shutil.copy2(TARGET,BACKUP)
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(dir=TARGET.parent,prefix=".beta55_fix4_",delete=False) as fh:
            tmp=Path(fh.name)
            fh.write(replacement)
        os.chmod(tmp,stat.S_IMODE(TARGET.stat().st_mode))
        os.replace(tmp,TARGET)
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)
    print("Beta 5.5 FIX4 installed: full 5-bus live audio mix restored.")
    print(f"FIX3 builder backup: {BACKUP.relative_to(ROOT)}")
    print("All 16 drum binary checks, source checks, stock & safety gates retained.")
    print("CANDIDATE ONLY: do not flash before hardware build audit.")
    return 0


if __name__=="__main__":sys.exit(main())
