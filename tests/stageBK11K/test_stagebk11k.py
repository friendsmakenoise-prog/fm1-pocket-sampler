"""BK11K C backend and source safety contract (no FM-1 access)."""
import importlib.util,hashlib,struct,subprocess,tempfile,unittest,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
P=ROOT/'hardware/ac791n/project';TEST=ROOT/'tests/stageBK11K'
sp=importlib.util.spec_from_file_location('dx7',ROOT/'companion/bboy_dx7_wire.py')
w=importlib.util.module_from_spec(sp);sp.loader.exec_module(w)
POSITIONS=list(range(16))+list(range(32,48))+list(range(64,72))+[98,100,105,106,109,110,113,114,115,117]
def bank():
 ids=bytearray(b'\xff'*128)
 for slot,pos in enumerate(POSITIONS):ids[pos]=slot
 voice=b''.join(bytes([i%100])*118+b'HELLO DX7!' for i in range(50))
 h=bytearray(64);h[:4]=b'BK11'
 struct.pack_into('<6I',h,4,1,50,128,6400,w.crc(ids),w.crc(voice))
 h[28:60]=hashlib.sha256(ids+voice).digest()
 struct.pack_into('<I',h,60,w.crc(h[:60]))
 return bytes(h)+bytes(ids)+voice+b'\xff'*1600
