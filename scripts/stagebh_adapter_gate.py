#!/usr/bin/env python3
"""Small, source-specific checks; never scan old repository firmware images."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=ROOT/'hardware/ac791n/project/stagebh_onecopy_hal_service.c'
s=p.read_text()
checks={
    'separate_usb_namespace':'frame[3]!=0x03u' in s,
    'old_receipt_only_via_chain':'Stage AZ' in s,
    'write_compiletime_locked':'#if STAGEBH_ENABLE_PHYSICAL_WRITES != 0' in s,
    'write_runtime_locked':'result.write_enabled=0;' in s,
    'erase_stub_locked':'stagebh_flash_erase(void *context,uint32_t off)' in s and 'return -1;' in s,
    'program_stub_locked':'stagebh_flash_program(void *context,uint32_t off' in s,
    'device_confirmation_locked':'permissions.device_confirmed=0;' in s,
    'nor_region_audit':'BF_BASE != 0xA0000u || BF_END != 0xD9000u' in s,
    'save_region_unchanged':'BBU_BASE != 0x97000u || BBU_END != 0x9B000u' in s,
    'flash_read_bounded':'!FL_IN(off,n,BF_BASE,BF_END)' in s,
    'no_destructive_protocol_auto':'permissions.mac_confirmed=0;' in s and 'permissions.device_confirmed=0;' in s,
}
report={'result':'PASS' if all(checks.values()) else 'STOP','checks':checks,
 'stagebh_file_sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
out=ROOT/'hardware/ac791n/build/stagebh_bridge';out.mkdir(parents=True,exist_ok=True)
(out/'StageBH_Source_Gate.json').write_text(json.dumps(report,indent=2)+'\n')
if not all(checks.values()):raise SystemExit('STOP: '+str([k for k,v in checks.items() if not v]))
print('PASS: Stage BH adapter source-scope checks')
