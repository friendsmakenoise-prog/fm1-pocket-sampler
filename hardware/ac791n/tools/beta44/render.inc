static void bb430_render_seq(uint16_t *px,uint32_t sy)
{
    uint32_t r,c,s,x,y,t=(uint32_t)bb430_seq_track,edit=(uint32_t)bb440_seq_edit_step[bb430_seq_track];
    char bpm[4],len[4],sw[4],vel[4],gate[6]; const char *tn[5]={"A","B","C","FM","DR"};
    uint16_t run=bb430_seq_running?BB_YELLOW:BB_DIM,rec=bb440_rec_mode!=BB440_REC_OFF?BB_RED:BB_DIM;
    bb40_num3(bpm,(uint32_t)bb430_bpm); bb40_num3(len,(uint32_t)bb440_seq_length[t]);
    bb40_num3(sw,(uint32_t)bb440_seq_swing[t]); bb40_num3(vel,(uint32_t)bb440_entry_velocity);
    bb40_num3(gate,(t==BB430_TRACK_FM)?(uint32_t)bb440_fm_gate[edit]:0u);

    bb903_rect(px,sy,0,0,240,5,BB_GREEN); bb903_text(px,sy,8,9,"SEQ",BB_GREEN,2); bb903_text(px,sy,51,12,tn[t],BB_CYAN,1);
    bb903_text(px,sy,78,12,bpm,BB_WHITE,1); bb903_text(px,sy,104,12,"BPM",BB_DIM,1);
    bb903_text(px,sy,135,12,bb430_seq_running?"PLAY":"STOP",run,1); bb903_text(px,sy,181,12,bb440_rec_label(),rec,1);
    if (bb440_countin_active) bb903_text(px,sy,211,12,"CI",BB_YELLOW,1);

    for (r=0u;r<4u;r++) for (c=0u;c<16u;c++) {
        s=r*16u+c; x=8u+c*14u; y=44u+r*31u;
        if (s>=(uint32_t)bb440_seq_length[t]) { bb903_rect(px,sy,x,y,11,16,BB430_DARK); continue; }
        if (s==(uint32_t)bb430_seq_step && bb430_seq_running) bb903_rect(px,sy,x,y,11,16,BB_YELLOW);
        else if (bb440_event_active(t,s)) bb903_rect(px,sy,x,y,11,16,BB_GREEN);
        else { bb903_rect(px,sy,x,y,11,1,BB_DIM); bb903_rect(px,sy,x,y+15u,11,1,BB_DIM); }
        if (s==edit) { bb903_rect(px,sy,x,y,11,1,BB_CYAN); bb903_rect(px,sy,x,y+15u,11,1,BB_CYAN); }
        if ((c&3u)==0u) bb903_rect(px,sy,x,y+17u,11,2,BB40_ORANGE);
    }

    if (bb440_tools_open) {
        bb903_text(px,sy,8,174,"SEQ TOOLS",BB40_ORANGE,1);
        bb903_text(px,sy,82,174,bb440_tool==BB440_TOOL_HALF?"HALF":"DOUBLE",BB_YELLOW,1);
        bb903_text(px,sy,8,192,"SELECT CHOOSE  SEL EXEC",BB_WHITE,1);
        bb903_text(px,sy,8,208,"HOLD SEL UNDO  HOLD GLO BACK",BB_DIM,1);
    } else {
        bb903_text(px,sy,8,174,bb440_grid_label(bb440_seq_grid[t]),BB_CYAN,1);
        bb903_text(px,sy,48,174,"SW",BB_DIM,1); bb903_text(px,sy,66,174,sw,BB_WHITE,1);
        bb903_text(px,sy,94,174,"LEN",BB_DIM,1); bb903_text(px,sy,120,174,len,BB_WHITE,1);
        bb903_text(px,sy,151,174,bb440_seq_mute[t]?"MUTE":"LIVE",bb440_seq_mute[t]?BB_RED:BB_GREEN,1);

        bb903_text(px,sy,8,190,bb440_click_on?"CLK ON":"CLK OFF",bb440_click_on?BB_YELLOW:BB_DIM,1);
        bb903_text(px,sy,58,190,bb440_click_label(),BB_WHITE,1);
        bb903_text(px,sy,101,190,"CI",BB_DIM,1); bb903_text(px,sy,119,190,bb440_count_label(),BB_WHITE,1);
        bb903_text(px,sy,170,190,bb440_timing_label(),BB_CYAN,1);

        if (t==BB430_TRACK_FM && bb440_fm_note_edit) {
            bb903_text(px,sy,8,206,"FM NOTE",BB40_PINK,1); bb903_text(px,sy,61,206,"GATE",BB_DIM,1);
            bb903_text(px,sy,96,206,gate,BB_WHITE,1); bb903_text(px,sy,134,206,"K2 EVENT K4 LEN",BB_GREEN,1);
        } else {
            bb903_text(px,sy,8,206,"VEL",BB_DIM,1); bb903_text(px,sy,34,206,vel,BB_WHITE,1);
            bb903_text(px,sy,67,206,"K1 LEN K2 STEP K3 BPM K4 VEL",BB_GREEN,1);
        }
        bb903_text(px,sy,8,222,"ARP CLICK FX Q  GLO CI/TOOLS  HOLD SEL UNDO",BB_DIM,1);
    }
}