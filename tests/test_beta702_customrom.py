"""Beta702 offline ROM-only candidate builder tests (no device interaction)."""
from __future__ import annotations
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

SOURCE=Path(__file__).resolve().parents[1]/'hardware/ac791n/tools/beta702_customrom.py'
spec=importlib.util.spec_from_file_location('beta702_customrom',SOURCE)
b702=importlib.util.module_from_spec(spec);spec.loader.exec_module(b702)
ROOT=Path(__file__).resolve().parents[1]
PINNED=ROOT/'hardware/ac791n/build/FM1_BBoy_Hardware_Beta699.fwsc'

def get_baseline():
    if PINNED.is_file():return PINNED.read_bytes()
    return Path('/mnt/data/FM1_BBoy_Hardware_Beta699.fwsc').read_bytes()

def stage(root,source=None):
    data={c: bytes([0x0F+(i*0x47)])*b702.SAMPLE_SIZE for i,c in enumerate('ABC')} if source is None else source
    merged=b''.join(data[k] for k in 'ABC')
    (root/'ABC_3track_14400_ulaw.bank').write_bytes(merged)
    manifest={'format':'BBOY_PREP_BANK_V1','track_order':'ABC','rate_hz':14400,'bytes':len(merged),
              'sha256':b702.sha(merged),'flashable':False,'slots':{}}
    for c in 'ABC':
        md={'format':'BBOY_SAMPLE_V1','slot':c,'frame_count':76800,'sample_rate':14400,
            'bytes':76800,'sha256':b702.sha(data[c])}
        (root/(c+'.ulaw')).write_bytes(data[c]);(root/(c+'.json')).write_text(json.dumps(md))
        manifest['slots'][c]=md
    (root/'bank_manifest.json').write_text(json.dumps(manifest))
    return data

