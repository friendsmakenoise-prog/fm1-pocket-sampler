"""Regression: B176 accidentally selected pre-FX include; restore exact FX module."""
from pathlib import Path
import subprocess
import tempfile
import sys
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta191_fm822_project_fx_repair as b

class Repair(unittest.TestCase):
    def test_exact_previous_fx_source_and_include(self):
        code=b.module()
        self.assertEqual(code,(ROOT/"tests/fixtures/beta89_fm782_stage_d_expected.cfrag").read_text())
        original=b.OLD+"\n"
        self.assertEqual(b.reverse(b.transform(original),original),original)
        self.assertNotIn(b.OLD,b.transform(original))
        self.assertIn("BB71D_MIX_LEGACY_LEN==36u && BB71D_MIX_LEN==78u",code)
        self.assertIn("bb89d_valid_fx(sections[4].bytes,sections[4].length)",code)
        self.assertLess(code.index("!bb89d_valid_fx(sections[4]"),
                        code.index("bb71d_unpack_mix(sections[4].bytes,sections[4].length)"))
    def test_actual_c_fx_validator(self):
        code=b.module()
        start=code.index("static int bb89d_valid_fx(")
        end=code.index("static void bb71d_unpack_mix(",start)
        fn=code[start:end]
        harness=r"""
#include <stdint.h>
#include <stddef.h>
#include <assert.h>
#define BB71D_MIX_LEGACY_LEN 36u
#define BB71D_MIX_LEN 78u
"""+fn+r"""
int main(void){
    uint8_t p[78]={0};
    p[36+30]=2;p[36+31]=32;p[36+32]=62;
    p[36+35]=10;p[36+36]=120;
    assert(bb89d_valid_fx(p,36)==1);
    assert(bb89d_valid_fx(p,78)==1);
    assert(bb89d_valid_fx(p,77)==0);
    assert(bb89d_valid_fx(p,79)==0);
    p[36+31]=79;assert(bb89d_valid_fx(p,78)==0);
    p[36+31]=32;p[36+36]=0;assert(bb89d_valid_fx(p,78)==0);
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/"t.c").write_text(harness)
            subprocess.run(["cc","-std=c99",str(p/"t.c"),"-o",str(p/"t")],check=True,capture_output=True)
            subprocess.run([str(p/"t")],check=True,capture_output=True)
if __name__=="__main__":unittest.main()
