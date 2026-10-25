#!/usr/bin/env python3
"""Run exact v0.14.31 Stage M compatibility checks (offline only)."""
from pathlib import Path
import runpy
p=Path(__file__).resolve().parent/'Install B-Boy Companion FM784 Stage M.app/Contents/Resources/CompanionRuntime/test_bboy_fm784_stageM.py'
runpy.run_path(str(p),run_name='__main__')
