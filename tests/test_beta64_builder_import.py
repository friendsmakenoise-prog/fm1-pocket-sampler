"""Regression: Beta 6.4's inherited Python builder must import before compiling.
Run on the user's complete Mac checkout. Independent subprocess avoids leaving
parent module build hooks mutated inside the test runner process.
"""
from __future__ import annotations
import ast
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'hardware/ac791n/tools'
SCRIPT=HERE/'build_beta64.py'
PARENT=HERE/'build_beta631.py'
GRAND=HERE/'build_beta63.py'
GREAT=HERE/'build_beta62.py'
SIX=HERE/'build_beta58.py'


def attributes(path:Path)->set[str]:
    """Top-level assigned/imported names and function definitions only."""
    tree=ast.parse(path.read_text())
    names=set()
    for node in tree.body:
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node,(ast.Assign,ast.AnnAssign)):
            targets=node.targets if isinstance(node,ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t,ast.Name):names.add(t.id)
        elif isinstance(node,(ast.Import,ast.ImportFrom)):
            for alias in node.names:
                names.add(alias.asname or alias.name.split('.')[0])
    return names


class ParentContract(unittest.TestCase):
    def test_immediate_parent_attributes(self):
        for name in ('SAMPLER_MIX','SAMPLE_MIX','HOME','MAX_RAM_DATA',
                     'MAX_RAM_FAST','MIN_FREE_APP','func','edit','once',
                     'validate_source','base','b63'):
            self.assertIn(name,attributes(PARENT),name)
    def test_ancestor_attributes(self):
        for name in ('NORMAL_LOOP','AUDIO_SERVICE','b62','b58','b59','b591'):
            self.assertIn(name,attributes(GRAND),name)
        self.assertIn('SEQ_TICK',attributes(GREAT))
        self.assertIn('fix_legacy_poly_caption',attributes(GREAT))
        for name in ('ALLOC_SIG','PRIOR_SIG'):
            self.assertIn(name,attributes(SIX),name)
    def test_builder_source_references(self):
        s=SCRIPT.read_text()
        self.assertIn('FM_RENDER=b.SAMPLER_MIX',s)
        self.assertIn('LOOP=b.b63.NORMAL_LOOP',s)
        self.assertIn('b.b63.b58.ALLOC_SIG',s)
        self.assertIn('b.b63.AUDIO_SERVICE',s)
        self.assertIn('app=b.b63.b63.fix_legacy_poly_caption(app)',s)
        for bad in ('b.FM_RENDER','b.NORMAL_LOOP','b.b58.ALLOC_SIG',
                    'b.AUDIO_SERVICE','b.b63.b62.fix_legacy_poly_caption'):
            self.assertNotIn(bad,s)
    def test_real_builder_import_on_complete_checkout(self):
        if not (HERE/'build_beta57.py').is_file():
            self.skipTest('incomplete reference checkout; Mac has full inherited build chain')
        proc=subprocess.run(
            [sys.executable,'-c',
             "import importlib.util,sys;from pathlib import Path;"
             "sys.path.insert(0,str(Path('hardware/ac791n/tools').resolve()));"
             "p=Path('hardware/ac791n/tools/build_beta64.py');"
             "s=importlib.util.spec_from_file_location('beta64_import_check',p);"
             "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);"
             "assert m.PRODUCT=='FM-1_971';"
             "assert m.FM_RENDER==m.b.SAMPLER_MIX;"
             "assert m.LOOP==m.b.b63.NORMAL_LOOP;"
             "assert callable(m.b.b63.b63.fix_legacy_poly_caption)"],
            cwd=ROOT,capture_output=True,text=True,timeout=90)
        self.assertEqual(proc.returncode,0,proc.stdout+'\n'+proc.stderr)

if __name__=='__main__':unittest.main()
