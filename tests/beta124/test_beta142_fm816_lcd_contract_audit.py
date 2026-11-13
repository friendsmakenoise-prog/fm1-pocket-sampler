"""Independent B142 LED/LCD native review provenance gates. No device access."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta142_fm816_lcd_contract_audit as audit


LCD_FIXTURE="""/* synthetic local pinned HAL contract, not manufacturer C */
static void lcd_blit(uint32_t x, uint32_t y, uint32_t w, uint32_t h, const uint16_t *px)
{
    lcd_window(x, y, x + w - 1u, y + h - 1u);
    lcd_data(px, w * h * 2u);
}
static void lcd_window(unsigned x,unsigned y,unsigned x1,unsigned y1)
{
    lcd_sync();
    lcd_cmd(0x2A);
    lcd_cmd(0x2B);
    lcd_cmd(0x2C);
}
static void lcd_data(uint16_t *p,unsigned n)
{
    lcd_busy = 1;
}
"""
HAL_FIXTURE="""#define FM1_LCD_SPI_CON (*(volatile uint32_t *)0x11D00u)
#define FM1_LCD_SPI_CNT (*(volatile uint32_t *)0x11D10u)
"""
B141_SRC_FIXTURE="""static void ui(void)
{
    bb141_home_transport_dirty();
    bb141_home_transport_dirty();
    bb141_pack_strip(buf,bb141_prepared_x,bb141_prepared_w);
    bb141_full_physical((uint16_t)bit);
}
"""


def exact_report(source,linked):
    return {
        "firmware_identity":"FM-1_816",
        "stage":"BETA141-NARROW-HOME",
        "status":"MAC JIELI LINK PASS; NARROW HOME REVIEW ONLY; NOT FLASH APPROVED",
        "parent_beta138_native_sha256":audit.PARENT_HASH,
        "baseline_fm816_native_sha256":audit.FM816_HASH,
        "source_sha256":hashlib.sha256(source).hexdigest(),
        "native_sha256":hashlib.sha256(linked).hexdigest(),
        "lcd_double_buffer_bytes":15360,
        "lcd_band_rows":16,
        "protected_functions_byte_exact":15,
        "native_app_bytes":345184,
        "linked_static_ram_free":11152,
        "app_to_BBD1_gap_bytes":6784,
        "delta_app_vs_beta138":400,
        "delta_free_ram_vs_beta138":-32,
        "double_buffered":True,
        "flash_approved":False,
        "device_access":False,
        "physical_writes":False,
        "full_width_fallback":"every ordinary redraw including waveforms and sequencers",
        "narrow_event":"HOME START/STOP ONLY: x184..239, y0..31",
        "elf_sections":{".text":335328,".ram_text":9500,
                        ".data":356,".bss":86784},
    }


class LCDPinnedHALAudit(unittest.TestCase):
    def test_synthetic_pinned_driver_passes_with_correct_exact_blob_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            sloop=root/"hardware/ac791n/.deps/sloop-fm1"
            driver=sloop/"firmware/src/lcd.c"
            hal=sloop/"firmware/hal/fm1_lcd_hw.h"
            driver.parent.mkdir(parents=True)
            hal.parent.mkdir(parents=True)
            driver.write_text(LCD_FIXTURE)
            hal.write_text(HAL_FIXTURE)
            with patch.object(audit,"DRIVER_BLOB",audit.blob_sha1(LCD_FIXTURE.encode())),\
                 patch.object(audit,"HAL_BLOB",audit.blob_sha1(HAL_FIXTURE.encode())):
                data=audit.verify_lcd_contract(root,git_head=audit.PIN)
                self.assertTrue(data["rectangle_window_x_supported"])
                self.assertTrue(data["dma_bytes_equal_width_times_height_times_two"])
                with self.assertRaisesRegex(audit.Stop,"Sloop commit"):
                    audit.verify_lcd_contract(root,git_head="bad")
                driver.write_text(LCD_FIXTURE.replace("w * h * 2u","240 * h * 2u"))
                with self.assertRaisesRegex(audit.Stop,"content differs"):
                    audit.verify_lcd_contract(root,git_head=audit.PIN)

    def test_provenance_pin_and_link_report_match_real_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            src=B141_SRC_FIXTURE.encode()
            # Real approximate-sized synthetic program with required markers.
            native=b"FM-1_994"+b"\0"*99+b"FM-1_994"+b"\xff"*(345184-115)
            self.assertEqual(len(native),345184)
            (out/audit.SOURCE).write_bytes(src)
            (out/audit.NATIVE).write_bytes(native)
            (out/audit.ELF).write_bytes(b"\x7fELFfake synthetic linked image")
            report=exact_report(src,native)
            with patch.object(audit,"B141_NATIVE_HASH",report["native_sha256"]),\
                 patch.object(audit,"B141_SOURCE_HASH",report["source_sha256"]):
                data=audit.verify_link_report(report,out)
                self.assertEqual(data["delta_native_vs_beta138"],400)
                self.assertEqual(data["delta_free_static_ram_vs_beta138"],-32)
                self.assertTrue(data["actual_C_and_BIN_sha256_match_report"])
                bad=dict(report,device_access=True)
                with self.assertRaisesRegex(audit.Stop,"device"):
                    audit.verify_link_report(bad,out)
                bad=dict(report,linked_static_ram_free=100)
                with self.assertRaisesRegex(audit.Stop,"field drift"):
                    audit.verify_link_report(bad,out)
                (out/audit.NATIVE).write_bytes(native[:300])
                with self.assertRaisesRegex(audit.Stop,"SHA-256 mismatch"):
                    audit.verify_link_report(report,out)
            with self.assertRaisesRegex(audit.Stop,"fingerprint"):
                audit.verify_link_report(report,out)

    def test_no_image_approval_or_hardware_calls_added(self):
        code=(ROOT/"scripts/beta142_fm816_lcd_contract_audit.py").read_text()
        for prohibited in ("mido.open_output(", "ota_fwrite(",
                           "nor_write(", "stagebk9_factory_free.actual_link(",
                           "M-UPGRADE("):
            self.assertNotIn(prohibited,code)
        self.assertIn("git\",\"-C\",str(deps),\"rev-parse\",\"HEAD\"",code)
        self.assertIn("static void lcd_blit(",code)
        self.assertIn("parent_beta138_native_sha256",code)
        self.assertIn("file_sha256(candidate)==report[field]",code)

if __name__=="__main__":
    unittest.main()
