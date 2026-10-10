"""Host-only Beta 5.5 FIX4 regression tests: all original audio buses survive.

The actual JieLi link, DMA timing, source payload presence and preflight still
require the user's hardware build and its independently reviewed outputs.
"""
import ast
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / 'hardware/ac791n/tools/build_beta55.py'
BACKUP = ROOT / 'hardware/ac791n/tools/build_beta55.py.before_fix4'
INSTALLER = ROOT / 'scripts/install-beta55-fix4.py'


def extract_render():
    tree=ast.parse(BUILDER.read_text())
    v=[n for n in tree.body if isinstance(n,ast.Assign) and
       len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and
       n.targets[0].id=='FM_RENDER']
    if len(v)!=1:raise AssertionError('exactly one 5.5 FM_RENDER expected')
    return ast.literal_eval(v[0].value)


class Beta55Fix4AudioRouteTests(unittest.TestCase):
    def test_five_bus_audio_route_and_order(self):
        c=extract_render()
        calls=(
            'bb53_gain_i32((int32_t)sum,3u)',
            's=bb_sample_mix_one(s);',
            's=bb440_click_mix_one(s);',
            's=bb_chop_mix_one(s);',
            's=bb40_preview_mix_one(s);',
            's=(int32_t)(((int64_t)s*(int64_t)master)>>12);',
            's=bb_clip24(s);',
            'out[2u*pos]=s;',
            'out[2u*pos+1u]=s;'
        )
        self.assertTrue(all(c.count(s)==1 for s in calls))
        self.assertEqual(list(map(c.index,calls)),sorted(map(c.index,calls)))

    def test_voice_sum_is_bounded_and_ramps_survive(self):
        c=extract_render()
        self.assertIn('int64_t sum=0;',c)
        self.assertIn('BB_MONO_XFADE_SAMPLES - i',c)
        self.assertIn('if(active==2u)sum=(sum*3)/4;',c)
        self.assertIn('else if(active>=4u)sum=sum/2;',c)
        self.assertLess(c.index('if(sum>0x7FFFFFLL)'),c.index('bb53_gain_i32('))
        self.assertNotIn('sum=(sum*(int64_t)master)>>12;',c)

    def test_full_safety_checks_remain(self):
        s=BUILDER.read_text()
        for anchor in (
            "hashes['app.ld']=retain_bb_fm_note_on_linker(",
            "KEEP(*(.text.bb_fm_note_on))",
            "for hit in b53._encoded53:",
            "if app.count(hit['coded'])!=1:",
            "if app.count(item['encoded'])!=1:",
            "STOP: Beta55 final 5-bus audio mix path missing or reordered",
            "PRODUCT='FM-1_959'",
            "bb55_sat_add",
        ):
            self.assertIn(anchor,s)

    def test_only_the_expected_builder_sections_changed(self):
        self.assertTrue(BACKUP.is_file())
        spec=importlib.util.spec_from_file_location('installer_beta55_fix4',INSTALLER)
        mod=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.patch(BACKUP.read_text()),BUILDER.read_text())

    def test_installer_rejects_double_apply_and_unknown_source(self):
        spec=importlib.util.spec_from_file_location('installer_beta55_fix4_more',INSTALLER)
        mod=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with self.assertRaises(SystemExit):
            mod.patch(BUILDER.read_text())
        with self.assertRaises(SystemExit):
            mod.patch('not a verified FM-1 source')


if __name__=='__main__':unittest.main()
