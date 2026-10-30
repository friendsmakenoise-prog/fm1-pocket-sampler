#!/usr/bin/env python3
"""Standalone Stage AY host tests and mutation tests; no device or flash."""
from pathlib import Path
import sys,os,json
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root/'scripts'))
import stageay_build as build
import stageay_package as pkg
import stageay_fwsc as fmt
import stageay_constraints as constraints

CHECKS=0
def check(x,m='invariant'):
 global CHECKS
 assert x,m;CHECKS+=1

def expect_stop(f,*args):
 try:f(*args)
 except ValueError:return check(True)
 raise AssertionError('mutation not rejected')

# Guarded C function transforms: verify no source function reads can survive.
fixture='''
static uint8_t bba_a_valid;
static int stageaw_xip_read(void *ctx,uint32_t off,uint8_t *dst,uint32_t n){
 const volatile uint8_t *p=(const volatile uint8_t*)FL_XIP(off);
 if(!dst)return -1;dst[0]=p[0];return 0;
}
static inline uint8_t bbah_phrase_code(uint32_t track, uint32_t idx)
{
 const bbah_phrase_ref *ref = &bbah_rom_phrases[track<2u?track:2u];
 return ref->bytes[idx];
}
static uint32_t stageax_boot_epoch_ms;
void boot(void){if(flash_ok)stageaw_validation_reset();stageax_boot_epoch_ms=bb_ms();}
#include "stageax_storage_bridge.c"
'''
t=build.transform(fixture)
check('return 0xFFu; /* Stage AY: all phrases silent */' in t)
check('return -1; /* no sample read */' in t)
check('dst[0]=p[0]' not in t and 'return ref->bytes[idx]' not in t)
check('#include "stageay_storage_bridge.c"' in t)
check(t.count(build.MARKER.decode())==1)
expect_stop(build.transform,t)
expect_stop(build.transform,fixture.replace('stageaw_xip_read','stageaw_xip_read_2'))
expect_stop(build.transform,fixture+fixture)

# Bridge must NEVER initiate the background CRC/XIP call; sample read stub always fails.
bridge=(root/'hardware/ac791n/project/stageay_storage_bridge.c').read_text()
check('#define STAGEAY_WRITE_GATE 0u' in bridge)
check('stageaw_storage.write_authorised=0u' in bridge)
check('stageaw_validation_tick();' not in bridge)
check('stageaw_locked_erase' in bridge and 'stageaw_locked_program' in bridge)
check('stageaw_xip_read' in bridge and 'STAGEAY802-NO-PHYSICAL-WRITES' in bridge)

# Real authenticated FW801 comparison, available after Stage AX built on Mac.
parent=root/'hardware/ac791n/build/stageax_link/FM1_BBoy_StageAX_FM-1_801_DO_NOT_FLASH.fwsc'
basezip=Path.home()/'Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip'
if not basezip.is_file():basezip=root/'Beta905_FM793_Audio_Route_Review_Bundle.zip'
if not parent.is_file():parent=Path(os.getenv('STAGEAY_PARENT_FW','/missing'))
if not basezip.is_file():basezip=Path(os.getenv('STAGEAY_BASE_ZIP','/missing'))
check(parent.is_file(),'authenticated FM801 parent firmware required')
check(basezip.is_file(),'authenticated FM793 bundle required')
import zipfile
with zipfile.ZipFile(basezip) as z:
 baseline=z.read(constraints.NAME793)
parent_data=parent.read_bytes()
risk=constraints.analyze(baseline,parent_data)
check(risk['legacy_crc_changes_on_sample_write'])
check(not risk['boot_fix_proved'])
check(risk['working_793']['cfg_physical']=='0x920dc')
check(risk['hypothetical_code_to_sample_clearance_using_801_app_bytes']<16384)

# Format corruption: reject out-of-range/UFW tamper and wrong signed input.
check(fmt.sha(parent_data)==pkg.PARENT_FW_SHA)
logical,items=fmt.parse(parent_data,'FM-1_801')
plain=fmt.decrypt_flash(items[0]['raw'])
check(fmt.encrypt_flash(plain)==items[0]['raw'])
check(fmt.jlfs(plain,0x4020)['length']==pkg.APP_LENGTH)
check(fmt.jlfs(plain,0x4040)['offset']==pkg.CFG_START-0x4000)
expect_stop(fmt.parse,parent_data,'FM-1_800')
mut=bytearray(parent_data);mut[0x600]^=1
expect_stop(pkg.package,bytes(mut),b'123')

# Completely synthetic linked app for PACKAGING ONLY, never an executable.
# Packages and verifies all restricted binary ranges without any Mac toolchain.
synthetic=(bytes.fromhex('04818000')+b'FM-1_994'*2+
 b'STAGEAY802-NO-SAMPLE-XIP-READS'+b'STAGEAY802-NO-PHYSICAL-WRITES')
fw,report=pkg.package(parent_data,synthetic)
check(report['samples_ABC_unchanged'] and report['VM_descriptor_unchanged'])
check(report['JLFS_app_bin_length_parent']==report['JLFS_app_bin_length_candidate'])
check(report['cfg_physical_address_both']=='0x55704')
check(report['sample_playback'].startswith('FORCED SILENT'))
log,other=fmt.parse(fw,'FM-1_802');new=fmt.decrypt_flash(other[0]['raw'])
check(new[pkg.CFG_START:]==plain[pkg.CFG_START:])
check(new[:0x4000]==plain[:0x4000])
check(all(new[o:o+0x13000]==plain[o:o+0x13000] for o in pkg.SLOTS.values()))
check(all(other[i]['raw']==items[i]['raw'] for i in range(1,8)))
check(new[pkg.APP_START:pkg.APP_START+4]==bytes.fromhex('04818000'))
expect_stop(pkg.package,parent_data,synthetic.replace(b'FM-1_994',b'FM-1_993',1))
expect_stop(pkg.package,parent_data,synthetic+b'X'*pkg.APP_LENGTH)
expect_stop(pkg.package,parent_data,synthetic.replace(b'NO-SAMPLE-XIP-READS',b'MAY-READ-XIP-SAMPLES'))
print(f'STAGE AY TESTS: {CHECKS} host safety checks PASS; authentic FM801/793 geometry verified; synthetic package TEST ONLY')
