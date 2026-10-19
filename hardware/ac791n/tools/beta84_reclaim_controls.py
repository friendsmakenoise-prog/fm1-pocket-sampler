"""Beta 8.4 exact-pinned byte-identical MIDI diagnostic wire sharing."""
from __future__ import annotations
import hashlib
PARENT_SHA='54ac280c20522a6525a9120e51cbc1d4ecc922e1ee205cc5094f7485943bf6f8'
TARGET_SHA='2941947c41c140bacae89e9b9982c0a6453094f7f5bce987ec948daa37769a4b'
EDITS=[('    return fnv;\n}\nstatic const char BB697_MARKER[] __attribute__((used))="BBOY VM FINGERPRINT READONLY 992";\n#define BB697_REQUEST_LEN 8u\n',
  '    return fnv;\n'
  '}\n'
  '/* Beta 8.4: common MIDI diagnostic 7-bit checksum.\n'
  ' * Only used by idle/read-only legacy diagnostic commands. */\n'
  'static __attribute__((noinline)) void bb84_diag_finish(uint8_t *wire,uint32_t length)\n'
  '{\n'
  '    uint32_t i,sum=0u;\n'
  '    for(i=1u;i<length-2u;i++)sum+=wire[i];\n'
  '    wire[length-2u]=(uint8_t)((0x7Fu-(sum&0x7Fu))&0x7Fu);\n'
  '    wire[length-1u]=0xF7u;\n'
  '}\n'
  'static const char BB697_MARKER[] __attribute__((used))="BBOY VM FINGERPRINT READONLY 992";\n'
  '#define BB697_REQUEST_LEN 8u\n'),
 ('{\n'
  '    const uint8_t *p;\n'
  '    uint32_t n,i,off,sum,fnv=0u,ff=0u,zeros=0u;\n'
  '    uint8_t buf[BB697_READ_LEN],wire[BB697_RESPONSE_LEN];\n'
  '    uint8_t site,nonceL,nonceH,status=0u;\n',
  '{\n'
  '    const uint8_t *p;\n'
  '    uint32_t n,off,fnv=0u,ff=0u,zeros=0u;\n'
  '    uint8_t buf[BB697_READ_LEN],wire[BB697_RESPONSE_LEN];\n'
  '    uint8_t site,nonceL,nonceH,status=0u;\n'),
 ('    wire[11]=ff;wire[12]=zeros;\n'
  '    bb694_put_u32_7(wire+13u,fnv);\n'
  '    sum=0u;\n'
  '    for(i=1u;i<18u;i++)sum+=wire[i];\n'
  '    wire[18]=(uint8_t)((0x7Fu-(sum&0x7Fu))&0x7Fu);\n'
  '    wire[19]=0xF7u;\n'
  '    (void)ota_wire_send(wire,BB697_RESPONSE_LEN);\n'
  '    return 1u;\n',
  '    wire[11]=ff;wire[12]=zeros;\n'
  '    bb694_put_u32_7(wire+13u,fnv);\n'
  '    bb84_diag_finish(wire,BB697_RESPONSE_LEN);\n'
  '    (void)ota_wire_send(wire,BB697_RESPONSE_LEN);\n'
  '    return 1u;\n'),
 ('{\n    const uint8_t *p;\n    uint32_t n, page, off, i, sum, fnv=0u;\n    uint32_t ff=0u, zeros=0u;\n    uint8_t slot,nonceL,nonceH,status=0u;\n',
  '{\n    const uint8_t *p;\n    uint32_t n, page, off, fnv=0u;\n    uint32_t ff=0u, zeros=0u;\n    uint8_t slot,nonceL,nonceH,status=0u;\n'),
 ('    wire[15]=(uint8_t)(zeros&0x7Fu);wire[16]=(uint8_t)((zeros>>7u)&0x7Fu);\n'
  '    bb694_put_u32_7(wire+17u,fnv);\n'
  '    sum=0u;\n'
  '    for(i=1u;i<22u;i++)sum+=wire[i];\n'
  '    wire[22]=(uint8_t)((0x7Fu-(sum&0x7Fu))&0x7Fu);\n'
  '    wire[23]=0xF7u;\n'
  '    (void)ota_wire_send(wire,BB698_RESPONSE_LEN);\n'
  '    return 1u;\n',
  '    wire[15]=(uint8_t)(zeros&0x7Fu);wire[16]=(uint8_t)((zeros>>7u)&0x7Fu);\n'
  '    bb694_put_u32_7(wire+17u,fnv);\n'
  '    bb84_diag_finish(wire,BB698_RESPONSE_LEN);\n'
  '    (void)ota_wire_send(wire,BB698_RESPONSE_LEN);\n'
  '    return 1u;\n'),
 ('{\n'
  '    const uint8_t *p;\n'
  '    uint32_t n,off,i,fnv=0u,sum,ff=0u,zero=0u;\n'
  '    uint8_t site,nonceL,nonceH,status=0u;\n'
  '    uint8_t buf[BB699_READ_BYTES],wire[BB699_RESPONSE_LEN];\n',
  '{\n'
  '    const uint8_t *p;\n'
  '    uint32_t n,off,fnv=0u,ff=0u,zero=0u;\n'
  '    uint8_t site,nonceL,nonceH,status=0u;\n'
  '    uint8_t buf[BB699_READ_BYTES],wire[BB699_RESPONSE_LEN];\n'),
 ('    wire[13]=(uint8_t)(zero&0x7Fu);wire[14]=(uint8_t)((zero>>7u)&0x7Fu);\n'
  '    bb694_put_u32_7(wire+15u,fnv);\n'
  '    sum=0u;\n'
  '    for(i=1u;i<20u;i++)sum+=wire[i];\n'
  '    wire[20]=(uint8_t)((0x7Fu-(sum&0x7Fu))&0x7Fu);\n'
  '    wire[21]=0xF7u;\n'
  '    (void)ota_wire_send(wire,BB699_RESPONSE_LEN);\n'
  '    return 1u;\n',
  '    wire[13]=(uint8_t)(zero&0x7Fu);wire[14]=(uint8_t)((zero>>7u)&0x7Fu);\n'
  '    bb694_put_u32_7(wire+15u,fnv);\n'
  '    bb84_diag_finish(wire,BB699_RESPONSE_LEN);\n'
  '    (void)ota_wire_send(wire,BB699_RESPONSE_LEN);\n'
  '    return 1u;\n')]
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def patch(src):
    if sha(src)!=PARENT_SHA:raise ValueError('STOP: expected audited FM-1_769 source')
    for a,b in EDITS:
        if src.count(a)!=1:raise ValueError('STOP: missing or nonunique source anchor')
        src=src.replace(a,b,1)
    if sha(src)!=TARGET_SHA:raise ValueError('STOP: FM-1_770 source changed')
    return src
def shadow(src):
    if sha(src)!=TARGET_SHA:raise ValueError('STOP: FM-1_770 digest mismatch')
    for a,b in reversed(EDITS):
        if src.count(b)!=1:raise ValueError('STOP: missing reverse anchor')
        src=src.replace(b,a,1)
    if sha(src)!=PARENT_SHA:raise ValueError('STOP: FM-1_769 source not restored')
    return src
