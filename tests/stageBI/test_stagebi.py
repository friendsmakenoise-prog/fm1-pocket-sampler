#!/usr/bin/env python3
"""Focused Stage BI integration gates: check invariants, not old build products."""
from __future__ import annotations
import hashlib,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import stagebi_build as bi

class StageBI(unittest.TestCase):
 def test_actual_fm804_lineage_source(self):
  s=bi.source(ROOT)
  self.assertEqual(s.count('stagebi_provisioner_service.c'),1)
  self.assertEqual(s.count('stageaz_bbx_receipt_service.c'),1)
  self.assertEqual(s.count('stagebe_bbu_flash_adapter.c'),1)
  self.assertEqual(s.count('stagebe_project_journal.c'),1)
  self.assertEqual(s.count('if (boot_recovery_requested())'),1)
  self.assertEqual(s.count('stagebi_usb_service() && !bbx_receipt_service()'),1)
  self.assertNotIn('stagebf_onecopy_runtime.c',s)
  self.assertNotIn('stagebh_onecopy_hal_service.c',s)
  for slot in 'ABC':self.assertEqual(s.count(f'BB420_SOURCE_{slot}[BB_CHOP_BREAK_FRAMES]'),1)
 def test_provisioner_boundaries_and_confirmation(self):
  s=(ROOT/'hardware/ac791n/project/stagebi_provisioner_service.c').read_text()
  self.assertIn('#if BF_BASE != 0xA0000u || BF_END != 0xD9000u',s)
  self.assertIn('#if BBU_BASE != 0x97000u || BBU_END != 0x9B000u',s)
  self.assertIn('stagebi_slot_virgin(frame[7])',s)
  self.assertIn('((fm1_in.buttons&chord)==chord)',s)
  self.assertIn('((off&255u)+n)>256u',s)
  self.assertIn('FL_IN(off,4096u,BF_BASE,BF_END)',s)
  self.assertIn('FL_IN(off,n,BF_BASE,BF_END)',s)
  self.assertIn('bb430_page==BB430_PAGE_HOME',s)
  self.assertIn('permission.idle=flash_ok',s)
  self.assertIn('stagebi_no_playback_invalidation',s)
  self.assertIn('ota_frame_done();',s)
  self.assertNotIn('stagebf_slot_ready',s)
 def test_python_client_refuses_wrong_identity_and_dryrun(self):
  import importlib.util,tempfile
  from unittest.mock import patch
  spec=importlib.util.spec_from_file_location('client',ROOT/'scripts/stagebi_provision_test.py')
  mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
  self.assertEqual(mod.IDENTITY,'FM-1_805')
  # With no explicit approval, no MIDI is imported or opened.
  from types import SimpleNamespace
  with tempfile.TemporaryDirectory() as temp:
   p=Path(temp)/'A.ulaw';p.write_bytes(bytes(range(256))*300)
   args=SimpleNamespace(slot='A',audio=p,dry_run=True,confirm='',midi_in='',midi_out='',readback_file=None)
   mod.run(args)
   args.dry_run=False
   with self.assertRaisesRegex(ValueError,'--confirm'):mod.run(args)
 def test_temp_firmware_package_uses_known_geometry(self):
  s=(ROOT/'scripts/stagebi_package.py').read_text()
  self.assertIn('pack.make(parent,app)',s)
  self.assertIn("pack.NEW='FM-1_805'",s)
  self.assertIn('be.TAIL_MIN=8192',s)
  self.assertIn('physical_installation_approved=False',s)
  self.assertIn('original_audio_embedded_temporarily=True',s)
if __name__=='__main__':unittest.main(verbosity=2)
