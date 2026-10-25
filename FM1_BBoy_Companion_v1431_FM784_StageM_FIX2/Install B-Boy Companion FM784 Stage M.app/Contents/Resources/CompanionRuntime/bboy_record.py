#!/usr/bin/env python3
"""Optional interface/virtual-loopback recording, no FM-1 USB involvement."""
from __future__ import annotations
from pathlib import Path
import array
import threading
import wave
import sys
import subprocess
import importlib
import platform
import site
import json
import os
import tempfile
import shutil
import math

SAMPLE_RATE=44100
MAX_SECONDS=60


def audio_dependency_path() -> Path:
    """Per-user, per-interpreter/architecture packages visible to Finder-launched apps.

    Unlike pip --user, this folder is explicit even if macOS disables user-site.
    No packages are installed in the .app bundle or system Python.
    """
    v=sys.version_info
    return (Path.home()/'Library'/'Application Support'/'B-Boy Companion'/
            'Audio Support'/f'python{v.major}.{v.minor}-{platform.machine()}'/'site-packages')


def activate_audio_dependencies(path:Path|None=None) -> Path:
    target=Path(path) if path is not None else audio_dependency_path()
    if target.is_dir() and str(target) not in sys.path:
        sys.path.insert(0,str(target))
        importlib.invalidate_caches()
    return target


# Called at import time, before any sounddevice imports or GUI device queries.
activate_audio_dependencies()


def _sounddevice():
    activate_audio_dependencies()
    try:
        import sounddevice as sd
        return sd
    except ModuleNotFoundError as exc:
        if exc.name=='sounddevice':
            raise RuntimeError(
                'sounddevice is not importable from this Python. Choose "Set Up Audio Support" '
                'to repair the app-private installation. '
                f'Python: {sys.executable}; audio folder: {audio_dependency_path()}'
            ) from exc
        raise RuntimeError(
            f'sounddevice is present but dependency {exc.name!r} is missing: {exc}. '
            'Choose "Set Up Audio Support" to repair the complete audio backend.'
        ) from exc
    except (ImportError, OSError) as exc:
        hint=(' NumPy has the WRONG CPU architecture for this Python. '
              'Use Set Up Audio Support to install compatible x86_64/arm64 wheels.'
              if 'incompatible architecture' in str(exc) or
              'numpy C-extensions failed' in str(exc) else '')
        raise RuntimeError(
            f'sounddevice could not load its native audio dependencies: '
            f'{type(exc).__name__}: {exc}.{hint} Choose "Set Up Audio Support" for repair.'
        ) from exc
    except Exception as exc:
        raise RuntimeError(
            f'Audio backend failed in {sys.executable}: {type(exc).__name__}: {exc}' 
        ) from exc


def capture_diagnostics() -> str:
    """Report actual runtime and backend failure; never mask a nested ImportError."""
    parts=[f'Native macOS host permission: {os.environ.get("BBOY_NATIVE_MIC_STATUS", "not checked (legacy launcher)")}', f'Python: {sys.executable}', f'Version: {sys.version.split()[0]}',
           f'Architecture: {platform.machine()}',
           f'App audio folder: {audio_dependency_path()}',
           f'Audio folder exists: {audio_dependency_path().is_dir()}',
           f'Python user site enabled: {site.ENABLE_USER_SITE}',
           f'Audio folder on import path: {str(audio_dependency_path()) in sys.path}']
    try:
        spec=importlib.util.find_spec('numpy')
        parts.append('NumPy location (before import): '+str(spec.origin if spec else 'not installed'))
    except Exception as exc:
        parts.append('NumPy location error: '+str(exc))
    try:
        sd=_sounddevice()
        parts.append(f'sounddevice: {getattr(sd, "__version__", "installed")}')
        all_devices=sd.query_devices()
        ins=[f'  {i}: {d["name"]} ({int(d["max_input_channels"])} inputs)'
             for i,d in enumerate(all_devices) if int(d['max_input_channels'])>0]
        parts.append('Input devices: '+str(len(ins)))
        parts+=ins or ['  No CoreAudio input devices returned.']
        if not ins:
            parts.append('Check Audio MIDI Setup, interface connection, and USB hub.')
    except Exception as exc:
        parts.append(f'ACTUAL AUDIO ERROR: {type(exc).__name__}: {exc}')
        parts.append('Use Set Up Audio Support to repair the app-private backend. '
                     'If this still fails, share this entire diagnostics message.')
    parts.append('Microphone permission: macOS System Settings > Privacy & Security > '
                 'Microphone. It is normally requested when recording starts.')
    return '\n'.join(parts)


