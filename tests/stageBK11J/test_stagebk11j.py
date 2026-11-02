"""BK11J offline wire, native simulator and irreversible production lock tests."""
import hashlib,importlib.util,struct,subprocess,tempfile,unittest,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
P=ROOT/'hardware/ac791n/project'
S=ROOT/'tests/stageBK11J'
spec=importlib.util.spec_from_file_location('bboy_dx7_wire',ROOT/'companion/bboy_dx7_wire.py')
w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)

POSITIONS=list(range(16))+list(range(32,48))+list(range(64,72))+[98,100,105,106,109,110,113,114,115,117]
def make_bank():
    ids=bytearray(b'\xff'*128)
    for slot,pos in enumerate(POSITIONS):ids[pos]=slot
    voice=b''.join(bytes([i%100])*118 + b'HELLO DX7!' for i in range(50))
    assert len(voice)==6400
    h=bytearray(64);h[:4]=b'BK11'
    struct.pack_into('<6I',h,4,1,50,128,6400,w.crc(ids),w.crc(voice))
    h[28:60]=hashlib.sha256(ids+voice).digest()
    struct.pack_into('<I',h,60,w.crc(h[:60]))
    return bytes(h)+bytes(ids)+voice+b'\xff'*1600

class BK11JTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.bank=make_bank()
    def test_valid_bank_and_pinned_map(self):
        result=w.inspect_bank(self.bank)
        self.assertEqual(result['voice_slots'],50)
        self.assertEqual(result['upload_chunks'],256)
    def test_voice_crc_mismatch_rejected(self):
        broken=bytearray(self.bank);broken[600]^=1
        with self.assertRaises(w.BankError):w.inspect_bank(bytes(broken))
    def test_padding_mismatch_rejected(self):
        broken=bytearray(self.bank);broken[-1]=0
        with self.assertRaises(w.BankError):w.inspect_bank(bytes(broken))
    def test_unknown_mapping_even_after_crc_repair(self):
        broken=bytearray(self.bank);broken[64],broken[65]=broken[65],broken[64]
        struct.pack_into('<I',broken,20,w.crc(broken[64:192]))
        broken[28:60]=hashlib.sha256(broken[64:6592]).digest()
        struct.pack_into('<I',broken,60,w.crc(broken[:60]))
        with self.assertRaisesRegex(w.BankError,'map changed'):w.inspect_bank(bytes(broken))
    def test_opcode_restrictions(self):
        with self.assertRaises(w.BankError):w.packet(w.BEGIN,1,payload=b'')
        with self.assertRaises(w.BankError):w.packet(w.DATA,1,index=256,payload=bytes(32))
        with self.assertRaises(w.BankError):w.packet(w.CAPS,1,index=10)
        with self.assertRaises(w.BankError):w.packet(w.CAPS,0)
    def test_packet_checksum_and_nibbles(self):
        frame=w.packet(w.DATA,27,index=128,payload=bytes(range(32)))
        self.assertEqual(len(frame),76)
        self.assertEqual(sum(frame)%128,127)
        self.assertEqual(frame[:4],w.PFX)
        self.assertEqual(frame[8]|frame[9]<<7,128)
    def test_reply_length_integrity_and_stale_nonce(self):
        def reply(op,nonce,index,status,payload=b''):
            b=bytearray(b'\xf0'+w.PFX+b'\x60'+bytes((op,nonce&127,nonce>>7,0,index&127,index>>7,status)))
            for x in payload:b.extend((x>>4,x&15))
            b.append((127-sum(b[1:])%128)&127);b.append(0xf7)
            return bytes(b)
        r=reply(w.READ,9,14,w.ACCEPT,bytes(range(32)))
        self.assertEqual(w.parse_reply(r,op=w.READ,nonce=9,index=14,with_data=True),(w.ACCEPT,bytes(range(32))))
        with self.assertRaises(w.BankError):w.parse_reply(r,op=w.READ,nonce=10,index=14,with_data=True)
        broken=bytearray(r);broken[30]^=1
        with self.assertRaises(w.BankError):w.parse_reply(bytes(broken),op=w.READ,nonce=9,index=14,with_data=True)
    def test_full_transfer_plan_count(self):
        frames=list(w.planned_frames(self.bank,771))
        self.assertEqual(len(frames),517)  # CAPS BEGIN + 256 DATA + VERIFY + READ_BEGIN + 256 READ + READ_END
        self.assertEqual(frames[1][4],w.BEGIN)
        self.assertEqual(frames[258][4],w.VERIFY)
    def test_native_full_roundtrip_and_retries(self):
        s=importlib.util.spec_from_file_location('j',ROOT/'scripts/stagebk11j_usb_bridge.py')
        mod=importlib.util.module_from_spec(s);s.loader.exec_module(mod)
        r=mod.run_sim(w,self.bank)
        self.assertTrue(r['byte_exact_readback'])
    def test_production_writer_remains_locked_with_forged_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'prod'
            cmd=['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-Wno-unused-function','-I',str(P),
                 str(S/'bk11j_production_lock.c'),str(P/'bk11j_wire.c'),
                 str(P/'bk11i_bank_write.c'),str(P/'bk11b_bank.c'),'-o',str(exe)]
            x=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(x.returncode,0,x.stderr)
            p=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
    def test_no_hardware_interface_in_companion_preview(self):
        t=(ROOT/'companion/bboy_dx7_wire.py').read_text()
        self.assertNotIn('import mido',t)
        self.assertNotIn('open_output(',t)
        self.assertNotIn('open_input(',t)
        service=(P/'bk11j_firmware_service.c').read_text()
        self.assertIn('bk11j_receive(&bk11j_runtime,0,&permission,frame',service)
    def test_actual_custom_5_syx_if_available(self):
        file=ROOT/'hardware/ac791n/build/stagebk11e_dx7_sysex_import/BK11E_DX7_5bb26f2e8ef1_OFFLINE_DO_NOT_FLASH.bin'
        if not file.is_file():self.skipTest('Mac real imported custom bank not present')
        b=w.read_bank(file)
        self.assertEqual(w.sha(b),'5bb26f2e8ef14880e20a0728cad175c8e0843e12ca2aabb8279ede889f6c8ce2')
        s=importlib.util.spec_from_file_location('j',ROOT/'scripts/stagebk11j_usb_bridge.py')
        mod=importlib.util.module_from_spec(s);s.loader.exec_module(mod)
        self.assertTrue(mod.run_sim(w,b)['byte_exact_readback'])

if __name__=='__main__':unittest.main()
