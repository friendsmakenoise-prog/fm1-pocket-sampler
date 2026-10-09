"""Beta 4.7.1 FIX2 protects the uploader package identity contract."""
import ast
import pathlib
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
BUILDER=ROOT/'hardware/ac791n/tools/build_beta471.py'
LAUNCHER=ROOT/'scripts/build-hardware-beta471-macos.sh'

class UploaderIdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=BUILDER.read_text()
        cls.tree=ast.parse(cls.source)
        cls.constants={t.id: n.value.value for n in cls.tree.body
                       if isinstance(n,ast.Assign)
                       for t in n.targets if isinstance(t,ast.Name)
                       if isinstance(n.value,ast.Constant)}
    def test_outer_product_is_exactly_eight_ascii_bytes(self):
        p=self.constants['PRODUCT']
        self.assertEqual(p, 'FM-1_948')
        self.assertEqual(len(p.encode('ascii')),8)
        self.assertIn("len(PRODUCT.encode('ascii')) != 8",self.source)
    def test_embedded_471_source_identity_unchanged(self):
        self.assertIn("'FM-1_9471'",self.source)
        self.assertIn('FM RETRIGGER 9471',self.source)
        self.assertIn("b'FM-1_9471'",self.source)
    def test_one_firmware_filename_from_builder_and_shell(self):
        name='FM1_BBoy_Hardware_Beta471.fwsc'
        self.assertIn("out=base.BUILD/'"+name+"'",self.source)
        self.assertIn(name,LAUNCHER.read_text())
        self.assertNotIn('_8CHAR.fwsc',self.source)
    def test_report_identifies_package(self):
        self.assertIn("f'Identity: {PRODUCT}'",self.source)
        self.assertIn('Embedded synth build: Beta 4.7.1',self.source)

if __name__=='__main__': unittest.main()
