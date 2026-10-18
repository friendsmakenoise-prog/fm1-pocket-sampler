#include <stdint.h>
/* Beta 8.3: equivalent table lookup for the shared 5x7 LCD glyph renderer.
 * Uppercase holes intentionally render as blank, exactly as in the original. */
static const uint8_t bb83_font_digits[10][7]={
    {14,17,19,21,25,17,14},
    {4,12,4,4,4,4,14},
    {14,17,1,2,4,8,31},
    {30,1,1,14,1,1,30},
    {2,6,10,18,31,2,2},
    {31,16,16,30,1,1,30},
    {14,16,16,30,17,17,14},
    {31,1,2,4,8,8,8},
    {14,17,17,14,17,17,14},
    {14,17,17,15,1,1,14},
 };
static const uint8_t bb83_font_upper[26][7]={
    {14,17,17,31,17,17,17}, /* A */
    {30,17,17,30,17,17,30}, /* B */
    {14,17,16,16,16,17,14}, /* C */
    {30,17,17,17,17,17,30}, /* D */
    {31,16,16,30,16,16,31}, /* E */
    {31,16,16,30,16,16,16}, /* F */
    {14,17,16,23,17,17,15}, /* G */
    {17,17,17,31,17,17,17}, /* H */
    {14,4,4,4,4,4,14}, /* I */
    {0,0,0,0,0,0,0}, /* J */
    {17,18,20,24,20,18,17}, /* K */
    {16,16,16,16,16,16,31}, /* L */
    {17,27,21,21,17,17,17}, /* M */
    {17,25,21,19,17,17,17}, /* N */
    {14,17,17,17,17,17,14}, /* O */
    {30,17,17,30,16,16,16}, /* P */
    {0,0,0,0,0,0,0}, /* Q */
    {30,17,17,30,20,18,17}, /* R */
    {15,16,16,14,1,1,30}, /* S */
    {31,4,4,4,4,4,4}, /* T */
    {17,17,17,17,17,17,14}, /* U */
    {17,17,17,17,17,10,4}, /* V */
    {17,17,17,21,21,21,10}, /* W */
    {17,17,10,4,10,17,17}, /* X */
    {17,17,10,4,4,4,4}, /* Y */
    {0,0,0,0,0,0,0}, /* Z */
 };
static const uint8_t bb83_font_punct[4][7]={
    {0,4,4,31,4,4,0}, /* + */
    {0,0,0,31,0,0,0}, /* - */
    {0,4,4,0,4,4,0}, /* : */
    {0,0,0,0,0,6,6}, /* . */
 };
static uint8_t glyph_row(char c, uint32_t r)
{
    uint8_t uc=(uint8_t)c;
    if(r>=7u)return 0u;
    if(uc>=(uint8_t)'0' && uc<=(uint8_t)'9')return bb83_font_digits[uc-(uint8_t)'0'][r];
    if(uc>=(uint8_t)'A' && uc<=(uint8_t)'Z')return bb83_font_upper[uc-(uint8_t)'A'][r];
    switch(uc){
    case '+': return bb83_font_punct[0][r];
    case '-': return bb83_font_punct[1][r];
    case ':': return bb83_font_punct[2][r];
    case '.': return bb83_font_punct[3][r];
    default: return 0u;
    }
}


#include <stdint.h>
#include <stdio.h>
int main(void){
  uint32_t c,r,col,scale,px;unsigned long long sum=1469598103934665603ULL;
  for(c=0;c<256u;c++)for(r=0;r<10u;r++){
    uint8_t bits=glyph_row((char)(unsigned char)c,r);
    for(scale=1;scale<=3;scale++)for(col=0;col<5u;col++){
      px=(uint32_t)((bits>>(4-col))&1u);
      sum=(sum^((uint64_t)(px+(c<<5)+(r<<13)+(scale<<20)+(col<<24))))*1099511628211ULL;
    }
  }
  printf("%016llx\n",sum);return 0;
}
