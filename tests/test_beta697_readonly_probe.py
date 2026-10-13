import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'hardware/ac791n/tools/beta697_readonly_probe.py'
spec=importlib.util.spec_from_file_location('beta697_readonly_probe_for_test',SCRIPT)
p=importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)

def fixture():
    return r'''
static uint8_t flash_ok;
static int ota_fread(uint32_t off, void *buf, uint32_t n);
static __attribute__((noinline,used)) uint32_t bb694_caps_service(void);
#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)
    ota_frame_done();
'''+"\n".join('char *id'+str(i)+'="FM-1_991";' for i in range(5))+r'''
static __attribute__((noinline,used)) void bb_recovery_ota_service(void)
{}
    if (!bb694_caps_service()) bb_recovery_ota_service();
static uint8_t bb430_seq_running;
static int bb40_preview;
fm1_in.notes;
static int bb40_audio_idle(void);
static void show_normal(void) {}
'''

class ReadOnlyPatchTests(unittest.TestCase):
    def test_three_fixed_nonprotected_sites(self):
        self.assertEqual(p.SITES,(0xA0000,0xB4000,0xC8000))
        for off in p.SITES:
            self.assertTrue(0x97000<=off and off+32<=0xDC000)
            self.assertFalse(0xE0000<=off<0xE5000)
    def test_patch_exact_anchor(self):
        s=p.patch(fixture())
        p.validate(s)
        self.assertEqual(s.count(p.PRODUCT),5)
        self.assertNotIn(p.BASE,s)
        self.assertIn(p.DISPATCH_NEW,s)
        self.assertIn('wire[19]=0xF7u;',s)
    def test_no_address_received(self):
        self.assertIn('p[7]>=3u',p.CORE)
        self.assertNotIn('off=p[',p.CORE)
        self.assertIn('BB697_READ_LEN 32u',p.CORE)
    def test_no_new_write_or_erase(self):
        self.assertNotIn('fl_erase',p.CORE)
        self.assertNotIn('fl_prog',p.CORE)
        self.assertNotIn('ota_erase(',p.CORE)
        self.assertNotIn('ota_prog(',p.CORE)
    def test_guard_before_read(self):
        c=p.CORE
        self.assertLess(c.index('if(!flash_ok)'),c.index('ota_fread(off,buf,BB697_READ_LEN)'))
        self.assertLess(c.index('bb430_seq_running'),c.index('ota_fread(off,buf,BB697_READ_LEN)'))
        self.assertLess(c.index('!bb40_audio_idle()'),c.index('ota_fread(off,buf,BB697_READ_LEN)'))
    def test_no_arbitrary_usb_frame_consumption(self):
        self.assertLess(p.CORE.index('p[7]>=3u)return 0u;'),p.CORE.index('ota_frame_done();'))
    def test_reject_missing_identity(self):
        with self.assertRaisesRegex(ValueError,'pristine'):
            p.patch(fixture().replace('FM-1_991','FM-1_990',1))
    def test_reject_ota_fallback_change(self):
        with self.assertRaisesRegex(ValueError,'OTA fallback'):
            p.patch(fixture().replace(p.DISPATCH_OLD,'    bb_recovery_ota_service();'))
    def test_reject_missing_write_guard(self):
        with self.assertRaisesRegex(ValueError,'flash guard missing'):
            p.patch(fixture().replace('0x000E5000u','0x000E6000u'))
    def test_reject_extra_ota_anchor(self):
        with self.assertRaisesRegex(ValueError,'expected one anchor'):
            p.patch(fixture()+p.OTA_ANCHOR)
    def test_reject_missing_audio_idle_guard(self):
        with self.assertRaisesRegex(ValueError,'audio_idle'):
            p.patch(fixture().replace('static int bb40_audio_idle(void);',''))
    def test_core_after_audio_idle_declaration(self):
        src=p.patch(fixture())
        self.assertGreater(src.index(p.FEATURE),src.index('static int bb40_audio_idle(void);'))
        self.assertLess(src.index(p.FEATURE),src.index('static void show_normal(void)'))
        self.assertLess(src.index('static __attribute__((noinline,used)) uint32_t bb697_probe_service(void);'),src.index(p.OTA_ANCHOR))
    def test_interrupt_guard(self):
        c=p.CORE
        self.assertLess(c.index('irq=irq_save();'),c.index('ota_fread(off,buf,BB697_READ_LEN)'))
        self.assertLess(c.index('ota_fread(off,buf,BB697_READ_LEN)'),c.index('irq_restore(irq);'))
    def test_inherited_build_gate_still_used(self):
        builder=(ROOT/'hardware/ac791n/tools/build_beta697.py').read_text()
        self.assertIn('b694.validate_linked(shadow_app,shadow_src)',builder)
        self.assertIn('replace(probe.DISPATCH_NEW,probe.DISPATCH_OLD)',builder)
        self.assertIn('if src.count(probe.DISPATCH_NEW)!=1',builder)
    def test_reply_has_valid_sysex_termination(self):
        self.assertIn('#define BB697_RESPONSE_LEN 20u',p.CORE)
        self.assertIn('wire[19]=0xF7u;',p.CORE)
    def test_full_core_c_harness(self):
        compiler=shutil.which('cc')
        self.assertIsNotNone(compiler,'C compiler required for hardware protocol host tests')
        header=r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
