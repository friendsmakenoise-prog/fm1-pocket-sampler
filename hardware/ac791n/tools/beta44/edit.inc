static __attribute__((noinline,used)) void bb431_edit_current(uint32_t notes)
{
    if (bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_FM) {
        bb440_fm_note_edit^=1u; bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK)); return;
    }
    if (bb430_page==BB430_PAGE_SEQ) {
        bb430_page=bb430_seq_return_page; bb440_tools_open=0u; bb440_fm_note_edit=0u;
        if (bb430_page==BB430_PAGE_SAMPLER) { bb_chop_mode=0u; bb40_edit_mode=1u; }
        bb430_silence_input_edges(notes); bb430_mark_page(); return;
    }
    if (bb430_page==BB430_PAGE_SAMPLER) {
        bb_chop_mode=0u; bb40_edit_mode=1u; bb40_manual_armed=0u;
        bb430_silence_input_edges(notes); bb430_mark_page();
    }
}