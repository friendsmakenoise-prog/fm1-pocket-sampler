/* FM-1_786 / Stage P: REAL linked two-copy project journal with FAIL-CLOSED
 * physical interface. All functions compile into application executable.
 * Never infer storage ownership from an erased NOR sector or from OTA gate.
 * This file is included after Stage D and the complete BB721 ARP bridge.
 */
#ifndef BBN_FM786_AUTHORISE_NOR
#define BBN_FM786_AUTHORISE_NOR 0
#endif
#if BBN_FM786_AUTHORISE_NOR
#error "STOP: FM-1_786 project NOR writes require a separately audited, vendor-owned allocation and dedicated backend"
#endif
/* Keep previous performance bridge marker for linked lineage verification. */
static const char BB785_PERSISTENCE_MARKER[] __attribute__((used)) =
 "BB785 PERSISTENCE BRIDGE SAFE RAM 785";
static const char BB786_JOURNAL_MARKER[] __attribute__((used)) =
 "BB786 TWO-COPY JOURNAL ENGINE LINKED NO FLASH WRITES 786";
/* NO manufacturer-flash IO, callbacks or arbitrary default base.
 * These fields MUST remain const and UNASSIGNED in the review firmware. */
static const bbn_io bb786_io = { 0, BBN_BASE_UNASSIGNED, 0, 0, 0 };
static int8_t bb786_journal_result; /* 0=not attempted, negative=unavailable/error */

static int bb786_validate_bbp1(const uint8_t *rec,size_t n,
                               const uint8_t bank[32],void *ctx)
{
    bb71_section views[8];bb71_metadata info;
    uint32_t k;uint16_t bpm;const uint8_t *sy;
    const size_t bass_length_at=sizeof(bb65_pattern)+sizeof(bb66_free)+
                                sizeof(bb66_raw)+sizeof(bb66_gate);
    const size_t fm_id_at=BB691_FIELDS+sizeof(bb691_bass_edits)+
                           sizeof(bb690_fm_adsr)+sizeof(bb690_bass_adsr);
    (void)ctx;
    if(n>BB721_WIRE_CAP || bb71_decode(rec,n,bank,views,8u,&info)!=BB71_OK ||
       (info.section_count!=7u && info.section_count!=8u))return 0;
    for(k=0u;k<info.section_count;k++)if(views[k].tag!=k+1u)return 0;
    if(views[0].length!=sizeof(bb71d_seq) ||
       views[2].length!=sizeof(bb71d_sample) ||
       views[3].length!=sizeof(bb71d_synth) ||
       views[5].length!=2u || views[6].length!=sizeof(bb71d_bass) ||
       !bb71d_validate_seq(views[0].bytes) ||
       !bb71d_validate_drum(views[1].bytes,views[1].length) ||
       !bb71d_validate_sample(views[2].bytes) ||
       !bb89d_valid_fx(views[4].bytes,views[4].length))return 0;
    if(info.section_count==8u &&
       !bb721_valid_arp(views[7].bytes,views[7].length))return 0;
    bpm=(uint16_t)views[5].bytes[0] | ((uint16_t)views[5].bytes[1]<<8);
    if(bpm<40u || bpm>240u || views[6].bytes[bass_length_at]<1u ||
       views[6].bytes[bass_length_at]>BB65_STEPS)return 0;
    sy=views[3].bytes;
    if(bb54_slot_for_index(sy[fm_id_at])==BB54_NO_SLOT)return 0;
    return 1;
}

static void bb785_save_after_snapshot(void)
{
    /* SAVE gesture already made a validated RAM snapshot. No full-size copy. */
    if(bb71_record_valid){
        bb786_journal_result=(int8_t)bbn_save(&bb786_io,bb71_record,
               bb71_record_size,bb71_bank,bb786_validate_bbp1,0);
        /* No success indication: hardware backend is deliberately absent. */
    }
}
static void bb785_load_or_restore(uint32_t notes)
{
    /* A future audited backend can recover directly into existing RAM buffer.
     * Stop transport/keys before reading; keep RAM snapshot if already valid. */
    if(!bb71_record_valid && bb71_snapshot_allowed(notes)){
        size_t n=0u;
        int rc=bbn_load(&bb786_io,bb71_record,BB721_WIRE_CAP,&n,
                        bb71_bank,bb786_validate_bbp1,0);
        bb786_journal_result=(int8_t)rc;
        if(rc==BBN_OK){
            bb71_record_size=n;bb71_record_valid=1u;
            /* Preserve monotonic generation for the NEXT save after a reboot. */
            bb71_generation=(uint32_t)bb71_record[12] |
                ((uint32_t)bb71_record[13]<<8u) |
                ((uint32_t)bb71_record[14]<<16u) |
                ((uint32_t)bb71_record[15]<<24u);
        }
    }
    bb71_restore_snapshot(notes);
}
