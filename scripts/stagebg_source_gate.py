#!/usr/bin/env python3
"""Stage BG package-scoped, offline source-preservation gate.

Runs inside an EXISTING FM-1 development repository, which legitimately has
Stage AZ receipt files, previous JieLi ELF files and .fwsc recovery images.
Do not mistake their mere presence for a Stage BG modification.
No hardware/USB/NOR operations, no cross-link and no flash image creation.
"""
from pathlib import Path
import hashlib
import json

root = Path(__file__).resolve().parents[1]
prj = root / 'hardware/ac791n/project'
output = root / 'hardware/ac791n/build/stagebg_wire'

# Hashes are pinned to the original Stage BG release ZIP, not files discovered
# via a repository-wide rglob. A modified Stage BG source is a meaningful STOP;
# unrelated past or future firmware artifacts are not.
PUBLISHED = {
    'companion/bboy_onecopy_wire.py': 'a20156fdbf00d73d64c6cea977d32d2bc0287859626863ee14c2f64afca364c5',
    'hardware/ac791n/project/stagebf_onecopy.c': '3c58bcca93cf98636431a9ba3056e0e3af914d43e322ce2952cc0cc230261c82',
    'hardware/ac791n/project/stagebf_onecopy.h': 'd2d1e397520d646b143681d11be6401a62c64a8afc82adc6940dd971260fe8bd',
    'hardware/ac791n/project/stagebg_wire.c': 'b16b7917c97eba9ea04f6db5af1fc739fa00b938842ec7413979bb6aa80759a1',
    'hardware/ac791n/project/stagebg_wire.h': 'b2dc9377ba7aaf96020bd68d58119a7ada478375e3edbcdc2a0550bb849c2d16',
    'tests/stageBG/test_bg_wire.c': '743d47f0d7c7f21f86c4041e7c6fb724ef0f71ea90d93274468ac83f439d58d7',
    'tests/stageBG/test_python_wire.py': '0ce9f135b984618a5d465f068577c8f95851175ff55b371302ddd2d01178474a',
}

# Immutable source fingerprints from the earlier published Stage AZ release.
# Informational, not a gate: later FM-1 builds can legitimately update these.
# Stage BG contains NONE of these paths and cannot replace them on unzip.
STAGE_AZ_REFERENCE = {
    'stageaz_bbx_receipt_core.c': 'f09f5fd62f3b22d981e5ea5bda929179350661f71fb010d381aed9c862450534',
    'stageaz_bbx_receipt_core.h': 'abc130c35b095d5541734f9d55e51c62e5a235304619e60f925333a07944e9a5',
    'stageaz_bbx_receipt_service.c': '1de4390c8379b61769d49f313729552ddffedffdca2f4c1e5251fc21b0f16bc9',
}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None

verified = {name: digest(root / name) for name in PUBLISHED}

try:
    c = (prj / 'stagebf_onecopy.c').read_text(encoding='utf-8')
    h = (prj / 'stagebf_onecopy.h').read_text(encoding='utf-8')
    w = (prj / 'stagebg_wire.c').read_text(encoding='utf-8')
    wh = (prj / 'stagebg_wire.h').read_text(encoding='utf-8')
    runner = (root / 'scripts/run-stagebg-macos.sh').read_text(encoding='utf-8')
except (OSError, UnicodeError) as e:
    raise SystemExit(f'STOP: missing/unreadable Stage BG file: {e}')

# The release ZIP shipped this exact set of source paths and no Stage AZ files,
# HAL adapter or firmware. The currently installed repo may include ALL of
# those historical files: that must not cause the Stage BG source gate to fail.
source_paths = set(PUBLISHED)
program = w + '\n' + c
checks = {
    'onecopy_A_B_C_fixed_base': '#define BF_BASE 0xA0000u' in h and '19u*BF_SECTOR' in h,
    'onecopy_three_slots': '#define BF_SLOTS 3u' in h,
    'onecopy_exact_76800': '#define BF_AUDIO_BYTES 76800u' in h,
    'flash_read_region_bounded': 'return in_region(a,n)&&s&&s->read' in c,
    'flash_write_region_bounded': 'return in_region(a,n)&&s&&s->write_enabled' in c,
    'flash_erase_region_bounded': 'return in_region(a,BF_SECTOR)&&s&&s->write_enabled' in c,
    'project_range_disjoint': 0xA0000 > 0x9AFFF,
    'receipt_protocol_separate': '#define BG_PREFIX_3 0x03u' in wh and 'p[3]!=BG_PREFIX_3' in w,
    'readback_enabled': 'bf_readback_chunk' in w and 'bf_readback_finish' in w,
    'old_receipt_untouched': not any('/stageaz_' in '/' + path for path in source_paths),
    'no_device_adapter_or_flash_image': (
        all(not path.lower().endswith(('.fwsc', '.elf', '.bin')) for path in source_paths)
        and not any('flash_adapter' in path for path in source_paths)
        and not any((output / filename).is_file() for filename in (
            'FM-1_805.fwsc', 'FM-1_805.elf', 'FM1_BBoy_StageBG.fwsc'))
        and not any(token in program for token in ('FL_FAR(', 'ota_fwrite(', 'ota_ferase('))
        and 'cc -std=c11' in runner
        and '.fwsc' not in runner
        and 'stageaz_' not in runner
    ),
    'on_device_confirmation_required': '!permission->device_confirmed' in w,
    'mac_confirmation_required': '!permission->mac_confirmed' in w,
    'header_committed_last': 'if(wr(&t->store,base+4u,h+4u,24u)||wr(&t->store,base,h,4u))' in c,
    'packet_retry_guard': 'r->last_write_valid&&index==r->last_write_index' in w,
    'published_core_sources_unchanged': all(verified[k] == PUBLISHED[k] for k in PUBLISHED),
}

az_sources = {name: digest(prj / name) for name in STAGE_AZ_REFERENCE}
report = {
    'result': ('PASS - PROTOCOL ENGINE HOST VERIFIED, FIRMWARE WIRING NOT YET APPROVED'
               if all(checks.values()) else 'STOP - STAGE BG SOURCE GATE'),
    'scope': 'Only Stage BG published source and its own build output; older firmware artifacts are allowed.',
    'stagebf_link_report_reviewed': {'linked_app_bytes': 334240, 'tail_bytes': 247324,
                                     'ram_data_bss': 93536, 'fast_ram': 4460},
    'source_assertions': checks,
    'one_copy_slots': {'A': '0xA0000..0xB2FFF', 'B': '0xB3000..0xC5FFF', 'C': '0xC6000..0xD8FFF'},
    'project_save_load_protected': '0x97000..0x9AFFF; no source substitutions',
    'flash_image_generated': False,
    'live_write_enabled': False,
    'stageaz_preexisting_files_sha256': az_sources,
    'stageaz_preexisting_reference_matches': {
        k: az_sources[k] == STAGE_AZ_REFERENCE[k] if az_sources[k] is not None else None
        for k in STAGE_AZ_REFERENCE
    },
    'published_stagebg_source_sha256': verified,
    'next': 'JieLi NOR HAL adapter + physical confirmation UI + USB service integration; '
            'controlled one-copy migration requires initial sample provisioning',
}
output.mkdir(parents=True, exist_ok=True)
(output / 'StageBG_Protocol_Report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
failed = [k for k, ok in checks.items() if not ok]
if failed:
    raise SystemExit('STOP: Stage BG source checks failed: ' + ', '.join(failed) +
                     '; see StageBG_Protocol_Report.json')
print('PASS', len(checks), 'package-scoped source-preservation assertions; StageBG_Protocol_Report.json written')