# A fresh, isolated subprocess is essential: the running Tk/Python process may
# have cached broken user-site NumPy modules, and pip success proves nothing
# about compiled machine architecture.
AUDIO_VERIFY_SCRIPT = r"""
import json, platform, sys
sys.path.insert(0, sys.argv[1])
import numpy
from numpy._core import _multiarray_umath
import sounddevice
import cffi
all_devices = sounddevice.query_devices()
inputs = [dict(name=str(d['name']), channels=int(d['max_input_channels']))
          for d in all_devices if int(d['max_input_channels']) > 0]
print('BBOY_AUDIO_OK:'+json.dumps({'architecture':platform.machine(),
    'numpy':numpy.__version__, 'numpy_file':numpy.__file__,
    'sounddevice':getattr(sounddevice,'__version__','installed'),
    'total_devices':len(all_devices), 'inputs':inputs}))
"""


def probe_audio_install(python_executable, folder, *, runner=subprocess.run):
    """Test NumPy's native extension and CoreAudio in a CLEAN same-arch interpreter.

    Python -I -S excludes ALL site-packages, while the private folder is added
    deliberately. Never trust a pip exit status, or an import cached by Tk.
    """
    cmd=[str(python_executable),'-I','-S','-c',AUDIO_VERIFY_SCRIPT,str(folder)]
    result=runner(cmd,capture_output=True,text=True,timeout=40,check=False)
    if result.returncode:
        err=(result.stderr or result.stdout or 'No diagnostic available').strip()[-4000:]
        raise RuntimeError('Audio verification failed in a clean Python process. '
                           'Check that NumPy and Python are the SAME architecture.\n'+err)
    for line in result.stdout.splitlines():
        if line.startswith('BBOY_AUDIO_OK:'):
            data=json.loads(line[len('BBOY_AUDIO_OK:'):])
            numpy_file=Path(data.get('numpy_file','')).resolve()
            folder=Path(folder).resolve()
            if not numpy_file.is_relative_to(folder):
                raise RuntimeError('Audio verification imported NumPy from OUTSIDE '
                                   f'the private folder: {numpy_file}')
            return data
    raise RuntimeError('Audio probe returned success but no verified device data.')


def _replace_private_audio_folder(target:Path, staged:Path):
    """Only swap Companion's private dependency directory, never user's site."""
    backup=target.parent/(target.name+'.previous')
    if backup.exists():
        shutil.rmtree(backup)
    had_old=target.exists()
    if had_old:
        os.replace(target,backup)
    try:
        os.replace(staged,target)
    except Exception:
        if had_old and backup.exists():os.replace(backup,target)
        raise
    if backup.exists():shutil.rmtree(backup)


def install_audio_support(*, runner=subprocess.run, python_executable=None,
                          target_dir=None, verify=True, probe_runner=subprocess.run):
    """Explicitly repair NumPy AND PortAudio in a matching private environment.

    Python executable determines pip's x86_64/arm64 wheel selection. Never
    attempt to alter or uninstall global NumPy or Apple Python packages.
    The new packages are verified before we replace our own current folder.
    """
    py=str(python_executable or sys.executable)
    target=Path(target_dir) if target_dir is not None else audio_dependency_path()
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='audio-staging-',dir=str(target.parent)) as work:
        stage=Path(work)/'site-packages'
        stage.mkdir()
        cmd=[py,'-m','pip','install','--disable-pip-version-check','--no-input',
             '--no-cache-dir','--only-binary=:all:','--ignore-installed',
             '--target',str(stage),'numpy','sounddevice','cffi']
        result=runner(cmd,capture_output=True,text=True,timeout=240,check=False)
        if result.returncode:
            raise RuntimeError('Audio dependency installation failed:\n'+
                               (result.stderr or result.stdout or
                                f'pip exit {result.returncode}')[-4000:])
        if not verify:
            return result.stdout[-1200:]
        if Path(py).resolve()!=Path(sys.executable).resolve():
            raise RuntimeError('Packages installed for a different Python. '
                               'Reopen Companion and run the repair from there.')
        data=probe_audio_install(py,stage,runner=probe_runner)
        _replace_private_audio_folder(target,stage)
    # We DO NOT import NumPy in this already-running process because an old,
    # broken import may have poisoned sys.modules. Reopen the app instead.
    return (f'Audio support VERIFIED for Python {sys.version.split()[0]} '
            f'({data["architecture"]}). NumPy {data["numpy"]} and CoreAudio work '
            f'in a clean process. {len(data["inputs"])} input devices found. '
            'Close and reopen Companion to activate the repaired backend.')


def list_inputs()->list[dict]:
    sd=_sounddevice()
    return [{'id':i,'name':str(d['name']),'channels':int(d['max_input_channels'])} for i,d in enumerate(sd.query_devices()) if int(d['max_input_channels'])>0]


