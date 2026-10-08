static void bb430_set_leds(void)
{
    uint32_t k;
    bb40_set_leds();
    fm1_led_key(BB430_BTN_HOME,bb430_page==BB430_PAGE_HOME);
    fm1_led_key(BB430_BTN_SEL,bb430_page==BB430_PAGE_HOME || (bb430_page==BB430_PAGE_SEQ && (bb440_sel_tracking||bb440_undo_valid)));
    fm1_led_key(BB430_BTN_SEQ,bb430_page==BB430_PAGE_SEQ);
    fm1_led_key(BB430_BTN_FX,bb430_page==BB430_PAGE_SEQ);
    fm1_led_key(BB430_BTN_PLAY,bb430_seq_running!=0u || bb440_countin_active);
    fm1_led_key(BB430_BTN_REC,bb430_page==BB430_PAGE_SEQ && (bb440_rec_mode!=BB440_REC_OFF || bb440_recording_active));
    fm1_led_key(BB430_BTN_EDIT,bb430_page==BB430_PAGE_SAMPLER || bb430_page==BB430_PAGE_SYNTH || bb430_page==BB430_PAGE_DRUM ||
                (bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_FM && bb440_fm_note_edit));
    fm1_led_key(BB440_BTN_ARP,bb430_page==BB430_PAGE_SEQ && bb440_click_on);
    fm1_led_key(BB440_BTN_GLO,bb430_page==BB430_PAGE_SEQ && (bb440_tools_open || bb440_countin_bars!=BB440_COUNT_OFF));
    if (bb430_page==BB430_PAGE_SEQ) {
        fm1_led_key(BB40_BTN_OCT_DOWN,bb440_rec_timing!=BB440_TIMING_QNTZ);
        fm1_led_key(BB40_BTN_OCT_UP,bb440_seq_mute[bb430_seq_track]);
        for (k=24u;k<27u;k++) fm1_led_key(14u+k,bb430_seq_track<3u && k==24u+bb430_seq_track);
        if (bb430_seq_track==BB430_TRACK_DR)
            for (k=0u;k<BB_SAMPLE_PAD_COUNT;k++) fm1_led_key(14u+k,1);
    } else if (bb430_page==BB430_PAGE_DRUM) {
        fm1_led_key(BB40_BTN_OCT_DOWN,0); for (k=24u;k<27u;k++) fm1_led_key(14u+k,0);
        for (k=0u;k<BB_SAMPLE_PAD_COUNT;k++) fm1_led_key(14u+k,1);
    } else if (bb430_page==BB430_PAGE_HOME || bb430_page==BB430_PAGE_SYNTH || bb430_page==BB430_PAGE_MIXER) {
        fm1_led_key(BB40_BTN_OCT_DOWN,0); fm1_led_key(BB40_BTN_OCT_UP,0);
        for (k=24u;k<27u;k++) fm1_led_key(14u+k,0);
    }
}