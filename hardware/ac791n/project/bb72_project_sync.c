/* B-Boy Beta 7.2, volatile RAM project transfer. No flash write, erase or access.
 * Firmware UI HOME short REC creates BBP1 snapshot; desktop can then download.
 * Upload is explicitly destructive to previous RAM snapshot; it is marked invalid
 * until its complete CRC, bank and section validations pass. Upload COMMIT also
 * recalls the song, so no partially verified state becomes playable.
 *
 * Wire request inside F0..F7: 7D 42 42 01 opcode nonce_lo nonce_hi
 *   [index_lo index_hi] [64 payload nibbles] check7.
 * 0x10 INFO, 0x11 READ, 0x12 BEGIN, 0x13 WRITE, 0x14 COMMIT, 0x15 ABORT.
 * INFO reply index=record length and 32 bytes=installed bank SHA.
 * BEGIN request index=total BBP1 record bytes (<=7616); 32-B WRITE chunks
 * are sequential; retries of the LAST accepted chunk are idempotent.
 * All replies: F0 7D 42 42 01 (opcode+0x40) nonce_lo nonce_hi status
 * index_lo index_hi 64 nibbles check7 F7. READ last chunk is zero padded.
 * status 0 OK, 1 EMPTY, 2 BUSY, 3 INVALID, 4 BANK, 5 SEQUENCE, 6 BOUNDS.
 * No USB firmware update commands or NOR write primitives are modified.
 */
static const char BB72_MARKER[] __attribute__((used))="BBOY USB PROJECT SYNC BETA72";
#define BB72_CHUNK 32u
#define BB72_MAX_RECORD 7616u
#define BB72_RESPONSE_BYTES 77u
_Static_assert(BB72_MAX_RECORD <= BB71_RAM_CAP,"sync record over RAM buffer");
_Static_assert(BB71D_SEQ_LEN+BB71D_BASS_LEN+BB71D_SAMPLE_LEN+BB71D_SYNTH_LEN+
 BB71D_MIX_LEN+BB71D_DRUM_LEN+2u+BB71_HEADER_BYTES+7u*4u<=BB72_MAX_RECORD,
 "full Stage D project exceeds proposed sync/journal capacity");
