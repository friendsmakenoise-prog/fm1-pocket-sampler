"""Beta 8.5 performance profile: retire only three dev-only USB scans.

GET_CAPS/identity, project sync, OTA, and read-only gap handler unchanged.
No build memory limit or flash permission can be modified by this module.
"""
from __future__ import annotations
import hashlib
PARENT_SHA='2941947c41c140bacae89e9b9982c0a6453094f7f5bce987ec948daa37769a4b'
TARGET_SHA='21452931334298583789033663d929c7f9e5c0be991776076f32384ab0f5813f'
SIGNATURES=['static __attribute__((noinline,used)) uint32_t bb697_probe_service(void)\n{\n', 'static __attribute__((noinline,used)) uint32_t bb698_scan_service(void)\n{\n', 'static __attribute__((noinline,used)) uint32_t bb699_control_service(void)\n{\n']
INSERT_START='#if defined(BBOY_PERFORMANCE_DIAGNOSTICS_DISABLED) && BBOY_PERFORMANCE_DIAGNOSTICS_DISABLED\n    /* DEV-ONLY LEGACY SCAN RETIRED: do not consume MIDI request; OTA fallback unchanged. */\n    return 0u;\n#else\n'
INSERT_END='#endif\n'
ENABLE_MARKER='#define BBOY_PERFORMANCE_DIAGNOSTICS_DISABLED 1\n'

def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def patch(src):
    if sha(src)!=PARENT_SHA:raise ValueError('STOP: input is not audited FM-1_770 source')
    # Insert in reverse order to make exact restoring deterministic.
    for sig in reversed(SIGNATURES):
        if src.count(sig)!=1:raise ValueError('STOP: altered legacy service signature')
        st=src.index(sig)+len(sig)
        depth=1;end=st
        while depth:
            if src[end]=='{':depth+=1
            elif src[end]=='}':depth-=1
            end+=1
        if src[end-2:end]!='\n}':raise ValueError('STOP: unexpected service closing brace')
        src=src[:end-1]+INSERT_END+src[end-1:]
        pos=src.index(sig)+len(sig)
        src=src[:pos]+INSERT_START+src[pos:]
    token='static const char BB697_MARKER[] __attribute__((used))'
    if src.count(token)!=1:raise ValueError('STOP: legacy feature marker changed')
    src=src.replace(token,ENABLE_MARKER+token,1)
    if sha(src)!=TARGET_SHA:raise ValueError('STOP: performance profile SHA mismatch')
    return src

def shadow(src):
    if sha(src)!=TARGET_SHA:raise ValueError('STOP: unexpected Beta85 source')
    token='static const char BB697_MARKER[] __attribute__((used))'
    if src.count(ENABLE_MARKER+token)!=1:raise ValueError('STOP: feature control missing')
    src=src.replace(ENABLE_MARKER+token,token,1)
    for sig in SIGNATURES:
        if src.count(sig+INSERT_START)!=1:raise ValueError('STOP: missing production guard')
        src=src.replace(sig+INSERT_START,sig,1)
        start=src.index(sig)+len(sig)
        depth=1;end=start
        while depth:
            if src[end]=='{':depth+=1
            elif src[end]=='}':depth-=1
            end+=1
        # #endif appears immediately before the original closing brace.
        if src[end-len(INSERT_END)-1:end-1]!=INSERT_END:raise ValueError('STOP: end of service guard missing')
        at=end-len(INSERT_END)-1
        src=src[:at]+src[at+len(INSERT_END):]
    if sha(src)!=PARENT_SHA:raise ValueError('STOP: reverse did not restore exact audited source')
    return src
