"""Beta 6.9.8 offline preflight tests (none access an FM-1)."""
import importlib.util
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
PATCH=ROOT/'hardware/ac791n/tools/beta698_readonly_pages.py'
HOST=ROOT/'desktop/tools/bboy_beta698_scan.py'
BUILD=ROOT/'hardware/ac791n/tools/build_beta698.py'


def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
p=load(PATCH,'beta698_patch')
h=load(HOST,'beta698_host')


def wire(fields):
    x=list(fields)
    return x+[(127-sum(x)%128)%128]


def u32(n):return [(n>>(7*i))&127 for i in range(5)]


def valid_response(slot=0,page=0,ff=256,zero=0,nonce=(4,7),status=0,fnv=None):
    if fnv is None:fnv=h.FNV_ALL_FF if ff==256 and zero==0 else 0x12345678
    return wire(h.REPLY+tuple(nonce)+(slot,page&127,(page>>7)&127,status,1,
              ff&127,(ff>>7)&127,zero&127,(zero>>7)&127)+tuple(u32(fnv)))


class TestHostReadOnly(unittest.TestCase):
    def test_request_exact_and_hard_bounded(self):
        self.assertEqual(h.make_request((4,7),2,319),[125,66,66,1,3,4,7,2,63,2])
        self.assertEqual(h.page_address(2,319),0xDBF00)
    def test_outside_approved_region_refused(self):
        for slot,page in ((-1,0),(3,0),(1,320),(2,-1),(1,16384),(0,1.0)):
            with self.assertRaises(ValueError):h.make_request((3,5),slot,page)
        with self.assertRaises(ValueError):h.make_request((129,0),0,0)
    def test_all_ff_actual_hash(self):
        self.assertEqual(h.FNV_ALL_FF,h.fnv_bytes(b'\xff'*256))
        self.assertNotEqual(h.FNV_ALL_FF,h.fnv_bytes(b'\0'*256))
    def test_success_and_7bit_count_256(self):
        reply=valid_response(2,319)
        result=h.parse_page(reply,(4,7),2,319)
        self.assertEqual(len(reply),22)
        self.assertEqual(result['ff'],256)
        self.assertEqual(result['non_ff'],0)
        self.assertEqual(result['fnv32'],h.FNV_ALL_FF)
    def test_one_occupied_byte_detected(self):
        r=h.parse_page(valid_response(0,4,255,0),(4,7),0,4)
        self.assertEqual(r['non_ff'],1)
    def test_bad_hash_allff_is_rejected(self):
        with self.assertRaises(h.old.ProtocolError):
            h.parse_page(valid_response(0,1,fnv=0x12345),(4,7),0,1)
    def test_bad_nonce_page_checksum_rejected(self):
        reply=valid_response(1,22)
        for nonce,slot,page in (((1,7),1,22),((4,7),2,22),((4,7),1,21)):
            with self.assertRaises(h.old.ProtocolError):h.parse_page(reply,nonce,slot,page)
        corrupted=reply.copy();corrupted[-1]^=1
        with self.assertRaises(h.old.ProtocolError):h.parse_page(corrupted,(4,7),1,22)
    def test_bad_count_malformed_rejected(self):
        for ff,zero in ((257,0),(128,129)):
            with self.assertRaises(h.old.ProtocolError):h.parse_page(valid_response(ff=ff,zero=zero),(4,7),0,0)
    def test_error_reply_is_not_accepted_as_data(self):
        x=h.parse_page(valid_response(0,0,ff=0,zero=0,status=2,fnv=0),(4,7),0,0)
        self.assertEqual(x['status'],2)
        with self.assertRaises(h.old.ProtocolError):h.parse_page(valid_response(0,0,ff=1,zero=0,status=2,fnv=0),(4,7),0,0)
    def test_sector_aggregation_accurate(self):
        rows=[]
        for page in range(16):
            v=h.parse_page(valid_response(0,page),(4,7),0,page)
            rows.append(v)
        s=h.summarize(rows)
        self.assertEqual(len(s),60)
        self.assertEqual(s[0][3],'ALL-FF')
        self.assertEqual(s[0][5],0)
        self.assertEqual(s[1][3],'INCOMPLETE')
        rows[3]['ff']=255
        self.assertEqual(h.summarize(rows)[0][5],1)
        self.assertEqual(h.summarize(rows)[0][3],'NON-FF')
    def test_incomplete_report_never_claims_vacancy(self):
        row=h.parse_page(valid_response(),(4,7),0,0)
        summary=h.report_text('2026-10-13','Felucca','Felucca',{},[row],'stopped')
        self.assertIn('UNKNOWN (incomplete)',summary)
        self.assertIn('Authorised persistent sample capacity: 0 bytes',summary)
        self.assertIn('INCOMPLETE',summary)
    def test_entire_region_report_does_not_authorise_writes(self):
        rows=[]
        for slot in range(3):
            for page in range(320):
                rows.append(h.parse_page(valid_response(slot,page),(4,7),slot,page))
        summary=h.report_text('2026-10-13','Felucca','Felucca',{},rows,None)
        self.assertIn('Pages completed: 960/960',summary)
        self.assertIn('All checked bytes FF: YES',summary)
        self.assertIn('Authorised persistent sample capacity: 0 bytes',summary)
        self.assertEqual(h.summarize(rows)[-1][3],'ALL-FF')
    def test_host_never_sends_write_commands(self):
        src=HOST.read_text()
        self.assertNotIn('0x00,0x59',src.replace(' ',''))
        for bad in ('ota_prog(', 'fl_erase4k(', 'flash_write(', 'fl_prog_ram(', 'ota_commit('):
            self.assertNotIn(bad,src)


