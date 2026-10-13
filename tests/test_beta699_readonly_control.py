"""Beta6.9.9 independent offline tests; no MIDI or live flash operations."""
import ast,importlib.util,re,subprocess,shutil,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PATCH=ROOT/'hardware/ac791n/tools/beta699_readonly_control.py'
HOST=ROOT/'desktop/tools/bboy_beta699_control.py'
BUILD=ROOT/'hardware/ac791n/tools/build_beta699.py'

def load(path,name):
    s=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
p=load(PATCH,'bb699_patch_test')
h=load(HOST,'bb699_host_test')

def u32(n):return tuple((n>>(7*k))&127 for k in range(5))
def frame(site=0,nonce=(4,7),status=0,flash=1,ff=0,zero=1,fnv=0x12345678):
    body=h.REPLY+tuple(nonce)+(site,status,flash,ff&127,(ff>>7)&127,
                               zero&127,(zero>>7)&127)+u32(fnv)
    return list(body)+[(127-sum(body)%128)%128]

class Protocol(unittest.TestCase):
    def test_two_fixed_address_controls(self):
        self.assertEqual(h.SITES,(0x4000,0x5000))
        self.assertEqual(h.SIZE,256)
    def test_exact_request(self):
        self.assertEqual(h.request((4,7),1),[125,66,66,1,4,4,7,1])
        for site in (-1,2,1.0,3):
            with self.assertRaises(ValueError):h.request((4,7),site)
    def test_malformed_nonce_refused(self):
        for nonce in ((129,0),(-1,0),(1,),('1',4)):
            with self.assertRaises(ValueError):h.request(nonce,0)
    def test_full_success_parse(self):
        q=h.parse(frame(),(4,7),0)
        self.assertEqual(q['status'],0);self.assertEqual(q['zero'],1)
        self.assertEqual(q['fnv32'],0x12345678)
        self.assertEqual(q['offset'],0x4000)
    def test_wrong_nonce_site_bad_checksum_refused(self):
        r=frame();mutations=[(r,(4,8),0),(r,(4,7),1)]
        for row,nonce,site in mutations:
            with self.assertRaises(h.old.ProtocolError):h.parse(row,nonce,site)
        bad=r.copy();bad[-1]^=1
        with self.assertRaises(h.old.ProtocolError):h.parse(bad,(4,7),0)
    def test_flash_mismatch_or_invalid_counts(self):
        for x in [frame(status=0,flash=0),frame(ff=256,zero=1),frame(status=4)]:
            with self.assertRaises(h.old.ProtocolError):h.parse(x,(4,7),0)
    def test_error_cannot_claim_data(self):
        with self.assertRaises(h.old.ProtocolError):h.parse(frame(status=2), (4,7),0)
        self.assertEqual(h.parse(frame(status=2,zero=0,fnv=0),(4,7),0)['status'],2)
    def test_hash_responds_to_non_ff_contents(self):
        self.assertNotEqual(h.fnv(bytes([255])*256),h.fnv(bytes(range(256))))
    def test_reference_package_exact_original(self):
        # When an earlier exact Beta698 FWSC is present, the independent
        # unpacker must reconstruct two known programmed regions, not 0xFF.
        fw=ROOT/'hardware/ac791n/build/FM1_BBoy_Hardware_Beta698.fwsc'
        if not fw.exists():self.skipTest('previous FWSC not stored in this repo checkout')
        original=h.PINNED_PROD
        try:
            h.PINNED_PROD='FM-1_993'
            rows=h.read_fwsc_control_bytes(fw)
        finally:h.PINNED_PROD=original
        self.assertEqual([x[0] for x in rows],[0x4000,0x5000])
        self.assertTrue(all(x[1]<256 for x in rows))
    def test_report_halts_on_mismatch(self):
        expected=[(0x4000,1,1,0x12345678),(0x5000,2,1,0x11111111)]
        actual=[dict(site=0,status=0,chip=1,ff=1,zero=1,fnv32=0x12345678),
                dict(site=1,status=0,chip=1,ff=2,zero=1,fnv32=0x22222222)]
        # Test report lines without reading a missing FWSC.
        from unittest.mock import patch
        with patch.object(h.Path,'read_bytes',return_value=b'FWSC'):
            s=h.report_text('now','Felucca','Felucca','ref.fwsc',expected,actual,None)
        self.assertIn('MISMATCH/NOT_READ',s)
        self.assertIn('DO NOT CLAIM VM ERASURE VALIDATED',s)
    def test_host_has_no_flash_write_or_erase(self):
        src=HOST.read_text()
        for bad in ('ota_prog(', 'fl_erase(', 'fl_prog(', 'flash_write(', 'program_page(', 'erase_sector('):
            self.assertNotIn(bad,src)

