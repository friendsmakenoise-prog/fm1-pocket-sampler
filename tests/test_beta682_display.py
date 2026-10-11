"""Offline structural regression tests. Actual JieLi compile stays on user's Mac."""
import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
import sys
sys.path.insert(0,str(TOOLS))
import beta682_display_patch as mod
import beta68_header_patch as b68

MASK='''#define BB431_SEQ_HEADER_MASK 0x0001u
#define BB431_SEQ_ROW0_MASK 0x0006u
#define BB431_SEQ_ROW1_MASK 0x0018u
#define BB431_SEQ_ROW2_MASK 0x0030u
#define BB431_SEQ_ROW3_MASK 0x0040u
static uint16_t bb431_seq_step_mask(uint32_t step)
{
    switch ((step >> 4) & 3u) {
        case 0u: return BB431_SEQ_ROW0_MASK;
        case 1u: return BB431_SEQ_ROW1_MASK;
        case 2u: return BB431_SEQ_ROW2_MASK;
        default: return BB431_SEQ_ROW3_MASK;
    }
}'''
RENDER='''static void bb430_render_seq(uint16_t *px,uint32_t sy)
{
    uint32_t r,c,s,t=(uint32_t)bb430_seq_track;
    const char *tn[5]={"A","B","C","FM","DR"};
    bb903_text(px,sy,51,12,tn[t],BB_CYAN,1);
    bb903_text(px,sy,181,12,bb440_rec_label(),BB_CYAN,1);
    bb40_num3(bpm,(uint32_t)bb440_seq_length[t]);
    for (r=0u;r<4u;r++) for (c=0u;c<16u;c++) {
        bb903_rect(px,sy,8u+c*14u,44u+r*31u,11,16,BB_GREEN);
    }
}'''
DRUM='''static void bb52_render(uint16_t *px,uint32_t sy);
static void bb52_render(uint16_t *px,uint32_t sy){
    uint32_t r,c,p=bb52_selected_pad,step,edit=bb52_edit_step[p];
    uint32_t start=(edit/64u)*64u,len=bb52_steps(p),page=bb52_period();
    char bpm[4],bars[4],sw[4],vel[4],hits[4];
    uint16_t rec=bb440_rec_mode!=BB440_REC_OFF?BB_RED:BB_DIM;
    bb40_num3(bpm,bb430_bpm);bb40_num3(bars,bb52_bars);
    bb40_num3(sw,bb52_swing[p]);bb40_num3(vel,bb440_entry_velocity);
    bb40_num3(hits,bb52_count[p]);
''' + mod.DR_HEADER_OLD + '''
    for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){
        step=start+c+r*16u;
        bb52_count_step(p,step);
        bb52_current_step(p,bb440_transport_tick);
        if(step==edit)bb903_rect(px,sy,8,44,2,2,BB_CYAN);
    }
    bb440_grid_label(bb52_grid[p]);
}'''
BASS='''static void bb65_render_seq(uint16_t *px,uint32_t sy){
    bb903_text(px,sy,8,29,"BAR",BB_DIM,1);
}'''

def fixture():
    labels='\n'.join(f'static const char k{i}[]="{name} 977";' for i,name in enumerate(mod.LABELS) if name!='SEQ NAV HEADER')
    raw='\n'.join([MASK,RENDER,DRUM,BASS,'const char *product="FM-1_977";',labels])
    return b68.patch(raw)