class TestSourcePatch(unittest.TestCase):
    def fixture(self):
        return '\n'.join([
            '#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)',
            'static uint8_t flash_ok;',
            'static int ota_fread(uint32_t off, void *dst, uint32_t n);',
            'static __attribute__((noinline,used)) uint32_t bb694_caps_service(void);',
            p.OTA_ANCHOR,
            p.DISPATCH_OLD,
            '    ota_frame_done();',
            'static uint8_t bb430_seq_running;',
            'static uint32_t fm1_in_notes_placeholder;',
            'uint32_t a=fm1_in.notes;',
            'uint32_t b=bb40_preview.active;',
            p.AUDIO_IDLE_SIGNATURE,
            'static __attribute__((noinline,used)) uint32_t bb697_probe_service(void)',
            p.SOURCE_INSERT_ANCHOR,
            '"FM-1_992" "FM-1_992" "FM-1_992" "FM-1_992" "FM-1_992"',
        ])
    def test_promotion_and_dispatch(self):
        src=p.patch(self.fixture())
        self.assertEqual(src.count('FM-1_993'),5)
        self.assertEqual(src.count('"'+p.FEATURE+'"'),1)
        self.assertIn(p.DISPATCH_NEW,src)
        self.assertIn('ota_fread(off,buf,BB698_READ_BYTES)',src)
        p.validate(src)
    def test_wrong_old_contract_fails_closed(self):
        for replacement in ('#include "project.c"','if (xxx) return;', 'no-ota-gate'):
            s=self.fixture().replace(p.DISPATCH_OLD,replacement)
            with self.assertRaises(ValueError):p.patch(s)
    def test_duplicate_or_corrupt_ota_gate_fails(self):
        t='#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)'
        for s in (self.fixture().replace(t,''),self.fixture()+'\n'+t):
            with self.assertRaises(ValueError):p.patch(s)
    def test_no_write_storage_permissions(self):
        body=p.CORE
        for token in ('fl_erase','fl_write','fl_prog','ota_prog(','ota_erase(','ota_commit('):
            self.assertNotIn(token,body)
        self.assertEqual(p.SITES,(0xA0000,0xB4000,0xC8000))
        self.assertEqual(p.PAGES_PER_SLOT*p.PAGE_BYTES*3,245760)
    def test_mac_builder_inherits_original_beta697(self):
        src=BUILD.read_text()
        self.assertIn("PARENT=HERE/'build_beta697.py'",src)
        self.assertIn('b697.validate_linked(shadow_app,shadow_src)',src)
        self.assertIn('b697.b694.b693.custom_bank(shadow_990)',src)
        self.assertIn('FM1_BBoy_Hardware_Beta698.fwsc',src)
        self.assertIn('DO NOT FLASH',src)
    def test_python_syntax(self):
        import ast
        for path in (PATCH,HOST,BUILD):ast.parse(path.read_text())

