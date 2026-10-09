"""Regression test of FIX2 against the *list-of-required-markers* compiler shape.

No JieLi target compiler or hardware is used; this proves that the in-memory
marker guard is changed without relaxing any of the other required markers.
"""
import ast
from pathlib import Path
from types import FunctionType, SimpleNamespace

source = (Path(__file__).resolve().parents[1] / 'hardware/ac791n/tools/build_beta45.py').read_text()
module = ast.parse(source)
fn_nodes = [n for n in module.body if isinstance(n, ast.FunctionDef)
            and n.name == 'install_beta45_link_identity_gate']
assert len(fn_nodes) == 1

# This is the actual *form* of the inherited Beta 3.5->4.3.2 validation:
# required_markers = [a sequence of byte literals], then check each byte
# sequence is in the linked app image and reject missing markers.
linked = [b'FM-1_945 ota-FM-1_015 success MSFA CORE READY']

def inherited_list_build_app():
    image = linked[0]
    required_markers = [
        b'FM-1_940', b'ota-FM-1_015', b'success', b'MSFA CORE READY',
    ]
    marker_missing = [m.decode('ascii') for m in required_markers if m not in image]
    if marker_missing:
        raise SystemExit(f'STOP: required Beta 4.3.2 markers missing from linked app: {marker_missing}')
    return 'linked image accepted'


def inherited_scalar_build_app():
    image = linked[0]
    required_markers = []
    required_markers.append(b'FM-1_940')
    required_markers.append(b'ota-FM-1_015')
    required_markers.append(b'success')
    required_markers.append(b'MSFA CORE READY')
    marker_missing = [m.decode('ascii') for m in required_markers if m not in image]
    if marker_missing:
        raise SystemExit(f'STOP: required Beta 4.3.2 markers missing from linked app: {marker_missing}')
    return 'linked image accepted'


def run_patch(f):
    scope = {'b44': SimpleNamespace(SEED={'build_app': f}), 'FunctionType': FunctionType}
    exec(compile(ast.Module(body=fn_nodes, type_ignores=[]), '<FIX2 test>', 'exec'), scope)
    scope['install_beta45_link_identity_gate']()
    return scope['b44'].SEED['build_app']


def rejected(call, includes):
    try:
        call()
    except SystemExit as e:
        assert includes in str(e), str(e)
    else:
        raise AssertionError(f'expected strict rejection including {includes!r}')


for original in (inherited_list_build_app, inherited_scalar_build_app):
    new = run_patch(original)
    assert new is not original
    assert new.__code__.co_code == original.__code__.co_code
    assert new.__code__.co_names == original.__code__.co_names
    assert new.__code__.co_varnames == original.__code__.co_varnames
    rejected(original, 'FM-1_940')
    assert new() == 'linked image accepted'
    linked[0] = b'FM-1_945 ota-FM-1_015 success'  # unrelated marker absent
    rejected(new, 'MSFA CORE READY')
    linked[0] = b'FM-1_945 ota-FM-1_015 success MSFA CORE READY'

# No silent bypass if the expected historical guard is absent or duplicated.
def wrong_product_build_app():
    image = linked[0]
    required_markers = [b'FM-1_932', b'ota-FM-1_015', b'success']
    marker_missing = [m.decode('ascii') for m in required_markers if m not in image]
    if marker_missing:
        raise SystemExit(f'STOP: required Beta 4.3.2 markers missing from linked app: {marker_missing}')


def duplicated_product_build_app():
    image = linked[0]
    required_markers = [b'FM-1_940', b'FM-1_940', b'ota-FM-1_015', b'success']
    marker_missing = [m.decode('ascii') for m in required_markers if m not in image]
    if marker_missing:
        raise SystemExit(f'STOP: required Beta 4.3.2 markers missing from linked app: {marker_missing}')


def missing_ota_build_app():
    image = linked[0]
    required_markers = [b'FM-1_940', b'success']
    marker_missing = [m.decode('ascii') for m in required_markers if m not in image]
    if marker_missing:
        raise SystemExit(f'STOP: required Beta 4.3.2 markers missing from linked app: {marker_missing}')

for original, message in (
    (wrong_product_build_app, 'expected exactly one inherited FM-1_940'),
    (duplicated_product_build_app, 'found 2'),
    (missing_ota_build_app, 'marker neighbours missing'),
):
    try:
        run_patch(original)
    except SystemExit as e:
        assert message in str(e), str(e)
    else:
        raise AssertionError(f'wrong builder incorrectly accepted: {original.__name__}')

print('PASS: FIX2 real-style required_markers list and scalar variants')
print('PASS: only one FM-1_940 marker promoted; original frozen builder unmodified')
print('PASS: unrelated linked markers still required')
print('PASS: missing/duplicated/unknown inherited guards fail closed')
