"""Static contract checks for the incremental Beta 4.5 Mac build wrapper.

These are *not* a substitute for source validation, the native cross-compiler,
package preflight, independent review, or physical FM-1 testing.
"""
from pathlib import Path
import ast
import re

repo = Path(__file__).resolve().parents[1]
source = (repo / 'hardware/ac791n/tools/build_beta45.py').read_text()
sh = (repo / 'scripts/build-hardware-beta45-macos.sh').read_text()
ast.parse(source)
assert 'FM-1_945' in source
assert 'FM-1_940' in source  # input baseline + mandatory stale ban
assert 'FM HELD NOTE CAPTURE 945' in source
assert 'bb445_fm_poll_release(notes);' in source
assert 'bb445_fm_press(k);' in source
assert 'bb445_fm_pending=0u;' in source
assert 'bb440_transport_tick-bb445_fm_start_tick' in source
assert 'if (gate>6400u) gate=6400u' in source
assert 'b44.SEED["materialise_beta43"] = materialise_beta45' in source
assert 'MIN_FREE_APP = 8192' in source
assert 'install_beta45_link_identity_gate()' in source
assert 'b"FM-1_940", b"FM-1_945"' in source
assert 'hits = [(i, j) for i, c in enumerate(constants)' in source
assert 'code.replace(co_consts=tuple(replacement))' in source
assert 'b44.SEED["build_app"] = rebuilt' in source
assert 'required_neighbours = (b"ota-FM-1_015", b"success")' in source
assert 'DO NOT FLASH YET' in sh
assert 'build_beta45.py' in sh
# 96 PPQN duration: held in tick units; gate is percent of current step grid.
def gate(ticks, grid):
    return max(10, min(6400, (ticks*100+grid//2)//grid))
assert gate(24,24)==100
assert gate(48,24)==200
assert gate(96,24)==400
assert gate(1,24)==10
assert gate(100000,24)==6400
assert gate(32,32)==100
print('PASS: Beta45 syntax, overlay anchors and 96-PPQN gate conversions (static only)')
