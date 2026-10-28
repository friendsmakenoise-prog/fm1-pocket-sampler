#!/usr/bin/env python3
"""Stage AH / FM-1_793: source-only phrase read indirection, REVIEW ONLY.

Rerun complete Stage AF -> AC -> W -> V inherited compiler/resource/boot gates.
Do not flash. Does not create or enable any flash writable region.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import zipfile
import build_beta904_stageaf as af_build
import beta904_stageaf_controls as af
import beta905_stageah_controls as ah
import stageah_exact_relocation_gate as relocation
import stageah_stagep_relocation_gate as carry_relocation
import json
import beta71_stage_d_finalize as final

ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT/'hardware'/'ac791n'/'build'
FM792 = BUILD/'FM1_BBoy_Beta904_FM-1_792_VoiceDedup_REVIEW_ONLY.fwsc'
FM792_SHA = '57e822c8b2ad472d6ae26b7771d3aefb2b6cb0748a000e9b9cd5b8397c52f5fe'
FW = BUILD/'FM1_BBoy_Beta905_FM-1_793_AudioRoute_REVIEW_ONLY.fwsc'
REPORT = BUILD/'Beta905_FM793_Audio_Route_Build_Report.txt'
BUNDLE = BUILD/'Beta905_FM793_Audio_Route_Review_Bundle.zip'

def sha(b): return hashlib.sha256(b).hexdigest()
def require(ok, msg):
    if not ok: raise RuntimeError('STOP: Stage AH '+msg)

def build():
    require(FM792.is_file() and sha(FM792.read_bytes()) == FM792_SHA,
            'FM-1_792 independent review firmware missing or not pinned')
    # The packager inside Stage D must be the SAME module instance we guard.
    # Do not silently patch a different Python import alias.
    nested_final = af_build.stageac.stagew.previous.legacy.base.musical.final
    require(nested_final is final,
            'historical Stage D packager module alias differs; cannot attest locator')
    old_patch, old_reverse = af.patch_791, af.reverse_792
    old_locator = final.locate_legacy_bank
    # Only this exact audited intermediate permits the -188049B migration.
    # All other builds still use the historical +/-64KiB guard unmodified.
    exact_locator = relocation.checked_locator(
        old_locator, final, BUILD/'FM1_BBoy_Hardware_Beta699.fwsc')
    old_voice_link = af.stageaf_link_equivalence
    stagev = af_build.stageac.stagew.previous
    stagep = stagev.carry
    original_carry_factory = stagep.allow_verified_stagep
    proof_records = []
    guarded_carry_factory = carry_relocation.checked_factory(
        original_carry_factory, stagep, final,
        BUILD/'FM1_BBoy_Hardware_Beta699.fwsc',
        BUILD/'beta43_src'/'bboy_beta43.c', proof_records)
    stageah_patch, stageah_reverse, stageah_voice_link = ah.stageaf_extension_hooks(af)
    old_out=(af_build.TARGET,af_build.FW,af_build.REPORT,af_build.BUNDLE)
    for f in (FW, REPORT, BUNDLE): f.unlink(missing_ok=True)
    try:
        final.locate_legacy_bank=exact_locator
        stagep.allow_verified_stagep=guarded_carry_factory
        af.patch_791=stageah_patch
        af.reverse_792=stageah_reverse
        af.stageaf_link_equivalence=stageah_voice_link
        af_build.TARGET='FM-1_793'
        af_build.FW=FW
        af_build.REPORT=REPORT
        af_build.BUNDLE=BUNDLE
        # All inherited source, audio-bank, USB, journal, boot, RAM gates rerun.
        af_build.main()
    finally:
        final.locate_legacy_bank=old_locator
        stagep.allow_verified_stagep=original_carry_factory
        af.patch_791,af.reverse_792=old_patch,old_reverse
        af.stageaf_link_equivalence=old_voice_link
        af_build.TARGET,af_build.FW,af_build.REPORT,af_build.BUNDLE=old_out
    require(final.locate_legacy_bank is old_locator and
            stagep.allow_verified_stagep is original_carry_factory,
            'Stage AH original Stage D / Stage P relocation gates not restored')
    require(proof_records and all(r == proof_records[0] for r in proof_records),
            'Stage AH FM786 relocation guard was not exercised consistently')
    proof_file = BUILD/'StageAH_FM793_SampleCarry_Proof.json'
    proof_file.write_text(json.dumps(proof_records[0], indent=2, sort_keys=True)+'\n')
    require(FW.is_file() and REPORT.is_file() and BUNDLE.is_file(),
            'JieLi link did not finish')
    from beta71_stage_d_finalize import inspect
    _,entries,_,jlfs,app=inspect(FW.read_bytes(),'FM-1_793')
    require(app.count(ah.MARKER.encode())==1,'linked audio-route marker missing')
    src=(BUILD/'beta43_src'/'bboy_beta43.c').read_text()
    ah.reverse_793(src)
    require('fl_erase4k_ram(' not in ah.NEW and 'fl_prog_ram(' not in ah.NEW and
            'ota_prog(' not in ah.NEW and 'ota_erase(' not in ah.NEW,
            'new audio route unexpectedly permits writes')
    tail=len(app)-len(app.rstrip(b'\xff'))
    require(tail >= 16384, 'original protected app reserve lost')
    orig_report=REPORT.read_text()
    REPORT.write_text('\n'.join([
        'STAGE AH / FM-1_793 — READ-ONLY PHRASE SOURCE ROUTER',
        'NOT HOT SWAP. NO AUDIO FLASH ERASE/WRITE/ACTIVATE.',
        'Original A/B/C ROM arrays preserved. Only bb420_sample_at routes',
        'through a constant 3-entry address-and-length registry.',
        'Legacy FM-1_791 BBX1 receive-only and FM-1_790 journal unchanged.',
        'Inherited source reverse, voice equivalence, CRC and 16KiB memory gates required.',
        'Stage D relocation exception: only intermediate FWSC SHA '+relocation.FWSC_SHA,
        'Stage P FM786 bounded carry original guard retained except exact authenticated FM793: '+proof_records[0]['input_fm775_prebank_sha256'],
        'and exact app SHA/contiguous audio offsets -188049B allowed; original locator restored.',
        'Linked app free tail: '+str(tail),
        'Firmware SHA256: '+sha(FW.read_bytes()),
        'No device flashing permission. Independent audit required.\n',orig_report]))
    tmp=BUNDLE.with_suffix('.update.tmp')
    with zipfile.ZipFile(BUNDLE) as zin, zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as zout:
        seen=set()
        for item in zin.infolist():
            require(item.filename not in seen,'duplicate ZIP name')
            seen.add(item.filename)
            data=REPORT.read_bytes() if item.filename==REPORT.name else zin.read(item.filename)
            zout.writestr(item,data)
        for name in ('beta905_stageah_controls.py','build_beta905_stageah.py','stageah_exact_relocation_gate.py','stageah_stagep_relocation_gate.py'):
            require(name not in seen,'duplicate Stage AH source name')
            zout.writestr(name,(ROOT/'hardware'/'ac791n'/'tools'/name).read_bytes())
        require(proof_file.name not in seen,'duplicate Stage P carry proof')
        zout.writestr(proof_file.name,proof_file.read_bytes())
    tmp.replace(BUNDLE)
    with zipfile.ZipFile(BUNDLE) as z:
        require(z.testzip() is None and z.read(FW.name)==FW.read_bytes(),
                'packaged FWSC not linked candidate')
    print('STAGE AH READ-ONLY AUDIO ROUTER LINK PASS. NO FLASH. UPLOAD:',BUNDLE)

if __name__=='__main__':build()
