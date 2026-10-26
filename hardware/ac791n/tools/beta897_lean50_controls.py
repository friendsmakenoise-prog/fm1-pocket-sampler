"""FM-1_785 Lean50: 50 curated ORIGINAL packed FM sounds, stable legacy ID numbers.

Only transforms exact compiled sources verified from Beta896 FM-1_785 bundle.
Reversible at the source level. Does not alter boot, NOR, OTA, USB or BBP1 layout.
"""
from __future__ import annotations
import hashlib,re

BASE_MAIN_SHA = '858bd4abd160c468ade61a72b7b790b4aa21d4077c74beb3a048092f8d945382'
BASE_FX_SHA = 'cbbe59c1deed6577f6702023cb57b09eb8a06c75d35f54978f78d06cbf028d95'
TARGET_MAIN_SHA = 'd32561cce12e1022ac81f7a3b1137a3d0a837b1e18ba500dc4e904bd234b6ba3'
TARGET_FX_SHA = '701df2e94e17b8433b5e76078f326bcba25ab07019e73341a99d88ff8645b366'
KEEP = tuple(list(range(0,16)) + list(range(32,48)) + list(range(64,72)) + [98,100,105,106,109,110,113,114,115,117])
assert len(KEEP)==50 and len(set(KEEP))==50 and all(0<=x<128 for x in KEEP)
COUNT = len(KEEP)
# Both fingerprints are independently derived from the pinned, audited
# Beta896 original 128x128 packed bank. Do not accept a self-asserted subset.
ORIGINAL_BANK_SHA = '590cb9a7c3447af3fb6932e182ef61e70e618ee308dc7a519d291a687e869b58'
COMPACT_BANK_SHA = 'c874f8f1f38fe807d13ed117baaf29e3098732747cc14d05f6a06b8f15cb7d15'


def pinned_compact_bank(original: bytes) -> bytes:
    """Verify original 128 voices before deriving *exact* 50 linked bytes.

    Only the curated ORIGINAL index subset is allowed. This function is used
    as a temporary post-link validator expectation, not an FM-1 bank writer.
    """
    if len(original)!=128*128 or hashlib.sha256(original).hexdigest()!=ORIGINAL_BANK_SHA:
        raise Stop('STOP: original recovered 128 FM voices not pinned')
    compact=b''.join(original[i*128:(i+1)*128] for i in KEEP)
    if len(compact)!=6400 or hashlib.sha256(compact).hexdigest()!=COMPACT_BANK_SHA:
        raise Stop('STOP: curated 50 FM voices differ from original selected rows')
    return compact


def verify_compact_link(app:bytes, original:bytes) -> bytes:
    compact=pinned_compact_bank(original)
    if app.count(compact)!=1 or app.count(original)!=0:
        raise Stop('STOP: linked factory bank is not exactly the original selected 50 voices')
    return compact

class Stop(ValueError):pass

def sha(text:str)->str:
    return hashlib.sha256(text.encode()).hexdigest()

def exact(s, old, new, label):
    if s.count(old)!=1:raise Stop('STOP: Lean50 missing/ambiguous '+label)
    return s.replace(old,new,1)

def _bank_chunk(s):
    start = 'static const uint8_t BB54_PACKED[BB54_FACTORY_COUNT][128] = {\n'
    end = '\n};\n_Static_assert(sizeof(BB54_PACKED)==16384u,"FM1 128 voice VMEM bank length");'
    if s.count(start)!=1 or s.count(end)!=1:raise Stop('STOP: VMEM bank anchors missing')
    before,rest=s.split(start,1)
    rows,after=rest.split(end,1)
    items = re.findall(r'^    \{([^}\n]+)\},?$', rows, re.M)
    if len(items)!=128:raise Stop('STOP: expected exactly 128 original packed FM rows')
    for i,item in enumerate(items):
        values=[int(x) for x in item.split(',')]
        if len(values)!=128 or any(not 0<=v<=255 for v in values):
            raise Stop('STOP: bank row not original 128-byte packed format '+str(i))
    return before, items, after, start, end

