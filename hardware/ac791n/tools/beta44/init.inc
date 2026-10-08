static void bb430_init(void)
{
    uint32_t t,s;
    bb430_page=BB430_PAGE_HOME; bb430_home_sel=0u; bb430_seq_return_page=BB430_PAGE_SAMPLER;
    bb430_seq_track=0u; bb430_seq_running=0u; bb430_seq_record=0u; bb430_seq_step=0u;
    bb430_seq_next_tick=0u; bb430_seq_prev_notes=0u; bb430_drum_prev_notes=0u;
    bb430_bpm=90u; bb430_fm_gate_key=0xFFu; bb431_seq_dirty_mask=0u;
    bb430_seq_clear_all();

    bb440_rec_mode=BB440_REC_OFF; bb440_rec_timing=BB440_TIMING_QNTZ;
    bb440_recording_active=0u; bb440_record_track=0xFFu; bb440_armed_track=0xFFu;
    bb440_click_on=0u; bb440_click_div=BB440_CLICK_EIGHTH; bb440_countin_bars=BB440_COUNT_OFF;
    bb440_countin_active=0u; bb440_tools_open=0u; bb440_tool=BB440_TOOL_HALF; bb440_fm_note_edit=0u;
    bb440_drum_selected_pad=7u; bb440_entry_velocity=110u; bb440_transport_tick=0u;
    bb440_countin_tick=0u; bb440_countin_total=0u; bb440_clock_next_tick=0u;
    bb440_fm_noteoff_tick=0u; bb440_fm_noteoff_active=0u;
    bb440_sel_hold_t0=bb440_glo_hold_t0=0u; bb440_sel_tracking=bb440_sel_long=0u;
    bb440_glo_tracking=bb440_glo_long=0u; bb440_click_rem=0u; bb440_click_scale=0u; bb440_undo_valid=0u;

    for (t=0u;t<BB430_SEQ_TRACKS;t++) {
        bb440_seq_length[t]=64u; bb440_seq_grid[t]=BB440_GRID_16; bb440_seq_swing[t]=50u;
        bb440_seq_mute[t]=0u; bb440_seq_edit_step[t]=0u;
        for (s=0u;s<BB430_SEQ_STEPS;s++) {
            bb440_seq_velocity[t][s]=110u; bb440_seq_free[t][s]=0u; bb440_seq_raw_tick[t][s]=0u;
        }
    }
    for (s=0u;s<BB430_SEQ_STEPS;s++) {
        bb430_seq_event[BB430_TRACK_DR][s]=0u; bb440_fm_gate[s]=75u;
    }

    bb40_edit_mode=0u; bb_chop_mode=0u; bb40_ui_dirty=1u;
}