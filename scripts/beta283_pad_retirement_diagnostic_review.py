#!/usr/bin/env python3
"""B283: build review-only CPU1 retirement diagnostic SOURCES; never flash.

No firmware generated, no changes to repository source files or device.
The proposed C still requires a B275-native integration/link/independent audit.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATHS = {
    "transport": "hardware/ac791n/project/b251_transport.c",
    "render": "hardware/ac791n/project/b250_render.h",
    "policy": "scripts/b265_live.c",
    "mailbox": "hardware/ac791n/project/b247_protocol.h",
}
REASONS = {
    1: "JOB_TIMEOUT", 2: "HALF_TIMEOUT", 3: "CPU1_BAD",
    4: "ACK_MALFORMED", 5: "POLL_LIMIT", 6: "OUTPUT_DIGEST",
    7: "SEQUENCE", 8: "BAD_SUBMIT", 9: "QUIET_HOLD",
    10: "STACK_CANARY", 11: "FLASH_GUARD_UNCLEAN",
}

def replace_once(src: str, old: str, new: str, label: str) -> str:
    n = src.count(old)
    if n != 1:
        raise ValueError(f"STOP B283: {label}: expected one anchor, found {n}")
    return src.replace(old, new, 1)

def transport(src: str) -> str:
    src = replace_once(src, '#define M b228_mb\n', '''#define M b228_mb
/* B283 diagnostic proposal: CPU0 owns otherwise-unused mailbox pad0[6]. */
static void b283_note(uint32_t reason){
    volatile uint32_t *p=(volatile uint32_t *)&M.pad0[6];
    if(!*p)*p=reason; /* latch the first observed failure only */
}
void b283_note_digest(void){b283_note(6u);}
''', 'diagnostic mailbox declaration')
    src = replace_once(src,
        '    if(!parked || !held){failed=1;return 0;}\n',
        '    if(!parked || !held){b283_note(9u);failed=1;return 0;}\n',
        'hold acknowledgement')
    src = replace_once(src,
        '    for(i=0;i<64u;i++)if(b228_stack[i]!=MARK){failed=1;return 0;}\n',
        '    for(i=0;i<64u;i++)if(b228_stack[i]!=MARK){b283_note(10u);failed=1;return 0;}\n',
        'worker stack canary')
    src = replace_once(src,
        '    if(failed || inflight)return B250_FATAL;\n',
        '    if(failed || inflight){b283_note(8u);return B250_FATAL;}\n',
        'submit precondition')
    src = replace_once(src,
        '    if(M.bad || M.seq!=sequence || M.ack!=sequence || sequence==0xffffffffu)\n'
        '        return b251_quiet()?0:B250_FATAL;\n',
        '    if(M.bad || M.seq!=sequence || M.ack!=sequence || sequence==0xffffffffu){\n'
        '        b283_note(M.bad?3u:7u);\n'
        '        return b251_quiet()?0:B250_FATAL;\n'
        '    }\n', 'submit protocol')
    src = replace_once(src,
        '    return b251_quiet()?B250_QUIESCENT:B250_FATAL;\n',
        '''    /* Capture the last visible condition BEFORE retiring CPU1. */
    if(M.bad)b283_note(3u);
    else if(M.ack==sequence)b283_note(4u);
    else if((uint32_t)(TIMER-job_start)>=JOB_TICKS)b283_note(1u);
    else if((uint32_t)(TIMER-half_start)>=HALF_TICKS)b283_note(2u);
    else b283_note(5u);
    return b251_quiet()?B250_QUIESCENT:B250_FATAL;
''', 'join fallback')
    return src

def render(src: str) -> str:
    return replace_once(src,
        '    if(status==B250_DONE && !link->retire(link->ctx))return B250_FATAL;\n',
        '    if(status==B250_DONE){\n'
        '        extern void b283_note_digest(void);\n'
        '        b283_note_digest();\n'
        '        if(!link->retire(link->ctx))return B250_FATAL;\n'
        '    }\n', 'output digest mismatch')

def policy(src: str) -> str:
    if 'gate()[6]' in src:
        raise ValueError('STOP B283: mailbox word already used')
    # Raw NOR guard invokes b265_flash_quiet. When b251_quiet() can retire
    # safely but strict restart checks are not clean, B265 labels WORK.
    src = replace_once(src,
        '    if(was){READY=0;REASON=ok&&retired_clean()?B265_FLASH:B265_WORK;}\n',
        '''    if(was){
        READY=0;
        if(ok&&retired_clean())REASON=B265_FLASH;
        else{
            if(!gate()[6])gate()[6]=11u; /* first unclean flash retirement */
            REASON=B265_WORK;
        }
    }
''', 'flash guard unclean retirement')
    return replace_once(src,
        '    bb903_text(px,sy,75,220,label,current==B265_ON?0x07e0u:0xffe0u,1);\n',
        '''    /* Existing display strip; no writes, timeouts or audio policy changed. */
    if(current==B265_WORK){
        switch(gate()[6]){
          case 1:label="WORK/JOB";break;
          case 2:label="WORK/HALF";break;
          case 3:label="WORK/CPU1";break;
          case 4:label="WORK/ACK";break;
          case 5:label="WORK/POLL";break;
          case 6:label="WORK/DIGEST";break;
          case 7:label="WORK/SEQ";break;
          case 8:label="WORK/SUB";break;
          case 9:label="WORK/HOLD";break;
          case 10:label="WORK/STACK";break;
          case 11:label="WORK/FLASH";break;
          default:break;
        }
    }
    bb903_text(px,sy,75,220,label,current==B265_ON?0x07e0u:0xffe0u,1);
''', 'performance footer')

def build_bundle(root: Path = ROOT) -> dict[str, bytes]:
    sources = {key: (root / path).read_text() for key, path in PATHS.items()}
    if 'uint32_t pad0[8];' not in sources['mailbox']:
        raise ValueError('STOP B283: mailbox layout mismatch')
    if 'pad0[6]' in sources['transport'] or 'pad0[6]' in sources['policy']:
        raise ValueError('STOP B283: mailbox word 6 already used')
    if 'JOB_TICKS 24000u' not in sources['transport'] or 'HALF_TICKS 120000u' not in sources['transport']:
        raise ValueError('STOP B283: timer limits changed')
    proposed = {
        'b251_transport.c': transport(sources['transport']),
        'b250_render.h': render(sources['render']),
        'b265_live.c': policy(sources['policy']),
    }
    if 'bb_audio_stop();' not in proposed['b265_live.c']:
        raise ValueError('STOP B283: audio lifecycle no longer matches')
    receipt = {
        'status': 'PROPOSED SOURCE ONLY / NOT LINKED / DO NOT FLASH',
        'firmware_generated': False,
        'hardware_access': False,
        'source_paths': PATHS,
        'source_sha256': {k: hashlib.sha256(v.encode()).hexdigest() for k,v in sources.items()},
        'proposed_sha256': {k: hashlib.sha256(v.encode()).hexdigest() for k,v in proposed.items()},
        'reason_codes': REASONS,
        'worker_timeout_changed': False,
        'flash_guard_changed': False,
        'static_ram_growth': 'none intended; target link proof still required',
        'warning': 'Use only as post-B275 source integration proposals, not a direct B251 firmware build.',
    }
    files = {f'proposed/{name}': body.encode() for name,body in proposed.items()}
    files['receipt.json'] = (json.dumps(receipt,indent=2,sort_keys=True)+'\n').encode()
    files['README.txt'] = (
        'B283 REVIEW ONLY: source proposals, NO FWSC, NO FLASH.\n'
        'These inputs are pre-B275 base source; integrate AFTER B275 source transformation.\n'
        'No object, target linker, firmware geometry or physical runtime proof is claimed.\n'
        'Do not overwrite source files in the development tree with this ZIP.\n'
    ).encode()
    return files

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path,
        default=ROOT/'hardware/ac791n/build/B283_CPU1_PAD_RETIREMENT_SOURCE_REVIEW_ONLY.zip')
    args=p.parse_args()
    files=build_bundle()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(args.output,'w',zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files): z.writestr(name,files[name])
    with zipfile.ZipFile(args.output) as z:
        if z.testzip() is not None or set(z.namelist())!=set(files):
            raise ValueError('STOP B283: invalid ZIP')
    print('PASS B283 CPU1 RETIREMENT SOURCE PROPOSAL - REVIEW ONLY / NO FWSC')
    print('UPLOAD:',args.output)
    return 0

if __name__=='__main__':
    raise SystemExit(main())
