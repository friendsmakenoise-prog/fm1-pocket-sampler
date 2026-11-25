"""Synthetic JLFS provisioning proof; exact owner checks run separately."""
import hashlib
from pathlib import Path
import struct
import sys
import unittest
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta183_fm821_provisioning_rehearsal as p
import bboy_beta124_drum_bank as drums

def fixture():
    plain=bytearray(b"\xff"*p.fw.FLASH)
    for pos,name,off,size in ((0x4000,"app_area",0x20,p.CFG+p.CFG_LEN-0x4020),
                              (0x4020,"app",p.APP-0x4000,p.CFG-p.APP),
                              (0x4040,"cfg",p.CFG-0x4000,p.CFG_LEN),
                              (0x4060,"vm",0x93000,0x56000)):
        row=bytearray(32)
        struct.pack_into("<HHIIB",row,0,0,0,off,size,1)
        row[16:16+len(name)]=name.encode()
        plain[pos:pos+32]=row
        p.fw.set_jlfs_crc(plain,pos,b"")
    p.fw.set_jlfs_crc(plain,0x4020,plain[p.APP:p.CFG])
    p.fw.set_jlfs_crc(plain,0x4000,plain[0x4020:p.CFG+p.CFG_LEN])
    return bytes(plain)

def code(n=4096):
    b=bytearray(b"x"*n)
    b[:4]=bytes.fromhex("04818000")
    b[20:28]=p.PLACE;b[40:48]=p.PLACE
    return bytes(b)

class ProvisioningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plain=fixture()
        cls.bank=drums.image_from_kit(drums.Kit(tuple(
            bytes([i+1])*n for i,n in enumerate(drums.ORIGINAL_LENGTHS))))

    def test_exact_bank_and_protected_ranges(self):
        new=p.splice(self.plain,code(),self.bank)
        self.assertEqual(new[p.BANK:p.END],self.bank)
        self.assertEqual(new[:0x4000],self.plain[:0x4000])
        self.assertEqual(new[p.END:],self.plain[p.END:])
        self.assertEqual(new[p.APP+4096:p.BANK],b"\xff"*(p.BANK-p.APP-4096))
        self.assertEqual(new[p.APP:p.APP+4096].count(b"FM-1_821"),2)
        p.layout(new)

    def test_rollback_keeps_custom_bank(self):
        a=p.splice(self.plain,code(),self.bank)
        b=p.splice(self.plain,code(8192),self.bank)
        self.assertNotEqual(a,b)
        self.assertEqual(a[p.BANK:p.END],b[p.BANK:p.END])
        p.layout(a);p.layout(b)

    def test_corrupt_bank_and_bad_gap_refused(self):
        bad=bytearray(self.bank);bad[0]^=1
        with self.assertRaises(Exception):p.splice(self.plain,code(),bytes(bad))
        with self.assertRaises(p.Stop):p.splice(self.plain,code(p.BANK-p.APP-p.GAP+4),self.bank)
        with self.assertRaises(p.Stop):p.splice(self.plain,code().replace(p.PLACE,b"FM-1_821"),self.bank)

    def test_encrypted_bank_matches_independent_sector_encoding(self):
        out=p.splice(self.plain,code(),self.bank)
        expected=b"".join(p.fw.crypt(self.bank[i:i+32],
                   p.fw.KEY^((p.BANK+i-0x4000)>>2))
                   for i in range(0,len(self.bank),32))
        self.assertEqual(p.fw.encrypt_flash(out)[p.BANK:p.END],expected)

    def test_discovery_does_not_infer_owner_or_select_automatically(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            for folder in ("a","b"):
                path=root/folder;path.mkdir()
                (path/"fm821_sound_backup.json").write_text("{}")
            self.assertEqual(p.find_snapshots([root]),[root/"a",root/"b"])
            with self.assertRaises(p.Stop):p.select_exact([root/"a"],"0"*64,"package")

if __name__=="__main__":unittest.main()
