"""Beta 8.3: pixel-identical font and numeral lookup consolidation from exact FM-1_768."""
from __future__ import annotations
import hashlib
PARENT_SHA='8154a29d85de9be3ba6482248a84aab14654ad65892b3108cc5d5eac13a87faa'
TARGET_SHA='54ac280c20522a6525a9120e51cbc1d4ecc922e1ee205cc5094f7485943bf6f8'
EDITS=[('/* --------------------------------------------------------------------- */\nstatic uint8_t glyph_row(char c, uint32_t r)\n',
  '/* --------------------------------------------------------------------- */\n'
  '/* Beta 8.3: equivalent table lookup for the shared 5x7 LCD glyph renderer.\n'
  ' * Uppercase holes intentionally render as blank, exactly as in the original. */\n'
  'static const uint8_t bb83_font_digits[10][7]={\n'
  '    {14,17,19,21,25,17,14},\n'
  '    {4,12,4,4,4,4,14},\n'
  '    {14,17,1,2,4,8,31},\n'
  '    {30,1,1,14,1,1,30},\n'
  '    {2,6,10,18,31,2,2},\n'
  '    {31,16,16,30,1,1,30},\n'
  '    {14,16,16,30,17,17,14},\n'
  '    {31,1,2,4,8,8,8},\n'
  '    {14,17,17,14,17,17,14},\n'
  '    {14,17,17,15,1,1,14},\n'
  ' };\n'
  'static const uint8_t bb83_font_upper[26][7]={\n'
  '    {14,17,17,31,17,17,17}, /* A */\n'
  '    {30,17,17,30,17,17,30}, /* B */\n'
  '    {14,17,16,16,16,17,14}, /* C */\n'
  '    {30,17,17,17,17,17,30}, /* D */\n'
  '    {31,16,16,30,16,16,31}, /* E */\n'
  '    {31,16,16,30,16,16,16}, /* F */\n'
  '    {14,17,16,23,17,17,15}, /* G */\n'
  '    {17,17,17,31,17,17,17}, /* H */\n'
  '    {14,4,4,4,4,4,14}, /* I */\n'
  '    {0,0,0,0,0,0,0}, /* J */\n'
  '    {17,18,20,24,20,18,17}, /* K */\n'
  '    {16,16,16,16,16,16,31}, /* L */\n'
  '    {17,27,21,21,17,17,17}, /* M */\n'
  '    {17,25,21,19,17,17,17}, /* N */\n'
  '    {14,17,17,17,17,17,14}, /* O */\n'
  '    {30,17,17,30,16,16,16}, /* P */\n'
  '    {0,0,0,0,0,0,0}, /* Q */\n'
  '    {30,17,17,30,20,18,17}, /* R */\n'
  '    {15,16,16,14,1,1,30}, /* S */\n'
  '    {31,4,4,4,4,4,4}, /* T */\n'
  '    {17,17,17,17,17,17,14}, /* U */\n'
  '    {17,17,17,17,17,10,4}, /* V */\n'
  '    {17,17,17,21,21,21,10}, /* W */\n'
  '    {17,17,10,4,10,17,17}, /* X */\n'
  '    {17,17,10,4,4,4,4}, /* Y */\n'
  '    {0,0,0,0,0,0,0}, /* Z */\n'
  ' };\n'
  'static const uint8_t bb83_font_punct[4][7]={\n'
  '    {0,4,4,31,4,4,0}, /* + */\n'
  '    {0,0,0,31,0,0,0}, /* - */\n'
  '    {0,4,4,0,4,4,0}, /* : */\n'
  '    {0,0,0,0,0,6,6}, /* . */\n'
  ' };\n'
  'static uint8_t glyph_row(char c, uint32_t r)\n'),
 ('{\n'
  '    static const uint8_t DIG[10][7] = {\n'
  '        {14,17,19,21,25,17,14},{4,12,4,4,4,4,14},{14,17,1,2,4,8,31},\n'
  '        {30,1,1,14,1,1,30},{2,6,10,18,31,2,2},{31,16,16,30,1,1,30},\n'
  '        {14,16,16,30,17,17,14},{31,1,2,4,8,8,8},{14,17,17,14,17,17,14},\n'
  '        {14,17,17,15,1,1,14}\n'
  '    };\n'
  '    if (r > 6u) return 0;\n'
  "    if (c >= '0' && c <= '9') return DIG[(uint32_t)(c-'0')][r];\n"
  '    switch (c) {\n'
  "    case 'A': {static const uint8_t a[7]={14,17,17,31,17,17,17}; return a[r];}\n"
  "    case 'B': {static const uint8_t a[7]={30,17,17,30,17,17,30}; return a[r];}\n"
  "    case 'C': {static const uint8_t a[7]={14,17,16,16,16,17,14}; return a[r];}\n"
  "    case 'D': {static const uint8_t a[7]={30,17,17,17,17,17,30}; return a[r];}\n"
  "    case 'E': {static const uint8_t a[7]={31,16,16,30,16,16,31}; return a[r];}\n"
  "    case 'F': {static const uint8_t a[7]={31,16,16,30,16,16,16}; return a[r];}\n"
  "    case 'G': {static const uint8_t a[7]={14,17,16,23,17,17,15}; return a[r];}\n"
  "    case 'H': {static const uint8_t a[7]={17,17,17,31,17,17,17}; return a[r];}\n"
  "    case 'I': {static const uint8_t a[7]={14,4,4,4,4,4,14}; return a[r];}\n"
  "    case 'K': {static const uint8_t a[7]={17,18,20,24,20,18,17}; return a[r];}\n"
  "    case 'L': {static const uint8_t a[7]={16,16,16,16,16,16,31}; return a[r];}\n"
  "    case 'M': {static const uint8_t a[7]={17,27,21,21,17,17,17}; return a[r];}\n"
  "    case 'N': {static const uint8_t a[7]={17,25,21,19,17,17,17}; return a[r];}\n"
  "    case 'O': {static const uint8_t a[7]={14,17,17,17,17,17,14}; return a[r];}\n"
  "    case 'P': {static const uint8_t a[7]={30,17,17,30,16,16,16}; return a[r];}\n"
  "    case 'R': {static const uint8_t a[7]={30,17,17,30,20,18,17}; return a[r];}\n"
  "    case 'S': {static const uint8_t a[7]={15,16,16,14,1,1,30}; return a[r];}\n"
  "    case 'T': {static const uint8_t a[7]={31,4,4,4,4,4,4}; return a[r];}\n"
  "    case 'U': {static const uint8_t a[7]={17,17,17,17,17,17,14}; return a[r];}\n"
  "    case 'V': {static const uint8_t a[7]={17,17,17,17,17,10,4}; return a[r];}\n"
  "    case 'W': {static const uint8_t a[7]={17,17,17,21,21,21,10}; return a[r];}\n"
  "    case 'X': {static const uint8_t a[7]={17,17,10,4,10,17,17}; return a[r];}\n"
  "    case 'Y': {static const uint8_t a[7]={17,17,10,4,4,4,4}; return a[r];}\n"
  "    case '+': {static const uint8_t a[7]={0,4,4,31,4,4,0}; return a[r];}\n"
  "    case '-': {static const uint8_t a[7]={0,0,0,31,0,0,0}; return a[r];}\n"
  "    case ':': {static const uint8_t a[7]={0,4,4,0,4,4,0}; return a[r];}\n"
  "    case '.': {static const uint8_t a[7]={0,0,0,0,0,6,6}; return a[r];}\n"
  '    default: return 0;\n'
  '    }\n',
  '{\n'
  '    uint8_t uc=(uint8_t)c;\n'
  '    if(r>=7u)return 0u;\n'
  "    if(uc>=(uint8_t)'0' && uc<=(uint8_t)'9')return bb83_font_digits[uc-(uint8_t)'0'][r];\n"
  "    if(uc>=(uint8_t)'A' && uc<=(uint8_t)'Z')return bb83_font_upper[uc-(uint8_t)'A'][r];\n"
  '    switch(uc){\n'
  "    case '+': return bb83_font_punct[0][r];\n"
  "    case '-': return bb83_font_punct[1][r];\n"
  "    case ':': return bb83_font_punct[2][r];\n"
  "    case '.': return bb83_font_punct[3][r];\n"
  '    default: return 0u;\n'
  '    }\n'),
 ('}\n'
  'static void bb67_number2(char out[3],uint32_t n)\n'
  '{\n'
  "    out[0]=(char)('0'+((n/10u)%10u));out[1]=(char)('0'+(n%10u));out[2]=0;\n"
  '}\n'
  'static void bb67_number4(char out[5],uint32_t n)\n',
  '}\nstatic void bb67_number4(char out[5],uint32_t n)\n'),
 ('    bb40_num3(sw,bb66_swing);bb67_number4(gate,bb66_gate[bb65_edit_step]);\n'
  '    bb67_number2(curbar,bar);bb67_number2(totalbar,bars);\n'
  '    bb67_number2(curstep,play+1u);bb67_number2(totalstep,bb65_length);\n'
  '    /* Exact header positions of the legacy SEQ A/B/C/FM/DR pages. */\n',
  '    bb40_num3(sw,bb66_swing);bb67_number4(gate,bb66_gate[bb65_edit_step]);\n'
  '    bb682_number2(curbar,bar);bb682_number2(totalbar,bars);\n'
  '    bb682_number2(curstep,play+1u);bb682_number2(totalstep,bb65_length);\n'
  '    /* Exact header positions of the legacy SEQ A/B/C/FM/DR pages. */\n'),
 ('    bb903_text(px,sy,194,29,"E",BB_CYAN,1);\n    bb67_number2(curstep,(uint32_t)bb65_edit_step+1u);\n    bb903_text(px,sy,205,29,curstep,BB_CYAN,1);\n',
  '    bb903_text(px,sy,194,29,"E",BB_CYAN,1);\n    bb682_number2(curstep,(uint32_t)bb65_edit_step+1u);\n    bb903_text(px,sy,205,29,curstep,BB_CYAN,1);\n'),
 ('static const char BB68_SEQ_MARKER[] __attribute__((used))="SEQ NAV HEADER 991";\n'
  'static void bb68_number2(char out[3],uint32_t n)\n'
  '{\n'
  "    out[0]=(char)('0'+((n/10u)%10u));\n"
  "    out[1]=(char)('0'+(n%10u));out[2]=0;\n"
  '}\n'
  '\n',
  'static const char BB68_SEQ_MARKER[] __attribute__((used))="SEQ NAV HEADER 991";\n\n'),
 ('        if(!bb430_seq_running)bb68_bar=(((bb68_edit-1u)*bb68_grid)/384u)+1u;\n'
  '        bb68_number2(bb68_cb,bb68_bar);bb68_number2(bb68_tb,bb68_bars);\n'
  '        bb68_number2(bb68_cs,bb68_step);bb68_number2(bb68_ts,bb68_len);\n'
  '        bb68_number2(bb68_es,bb68_edit);\n'
  '        bb903_text(px,sy,8,29,"BAR",BB_DIM,1);\n',
  '        if(!bb430_seq_running)bb68_bar=(((bb68_edit-1u)*bb68_grid)/384u)+1u;\n'
  '        bb682_number2(bb68_cb,bb68_bar);bb682_number2(bb68_tb,bb68_bars);\n'
  '        bb682_number2(bb68_cs,bb68_step);bb682_number2(bb68_ts,bb68_len);\n'
  '        bb682_number2(bb68_es,bb68_edit);\n'
  '        bb903_text(px,sy,8,29,"BAR",BB_DIM,1);\n')]
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def patch(src):
    if sha(src)!=PARENT_SHA:raise ValueError('STOP: FM-1_768 source SHA mismatch')
    for old,new in EDITS:
        if src.count(old)!=1:raise ValueError('STOP: missing/nonunique beta83 patch anchor')
        src=src.replace(old,new,1)
    if sha(src)!=TARGET_SHA:raise ValueError('STOP: generated 769 source digest mismatch')
    return src
def shadow(src):
    if sha(src)!=TARGET_SHA:raise ValueError('STOP: modified 769 source')
    for old,new in reversed(EDITS):
        if src.count(new)!=1:raise ValueError('STOP: nonunique reverse patch anchor')
        src=src.replace(new,old,1)
    if sha(src)!=PARENT_SHA:raise ValueError('STOP: cannot recover 768 exact source')
    return src
