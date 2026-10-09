"""Execute the FIX3 source bank validator logic against representative strict B42 gates."""
from __future__ import annotations
import ast
from pathlib import Path
from types import SimpleNamespace

p = Path(__file__).resolve().parents[1]/'hardware/ac791n/tools/build_beta45.py'
tree=ast.parse(p.read_text())
fn=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='validate_beta45_source_bank']
assert len(fn)==1


def make_guard(expected):
    # Matches the inherited B42 validate_beta42_source structure: a literal list
    # containing its expected startup marker plus other source-bank requirements.
    namespace={}
    exec(f'''def validate_beta42_source(src, bank):
    required = [\n       '\"ABC DISTINCT SOURCE BANK\"', '\"A DRUM SF_BEATC90_07\"',
       '\"BBOY STARTUP {expected}\"',\n    ]
    missing = [x for x in required if x not in src]
    if missing:\n       raise SystemExit(f"STOP: Beta 4.3.2 source-bank gates missing: {{missing}}")
    for item in bank:\n       if item not in src:\n          raise SystemExit("STOP: bank payload comparison failed")
''', namespace)
    return namespace['validate_beta42_source']


src='''static const char name[]="BBOY STARTUP 945";
"ABC DISTINCT SOURCE BANK"
"A DRUM SF_BEATC90_07"
PAYLOAD_A
'''

for expected in (932,940):
    ns={'b44':SimpleNamespace(B42_VALIDATE=make_guard(expected))}
    exec(compile(ast.Module(body=fn,type_ignores=[]),'<validator>', 'exec'), ns)
    check=ns['validate_beta45_source_bank']
    assert check(src,['PAYLOAD_A']) is None
    assert f'"BBOY STARTUP {expected}"' not in src, 'actual source must remain untouched'
    for modified, error in (
         (src.replace('"ABC DISTINCT SOURCE BANK"','"BROKEN SOURCE BANK"'), 'ABC DISTINCT SOURCE BANK'),
         (src.replace('PAYLOAD_A','PAYLOAD_MISSING'), 'bank payload comparison failed'),
         (src.replace('"BBOY STARTUP 945"','"BBOY STARTUP 932"'), 'no unique'),
         (src+'\n"BBOY STARTUP 945"', 'no unique'),
    ):
        try: check(modified, ['PAYLOAD_A'])
        except SystemExit as e: assert error in str(e),str(e)
        else: raise AssertionError(f'Expected fail closed for {expected}: {error}')

# Unknown validator signature must not be normalised implicitly.
ns={'b44':SimpleNamespace(B42_VALIDATE=make_guard(931))}
exec(compile(ast.Module(body=fn,type_ignores=[]),'<validator>', 'exec'), ns)
try: ns['validate_beta45_source_bank'](src,['PAYLOAD_A'])
except SystemExit as e: assert 'cannot uniquely identify' in str(e)
else: raise AssertionError('Unexpected startup version was accepted')

print('PASS FIX3: source-bank validation works with both 932 and 940 inherited expectations')
print('PASS FIX3: original source 945 unchanged; unrelated bank and payload checks still enforced')
print('PASS FIX3: unknown, missing and duplicate startup markers fail closed')
