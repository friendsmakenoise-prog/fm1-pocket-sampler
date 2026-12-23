"""B313 portable CI: validate the real native probe C compiles fail-closed."""
from __future__ import annotations
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta313_native_timer_pretrial_review as b313

def host_probe_source_for_platform(native_source: str, platform: str) -> str:
    """Adapt only the HOST test fixture; never alter the JieLi target source.

    The five B313 variables need GNU ELF .b313_diag on the target, but Apple
    clang compiles Mach-O and requires a __SEGMENT,__section pair. In this
    host-only C behavioural harness, the link layout is irrelevant: remove
    ONLY the five ELF section selectors on macOS, retaining aligned(4), used
    and the exact native C code. A dedicated native-link gate still checks
    the .b313_diag section, 20-byte payload, mailbox and 20-byte ABI.
    """
    marker = 'section(".b313_diag"),'
    if native_source.count(marker) != 5:
        raise ValueError("STOP B313 HOST: expected exactly five native ELF diagnostic section attributes")
    if platform == "darwin":
        return native_source.replace(marker, "")
    return native_source


class NativeProbePretrial(unittest.TestCase):
    def test_zero_calibration_always_denies_extra_voice(self):
        c=b313.TARGET_APPEND
        self.assertIn("v.next_voice_wcet_ticks=0u;",c)
        self.assertIn("v.join_reserve_ticks=0u;",c)
        self.assertIn("b312_probe_can_add_voice(&v)",c)
        self.assertIn("v.published_sequence_inverse=M.seq_inv",c)
        self.assertIn("v.ack=M.ack",c)
        self.assertIn("v.now=TIMER",c)
        self.assertNotRegex(c,r"\bM\.(?:seq|seq_inv|ack|bad)\s*=[^=]")
        self.assertIn("if(sent)b313_voice_begin();",b313.HEAD_NEW)
        self.assertIn("if(sent)b313_voice_end();",b313.HEAD_NEW)
        self.assertEqual(b313.OUTPUT.endswith("REVIEW_ONLY.zip"),True)

    def test_target_c_probe_and_timer_code_compiles_without_sdk(self):
        cc=shutil.which("cc")
        if cc is None:self.skipTest("No host compiler")
        source=r'''
#include <assert.h>
#include <stdint.h>
static volatile uint32_t sample_timer=1000u;
#define TIMER sample_timer
#define SYNC() do {} while(0)
typedef struct { volatile uint32_t seq,seq_inv,ack,bad; } fake_mailbox;
static fake_mailbox mailbox={1u,~1u,0u,0u};
#define M mailbox
static uint32_t job_start=0u,half_start=0u;
static uint32_t enabled=1u,failed=0u,inflight=1u,sequence=1u;
''' + host_probe_source_for_platform(b313.TARGET_APPEND,sys.platform) + r'''
int main(void){
    b313_voice_begin();
    sample_timer=1055u;
    b313_voice_end();
    assert(b313_voice_count==1u && b313_peak_voice_ticks==55u);
    b313_voice_begin();
    sample_timer=1122u;
    b313_voice_end();
    assert(b313_voice_count==2u && b313_peak_voice_ticks==67u);
    assert(b313_last_voice_ticks==67u);
    assert(b312_probe_pending()==0);
    assert(b313_probe_count==1u);
    assert(M.seq==1u && M.ack==0u && M.bad==0u);
    M.ack=1u;assert(b312_probe_pending()==0);
    M.ack=0u;M.seq_inv=0u;assert(b312_probe_pending()==0);
    M.seq_inv=~1u;
    sample_timer=24000u;assert(b312_probe_pending()==0);
    sample_timer=120000u;assert(b312_probe_pending()==0);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            f=p/"probe.c";exe=p/"probe"
            f.write_text(source)
            c=subprocess.run([cc,"-std=c11","-O2","-Wall","-Wextra","-Werror",
                 "-fsanitize=undefined","-fno-sanitize-recover=all",
                 "-I",str(ROOT/"hardware/ac791n/review/b312"),
                 str(f),"-o",str(exe)],
                 capture_output=True,text=True,timeout=60)
            self.assertEqual(c.returncode,0,c.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=60)
            self.assertEqual(run.returncode,0,run.stderr)

    def test_host_macho_fixture_is_portable_and_target_elf_unchanged(self):
        target = b313.TARGET_APPEND
        marker = 'section(".b313_diag"),'
        self.assertEqual(target.count(marker), 5)
        self.assertEqual(host_probe_source_for_platform(target,"linux"),target)
        self.assertEqual(host_probe_source_for_platform(target,"win32"),target)
        host = host_probe_source_for_platform(target,"darwin")
        self.assertNotIn(marker,host)
        self.assertEqual(host.count('aligned(4),used'),5)
        self.assertEqual(host.replace('aligned(4),used','section(".b313_diag"),aligned(4),used'),target)
        for name in ("b313_peak_voice_ticks","b313_last_voice_ticks",
                     "b313_voice_count","b313_probe_count","b313_start_tick"):
            self.assertIn(name+" __attribute__(",host)
        self.assertIn("v.next_voice_wcet_ticks=0u",host)
        self.assertIn("v.join_reserve_ticks=0u",host)
        self.assertIn("b312_probe_can_add_voice(&v)",host)
        with self.assertRaisesRegex(ValueError,"exactly five"):
            host_probe_source_for_platform(target.replace(marker,"",1),"darwin")

    def test_native_elf_probe_section_is_exactly_20_bytes_on_linux(self):
        """GNU ELF instrumentation stays isolated; macOS host removes it only."""
        if not sys.platform.startswith("linux"):
            self.skipTest("GNU ELF section inspection runs on Linux CI")
        cc=shutil.which("cc")
        objdump=shutil.which("objdump")
        nm=shutil.which("nm")
        if not (cc and objdump and nm):
            self.skipTest("Native ELF inspection tools unavailable")
        prelude=r"""
#include <stdint.h>
static volatile uint32_t sample_timer=1000u;
#define TIMER sample_timer
#define SYNC() do {} while(0)
typedef struct { volatile uint32_t seq,seq_inv,ack,bad; } mailbox_t;
static mailbox_t fake={1u,~1u,0u,0u};
#define M fake
static uint32_t job_start=0u,half_start=0u;
static uint32_t enabled=1u,failed=0u,inflight=1u,sequence=1u;
"""
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            src=p/"native_elf_probe.c"
            obj=p/"native_elf_probe.o"
            src.write_text(prelude+b313.TARGET_APPEND)
            build=subprocess.run([cc,"-std=c11","-O2","-Wall","-Wextra",
                "-Werror","-fno-common","-c","-I",
                str(ROOT/"hardware/ac791n/review/b312"),
                str(src),"-o",str(obj)],
                capture_output=True,text=True,timeout=60)
            self.assertEqual(build.returncode,0,build.stderr)
            section=subprocess.run([objdump,"-h",str(obj)],
                capture_output=True,text=True,timeout=60)
            self.assertEqual(section.returncode,0,section.stderr)
            matches=re.findall(r"^\\s*\\d+\\s+\\.b313_diag\\s+([0-9a-fA-F]+)\\s",
                               section.stdout,re.M)
            self.assertEqual(len(matches),1,section.stdout)
            self.assertEqual(int(matches[0],16),20,section.stdout)
            symbols=subprocess.run([nm,"-S",str(obj)],
                capture_output=True,text=True,timeout=60)
            self.assertEqual(symbols.returncode,0,symbols.stderr)
            for name in ("b313_peak_voice_ticks","b313_last_voice_ticks",
                         "b313_voice_count","b313_probe_count","b313_start_tick"):
                self.assertRegex(symbols.stdout,r"\\b"+name+r"\\b")

    def test_regenerate_exact_fm812_bass_validator_without_b242_tree(self):
        """The original FM812 generator restores only the required include."""
        import hashlib
        import beta123_fm812_with_bass as b123
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)
            (out/"main_b300.c").write_text(
                '#include "Beta123_BK11B_DX7_BASS_VALIDATOR.c"\\n')
            proof=b313.stage_exact_bass_validator(out)
            v=out/b123.INCLUDE
            self.assertEqual(proof,hashlib.sha256(v.read_bytes()).hexdigest())
            self.assertIn("b123_tail_check",v.read_text())
            self.assertIn("bk11b_bank_validate",v.read_text())
            self.assertTrue(v.is_file())
            with self.assertRaisesRegex(ValueError,"pre-existing B313 validator"):
                b313.stage_exact_bass_validator(out)

    def test_regenerate_exact_b242_sampler_mode_codec(self):
        """Use B207's SHA-pinned codec and B242's original preview change."""
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)
            (out/"main_b300.c").write_text(
                '#include "beta207_bb71_stage_d_modes.c"\\n')
            proof=b313.stage_exact_sampler_mode_codec(out)
            generated=out/"beta207_bb71_stage_d_modes.c"
            self.assertTrue(generated.is_file())
            self.assertEqual(proof,hashlib.sha256(generated.read_bytes()).hexdigest())
            self.assertIn("bb237_reset();",generated.read_text())
            with self.assertRaisesRegex(ValueError,"pre-existing B313 sampler-mode codec"):
                b313.stage_exact_sampler_mode_codec(out)

    def test_mailbox_lines_remain_exactly_aligned_with_postlink_instrumentation(self):
        import hashlib
        decl=b313.TARGET_APPEND
        for name in ("b313_peak_voice_ticks","b313_last_voice_ticks",
                     "b313_voice_count","b313_probe_count","b313_start_tick"):
            self.assertIn(name+' __attribute__((section(".b313_diag"),aligned(4),used))',decl)
        # B313's diagnostics must not appear in the legacy COMMON prefix.
        self.assertEqual(decl.count('section(".b313_diag")'),5)
        self.assertNotIn('section(".bss.b313_diag")',decl)
        # Probe the exact rewrite on a fixture with an authentic B307 BSS tail.
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            ld=p/"B252_review.ld"
            original=(
                "MEMORY {RAM (rwx): ORIGIN = 0x01c08000, LENGTH = 96K}\\n"
                "SECTIONS {\\n"
                "  .bss (NOLOAD): {\\n"
                "        *(.sbss*)\\n"
                "        . = ALIGN(4);\\n"
                "        _bss_end = .;\\n"
                "  } > RAM\\n"
                "}\\n")
            # The real function must reject ad-hoc/newer linker scripts.
            ld.write_text(original)
            with self.assertRaisesRegex(ValueError,"original linker SHA drift"):
                b313.stage_timer_diag_linker(p)
        src=(ROOT/"scripts/beta313_native_timer_pretrial_review.py").read_text()
        self.assertIn("mailbox%64==0",src)
        self.assertIn("mailbox==0x01c1db40",src)
        self.assertIn("stack==mailbox+128",src)
        self.assertIn("link_addr==0x01c1e8f8",src)
        self.assertIn("free==5856",src)
        self.assertIn("linker BSS slice anchor drift",src)

    def test_b313_does_not_modify_device_firmware_or_companion(self):
        c=(ROOT/"scripts/beta313_native_timer_pretrial_review.py").read_text()
        self.assertNotIn("fwsc",b313.OUTPUT.lower())
        self.assertIn('"firmware_generated":False',c)
        self.assertIn('"flash_approved":False',c)
        self.assertIn("b308.emulator_pass(",c)
        self.assertIn('b307.hook_sites(',c)
        self.assertIn('b307.prior.write_ld(',c)
        self.assertIn("B288 authentic native source acceptance",c)
        self.assertIn("B288 source is NOT the actual B307 native transport object",c)

if __name__=="__main__":
    unittest.main()