class SampleContract(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.payload=stage(self.root)
    def test_correct_companion_bank(self):
        a,m=b702.read_prepared_bank(self.root)
        self.assertEqual(a,self.payload)
    def test_rejects_missing_slot(self):
        (self.root/'B.ulaw').unlink()
        with self.assertRaisesRegex(b702.SafetyStop,'missing'):b702.read_prepared_bank(self.root)
    def test_rejects_mutated_audio(self):
        (self.root/'C.ulaw').write_bytes(bytes([0x23])*76800)
        with self.assertRaisesRegex(b702.SafetyStop,'raw slot'):b702.read_prepared_bank(self.root)
    def test_rejects_mutated_combined_bank(self):
        p=self.root/'ABC_3track_14400_ulaw.bank';d=bytearray(p.read_bytes());d[99]^=0x01;p.write_bytes(d)
        with self.assertRaisesRegex(b702.SafetyStop,'checksum mismatch'):b702.read_prepared_bank(self.root)
    def test_rejects_flexible_pool(self):
        (self.root/'ABC_3track_14400_ulaw.bank').unlink()
        (self.root/'BBoy_Shared_14400_uLaw.bbpool').write_bytes(b'BBP1')
        with self.assertRaisesRegex(b702.SafetyStop,'fixed A/B/C'):b702.read_prepared_bank(self.root)
    def test_rejects_wrong_rate(self):
        p=self.root/'bank_manifest.json';j=json.loads(p.read_text());j['rate_hz']=44100;p.write_text(json.dumps(j))
        with self.assertRaisesRegex(b702.SafetyStop,'rate'):b702.read_prepared_bank(self.root)
    def test_rejects_bad_manifest_safety(self):
        p=self.root/'bank_manifest.json';j=json.loads(p.read_text());j['flashable']=True;p.write_text(json.dumps(j))
        with self.assertRaisesRegex(b702.SafetyStop,'manifest safety'):b702.read_prepared_bank(self.root)
    def test_rejects_wrong_sample_type(self):
        p=self.root/'B.json';j=json.loads(p.read_text());j['format']='BBOY_FLEXIBLE_SAMPLE_V0_EXPERIMENTAL';p.write_text(json.dumps(j))
        with self.assertRaisesRegex(b702.SafetyStop,'wrong Companion'):b702.read_prepared_bank(self.root)

class FirmwareMutation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=get_baseline()
        cls.payload={c:bytes([0x17+ord(c)%45])*76800 for c in 'ABC'}
        cls.candidate,cls.manifest=b702.modify_fwsc(cls.original,cls.payload)
        cls.old_entries,cls.old_reg,cls.old_jlfs,cls.old_app=b702.parse(b702.unwrap(cls.original))
        cls.entries,cls.reg,cls.jlfs,cls.app=b702.parse(b702.unwrap(cls.candidate))
    def test_pinned_baseline(self):
        self.assertEqual(b702.sha(self.original),b702.BASELINE_SHA)
    def test_size_markers(self):
        self.assertEqual(len(self.candidate),699956)
        self.assertEqual(b702.marker('FM-1_994'),bytes(self.candidate[i*0x30+0x2f] for i in range(20)))
        self.assertEqual(self.app.count(b'FM-1_994'),2)
    def test_real_sample_bytes_exact(self):
        for c in 'ABC':
            s=b702.OFFSETS[c];self.assertEqual(self.app[s:s+76800],self.payload[c])
    def test_unchanged_non_sample_executable(self):
        allowed=bytearray(len(self.app))
        for c in 'ABC':
            s=b702.OFFSETS[c];allowed[s:s+76800]=b'\x01'*76800
        self.assertTrue(all(a==b or okay for a,b,okay in zip(self.old_app,self.app,allowed)))
    def test_outer_protected_files_unchanged(self):
        for name in self.entries:
            if name!='flash.bin':self.assertEqual(self.entries[name]['data'],self.old_entries[name]['data'],name)
    def test_original_boot_unchanged(self):
        self.assertEqual(self.entries['flash.bin']['data'][:0x4000],self.old_entries['flash.bin']['data'][:0x4000])
    def test_vm_and_ota_geometry_and_markers_unchanged(self):
        for i in range(2,7):self.assertEqual(self.jlfs[i][5],self.old_jlfs[i][5])
        self.assertIn(b'BBOY PHYSICAL READ CONTROL 994',self.app)
        self.assertIn(b'BBOY VM PAGE AUDIT READONLY 993',self.app)
        self.assertEqual(self.app.count(b'FM-1_994'),2)
    def test_bad_baseline_refused(self):
        damage=bytearray(self.original);damage[-70]^=0x80
        with self.assertRaisesRegex(b702.SafetyStop,'exact independently audited'):b702.modify_fwsc(bytes(damage),self.payload)
    def test_wrong_slot_length_refused(self):
        wrong=dict(self.payload);wrong['A']=b'a'*76799
        with self.assertRaisesRegex(b702.SafetyStop,'wrong sample bytes'):b702.modify_fwsc(self.original,wrong)
    def test_no_extra_slots(self):
        with self.assertRaisesRegex(b702.SafetyStop,'exactly A/B/C'):b702.modify_fwsc(self.original,{**self.payload,'D':b'0'*76800})
    def test_candidate_output_and_reports(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);stage(root)
            out=root/'build'
            b702.main(['--samples',str(root),'--baseline',str(PINNED if PINNED.is_file() else '/mnt/data/FM1_BBoy_Hardware_Beta699.fwsc'),'--outdir',str(out)])
            got=(out/b702.OUTPUT_NAME).read_bytes()
            self.assertNotEqual(got,self.original)
            self.assertEqual(b702.sha(got),b702.sha(b702.modify_fwsc(self.original,b702.read_prepared_bank(root)[0])[0]))
            self.assertIn('DO NOT FLASH', (out/b702.REPORT_NAME).read_text())
            self.assertIn('NOT AN INDEPENDENT', (out/b702.PREFLIGHT_NAME).read_text())

if __name__=='__main__':unittest.main()
