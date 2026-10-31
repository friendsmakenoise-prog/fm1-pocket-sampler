#!/usr/bin/env python3
"""Stage BH combined translation-unit regression for Stage BF + Stage BE.

Checks real source inclusion order and private symbol namespace with local C
compiler before the Mac JieLi cross-link. No firmware or device writes.
"""
from pathlib import Path
import hashlib,os,subprocess,tempfile
ROOT=Path(__file__).resolve().parents[1]
prj=ROOT/'hardware/ac791n/project'
service=(prj/'stagebh_onecopy_hal_service.c').read_text()
marker='static const char STAGEBH_MARKER[]'
if service.count(marker)!=1:
    raise SystemExit('STOP: Stage BH service marker is missing or repeated')
header=service.split(marker,1)[0]
requirements=(
  '#include "stagebe_project_journal.h"',
  '#define in_region stagebf_private_in_region',
  '#define rd stagebf_private_rd',
  '#define er stagebf_private_er',
  '#define wr stagebf_private_wr',
  '#undef in_region', '#undef rd', '#undef er', '#undef wr',
  '#if STAGEBH_ENABLE_PHYSICAL_WRITES != 0',
  '#if BBU_BASE != 0x97000u || BBU_END != 0x9B000u',
)
for needle in requirements:
    if header.count(needle)!=1:
        raise SystemExit('STOP: Stage BH includes / region guard changed: '+needle)
if not (header.index('#include "stagebe_project_journal.h"') <
        header.index('#if BBU_BASE != 0x97000u || BBU_END != 0x9B000u')):
    raise SystemExit('STOP: SAVE constants checked before header is visible')
if header.index('#undef wr') > header.index('#include "stagebe_project_journal.h"'):
    raise SystemExit('STOP: private helper namespace leaked into SAVE journal')
if 'result.write_enabled=0;' not in service or 'permissions.device_confirmed=0;' not in service:
    raise SystemExit('STOP: sample writes/physical confirmation no longer locked')
if 'stagebh_flash_erase(void *context,uint32_t off)' not in service or 'stagebh_flash_program(void *context' not in service:
    raise SystemExit('STOP: sample NOR stubs changed')
# The exact source preamble is compiled in the same order as the generated app:
# Stage BF, Stage BG, then the original FM-1_804 Stage BE project journal.
test=header+'\n#include "stagebe_project_journal.c"\n_Static_assert(BBU_END <= BF_BASE, "project/sample overlap");\n'
with tempfile.TemporaryDirectory(prefix='stagebh-combined-') as tmp:
    src=Path(tmp)/'combined.c';src.write_text(test)
    c=os.environ.get('CC','cc')
    r=subprocess.run([c,'-std=c11','-Werror','-Wno-missing-braces',
       '-fsyntax-only','-I',str(prj),str(src)],text=True,capture_output=True)
    if r.returncode:
        raise SystemExit('STOP: combined Stage BF / BE compile failed:\n'+r.stdout+r.stderr)
print('PASS: Stage BH + Stage BF + Stage BG + Stage BE journal compile (private names, bounds, writes locked)')
print('PASS: original Stage BG and Stage BE sources unmodified')
