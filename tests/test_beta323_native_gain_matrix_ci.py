"""B323 native matrix selection/reporting preflight, no device or SDK needed."""
from __future__ import annotations
import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta313_native_timer_pretrial_review as b313
import beta308_two_voice_emulator_compare as b308
import beta322_chop_channel_gain_source_review as b322
import beta323_native_gain_matrix_emulator_pretrial_review as b323

class B323Matrix(unittest.TestCase):
    def test_original_328_byte_106_pi32_instruction_mixer_and_source_bounds(self):
        self.assertEqual(b323.B313_MIX_BYTES,328)
        self.assertEqual(b323.B313_MIX_OPS,106)
        self.assertEqual(b322.MAX_RENDER_ABS,8388352)
        self.assertEqual(b322.MAX_PRODUCT,2139029760)
        self.assertEqual(len(b322.VARIANTS),4)
        self.assertEqual(b323.B313_SHA,
             "80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32")
        self.assertEqual(b323.B313_ELF_SHA,
             "78068c3a0225ba53da98821c29b93b6fedec51aacd9d4f84e54576b4e0524fe6")
        self.assertTrue(b323.OUTPUT.endswith("REVIEW_ONLY.zip"))
        self.assertNotIn(".fwsc",b323.OUTPUT)
        c=(ROOT/"scripts/beta323_native_gain_matrix_emulator_pretrial_review.py").read_text()
        for phrase in ("old_native(stage,original,prereq)",
                       "b322.patch(main,label)",
                       'stage/"B323_variant_native_meta.json"',
                       "b313.emulate=emulator_wrapper",
                       "b313.native_review=native_matrix",
                       "b308.compare(old,new)",
                       '"words"]["first_failure"]',
                       "firmware_generated=False",
                       "flash_approved=False",
                       "device_access=False",
                       "hardware_deadlines_measured=False" ):
            if phrase=="hardware_deadlines_measured=False":
                self.assertIn("actual_device_timer_measured=False",c)
            else:self.assertIn(phrase,c)

    def test_select_only_existing_native_improvement_and_fail_closed(self):
        base={"original_mixer_bytes":328,"original_mixer_instructions":106}
        cases=[
            dict(name="signed32",compiled=True,mixer_text_bytes=330,
                 mixer_disasm_instructions=108,native_parent_bytes=182400),
            dict(name="signed32_fast100",compiled=True,mixer_text_bytes=300,
                 mixer_disasm_instructions=101,native_parent_bytes=182370),
            dict(name="signed64_fast100",compiled=True,mixer_text_bytes=310,
                 mixer_disasm_instructions=102,native_parent_bytes=182380),
            dict(name="signed32_fast100_zero",compiled=False)
        ]
        self.assertEqual(b323.choose(cases,base)["name"],"signed32_fast100")
        self.assertIsNone(b323.choose(cases[:1],base))
        self.assertIsNone(b323.choose([dict(name="signed32",compiled=False)],base))
        self.assertIsNone(b323.choose([],base))

    @staticmethod
    def fake_case(name:str)->dict:
        keys=("audio_hash","voice_hash","drum_voice_hash",
              "drum_gain_hash","nonzero")
        words={key:i+10 for i,key in enumerate(keys)}
        words["first_failure"]=6 if name=="parallel_digest_fault" else 0
        return dict(name=name,words=words,case_pass=True,
                    returncode=0,trace_budget_exhausted=False)
    def test_nine_case_nested_digest_fault_receipt_and_field_corruption_rejected(self):
        names=[name for _,name in b308.harness.CASES]
        self.assertEqual(len(names),9)
        rows=[self.fake_case(name) for name in names]
        reference=dict(cases=rows)
        with tempfile.TemporaryDirectory(prefix="b323-fake-emu-") as td:
            p=Path(td)
            inner=io.BytesIO()
            with zipfile.ZipFile(inner,"w") as z:
                z.writestr("receipt.json",json.dumps(reference))
            with zipfile.ZipFile(p/"original.zip","w") as z:
                z.writestr("B313_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip",
                           inner.getvalue())
            with zipfile.ZipFile(p/"new.zip","w") as z:
                z.writestr("receipt.json",json.dumps(reference))
            accepted=b323.check_nine_against_b313(
                         p/"original.zip",p/"new.zip",p)
            self.assertEqual(accepted["b323_musical_hash_fields_match_B313"],45)
            self.assertEqual(accepted["digest_fault_first_failure"],6)
            self.assertTrue((p/"B323_DIRECT_B313_45_FIELD_MUSICAL_PARITY.json").is_file())
            bad=json.loads(json.dumps(reference))
            bad["cases"][0]["words"]["audio_hash"]+=1
            with zipfile.ZipFile(p/"new.zip","w") as z:
                z.writestr("receipt.json",json.dumps(bad))
            with self.assertRaisesRegex(ValueError,"audio_hash"):
                b323.check_nine_against_b313(p/"original.zip",p/"new.zip",p)

    def test_owner_original_native_mixer_if_exact_archive_available(self):
        p=Path("/mnt/data")/b323.B313_NAME
        if not p.is_file():
            p=ROOT/"hardware/ac791n/build"/b323.B313_NAME
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=b323.B313_SHA:
            self.skipTest("SHA-pinned owner B313 ELF ZIP absent in generic CI")
        base=b323.baseline(p)
        self.assertEqual(base["original_mixer_bytes"],328)
        self.assertEqual(base["original_mixer_instructions"],106)
        with zipfile.ZipFile(p) as z:
            original=z.read("main_b300.c")
        for name in b322.VARIANTS:
            altered=b322.patch(original,name)
            self.assertIn(b"bb_chop_mix_one(",altered)
            self.assertEqual(altered.count(b"bb53_gain_i32("),3)

if __name__=="__main__":unittest.main()
