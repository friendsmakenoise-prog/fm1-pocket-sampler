"""FM814 correct version bump: in-memory JieLi/UFW/JLFS regression tests.

Construct a *synthetic* FM813 app tail inside the authenticated FM793
factory-parent test fixture; independently verify the rewrapped FM814
identity and two-byte-only app diff. Never use the synthetic image for
an actual M-UPGRADE or claim it is hardware-ready.
"""
from __future__ import annotations
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import stageaz_fwsc as fw
import stagebe_package as be
import bboy_beta124_drum_bank as drums

p=ROOT/"scripts/beta124_fm814_distinct_identity.py"
spec=importlib.util.spec_from_file_location("fm814_identity_test",p)
v=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=v
spec.loader.exec_module(v)

class FM814IdentityOnlyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original=(ROOT/"hardware/ac791n/reference/FM793_verified_image.fwsc").read_bytes()
        cls.original=original
        logical,items=fw.parse(original,"FM-1_793")
        cls.parent_logical=logical
        cls.flash=fw.decrypt_flash(items[0]["raw"])
        cls.rom=drums.canonical_samples(
            ROOT/"hardware/ac791n/reference/FM793_verified_source.c")
        cls.kit=drums.Kit(cls.rom.samples).replace_key(1,b"\x99"*125,"TEST KICK")
        cls.bank=drums.image_from_kit(cls.kit)

    def fake_fm813_plain(self):
        plain=bytearray(self.flash)
        # Include the real 16 original ROM sample byte-arrays once
        # inside the SYNTHETIC linked-program fixture, matching FM813.
        # Independent BBD1 additionally carries 15 of those unchanged.
        program=(bytes.fromhex("04818000")+b"FM-1_813"+
                 b"x"*64+b"FM-1_813"+b"".join(self.rom.samples)
                 ).ljust(v.LINKED_BYTES,b"\x01")
        start=v.BANK_START-v.APP_START
        pad=v.APP_END-v.BANK_END
        app=program+b"\xff"*(start-len(program))+self.bank+b"\xff"*pad
        self.assertEqual(len(app),be.APP_LEN)
        plain[v.APP_START:v.APP_END]=app
        fw.set_jlfs_crc(plain,0x4020,app)
        fw.set_jlfs_crc(plain,0x4000,plain[0x4020:be.CFG+be.CFG_LEN])
        return bytes(plain)

    def test_real_jlfs_geometry_two_program_identity_bytes_only(self):
        plain=self.fake_fm813_plain()
        with patch.object(v,"BBD1_SHA",v.sha(self.bank)):
            out,report=v.alter_plaintext(plain)
        self.assertEqual(report["linked_bytes"],340128)
        self.assertEqual(len(report["modified_identity_byte_offsets"]),2)
        self.assertEqual(out[v.BANK_START:v.BANK_END],self.bank)
        old=plain[v.APP_START:v.APP_START+v.LINKED_BYTES]
        new=out[v.APP_START:v.APP_START+v.LINKED_BYTES]
        self.assertEqual(old.count(b"FM-1_813"),2)
        self.assertEqual(new.count(b"FM-1_814"),2)
        self.assertEqual(new,old.replace(b"FM-1_813",b"FM-1_814"))
        self.assertEqual(plain[:0x4000],out[:0x4000])
        self.assertEqual(plain[be.CFG:],out[be.CFG:])
        self.assertEqual(plain[v.APP_START+v.LINKED_BYTES:v.APP_END],
                         out[v.APP_START+v.LINKED_BYTES:v.APP_END])

    def test_invalid_source_without_two_exact_identities_rejected(self):
        plain=bytearray(self.fake_fm813_plain())
        with patch.object(v,"BBD1_SHA",v.sha(self.bank)):
            plain[v.APP_START:v.APP_START+v.LINKED_BYTES]=(
                plain[v.APP_START:v.APP_START+v.LINKED_BYTES]
                .replace(b"FM-1_813",b"FM-1_812",1))
            # Before identity validation, rebuild JLFS CRCs.
            fw.set_jlfs_crc(plain,0x4020,plain[v.APP_START:v.APP_END])
            fw.set_jlfs_crc(plain,0x4000,plain[0x4020:be.CFG+be.CFG_LEN])
            with self.assertRaisesRegex(v.Stop,"two expected old identities"):
                v.alter_plaintext(bytes(plain))

    def test_full_rewrapped_ufw_identity_and_protected_members(self):
        flash=self.fake_fm813_plain()
        original=self.original
        parent=fw.rewrap(original,self.parent_logical,
                          fw.encrypt_flash(flash),"FM-1_813")
        oldlogical,olditems=fw.parse(parent,"FM-1_813")
        with patch.object(v,"OLD_SHA",v.sha(parent)),\
             patch.object(v,"BBD1_SHA",v.sha(self.bank)):
            rewritten,report=v.package_from_fm813(parent)
        _,newitems=fw.parse(rewritten,"FM-1_814")
        out=fw.decrypt_flash(newitems[0]["raw"])
        self.assertEqual(report["review_identity"],"FM-1_814")
        self.assertEqual(report["fm814_review_sha256"],v.sha(rewritten))
        self.assertFalse(report["flash_approved"])
        self.assertTrue(report["same_native_instructions_as_fm813"])
        self.assertEqual(newitems[1:],olditems[1:])
        self.assertEqual(out[v.BANK_START:v.BANK_END],self.bank)
        self.assertEqual(out[:0x4000],flash[:0x4000])
        self.assertEqual(out[be.CFG:],flash[be.CFG:])
        self.assertNotEqual(rewritten,parent)

if __name__=="__main__":unittest.main()