def scan_input_channels(device_id: int, seconds: float = 5.0, *, stop=None, progress=None) -> dict:
    """Read and meter every exposed input independently; no audio file or device writes.

    PortAudio returns channels 1..N in order. Scanning all inputs at once
    diagnoses wrong channel selection without silently mixing out-of-phase
    loopback L/R channels together. A silent result alone DOES NOT prove TCC
    denial; source routing and privacy permissions require external checks.
    """
    sd = _sounddevice()
    devices = list_inputs()
    matching = [d for d in devices if d['id'] == device_id]
    if not matching:
        raise ValueError('Selected input device disappeared')
    device = matching[0]
    channel_count = device['channels']
    if not 1 <= channel_count <= 64:
        raise ValueError('Unsupported input channel count for scan')
    if not 0.5 <= seconds <= 15:
        raise ValueError('Scan duration must be between 0.5 and 15 seconds')
    samplerate = choose_sample_rate(sd,device_id,channel_count)
    frames_cap = max(1,round(samplerate*seconds))
    sumsquares = [0.0]*channel_count
    peaks = [0.0]*channel_count
    nonzero = [0]*channel_count
    invalid = [0]*channel_count
    frames = 0
    overflows = 0
    with sd.InputStream(samplerate=samplerate,blocksize=1024,device=device_id,
                        channels=channel_count,dtype='float32') as stream:
        while frames < frames_cap and not (stop and stop.is_set()):
            chunk, overflow = stream.read(min(1024,frames_cap-frames))
            if overflow:
                overflows += 1
            for row in chunk:
                for i in range(channel_count):
                    value = float(row[i])
                    if not math.isfinite(value):
                        invalid[i] += 1
                        continue
                    magnitude = abs(value)
                    peaks[i] = max(peaks[i],magnitude)
                    sumsquares[i] += value*value
                    if magnitude > 0.0002:
                        nonzero[i] += 1
            frames += len(chunk)
            if progress:
                progress(frames/samplerate)
    if frames < 64:
        raise RuntimeError('Input scan did not receive sufficient audio frames')
    channels=[]
    for i in range(channel_count):
        rms = math.sqrt(sumsquares[i]/frames)
        pk = peaks[i]
        channels.append({'channel':i+1,'peak':pk,'peak_dbfs':20*math.log10(pk) if pk else None,
                         'rms':rms,'rms_dbfs':20*math.log10(rms) if rms else None,
                         'active':pk >= 0.0002,'nonzero_frames':nonzero[i],
                         'invalid_frames':invalid[i]})
    return {'device_id':device_id,'device_name':device['name'],'channel_count':channel_count,
            'sample_rate':samplerate,'seconds':frames/samplerate,'frames':frames,
            'overflows':overflows,'channels':channels,
            'active_channels':[ch['channel'] for ch in channels if ch['active']]}


def format_channel_scan(result:dict) -> str:
    """A complete copyable signal report without storing any captured audio."""
    def db(x):
        return f'{x:+.1f} dBFS' if x is not None else '-inf dBFS'
    lines=['B-BOY COMPANION v0.12.5 — RAW INPUT-CHANNEL SCAN',
           f'Python: {sys.executable}',f'Architecture: {platform.machine()}',
           f'Device: {result["device_id"]}: {result["device_name"]}',
           f'Channels exposed: {result["channel_count"]}',
           f'Capture: {result["sample_rate"]} Hz, {result["seconds"]:.2f} seconds, '
           f'{result["frames"]} frames, {result["overflows"]} input overflows',
           'No audio files created. This only reads audio and measures levels.',
           'CONTROL: User confirms EVO loopback records successfully in QuickTime Player.',
           'CHANNEL   PEAK             RMS               ACTIVE (> -74 dBFS approx)']
    for ch in result['channels']:
        lines.append(f'{ch["channel"]:02d}        {db(ch["peak_dbfs"]):<16} '
                     f'{db(ch["rms_dbfs"]):<17} {"YES" if ch["active"] else "NO"} '
                     f'(nonzero frames={ch["nonzero_frames"]}, invalid={ch["invalid_frames"]})')
    if not result['active_channels']:
        lines += ['ALL INPUT CHANNELS APPEAR SILENT.',
                  'This does NOT establish whether macOS privacy blocked input or the EVO has no routed signal.',
                  'QuickTime has ALREADY recorded EVO loopback successfully on this Mac.',
                  'If Companion alone reports all silence, check Companion/Python microphone authorisation and capture routing.',
                  'No changes to EVO routing are requested by this test.']
    else:
        lines += ['ACTIVE CHANNELS: '+', '.join(str(c) for c in result['active_channels']),
                  'Select those channels in Companion; loopback may not be on channels 3+4.']
    return '\n'.join(lines)


