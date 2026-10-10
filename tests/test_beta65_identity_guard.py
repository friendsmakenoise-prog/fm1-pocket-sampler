"""Regression for Beta65 builder's source-ID count vs linked-app-ID count.

The source transformation must replace all inherited identities one-for-one.
The existing linked binary check must STILL insist on exactly two real labels.
"""
import ast
import types
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BUILDER=ROOT/'hardware/ac791n/tools/build_beta65.py'

REQUIRED=[
 '"BASS MUSICAL SUSTAIN 975"',
 '"ROUND","BOOM BAP","RUBBER","REESE","ACID BITE","DX SLAP"',
 '(uint8_t)(36u+physical)',
 'bb65_diag_live_window', 'bb65_diag_live=recent;',
 '"SUS"', '"HELD"', 'bb65_boost=1u',
 '"BASS SEVENTH VOICE 975"', '"BASS K4 GAIN SAFE 975"',
 '"DR PAD LEVEL BAT RIGHT 975"',
 'bb_msfa_voice_compute(&bb65_voice,bb65_block)',
]

def validator():
    tree=ast.parse(BUILDER.read_text())
    fn=next(f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name=='validate_source')
    module=ast.Module(body=[fn],type_ignores=[])
    ast.fix_missing_locations(module)
    mock=types.SimpleNamespace(PROMOTE=(),b=types.SimpleNamespace(
        b63=types.SimpleNamespace(b591=types.SimpleNamespace(
            require_current_lcd_guard=lambda s: None))))
    ns={'b643':mock,'PRODUCT':'FM-1_975'}
    exec(compile(module,str(BUILDER),'exec'),ns)
    return ns['validate_source']

def fixture(ids):
    return '\n'.join(REQUIRED + ids)

class IdentityCountContract(unittest.TestCase):
    def test_source_one_to_one_count_1_2_3_4(self):
        check=validator()
        for count in (1,2,3,4):
            with self.subTest(count=count):
                original=fixture(['FM-1_974']*count)
                inherited_count=original.count('FM-1_974')
                changed=original.replace('FM-1_974','FM-1_975')
                self.assertEqual(changed.count('FM-1_975'),inherited_count)
                check(changed,expected_identity_count=inherited_count)
                check(changed) # later postcompile source check

    def test_missing_stale_or_mismatched_identity_rejected(self):
        check=validator()
        for source,number in ((fixture([]),None),
                              (fixture(['FM-1_974','FM-1_975']),None),
                              (fixture(['FM-1_975','FM-1_975']),3)):
            with self.subTest(source=source[-60:],number=number):
                with self.assertRaises(SystemExit):
                    check(source,expected_identity_count=number)

    def test_linked_binary_retains_exactly_two_identity_requirement(self):
        src=BUILDER.read_text()
        self.assertIn("app.count(b'FM-1_975')!=2",src)
        self.assertIn("b'BETA 4.3.2 FM-1_975'",src)
        self.assertIn("b'IDENTITY FM-1_975'",src)
        self.assertIn('validate_source(src, expected_identity_count=n)',src)
        self.assertNotIn('src.count(PRODUCT)!=2',src)

if __name__=='__main__':unittest.main()
