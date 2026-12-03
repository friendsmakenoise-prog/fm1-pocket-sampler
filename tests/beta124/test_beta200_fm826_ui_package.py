import struct,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta200_fm826_ui_package as b
class PackageReview(unittest.TestCase):
    def test_pins(self):
        self.assertEqual(len(b.PIN),10)
        self.assertEqual(b.IDENTITY,"FM-1_826")
        self.assertNotEqual(b.PARENT_SHA,b.prev.PARENT_SHA)
    def test_elf_parser(self):
        raw=bytearray(256);raw[:6]=b"\x7fELF\x01\x01"
        struct.pack_into("<I",raw,32,64);struct.pack_into("<HHH",raw,46,40,3,1)
        names=b"\0.shstrtab\0.ram_text\0";raw[184:184+len(names)]=names
        struct.pack_into("<10I",raw,104,1,3,0,0,184,len(names),0,0,1,0)
        struct.pack_into("<10I",raw,144,11,1,0,0,224,4,0,0,1,0)
        raw[224:228]=b"test";self.assertEqual(b.elf_section(raw,".ram_text"),b"test")
        with self.assertRaises(RuntimeError):b.elf_section(raw,".missing")