def resolve_channels(channel, available: int) -> tuple[int, ...]:
    """Validate a 1-based UI choice converted to zero-based channel indices.

    A single int records one input; a tuple of two distinct ints averages
    the two inputs to mono (L+R)/2. This is not a sum that adds 6 dB.
    """
    if isinstance(channel, bool):
        raise ValueError('Channel selection must be an input number or stereo pair')
    if isinstance(channel, int):
        channels = (channel,)
    elif isinstance(channel, (tuple, list)) and len(channel) == 2 and all(
            isinstance(c, int) and not isinstance(c, bool) for c in channel):
        channels = tuple(channel)
    else:
        raise ValueError('Channel selection must be one input or two inputs')
    if len(set(channels)) != len(channels) or any(c < 0 or c >= available for c in channels):
        raise ValueError('Channel not available on selected input device')
    return channels


def recommended_device_index(devices: list[dict]) -> int:
    """Choose the EVO 4 when connected rather than selecting the Mac mic."""
    import re
    for i, device in enumerate(devices):
        if re.search(r'\bevo\s*4\b', device['name'], re.I) and device['channels'] >= 4:
            return i
    for i, device in enumerate(devices):
        if re.search(r'\bevo\s*4\b', device['name'], re.I):
            return i
    return 0


def preferred_capture(channels: int, device_name: str):
    """Offer EVO 4 loopback 3/4 first; leave other interfaces on input 1."""
    import re
    if channels >= 4 and re.search(r'\bevo\s*4\b', device_name, re.I):
        return (2, 3)
    return 0


def choose_sample_rate(sd, device_id: int, required_channels: int) -> int:
    """Capture at 44.1k or try 48k if device doesn't allow 44.1k.

    WAV header stores actual rate so sampler conversion remains correct.
    Older sounddevice substitutes used by offline tests can omit the probe.
    """
    validate = getattr(sd, 'check_input_settings', None)
    if validate is None:
        return SAMPLE_RATE
    errors=[]
    for rate in (SAMPLE_RATE,48000):
        try:
            validate(device=device_id,channels=required_channels,
                     samplerate=rate,dtype='float32')
            return rate
        except Exception as exc:
            errors.append(f'{rate}Hz: {exc}')
    raise RuntimeError('The interface declined the requested recording channels at both 44.1 and 48 kHz. '
                       'Try Audio MIDI Setup, or close another app using the EVO 4. '                       + ' | '.join(errors))


def record(path:Path,device_id:int,channel,seconds:float,stop:threading.Event,progress=None)->dict:
    """Record 16-bit mono WAV at 44.1k. Channel int or pair is zero-indexed.

    For a stereo pair (e.g. (2, 3) for hardware channels 3+4), both inputs
    are averaged into mono, never added at full scale. Recording requests
    all channels through the highest index because PortAudio/sounddevice
    InputStream maps sequentially from input channel 1.

    stop may be set from Tk main thread. No monitoring (avoids feedback).
    """
    sd=_sounddevice()
    if not 0<seconds<=MAX_SECONDS:raise ValueError('Recording length must be 1..60 seconds')
    devices=list_inputs()
    matching=[d for d in devices if d['id']==device_id]
    if not matching:raise ValueError('Input device disappeared')
    selected=resolve_channels(channel,matching[0]['channels'])
    samplerate=choose_sample_rate(sd,device_id,max(selected)+1)
    frames_cap=round(samplerate*seconds)
    frames=0
    peak_total=0.0
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    # Blocking reads on a worker (not the audio callback) prevent Tk/PortAudio
    # reentrancy and avoid building a full unbounded in-memory recording.
    # Audio must always become a single mono WAV for the A/B/C editor.
    with wave.open(str(path),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(samplerate)
        with sd.InputStream(samplerate=samplerate,blocksize=1024,device=device_id,
                            channels=max(selected)+1,dtype='float32') as stream:
            while frames<frames_cap and not stop.is_set():
                chunk,overflowed=stream.read(min(1024,frames_cap-frames))
                samples=array.array('h',(
                    max(-32768,min(32767,int(round(
                        (sum(float(row[c]) for c in selected) / len(selected))*32767
                    )))) for row in chunk))
                import sys
                if sys.byteorder!='little':samples.byteswap()
                w.writeframesraw(samples.tobytes())
                frames+=len(samples)
                peak=max((abs(v) for v in samples),default=0)/32768.0
                peak_total=max(peak_total,peak)
                if progress:progress(frames/samplerate,bool(overflowed),peak)
    if frames<64:
        path.unlink(missing_ok=True)
        raise ValueError('No usable audio recorded')
    return {'path':str(path),'seconds':frames/samplerate,'rate':samplerate,'peak':peak_total,
            'channel':selected[0]+1 if len(selected)==1 else [c+1 for c in selected],
            'mix':'stereo-to-mono average' if len(selected)==2 else 'single input'}
