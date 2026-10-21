#!/usr/bin/env python3
"""Observe inherited FM-1_772 resource guard; NEVER modify budgets or output firmware.

Runs the exact pinned Beta85 builder through runpy. If its inherited 6.9.9
resource gate rejects a compilation, inspect only the raised traceback locals.
The pre-existing gate and exceptions remain unchanged.
"""
from __future__ import annotations
import datetime
import os
import runpy
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BUILDER=ROOT/'hardware/ac791n/tools/build_beta878_chop_only.py'
REPORT=ROOT/'hardware/ac791n/build/Beta878_ChopOnly_Resource_Diagnostic.txt'
REFERENCE=ROOT/'hardware/ac791n/build'

def extract_gate(tb):
    """Return inherited guard variables from an actual traceback, if present."""
    while tb is not None:
        frame=tb.tb_frame
        if Path(frame.f_code.co_filename).name=='build_beta699.py':
            d=frame.f_locals
            if ('free' in d and 'meta' in d and 'chain' in d and
                isinstance(d['free'],int) and isinstance(d['meta'],dict)):
                chain=d['chain']
                m=d['meta']
                if all(k in m for k in ('ram_data_bss','ram_text')):
                    return dict(free=d['free'], min_free=int(chain.MIN_FREE_APP),
                        ram=int(m['ram_data_bss']), max_ram=int(chain.MAX_RAM_DATA),
                        fast=int(m['ram_text']), max_fast=int(chain.MAX_RAM_FAST))
        tb=tb.tb_next
    return None

def format_report(data,exc):
    lines=['FM-1 B-BOY BETA 8.7.4 CHOP + LED STATUS / FM-1_778 RESOURCE DIAGNOSTIC',
      'Read-only report. Existing firmware memory safety gates remain UNMODIFIED.',
      'Build status: '+str(exc),
      'Trial: active chop bounds + page status; FM-1_775 LED driver unchanged / 774 sample carry-forward',
      'Timestamp (UTC): '+datetime.datetime.now(datetime.timezone.utc).isoformat()]
    if data is None:
        lines.extend(['Guard variables not available in traceback.',
             'Send original build log; DO NOT flash or lower guard thresholds.'])
    else:
        lines.extend([
            f'APPLICATION FREE: {data["free"]} bytes (minimum required {data["min_free"]})',
            f'APP GUARD: {"PASS" if data["free"]>=data["min_free"] else "FAIL"}'+
              (f' (short by {data["min_free"]-data["free"]} bytes)' if data['free']<data['min_free'] else ''),
            f'RAM DATA+BSS: {data["ram"]} bytes (maximum {data["max_ram"]})',
            f'RAM GUARD: {"PASS" if data["ram"]<=data["max_ram"] else "FAIL"}'+
              (f' (over by {data["ram"]-data["max_ram"]} bytes)' if data['ram']>data['max_ram'] else ''),
            f'FAST RAM CODE: {data["fast"]} bytes (maximum {data["max_fast"]})',
            f'FAST CODE GUARD: {"PASS" if data["fast"]<=data["max_fast"] else "FAIL"}'+
              (f' (over by {data["fast"]-data["max_fast"]} bytes)' if data['fast']>data['max_fast'] else ''),
        ])
    lines.extend(['FM-1_773 last audited reference: 16940 free application bytes, 96096 static RAM bytes.',
         'Do not install FM-1_778 until independent compiled firmware audit.'])
    return '\n'.join(lines)+'\n'

def main():
    if not BUILDER.is_file():
        raise SystemExit('STOP: expected Beta86 builder missing: '+str(BUILDER))
    stock=os.environ.get('FM1_STOCK_V15',str(ROOT/'hardware/ac791n/reference/FM-1.fwsc'))
    ref998=os.environ.get('FM1_BBOY_998',str(REFERENCE/'FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc'))
    ref999=os.environ.get('FM1_BBOY_999',str(REFERENCE/'FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc'))
    for f in (stock,ref998,ref999):
        if not Path(f).is_file():raise SystemExit('STOP: missing original required pinned reference '+f)
    sys.path.insert(0,str(BUILDER.parent))
    sys.argv=[str(BUILDER),'--stock',stock,'--reference998',ref998,'--reference999',ref999]
    try:
        runpy.run_path(str(BUILDER),run_name='__main__')
    except SystemExit as e:
        if 'memory/headroom constraints violated' not in str(e):
            raise
        data=extract_gate(e.__traceback__)
        report=format_report(data,e)
        REPORT.parent.mkdir(parents=True,exist_ok=True)
        REPORT.write_text(report)
        print('\n'+report,flush=True)
        raise SystemExit('STOP: FM-1_778 application/RAM guards remain enforced; upload '+str(REPORT)) from None
    print('BUILD COMPLETED: inspect original REVIEW ONLY output; no automatic install approval.')

if __name__=='__main__':main()
