
#define BB440_BTN_GLO 7u
#define BB440_BTN_ARP 10u
#define BB440_REC_OFF 0u
#define BB440_REC_REC 1u
#define BB440_REC_OVR 2u
#define BB440_REC_WAIT 3u
#define BB440_TIMING_FREE 0u
#define BB440_TIMING_CURR 1u
#define BB440_TIMING_QNTZ 2u
#define BB440_GRID_8 0u
#define BB440_GRID_16 1u
#define BB440_GRID_32 2u
#define BB440_GRID_8T 3u
#define BB440_GRID_16T 4u
#define BB440_GRID_COUNT 5u
#define BB440_CLICK_QUARTER 0u
#define BB440_CLICK_EIGHTH 1u
#define BB440_CLICK_SIXTEENTH 2u
#define BB440_CLICK_8T 3u
#define BB440_CLICK_16T 4u
#define BB440_COUNT_OFF 0u
#define BB440_COUNT_ONE 1u
#define BB440_COUNT_TWO 2u
#define BB440_TOOL_HALF 0u
#define BB440_TOOL_DOUBLE 1u
#define BB440_HOLD_MS 550u
#define BB440_INFO_MASK 0x0381u

static const char BB440_PARITY_MARKER[] __attribute__((used)) = "SEQ DESKTOP PARITY 940";
static const char BB440_PPQN_MARKER[] __attribute__((used)) = "96 PPQN TRANSPORT";
static const char BB440_GRIDSET_MARKER[] __attribute__((used)) = "GRID 1/8 1/16 1/32 1/8T 1/16T";
static const char BB440_RECORD_MARKER[] __attribute__((used)) = "REC OVR WAIT";
static const char BB440_TIMING_MARKER[] __attribute__((used)) = "FREE CURR QNTZ";
static const char BB440_CLICK_MARKER[] __attribute__((used)) = "CLICK COUNTIN UNDO";
static const char BB440_QUANT_MARKER[] __attribute__((used)) = "APPLY QUANTISE FX";
static const char BB440_TOOLS_MARKER[] __attribute__((used)) = "SEQ TOOLS HALF DOUBLE";
static const char BB440_DRUM_MULTI_MARKER[] __attribute__((used)) = "DR MULTIHIT STEP MASK";
static const char BB440_FM_NOTE_MARKER[] __attribute__((used)) = "FM SEQ NOTE GATE EDIT";

static uint8_t bb440_seq_length[BB430_SEQ_TRACKS];
static uint8_t bb440_seq_grid[BB430_SEQ_TRACKS];
static uint8_t bb440_seq_swing[BB430_SEQ_TRACKS];
static uint8_t bb440_seq_mute[BB430_SEQ_TRACKS];
static uint8_t bb440_seq_edit_step[BB430_SEQ_TRACKS];
static uint8_t bb440_seq_velocity[BB430_SEQ_TRACKS][BB430_SEQ_STEPS];
static uint8_t bb440_seq_free[BB430_SEQ_TRACKS][BB430_SEQ_STEPS];
static uint16_t bb440_seq_raw_tick[BB430_SEQ_TRACKS][BB430_SEQ_STEPS];
static uint16_t bb440_fm_gate[BB430_SEQ_STEPS];

static uint8_t bb440_rec_mode;
static uint8_t bb440_rec_timing;
static uint8_t bb440_recording_active;
static uint8_t bb440_record_track;
static uint8_t bb440_armed_track;
static uint8_t bb440_click_on;
static uint8_t bb440_click_div;
static uint8_t bb440_countin_bars;
static uint8_t bb440_countin_active;
static uint8_t bb440_tools_open;
static uint8_t bb440_tool;
static uint8_t bb440_fm_note_edit;
static uint8_t bb440_drum_selected_pad;
static uint8_t bb440_entry_velocity;

static uint32_t bb440_transport_tick;
static uint32_t bb440_countin_tick;
static uint32_t bb440_countin_total;
static uint32_t bb440_clock_next_tick;
static uint32_t bb440_fm_noteoff_tick;
static uint8_t bb440_fm_noteoff_active;

static uint32_t bb440_sel_hold_t0;
static uint32_t bb440_glo_hold_t0;
static uint8_t bb440_sel_tracking;
static uint8_t bb440_sel_long;
static uint8_t bb440_glo_tracking;
static uint8_t bb440_glo_long;

static volatile uint16_t bb440_click_rem;
static volatile uint16_t bb440_click_scale;

static uint8_t bb440_undo_valid;
static uint8_t bb440_undo_track;
static uint8_t bb440_undo_event[BB430_SEQ_STEPS];
static uint8_t bb440_undo_velocity[BB430_SEQ_STEPS];
static uint8_t bb440_undo_free[BB430_SEQ_STEPS];
static uint16_t bb440_undo_raw[BB430_SEQ_STEPS];
static uint16_t bb440_undo_fm_gate[BB430_SEQ_STEPS];
static uint8_t bb440_undo_length;
static uint8_t bb440_undo_grid;
static uint8_t bb440_undo_swing;
static uint8_t bb440_undo_edit_step;

