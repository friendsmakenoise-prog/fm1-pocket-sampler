"""Beta 6.7 FIX1: linked-app caption gate must not assume linker rodata adjacency.

Import only the guard AST to avoid requiring the unavailable Mac JieLi toolchain
or the entire inherited source-builder tree for these standalone checks.
"""
import ast
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / 'hardware/ac791n/tools/build_beta67.py'
module = ast.parse(SRC.read_text())
node = next(n for n in module.body if isinstance(n, ast.FunctionDef)
            and n.name == 'bb67_fix_legacy_poly_caption')
ns = {}
exec(compile(ast.Module(body=[node], type_ignores=[]), str(SRC), 'exec'), ns)
fix = ns[node.name]

OLD = b'POLY 2 NOTES\x00'
NEW = b'POLY 6 NOTES\x00'
FM = b'FM 6 NOTES\x00'
MONO = b'MONO 1 NOTE\x00'


class CaptionGuard(unittest.TestCase):
    def test_legacy_original_rodata_layout(self):
        payload = b'AB\x00' + MONO + OLD + b'SEQ TOOLS\x00' + FM + b'CD'
        actual = fix(payload)
        self.assertEqual(actual.count(NEW), 1)
        self.assertNotIn(OLD, actual)
        self.assertEqual(len(actual), len(payload))
        changes = [i for i, (a, b) in enumerate(zip(payload, actual)) if a != b]
        self.assertEqual(changes, [payload.index(OLD) + len(b'POLY ')])

    def test_reordered_rodata_layout(self):
        # Regression: Bass Sequencer changes literal pooling and neighbours.
        payload = b'XYZ\x00' + OLD + b'BASS SEQ\x00' + FM + MONO + b'SEQ TOOLS\x00'
        actual = fix(payload)
        self.assertEqual(actual.count(NEW), 1)
        self.assertEqual(sum(a != b for a, b in zip(payload, actual)), 1)

    def test_preexisting_correct_label_untouched(self):
        payload = b'XYZ\x00' + NEW + b'BASS SEQ\x00' + FM
        self.assertEqual(fix(payload), payload)

    def test_duplicate_old_rejected(self):
        with self.assertRaisesRegex(SystemExit, 'ambiguous'):
            fix(OLD + b'SEQ TOOLS\x00' + OLD + FM)

    def test_conflicting_old_and_new_rejected(self):
        with self.assertRaisesRegex(SystemExit, 'ambiguous'):
            fix(OLD + b'SEQ TOOLS\x00' + NEW + FM)

    def test_absent_rejected(self):
        with self.assertRaisesRegex(SystemExit, 'absent'):
            fix(b'MONO 1 NOTE\x00BASS SEQ\x00' + FM)

    def test_unsafe_old_without_confirmed_six_note_ui_rejected(self):
        with self.assertRaisesRegex(SystemExit, 'six-note FM UI marker'):
            fix(OLD + b'SEQ TOOLS\x00')

    def test_not_partial_match(self):
        with self.assertRaisesRegex(SystemExit, 'absent'):
            fix(b'POLY 2 NOTES BUT MORE TEXT\x00' + FM)


if __name__ == '__main__':
    unittest.main()
