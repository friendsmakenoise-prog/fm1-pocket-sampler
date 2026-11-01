"""BK11D FIX2: compile BK11B next to Stage BG in one translation unit.
This is local C syntax-only and never links an FM808 device firmware.
"""
import hashlib, pathlib, re, shutil, subprocess, tempfile, unittest
HERE=pathlib.Path(__file__).resolve()
ROOT=next((p for p in HERE.parents if (p/'scripts/stagebk11d_rom_bridge_review.py').is_file()),None)
if ROOT is None: raise RuntimeError('BK11D repo not found')
P=ROOT/'hardware/ac791n/project'
C=P/'bk11b_bank.c'
D=ROOT/'scripts/stagebk11d_rom_bridge_review.py'
class BK11DNamespace(unittest.TestCase):
    def test_only_private_helper_names(self):
        src=C.read_text()
        for old in ('le32','crc32_bytes','rr','k256','sha256_block','sha256_bytes'):
            self.assertIsNone(re.search(r'\b'+old+r'\b',src),old)
            self.assertIn('bk11b_'+old,src)
        self.assertIn("'bk11b_sha256_bytes(map,128u+6400u,digest);'",D.read_text())
    def test_stagebg_and_bk11b_in_one_c_file(self):
        cc=shutil.which('cc') or shutil.which('clang')
        if not cc:self.skipTest('No host C compiler')
        if not (P/'stagebf_onecopy.c').exists() or not (P/'stagebg_wire.c').exists():
            self.skipTest('Existing Stage BG source not installed in this test checkout')
        src='#include <stdint.h>\n#include <stddef.h>\n#define rd stagebi_bf_rd\n#define wr stagebi_bf_wr\n#define er stagebi_bf_er\n#define in_region stagebi_bf_in_region\n#include "stagebf_onecopy.c"\n#undef rd\n#undef wr\n#undef er\n#undef in_region\n#include "stagebg_wire.c"\n#include "bk11b_bank.c"\n'
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td)/'combined.c'
            p.write_text(src)
            r=subprocess.run([cc,'-std=c11','-Os','-fsyntax-only',
                        '-Wno-unused-function','-Wno-missing-braces',
                        '-I',str(P),str(p)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
if __name__=='__main__':unittest.main()
