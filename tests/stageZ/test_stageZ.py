import hashlib, json, random, sys, tempfile, unittest, zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'companion'))
import bboy_assetproto as p

class MockBBX1Target:
    """Test-only reference state machine; NOT device firmware or USB transport."""
    def __init__(self):
        self.active={'A':b'\xff'*p.SLOT_SIZE}
        self.pending=None
        self.verified=False
    def handle(self,pkt):
        op,nonce,slot,idx,payload=p.parse_packet(pkt)
        if op==p.OP_BEGIN:
            metadata=p.inspect_begin_header(payload)
            self.pending=dict(slot=slot,nonce=nonce,head=metadata,index=0,data=bytearray())
            self.verified=False
        elif op==p.OP_ABORT:
            self.pending=None;self.verified=False
        elif op==p.OP_DATA:
            q=self.pending
            if q is None or q['slot']!=slot or q['nonce']!=nonce or q['index']!=idx:
                raise ValueError('Out of order or unrelated DATA')
            if len(q['data'])+len(payload)>p.SLOT_SIZE:raise ValueError('Too many bytes')
            q['data'].extend(payload);q['index']+=1
            self.verified=False
        elif op==p.OP_VERIFY:
            q=self.pending
            if q is None or q['slot']!=slot or q['nonce']!=nonce:raise ValueError('No transaction')
            length,crc,digest,rate,codec=q['head']
            self.verified=(len(q['data'])==length and zlib.crc32(q['data'])&0xffffffff==crc
                           and hashlib.sha256(q['data']).digest()[:16]==digest)
            if not self.verified:raise ValueError('Full-bank readback validation failed')
        elif op==p.OP_ACTIVATE:
            if not self.verified or self.pending is None or self.pending['slot']!=slot:
                raise ValueError('No verified transfer to activate')
            self.active[slot]=bytes(self.pending['data'])
            self.pending=None;self.verified=False
        else:raise ValueError('Unsupported mock operation')

class AssetContract(unittest.TestCase):
    def test_wire_roundtrip(self):
        for slot in 'ABC':
            for n in (1,4,16,32):
                buf=bytes(random.Random(n).randrange(256) for _ in range(n))
                wire=p.make_packet(p.OP_DATA,1278,slot,70,buf)
                self.assertEqual((p.OP_DATA,1278,slot,70,buf),p.parse_packet(wire))
                self.assertTrue(all(x<128 for x in wire))
    def test_noise_rejected(self):
        raw=p.make_packet(p.OP_DATA,23,'B',4,b'hello world')
        for changed in (b'\x7d'+raw[1:-1]+b'\0',raw[:-1],raw[:4]+bytes((0x7f,))+raw[5:],raw[:-2]+b'\x01'+raw[-1:]):
            with self.assertRaises(ValueError):p.parse_packet(changed)
    def test_separate_from_project_protocol(self):
        self.assertEqual(p.PREFIX[-1],2)
        with self.assertRaises(ValueError):p.parse_packet(p.make_packet(p.OP_CAPS,0,'A').replace(b'\x42\x02',b'\x42\x01',1))
    def test_790_never_activated(self):
        for firmware in ('FM-1_790','FM-1_785','FM-1_791'):
            with self.assertRaises(RuntimeError):p.assert_firmware_support(firmware,advertised=True)
    def test_bad_arguments(self):
        for args in ((p.OP_DATA,0,'D',0,b'a'),(p.OP_DATA,0,'A',0,b'X'*33),(p.OP_BEGIN,0,'A',0,b'a'),(p.OP_DATA,20000,'A',0,b'x')):
            with self.assertRaises(ValueError):p.make_packet(*args)
    def test_full_76800_plan(self):
        blob=bytes(range(256))*300
        result=p.plan_slot('B',blob,nonce=155)
        self.assertEqual(result['chunks'],2400)
        _,_,slot,idx,head=p.parse_packet(result['begin_packet'])
        self.assertEqual(slot,'B')
        self.assertEqual(p.inspect_begin_header(head)[:2],(76800,zlib.crc32(blob)&0xffffffff))
        rebuilt=b''.join(p.parse_packet(pkt)[4] for pkt in result['packets'])
        self.assertEqual(rebuilt,blob)
        self.assertFalse(result['live_transmission_enabled'])
    def test_manifest_partial_and_complete(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);blob=b'\xff'*p.SLOT_SIZE
            for n in ('A','B'):
                (d/f'{n}.ulaw').write_bytes(blob)
                (d/f'{n}.json').write_text(json.dumps({'slot':n,'sha256':hashlib.sha256(blob).hexdigest()}))
            meta=p.staged_manifest(d)
            self.assertEqual(meta['staged_slots'],['A','B'])
            self.assertIsNone(meta['complete_bank_sha256'])
            self.assertFalse(meta['transfer_enabled'])
            output=p.export_manifest(d)
            self.assertIn('STAGING ONLY',output.read_text())
            (d/'B.ulaw').write_bytes(b'bad')
            with self.assertRaises(ValueError):p.staged_manifest(d)
            (d/'B.ulaw').write_bytes(blob)
            (d/'C.ulaw').write_bytes(blob)
            (d/'C.json').write_text(json.dumps({'slot':'C','sha256':hashlib.sha256(blob).hexdigest()}))
            all_=p.staged_manifest(d)
            self.assertEqual(all_['complete_bank_sha256'],hashlib.sha256(blob*3).hexdigest())
    def test_emulated_atomic_activation_and_power_interruption(self):
        before=b'\xff'*p.SLOT_SIZE
        payload=(bytes(range(256))*300)
        plan=p.plan_slot('A',payload,nonce=973)
        for interrupted_after in (0,1,500,2399):
            target=MockBBX1Target()
            target.handle(plan['begin_packet'])
            for packet in plan['packets'][:interrupted_after]:target.handle(packet)
            self.assertEqual(target.active['A'],before)
            with self.assertRaises(ValueError):target.handle(plan['activate_packet'])
            target.handle(plan['abort_packet'])
            self.assertEqual(target.active['A'],before)
        target=MockBBX1Target()
        target.handle(plan['begin_packet'])
        for packet in plan['packets']:target.handle(packet)
        target.handle(plan['verify_packet'])
        self.assertEqual(target.active['A'],before)
        target.handle(plan['activate_packet'])
        self.assertEqual(target.active['A'],payload)
    def test_emulated_crc_and_reordering_stop(self):
        target=MockBBX1Target()
        plan=p.plan_slot('A',bytes(range(256))*300,nonce=72)
        target.handle(plan['begin_packet'])
        with self.assertRaises(ValueError):target.handle(plan['packets'][1])
        target.handle(plan['packets'][0])
        tampered=bytearray(plan['packets'][1])
        tampered[12]=(tampered[12]+1)&15
        tampered[-1]=p.crc7(bytes(tampered[:-1]))
        target.handle(bytes(tampered))
        for packet in plan['packets'][2:]:target.handle(packet)
        with self.assertRaises(ValueError):target.handle(plan['verify_packet'])
        with self.assertRaises(ValueError):target.handle(plan['activate_packet'])

    def test_ui_import_without_display(self):
        import bboy_crate
        self.assertTrue(callable(bboy_crate.CrateHome))

if __name__=='__main__':unittest.main(verbosity=2)
