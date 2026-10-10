"""Beta 5.5 FIX3: prove linker retention never bypasses legacy symbol gates.

Runs without the JieLi compiler or stock image. Actual target linking and the
unchanged Beta 4.3.2 objdump symbol check still require a Mac hardware build.
"""
import ast
import hashlib
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "hardware/ac791n/tools/build_beta55.py"
ORIGINAL_LINKER = ROOT / "hardware/ac791n/beta33/app.ld"
KEPT_SECTION = "        KEEP(*(.text.bb_fm_note_on))"


def load_helper():
    """Compile only the independent pure-Python linker helper from the builder."""
    tree = ast.parse(BUILDER.read_text())
    funcs = [n for n in tree.body
             if isinstance(n, ast.FunctionDef) and
             n.name == "retain_bb_fm_note_on_linker"]
    if len(funcs) != 1:
        raise AssertionError("Expected exactly one Beta55 linker retention helper")
    code = compile(ast.Module(body=funcs, type_ignores=[]), str(BUILDER), "exec")
    ns = {"Path": Path, "hashlib": hashlib}
    exec(code, ns)
    return ns["retain_bb_fm_note_on_linker"]


class Beta55LinkerRetentionTests(unittest.TestCase):
    def setUp(self):
        self.fn = load_helper()
        self.baseline = ORIGINAL_LINKER.read_text()
        self.assertEqual(self.baseline.count("        KEEP(*(.text.crt0))\n        *(.text*)"), 1)

    def test_retains_real_original_note_on_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "app.ld"
            p.write_text(self.baseline)
            sha = self.fn(p)
            modified = p.read_text()
            self.assertEqual(modified.count(KEPT_SECTION), 1)
            self.assertEqual(modified.replace(KEPT_SECTION + "\n", "", 1),
                             self.baseline)
            self.assertEqual(sha, hashlib.sha256(p.read_bytes()).hexdigest())

    def test_refuses_double_keep(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "app.ld"
            p.write_text(self.baseline)
            self.fn(p)
            preserved = p.read_bytes()
            with self.assertRaises(SystemExit):
                self.fn(p)
            self.assertEqual(p.read_bytes(), preserved)

    def test_refuses_unknown_linker_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "app.ld"
            p.write_text(self.baseline.replace("        *(.text*)",
                                               "        *(.code*)"))
            preserved = p.read_bytes()
            with self.assertRaises(SystemExit):
                self.fn(p)
            self.assertEqual(p.read_bytes(), preserved)

    def test_preserves_original_symbol_and_legacy_link_gate(self):
        # No fake replacement C entry and no deletion of the inherited check.
        source = BUILDER.read_text()
        self.assertIn(
            "src.count('static __attribute__((noinline,used)) "
            "void bb_fm_note_on(uint32_t key)')!=1", source)
        self.assertIn("hashes['app.ld']=retain_bb_fm_note_on_linker("
                      "base.GEN/'app.ld')", source)
        self.assertNotIn("bb_fm_note_on(uint32_t key)\n{", source)
        inherited = (ROOT / "hardware/ac791n/tools/build_beta35.py").read_text()
        self.assertIn('"bb_fm_note_on",', inherited)
        self.assertIn("required Beta 3.5 anchors missing after link", inherited)


if __name__ == "__main__":
    unittest.main()
