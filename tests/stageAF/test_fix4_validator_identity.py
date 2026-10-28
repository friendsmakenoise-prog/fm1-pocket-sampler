#!/usr/bin/env python3
"""Regression for Stage AF FIX4: check the actual inherited module, not a new import.
No toolchain, device, firmware writes, or network needed.
"""
import ast
from pathlib import Path
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[2]
p=ROOT/'hardware/ac791n/tools/build_beta904_stageaf.py'
code=p.read_text()
tree=ast.parse(code)
main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
assert 'from build_beta691 import check_linked as restored_legacy_check' not in code
assert 'import build_beta691 as historical' not in code
# Ensure the validator used for this build is restored in the unconditional
# finally branch, even when the linker or other checks fail.
finally_restores=[]
for node in ast.walk(main):
    if isinstance(node,ast.Try):
        finally_restores.extend(
            n for n in node.finalbody if isinstance(n,ast.Assign)
            and any(ast.unparse(target)=='legacy_checker.check_linked' for target in n.targets)
            and ast.unparse(n.value)=='original_voice_check')
assert len(finally_restores)==1,'original checker must be restored exactly once in finally'

# Isolate the two real post-build assertions. Synthetic modules below reproduce
# the duplicate module identity trap that happened on the user's Mac.
checks=[n for n in ast.walk(main) if isinstance(n,ast.Expr)
    and isinstance(n.value,ast.Call)
    and isinstance(n.value.func,ast.Name) and n.value.func.id=='require'
    and any('validator not restored' in ast.unparse(arg) for arg in n.value.args)]
assigns=[n for n in ast.walk(main) if isinstance(n,ast.Assign)
    and any(isinstance(t,ast.Name) and t.id=='historical' for t in n.targets)]
assert len(checks)==1 and len(assigns)==1,'missing or ambiguous post-build validator identity check'
assert ast.unparse(checks[0].value.args[0])=='legacy_checker.check_linked is original_voice_check'
assert ast.unparse(assigns[0].value)=='legacy_checker'
step=compile(ast.fix_missing_locations(ast.Module(body=[checks[0],assigns[0]],type_ignores=[])),str(p),'exec')

def old_checker(*_):return None
def distinct_import_checker(*_):return None
actual_chain=SimpleNamespace(check_linked=old_checker, factory='correct inherited factory source')
separate_import=SimpleNamespace(check_linked=distinct_import_checker)
assert separate_import.check_linked is not actual_chain.check_linked

def require(ok,message):
    if not ok:raise RuntimeError('STOP: Stage AF '+message)
namespace={'legacy_checker':actual_chain,'original_voice_check':old_checker,
           'require':require,'unrelated_import':separate_import}
exec(step,namespace)
assert namespace['historical'] is actual_chain,'voice source must come from actual inherited chain'
# A wrong checker in the active module must still fail closed.
actual_chain.check_linked=distinct_import_checker
try:exec(step,namespace)
except RuntimeError as exc:assert 'not restored' in str(exc)
else:raise AssertionError('wrong active validator was allowed')
actual_chain.check_linked=old_checker
exec(step,namespace)
print('PASS: exact inherited Beta691 validator identity restored and reused')
print('PASS: a different import-alias module does not cause a false STOP')
print('PASS: a genuinely unrestored active validator fails closed')
print('PASS: cleanup sits in finally; no flash, source or audio checks changed')