class Source(unittest.TestCase):
    def fixture(self):
        return '\n'.join([
           '#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)',
           'static uint8_t flash_ok;',
           'static int ota_fread(uint32_t off, void *dst, uint32_t n);',
           'static __attribute__((noinline,used)) uint32_t bb694_caps_service(void)',
           'static __attribute__((noinline,used)) uint32_t bb697_probe_service(void)',
           p.OTA_ANCHOR,p.DISPATCH_OLD,'    ota_frame_done();',
           'static uint8_t bb430_seq_running;',
           'struct {unsigned active;} bb40_preview;',
           'struct {unsigned notes;} fm1_in;',
           'uint32_t notes=fm1_in.notes;',
           p.AUDIO_IDLE_SIGNATURE,
           'static __attribute__((noinline,used)) uint32_t bb698_scan_service(void)',
           p.SOURCE_INSERT_ANCHOR,
           '"FM-1_993" "FM-1_993" "FM-1_993" "FM-1_993" "FM-1_993"',
        ])
    def test_patch_preserves_all_chain_handlers(self):
        a=p.patch(self.fixture());p.validate(a)
        self.assertEqual(a.count('FM-1_994'),5)
        self.assertEqual(a.count(p.DISPATCH_NEW),1)
        self.assertIn('bb698_scan_service()',p.DISPATCH_NEW)
        self.assertIn('bb_recovery_ota_service()',p.DISPATCH_NEW)
    def test_unsafe_read_write_gates_rejected(self):
        for q in (self.fixture().replace('0x000E0000u, 0x000E5000u','0x000A0000u, 0x000DC000u'),
                  self.fixture().replace(p.DISPATCH_OLD,'if(1){}'),
                  self.fixture().replace('static uint8_t flash_ok;','')):
            with self.assertRaises(ValueError):p.patch(q)
    def test_code_contains_only_fixed_programmed_sites(self):
        self.assertEqual(p.CONTROLS,(0x4000,0x5000))
        for x in ('ota_fread(off,buf,BB699_READ_BYTES)', 'bb430_seq_running',
                  'irq_restore(irq);','p[7]>=2u','!bb40_audio_idle()'):
            self.assertIn(x,p.CORE)
        for x in ('ota_erase(', 'ota_prog(', 'fl_erase(', 'fl_prog(', 'fl_write('):
            self.assertNotIn(x,p.CORE)
    def test_builder_inherits_existing_beta698_full_compile_chain(self):
        src=BUILD.read_text()
        self.assertIn("PARENT=HERE/'build_beta698.py'",src)
        self.assertIn('b698.validate_linked(shadow_app,shadow_src)',src)
        self.assertIn('b698.b697.b694.b693.custom_bank(shadow_990)',src)
        self.assertIn('FM1_BBoy_Hardware_Beta699.fwsc',src)
        self.assertIn('DO NOT FLASH',src)
    def test_all_py_syntax(self):
        for x in (PATCH,HOST,BUILD):ast.parse(x.read_text())

class NativeC(unittest.TestCase):
    def test_actual_C_handler_ranges_busy_and_readonly(self):
        cc=shutil.which('cc') or shutil.which('clang')
        if not cc:self.skipTest('native C compiler not found')
        prefix=r'''
#include <stdint.h>
#include <assert.h>
#include <string.h>
static uint8_t req[8],reply[22];static uint32_t len,reads,offset,interrupts,done;
static uint8_t flash_ok=1,bb430_seq_running=0;
static struct {uint8_t active;} bb40_preview;
static struct {uint32_t notes;} fm1_in;
static int bb40_audio_idle(void){return 1;}
static int ota_frame_get(const uint8_t **p,uint32_t *n){*p=req;*n=len;return 1;}
static void ota_frame_done(void){++done;}
static uint32_t irq_save(void){++interrupts;return 1;}
static void irq_restore(uint32_t x){assert(x==1);--interrupts;}
static int ota_fread(uint32_t off,void *buf,uint32_t n){
 assert(n==256);assert(off==0x4000||off==0x5000);
 ++reads;offset=off;for(uint32_t i=0;i<n;i++)((uint8_t*)buf)[i]=(uint8_t)i;
 return 0;
}
static int ota_wire_send(const uint8_t *src,uint32_t n){assert(n==22);memcpy(reply,src,n);return 0;}
static void bb694_put_u32_7(uint8_t *p,uint32_t h){for(int i=0;i<5;i++){p[i]=(uint8_t)(h&127);h>>=7;}}
'''
        main=r'''
int main(void){
 memset(req,0,sizeof req);req[0]=0x7D;req[1]=0x42;req[2]=0x42;req[3]=1;req[4]=4;
 req[5]=6;req[6]=10;len=8;
 for(int k=0;k<2;k++){
  uint32_t n=reads;req[7]=(uint8_t)k;
  assert(bb699_control_service()==1&&reads==n+1);
  assert(offset==(k?0x5000u:0x4000u));
  assert(reply[9]==0&&reply[10]==1&&reply[11]==1&&reply[12]==0&&reply[13]==1&&reply[14]==0);
  assert(reply[21]==0xf7);assert(interrupts==0);
  uint32_t c=0;for(int i=1;i<=20;i++){assert(reply[i]<128);c+=reply[i];}
  assert((c&127)==127);
 }
 uint32_t n=reads;req[7]=2;
 assert(bb699_control_service()==0&&reads==n);
 req[7]=0;flash_ok=0;
 assert(bb699_control_service()==1&&reads==n&&reply[9]==1);
 flash_ok=1;bb430_seq_running=1;
 assert(bb699_control_service()==1&&reads==n&&reply[9]==2);
 bb430_seq_running=0;fm1_in.notes=1;
 assert(bb699_control_service()==1&&reads==n&&reply[9]==2);
 assert(interrupts==0);return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);src=d/'core.c';exe=d/'core';src.write_text(prefix+p.CORE+main)
            run=subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror','-O0',str(src),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
if __name__=='__main__':unittest.main()
