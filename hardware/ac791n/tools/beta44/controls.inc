static void bb430_seq_controls(uint32_t notes)
{
    int32_t sel,pre,alg,k1,k2,k3,k4,v;
    uint32_t e,t=(uint32_t)bb430_seq_track,old;
    (void)notes;
    sel=fm1_in.enc_steps[BB40_ENC_SELECT];
    pre=fm1_in.enc_steps[BB40_ENC_PRESETS];
    alg=fm1_in.enc_steps[BB40_ENC_ALGORITHM];
    k1=fm1_in.enc_steps[BB40_ENC_K1]; k2=fm1_in.enc_steps[BB40_ENC_K2];
    k3=fm1_in.enc_steps[BB40_ENC_K3]; k4=fm1_in.enc_steps[BB40_ENC_K4];
    for (e=0u;e<FM1_NENC;e++) fm1_in.enc_steps[e]=0;
    if (t>=BB430_SEQ_TRACKS) return;

    if (bb440_tools_open) {
        if (sel) { bb440_tool=(uint8_t)(sel>0?BB440_TOOL_DOUBLE:BB440_TOOL_HALF); bb431_seq_mark(BB440_INFO_MASK); }
        return;
    }

    if (sel) {
        v=(int32_t)bb440_click_div+(sel>0?1:-1);
        while (v<0) v+=5; v%=5; bb440_click_div=(uint8_t)v; bb431_seq_mark(BB440_INFO_MASK);
    }
    if (pre) {
        v=(int32_t)bb440_seq_grid[t]+(pre>0?1:-1);
        while (v<0) v+=BB440_GRID_COUNT; v%=BB440_GRID_COUNT; bb440_seq_grid[t]=(uint8_t)v;
        if (bb440_seq_edit_step[t]>=bb440_seq_length[t]) bb440_seq_edit_step[t]=0u;
        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));
    }
    if (alg) {
        v=(int32_t)bb440_seq_swing[t]+alg; if (v<50) v=50; if (v>75) v=75;
        bb440_seq_swing[t]=(uint8_t)v; bb431_seq_mark(BB440_INFO_MASK);
    }
    if (k1) {
        v=(int32_t)bb440_seq_length[t]+k1; if (v<1) v=1; if (v>64) v=64;
        bb440_seq_length[t]=(uint8_t)v;
        if (bb440_seq_edit_step[t]>=bb440_seq_length[t]) bb440_seq_edit_step[t]=(uint8_t)(bb440_seq_length[t]-1u);
        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));
    }
    if (k2) {
        if (t==BB430_TRACK_FM && bb440_fm_note_edit) bb440_fm_event_cursor(k2);
        else {
            old=(uint32_t)bb440_seq_edit_step[t];
            v=(int32_t)old+k2;
            while (v<0) v+=(int32_t)bb440_seq_length[t];
            v%=(int32_t)bb440_seq_length[t]; bb440_seq_edit_step[t]=(uint8_t)v;
            bb431_seq_mark_steps(old,(uint32_t)v);
        }
    }
    if (k3) {
        v=(int32_t)bb430_bpm+k3; if (v<40) v=40; if (v>240) v=240; bb430_bpm=(uint16_t)v;
        bb431_seq_mark(BB440_INFO_MASK);
    }
    if (k4) {
        if (t==BB430_TRACK_FM && bb440_fm_note_edit) bb440_fm_gate_nudge(k4);
        else {
            v=(int32_t)bb440_entry_velocity+k4*4; if (v<1) v=1; if (v>127) v=127;
            bb440_entry_velocity=(uint8_t)v; bb431_seq_mark(BB440_INFO_MASK);
        }
    }
}