#!/usr/bin/env python3
"""Stage M: exact reversible, read-only full flash diagnostic SOURCE ONLY.

Does not authorise device writes, NOR ownership, update-loader access,
or hardware flashing. Only valid against pinned FM-1_783 generated inputs.
"""
from __future__ import annotations
import difflib, hashlib
from pathlib import Path

MAIN_BASE_SHA='c978a47a2a76aa5ab465be2b121aa3d275461388c27d47c30b884e627b9c546c'
VERSION='FM-1_784'
MAIN_OLD='#define BBOY_PERFORMANCE_GAP_READ_DISABLED 1'
MAIN_NEW='#define BBOY_PERFORMANCE_GAP_READ_DISABLED 0'

# Never loosen the existing OTA erase/program allowlist.
WRITE_GATE='0x000E0000u, 0x000E5000u'

EDIT_READ = (
 ('static const char BB71G_MARKER[] __attribute__((used)) = "BBOY GAP READONLY 71 STAGE G";',
  'static const char BB895_MARKER[] __attribute__((used)) = "BBOY FULL FLASH READ ONLY 895";\nstatic const char BB71G_MARKER[] __attribute__((used)) = "BBOY GAP READONLY 71 STAGE G";',
  'preserve legacy linked marker while adding diagnostic marker'),
 ('#define BB71G_BASE 0x00093000u','#define BB71G_BASE 0x00000000u','lowest read address'),
 ('#define BB71G_END  0x00097000u','#define BB71G_END  0x00100000u','exclusive flash end'),
 ('#define BB71G_PAGES 64u','#define BB71G_PAGES 4096u','page count'),
 ('p[4]!=0x05u','p[4]!=0x06u','unique read opcode'),
 ('wire[5]=0x45u','wire[5]=0x46u','unique response opcode'),
 ('else if(bb430_seq_running || bb40_preview.active || fm1_in.notes ||\n            !bb40_audio_idle())status=2u;',
  'else if(!recovery_mode || bb430_seq_running || bb40_preview.active || fm1_in.notes ||\n            !bb40_audio_idle())status=2u;', 'recovery-mode-only read gate'),
)

def sha(t: str) -> str:
    return hashlib.sha256(t.encode('utf-8')).hexdigest()

def replace_once(s: str, old: str, new: str, label: str) -> str:
    if s.count(old)!=1:raise ValueError('STOP: ambiguous/missing '+label)
    return s.replace(old,new,1)

def patch_main(s: str, expected: str=MAIN_BASE_SHA) -> str:
    if sha(s)!=expected:raise ValueError('STOP: main source is NOT audited FM-1_783')
    if s.count(WRITE_GATE)!=3:
        raise ValueError('STOP: physical OTA write-boundary markers changed')
    out=replace_once(s,MAIN_OLD,MAIN_NEW,'performance read-only diagnostic switch')
    if out.count(WRITE_GATE)!=3 or sha(out)==expected:
        raise ValueError('STOP: OTA write gate or main source unexpected')
    return out

def unpatch_main(s: str) -> str:
    result=replace_once(s,MAIN_NEW,MAIN_OLD,'reversing fullflash read switch')
    if sha(result)!=MAIN_BASE_SHA:raise ValueError('STOP: main reverse failed')
    return result

def patch_service(s: str, expected: str) -> str:
    if sha(s)!=expected:raise ValueError('STOP: original verified Stage G read service differs')
    out=s
    for old,new,label in EDIT_READ:out=replace_once(out,old,new,label)
    if any(x in out for x in ('fl_erase4k_ram','fl_prog_ram','ota_erase(', 'ota_prog(')):
        raise ValueError('STOP: read service contains a write primitive')
    if out.count('ota_fread(off,buf,BB71G_READ_BYTES)')!=1:
        raise ValueError('STOP: known flash READ primitive missing')
    return out

def unpatch_service(s: str, expected: str) -> str:
    out=s
    for old,new,label in reversed(EDIT_READ):out=replace_once(out,new,old,label)
    if sha(out)!=expected:raise ValueError('STOP: read service reverse failed')
    return out

# This hook must wrap beta86_gaptrim_controls.patch_gap(), which runs during
# source regeneration BEFORE the inherited JieLi compile/link.  Hooking
# SEED['build_app'] is too late for both sources and linked validation.
ORIGINAL_SERVICE_SHA = 'ee813efd7f42842eadc554d52c43b9f9608d7aac758c906c56bdee3cfe88e662'
DIAG_SERVICE_SHA = '76588729b058ffb34976f998df2207c062b410cd1ba748ac04dbb86f8b449218'


def make_service_transform(legacy_patch, legacy_shadow, counter):
    """Provide a reversible, strictly pinned pre-compile Stage G transform."""
    def transform(source):
        if counter[0] != 0:
            raise ValueError('STOP: full-flash diagnostic regenerated more than once')
        baseline = legacy_patch(source)  # Stage G performance wrapper (FM-1_772)
        diagnostic = patch_service(baseline, ORIGINAL_SERVICE_SHA)
        if sha(diagnostic) != DIAG_SERVICE_SHA:
            raise ValueError('STOP: diagnostic service SHA does not match approved source')
        if unpatch_service(diagnostic, ORIGINAL_SERVICE_SHA) != baseline:
            raise ValueError('STOP: diagnostic service transform not reversible')
        counter[0] += 1
        return diagnostic

    def reverse(source):
        if sha(source) != DIAG_SERVICE_SHA:
            raise ValueError('STOP: refusing to shadow non-diagnostic service')
        baseline = unpatch_service(source, ORIGINAL_SERVICE_SHA)
        return legacy_shadow(baseline)

    return transform, reverse


def diff_summary(old: str,new: str) -> str:
    return ''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='FM783',tofile='FM784 diagnostic'))