def _reduced_bank(s):
    before,items,after,start,end=_bank_chunk(s)
    # Keep original numerical preset identities for project files.
    indices=[255]*128
    for slot,preset in enumerate(KEEP):indices[preset]=slot
    map_lines = ',\n'.join('    '+','.join(str(v) for v in indices[j:j+16]) for j in range(0,128,16))
    mapping = ('#define BB54_COMPACT_COUNT 50u\n'
      'static const uint8_t BB54_ID_TO_SLOT[BB54_FACTORY_COUNT] = {\n'+map_lines+'\n};\n'
      'static uint8_t bb54_slot_for_index(uint32_t original_id)\n'
      '{\n    return original_id < BB54_FACTORY_COUNT ? BB54_ID_TO_SLOT[original_id] : BB54_NO_SLOT;\n}\n')
    packed='\n'.join('    {'+items[i]+'},' for i in KEEP)+'\n'
    return before+mapping+'static const uint8_t BB54_PACKED[BB54_COMPACT_COUNT][128] = {\n'+packed+'};\n_Static_assert(sizeof(BB54_PACKED)==6400u,"FM1 Lean50 VMEM bank length");'+after

MAIN_EDITS = (
('    n=(int32_t)bb46_factory_index + steps;\n    while (n<0) n+=BB54_FACTORY_COUNT;\n    while (n>=BB54_FACTORY_COUNT) n-=BB54_FACTORY_COUNT;\n    bb46_factory_index=(uint8_t)n;',
 '''    /* Preserve original preset IDs; encoder skips missing factory entries. */
    n=(int32_t)bb46_factory_index;
    if(steps>128)steps=128;
    if(steps< -128)steps= -128;
    while(steps>0){
        do{n=(n+1)%BB54_FACTORY_COUNT;}while(bb54_slot_for_index((uint32_t)n)==BB54_NO_SLOT);
        steps--;
    }
    while(steps<0){
        do{n=(n+BB54_FACTORY_COUNT-1)%BB54_FACTORY_COUNT;}while(bb54_slot_for_index((uint32_t)n)==BB54_NO_SLOT);
        steps++;
    }
    bb46_factory_index=(uint8_t)n;''', 'preset encoder selector'),
('    if(idx>=BB54_FACTORY_COUNT){\n        /* Keep the fully validated original eight-voice VCED payload and\n         * diagnostic A-E bank reachable for stock/binary parity checks. */\n        if(idx<BB54_FACTORY_COUNT+BB46_FACTORY_COUNT)\n            return BB46_FACTORY_VCED[idx-BB54_FACTORY_COUNT];\n        return BB_DX7_VOICE_BANK[bb_patch_index];\n    }',
 '''    /* Retain the original diagnostic-voice fallback. Legacy linked
     * tests check those exact 155-byte DX7 voices, including PITCH TEST;
     * deleting this branch silently discards them. These voices remain
     * outside normal Lean50 navigation and project recall. */
    if(idx>=BB54_FACTORY_COUNT){
        if(idx<BB54_FACTORY_COUNT+BB46_FACTORY_COUNT)
            return BB46_FACTORY_VCED[idx-BB54_FACTORY_COUNT];
        return BB_DX7_VOICE_BANK[bb_patch_index];
    }
    /* A missing factory slot is never read outside the compact 50 rows. */
    if(bb54_slot_for_index(idx)==BB54_NO_SLOT)idx=0u;''','obsolete diagnostic voice fallback'),
('    b=BB54_PACKED[idx];','    b=BB54_PACKED[bb54_slot_for_index(idx)];','packed voice index'),
('static uint8_t bb691_fm_edits[128u][BB691_FIELDS];','static uint8_t bb691_fm_edits[BB54_COMPACT_COUNT][BB691_FIELDS];','FM edit RAM array'),
('static uint8_t bb691_fm_dirty[128u];','static uint8_t bb691_fm_dirty[BB54_COMPACT_COUNT];','FM edit dirty RAM array'),
('    for(i=0u;i<128u;i++){\n        bb691_fm_dirty[i]=0u;', '    for(i=0u;i<BB54_COMPACT_COUNT;i++){\n        bb691_fm_dirty[i]=0u;','FM edit initializer'),
('    if(idx>=128u || !bb691_fm_dirty[idx])return p;',
 '    if(bb54_slot_for_index(idx)==BB54_NO_SLOT || !bb691_fm_dirty[bb54_slot_for_index(idx)])return p;','edited voice validity'),
('    bb691_apply(bb691_fm_vced,bb691_fm_edits[idx]);',
 '    bb691_apply(bb691_fm_vced,bb691_fm_edits[bb54_slot_for_index(idx)]);','edited voice index'),
('        edits=bb691_fm_edits[bb46_factory_index];',
 '        edits=bb691_fm_edits[bb54_slot_for_index(bb46_factory_index)];','editor pointer'),
)

