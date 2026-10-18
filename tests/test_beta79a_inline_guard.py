"""Native DSP validation across all guarded resource profiles."""
from __future__ import annotations
import os, subprocess, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CTL=ROOT/'hardware/ac791n/tools/beta79a_duck_controls.py'
BASE=ROOT/'hardware/ac791n/baselines/bboy_fm763_source.c'
C_CODE=r'''int main(void){
  bb74_duck[5]=100u; bb79_trigger=1u;
  for(int i=0;i<64*25;i++) bb79_frame_start();
  if(bb79_channel_bus(5,1000000)>=1000000)return 1;
  if(bb79_channel_bus(0,1000000)!=1000000)return 2;
  for(int i=0;i<64*500;i++) bb79_frame_start();
  return bb79_channel_bus(5,1000000)!=1000000;
}
'''
EXEC_TEST='''import importlib.util,subprocess,tempfile,pathlib
spec=importlib.util.spec_from_file_location('ctl',r"__CTL__")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
with tempfile.TemporaryDirectory() as d:
 p=pathlib.Path(d);src=p/'test.c';exe=p/'test'
 src.write_text(__PRE__+m.DSP+__MAIN__)
 c=subprocess.run(['cc','-O2','-Wall','-Wextra','-Werror','-Wno-unused-function',str(src),'-o',str(exe)],capture_output=True,text=True)
 assert c.returncode==0,c.stderr
 r=subprocess.run([str(exe)],capture_output=True,text=True)
 assert r.returncode==0,r.stderr+' '+str(r.returncode)
'''
class GuardedProfiles(unittest.TestCase):
    def test_01_native_audio_for_every_profile(self):
        pre='#include <stdint.h>\nstatic uint8_t bb74_duck[6],bb74_duck_attack=10u,bb74_duck_release=120u;\n'
        script=EXEC_TEST.replace('__CTL__',str(CTL)).replace('__PRE__',repr(pre)).replace('__MAIN__',repr(C_CODE))
        for profile in ('tag4','tag3','bounded_tag3'):
            env=os.environ.copy();env['BB79_DUCK_PROFILE']=profile
            r=subprocess.run([sys.executable,'-c',script],env=env,capture_output=True,text=True)
            self.assertEqual(r.returncode,0,profile+': '+r.stderr)
    def test_02_exact_source_reversibility_for_all_profiles(self):
        script=f'''import importlib.util;from pathlib import Path; s=importlib.util.spec_from_file_location("ctl",r"{CTL}");m=importlib.util.module_from_spec(s);s.loader.exec_module(m);parent=Path(r"{BASE}").read_text();assert m.shadow(m.patch(parent))==parent'''
        for profile in ('tag4','tag3','bounded_tag3'):
            env=os.environ.copy();env['BB79_DUCK_PROFILE']=profile
            r=subprocess.run([sys.executable,'-c',script],env=env,capture_output=True,text=True)
            self.assertEqual(r.returncode,0,profile+': '+r.stderr)
    def test_03_guarded_script_never_relaxes_limits(self):
        sh=(ROOT/'scripts/build-beta79a-duck-macos.sh').read_text()
        self.assertIn('tag4 tag3 bounded_tag3',sh)
        self.assertIn('resource gate remains enforced',sh)
        self.assertIn('Beta79A_Duck_Profiles_Resource_Summary.txt',sh)
        diag=(ROOT/'scripts/report-beta79a-resources.py').read_text()
        self.assertIn('extract_gate(e.__traceback__)',diag)
        self.assertNotIn('MIN_FREE_APP=',diag)
    def test_04_linker_review_artifact_source_profile(self):
        s=(ROOT/'hardware/ac791n/tools/build_beta79a_duck.py').read_text()
        self.assertIn('comp.PROFILE',s)
        self.assertIn('comp.shadow(src764)',s)
        self.assertIn('REVIEW_ONLY',s)
if __name__=='__main__':unittest.main()
