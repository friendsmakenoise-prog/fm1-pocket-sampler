"""Stage AT: verified, offline FM-1 sound-vault operations.

Adds exactly 50 DX7 bulk voices, complete archive validation and an atomic
restore-to-new-folder operation. No MIDI/USB/device I/O; no flash permissions.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import tempfile
import zipfile

import bboy_swap_staging as staging

FORMAT = 'BBOY-SWAP-AT1'
MAX_ENTRIES = 512
MAX_FILE = 50_000_000
MAX_TOTAL = 160_000_000
KNOWN = {'phrases', 'drums', 'fm_syx', 'bass', 'projects', 'fm_library'}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError('STAGE AT STOP: ' + message)


def _voice_name(raw: bytes) -> str:
    check(len(raw) == 128, 'DX7 voice is not 128 bytes')
    return ''.join(chr(v) if 32 <= v < 127 else ' ' for v in raw[118:128]).strip() or '(unnamed)'


def build_50_voice_bank(root: Path, selected: list[int] | None = None) -> dict:
    """Map 50 of the real staged DX7 VMEM voices, no synthesized placeholders."""
    root = staging.safe_root(root)
    source_files = sorted((root / 'fm_syx').glob('*.syx'))
    voices = []
    for p in source_files:
        check(p.is_file() and not p.is_symlink(), 'unsafe DX7 source')
        raw = p.read_bytes()
        bank = staging.parse_dx7_bulk(raw)
        for i, voice in enumerate(bank):
            voices.append({'data': voice, 'name': _voice_name(voice),
                           'source': p.name, 'source_index': i,
                           'sha256': sha(voice)})
    check(len(voices) >= 50, 'at least 50 valid staged DX7 bulk voices required')
    indices = list(range(50)) if selected is None else list(selected)
    check(len(indices) == 50 and len(set(indices)) == 50 and
          all(type(i) is int and 0 <= i < len(voices) for i in indices),
          'select exactly 50 different existing voice indices')
    chosen = [voices[i] for i in indices]
    packed = b''.join(x['data'] for x in chosen)
    check(len(packed) == 6400, 'unexpected packed voice library size')
    report = {'format': 'DX7-VMEM-50-AT1', 'voice_count': 50, 'bytes': len(packed),
              'sha256': sha(packed),
              'device_load_enabled': False,
              'voices': [{'preset': n + 1, 'name': v['name'], 'source': v['source'],
                          'source_index': v['source_index'], 'sha256': v['sha256']}
                         for n, v in enumerate(chosen)]}
    staging.put(root, 'fm_library/voices_50.vmem', packed)
    staging.put(root, 'fm_library/voices_50.json',
                (json.dumps(report, sort_keys=True, indent=2) + '\n').encode())
    return report


def manifest(root: Path) -> dict:
    root = staging.safe_root(root)
    base = staging.manifest(root)  # validates A/B/C, pads and complete SysEx banks
    details = dict(base['files'])
    voices = root / 'fm_library/voices_50.vmem'
    mapping = root / 'fm_library/voices_50.json'
    if voices.exists() or mapping.exists():
        check(voices.is_file() and mapping.is_file() and
              not voices.is_symlink() and not mapping.is_symlink(),
              'incomplete/unsafe DX7 50-voice pair')
        contents = voices.read_bytes()
        info = json.loads(mapping.read_text())
        check(len(contents) == 6400 and info.get('format') == 'DX7-VMEM-50-AT1' and
              info.get('voice_count') == 50 and info.get('sha256') == sha(contents) and
              len(info.get('voices', [])) == 50,
              'DX7 library data/manifest mismatch')
        for i, entry in enumerate(info['voices']):
            check(entry.get('preset') == i + 1 and
                  entry.get('sha256') == sha(contents[128 * i:128 * (i + 1)]),
                  'DX7 voice index/hash mismatch')
        for path in (voices, mapping):
            rel = path.relative_to(root).as_posix()
            blob = path.read_bytes()
            details[rel] = {'sha256': sha(blob), 'bytes': len(blob)}
    return {'format': FORMAT, 'files': details,
            'slots_staged': base['slots_staged'],
            'drum_pads_staged': base['drum_pads_staged'],
            'dx7_voices_available': base['dx7_voices_available'],
            'dx7_50_bank_built': voices.exists(),
            'hardware_transfer_enabled': False,
            'on_device_backup_authority': False,
            'hardware_write_approved': False}


def _check_member(info: zipfile.ZipInfo) -> str:
    name = info.filename
    p = PurePosixPath(name)
    check(not name.startswith('/') and '\\' not in name and
          len(p.parts) >= 2 and p.parts[0] in KNOWN and
          all(x not in ('', '.', '..') for x in p.parts) and
          name == p.as_posix() and not info.is_dir(),
          'illegal archive path: ' + name)
    mode = (info.external_attr >> 16) & 0o170000
    check(mode in (0, stat.S_IFREG), 'symlink or special archive member: ' + name)
    check(info.file_size <= MAX_FILE, 'excessive individual asset size')
    return name


def _load_verified_archive(archive: Path) -> tuple[dict, dict[str, bytes]]:
    archive = Path(archive).expanduser()
    check(archive.is_file() and not archive.is_symlink(), 'backup ZIP missing')
    files: dict[str, bytes] = {}
    with zipfile.ZipFile(archive) as z:
        members = z.infolist()
        check(1 <= len(members) <= MAX_ENTRIES, 'excessive archive entries')
        check(sum(i.file_size for i in members) <= MAX_TOTAL, 'archive too large')
        check(z.testzip() is None, 'archive CRC error')
        for info in members:
            if info.filename == 'swap_manifest.json':
                check(info.file_size <= 1_000_000 and
                      info.filename not in files, 'bad/duplicate manifest')
                files[info.filename] = z.read(info)
            else:
                name = _check_member(info)
                check(name not in files, 'duplicate archive file: ' + name)
                files[name] = z.read(info)
    check('swap_manifest.json' in files, 'missing backup manifest')
    metadata = json.loads(files.pop('swap_manifest.json'))
    check(metadata.get('format') == FORMAT and
          metadata.get('hardware_transfer_enabled') is False and
          metadata.get('on_device_backup_authority') is False and
          metadata.get('hardware_write_approved') is False,
          'unexpected/unsafe backup manifest format or permissions')
    listed = metadata.get('files')
    check(isinstance(listed, dict) and set(listed) == set(files),
          'backup contents differ from manifest')
    for name, blob in files.items():
        props = listed[name]
        check(props.get('sha256') == sha(blob) and props.get('bytes') == len(blob),
              'asset hash mismatch: ' + name)
    return metadata, files


def archive(root: Path, target: Path) -> dict:
    """Build a self-contained offline vault backup and verify it before success."""
    root = staging.safe_root(root)
    target = Path(target).expanduser().resolve()
    check(not target.is_relative_to(root) and target != root and not target.exists(),
          'target must be a fresh ZIP outside vault')
    check(target.parent.is_dir(), 'archive parent folder missing')
    info = manifest(root)
    paths = sorted(root.rglob('*'))
    for path in paths:
        check(not path.is_symlink(), 'vault contains symlink')
        if path.is_file():
            relative = path.relative_to(root).as_posix()
            if relative == 'swap_manifest.json':
                continue
            check(relative in info['files'], 'unexpected untracked vault file: ' + relative)
    items = sorted(info['files'])
    check(len(items) + 1 <= MAX_ENTRIES, 'vault too large')
    fd, tmp = tempfile.mkstemp(prefix='.bboy-archive-', suffix='.zip', dir=target.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('swap_manifest.json', json.dumps(info, sort_keys=True, indent=2) + '\n')
            for rel in items:
                z.write(root / rel, rel)
        _load_verified_archive(Path(tmp))
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return {'archive': str(target), 'assets': len(items),
            'sha256': sha(target.read_bytes()), 'verified': True,
            'hardware_backup_authority': False}


def restore(backup: Path, destination: Path) -> dict:
    """Never overwrite a current vault; validate before publishing new one."""
    expected, files = _load_verified_archive(backup)
    destination = Path(destination).expanduser().resolve()
    check(not destination.exists() and destination.parent.is_dir(),
          'restore destination must be NEW and parent must exist')
    tmp = Path(tempfile.mkdtemp(prefix='.bboy-restore-', dir=destination.parent))
    try:
        for name, data in files.items():
            target = tmp / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        actual = manifest(tmp)
        check(actual == expected, 'restored content differs from authenticated manifest')
        os.replace(tmp, destination)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp)
    return {'restored_to': str(destination), 'files': len(files),
            'verified': True, 'device_untouched': True,
            'hardware_backup_authority': False}


def cli() -> None:
    parser = argparse.ArgumentParser(description='FM-1 swap vault: OFFLINE ONLY, no USB/MIDI')
    parser.add_argument('--vault', type=Path,
                        default=Path.home() / 'Documents/B-Boy Swap Vault')
    cmds = parser.add_subparsers(dest='cmd', required=True)
    bank = cmds.add_parser('fm50', help='build exact 50-preset bank from staged DX7 .syx')
    bank.add_argument('--indices', help='comma-separated 50 distinct zero-based voice indices')
    cmds.add_parser('status')
    ar = cmds.add_parser('backup'); ar.add_argument('output_zip', type=Path)
    rs = cmds.add_parser('restore'); rs.add_argument('input_zip', type=Path); rs.add_argument('new_vault', type=Path)
    args = parser.parse_args()
    if args.cmd == 'restore':
        result = restore(args.input_zip, args.new_vault)
    elif args.cmd == 'fm50':
        idx = None if args.indices is None else [int(x) for x in args.indices.split(',')]
        result = build_50_voice_bank(args.vault, idx)
    elif args.cmd == 'backup':
        result = archive(args.vault, args.output_zip)
    else:
        result = manifest(args.vault)
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    cli()