MAIN_DIRTY_OLD = 'bb691_fm_dirty[bb46_factory_index]=1u;'
MAIN_DIRTY_NEW = 'bb691_fm_dirty[bb54_slot_for_index(bb46_factory_index)]=1u;'

FX_EDITS = (
('if(bb46_factory_index<128u)', 'if(bb54_slot_for_index(bb46_factory_index)!=BB54_NO_SLOT)', 'save synth patch slot guard'),
('bb691_fm_edits[bb46_factory_index],BB691_FIELDS', 'bb691_fm_edits[bb54_slot_for_index(bb46_factory_index)],BB691_FIELDS', 'save synth edits'),
(' if(selected<128u)bb71_copy_bytes(bb691_fm_edits[selected],src+at,BB691_FIELDS);',
 ' if(bb54_slot_for_index(selected)!=BB54_NO_SLOT)bb71_copy_bytes(bb691_fm_edits[bb54_slot_for_index(selected)],src+at,BB691_FIELDS);', 'recall synth edits'),
(' if(selected<128u)bb691_fm_dirty[selected]=1u;',
 ' if(bb54_slot_for_index(selected)!=BB54_NO_SLOT)bb691_fm_dirty[bb54_slot_for_index(selected)]=1u;', 'recall synth dirty'),
('] >=136u', '] >=136u', 'noop') if False else ('sy[BB691_FIELDS+sizeof(bb691_bass_edits)+sizeof(bb690_fm_adsr)+sizeof(bb690_bass_adsr)]>=136u',
  'bb54_slot_for_index(sy[BB691_FIELDS+sizeof(bb691_bass_edits)+sizeof(bb690_fm_adsr)+sizeof(bb690_bass_adsr)])==BB54_NO_SLOT', 'reject legacy missing original IDs'),
('NOT all 128 FM presets.', 'NOT all 50 curated FM presets.', 'snapshot comment')
)

# Note original main C's function bb_patch_select_steps occurs before
# bb54_slot_for_index() definition; forward prototype is needed in that source.
FORWARD_ANCHOR='static const uint8_t *bb54_voice_data(void);'
# BB54_NO_SLOT must be declared before the earlier bb_patch_select_steps().
FORWARD_NEW='static const uint8_t *bb54_voice_data(void);\n#define BB54_NO_SLOT 255u\nstatic uint8_t bb54_slot_for_index(uint32_t original_id);'

