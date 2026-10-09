"""B-Boy Beta 5.3: source-locked 16-sound desktop kit -> mixed-rate G.711 u-law.

Requires only Python stdlib and the user-owned WAVs already in the local repo.
The SHA1s are Git blob IDs of the original files, not substitute data.
"""
from __future__ import annotations
import hashlib, math, struct, wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]  # tools/beta53 -> repository root
# Physical key 0..7 keep the proven hardware musical order.  New 8..15 follow.
# (physical key, actual voice slot, old/new symbol, WAV path, Git blob id, kHz target, display)
KIT = [
    (0, 7, 'KICK', '01_KICK_TIGHT.wav', 'a3075452994759031e89100f7f7756e4537ed5e5', 16000, 'KICK'),
    (1, 6, 'SNARE', '03_SNARE_DRY.wav', '56e5714043e4553aa44508b4c195a3740b6e3055', 16000, 'SNARE'),
    (2, 4, 'CHH', '06_CHH_TIGHT.wav', 'f24442372c9a908fa9004106d52398630035e57b', 24000, 'CHH'),
    (3, 3, 'OHH', '08_OHH.wav', 'b3412c75ff8f377092d516cc7536e429491451e8', 24000, 'OHH'),
    (4, 2, 'CONGA', '09_CONGA.wav', '54ff546e65e4937181a13d10787327bbd903d91d', 16000, 'CONGA'),
    (5, 5, 'CLAP', '05_CLAP.wav', '59c2d1ab3cb4a96c4cccf60e545064d55066517b', 16000, 'CLAP'),
    (6, 1, 'SHAKER', '11_SHAKER.wav', '69d73ccd5a9063279f12e4d1764f0ec925f411c5', 24000, 'SHAKER'),
    (7, 0, 'RIM', '12_RIM.wav', '170d3b81d4c500d21eb3c22eba30687b2777af94', 24000, 'RIM'),
    (8, 8, 'KICK_SUB', '02_KICK_SUB.wav', '1b71a32fc2dbd367ee45d81746d7d54e456c6191', 16000, 'K SUB'),
    (9, 9, 'SNARE_THICK', '04_SNARE_THICK.wav', 'e1a95b80b1e42da57d474e01bb2267595beed70b', 16000, 'S THICK'),
    (10, 10, 'CHH_LOFI', '07_CHH_LOFI.wav', 'a697b3e07d96970b49a24ae0ea12f6b7dd5f016c', 24000, 'CHH LOFI'),
    (11, 11, 'BONGO', '10_BONGO.wav', '62273de28ba818b0027d47ef1c3a75407e91e827', 16000, 'BONGO'),
    (12, 12, 'CRASH', '13_CRASH.wav', '42441b0b4648ff5df11a40da9de741fc805bdf05', 12000, 'CRASH'),
    (13, 13, 'RIDE', '14_RIDE.wav', 'd9d21f9d7a00ededb98423ae764148af24d00f5f', 24000, 'RIDE'),
    (14, 14, 'TRIANGLE', '15_TRIANGLE.wav', '00b0932c0da3bdb893ccb67316bb16cb21f3888b', 24000, 'TRI'),
    (15, 15, 'THUMBS', '16_THUMBS.wav', '0d93ab97b0c7c2f0f560b037f65a51d327142b03', 16000, 'THUMBS'),
]
assert len(KIT) == 16 and sorted(k[1] for k in KIT) == list(range(16))

def linear_to_ulaw(x: int) -> int:
    sign = 0x80 if x < 0 else 0
    if x < 0: x = -x
    x = min(x, 32635) + 0x84
    exponent, mask = 7, 0x4000
    while exponent > 0 and not (x & mask): exponent, mask = exponent - 1, mask >> 1
    mantissa = (x >> (exponent + 3)) & 15
    return (~(sign | (exponent << 4) | mantissa)) & 255

def read_pcm(path: Path, blob: str) -> list[int]:
    raw = path.read_bytes()
    got = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    if got != blob: raise SystemExit(f'STOP: prototype WAV changed or wrong version: {path} (git blob {got})')
    with wave.open(str(path), 'rb') as w:
        ch, sw, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        if ch not in (1, 2) or sw != 2 or rate != 44100 or n < 64 or w.getcomptype() != 'NONE':
            raise SystemExit(f'STOP: unsupported prototype WAV format: {path}')
        b = w.readframes(n)
    src = struct.unpack('<' + 'h' * (n*ch), b)
    if ch == 1: return list(src)
    return [(src[2*i]+src[2*i+1])//2 for i in range(n)]

def downsample_pcm(samples: list[int], out_rate: int) -> list[int]:
    """Deterministic 20-tap windowed sinc/lowpass resampler (44.1k -> per-voice rate)."""
    if out_rate not in (12000,16000,24000): raise ValueError('unapproved source rate')
    n, m = len(samples), round(len(samples)*out_rate/44100)
    cutoff = min(0.49, (out_rate/44100)*0.47)
    # Source is fixed-rate, so precompute 64 fractional-phase low-pass kernels.
    nphase, radius = 64, 13
    kernels = []
    for ph in range(nphase):
        frac = ph/nphase
        coeff = []
        for k in range(-radius+1,radius+1):
            v = k-frac
            sinc = 2*cutoff if abs(v)<1e-12 else math.sin(2*math.pi*cutoff*v)/(math.pi*v)
            window = 0.5+0.5*math.cos(math.pi*v/radius) if abs(v)<radius else 0.0
            coeff.append(sinc*window)
        div=sum(coeff)
        kernels.append([x/div for x in coeff])
    out=[]
    for i in range(m):
        pos=i*44100/out_rate
        centre=int(pos)
        ph=min(nphase-1,int((pos-centre)*nphase+0.5))
        # Rounded fractional phase 64 is correctly handled by advancing centre.
        if ph==nphase: centre+=1;ph=0
        total=0.
        for j,coef in enumerate(kernels[ph]):
            idx=centre+j-radius+1
            if 0<=idx<n:total+=samples[idx]*coef
        out.append(max(-32768,min(32767,int(round(total)))))
    return out

def encode_bank(root: Path = ROOT) -> list[dict]:
    out=[]
    for key,pad,sym,name,blob,rate,label in KIT:
        pcm=read_pcm(root/'assets'/'drums'/'prototype'/name,blob)
        coded=bytes(linear_to_ulaw(x) for x in downsample_pcm(pcm,rate))
        out.append({'key':key,'pad':pad,'symbol':'BB_DRUM_'+sym,'name':label,
                    'file':name,'rate':rate,'coded':coded,
                    'sha256':hashlib.sha256(coded).hexdigest()})
    return sorted(out, key=lambda r:r['pad'])

if __name__ == '__main__':
    b=encode_bank()
    for item in b:print(f"{item['key']+1:>2} {item['name']:<9} {item['rate']:>5} Hz  {len(item['coded']):>6} bytes  {item['sha256'][:12]}")
    print('TOTAL',sum(len(x['coded']) for x in b),'bytes')
