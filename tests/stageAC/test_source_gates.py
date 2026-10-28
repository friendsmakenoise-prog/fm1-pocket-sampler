"""Stage AC source validation against the pinned pre-AC FM-1_785 lineage.

Never use build/beta43_src/bboy_beta43.c as the input: a preceding compile can
leave FM-1_791 in that path, making source-gate tests fail for the wrong reason.
"""
from pathlib import Path
import hashlib
import sys
import zlib

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'hardware/ac791n/tools'))
import beta901_stagev_controls as v
import beta902_stagew_controls as w
import beta903_stageac_controls as ac
import beta72_sync_controls as sync

fixture = root / 'tests/fixtures/beta898_installed_fm785_main.c.zlib'
assert fixture.is_file(), 'STOP: pinned FM-1_785 fixture missing'
original = zlib.decompress(fixture.read_bytes()).decode('utf-8')
stagev = v.patch_main(original)
fm790 = w.promote(stagev)
assert w.demote(fm790) == stagev and v.shadow_main(stagev) == original
# Immutable reviewed FM-1_790 generated source: Stage W bundle SHA-256.
assert hashlib.sha256(fm790.encode()).hexdigest() == '71f697b4652c7ce863aeed19af95b8b8beab77519b40c80eb45093eb30523f45', 'STOP: FM-1_790 source does not match audited lineage'

actual = ac.patch_790(fm790)
assert ac.reverse_790(actual) == fm790
assert actual.count(ac.INSERT) == 1 and actual.count(ac.DISPATCH_NEW) == 1
assert actual.count(sync.NEW) == 1, 'STOP: inherited 7.2.1 dispatch changed'
assert actual.count(w.LEGACY_FLASH_GATE) == 1 and w.STAGEU_FLASH_GATE not in actual
assert actual.count('if (!bbx_receipt_service())') == 1
assert '#include "bbx_receipt_service.c"' in actual
assert actual.count('bb789_align_generation_before_save()') == fm790.count('bb789_align_generation_before_save()')

# The injection must fail closed on mutated anchors / duplicate application.
for mutated in (fm790.replace(ac.ANCHOR, '', 1), fm790.replace(ac.DISPATCH, '', 1)):
    try: ac.patch_790(mutated)
    except ValueError: pass
    else: raise AssertionError('STOP: AC accepted missing inherited anchor')
try: ac.patch_790(actual)
except ValueError: pass
else: raise AssertionError('STOP: AC accepted duplicate injection')

for name in ('bbx_receipt_service.c', 'bbx_receipt_core.c'):
    code = (root / 'hardware/ac791n/project' / name).read_text()
    for forbidden in ('bbu_prog_ram(', 'fl_prog_ram(', 'fl_erase4k_ram(',
                      'ota_prog(', 'syscfg_write(', 'sample_switch('):
        assert forbidden not in code, (name, forbidden)
assert 'a->status=BBX_R_LOCKED' in (root / 'hardware/ac791n/project/bbx_receipt_core.c').read_text()
print('PASS: FM790 pinned-source reversible BBX wrapper, unchanged legacy dispatch/OTA gate, write-free receiver')
