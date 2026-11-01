#!/usr/bin/env python3
"""BK11G final gate: real on-Mac pins, and independent synthetic UFW/JLFS package checks."""
import hashlib
import importlib.util
import pathlib
import sys
import unittest

HERE=pathlib.Path(__file__).resolve()
ROOT=next((p for p in HERE.parents if (p/'scripts/stagebk11g_fm809_candidate.py').is_file()), None)
if ROOT is None: raise RuntimeError('BK11G must be installed under repo tests/stageBK11G')
sys.path.insert(0,str(ROOT/'scripts'))
import stagebk11g_fm809_candidate as g
import stageaz_fwsc as f
import stagebe_package as legacy

class BK11GTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent_file=ROOT/g.BASE_REL/g.PARENT_NAME
        if not cls.parent_file.is_file():raise AssertionError('Pinned FM808 original firmware is required')
        cls.parent=cls.parent_file.read_bytes()
        cls.logical,cls.parts=f.parse(cls.parent,'FM-1_808')
        cls.plain=f.decrypt_flash(cls.parts[0]['raw'])
    def test_exact_fm808_parent(self):
        self.assertEqual(g.sha(self.parent),g.PIN_PARENT)
        old=self.plain[legacy.APP:legacy.APP+legacy.APP_LEN]
        for mark in g.CRITICAL_MARKERS[:-1]:self.assertEqual(old.count(mark),1)
        self.assertEqual(old.count(g.MARK),0)
    def test_real_bk11f_compiled_app_and_custom_bank_pinned(self):
        if not (ROOT/g.LINK_REL/'BK11F_Custom_ROM_Link_Report.json').is_file():
            self.skipTest('real JieLi BK11F link artifact available only on user Mac')
        app,r=g.source_gate(ROOT)
        self.assertEqual(g.sha(app),g.PIN_LINKED_APP)
        self.assertEqual(r['ram_remaining'],4336)
        self.assertEqual(r['imported_voice_count'],32)
    def synthetic_app(self):
        # Only test packaging; actual production candidate is SHA-pinned to a
        # REAL BK11F cross-linked ELF and exact imported DX7 bank in source_gate.
        app=self.plain[legacy.APP:legacy.APP+legacy.APP_LEN][:339784]
        self.assertEqual(app.count(b'FM-1_808'),2)
        app=app.replace(b'FM-1_808',b'FM-1_994')+g.MARK+b'\0'
        app+=b'\xFF'*(349560-len(app))
        return app
    def test_synthetic_repackage_exact_protected_regions(self):
        fw,report=g.make(ROOT,self.parent,self.synthetic_app())
        self.assertEqual(report['identity'],'FM-1_809')
        self.assertEqual(len(fw),len(self.parent))
        _,rows=f.parse(fw,'FM-1_809')
        new=f.decrypt_flash(rows[0]['raw'])
        self.assertEqual(new[:0x4000],self.plain[:0x4000])
        self.assertEqual(new[legacy.CFG:],self.plain[legacy.CFG:])
        self.assertEqual([r['raw'] for r in rows[1:]],[r['raw'] for r in self.parts[1:]])
        self.assertEqual(new[legacy.APP:legacy.APP+legacy.APP_LEN].count(b'FM-1_809'),2)
        self.assertEqual(new[legacy.APP:legacy.APP+legacy.APP_LEN].count(g.MARK),1)
    def test_incorrect_linked_identity_refused(self):
        invalid=self.synthetic_app().replace(b'FM-1_994',b'FM-1_808')
        with self.assertRaisesRegex(g.Stop,'identity'):
            g.make(ROOT,self.parent,invalid)
    def test_missing_sample_router_marker_refused(self):
        invalid=self.synthetic_app().replace(b'STAGEBK9-FM808-FACTORY-FREE-ABC-NOR',b'_______-FM808-FACTORY-FREE-ABC-NOR')
        with self.assertRaisesRegex(g.Stop,'marker'):
            g.make(ROOT,self.parent,invalid)
    def test_wrong_fm808_parent_refused(self):
        tamper=bytearray(self.parent);tamper[10000]^=1
        with self.assertRaisesRegex(g.Stop,'proven FM808'):
            g.make(ROOT,bytes(tamper),self.synthetic_app())
    def test_no_device_or_flasher_calls(self):
        s=(ROOT/'scripts/stagebk11g_fm809_candidate.py').read_text()
        for bad in ('mido.open_input(', 'mido.open_output(', 'subprocess.run(', 'os.system(', 'M-UPGRADE', 'fl_erase(', 'fl_write('):
            self.assertNotIn(bad,s)
        self.assertIn("'firmware_flashing_approved':False",s)
        self.assertIn('external_updater_may_erase_NOR_A_B_C',s)

if __name__=='__main__':unittest.main()
