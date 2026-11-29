#!/usr/bin/env python3
"""Export verified FM821 complete-project payloads for existing FM822 Companion.
Local files only. Never sends MIDI or changes a device. No fictitious backup
of an empty device: preserve the original archive and use existing guarded
initial-provisioning writers in the Transfers tab.
"""
from pathlib import Path
import argparse
import io
import os
import sys
import tempfile
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta183_complete_project as full
import bboy_beta124_abc_batch_restore as four

def export(project,parent):
    parent=Path(parent).expanduser()
    full.need(parent.is_dir() and not parent.is_symlink(),"choose an existing output folder")
    raw=full._read(Path(project).expanduser(),full.MAX_ARCHIVE)
    with tempfile.TemporaryDirectory(prefix=".bboy-verify-",dir=parent) as tmp:
        clone=Path(tmp)/"source.bboyproj";clone.write_bytes(raw)
        doc=full.verify(clone)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            blobs={name:z.read("sounds/"+name) for name in (*four.FILES,"manifest.json")}
            song=z.read(full.PROJECT)
        for name,blob in blobs.items():(Path(tmp)/name).write_bytes(blob)
        four.verify_archive(Path(tmp))
        songfile=Path(tmp)/"Song.bboyproj";songfile.write_bytes(song)
        full.legacy.open_file(songfile)
        dest=Path(tempfile.mkdtemp(prefix="B-Boy Restore Sources ",dir=parent))
        try:
            for name,blob in {**blobs,"Song.bboyproj":song}.items():
                with (dest/name).open("xb") as stream:stream.write(blob)
            four.verify_archive(dest)
            full.legacy.open_file(dest/"Song.bboyproj")
        except Exception:
            import shutil
            shutil.rmtree(dest)
            raise
    return dest

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project",type=Path,required=True)
    p.add_argument("--output-parent",type=Path,default=Path.home()/"Documents")
    p.add_argument("--show-in-finder",action="store_true")
    a=p.parse_args(argv)
    try:
        dest=export(a.project,a.output_parent)
        print("PASS: verified source banks and song exported to:",dest)
        print("Use existing Companion Transfers: Restore A/B/C batch, then DX7+Bass. Reboot; recall Song.bboyproj.")
        print("Original project unchanged. No device access or writes.")
        if a.show_in_finder:
            import subprocess
            subprocess.run(["open",str(dest)],check=True)
        return 0
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,zipfile.BadZipFile) as exc:
        print("STOP:",exc,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
