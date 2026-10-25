"""Pure Python, offline compatibility-contract tests; no device, app or flash access."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'scripts'/'install-companion-fm784.py'
spec=importlib.util.spec_from_file_location('fm784_patcher',SCRIPT)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

OLD_FX='''FX_FIRMWARE = 'FM-1_783'
LEGACY_FIRMWARE = ('FM-1_751', 'FM-1_752')
SUPPORTED_FIRMWARE = LEGACY_FIRMWARE + (FX_FIRMWARE,)

def validate_target(firmware, parsed):
    if firmware not in SUPPORTED_FIRMWARE:
        raise ValueError('STOP: unaudited')
    if len(parsed['sections']) == 8 and firmware == 'FM-1_751':
        raise ValueError('STOP: 8-section')
    if parsed['fx_included'] and firmware != FX_FIRMWARE:
        raise ValueError('STOP: FX-complete projects require FM-1_783; do not downgrade them')
'''
OLD_SYNC='''import bboy_fxproject_783 as fx783
CHUNK=32
LIMIT=7616
SUPPORTED=fx783.SUPPORTED_FIRMWARE

def _x(fw, info, rec, bank):
    fx783.validate_target(fw,info)
    fx783.validate_target(fw,parse_bbp1(rec,bank))
    raise RuntimeError('STOP: FM-1_783 FX sync or compatible legacy firmware required;')
'''
OLD_UI='''import bboy_fxproject_783 as fx783
HELP='FM-1_783 FX-complete; On FM-1_783: FX-complete projects need FM-1_783.'
STATUS='Ports refreshed; select FM-1_783 or compatible legacy'
'''

class CompatibilityTests(unittest.TestCase):
    def test_expected_versions_only(self):
        ns={}
        exec(mod.patch_fx(OLD_FX),ns)
        self.assertEqual(ns['SUPPORTED_FIRMWARE'],('FM-1_751','FM-1_752','FM-1_783','FM-1_784'))
        for v in ('FM-1_783','FM-1_784'):
            ns['validate_target'](v,{'sections':list(range(1,9)),'fx_included':True})
        for v in ('FM-1_751','FM-1_752','FM-1_781','FM-1_782','FM-1_785','FM-1_999'):
            with self.subTest(version=v),self.assertRaises(ValueError):
                ns['validate_target'](v,{'sections':list(range(1,9)),'fx_included':True})

    def test_legacy_rules_preserved(self):
        ns={};exec(mod.patch_fx(OLD_FX),ns)
        ns['validate_target']('FM-1_752',{'sections':[1,2,3,4,5,6,7,8],'fx_included':False})
        with self.assertRaisesRegex(ValueError,'8-section'):
            ns['validate_target']('FM-1_751',{'sections':[1,2,3,4,5,6,7,8],'fx_included':False})

    def test_stale_or_duplicated_anchors_block(self):
        for bad in (OLD_FX.replace("FX_FIRMWARE = 'FM-1_783'", "FX_FIRMWARE = 'FM-1_999'"), OLD_FX+OLD_FX):
            with self.assertRaisesRegex(ValueError,'STOP'):
                mod.patch_fx(bad)

    def test_idempotent_and_tamper_checked(self):
        updated=mod.patch_fx(OLD_FX)
        self.assertEqual(mod.patch_fx(updated), updated)
        with self.assertRaisesRegex(ValueError,'STOP'):
            mod.patch_fx(updated.replace('firmware not in FX_FIRMWARES','firmware != FX_FIRMWARE'))

    def test_sync_guard_unchanged(self):
        updated=mod.patch_sync(OLD_SYNC)
        self.assertIn('fx783.validate_target(fw,info)',updated)
        self.assertIn('fx783.validate_target(fw,parse_bbp1(rec,bank))',updated)
        self.assertIn('CHUNK=32\nLIMIT=7616',updated)
        with self.assertRaisesRegex(ValueError,'STOP'):
            mod.patch_sync(OLD_SYNC.replace('SUPPORTED=fx783.SUPPORTED_FIRMWARE','SUPPORTED=("ANY",)'))

    def test_ui_copy_and_syntax(self):
        ui=mod.patch_ui(OLD_UI)
        self.assertIn('FM-1_783/784',ui)
        self.assertIn('FM-1_784',ui)

    def test_prepare_refuses_unrecognised_runtime_without_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            app=Path(temp)/'B-Boy Companion.app'
            res=app/'Contents'/'Resources';res.mkdir(parents=True)
            for n,body in [('bboy_companion.py',''),('bboy_fxproject_783.py',OLD_FX),
                           ('bboy_projectsync.py',OLD_SYNC),('bboy_projectui.py',OLD_UI),
                           ('bboy_projectfile.py','')]:
                (res/n).write_text(body)
            self.assertIn('FM-1_784',mod.prepare(app)['bboy_fxproject_783.py'].decode())
            before=(res/'bboy_projectsync.py').read_bytes()
            (res/'bboy_projectsync.py').write_text('unknown\n')
            with self.assertRaisesRegex(ValueError,'STOP'):
                mod.prepare(app)
            self.assertEqual((res/'bboy_projectsync.py').read_text(),'unknown\n')
            self.assertNotEqual(before,b'unknown\n')

if __name__=='__main__':unittest.main()
