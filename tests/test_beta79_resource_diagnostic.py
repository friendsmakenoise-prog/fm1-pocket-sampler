"""Ensure diagnostics read values only, without weakening Beta79 build guards."""
import ast
import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'scripts/report-beta79-resources.py'
spec=importlib.util.spec_from_file_location('bb79diag',P)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class Beta79ResourceDiagnosticTests(unittest.TestCase):
    def test_synthetic_real_gate_frame_values(self):
        code='''
class C:
 MIN_FREE_APP=16384
 MAX_RAM_DATA=98304
 MAX_RAM_FAST=24576

def main():
 free=15123
 meta={'ram_data_bss':96333,'ram_text':2784}
 chain=C
 raise SystemExit('STOP: memory/headroom constraints violated')
main()
'''
        try:
            exec(compile(code,'/tmp/build_beta699.py','exec'),{})
        except SystemExit as e:
            data=m.extract_gate(e.__traceback__)
        self.assertEqual(data,dict(free=15123,min_free=16384,ram=96333,max_ram=98304,fast=2784,max_fast=24576))
        s=m.format_report(data,'STOP: memory/headroom constraints violated')
        self.assertIn('APP GUARD: FAIL (short by 1261 bytes)',s)
        self.assertIn('RAM GUARD: PASS',s)
        self.assertIn('FAST CODE GUARD: PASS',s)
    def test_no_non_target_frame(self):
        try:raise SystemExit('generic')
        except SystemExit as e:self.assertIsNone(m.extract_gate(e.__traceback__))
    def test_does_not_change_memory_limits_or_codegen(self):
        code=P.read_text()
        tree=ast.parse(code)
        self.assertNotIn('MIN_FREE_APP=',code)
        self.assertNotIn('MAX_RAM_DATA=',code)
        self.assertNotIn('MAX_RAM_FAST=',code)
        self.assertNotIn('patch(',code)
        self.assertNotIn('write_bytes(',code)
        self.assertIn('runpy.run_path',code)
        self.assertTrue(any(isinstance(node,ast.FunctionDef) and node.name=='extract_gate' for node in tree.body))
    def test_original_builder_and_source_remain_unchanged(self):
        self.assertTrue((ROOT/'hardware/ac791n/tools/build_beta79_comp_duck.py').exists())
        self.assertTrue((ROOT/'hardware/ac791n/tools/beta79_comp_duck_controls.py').exists())
        shell=(ROOT/'scripts/build-beta79-resource-diagnostic-macos.sh').read_text()
        self.assertIn('set -euo pipefail',shell)
        self.assertIn('JIELI_TOOLCHAIN',shell)

if __name__=='__main__':unittest.main()