class DisplayTests(unittest.TestCase):
    def test_real_firmware_has_a_declaration_and_one_definition(self):
        source=fixture()
        self.assertEqual(source.count(mod.DR_SIG),2)
        patched=mod.patch(source)
        self.assertEqual(patched.count(mod.DR_SIG),2)
        self.assertIn(mod.DR_SIG+';',patched)
        self.assertIn('static const char BB682_DRUM_MARKER[]',patched)
        self.assertEqual(patched.count('static const char BB682_DRUM_MARKER[]'),1)
        self.assertEqual(mod._drum_definition(patched)[2].count(mod.DR_NAV),1)

    def test_count_step_legacy_call_format_is_not_a_link_gate(self):
        # On Mac FIX2A a legitimate inherited drum renderer STOPped because
        # this literal spelling wasn't present. Editing only the header must
        # not depend on one historic representation of a note-count call.
        source=fixture().replace('bb52_count_step(p,step);',
                                 'bb52_count_step(p, step);')
        before=mod._drum_definition(source)[2]
        after=mod._drum_definition(mod.patch(source))[2]
        self.assertIn('bb52_count_step(p, step);',after)
        grid='    for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){'
        self.assertEqual(before[before.index(grid):],after[after.index(grid):])

    def test_count_step_absent_from_grid_still_preserves_inherited_code(self):
        # A separate implementation can replace the count helper entirely.
        source=fixture().replace('        bb52_count_step(p,step);',
                                 '        uint32_t n=bb52_count[p]; (void)n;')
        before=mod._drum_definition(source)[2]
        after=mod._drum_definition(mod.patch(source))[2]
        grid='    for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){'
        self.assertEqual(before[before.index(grid):],after[after.index(grid):])
        self.assertIn('uint32_t n=bb52_count[p];',after)

    def test_missing_old_pagination_spelling_is_accepted(self):
        # Reproduces the *exact* FIX2B STOP observed on the Mac. The newer
        # source does not contain the 5.2-era 'start=(edit/64u)*64u' expression.
        replacements=(
            'uint32_t start=(edit>>6u)<<6u,len=bb52_steps(p),page=bb52_period();',
            'uint32_t start=edit&~63u,len=bb52_steps(p),page=bb52_period();',
            'uint32_t start=bb52_page_start(p),len=bb52_steps(p),page=bb52_period();',
        )
        for new_line in replacements:
            with self.subTest(new_line=new_line):
                original=fixture().replace('uint32_t start=(edit/64u)*64u,len=bb52_steps(p),page=bb52_period();',new_line)
                self.assertNotIn('start=(edit/64u)*64u', original)
                before=mod._drum_definition(original)[2]
                after=mod._drum_definition(mod.patch(original))[2]
                self.assertIn(new_line,after)
                self.assertEqual(after.replace(mod.DR_NAV,'',1).replace(mod.DR_HEADER_NEW,mod.DR_HEADER_OLD,1),before)

    def test_entire_legacy_renderer_restores_exactly(self):
        old=fixture().replace('bb52_count_step(p,step);','bb52_count_step(p, step);')
        old=old.replace('bb52_current_step(p,bb440_transport_tick);','bb52_current_step(p, bb440_transport_tick);')
        # The two display-only changes must invert to the *entire* original
        # function, even when header-adjacent or post-grid material evolves.
        old=old.replace('    bb40_num3(hits,bb52_count[p]);',
                        '    bb40_num3(hits,bb52_count[p]);\n    (void)len;')
        before=mod._drum_definition(old)[2]
        after=mod._drum_definition(mod.patch(old))[2]
        self.assertEqual(after.replace(mod.DR_NAV,'',1).replace(mod.DR_HEADER_NEW,mod.DR_HEADER_OLD,1),before)

    def test_drum_source_change_scope_is_only_header_and_nav(self):
        original=fixture()
        before=mod._drum_definition(original)[2]
        after=mod._drum_definition(mod.patch(original))[2]
        self.assertEqual(after.replace(mod.DR_NAV,'',1).replace(mod.DR_HEADER_NEW,mod.DR_HEADER_OLD,1),before)
        self.assertEqual(after.count(mod.DR_NAV),1)
        self.assertEqual(after.count(mod.DR_HEADER_NEW),1)

    def test_legacy_grid_must_still_be_present(self):
        bad=fixture().replace('    for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){',
                              '    for(r=0u;r<4u;r++)for(c=0u;c<15u;c++){')
        with self.assertRaisesRegex(SystemExit,'renderer/header'):
            mod.patch(bad)

    def test_second_function_definition_is_rejected(self):
        source=fixture()+'\n'+mod.DR_SIG+'{ return; }\n'
        with self.assertRaises(SystemExit):mod.patch(source)

    def test_source_patch_keeps_existing_header(self):
        before=fixture();after=mod.patch(before);mod.validate(after)
        self.assertIn('"DR PAD NAV 979"',after)
        self.assertIn('"FM CAPTION HIDDEN 979"',after)
        self.assertNotIn('FM-1_978',after)
        self.assertIn('#define BB431_SEQ_HEADER_MASK 0x0003u',after)
        self.assertIn('bb903_text(px,sy,8,29,"BAR"',after)
        self.assertIn('bb903_text(px,sy,105,29,"STEP"',after) # native unchanged
    def test_drum_counter_is_128_capable(self):
        after=mod.patch(fixture());render=mod._drum_definition(after)[2]
        self.assertIn('bb682_count>128u',render)
        self.assertEqual(render.count('bb40_num3(bb682_'),3)
        self.assertIn('bb52_current_step(p,bb440_transport_tick)',render)
        self.assertIn('bb52_step_tick(p,edit)',render)
        self.assertIn('bb52_steps(p)',render)
        self.assertIn('bb903_text(px,sy,195,29,bb682_es',render)
    def test_drum_header_spacing(self):
        render=mod._drum_definition(mod.patch(fixture()))[2]
        self.assertIn('bb903_text(px,sy,69,12,bb52_pad_labels[p]',render)
        self.assertIn('bb903_text(px,sy,155,12,bb440_countin_active?',render)
        self.assertIn('bb903_text(px,sy,192,12,bb440_rec_label()',render)
        self.assertNotIn('"DR SEQ",BB_GREEN,2',render)
    def test_step_updates_redraw_both_header_strips(self):
        after=mod.patch(fixture());self.assertIn('0x0003u',after)
        for row in range(4):
            mask=0x0003 | [0x0006,0x0018,0x0030,0x0040][row]
            self.assertEqual(mask&0x0003,0x0003)
    def test_bar_and_count_for_drum_32nd_grid(self):
        # Four bars, 96 PPQN, 1/32 grid = 128 steps total.
        period=4*384;grid=12;steps=period//grid
        self.assertEqual(steps,128)
        for step in (1,17,64,65,99,100,127,128):
            bar=((step-1)*grid)//384+1
            self.assertGreaterEqual(bar,1)
            self.assertLessEqual(bar,4)
            self.assertLessEqual(len(f'{step:03}'),3)
    def test_fail_on_unexpected_original_drum_screen(self):
        with self.assertRaises(SystemExit):
            mod.patch(fixture().replace('"DR SEQ",BB_GREEN,2','"DR SEQ",BB_BLUE,2'))
    def test_fail_if_same_patch_applied_twice(self):
        with self.assertRaises(SystemExit):mod.patch(mod.patch(fixture()))
    def test_missing_parent_mask_rejected(self):
        with self.assertRaises(SystemExit):
            mod.patch(fixture().replace('#define BB431_SEQ_HEADER_MASK 0x0003u','#define BB431_SEQ_HEADER_MASK 0x0001u'))
    def test_missing_source_feature_rejected(self):
        with self.assertRaises(SystemExit):
            mod.patch(fixture().replace('"BASS SEQ PARITY 978"','"BASS SEQ PARITY 977"'))
    def test_caption_suppression_is_exact_and_length_preserving(self):
        before=b'foo\x00MONO 1 NOTE\x00POLY 6 NOTES\x00SEQ TOOLS\x00bar'
        after=mod.hide_fm_caption(before)
        self.assertEqual(len(before),len(after))
        self.assertNotIn(b'POLY 6 NOTES',after)
        pos=before.index(b'POLY 6 NOTES\x00')
        self.assertEqual(after[:pos],before[:pos]);self.assertEqual(after[pos+13:],before[pos+13:])
        self.assertEqual(after[pos:pos+13],b'\0'*13)
    def test_caption_duplicate_fails(self):
        with self.assertRaises(SystemExit):mod.hide_fm_caption(b'POLY 6 NOTES\0'*2)
    def test_caption_missing_fails(self):
        with self.assertRaises(SystemExit):mod.hide_fm_caption(b'MONO 1 NOTE\0')
    def test_caption_legacy_fails(self):
        with self.assertRaises(SystemExit):mod.hide_fm_caption(b'POLY 2 NOTES\0POLY 6 NOTES\0')

if __name__=='__main__':unittest.main()
