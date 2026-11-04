"""Offline DX7 individual-voice import for the existing FM811 BK11 bank workflow.

Never talks to a device. Requires an authentic 8KiB BK11 *base* bank; preserves
its exact 128-ID map and every unselected voice. Creates a unique local image
that must still pass the existing Companion's confirmed DX7 transfer gate.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import struct
import tempfile
import zlib

import bboy_dx7_wire as wire

FRAME = 4104
OUT_DIR = Path.home() / 'Documents/FM1 B-Boy/DX7 Prepared Banks'


class PatchError(ValueError):
    pass


def require(ok, msg):
    if not ok:
        raise PatchError(msg)


def _read_file(path, limit):
    path = Path(path).expanduser()
    require(path.is_file() and not path.is_symlink(), 'Missing or symlinked file: ' + str(path))
    require(0 < path.stat().st_size <= limit, 'Unexpected file size: ' + str(path))
    return path.read_bytes()


def _decode(voice):
    """Unpack DX7 VMEM solely to validate imported parameters, not to edit them."""
    require(len(voice) == 128, 'DX7 voice must be 128 bytes')
    v = bytearray(155)
    for op in range(6):
        p, u = op * 17, op * 21
        v[u:u+11] = voice[p:p+11]
        v[u+11] = voice[p+11] & 3
        v[u+12] = (voice[p+11] >> 2) & 3
        v[u+13] = voice[p+12] & 7
        v[u+14] = voice[p+13] & 3
        v[u+15] = (voice[p+13] >> 2) & 7
        v[u+16] = voice[p+14]
        v[u+17] = voice[p+15] & 1
        v[u+18] = (voice[p+15] >> 1) & 31
        v[u+19] = voice[p+16]
        v[u+20] = (voice[p+12] >> 3) & 15
    v[126:135] = voice[102:111]
    v[135] = voice[111] & 7
    v[136] = (voice[111] >> 3) & 1
    v[137:141] = voice[112:116]
    v[141] = voice[116] & 1
    v[142] = (voice[116] >> 1) & 7
    v[143] = (voice[116] >> 4) & 7
    v[144] = voice[117]
    v[145:155] = voice[118:128]
    limits = (99,99,99,99,99,99,99,99,99,99,99,3,3,7,3,7,99,1,31,99,14)
    for op in range(6):
        for k, maximum in enumerate(limits):
            require(v[op*21+k] <= maximum, f'Invalid DX7 operator {op+1}, field {k}')
    globals_limits = [99]*8 + [31,7,1] + [99]*4 + [1,5,7,48]
    for k, maximum in enumerate(globals_limits):
        require(v[126+k] <= maximum, f'Invalid DX7 global field {k}')


def parse_syx(path):
    raw = _read_file(path, 2 * FRAME)
    require(len(raw) in (FRAME, 2 * FRAME),
            'Select one or two consecutive standard Yamaha DX7 32-voice bulk frames (.syx)')
    voices = []
    for offset in range(0, len(raw), FRAME):
        frame = raw[offset:offset+FRAME]
        require(frame[:2] == b'\xf0\x43' and frame[2] <= 15 and
                frame[3:6] == b'\x09\x20\x00' and frame[-1] == 0xf7,
                'Unsupported Yamaha DX7 32-voice bulk frame')
        body = frame[6:4102]
        require(all(byte < 128 for byte in body) and
                ((sum(body) + frame[-2]) & 127) == 0,
                'Invalid DX7 7-bit data or Yamaha checksum')
        for index in range(0, 4096, 128):
            voice = body[index:index+128]
            _decode(voice)
            voices.append(voice)
    return voices


def voice_name(raw):
    return raw[118:128].decode('ascii', errors='replace').strip() or '(unnamed)'


def source_options(path):
    return [f'{i+1:02d}  {voice_name(voice)}' for i, voice in enumerate(parse_syx(path))]


def base_options(base):
    wire.inspect_bank(base)
    positions = base[64:192]
    bank = base[192:6592]
    return [(i+1, voice_name(bank[slot*128:(slot+1)*128]))
            for i, slot in enumerate(positions) if slot != 255]


def prepare(base_path, syx_path, source_index, target_preset, output_root=OUT_DIR):
    """Replace precisely one mapped preset, never shifting other preset IDs."""
    base = wire.read_bank(Path(base_path).expanduser())
    syx_path = Path(syx_path).expanduser()
    source = parse_syx(syx_path)
    require(type(source_index) is int and 0 <= source_index < len(source),
            'Choose a valid imported source voice')
    require(type(target_preset) is int and 1 <= target_preset <= 128,
            'Choose preset ID 1..128')
    target_slot = base[64 + target_preset - 1]
    require(target_slot != 255, 'Preset is not mapped in the Lean50 bank')
    new_voice = source[source_index]
    packed = bytearray(base[192:6592])
    previous = bytes(packed[target_slot*128:(target_slot+1)*128])
    packed[target_slot*128:(target_slot+1)*128] = new_voice
    image = bytearray(base)
    image[192:6592] = packed
    struct.pack_into('<I', image, 24, zlib.crc32(packed) & 0xffffffff)
    image[28:60] = hashlib.sha256(image[64:6592]).digest()
    struct.pack_into('<I', image, 60, zlib.crc32(image[:60]) & 0xffffffff)
    wire.inspect_bank(bytes(image))
    require(image[64:192] == base[64:192] and image[6592:] == base[6592:],
            'Preset map/padding unexpectedly changed')
    for i in range(50):
        if i != target_slot:
            require(image[192+128*i:192+128*(i+1)] == base[192+128*i:192+128*(i+1)],
                    'Unselected preset altered')
    root = Path(output_root).expanduser()
    require(not root.is_symlink(), 'Output directory cannot be symlinked')
    root.mkdir(parents=True, exist_ok=True)
    tag = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder = root / ('DX7_patch_' + tag)
    require(not folder.exists() and not folder.is_symlink(), 'Prepared bank already exists')
    with tempfile.TemporaryDirectory(prefix='.dx7_prepare_', dir=root) as tmp:
        staging = Path(tmp)
        (staging / 'prepared_dx7_bank.bin').write_bytes(image)
        (staging / 'source_bank.bin').write_bytes(base)
        (staging / 'source_patches.syx').write_bytes(_read_file(syx_path, 2 * FRAME))
        manifest = {
            'format': 'BBOY-DX7-PATCH-PREP-V1', 'target_preset_id': target_preset,
            'compact_slot': target_slot, 'imported_voice_number': source_index + 1,
            'imported_voice_name': voice_name(new_voice),
            'replaced_voice_name': voice_name(previous),
            'source_bank_sha256': wire.sha(base),
            'source_syx_sha256': wire.sha((staging / 'source_patches.syx').read_bytes()),
            'prepared_image_sha256': wire.sha(image),
            'all_other_49_voices_unchanged': True,
            'flash_or_device_access': False,
        }
        (staging / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        require(wire.read_bank(staging / 'prepared_dx7_bank.bin') == bytes(image),
                'Staged bank failed verification')
        shutil.move(str(staging), str(folder))
    return folder / 'prepared_dx7_bank.bin', manifest


def verify_prepared(image_path, data):
    """Return the expected previous physical-bank SHA for a prepared patch image."""
    image_path = Path(image_path).expanduser()
    require(image_path.name == 'prepared_dx7_bank.bin', 'Unexpected patch image filename')
    folder = image_path.parent
    manifest_file = folder / 'manifest.json'
    require(manifest_file.is_file() and not manifest_file.is_symlink(), 'Missing patch manifest')
    manifest = json.loads(manifest_file.read_text())
    require(manifest.get('format') == 'BBOY-DX7-PATCH-PREP-V1' and
            manifest.get('prepared_image_sha256') == wire.sha(data),
            'Patch manifest / output SHA mismatch')
    original = wire.read_bank(folder / 'source_bank.bin')
    require(manifest.get('source_bank_sha256') == wire.sha(original),
            'Patch base bank changed after preparation')
    source_syx = folder / 'source_patches.syx'
    voices = parse_syx(source_syx)
    require(manifest.get('source_syx_sha256') == wire.sha(source_syx.read_bytes()),
            'Original .syx archive has changed')
    target = manifest.get('target_preset_id')
    source_number = manifest.get('imported_voice_number')
    require(type(target) is int and 1 <= target <= 128 and
            type(source_number) is int and 1 <= source_number <= len(voices),
            'Patch selection manifest invalid')
    slot = original[64 + target - 1]
    require(slot != 255 and slot == manifest.get('compact_slot'),
            'Patch target no longer matches bank map')
    require(data[64:192] == original[64:192] and data[6592:] == original[6592:] and
            data[192+128*slot:192+128*(slot+1)] == voices[source_number-1],
            'Patch bank mapping/selected voice altered')
    for i in range(50):
        if i != slot:
            require(data[192+128*i:192+128*(i+1)] ==
                    original[192+128*i:192+128*(i+1)],
                    'Patch preparation would alter an unrelated voice')
    return wire.sha(original)