class TestCProtocol(unittest.TestCase):
    def test_real_core_compiles_and_enforces_boundaries(self):
        compiler=shutil.which('cc') or shutil.which('clang')
        if compiler is None:self.skipTest('native C compiler unavailable')
        stub=r'''
#include <stdint.h>
#include <string.h>
#include <assert.h>
static uint8_t req[10],reply[24];
static uint32_t count,done,reads,irqs,send_count,last_offset;
static uint8_t flash_ok=1, bb430_seq_running=0;
static struct {uint8_t active;} bb40_preview;
static struct {uint32_t notes;} fm1_in;
static int bb40_audio_idle(void){return 1;}
static int ota_frame_get(const uint8_t **p,uint32_t *n){*p=req;*n=count;return 1;}
static void ota_frame_done(void){++done;}
static uint32_t irq_save(void){++irqs;return 1;}
static void irq_restore(uint32_t irq){assert(irq==1);--irqs;}
static int ota_fread(uint32_t off,void *buf,uint32_t n){
 assert(n==256);++reads;last_offset=off;
 assert(off>=0xA0000 && off+256<=0xDC000);
 memset(buf,0xff,n);return 0;
}
static int ota_wire_send(const uint8_t *b,uint32_t n){assert(n==24);++send_count;memcpy(reply,b,n);return 0;}
static void bb694_put_u32_7(uint8_t *p,uint32_t n){for(int i=0;i<5;i++){p[i]=n&127;n>>=7;}}
'''
        main=r'''
int main(void){
 for(int slot=0;slot<3;slot++)for(int page=0;page<=319;page+=319){
  uint32_t prev=reads;
  uint32_t off[3]={0xA0000,0xB4000,0xC8000};
  memset(req,0,sizeof req);
  req[0]=0x7D;req[1]=0x42;req[2]=0x42;req[3]=1;req[4]=3;
  req[5]=8;req[6]=9;req[7]=slot;req[8]=page&127;req[9]=page>>7;count=10;
  assert(bb698_scan_service()==1);assert(reads==prev+1);
  assert(last_offset==off[slot]+page*256);assert(reply[11]==0);
  assert(reply[13]==0 && reply[14]==2);
  assert(reply[15]==0 && reply[16]==0);
  assert(reply[23]==0xF7);
  int sum=0;for(int i=1;i<=22;i++){assert(reply[i]<128);sum+=reply[i];}
  assert((sum&127)==127);assert(irqs==0);
 }
 /* Invalid 320th page and invalid slot never execute a read. */
 req[7]=2;req[8]=64;req[9]=2;count=10;uint32_t before=reads;
 assert(bb698_scan_service()==0 && before==reads);
 req[8]=0;req[9]=0;req[7]=3;
 assert(bb698_scan_service()==0 && before==reads);
 req[7]=0;req[8]=0;req[9]=0;
 /* Both busy and JEDEC errors return a status; neither touches flash. */
 bb430_seq_running=1;
 assert(bb698_scan_service()==1 && reply[11]==2 && before==reads);
 bb430_seq_running=0;flash_ok=0;
 assert(bb698_scan_service()==1 && reply[11]==1 && before==reads);
 flash_ok=1;fm1_in.notes=1;
 assert(bb698_scan_service()==1 && reply[11]==2 && before==reads);
 assert(irqs==0);return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            s=d/'test.c';exe=d/'test';s.write_text(stub+p.CORE+main)
            cp=subprocess.run([compiler,'-std=c11','-O0','-Wall','-Wextra','-Werror',str(s),'-o',str(exe)],text=True,capture_output=True)
            self.assertEqual(cp.returncode,0,cp.stdout+cp.stderr)
            cp=subprocess.run([str(exe)],text=True,capture_output=True)
            self.assertEqual(cp.returncode,0,cp.stdout+cp.stderr)

if __name__=='__main__':unittest.main()
