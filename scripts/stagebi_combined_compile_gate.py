#!/usr/bin/env python3
"""Compile actual shared C translation-unit headers: BF + BG + BE journal.
No SDK / device calls. Stage BI device glue itself is cross-compiled on Mac.
"""
from pathlib import Path
import os,subprocess,tempfile
ROOT=Path(__file__).resolve().parents[1]
project=ROOT/'hardware/ac791n/project'
s=(project/'stagebi_provisioner_service.c').read_text()
assert s.count('static const char STAGEBI_MARKER[]')==1
header=s.split('static const char STAGEBI_MARKER[]',1)[0]
assert header.count('#include "stagebe_project_journal.h"')==1
for n in ('#define rd stagebi_bf_rd','#define er stagebi_bf_er','#define wr stagebi_bf_wr',
          '#undef rd','#undef er','#undef wr'):
 assert n in header,n
check=header+'\n#include "stagebe_project_journal.c"\n_Static_assert(BBU_END<=BF_BASE,"project/sample overlap");\n'
with tempfile.TemporaryDirectory() as d:
 f=Path(d)/'combined.c';f.write_text(check)
 r=subprocess.run([os.environ.get('CC','cc'),'-std=c11','-fsyntax-only',
                   '-Werror','-Wno-missing-braces','-I',str(project),str(f)],
                   text=True,capture_output=True)
 if r.returncode:raise SystemExit('STOP Stage BI combined compile:\n'+r.stderr)
print('PASS: actual Stage BG/BF + Stage BE translation-unit declarations compile together')
