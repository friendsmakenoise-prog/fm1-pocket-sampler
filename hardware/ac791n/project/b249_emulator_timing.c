/* SPDX-License-Identifier: GPL-3.0-only
 * B249 matched timing standalone EMULATOR ONLY. Never link into a physical firmware.
 * Start/guard ordering adapted from B233 and SLOOP (GPL-3.0).
 * No physical gate, P33, flash, USB, audio or normal app.
 */
#include "b247_protocol.h"
#include "bboy_msfa_core.h"
#include "b249_transfer.h"
#include <stddef.h>
#define B249_JOBS (2u*B247_JOBS)
#define TICK R(0x10804u)
#define R(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define SYNC() __asm__ volatile("csync" ::: "memory")
#define C1_CON R(0x1EEE004u)
#define DBG_WR R(0x1EEE240u)
#define MARK 0x43314d4bu
extern int b228_hold(void);
extern void b228_entry(void);
extern uint32_t b228_stack[],b228_stack_top[];
extern b247_mb_t b228_mb;
#define M b228_mb
volatile uint32_t b247_report[64] __attribute__((section(".bss.b247_report"),aligned(64)));
/* Diagnostic reference arrays live outside production B-Boy's RAM budget.
 * Only the 2696-byte remote batch is proposed for later integration. */
