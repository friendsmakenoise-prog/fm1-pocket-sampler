"""FM813 BBD1 app-tail feasibility and ROM-fallback safety tests.

All tests are OFFLINE; none build, flash, send MIDI or touch device NOR.
The UFW/JLFS signed package integration itself requires the exact owner
FM812 firmware and native JieLi linked ELF on the Mac; not simulated here.
"""
from __future__ import annotations
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"companion"))
sys.path.insert(0,str(ROOT/"scripts"))
import bboy_beta124_drum_bank as drums
import stageaz_fwsc as fw

path=ROOT/"scripts/beta124_fm813_readonly_drum_bridge.py"
spec=importlib.util.spec_from_file_location("b124_fm813_bridge",path)
bridge=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=bridge
spec.loader.exec_module(bridge)

class FM813AppBridge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kit=drums.Kit([bytes([i+1])*n for i,n in enumerate(drums.ORIGINAL_LENGTHS)])
        cls.bank=drums.image_from_kit(cls.kit)
    def linked(self,n=400):
        assert n%4==0 and n>=4+len(bridge.BRIDGE_MARK)+16
        raw=bytes.fromhex("04818000")+b"FM-1_994"+bridge.BRIDGE_MARK+b"FM-1_994"
        return raw.ljust(n,b"\x11")

    def test_app_tail_exactly_fits_original_jlfs_file(self):
        be, bank=bridge.boundaries()
        self.assertEqual((bridge.APP_START,bridge.APP_END),(0x4120,0x920dc))
        self.assertEqual((bridge.BBD1_BASE,bridge.BBD1_END),(0x5a000,0x92000))
        self.assertEqual(bridge.MAX_LINKED,343776)
        self.assertEqual(bridge.BBD1_BASE-bridge.APP_START,351968)
        self.assertEqual(bridge.BBD1_END-bridge.BBD1_BASE,drums.TOTAL_BYTES)
        self.assertEqual(bridge.APP_END-bridge.BBD1_END,220)
        self.assertEqual(be.APP_LEN,581564)
        self.assertEqual(bank.TOTAL_BYTES,229376)

    def test_app_layout_preserves_exact_bank_and_ff_padding(self):
        original=self.linked()
        app=bridge.layout_app_image(original,self.bank)
        self.assertEqual(len(app),581564)
        pre=bridge.BBD1_BASE-bridge.APP_START
        self.assertEqual(app[:len(original)],
                         original.replace(b"FM-1_994",b"FM-1_813"))
        self.assertEqual(app[len(original):pre],b"\xff"*(pre-len(original)))
        self.assertEqual(app[pre:pre+len(self.bank)],self.bank)
        self.assertEqual(app[pre+len(self.bank):],b"\xff"*220)
        self.assertEqual(len(drums.inspect_image(app[pre:pre+len(self.bank)])["pads"]),16)

    def test_exact_native_link_reserve_and_sixteen_rom_sounds(self):
        for n in (338992,bridge.MAX_LINKED):
            app=bridge.layout_app_image(self.linked(n),self.bank)
            gap=bridge.BBD1_BASE-bridge.APP_START-n
            self.assertGreaterEqual(gap,8192)
            self.assertEqual(len(app),581564)
        with self.assertRaisesRegex(bridge.Stop,"overlaps"):
            bridge.layout_app_image(self.linked(bridge.MAX_LINKED+4),self.bank)

    def test_image_errors_dont_pretend_to_be_approved_flash(self):
        corrupt=bytearray(self.bank);corrupt[8192]^=1
        with self.assertRaises(drums.DrumError):
            bridge.layout_app_image(self.linked(),bytes(corrupt))
        with self.assertRaisesRegex(bridge.Stop,"identity"):
            bridge.layout_app_image(self.linked().replace(b"FM-1_994",b"FM-1_813"),self.bank)
        with self.assertRaisesRegex(bridge.Stop,"read-only bridge"):
            bridge.layout_app_image(self.linked().replace(bridge.BRIDGE_MARK,b"X"*len(bridge.BRIDGE_MARK)),self.bank)

    def test_review_package_metrics_have_exact_tail_and_full_build_margins(self):
        # This exercises the report-construction path that previously raised
        # NameError: free_after_bbd1 must NOT refer to a local of
        # layout_app_image(), only the documented fixed JLFS addresses.
        linked=self.linked(340128)
        app=bridge.layout_app_image(linked,self.bank)
        expected_tail=bridge.APP_END-bridge.BBD1_END
        self.assertEqual(app[-expected_tail:],b"\xff"*expected_tail)
        report=bridge.package_review_metrics(
            b"FM812 parent bytes",b"FM813 review bytes",linked,self.bank)
        self.assertEqual(report["linked_bytes"],340128)
        self.assertEqual(report["free_before_bbd1"],11840)
        self.assertEqual(report["free_after_bbd1"],220)
        self.assertEqual(report["reserved_link_margin"],8192)
        self.assertEqual(report["drum_bank_bytes"],229376)
        self.assertEqual(report["drum_bank_base"],"0x5a000")
        self.assertEqual(report["drum_bank_end_exclusive"],"0x92000")
        self.assertFalse(report["flash_approved"])
        self.assertFalse(report["runtime_drum_write_enabled"])
        self.assertFalse(report["device_access"])
        self.assertTrue(report["fallback_rom_drums_retained"])
        self.assertEqual(report["drum_bank_sha256"],bridge.sha(self.bank))
        with self.assertRaisesRegex(bridge.Stop,"invalid linked"):
            bridge.package_review_metrics(b"parent",b"fw",
                                         self.linked(bridge.MAX_LINKED+4),
                                         self.bank)
        with self.assertRaisesRegex(bridge.Stop,"drum image length"):
            bridge.package_review_metrics(b"parent",b"fw",linked,
                                         self.bank[:-1])

    def test_any_one_pad_change_requires_a_new_app_jlfs_crc(self):
        app=bridge.layout_app_image(self.linked(),self.bank)
        altered=bytearray(app)
        # Mutate first drum byte in app image: the existing app CRC16 changes.
        i=bridge.BBD1_BASE-bridge.APP_START+8192
        altered[i]^=1
        self.assertNotEqual(fw.crc(app),fw.crc(bytes(altered)))
        self.assertFalse(hasattr(bridge,"flash_to_device"))
        self.assertFalse(hasattr(bridge,"write_nor"))

    def test_patch_preserves_rom_fallback_and_all_original_16_arrays(self):
        ref=(ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text()
        # FM807-FM812 use one *guarded, one-line* startup service,
        # not an isolated bk9_check_slots_before_audio() line. Make the
        # test fixture reproduce the actual inherited boot hook.
        recovery="    if (boot_recovery_requested())\n        recovery_loop();"
        guard="    if (flash_ok) { fl_plain_window_init(); bk9_check_slots_before_audio(); }"
        self.assertEqual(ref.count(recovery),1)
        ref=ref.replace(recovery,recovery+"\n\n"+guard,1)
        # Add the real FM812 feature markers without faking a second boot
        # path: the only pre-audio call is in fm1_cstart().
        ref+=(
            '\nvoid test_services(void){\n'
            '    bk11k_boot_mount();\n'
            '    b123_sync_bass_labels();\n'
            '    bk11j_usb_service();\n'
            '}\n'
            '#include "beta101_abc_swap_service.c"\n'
            '#include "stagebe_bbu_flash_adapter.c"\n')
        edited=bridge.transform(ref)
        self.assertNotIn(guard,edited)
        start=edited.split("void fm1_cstart(void)",1)[1]
        self.assertLess(start.index("if (boot_recovery_requested())"),
                        start.index("if (flash_ok) {"))
        self.assertLess(start.index("fl_plain_window_init();"),
                        start.index("bk9_check_slots_before_audio();"))
        self.assertLess(start.index("bk9_check_slots_before_audio();"),
                        start.index("b124_drum_boot_mount();"))
        self.assertLess(start.index("b124_drum_boot_mount();"),
                        start.index("bb_audio_init();"))
        self.assertEqual(edited.count('#include "beta124_app_drum_bridge.c"'),1)
        self.assertEqual(edited.count("b124_drum_boot_mount();"),1)
        for name in drums.SOURCE_SYMBOLS:
            marker="static const uint8_t "+name+"["
            a=ref.index(marker);b=edited.index(marker)
            self.assertEqual(ref[a:ref.index("};",a)+2],
                             edited[b:edited.index("};",b)+2])
        self.assertIn("static const uint8_t *BB_SAMPLE_DATA",edited)
        self.assertIn("static uint32_t BB_SAMPLE_LENGTH",edited)
        self.assertIn("static const uint32_t BB53_DRUM_RATE",edited)
        self.assertEqual(edited.count("bb_sample_mix_one("),ref.count("bb_sample_mix_one("))
        self.assertIn("bb52_init(void)",edited)

    def test_guarded_boot_hook_fails_closed_on_drift_or_duplication(self):
        ref=(ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text()
        recovery="    if (boot_recovery_requested())\n        recovery_loop();"
        guard="    if (flash_ok) { fl_plain_window_init(); bk9_check_slots_before_audio(); }"
        self.assertEqual(ref.count(recovery),1)
        # Unlike the original broken fixture, we must test both a
        # valid FM812 one-line guard and bad variants of that exact call.
        ref=ref.replace(recovery,recovery+"\n\n"+guard,1)
        ref+='\n/* bk11k_boot_mount(); b123_sync_bass_labels(); '
        ref+='bk11j_usb_service() beta101_abc_swap_service.c '
        ref+='stagebe_bbu_flash_adapter.c */\n'
        self.assertEqual(bridge.transform(ref).count("b124_drum_boot_mount();"),1)
        with self.assertRaisesRegex(bridge.Stop,"guarded pre-audio"):
            bridge.transform(ref.replace(guard,"    bk9_check_slots_before_audio();"))
        with self.assertRaisesRegex(bridge.Stop,"guarded pre-audio"):
            bridge.transform(ref.replace(guard,guard+"\n"+guard,1))
        with self.assertRaisesRegex(bridge.Stop,"mount not guarded"):
            bridge.transform(ref.replace(recovery+"\n\n"+guard,
                                         guard+"\n\n"+recovery,1))

    def test_c_bridge_contains_no_nor_write(self):
        c=(ROOT/"hardware/ac791n/project/beta124_app_drum_bridge.c").read_text()
        self.assertIn("#include \"beta124_drum_image.c\"",c)
        self.assertIn("b124_drum_validate",c)
        self.assertIn("if(!flash_ok)return",c)
        self.assertIn("return 0u",c)
        self.assertNotIn("fl_erase",c)
        self.assertNotIn("fl_prog",c)
        self.assertNotIn("ota_wire_send",c)
        self.assertNotIn("mido",c)

if __name__=="__main__":unittest.main()
