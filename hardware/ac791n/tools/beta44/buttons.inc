static void bb430_handle_buttons(uint32_t notes)
{
    uint32_t p=fm1_in.pressed,r=fm1_in.released,now=fm1_ticks(),owned;
    owned=(1u<<BB430_BTN_HOME)|(1u<<BB430_BTN_SEL)|(1u<<BB430_BTN_SEQ)|
          (1u<<BB430_BTN_FX)|(1u<<BB430_BTN_EDIT)|(1u<<BB430_BTN_PLAY)|(1u<<BB430_BTN_REC);
    if (bb430_page==BB430_PAGE_SEQ)
        owned|=(1u<<BB440_BTN_GLO)|(1u<<BB440_BTN_ARP)|(1u<<BB40_BTN_OCT_DOWN)|(1u<<BB40_BTN_OCT_UP);
    fm1_in.pressed&=~owned; fm1_in.released&=~owned;

    if (p&(1u<<BB430_BTN_HOME)) { bb430_go_home(notes); return; }
    if (p&(1u<<BB430_BTN_PLAY)) bb430_seq_toggle();

    if (bb430_page==BB430_PAGE_HOME) {
        if (p&(1u<<BB430_BTN_SEL)) bb430_enter_home_selection(notes);
        return;
    }

    if (p&(1u<<BB430_BTN_SEQ)) { bb430_open_seq(notes); return; }
    if (p&(1u<<BB430_BTN_EDIT)) { bb431_edit_current(notes); return; }

    if (bb430_page==BB430_PAGE_SEQ) {
        if (p&(1u<<BB430_BTN_SEL)) { bb440_sel_tracking=1u; bb440_sel_long=0u; bb440_sel_hold_t0=now; }
        if (bb440_sel_tracking && !bb440_sel_long && (fm1_in.buttons&(1u<<BB430_BTN_SEL)) &&
            (uint32_t)(now-bb440_sel_hold_t0)>=BB440_HOLD_MS*1000u*FM1_TICKS_PER_US) {
            bb440_sel_long=1u; bb440_undo();
        }
        if ((r&(1u<<BB430_BTN_SEL)) && bb440_sel_tracking) {
            if (!bb440_sel_long) {
                if (bb440_tools_open) bb440_half_double((uint32_t)bb440_tool);
                else bb431_seq_clear_current();
            }
            bb440_sel_tracking=0u; bb440_sel_long=0u;
        }

        if (p&(1u<<BB440_BTN_GLO)) { bb440_glo_tracking=1u; bb440_glo_long=0u; bb440_glo_hold_t0=now; }
        if (bb440_glo_tracking && !bb440_glo_long && (fm1_in.buttons&(1u<<BB440_BTN_GLO)) &&
            (uint32_t)(now-bb440_glo_hold_t0)>=BB440_HOLD_MS*1000u*FM1_TICKS_PER_US) {
            bb440_glo_long=1u; bb440_tools_open^=1u; bb431_seq_mark(BB440_INFO_MASK);
        }
        if ((r&(1u<<BB440_BTN_GLO)) && bb440_glo_tracking) {
            if (!bb440_glo_long && !bb440_tools_open) bb440_cycle_countin();
            bb440_glo_tracking=0u; bb440_glo_long=0u;
        }

        if (bb440_tools_open) return;
        if (p&(1u<<BB430_BTN_FX)) { bb440_quantize_current(); return; }
        if (p&(1u<<BB440_BTN_ARP)) { bb440_toggle_click(); return; }
        if (p&(1u<<BB40_BTN_OCT_DOWN)) { bb440_cycle_timing(); return; }
        if (p&(1u<<BB40_BTN_OCT_UP)) { bb440_toggle_mute(); return; }
        if (p&(1u<<BB430_BTN_REC)) { bb440_cycle_rec_mode(); return; }
        return;
    }

    if (bb430_page!=BB430_PAGE_SAMPLER) return;
    if (p&(1u<<BB430_BTN_REC)) bb40_manual_toggle();
    if (fm1_in.pressed&(1u<<BB40_BTN_OCT_DOWN)) {
        fm1_in.pressed&=~(1u<<BB40_BTN_OCT_DOWN); bb40_link_chops^=1u; bb40_ui_dirty=1u;
    }
}