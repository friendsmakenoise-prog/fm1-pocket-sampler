"""Prove shorter audit strings don't touch ducking computations or safety gates."""
from __future__ import annotations
import ast, importlib.util, os, subprocess, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/'hardware/ac791n/baselines/bboy_fm763_source.c'
CTL=ROOT/'hardware/ac791n/tools/beta79a_duck_controls.py'
spec=importlib.util.spec_from_file_location('bb79',CTL)
ctl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctl)

class ShortMarkerTests(unittest.TestCase):
    def test_01_minimal_change_only(self):
        self.assertEqual(ctl.PROFILES['tag4'].replace('"D764"','"BB79 DUCK764"'),
                         ctl.PROFILES['tag3'].replace('"D64"','"BB79 DUCK764"'))
        self.assertEqual(ctl.PROFILES['tag3'].replace('"D64"','"BB79 DUCK764"'),
                         ctl.PROFILES['bounded_tag3'].replace('"D64"','"BB79 DUCK764"').replace('if(!bb79_env', 'if(ch>=6u || !bb79_env'))
    def test_02_markers_unique_in_763_parent(self):
        parent=PIN.read_text()
        for marker in ('D764','D64'):
            self.assertNotIn('"'+marker+'"',parent)
        self.assertEqual(ctl.sha(parent),ctl.PARENT_SHA)
    def test_03_all_profiles_reversible(self):
        src=PIN.read_text()
        for profile in ('tag4','tag3','bounded_tag3'):
            env=os.environ.copy();env['BB79_DUCK_PROFILE']=profile
            run=subprocess.run([sys.executable,'-c',
                'import importlib.util;from pathlib import Path;'
                f's=importlib.util.spec_from_file_location("ctl",r"{CTL}");'
                'm=importlib.util.module_from_spec(s);s.loader.exec_module(m);'
                f'p=Path(r"{PIN}").read_text();assert m.shadow(m.patch(p))==p;'
                'assert m.patch(p).count(m.MARKER)==1'],
                env=env,capture_output=True,text=True)
            self.assertEqual(run.returncode,0,profile+': '+run.stderr)
    def test_04_exact_18db_duck_gain(self):
        d=ctl.PROFILES['tag4']
        for name,code in ctl.PROFILES.items():
            self.assertIn('cut=(((uint32_t)bb74_duck[ch]*bb79_env)*9u)>>10;',code)
            self.assertIn('return (input*(int64_t)(256u-cut))>>8;',code)
        self.assertEqual((100*255*9)>>10,224)
    def test_05_no_made_up_headroom(self):
        shell=(ROOT/'scripts/build-beta79a-duck-macos.sh').read_text()
        builder=(ROOT/'hardware/ac791n/tools/build_beta79a_duck.py').read_text()
        diagnostic=(ROOT/'scripts/report-beta79a-resources.py').read_text()
        self.assertIn('resource gate remains enforced',shell)
        self.assertIn('all three short-marker attempts failed',shell)
        self.assertIn('for profile in tag4 tag3 bounded_tag3; do',shell)
        self.assertIn('parent.main()',builder)
        self.assertIn('comp.shadow(src764)',builder)
        self.assertIn('if app.count(marker.encode())!=1:',builder)
        self.assertNotIn('MIN_FREE_APP=',diagnostic)
    def test_06_retain_range_contract(self):
        ctl.assert_bounded_call_sites(PIN.read_text())
        with self.assertRaises(ValueError):
            ctl.assert_bounded_call_sites(PIN.read_text().replace('mix += bb76_insert_bus(t,bus);', 'mix += bb76_insert_bus(6u,bus);'))

if __name__=='__main__':unittest.main()
