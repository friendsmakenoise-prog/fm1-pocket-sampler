"""B192 pure splice regression: no physical device."""
from pathlib import Path
import sys,unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta192_fm823_project_repair_package as b
import test_beta183_provisioning_rehearsal as f
class RepairPackage(unittest.TestCase):
    def test_splice_preserves_custom_bank_and_boot(self):
        f.ProvisioningTests.setUpClass()
        p=b.p
        original=p.splice(f.ProvisioningTests.plain,f.code(),f.ProvisioningTests.bank)
        fixed=b.splice(original,f.code(8192))
        self.assertEqual(fixed[p.BANK:],original[p.BANK:])
        self.assertEqual(fixed[:0x4000],original[:0x4000])
        self.assertEqual(fixed[p.APP:p.APP+8192].replace(b"FM-1_823",p.PLACE),f.code(8192))
        self.assertEqual(fixed[p.APP+8192:p.BANK],b"\xff"*(p.BANK-p.APP-8192))
        p.layout(fixed)
    def test_wrong_identity_refused(self):
        f.ProvisioningTests.setUpClass()
        with self.assertRaises(RuntimeError):
            b.splice(f.ProvisioningTests.plain,f.code().replace(b.p.PLACE,b"FM-1_823"))
if __name__=="__main__":unittest.main()
