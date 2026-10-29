"""Host-only regression checks for Stage AT archive and preset selection."""
from __future__ import annotations
import json
from pathlib import Path
import stat
import sys
import tempfile
import wave
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'companion'))
import bboy_swap_staging as stageas
import bboy_swap_manager as mgr

checks = []
def ok(condition, label):
    if not condition:
        raise AssertionError(label)
    checks.append(label)
def rejects(fn, label):
    try:
        fn()
    except (ValueError, RuntimeError, zipfile.BadZipFile):
        checks.append(label)
    else:
        raise AssertionError('Expected rejection: ' + label)

with tempfile.TemporaryDirectory() as folder:
    d = Path(folder)
    vault = d / 'vault'; vault.mkdir()
    wav = d / 'silence.wav'
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(14400)
        w.writeframes(b'\0\0' * 256)
    for slot in 'ABC':
        stageas.stage_phrase(vault, slot, wav)
    ok(mgr.manifest(vault)['slots_staged'] == ['A', 'B', 'C'], 'A/B/C staged and validated')
    stageas.stage_drum(vault, 3, wav)
    ok(mgr.manifest(vault)['drum_pads_staged'] == [3], 'drum metadata verified')
    # Two authentic-length 32-voice DX7 bank messages with legal Yamaha checksums.
    data1=bytes([0] * 4096)
    data2=bytes([0] * 4096)
    syx=d/'2banks.syx'; syx.write_bytes((bytes.fromhex('f04300092000')+data1+b'\x00\xf7') + (bytes.fromhex('f04300092000')+data2+b'\x00\xf7'))
    stageas.stage_syx(vault, syx)
    bank=mgr.build_50_voice_bank(vault)
    ok(bank['voice_count']==50 and bank['bytes']==6400, 'built exact 50 DX7 voices')
    ok(len(bank['voices'])==50 and bank['device_load_enabled'] is False, 'voice mapping and device gating')
    rejects(lambda:mgr.build_50_voice_bank(vault, list(range(49))+[48]), 'duplicate DX7 voice index rejected')
    rejects(lambda:mgr.build_50_voice_bank(vault, list(range(49))), 'short DX7 selection rejected')
    reversed_bank = mgr.build_50_voice_bank(vault, list(reversed(range(50))))
    ok(reversed_bank['voices'][0]['source_index']==49, 'custom 50-voice ordering recorded')
    m=mgr.manifest(vault)
    ok(m['dx7_50_bank_built'] and not m['hardware_write_approved'], 'bank manifest and physical lock')
    project=d/'project.bbp';project.write_bytes(b'B-BOY PROJECT RECORD\x00')
    stageas.stage_project_backup(vault,project)
    backup=d/'backup.zip';result=mgr.archive(vault,backup)
    ok(result['verified'] and backup.is_file(),'real archived audio and projects')
    restored=d/'restored';res=mgr.restore(backup,restored)
    ok(res['verified'] and res['device_untouched'], 'restore to a NEW folder verified')
    ok((restored/'phrases/A.ulaw').read_bytes()==(vault/'phrases/A.ulaw').read_bytes(), 'audio byte-identical restored')
    ok((restored/'fm_library/voices_50.vmem').read_bytes()==(vault/'fm_library/voices_50.vmem').read_bytes(), '50 voices byte-identical restored')
    ok(mgr.manifest(restored)==mgr.manifest(vault), 'all archive asset hashes match')
    rejects(lambda:mgr.restore(backup,restored), 'existing folder never overwritten')
    rejects(lambda:mgr.archive(vault,backup), 'existing backup never overwritten')
    # Modify one extracted sample then try to rearchive: hash mismatch must fail.
    damaged=restored/'phrases/A.ulaw'; raw=damaged.read_bytes(); damaged.write_bytes(bytes([raw[0]^1])+raw[1:])
    rejects(lambda:mgr.archive(restored,d/'corrupt.zip'), 'corrupt sample rejected before backup')
    # Construct a malicious backup from known-good manifest, inject traversal.
    badzip=d/'traversal.zip'
    with zipfile.ZipFile(badzip,'w') as z:
        with zipfile.ZipFile(backup) as src:
            z.writestr('swap_manifest.json', src.read('swap_manifest.json'))
        z.writestr('phrases/../../bad.txt',b'wrong')
    rejects(lambda:mgr.restore(badzip,d/'escaped'), 'path traversal rejected')
    ok(not (d/'bad.txt').exists(), 'path traversal never created file')
    # Correct ZIP CRC but tampered data: manifest SHA catches it.
    altered=d/'altered.zip'
    with zipfile.ZipFile(backup) as orig,zipfile.ZipFile(altered,'w') as out:
        for name in orig.namelist():
            b=orig.read(name)
            if name=='phrases/A.ulaw': b=b'Q'+b[1:]
            out.writestr(name,b)
    rejects(lambda:mgr.restore(altered,d/'altered-restore'), 'SHA rejects tampered archive even with valid ZIP CRC')
    ok(not (d/'altered-restore').exists(), 'corrupt archive never creates destination')
    # Zip file attributes that declare symlinks must never be extracted.
    symlink=d/'symlink.zip'
    with zipfile.ZipFile(symlink,'w') as z:
        i=zipfile.ZipInfo('phrases/link');i.create_system=3
        i.external_attr=(stat.S_IFLNK | 0o777)<<16
        z.writestr(i,'/etc/passwd')
        z.writestr('swap_manifest.json',b'{}')
    rejects(lambda:mgr.restore(symlink,d/'symlink-restore'), 'ZIP symlink rejected')
    ok(not (d/'symlink-restore').exists(), 'symlink archive never creates destination')
print('STAGE AT COMPANION INTEGRATION:',len(checks),'CHECKS PASS')
for x in checks: print('PASS',x)