static uint16_t bb72_length,bb72_next_chunk,bb72_nonce;
static uint16_t bb72_committed_nonce,bb72_committed_chunks;
static uint8_t bb72_upload,bb72_committed;
static void bb72_reply(uint8_t cmd,uint16_t nonce,uint8_t status,uint16_t index,const uint8_t *data)
{
    uint8_t wire[BB72_RESPONSE_BYTES];uint32_t i,sum=0u;
    wire[0]=0xF0;wire[1]=0x7D;wire[2]=0x42;wire[3]=0x42;
    wire[4]=0x01;wire[5]=(uint8_t)(cmd+0x40u);
    wire[6]=(uint8_t)(nonce&127u);wire[7]=(uint8_t)((nonce>>7u)&127u);
    wire[8]=status;wire[9]=(uint8_t)(index&127u);wire[10]=(uint8_t)((index>>7u)&127u);
    for(i=0;i<BB72_CHUNK;i++){
        uint8_t a=data?data[i]:0u;
        wire[11u+2u*i]=(uint8_t)(a>>4u);wire[12u+2u*i]=(uint8_t)(a&15u);
    }
    for(i=1u;i<75u;i++)sum+=wire[i];
    wire[75]=(uint8_t)((127u-(sum&127u))&127u);wire[76]=0xF7u;
    (void)ota_wire_send(wire,BB72_RESPONSE_BYTES);
}
static __attribute__((noinline,used)) uint32_t bb72_sync_service(void)
{
    const uint8_t *p;uint32_t n,i,sum=0u,offset;
    uint8_t cmd,status=0u,data[BB72_CHUNK];
    uint16_t nonce,index=0u;
    bb71_section views[8];bb71_metadata meta;int rc;
    if(!ota_frame_get(&p,&n))return 0u;
    if(n<8u || p[0]!=0x7Du || p[1]!=0x42u || p[2]!=0x42u ||
       p[3]!=0x01u || p[4]<0x10u || p[4]>0x15u)return 0u;
    cmd=p[4];nonce=(uint16_t)p[5] | (uint16_t)((uint16_t)p[6]<<7u);
    if(n!=((cmd==0x11u || cmd==0x12u)?10u:(cmd==0x13u?74u:8u)) ||
       (p[5]&0x80u) || (p[6]&0x80u)){
        ota_frame_done();bb72_reply(cmd,nonce,3u,0u,0);return 1u;
    }
    for(i=0u;i<n;i++)sum+=p[i];
    if((sum&127u)!=127u){ota_frame_done();bb72_reply(cmd,nonce,3u,0u,0);return 1u;}
    if(cmd==0x11u || cmd==0x12u || cmd==0x13u)
        index=(uint16_t)p[7] | (uint16_t)((uint16_t)p[8]<<7u);
    if(cmd==0x13u){
        for(i=0u;i<BB72_CHUNK;i++){
            if(p[9u+2u*i]>15u || p[10u+2u*i]>15u){status=3u;break;}
            data[i]=(uint8_t)((p[9u+2u*i]<<4u)|p[10u+2u*i]);
        }
    }
    ota_frame_done(); /* RX data pointer is no longer used; USB send can poll RX. */
    if(status){bb72_reply(cmd,nonce,status,index,0);return 1u;}
    if(!bb71_snapshot_allowed(fm1_in.notes)){
        bb72_reply(cmd,nonce,2u,index,0);return 1u;
    }
    if(cmd==0x10u){ /* Non-destructive information probe. */
        if(bb71_record_valid && bb71_record_size>=BB71_HEADER_BYTES &&
           bb71_record_size<=BB72_MAX_RECORD &&
           bb71_decode(bb71_record,bb71_record_size,bb71_bank,views,8u,&meta)==BB71_OK)
            index=(uint16_t)bb71_record_size;
        else {status=1u;index=0u;}
        bb72_reply(cmd,nonce,status,index,bb71_bank);
    }else if(cmd==0x11u){ /* Download only a validated existing snapshot. */
        if(!bb71_record_valid || bb71_record_size>BB72_MAX_RECORD ||
           bb71_decode(bb71_record,bb71_record_size,bb71_bank,views,8u,&meta)!=BB71_OK)
            status=1u;
        else if((uint32_t)index*BB72_CHUNK>=bb71_record_size)status=6u;
        else{
            offset=(uint32_t)index*BB72_CHUNK;
            for(i=0;i<BB72_CHUNK;i++)data[i]=(offset+i<bb71_record_size)?bb71_record[offset+i]:0u;
        }
        bb72_reply(cmd,nonce,status,index,status?0:data);
    }else if(cmd==0x12u){ /* BEGIN is an intentional overwrite of RAM snapshot. */
        if(index<BB71_HEADER_BYTES || index>BB72_MAX_RECORD)status=6u;
        else{
            bb71_record_valid=0u;bb71_record_size=0u;
            bb72_upload=1u;bb72_committed=0u;bb72_length=index;bb72_next_chunk=0u;bb72_nonce=nonce;
        }
        bb72_reply(cmd,nonce,status,index,0);
    }else if(cmd==0x13u){
        if(!bb72_upload || nonce!=bb72_nonce)status=5u;
        else if(index==bb72_next_chunk && (uint32_t)index*BB72_CHUNK<bb72_length){
            offset=(uint32_t)index*BB72_CHUNK;
            for(i=0u;i<BB72_CHUNK && offset+i<bb72_length;i++)bb71_record[offset+i]=data[i];
            bb72_next_chunk++;
        }else if(index+1u!=bb72_next_chunk)status=5u; /* Last-chunk retry. */
        bb72_reply(cmd,nonce,status,bb72_next_chunk,0);
    }else if(cmd==0x14u){
        if(!bb72_upload && bb72_committed && nonce==bb72_committed_nonce &&
           bb71_record_valid){
            bb72_reply(cmd,nonce,0u,bb72_committed_chunks,0);return 1u;
        }
        if(!bb72_upload || nonce!=bb72_nonce ||
           (uint32_t)bb72_next_chunk*BB72_CHUNK<bb72_length)status=5u;
        else{
            rc=bb71_decode(bb71_record,bb72_length,bb71_bank,views,8u,&meta);
            if(rc==BB71_BANK_MISMATCH)status=4u;
            else if(rc!=BB71_OK || (meta.section_count!=7u && meta.section_count!=8u))status=3u;
            else{
                bb71_record_size=bb72_length;bb71_record_valid=1u;
                bb71_restore_snapshot(fm1_in.notes); /* all Stage D section guards */
                if(bb71_status!=2u){bb71_record_valid=0u;status=3u;}
                else{
                    bb71_generation=meta.generation;
                    bb72_committed=1u;bb72_committed_nonce=nonce;
                    bb72_committed_chunks=bb72_next_chunk;
                }
            }
        }
        bb72_upload=0u;
        bb72_reply(cmd,nonce,status,bb72_next_chunk,0);
    }else{ /* ABORT: invalidate any incomplete receive, never change song. */
        if(bb72_upload && nonce==bb72_nonce){bb72_upload=0u;bb71_record_valid=0u;}
        bb72_reply(cmd,nonce,0u,0u,0);
    }
    return 1u;
}
