"""Offline regression suite: FM-1_771 performance USB profile (no device IO)."""
from __future__ import annotations
import hashlib,os,pathlib,re,subprocess,sys,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
import beta85_perftrim_controls as ctl
BASE=ROOT/'hardware/ac791n/baselines/bboy_fm770_source.c'
BUILD=ROOT/'hardware/ac791n/tools/build_beta85_perftrim.py'
REPORT=ROOT/'scripts/report-beta85-resources.py'
SERVICES=('bb697_probe_service','bb698_scan_service','bb699_control_service')


def get_service(source,name):
    sig=f'static __attribute__((noinline,used)) uint32_t {name}(void)\n{{\n'
    assert source.count(sig)==1
    pos=source.index(sig);st=pos+len(sig);depth=1;at=st
    while depth:
        if source[at]=='{':depth+=1
        elif source[at]=='}':depth-=1
        at+=1
    return source[pos:at]

class Beta85Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=BASE.read_text()
        cls.new=ctl.patch(cls.old)

    def test_01_exact_pinned_source(self):
        self.assertEqual(ctl.sha(self.old),ctl.PARENT_SHA)
        self.assertEqual(ctl.sha(self.new),ctl.TARGET_SHA)

    def test_02_exact_source_reversibility(self):
        self.assertEqual(ctl.shadow(self.new),self.old)

    def test_03_reject_wrong_parent(self):
        with self.assertRaises(ValueError):ctl.patch(self.old+' ')

    def test_04_reject_changed_target(self):
        with self.assertRaises(ValueError):ctl.shadow(self.new+' ')

    def test_05_three_functions_only(self):
        for name in SERVICES:
            orig=get_service(self.old,name)
            patched=get_service(self.new,name)
            self.assertEqual(patched.replace(ctl.INSERT_START,'').replace(ctl.INSERT_END,''),orig)
            self.assertEqual(patched.count('return 0u;'),orig.count('return 0u;')+1)
        self.assertEqual(self.new.count(ctl.ENABLE_MARKER),1)

    def test_06_only_intended_diff(self):
        old=self.new.replace(ctl.ENABLE_MARKER,'',1)
        for name in SERVICES:
            new_body=get_service(old,name)
            old=old.replace(new_body,new_body.replace(ctl.INSERT_START,'').replace(ctl.INSERT_END,''),1)
        self.assertEqual(old,self.old)

    def test_07_identity_caps_project_and_ota_unchanged(self):
        for line in ('if (!bb694_caps_service() && !bb697_probe_service() && !bb698_scan_service() && !bb699_control_service() && !bb71g_gap_service() && !bb72_sync_service()) bb_recovery_ota_service();',
                     '#include "bb72_project_sync.c"','#include "bb71g_gap_read.c"',
                     'static int boot_recovery_requested(void)',
                     'static void normal_loop(void)'):
            self.assertIn(line,self.old)
            self.assertEqual(self.new.count(line),self.old.count(line))

    def test_08_no_new_flash_write_primitives(self):
        added=''.join(self.new.splitlines(keepends=True))
        for bad in ('ota_erase(', 'flash_write(', 'flash_erase(', 'fl_erase(', 'ota_prog('):
            self.assertEqual(self.new.count(bad),self.old.count(bad))

    def test_09_marker_strings_retained_for_inherited_guards(self):
        for marker in ('BBOY VM FINGERPRINT READONLY 992','BBOY VM PAGE AUDIT READONLY 993',
                        'BBOY PHYSICAL READ CONTROL 994'):
            self.assertEqual(self.old.count(marker),1)
            self.assertEqual(self.new.count(marker),1)

    def test_10_native_compiled_stubs_and_fallback(self):
        compiler=next((x for x in ('cc','clang','gcc') if __import__('shutil').which(x)),None)
        if not compiler:self.skipTest('C compiler unavailable')
        functions='\n'.join(get_service(self.new,n) for n in SERVICES)
        demo='''#include <stdint.h>\n#define BBOY_PERFORMANCE_DIAGNOSTICS_DISABLED 1\n'''+functions+'''
static int ota_count=0; static int caps_count=0; static int sync_count=0;
static uint32_t bb694_caps_service(void){++caps_count;return 0;}
static uint32_t bb71g_gap_service(void){return 0;}
static uint32_t bb72_sync_service(void){++sync_count;return 0;}
static void bb_recovery_ota_service(void){++ota_count;}
static void service_update(void){
if (!bb694_caps_service() && !bb697_probe_service() && !bb698_scan_service() && !bb699_control_service() && !bb71g_gap_service() && !bb72_sync_service()) bb_recovery_ota_service();
}
int main(void){ if(bb697_probe_service()||bb698_scan_service()||bb699_control_service())return 1;
service_update();return (caps_count==1 && sync_count==1 && ota_count==1)?0:2;}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src=pathlib.Path(tmp)/'stubs.c';exe=pathlib.Path(tmp)/'stubs';src.write_text(demo)
            proc=subprocess.run([compiler,'-std=c11','-O2','-Wall','-Wextra','-Werror',str(src),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(proc.returncode,0,proc.stderr)
            self.assertEqual(subprocess.run([str(exe)]).returncode,0)

    def test_11_build_remains_guarded_and_reversible(self):
        text=BUILD.read_text()
        for must in ('perf.patch(src770)','perf.shadow(src771)','midi.shadow(perf.shadow(full))',
                     'if perf.shadow(src)!=PIN_770.read_text()',
                     'parent.main()','parent.regen=regenerate',
                     'parent.sync.shadow_for_inherited=shadow_766',
                     'PIN_770,perf.PARENT_SHA'):
            self.assertIn(must,text)
        self.assertNotIn('MIN_FREE_APP=',text)
        self.assertNotIn('MAX_RAM_DATA=',text)
        self.assertNotIn('MAX_RAM_FAST=',text)
        self.assertIn('INCOMPATIBLE: 0x02/0x03/0x04',text)

    def test_12_resource_reader_never_lowers_limits(self):
        text=REPORT.read_text()
        self.assertIn('extract_gate',text)
        self.assertIn('build_beta85_perftrim.py',text)
        self.assertNotIn('MIN_FREE_APP=',text)
        self.assertNotIn('MAX_RAM_DATA=',text)
        self.assertIn('memory/headroom constraints violated',text)

    def test_13_python_files_compile(self):
        for p in (BUILD,REPORT,ROOT/'hardware/ac791n/tools/beta85_perftrim_controls.py'):
            compile(p.read_text(),str(p),'exec')

    def test_14_protocol_tradeoff_documented(self):
        r=(ROOT/'docs/Beta85_Readme.md').read_text()
        for token in ('0x02', '0x03', '0x04','0x10', '0x15','FM-1_770','FM-1_771'):
            self.assertIn(token,r)

if __name__=='__main__':unittest.main()
