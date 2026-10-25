"""Optional TkDND window drop and macOS OpenDocument app-icon drop support."""
from __future__ import annotations
from pathlib import Path
AUDIO_EXTS={'.wav','.wave','.mp3','.aif','.aiff','.flac','.m4a','.ogg'}

def candidate_path(paths):
    """Select a valid local audio path from incoming drag list."""
    for raw in paths:
        p=Path(str(raw)).expanduser()
        if p.suffix.lower() in AUDIO_EXTS and p.is_file():return p
    raise ValueError('Drop a supported audio file (WAV, MP3, AIFF, FLAC, M4A or OGG).')

def setup(root,widgets,callback):
    """A macOS app-icon drop is received via Tk OpenDocument; window drop requires TkDND."""
    def dock_drop(*args):
        try:callback(candidate_path(args))
        except ValueError:pass
    if root.tk.call('tk','windowingsystem')=='aqua':
        root.createcommand('::tk::mac::OpenDocument',dock_drop)
    try:
        root.tk.eval('package require tkdnd')
    except Exception:
        return False
    for widget in widgets:
        try:
            widget.tk.call('tkdnd::drop_target','register',str(widget),'DND_Files')
            def on_drop(event):
                try:callback(candidate_path(root.tk.splitlist(event.data)))
                except ValueError:pass
            widget.bind('<<Drop>>',on_drop)
        except Exception:
            return False
    return True