class BK11K(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.image=bank()
  cls.temp=tempfile.TemporaryDirectory();cls.exe=Path(cls.temp.name)/'sim'
  cmd=['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-Wno-unused-function','-DBK11K_PHYSICAL_BACKEND=1',
       '-I',str(P),str(TEST/'physical_sim.c'),str(P/'bk11k_wire.c'),str(P/'bk11k_bank_write.c'),str(P/'bk11b_bank.c'),'-o',str(cls.exe)]
  x=subprocess.run(cmd,capture_output=True,text=True);assert x.returncode==0,x.stderr
 @classmethod
 def tearDownClass(cls):cls.temp.cleanup()
 def run_frames(self,frames):
  p=subprocess.Popen([str(self.exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
  try:
   for op,index,req in frames:
    p.stdin.write(req.hex()+'\n');p.stdin.flush()
    raw=bytes.fromhex(p.stdout.readline().strip())
    status,data=w.parse_reply(raw,op=op,nonce=271,index=index,with_data=op==w.READ)
    yield status,data
   p.stdin.write('QUIT\n');p.stdin.flush();p.stdin.close()
   self.assertEqual(p.wait(timeout=5),0)
  finally:
   if p.poll() is None:p.kill();p.wait()
   if p.stdout and not p.stdout.closed:p.stdout.close()
 def test_full_real_address_mock_transfer(self):
  b=self.image
  frames=[(w.CAPS,0,w.packet(w.CAPS,271)),(w.BEGIN,0,w.packet(w.BEGIN,271,payload=struct.pack('<I',w.crc(b))))]
  frames.extend((w.DATA,i,w.packet(w.DATA,271,index=i,payload=b[i*32:(i+1)*32])) for i in range(256))
  frames.extend([(w.VERIFY,0,w.packet(w.VERIFY,271)),(w.READ_BEGIN,0,w.packet(w.READ_BEGIN,271))])
  frames.extend((w.READ,i,w.packet(w.READ,271,index=i)) for i in range(256))
  frames.insert(261,(w.READ,0,w.packet(w.READ,271,index=0)))  # lost ACK retry
  frames.append((w.READ_END,0,w.packet(w.READ_END,271)))
  result=list(self.run_frames(frames))
  self.assertEqual(result[0][0],w.OK)
  self.assertEqual(result[1][0],w.ACCEPT)
  self.assertEqual(result[258][0],w.VERIFIED)
  self.assertEqual(result[259][0],w.ACCEPT)
  self.assertEqual(result[-1][0],w.VERIFIED)
  self.assertEqual(result[260][1],result[261][1])
  self.assertEqual(b''.join(d for _,d in result[260:261]+result[262:-1]),b)
 def test_non_enabled_build_hard_locked(self):
  with tempfile.TemporaryDirectory() as temp:
   src=Path(temp)/'main.c';src.write_text('''#include "bk11k_wire.h"
#include <stdint.h>
static int calls=0;
static int rd(void*c,uint32_t a,uint8_t*d,uint32_t n){(void)c;(void)a;(void)d;(void)n;calls++;return -1;}
static int er(void*c,uint32_t a){(void)c;(void)a;calls++;return -1;}
static int wr(void*c,uint32_t a,const uint8_t*d,uint32_t n){(void)c;(void)a;(void)d;(void)n;calls++;return -1;}
static int inv(void*c){(void)c;calls++;return -1;}
int main(void){uint8_t image[8192]={0},p[20]={0x7d,0x42,0x42,0x04,0x30,1,0,0,0,0,0};unsigned i,s=0;
bk11j_receiver r={0};bk11j_reply a;bk11j_permission perm={1,1,1,1};
bk11i_flash f={0,0xD9000u,image,rd,er,wr,inv,1};for(i=0;i<11;i++)s+=p[i];p[11]=(127u-(s&127u))&127u;
if(bk11j_receive(&r,&f,&perm,p,12,&a)!=1||a.status!=BK11J_LOCKED)return 1;
return calls!=0;}
''')
   exe=Path(temp)/'prod';cmd=['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-Wno-unused-function','-I',str(P),str(src),str(P/'bk11k_wire.c'),str(P/'bk11k_bank_write.c'),str(P/'bk11b_bank.c'),'-o',str(exe)]
   x=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(x.returncode,0,x.stderr)
   self.assertEqual(subprocess.run([str(exe)]).returncode,0)
 def test_only_proposed_two_sector_backend(self):
  t=(P/'bk11k_nor_hal.c').read_text()
  self.assertIn('#define BK11K_BASE 0x000D9000u',t)
  self.assertIn('#define BK11K_END  0x000DB000u',t)
  self.assertIn('bk11k_in(addr,n)',t)
  self.assertIn('addr==BK11K_BASE+4096u',t)
  self.assertIn('bk11k_region_state',t)
 def test_physical_confirmation_not_mac_flags(self):
  t=(P/'bk11k_firmware_service.c').read_text()
  self.assertIn('(1u<<BB430_BTN_HOME)|(1u<<BB430_BTN_SEL)',t)
  self.assertIn('bb430_page==BB430_PAGE_HOME',t)
  self.assertIn('bk11j_runtime.backup_proven',t)
  self.assertIn('state>=0',t)
 def test_legacy_protocol_unchanged(self):
  t=(ROOT/'scripts/stagebk11k_physical_link.py').read_text()
  self.assertIn('stagebk11j_firmware_link',t)
  self.assertIn('stagebi_usb_service() && !bbx_receipt_service()',t)
 def test_reboot_to_mount_stock_fallback(self):
  t=(P/'bk11k_nor_hal.c').read_text()
  self.assertIn('bk11h_clear()',t)
  self.assertIn('bb54_cached_index=255u',t)
  self.assertIn('bk11k_boot_mount',t)
  self.assertIn('bk11h_mount_image',t)
 def test_begin_retry_idempotent(self):
  t=(P/'bk11k_wire.c').read_text()
  self.assertIn('r->next_chunk==0u',t)
  self.assertIn('r->backup_proven=(a->status==BK11J_VERIFIED)?1u:0u',t)
 def test_no_file_flashing(self):
  for p in (ROOT/'scripts/stagebk11k_physical_link.py',P/'bk11k_firmware_service.c'):
   t=p.read_text();self.assertNotIn('subprocess.run(["M-UPGRADE"',t)
 def test_source_only_integration_does_not_require_root_installer(self):
  # The install.command belongs to the downloaded package, NOT the repo.
  t=(ROOT/'scripts/stagebk11k_physical_link.py').read_text()
  self.assertIn('stagebk11j_firmware_link',t)
  self.assertIn('bk11k_firmware_service.c',t)
  self.assertIn('dest.write_text(src)',t)
  self.assertIn('NO FWSC',t)
 def test_ram_flash_primitives_do_not_jump_to_xip_bounds_helper(self):
  t=(P/'bk11k_nor_hal.c').read_text()
  er=t.split('static RAMFN int bk11k_erase_ram(',1)[1].split('static RAMFN int bk11k_program_ram(',1)[0]
  pg=t.split('static RAMFN int bk11k_program_ram(',1)[1].split('static int bk11k_erase(',1)[0]
  self.assertNotIn('bk11k_in(',er)
  self.assertNotIn('bk11k_in(',pg)
  self.assertIn('FL_IN(addr,4096u,BK11K_BASE,BK11K_END)',er)
  self.assertIn('FL_IN(addr,n,BK11K_BASE,BK11K_END)',pg)
if __name__=='__main__':unittest.main()
