#!/usr/bin/env python3
"""FM-1_792 Stage AF build: identical legacy DX7 fallback voices, reduced ROM.

Uses ALL inherited Stage AC/Stage W/Stage V safety gates. No relaxation of
16KiB reserve. No new sample/VM write permission. DO NOT FLASH BEFORE AUDIT.
"""
from pathlib import Path
import hashlib
import zipfile
import build_beta903_stageac as stageac
import beta903_stageac_controls as ac
import beta904_stageaf_controls as af

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware'/'ac791n'/'build'
PARENT_FW=BUILD/'FM1_BBoy_Beta903_FM-1_791_BBX1_RX_REVIEW_ONLY.fwsc'
PARENT_FW_SHA='6164dbd4eef26541cbab37d25db4abfe9e788bb297230d7eb35a2af404a23502'
TARGET='FM-1_792'
FW=BUILD/'FM1_BBoy_Beta904_FM-1_792_VoiceDedup_REVIEW_ONLY.fwsc'
REPORT=BUILD/'Beta904_FM792_Voice_Dedup_Build_Report.txt'
BUNDLE=BUILD/'Beta904_FM792_Voice_Dedup_Review_Bundle.zip'

def require(ok,description):
    if not ok:raise RuntimeError('STOP: Stage AF '+description)

def sha(b):return hashlib.sha256(b).hexdigest()

def main():
    require(PARENT_FW.is_file() and sha(PARENT_FW.read_bytes())==PARENT_FW_SHA,
            'FM-1_791 audited firmware not found or SHA mismatch')
    old_patch,old_reverse,old_product=ac.patch_790,ac.reverse_790,ac.PRODUCT
    # Stage AF independently proves exact byte equivalence of all eight voices
    # to the linked 50-voice bank. The historical Beta691 validator itself runs
    # UNCHANGED on a temporary in-memory verification view containing only
    # those independently proven 8 * 155 bytes; the actual FWSC is untouched.
    legacy_checker=(stageac.stagew.previous.legacy.base.musical.b699.b698
                    .b697.b694.b693.b691)
    original_voice_check=legacy_checker.check_linked
    generated_main=BUILD/'beta43_src'/'bboy_beta43.c'
    dedup_voice_check=af.link_validator_for_dedup(
        original_voice_check, lambda: generated_main.read_text())
    old_paths=(stageac.FW,stageac.REPORT,stageac.BUNDLE)
    def patched(s):return af.patch_791(old_patch(s))
    def reversed_src(s):return old_reverse(af.reverse_792(s))
    try:
        ac.patch_790=patched;ac.reverse_790=reversed_src;ac.PRODUCT=TARGET
        stageac.FW=FW;stageac.REPORT=REPORT;stageac.BUNDLE=BUNDLE
        legacy_checker.check_linked=dedup_voice_check
        stageac.build()  # all original FM790/791 source and linked checks still run
        require(dedup_voice_check.stageaf_check_calls[0] >= 1,
                'original Beta691 validator never exercised')
    finally:
        ac.patch_790,ac.reverse_790,ac.PRODUCT=old_patch,old_reverse,old_product
        stageac.FW,stageac.REPORT,stageac.BUNDLE=old_paths
        legacy_checker.check_linked=original_voice_check
    require(FW.is_file() and REPORT.is_file() and BUNDLE.is_file(), 'JieLi build incomplete')
    with zipfile.ZipFile(BUNDLE) as z:
        require(z.testzip() is None,'damaged review bundle')
        src=z.read('bboy_beta43.c').decode('utf-8')
        require(af.reverse_792(src) is not None,'source reversal failed')
        from beta71_stage_d_finalize import inspect as inspect_fw
        _,_,_,_,app=inspect_fw(FW.read_bytes(), TARGET)
        # The inherited builder is loaded through its own nested module chain.
        # A fresh `import build_beta691` can return a DIFFERENT module object,
        # even though the exact checker used by this build was restored.
        # Verify the actual patched module instance, not an import alias.
        require(legacy_checker.check_linked is original_voice_check,
                'original Beta691 validator not restored in inherited chain')
        historical=legacy_checker
        voice_source=(historical.b690.b689.b688.b687.b686.b685.b684
                      .b683.b682.b68.b643.b.b63.b59.b56.b54.b531
                      .b53.b521.b51.b47.b46.factory.validated_voices())
        af.stageaf_link_equivalence(app,src,voice_source)
        require('BB46_FACTORY_VCED' not in src and src.count('bb904_legacy_id')==2,
                'duplicate table survived or mapping missing')
        require(z.read(FW.name)==FW.read_bytes(),'firmware in review bundle differs')
    # This report is appended only after inherited checked FWSC and reviewed ELF exist.
    earlier=REPORT.read_text()
    REPORT.write_text('\n'.join([
        'STAGE AF / FM-1_792 — LOSSLESS LEGACY FM VOICE DEDUPLICATION',
        'EIGHT voice outputs proven identical across 155 VCED bytes each.',
        'Original Beta691 link validator RUN UNCHANGED on a temporary in-memory',
        'voice-equivalent verification view; not used to build or package FWSC.',
        'Actual app independently checked for exact 6400-byte original 50-voice bank',
        'and complete absence of all eight redundant 155-byte VCED entries.',
        'The original curated 50-voice packed bank and preset IDs remain unchanged.',
        'FM790 project saving, FM791 BBX1 USB receiver and original OTA gate unchanged.',
        'Original 16KiB protected reserve STILL ENFORCED by inherited build.',
        'No new sample flash writes or playback switches.',
        'BUILD / LINK RESULT NEEDS INDEPENDENT AUDIT — DO NOT FLASH.',
        'Firmware SHA256: '+sha(FW.read_bytes()),'',earlier]))
    temp=BUNDLE.with_suffix('.tmp')
    with zipfile.ZipFile(BUNDLE) as zin,zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as out:
        seen=set()
        for item in zin.infolist():
            require(item.filename not in seen,'duplicate ZIP entry')
            seen.add(item.filename)
            data=REPORT.read_bytes() if item.filename==REPORT.name else zin.read(item.filename)
            out.writestr(item,data)
        for filename in ('beta904_stageaf_controls.py','build_beta904_stageaf.py'):
            require(filename not in seen,'duplicate AF script entry')
            out.writestr(filename,(ROOT/'hardware/ac791n/tools'/filename).read_bytes())
    temp.replace(BUNDLE)
    print('STAGE AF FM-1_792 REFERENCE-LINK PASS; DO NOT FLASH; UPLOAD:',BUNDLE)

if __name__=='__main__':main()
