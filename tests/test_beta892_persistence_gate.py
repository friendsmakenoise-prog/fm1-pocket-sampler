"""Host-only journal tests. No FM-1, MIDI, flash libraries or driver calls."""
import importlib.util, pathlib, unittest, os, struct
R=pathlib.Path(__file__).resolve().parents[1]
p=R/'hardware/ac791n/tools/beta892_persistence_model.py'
spec=importlib.util.spec_from_file_location('beta892_persistence_model',p)
m=importlib.util.module_from_spec(spec)
import sys
sys.modules[spec.name]=m;spec.loader.exec_module(m)
B=bytes.fromhex(m.BANK_HEX)

class JournalTests(unittest.TestCase):
    def test_capacity_geometry(self):
        self.assertEqual((m.FIRST_CAP,m.SECOND_CAP,m.CAP),(3776,3840,7616))
        self.assertEqual(m.GAP,16384)
    def test_legacy_and_fx_records(self):
        for mix in (36,78):
            rec=m.make_bbp1(1,mix,4500)
            self.assertEqual(m.validate_bbp1(rec,B)['mixer_bytes'],mix)
    def test_full_record(self):
        rec=m.make_bbp1(1,78,m.CAP)
        nor=m.SyntheticNor()
        for op in m.make_save_ops(0,rec,B):nor.apply(op)
        self.assertEqual(m.latest(nor,B),(0,(1,rec)))
        m.assert_guards(nor)
    def test_bbp1_corrupt(self):
        rec=bytearray(m.make_bbp1(1));rec[100]^=1
        with self.assertRaises(m.Stop):m.validate_bbp1(rec,B)
        with self.assertRaises(m.Stop):m.make_save_ops(1,rec,B)
    def test_bank_mismatch_rejected(self):
        rec=m.make_bbp1(9)
        with self.assertRaises(m.Stop):m.make_save_ops(0,rec,b'0'*32)
    def test_record_oversize_rejected(self):
        with self.assertRaises(m.Stop):m.make_bbp1(10,78,m.CAP+1)
    def test_interrupted_before_commit_preserves_previous(self):
        old=m.make_bbp1(7,36,3200);new=m.make_bbp1(8,78,m.CAP)
        good=m.SyntheticNor()
        for op in m.make_save_ops(0,old,B):good.apply(op)
        self.assertEqual(m.latest(good,B),(0,(7,old)))
        ops=m.make_save_ops(1,new,B)
        self.assertEqual(ops[-1].data,m.COMMIT)
        for cut in range(len(ops)):
            nor=good.copy()
            for op in ops[:cut]:nor.apply(op)
            self.assertEqual(m.latest(nor,B),(0,(7,old)),('cut',cut))
            m.assert_guards(nor)
        # Interrupted page programs at representative byte locations.
        for index,op in enumerate(ops[:-1]):
            if op.kind!='program':continue
            for partial in (0,1,len(op.data)//2,len(op.data)-1):
                nor=good.copy()
                for before in ops[:index]:nor.apply(before)
                nor.apply(op,partial)
                self.assertEqual(m.latest(nor,B),(0,(7,old)))
        for partial in range(4):
            nor=good.copy()
            for op in ops[:-1]:nor.apply(op)
            nor.apply(ops[-1],partial)
            self.assertEqual(m.latest(nor,B),(0,(7,old)))
        nor=good.copy()
        for op in ops:nor.apply(op)
        self.assertEqual(m.latest(nor,B),(1,(8,new)))
        # Corrupt the newer project's data; older save survives.
        nor.mem[m.SLOT+m.HEADER+2]^=1
        self.assertEqual(m.latest(nor,B),(0,(7,old)))
    def test_guard_write_refused(self):
        nor=m.SyntheticNor()
        for slot in (0,1):
            for off in m.guarded_offsets(slot):
                with self.assertRaises(m.Stop):nor.apply(m.Operation('program',off,b'X'))
        m.assert_guards(nor)
    def test_nor_program_rules(self):
        nor=m.SyntheticNor()
        nor.apply(m.Operation('program',100,b'\x00'))
        with self.assertRaises(m.Stop):nor.apply(m.Operation('program',100,b'\xFF'))
        with self.assertRaises(m.Stop):nor.apply(m.Operation('program',255,b'\x00\x00'))
        with self.assertRaises(m.Stop):nor.apply(m.Operation('erase',5000))
    def test_readback_abort_prevents_commit(self):
        nor=m.SyntheticNor()
        ops=m.make_save_ops(0,m.make_bbp1(1),B)
        first_verify=next(i for i,op in enumerate(ops) if op.kind=='verify')
        for op in ops[:first_verify]:nor.apply(op)
        target=ops[first_verify]
        nor.mem[target.offset]^=1
        with self.assertRaises(m.Stop):nor.apply(target)
        self.assertIsNone(m.latest(nor,B))
    def test_wraparound_generation(self):
        a=m.make_bbp1(0xffffffff);b=m.make_bbp1(0)
        nor=m.SyntheticNor()
        for o in m.make_save_ops(0,a,B)+m.make_save_ops(1,b,B):nor.apply(o)
        self.assertEqual(m.latest(nor,B)[0],1)
    def test_fx_out_of_range_rejected(self):
        record=bytearray(m.make_bbp1(12,78,4500))
        at=56
        while at<len(record):
            tag,size=struct.unpack_from('<HH',record,at);at+=4
            if tag==5:
                record[at+36+31]=99  # forbidden feedback >78%
                break
            at+=size
        struct.pack_into('<I',record,16,0)
        struct.pack_into('<I',record,16,m.crc(record))
        with self.assertRaises(m.Stop):m.validate_bbp1(bytes(record),B)
    def test_arp_corruption_rejected(self):
        record=bytearray(m.make_bbp1(12,78,4500))
        at=56
        while at<len(record):
            tag,size=struct.unpack_from('<HH',record,at);at+=4
            if tag==8:
                record[at]=2
                break
            at+=size
        struct.pack_into('<I',record,16,0)
        struct.pack_into('<I',record,16,m.crc(record))
        with self.assertRaises(m.Stop):m.validate_bbp1(bytes(record),B)
    def test_no_hardware_io_in_model(self):
        code=p.read_text()
        for forbidden in ('import mido','import serial','import rtmidi','ota_fwrite','ota_erase','flash_write','flash_erase','subprocess'):
            self.assertNotIn(forbidden,code)

if __name__=='__main__':unittest.main()
