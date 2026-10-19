"""FM-1_772 Beta 8.6 performance trim: exact-source and USB fallback regression."""
from __future__ import annotations
import hashlib, pathlib, re, shutil, subprocess, sys, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
import beta86_gaptrim_controls as c
SOURCE=ROOT/'hardware/ac791n/baselines/bboy_fm771_source.c'
GAP=ROOT/'hardware/ac791n/baselines/bb71g_original_source.c'
BUILDER=ROOT/'hardware/ac791n/tools/build_beta86_gaptrim.py'
REPORTER=ROOT/'scripts/report-beta86-resources.py'
SHELL=ROOT/'scripts/build-beta86-gaptrim-macos.sh'
README=ROOT/'docs/Beta86_Readme.md'
SERVICE='static __attribute__((noinline,used)) uint32_t bb71g_gap_service(void)\n{\n'

class Beta86Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=SOURCE.read_text(); cls.old_gap=GAP.read_text()
        cls.new=c.patch_main(cls.old);cls.new_gap=c.patch_gap(cls.old_gap)

    def test_01_exact_pinned_771_source(self):
        self.assertEqual(c.sha(self.old),c.PARENT_SHA)
        self.assertEqual(c.sha(self.old_gap),c.GAP_PARENT_SHA)
    def test_02_target_sha(self):
        self.assertEqual(c.sha(self.new),c.TARGET_SHA)
        self.assertEqual(c.sha(self.new_gap),c.GAP_TARGET_SHA)
    def test_03_both_exactly_reversible(self):
        self.assertEqual(c.shadow_main(self.new),self.old)
        self.assertEqual(c.shadow_gap(self.new_gap),self.old_gap)
    def test_04_reject_modified_input(self):
        for source,fn in ((self.old,c.patch_main),(self.old_gap,c.patch_gap)):
            with self.assertRaises(ValueError):fn(source+' ')
    def test_05_reject_modified_output(self):
        for source,fn in ((self.new,c.shadow_main),(self.new_gap,c.shadow_gap)):
            with self.assertRaises(ValueError):fn(source+' ')
    def test_06_new_main_only_macro(self):
        self.assertEqual(self.new.replace(c.ENABLE,''),self.old)
        self.assertEqual(self.new.count(c.ENABLE),1)
        self.assertEqual(self.new.count('#include "bb71g_gap_read.c"'),1)
    def test_07_gap_only_function_guard(self):
        self.assertEqual(self.new_gap.replace(c.START,'').replace(c.END,''),self.old_gap)
        self.assertEqual(self.new_gap.count(c.START),1)
        self.assertEqual(self.new_gap.count(c.END),1)
    def test_08_source_does_not_add_write_permissions(self):
        for term in ('ota_erase(', 'fl_write(', 'fl_erase(', 'ota_prog(', 'flash_write(', 'flash_erase('):
            self.assertEqual(self.new.count(term),self.old.count(term))
            self.assertEqual(self.new_gap.count(term),self.old_gap.count(term))
    def test_09_caps_identity_project_ota_dispatch_unchanged(self):
        for term in ('bb694_caps_service()', 'bb72_sync_service()', 'bb_recovery_ota_service()',
                     '#include "bb72_project_sync.c"','boot_recovery_requested(void)',
                     'bb78_frame_start('):
            self.assertEqual(self.new.count(term),self.old.count(term),term)
        self.assertIn('if (!bb694_caps_service() && !bb697_probe_service() && !bb698_scan_service() && !bb699_control_service() && !bb71g_gap_service() && !bb72_sync_service()) bb_recovery_ota_service();',self.new)
    def test_10_gap_original_backup_stays_in_source(self):
        for term in ('ota_fread(off,buf,BB71G_READ_BYTES)', 'BB71G_BASE',
                     'BBOY GAP READONLY 71 STAGE G','ota_wire_send(wire,BB71G_RESPONSE_LEN)'):
            self.assertIn(term,self.new_gap)
    def test_11_native_stub_returns_zero_and_falls_through(self):
        cc=next((p for p in ('cc','clang','gcc') if shutil.which(p)),None)
        if not cc:self.skipTest('No host C compiler')
        service=self.new_gap[self.new_gap.index(SERVICE):]
        source='''#include <stdint.h>\n#define BBOY_PERFORMANCE_GAP_READ_DISABLED 1\n'''+service+'''
static int caps=0,sync=0,ota=0;
static uint32_t bb694_caps_service(void){++caps;return 0;}
static uint32_t bb697_probe_service(void){return 0;}
static uint32_t bb698_scan_service(void){return 0;}
static uint32_t bb699_control_service(void){return 0;}
static uint32_t bb72_sync_service(void){++sync;return 0;}
static void bb_recovery_ota_service(void){++ota;}
static void service_update(void){
 if (!bb694_caps_service() && !bb697_probe_service() && !bb698_scan_service() && !bb699_control_service() && !bb71g_gap_service() && !bb72_sync_service()) bb_recovery_ota_service();
}
int main(void){ if(bb71g_gap_service()!=0)return 1;service_update();return (caps==1 && sync==1 && ota==1)?0:2;}
'''
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'test.c';exe=pathlib.Path(d)/'test';p.write_text(source)
            x=subprocess.run([cc,'-std=c11','-Os','-Wall','-Wextra','-Werror',str(p),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(x.returncode,0,x.stderr)
            self.assertEqual(subprocess.run([str(exe)],capture_output=True).returncode,0)
    def test_12_inherited_build_resource_guards_unchanged(self):
        s=BUILDER.read_text()
        for key in ('parent.main()', 'parent.regen=regenerate',
                    'parent.sync.shadow_for_inherited=shadow_766',
                    'PIN_771,gaptrim.PARENT_SHA',
                    'gaptrim.shadow_main(full)',
                    'gaptrim.shadow_gap(compiled_gap)',
                    'FM-1_772', 'Beta86_GapTrim_Review_Bundle.zip'):
            self.assertIn(key,s)
        for key in ('MIN_FREE_APP=', 'MAX_RAM_DATA=', 'MAX_RAM_FAST=',
                    'MIN_FREE_APP =','MAX_RAM_DATA =','MAX_RAM_FAST ='):
            self.assertNotIn(key,s)
    def test_13_memory_diagnostic_is_read_only(self):
        s=REPORTER.read_text()
        for t in ('build_beta86_gaptrim.py','extract_gate','memory/headroom constraints violated',
                  'Beta86_GapTrim_Resource_Diagnostic.txt'):
            self.assertIn(t,s)
        self.assertNotIn('MIN_FREE_APP=',s)
    def test_14_all_scripts_syntax_valid(self):
        for p in (BUILDER,REPORTER,ROOT/'hardware/ac791n/tools/beta86_gaptrim_controls.py'):
            compile(p.read_text(),str(p),'exec')
        self.assertEqual(subprocess.run(['bash','-n',str(SHELL)]).returncode,0)
    def test_15_exact_build_lineage_to_771(self):
        text=BUILDER.read_text()
        for s in ('src771=perf.patch(src770)', 'src772=gaptrim.patch_main(src771)',
                  'new_gap=gaptrim.patch_gap(parent_gap)', 'p.write_text(src772)',
                  'gap_path.write_text(new_gap)', 'gaptrim.shadow_main(src)',
                  'bb71g_gap_read.c'):
            self.assertIn(s,text)
    def test_16_document_real_legacy_command_loss(self):
        s=README.read_text()
        for cmd in ('0x02','0x03','0x04','0x05','0x01','0x10','0x15', 'FM-1_770','FM-1_771','FM-1_772'):
            self.assertIn(cmd,s)
        self.assertIn('review-only',s.lower())
    def test_17_no_audio_ui_c_changes(self):
        # Stable sampled source is exactly preserved apart from one configuration macro.
        self.assertEqual(len(self.new)-len(self.old),len(c.ENABLE))
        for token in ('bb903_render_strip','bb77_delay','bb78_repeat','bb65_render_seq'):
            self.assertEqual(self.new.count(token),self.old.count(token))

if __name__=='__main__': unittest.main()
