"""Single-session project + sound capture using the existing FM821 readers.
Not an atomic hardware snapshot; user must leave playback/editing stopped.
No writer, firmware install or bootloader operation. Exclusive USB ownership
is a caller requirement (standalone CLI: close all other MIDI applications).
"""
from pathlib import Path
import tempfile
import bboy_beta183_complete_project as full
import bboy_beta137_project_backup as project
import bboy_beta182_fm821_drum_readonly as sound
import bboy_beta179_fm821_readonly_backup as archive
import bboy_usb as usb

def capture(destination,input_name,output_name,progress=lambda *a:None,
            *,read_song=None,read_sounds=None,identity=None):
    target=Path(destination).expanduser()
    full.need(target.suffix==".bboyproj" and target.parent.is_dir() and
              not target.parent.is_symlink() and not target.exists() and
              not target.is_symlink(),"choose a new .bboyproj destination")
    read_song=read_song or project.get_from_device
    read_sounds=read_sounds or sound.read_connected
    identity=identity or usb.probe_identity
    def check():
        full.need(identity(input_name,output_name)=="FM-1_821","expected installed FM821")
    check()
    progress("Reading saved song",0,1)
    before,bank=read_song(input_name,output_name,
                           lambda done,total:progress("Song before",done,total))
    full.sync.parse_bbp1(before,bank)
    data=read_sounds(input_name,output_name,progress)
    progress("Rechecking saved song",0,1)
    after,after_bank=read_song(input_name,output_name,
                               lambda done,total:progress("Song after",done,total))
    full.need(before==after and bank==after_bank,
              "saved song changed during capture; no complete project published")
    check()
    # Existing validator independently checks all sound payloads and CRCs.
    archive.validate(data)
    with tempfile.TemporaryDirectory(prefix="bboy-capture-") as directory:
        root=Path(directory)
        library=root/"sounds";library.mkdir()
        saved=archive.save_snapshot(library,"Complete Project",data)
        src=root/"song.bboyproj"
        full.legacy.save_file(src,before)
        result=full._create(src,saved,target,full.CAPTURE_PROVENANCE)
    return result