typedef struct {bb_msfa_voice_t v[3];int32_t out[3][64];bb_msfa_scratch_t scratch;} batch_t;
_Static_assert(sizeof(bb_msfa_voice_t)==472,"voice ABI");
_Static_assert(sizeof(batch_t)==2696,"worker batch ABI");
_Static_assert(_Alignof(bb_msfa_voice_t)>=4 && offsetof(batch_t,out)%4==0 && sizeof(bb_msfa_voice_t)%4==0,"word alignment");
static batch_t job __attribute__((aligned(64)));
static bb_msfa_voice_t live[7],reference[7];
static int32_t local_out[7][64],ref_out[7][64];
static uint8_t patch[155];
extern void ref_bb_msfa_voice_compute(bb_msfa_voice_t*,int32_t*);
extern void ref_bb_msfa_voice_init(bb_msfa_voice_t*,const uint8_t*,uint8_t,uint8_t);
extern void ref_bb_msfa_voice_keyup(bb_msfa_voice_t*);
extern uint8_t ref_bb_msfa_voice_active(const bb_msfa_voice_t*);
static void zero(void *dst,unsigned n){unsigned char *d=dst;for(unsigned i=0;i<n;i++)d[i]=0;}
static void copy(void *dst,const void *src,unsigned n){unsigned char *d=dst;const unsigned char *s=src;for(unsigned i=0;i<n;i++)d[i]=s[i];}
static int equal(const void *a,const void *b,unsigned n){const unsigned char *x=a,*y=b;for(unsigned i=0;i<n;i++)if(x[i]!=y[i])return 0;return 1;}
static uint32_t hash(uint32_t h,const void *buf,unsigned n){const unsigned char *s=buf;for(unsigned i=0;i<n;i++)h=(h^s[i])*16777619u;return h;}
static unsigned word_mode(uint32_t seq){return seq>B247_JOBS;}
static uint32_t digest(uint32_t h,const void *p,unsigned n,unsigned word){return word?b249_word_hash(h,p,n):hash(h,p,n);}
static void transfer(void *d,const void *s,unsigned n,unsigned word){if(word)b249_word_copy(d,s,n);else copy(d,s,n);}
static uint32_t input_hash(unsigned word){return digest(2166136261u,job.v,sizeof job.v,word);}
static uint32_t result_hash(unsigned word){return digest(input_hash(word),job.out,sizeof job.out,word);}
static void render(bb_msfa_voice_t *v,int32_t *o){if(bb_msfa_voice_active(v))bb_msfa_voice_compute(v,o);else zero(o,256);}
void __attribute__((noinline,used)) b248_remote(void){
    for(unsigned i=0;i<3;i++){
        if(bb_msfa_voice_active(&job.v[i]))bb_msfa_voice_compute_private(&job.v[i],job.out[i],&job.scratch);
        else zero(job.out[i],256);
    }
}
void __attribute__((noinline,used)) b248_local(void){
    for(unsigned i=0;i<3;i++)render(&live[i],local_out[i]);
    render(&live[6],local_out[6]);
}
static void init_patch(unsigned alg,unsigned fb){
    zero(patch,sizeof patch);zero(live,sizeof live);zero(reference,sizeof reference);
    for(unsigned k=0;k<6;k++){
        unsigned o=k*21;
        for(unsigned i=0;i<4;i++){patch[o+i]=85-i*12;patch[o+4+i]=i==3?0:99-i*15;}
        patch[o+16]=85;patch[o+18]=k+1;patch[o+20]=7;
    }
    patch[134]=alg;patch[135]=fb;
    for(unsigned k=0;k<7;k++){
        bb_msfa_voice_init(&live[k],patch,40+k*5,80+k*5);
        ref_bb_msfa_voice_init(&reference[k],patch,40+k*5,80+k*5);
    }
}
static int same_voice(unsigned i,const bb_msfa_voice_t *v,const int32_t *o){
    return equal(v,&reference[i],sizeof *v)&&equal(o,ref_out[i],sizeof ref_out[i]);
}
static __attribute__((noreturn,noinline)) void park(unsigned bad)
{
    M.bad=bad;
    M.retired_inv=~B247_RETIRED;SYNC();M.retired=B247_RETIRED;SYNC();
    for(;;)SYNC(); /* cooperative no-memory idle; emulator ignores HW hold */
}
void __attribute__((noreturn,used,noinline)) b228_worker(void)
{
    uint32_t lo=(uint32_t)(uintptr_t)b228_stack+256u,hi=(uint32_t)(uintptr_t)b228_stack_top-1u;
    uint32_t last=0,nonce=M.nonce,seq,seed,a;
    R(0x1EEF2D8u)=hi;R(0x1EEF2DCu)=lo;R(0x1EEF2E0u)=hi;R(0x1EEF2E4u)=lo;
    R(0x1EEF2D0u)=(R(0x1EEF2D0u)&~((1u<<2)|(0x1Fu<<16)))|(1u<<3);SYNC();
    if(nonce!=B247_NONCE || M.nonce_inv!=~nonce)park(1);
    M.ready_inv=~nonce;SYNC();M.ready=nonce;SYNC();
    for(;;){
        SYNC();
        if(M.stop==1u && M.stop_inv==~1u)park(0);
        seq=M.seq;
        if(seq==last)continue;
        SYNC();seed=M.seed;
        if(!b247_request_valid(last,seq,M.seq_inv,seed,M.seed_inv)||M.seq!=seq)park(2);
        if(input_hash(word_mode(seq))!=seed)park(4);
        b248_remote();
        /* A coherent but wrong sample: even a valid output hash must not
         * cause this diagnostic to accept it. */
        if(seq==B249_JOBS+1u)job.out[0][0]^=1;
        a=result_hash(word_mode(seq));
        SYNC();
        if(M.stop==1u && M.stop_inv==~1u)park(0);
        if(M.seq!=seq)park(3);
        M.result=a;M.result_inv=~a;M.completed=seq;last=seq;
        SYNC();M.ack=seq;SYNC();
    }
}
/* Wait bounded by iterations AND the oscillator timer. */
static inline int within(uint32_t t,unsigned i){return i<2000000u && (uint32_t)(R(0x10804u)-t)<480000u;}
void __attribute__((noreturn,used,noinline)) fm1_cstart(void)
{
    uint32_t clk=0,entry=0,pc[4],locked=0,t,seq=0,seed,i,reason=7,armed=0,reference_ready=0;
    volatile uint32_t *m=(volatile uint32_t *)&M;
    for(i=0;i<64u;i++)b247_report[i]=0;
    if(!b228_hold() || R(0x1EEE348u))goto finish;
    for(i=0;i<32u;i++)m[i]=0;
    for(i=0;i<768u;i++)b228_stack[i]=MARK;
    if((R(0x10800u)&15u)!=9u){R(0x10800u)=0;R(0x10808u)=0xffffffffu;R(0x10804u)=0;R(0x10800u)=0x4009u;}
    M.nonce=B247_NONCE;M.nonce_inv=~B247_NONCE;M.seq_inv=~0u;M.stop_inv=~0u;SYNC();
    for(i=0;i<32u;i++)R(0x1EEF300u+4u*i)=0;
    locked=!(DBG_WR&1u);if(locked)DBG_WR=0xe7u;
    for(i=0;i<4u;i++)pc[i]=R(0x1EEE380u+4u*i);
    R(0x1EEE384u)=0;R(0x1EEE380u)=0xffffffffu;R(0x1EEE38cu)=0;R(0x1EEE388u)=0xffffffffu;
    if(locked&&(DBG_WR&1u))DBG_WR=0xe7u;SYNC();
    entry=R(0x01C7FFF8u);R(0x01C7FFF8u)=(uint32_t)(uintptr_t)&b228_entry;
    clk=R(0x10008u);R(0x10008u)=clk|8u;SYNC();C1_CON|=8u;C1_CON&=~2u;SYNC();armed=1;
    t=R(0x10804u);
    for(i=0;within(t,i);i++){SYNC();if(M.bad || M.ready==B247_NONCE)break;}
    b247_report[5]=M.ready;
    if(M.ready!=B247_NONCE || M.ready_inv!=~B247_NONCE || M.bad){reason=8;goto retire;}
    R(0x10008u)=clk;SYNC();
    /* 32 algorithms x feedback {0,7} x two blocks. The second block
     * exercises note release. Then one intentionally wrong remote result. */
    zero(&job,sizeof job);
    for(seq=1;seq<=B249_JOBS+1u;seq++){
        unsigned k=(seq-1u)%128u;
        if((k&1u)==0)init_patch(k/4u,(k&2u)?7u:0u);
        else for(i=0;i<7;i++)if(i&1u){
            bb_msfa_voice_keyup(&live[i]);ref_bb_msfa_voice_keyup(&reference[i]);
        }
        reference_ready=0;
        unsigned word=word_mode(seq),slot=20u+12u*word;
        uint32_t start=TICK,dispatched,local_done,joined,verified,serial_start,serial_ticks,commit_start,commit_ticks,dual_ticks;
        transfer(job.v,live+3,sizeof job.v,word);seed=input_hash(word);
        b247_report[3]=seq;t=TICK;
        M.seed=seed;M.seed_inv=~seed;M.seq_inv=~seq;SYNC();M.seq=seq;SYNC();
        dispatched=TICK;
        b248_local();SYNC();local_done=TICK;
        if(M.ack!=seq)b247_report[17]++;
        for(i=0;within(t,i);i++){SYNC();if(M.bad || M.ack==seq)break;}
        if(M.bad){reason=2;break;}
        if(M.ack!=seq){reason=4;break;}
        SYNC();
        joined=TICK;
        if(M.result_inv!=~M.result || result_hash(word)!=M.result){reason=5;break;}
        verified=TICK;serial_start=TICK;
        for(i=0;i<7;i++){
            if(ref_bb_msfa_voice_active(&reference[i]))ref_bb_msfa_voice_compute(&reference[i],ref_out[i]);
            else zero(ref_out[i],256);
        }
        serial_ticks=TICK-serial_start;
        reference_ready=1;
        for(i=0;i<7;i++)if(i<3||i==6){
            if(!same_voice(i,&live[i],local_out[i])){reason=6;b247_report[15]=i+1;goto retire;}
        }
        for(i=0;i<3;i++)if(!same_voice(i+3,&job.v[i],job.out[i])){
            reason=3;b247_report[16]=i+1;goto retire;
        }
        if(seq>B249_JOBS){reason=9;break;}
        commit_start=TICK;
        transfer(live+3,job.v,sizeof job.v,word);
        transfer(local_out+3,job.out,sizeof job.out,word);
        commit_ticks=TICK-commit_start;
        dual_ticks=verified-start+commit_ticks;
        /* All timers are emulated TIMER4 ticks, not native wall time.
         * Exclude serial reference and diagnostic full-state equality from
         * dual timing, include copy/hash/join/commit and dispatch overhead. */
        b247_report[slot]++;
        b247_report[slot+1]+=serial_ticks;
        b247_report[slot+2]+=dual_ticks;
        if(serial_ticks>b247_report[slot+3])b247_report[slot+3]=serial_ticks;
        if(dual_ticks>b247_report[slot+4])b247_report[slot+4]=dual_ticks;
        if(dual_ticks<serial_ticks)b247_report[slot+5]++;
        b247_report[slot+6]+=dispatched-start;
        b247_report[slot+7]+=local_done-dispatched;
        b247_report[slot+8]+=joined-local_done;
        b247_report[slot+9]+=verified-joined;
        b247_report[slot+10]+=commit_ticks;
        if(dual_ticks>serial_ticks && dual_ticks-serial_ticks>b247_report[slot+11])
            b247_report[slot+11]=dual_ticks-serial_ticks;
        b247_report[2]=seq;
        b247_report[13]+=7u*64u;
        for(i=0;i<7;i++)for(unsigned j=0;j<64;j++)if(local_out[i][j])b247_report[18]++;
    }
retire:
    M.stop_inv=~1u;SYNC();M.stop=1u;SYNC();t=R(0x10804u);
    for(i=0;within(t,i);i++){SYNC();if(M.retired==B247_RETIRED && M.retired_inv==~B247_RETIRED)break;}
    b247_report[6]=(M.retired==B247_RETIRED && M.retired_inv==~B247_RETIRED);
    b247_report[7]=M.ack;b247_report[8]=M.bad;b247_report[9]=M.completed;
    b247_report[10]=b228_hold(); /* register acknowledgement, NOT emulator scheduling proof */
    b247_report[11]=C1_CON;
    SYNC();R(0x10008u)=clk;R(0x01C7FFF8u)=entry;
    if(locked)DBG_WR=0xe7u;
    for(i=0;i<4u;i++)R(0x1EEE380u+4u*i)=pc[i];
    if(locked&&(DBG_WR&1u))DBG_WR=0xe7u;
    SYNC();
    b247_report[12]=1;
    for(i=0;i<64u;i++)if(b228_stack[i]!=MARK)b247_report[12]=0;
    /* Only after cooperative retirement plus hold register ACK. In this
     * isolated emulator test the worker parks without memory accesses.
     * Do NOT infer physical quiescence or use this as production fallback. */
    if(reason==3 && seq==B249_JOBS+1u && reference_ready && b247_report[6] && b247_report[10]){
        unsigned ok=1;
        for(i=3;i<6;i++)render(&live[i],local_out[i]);
        for(i=0;i<7;i++)if(!same_voice(i,&live[i],local_out[i]))ok=0;
        b247_report[14]=ok;
    }
finish:
    b247_report[1]=reason;b247_report[4]=armed;SYNC();
    b247_report[0]=B247_FINISHED;SYNC();
    for(;;)SYNC();
}
