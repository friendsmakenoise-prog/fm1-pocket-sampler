"""B176 snapshot minsize: exact owner source + no functional/flash changes.

All snapshot C logic must reverse *byte-for-byte* to FM821 parent.
Source-only tests have no access to owner-linked Mac binary, so the real
PI32V2 native link and fixed 4KiB bank gap remain separate STOP gates.
"""
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import re
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta176_fm821_snapshot_cold_minsize_review as b176
import beta175_fm821_cold_project_minsize_review as b175
import beta171_fm821_restore_lease_size_review as b171
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base

PROJECT=ROOT/"hardware/ac791n/project"

@contextmanager
def configured():
    original170={k:getattr(b170,k) for k in (
        "CORE","USB06","NEW_ADAPTERS","MARK","DEST","SOURCE_NAME",
        "candidate_source","restore_original","included_core_guards")}
    original171={k:getattr(b171,k) for k in (
        "CORE","SHARED","USB06","NEW_ADAPTERS","MARK","DEST",
        "SOURCE_NAME","included_core_guards")}
    try:
        b176.configure()
        yield
    finally:
        for k,v in original171.items():setattr(b171,k,v)
        for k,v in original170.items():setattr(b170,k,v)

class B176SnapshotMinsizeTests(unittest.TestCase):
    def test_shadowed_snapshot_is_exact_original_without_annotations(self):
        with configured():
            b176.included_core_guards()
            before=(PROJECT/b176.ORIGINAL).read_text()
            after=(PROJECT/b176.SHADOW).read_text()
            self.assertEqual(after.count("__attribute__((minsize))"),17)
            self.assertEqual(
                after.replace("static __attribute__((minsize)) ","static "),
                before)
            for token in ("bb71d_validate_drum","bb71d_validate_sample",
                          "bb71_restore_snapshot","bb71_take_snapshot"):
                self.assertIn(token+"(",before)
                self.assertIn(token+"(",after)

    def test_source_lineage_restores_original_B164_FM821_includes(self):
        with configured():
            fixture=(
                '#include "beta126_drum_firmware.c"\n'
                '#include "beta101_abc_swap_service.c"\n'
                '#include "bk11k_firmware_service.c"\n'
                '#include "bbp2_compact.c"\n'
                '#include "bb71_project_format.c"\n'
                '#include "bb71_stage_d.c"\n'
                'if (!(b126_usb_service() || bk11j_usb_service())'
            )
            with (patch.object(b170,"PARENT_C_SHA",base.sha(fixture.encode())),
                  patch.object(b170,"guards",return_value=None)):
                proposed=b176.candidate_source(fixture)
                self.assertEqual(b176.restore_original(proposed),fixture)
                self.assertEqual(proposed.count('#include "'+b176.SHADOW+'"'),1)
                self.assertEqual(proposed.count('#include "beta175_bbp2_compact.c"'),1)
                self.assertEqual(proposed.count('#include "beta175_bb71_project_format.c"'),1)
                self.assertEqual(proposed.count('#include "beta174_restore_auth_service.c"'),1)

    def test_gate_is_original_and_no_hardware_or_firmware_path(self):
        self.assertEqual((b170.MIN_STATIC_RAM,b170.MIN_BANK_GAP),(3072,4096))
        code=(ROOT/"scripts/beta176_fm821_snapshot_cold_minsize_review.py").read_text()
        self.assertIn("b170.build(link=args.link_review)",code)
        executable=code.split("def configure():",1)[1]
        for forbidden in ("fw.rewrap(","M-UPGRADE(","flash_device(",
                          "mido.open_output(","ota_fwrite(","fl_erase("):
            self.assertNotIn(forbidden,executable)
        self.assertIn('"physical_writes":False',executable)
        self.assertIn('"fwsc_generated":False',executable)

    def test_no_nor_writer_audio_or_led_source_was_edited(self):
        modified=(PROJECT/b176.SHADOW).read_text()
        original=(PROJECT/b176.ORIGINAL).read_text()
        self.assertEqual(
            len(re.findall(r"(?m)^static __attribute__\(\(minsize\)\)",modified)),
            len(b176.FUNCTIONS))
        for forbidden in ("b126_flash_erase(","stagebi_erase_ram(",
                          "bb_fm_render(","bb145_timer5_irq(",
                          "bb903_render_strip("):
            self.assertNotIn(forbidden,modified)
        self.assertEqual(original.replace("bb71_restore_snapshot","snapshot"),
                         modified.replace("static __attribute__((minsize)) ","static ").replace(
                             "bb71_restore_snapshot","snapshot"))

if __name__=="__main__":
    unittest.main()
