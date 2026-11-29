"""Generate genuine Python V2 archive for JS parity test. Synthetic only."""
from pathlib import Path
import sys
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts"),str(ROOT/"tests/beta124")]
import bboy_beta183_complete_project as full
import bboy_beta179_fm821_readonly_backup as backup
import test_beta180_fm821_speed_profile as fixture
from test_beta137_future_project_backup import valid_record
target=Path(sys.argv[1])
fixture.B180PerfReviewTests.setUpClass()
old=fixture.B180PerfReviewTests()
library=target.parent/"fixture-library";library.mkdir()
song=target.parent/"fixture-song.bboyproj";full.legacy.save_file(song,valid_record()[0])
with patch.object(backup.bass,"inspect_bank",return_value={"dx7_voices":50,"bass_voices":10}):
    saved=backup.save_snapshot(library,"Fixture",old.profiled())
    full.create_from_existing(song,saved,target)
