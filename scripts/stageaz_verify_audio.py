"""Extract complete authenticated 76800B source phrase arrays without guessing offsets."""
import re,hashlib
from pathlib import Path
EXPECTED={
 'A':'46e92073fa42a1b2851534b64a6a6a2bda8907e939922cfbf3a52b01093ce4cc',
 'B':'ec9e2b47fc571a18572e7f3610fb02a998932f63003081fdc692c8dff20af91a',
 'C':'eca988e50b53abbcd1864a0ac254fe6f7413c0a4aa855f25e8802296ffa67e14',
}
def audio_by_name(path:Path):
 s=path.read_text();out={}
 for key in 'ABC':
  pattern=r'static const uint8_t BB420_SOURCE_'+key+r'\[BB_CHOP_BREAK_FRAMES\] = \{(.*?)\n\};'
  hits=re.findall(pattern,s,re.S)
  if len(hits)!=1:raise ValueError('STOP: source array '+key+' not unique')
  seq=[int(x) for x in re.findall(r'\d+',hits[0])]
  if len(seq)!=76800 or any(x<0 or x>255 for x in seq):raise ValueError('STOP: source array length '+key)
  raw=bytes(seq)
  if hashlib.sha256(raw).hexdigest()!=EXPECTED[key]:raise ValueError('STOP: source array SHA '+key)
  out[key]=raw
 return out
