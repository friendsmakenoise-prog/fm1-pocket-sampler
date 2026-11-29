/* SPDX-License-Identifier: GPL-3.0-only
 * Native link review only, on exact B191 full-FX lineage.
 * Existing 0x03/04/05 recovery clients retained; no new raw flash API.
 */
#ifndef B195_LINK_REVIEW_ONLY
#error "B195 native review only"
#endif
#if B195_DATA_BODY != 159u
#error "Packed write frame changed"
#endif
typedef char b195_rx_size_guard[(sizeof(sx_frame)>=B195_DATA_BODY)?1:-1];
static const char b195_marker[] __attribute__((used))="B195 PACKED BANK RESTORE REVIEW";
static int b195_classify(void*ctx,uint8_t bank,uint32_t*crc){
    (void)ctx;
    if(bank<3u){
        bf_store f=stagebi_store();
        int state=beta101_slot_state(&f,bank);
        if(state==B100_EMPTY)return 0;
        if(state!=B100_OWNED_VALID)return -1;
    }else if(bank==3u){
        int state=bk11k_region_state();
        if(state==0)return 0;
        if(state!=1)return -1;
    }else return -1;
    return b186_validate(0,bank,crc)==0?1:-1;
}
static int b195_start(void*ctx,uint8_t bank,uint16_t nonce,uint32_t crc,int backed){
    (void)ctx;
    if(bank<3u){
        bf_store f=stagebi_store();f.invalidate_playback=beta100_dismount;f.erase4k=beta101_hal_erase;
        beta100_backed_up_on_wire[bank]=0u;stagebi_usb_receiver.committed=0u;
        return bf_start(&stagebi_usb_receiver.upload,&f,bank,nonce,crc,1,1,backed,!backed,1);
    }
    if(bank==3u){
        bk11i_flash f=bk11k_flash();bk11j_runtime.backup_proven=0u;
        return bk11i_begin(&bk11j_runtime.writer,&f,crc,1,1,1,1);
    }
    return -1;
}
static int b195_chunk(void*ctx,uint8_t bank,uint16_t nonce,uint16_t index,const uint8_t*p){
    unsigned i;(void)ctx;
    if(bank<3u){
        for(i=0u;i<4u;i++)if(bf_chunk(&stagebi_usb_receiver.upload,nonce,(uint16_t)(index*4u+i),p+i*32u)!=BF_OK)return -1;
        return 0;
    }
    if(bank==3u){
        for(i=0u;i<128u;i++)bk11j_runtime.page[(index&1u)*128u+i]=p[i];
        if(index&1u)return bk11i_page(&bk11j_runtime.writer,index/2u,bk11j_runtime.page);
        return 0;
    }
    return -1;
}
static int b195_finish(void*ctx,uint8_t bank,uint16_t nonce,uint32_t expected){
    uint32_t actual=0u;(void)ctx;
    if(bank<3u){
        if(bf_verify(&stagebi_usb_receiver.upload,nonce)!=BF_OK||bf_commit(&stagebi_usb_receiver.upload,nonce)!=BF_OK)return -1;
        stagebi_usb_receiver.committed=0u;
    }else if(bank==3u){
        if(bk11i_verify(&bk11j_runtime.writer)!=BK11I_OK)return -1;
    }else return -1;
    return b186_validate(0,bank,&actual)==0&&actual==expected?0:-1;
}
static void b195_abort(void*ctx,uint8_t bank){
    (void)ctx;
    if(bank<3u){bf_cancel(&stagebi_usb_receiver.upload);stagebi_usb_receiver.committed=0u;beta100_backed_up_on_wire[bank]=0u;}
    else if(bank==3u){bk11i_abort(&bk11j_runtime.writer);bk11j_runtime.backup_proven=0u;}
}
static __attribute__((noinline,used,minsize)) uint32_t b195_usb_service(void){
    const uint8_t*frame;uint32_t n,now=bb_ms();uint8_t out[15],was=b195_live.active;
    b183_answer answer;
    b195_backend backend={b195_classify,b195_start,b195_chunk,b195_finish,b195_abort,0};
    uint8_t idle=(uint8_t)(b186_idle()&&b170_home()&&!recovery_mode);
    /* Reused legacy writer buffers are exclusively owned during B195.
     * No other SysEx reaches a writer while active. Any interleaving
     * aborts the single-copy transaction, never executes that frame. */
    b195_tick(&b195_live,&backend,idle,now);
    /* OTA/bootloader requests are latched by USB polling outside the SysEx
     * dispatcher. Never enter either path during a packed NOR transaction.
     * Drop the overlapping request; the owner must start it again explicitly. */
    if(was&&(usb.ota_req||usb.uboot_req)){
        b195_cancel(&b195_live,&backend);usb.ota_req=0u;usb.uboot_req=0u;
        if(ota_frame_get(&frame,&n))ota_frame_done();
        return 1u;
    }
    if(!ota_frame_get(&frame,&n))return was?1u:0u;
    if(n<5u||frame[0]!=0x7du||frame[1]!=0x42u||frame[2]!=0x42u||frame[3]!=0x07u||
       frame[4]<B195_CAPS||frame[4]>B195_ABORT){
        if(was){b195_cancel(&b195_live,&backend);ota_frame_done();return 1u;}
        /* Keep proof only over 0x07 checksums; a new read OPEN/CAPS,
         * legacy operation, project or OTA frame invalidates it. */
        if(!(n>=5u&&frame[0]==0x7du&&frame[1]==0x42u&&frame[2]==0x42u&&frame[3]==0x07u&&
             (frame[4]==B187_BANK_CRC||frame[4]==B187_DRUM_CRC||frame[4]==B186_READ||frame[4]==B186_END)))
            b195_live.proof.valid=0u;
        return 0u;
    }
    if(b186_live.active){b186_live.active=0u;b195_live.proof.valid=0u;idle=0u;}
    if(usb.ota_req||usb.uboot_req){
        /* Refuse a simultaneous packed command before it can erase. */
        b195_cancel(&b195_live,&backend);usb.ota_req=0u;usb.uboot_req=0u;
        ota_frame_done();return 1u;
    }
    if(b183_review_tx_failed||b186_tx_failed){b195_cancel(&b195_live,&backend);ota_frame_done();return 1u;}
    (void)b195_receive(&b195_live,&backend,idle,b170_physical_chord(),now,frame,n,&answer);
    ota_frame_done();
    if((was||b195_live.active)&&(usb.ota_req||usb.uboot_req)){
        b195_cancel(&b195_live,&backend);usb.ota_req=0u;usb.uboot_req=0u;answer.status=B183_LOCKED;
    }
    if(b183_reply(&answer,out,sizeof(out))!=sizeof(out)||ota_wire_send(out,sizeof(out))!=0){
        b195_cancel(&b195_live,&backend);b183_review_tx_failed=1u;
    }
    return 1u;
}