def _main_patch(s):
    out=_reduced_bank(s)
    out=exact(out,FORWARD_ANCHOR,FORWARD_NEW,'forward mapping function')
    for old,new,label in MAIN_EDITS:out=exact(out,old,new,label)
    if out.count(MAIN_DIRTY_OLD)!=2:raise Stop('STOP: unexpected FM dirty writes')
    out=out.replace(MAIN_DIRTY_OLD,MAIN_DIRTY_NEW)
    # Beat Repeat was retired in Beta 8.8, but old LEDs and screen branches
    # remained. Delete only those dead UI paths, keeping the historical
    # linked audit marker and all actual mixer FX controls intact.
    out=exact(out,
      'static uint8_t bb74_repeat_div; /* 0=off, 1..4=1/4..1/32, audible momentary repeat. */\n',
      '', 'orphaned beat-repeat parameter')
    if out.count('bb74_fx_active=0u;bb74_repeat_div=0u;')!=2:
        raise Stop('STOP: unexpected obsolete repeat resets')
    out=out.replace('bb74_fx_active=0u;bb74_repeat_div=0u;', 'bb74_fx_active=0u;')
    out=exact(out,'    static const char *rates[5]={"OFF","1/4","1/8","1/16","1/32"};\n','',
              'dead repeat-only text table')
    out=exact(out,
      '        if(bb74_repeat_div){\n            bb903_text(px,sy,168,209,"REP",BB_YELLOW,1);\n            bb903_text(px,sy,193,209,rates[bb74_repeat_div],BB_YELLOW,1);\n        }\n', '', 'unused repeat on duck screen')
    out=exact(out,
      '        if(bb74_repeat_div){\n            bb903_text(px,sy,8,209,"REPEAT",BB_YELLOW,1);\n            bb903_text(px,sy,85,209,rates[bb74_repeat_div],BB_YELLOW,1);\n        }else bb903_text(px,sy,8,209,"LOW KEYS MUTE / HI SPARE",BB_GREEN,1);\n',
      '        bb903_text(px,sy,8,209,"LOW KEYS MUTE / HI SPARE",BB_GREEN,1);\n',
      'unused repeat on non-duck screens')
    # Keep clearing the four upper LEDs on Mixer, or stale SEQ page lights
    # could remain illuminated after a page transition.
    out=exact(out,
      '        static const uint8_t repeat_keys[4]={21u,23u,24u,26u};\n',
      '        static const uint8_t spare_keys[4]={21u,23u,24u,26u};\n',
      'retired repeat LEDs rename')
    out=exact(out,
      '        for(k=0u;k<4u;k++)fm1_led_key(14u+repeat_keys[k],bb74_repeat_div==(k+1u));\n',
      '        for(k=0u;k<4u;k++)fm1_led_key(14u+spare_keys[k],0u);\n',
      'spare upper LED clear')
    if 'bb74_repeat_div' in out:raise Stop('STOP: obsolete repeat reference survived')
    return out

def patch_main(s):
    if sha(s)!=BASE_MAIN_SHA:raise Stop('STOP: main not pinned FM-1_785 build')
    out=_main_patch(s)
    if sha(out)!=TARGET_MAIN_SHA:
        raise Stop('STOP: transformed main source SHA differs from reviewed Lean50')
    return out

def shadow_main(s):
    # Use the pinned FM-1_785 original from standard 781 -> 783 -> 785 source
    # materialisation for reverse validation (caller supplies legacy source).
    raise NotImplementedError('Use shadow_main_with_original to validate byte-for-byte reverse source')

def shadow_main_with_original(candidate, original):
    if sha(original)!=BASE_MAIN_SHA or sha(candidate)!=sha(_main_patch(original)):
        raise Stop('STOP: Lean50 main cannot reverse to pinned source')
    return original

def _fx_patch(s):
    out=s
    for old,new,label in FX_EDITS:out=exact(out,old,new,label)
    return out

def patch_fx(s):
    if sha(s)!=BASE_FX_SHA:raise Stop('STOP: source not exact FX-complete Stage D')
    out=_fx_patch(s)
    if sha(out)!=TARGET_FX_SHA:
        raise Stop('STOP: transformed FX snapshot digest changed')
    return out

def shadow_fx_with_original(candidate,original):
    if sha(original)!=BASE_FX_SHA or sha(candidate)!=sha(_fx_patch(original)):
        raise Stop('STOP: Lean50 FX cannot reverse')
    return original
