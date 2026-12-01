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

# Real combined format fixture, using established Python bank builder.
sys.path.insert(0,str(ROOT/"tests/beta123"))
from test_bass_bank import legacy,voice
from bboy_beta123_bass_bank import assemble_bass,inspect_bank
bank=assemble_bass(legacy(),[voice(i) for i in range(10)])
inspect_bank(bank,require_bass=True)
(target.parent/"fixture-synth.bin").write_bytes(bank)

# Independent original Python BBD1/BN25/cipher fixture (synthetic audio).
import bboy_beta124_drum_bank as drums
import beta125_crc_neutral_drum as neutral
import stageaz_fwsc as fw
kit=drums.Kit([bytes([i+32])*min(500,n) for i,n in enumerate(drums.CAPACITY)])
old=drums.image_from_kit(kit)
new=kit.replace_key(1,b"\x22"*301,"NEW KICK")
app=bytearray(b"\xff"*(neutral.APP_END-neutral.APP))
off=neutral.BASE-neutral.APP
app[off:off+len(old)]=old
next_app,_=neutral.make_crc_neutral(bytes(app),new,1)
next_bank=next_app[off:off+len(old)]
for label,bank in (("old",old),("next",next_bank)):
    (target.parent/("drum-"+label+".bbd1")).write_bytes(bank)
    raw=fw.encrypt_flash(b"\xff"*neutral.BASE+bank+b"\xff"*(fw.FLASH-neutral.END))
    (target.parent/("drum-"+label+".raw")).write_bytes(raw[neutral.BASE:neutral.END])
new.save(target.parent/"drum-target.bbdk")