static uint8_t flash_ok=1,bb430_seq_running;
static struct {uint8_t active;} bb40_preview;
static struct {uint32_t notes;} fm1_in;
static uint8_t frame[8],sent[32];
static uint32_t sent_len, got,done,reads,read_off;
static int fail_read,quiet=1;
static int bb40_audio_idle(void){return quiet;}
static int irqs_off;
static uint32_t irq_save(void){irqs_off=1;return 0;}
static void irq_restore(uint32_t old){(void)old;irqs_off=0;}
static int ota_frame_get(const uint8_t **p,uint32_t *n){ if(!got)return 0;*p=frame;*n=8;return 1;}
static void ota_frame_done(void){done++;frame[5]=0x7F;frame[6]=0x7E;}
static int ota_wire_send(const uint8_t *p,uint32_t n){memcpy(sent,p,n);sent_len=n;return 0;}
static int ota_fread(uint32_t off,void *dst,uint32_t n){
 uint32_t i;reads++;read_off=off;
 if(!irqs_off)return 99;
 if(n!=32)return 88;
 if(fail_read)return -2;
 for(i=0;i<n;i++)((uint8_t*)dst)[i]=off==0xA0000u?0xFFu:(off==0xB4000u?0u:(uint8_t)i);
 return 0;
}
static void bb694_put_u32_7(uint8_t *p,uint32_t n){uint32_t i;for(i=0;i<5;i++){p[i]=n&127u;n>>=7u;}}
'''
        footer=r'''
static int check(int truth,int id){if(!truth){printf("FAIL %d\n",id);return 0;}return 1;}
static void init(uint8_t cmd,uint8_t site){
 frame[0]=0x7D;frame[1]=0x42;frame[2]=0x42;frame[3]=1;
 frame[4]=cmd;frame[5]=31;frame[6]=47;frame[7]=site;
 sent_len=0;got=1;done=0;reads=0;read_off=0;flash_ok=1;
 bb430_seq_running=0;bb40_preview.active=0;fm1_in.notes=0;quiet=1;fail_read=0;irqs_off=0;
}
static uint32_t readhash(void){uint32_t x=0,i;for(i=0;i<5;i++)x|=(uint32_t)sent[13+i]<<(i*7u);return x;}
static uint32_t checksum(void){uint32_t i,x=0;for(i=1;i<19;i++)x+=sent[i];return x&127u;}
int main(void){uint32_t i,fnv=2166136261u;
 init(0x02,0);
 if(!check(bb697_probe_service()==1,1)||!check(reads==1&&read_off==0xA0000u,2))return 1;
 if(!check(sent_len==20&&sent[0]==0xF0&&sent[19]==0xF7,3))return 1;
 if(!check(sent[6]==31&&sent[7]==47,4))return 1; /* nonce AFTER frame_done */
 if(!check(sent[9]==0&&sent[11]==32&&sent[12]==0,5))return 1;
 if(!check(checksum()==127,6)||!check(irqs_off==0,18))return 1;
 for(i=0;i<32;i++)fnv=(fnv^0xFFu)*16777619u;
 if(!check(readhash()==fnv,7))return 1;
 init(0x02,1);if(!check(bb697_probe_service()==1&&read_off==0xB4000u&&sent[12]==32,8))return 1;
 init(0x02,2);if(!check(bb697_probe_service()==1&&read_off==0xC8000u,9))return 1;
 init(0x02,3);if(!check(bb697_probe_service()==0&&reads==0&&done==0,10))return 1;
 init(0x03,0);if(!check(bb697_probe_service()==0&&reads==0&&done==0,11))return 1;
 init(0x02,0);flash_ok=0;if(!check(bb697_probe_service()==1&&sent[9]==1&&reads==0,12))return 1;
 init(0x02,0);bb430_seq_running=1;if(!check(bb697_probe_service()==1&&sent[9]==2&&reads==0,13))return 1;
 init(0x02,0);bb40_preview.active=1;if(!check(bb697_probe_service()==1&&sent[9]==2&&reads==0,14))return 1;
 init(0x02,0);fm1_in.notes=1;if(!check(bb697_probe_service()==1&&sent[9]==2&&reads==0,15))return 1;
 init(0x02,0);quiet=0;if(!check(bb697_probe_service()==1&&sent[9]==2&&reads==0,16))return 1;
 init(0x02,0);fail_read=1;if(!check(bb697_probe_service()==1&&sent[9]==3&&reads==1&&irqs_off==0,17))return 1;
 printf("18 protocol checks passed\n");return 0;
}
'''
        with tempfile.TemporaryDirectory() as t:
            c=Path(t)/'probe.c';exe=Path(t)/'probe'
            c.write_text(header+p.CORE+footer)
            compile_result=subprocess.run([compiler,'-std=c11','-Wall','-Wextra','-Werror',str(c),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(compile_result.returncode,0,compile_result.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+'\n'+run.stderr)
            self.assertIn('18 protocol checks passed',run.stdout)

if __name__=='__main__':unittest.main()
