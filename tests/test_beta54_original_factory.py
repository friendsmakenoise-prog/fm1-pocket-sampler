"""Beta 5.4: original 128-preset FM1 bank, decoder, MONO compiler regression."""
from __future__ import annotations
import ast
import importlib.util
import os
import pathlib
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT=pathlib.Path(__file__).resolve().parents[1]
BUILDER=ROOT/'hardware/ac791n/tools/build_beta54.py'
LOADER=ROOT/'hardware/ac791n/tools/beta54/factory54_bank.py'
spec=importlib.util.spec_from_file_location('factory54_bank_test',LOADER)
bank=importlib.util.module_from_spec(spec);spec.loader.exec_module(bank)
CODE=BUILDER.read_text()


def fixture_bank():
    out=bytearray()
    for p in range(128):
        blob=bytearray(((p+j*7)%100) for j in range(128))
        blob[118:128]=f'PRESET{p:04d}'.encode('ascii') # exactly 10
        out.extend(blob)
    return bytes(out)


class Beta54Tests(unittest.TestCase):
    def test_full_verified_reference_constraints(self):
        self.assertEqual(bank.BANK_BYTES,16384)
        self.assertEqual(bank.GIT_BLOB_SHA1,'529ae43435c1766206295ca5fbf69ace55eaeabb')
        self.assertEqual(bank.ORIGINAL_SLOTS,(0,1,2,3,32,33,34,35))
        self.assertEqual(bank.EXPECTED_NAMES[6],'BASS 1')
        self.assertEqual(bank.EXPECTED_NAMES[7],'SYN BASS1')
        self.assertIn('raw.githubusercontent.com/KingParamount/fm1-factory-presets/',bank.BANK_URL)
    def test_load_never_silently_accepts_unknown_or_corrupt_bank(self):
        bad=fixture_bank()
        with self.assertRaisesRegex(ValueError,'Git blob mismatch'):bank.validate_bank(bad)
        with self.assertRaisesRegex(ValueError,'size mismatch'):bank.validate_bank(bad[:-1])
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'FM-1_factory_128voices_packed.bin';p.write_bytes(bad)
            with patch.dict(os.environ,{'FM1_FACTORY128_BIN':str(p)}):
                with self.assertRaisesRegex(SystemExit,'corrupt/untrusted'):bank.load_bank(pathlib.Path(d)/'empty')
    def test_embedded_original_bank_packed_once_and_8_diagnostic_preserved(self):
        self.assertIn('app.count(_verified54)!=1',CODE)
        self.assertIn("if app.count(voice)!=1",CODE)
        self.assertIn('if app.count(hit[\'coded\'])!=1',CODE)
        self.assertIn('if app.count(sample[\'encoded\'])!=1',CODE)
        self.assertIn('MIN_FREE_APP=16384',CODE)
        self.assertIn("PRODUCT='FM-1_958'",CODE)
        self.assertIn("bb54_voice_data()",CODE)
        self.assertIn('BB46_FACTORY_VCED[idx-BB54_FACTORY_COUNT]',LOADER.read_text())
        self.assertIn('BB_DX7_VOICE_BANK[bb_patch_index]',LOADER.read_text())
    def test_build_script_calls_beta531_chain_and_adapts_id_without_rewriting_code(self):
        self.assertIn('B531=HERE/\'build_beta531.py\'',CODE)
        self.assertIn('hashes=_original_mat()',CODE)
        self.assertIn("if changed.co_code!=code.co_code",CODE)
        self.assertIn('base.SEED[\'materialise_beta43\']=materialise_beta54',CODE)
        self.assertIn('BB54_FACTORY_COUNT',CODE)
    def test_compiler_defect_fixed_before_all_first_uses(self):
        # This precisely reproduces C's tentative static definition rule.
        # Crucially the newly added prototype is BEFORE bb48_drive, not the
        # later bb440_store_event where 5.3.1's first compiler error appeared.
        self.assertIn("'static __attribute__((noinline,used)) void bb48_drive(uint32_t notes)'",CODE)
        self.assertIn('static uint8_t bb49_mode; /* Early forward declaration',CODE)
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'mode.c';x=pathlib.Path(d)/'mode'
            p.write_text("""#include <stdint.h>
static uint8_t bb49_mode;
static uint8_t early(void){return bb49_mode==1u;}
static uint8_t bb49_mode,bb49_chord;
int main(void){return early()||bb49_chord;}
""")
            r=subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',str(p),'-o',str(x)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(subprocess.run([str(x)]).returncode,0)
    def test_native_c_all_128_patches_expand_exactly_as_python_dexed(self):
        payload=fixture_bank()
        with patch.object(bank,'validate_bank',return_value=[]):source=bank.c_bank(payload)
        prog=("""#include <stdint.h>
#include <stdio.h>
static volatile uint8_t bb46_factory_index;
#define BB46_FACTORY_COUNT 8u
static const uint8_t BB46_FACTORY_VCED[8][155]={{0}};
static const uint8_t BB_DX7_VOICE_BANK[5][155]={{0}};
static volatile uint8_t bb_patch_index;
"""+source+"""
int main(void){
   uint32_t i,j;const uint8_t *v;
   const uint8_t picks[5]={0u,7u,34u,95u,127u};
   for(i=0u;i<5u;i++){
     bb46_factory_index=picks[i];v=bb54_voice_data();
     printf(\"%s \" ,bb54_voice_name());
     for(j=0u;j<155u;j++)printf(\"%02x\",(unsigned)v[j]);
     puts(\"\");
   }
   bb46_factory_index=128u;
   if(bb54_voice_data()!=BB46_FACTORY_VCED[0])return 12;
   return 0;
}
""")
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'decode.c';x=pathlib.Path(d)/'decode';p.write_text(prog)
            r=subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-O2',str(p),'-o',str(x)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            r=subprocess.run([str(x)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            rows=r.stdout.splitlines()
            self.assertEqual(len(rows),5)
            for line,idx in zip(rows,[0,7,34,95,127]):
                prefix=f'{idx+1:03d} PRESET{idx:04d} '
                self.assertTrue(line.startswith(prefix),(idx,line[:35]))
                self.assertEqual(bytes.fromhex(line[len(prefix):]),bank.unpack_vmem(payload[idx*128:(idx+1)*128]))
    def test_source_patch_fail_closed_on_missing_baseline(self):
        functions={n.name:n for n in ast.parse(CODE).body if isinstance(n,ast.FunctionDef)}
        names=['patch_source']
        import types
        class B: pass
        b53=B(); b53.once=lambda s,o,n,w:s.replace(o,n,1) if s.count(o)==1 else (_ for _ in ()).throw(SystemExit('STOP'))
        b53.edit_function=lambda *a:(_ for _ in ()).throw(SystemExit('STOP'))
        ns={'b53':b53,'b531':types.SimpleNamespace(b53=types.SimpleNamespace(b521=types.SimpleNamespace(b51=types.SimpleNamespace(b47=types.SimpleNamespace(b46=types.SimpleNamespace(factory=types.SimpleNamespace(packed_voices=lambda:[]))))))), 'bank54':bank}
        code=compile(ast.fix_missing_locations(ast.Module(body=[functions[x] for x in names],type_ignores=[])),str(BUILDER),'exec')
        exec(code,ns)
        with self.assertRaisesRegex(SystemExit,'requires intact'):ns['patch_source']('wrong baseline',bytes(16384))

if __name__=='__main__':unittest.main()
