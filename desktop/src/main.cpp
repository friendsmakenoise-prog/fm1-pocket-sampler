#include "fm1/DrumSequencer.h"
#include "fm1/FmSynth.h"
#include "fm1/MixerFx.h"
#include "fm1/RecordWorkflow.h"
#include "fm1/Sampler.h"
#include "fm1/Sequencer.h"
#include "fm1/SynthPerformance.h"
#include "fm1/WavFile.h"

#include "raylib.h"

#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cctype>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <cstdlib>
#include <iomanip>
#include <limits>
#include <mutex>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace {

constexpr int kInitialWidth = 1320;
constexpr int kInitialHeight = 840;
constexpr std::size_t kMaxSlices = fm1::Sampler::kMaxSlices;
constexpr std::size_t kTrackCount = 3; // sampler tracks A/B/C
constexpr std::size_t kSynthSeqTrack = 3;
constexpr std::size_t kDrumSeqTrack = 4;
constexpr std::size_t kDrumPadCount = 16;
constexpr std::size_t kNoSeqTrack = fm1::Sequencer::kTrackCount;
constexpr uint32_t kOutputSampleRate = 44100;
constexpr double kBootDurationSeconds = 1.65;

// Orange FM-1 palette.
constexpr Color kBodyOrange{244, 74, 26, 255};
constexpr Color kBodyOrangeDark{193, 54, 25, 255};
constexpr Color kButtonOrange{167, 55, 34, 255};
constexpr Color kButtonOrangeActive{111, 39, 28, 255};
constexpr Color kPanelInk{35, 24, 21, 255};
constexpr Color kCream{247, 234, 219, 255};
constexpr Color kScreenBg{14, 20, 19, 255};
constexpr Color kScreenGreen{171, 209, 184, 255};
constexpr Color kScreenDim{91, 125, 103, 255};
constexpr Color kMarker{255, 211, 78, 255};
constexpr Color kSynthCyan{74, 235, 255, 255};
constexpr Color kSynthPink{255, 69, 196, 255};
constexpr Color kSynthPurple{127, 77, 255, 255};
constexpr Color kSynthBlue{37, 65, 126, 255};
constexpr Color kDrumGold{255, 190, 72, 255};
constexpr Color kDrumRed{231, 81, 58, 255};
constexpr Color kMixerBlue{94, 186, 232, 255};

std::recursive_mutex gAudioMutex;
std::atomic<float> gMasterVolume{0.82f};

enum class ChopMode : int { Equal8 = 0, Equal16, Equal24, Manual };
enum class InstrumentMode : int { Sampler = 0, Synth, Drum, Mixer, Count };
enum class ScreenPage : int { Home = 0, Edit, Synth, Drum, Mixer, Env, Lfo, Arp, Seq, Global };
enum class EditStage : int { Trim = 0, Chop };
enum class AuditionMode : int { None = 0, Pre, Gate, OneShot, Loop, Tail };
enum class MixerView : int { Level = 0, Filter, Compressor, Duck, DelaySend, LofiSend, MasterFx };
enum class SeqTool : int { Half = 0, Double, Count };
enum class ButtonGesture : int { None = 0, ShortPress, LongPress };

struct ButtonHoldState {
    bool tracking = false;
    bool longFired = false;
    double pressedAt = 0.0;
};

struct DrumState {
    fm1::SampleBuffer sampleBank;
    fm1::Sampler sampler;
    std::array<std::pair<std::size_t, std::size_t>, kDrumPadCount> originalRanges{};
    std::size_t selectedPad = 0;
    bool loaded = false;
    std::string kitName = "BB-01 PROTOTYPE";
    std::string loadError;
};

struct TrackState {
    fm1::SampleBuffer sample;
    fm1::Sampler sampler;
    std::size_t activeSlices = 16;
    ChopMode chopMode = ChopMode::Equal16;
    std::vector<std::size_t> manualMarkers;
    std::size_t masterStart = 0;
    std::size_t masterEnd = 0;
    std::size_t selectedSlice = 0;
    std::size_t viewStart = 0;
    std::size_t viewEnd = 0;
    bool mono = true;
    bool linkChops = true;
    bool manualPunchStarted = false;
    std::size_t manualNextKey = 0; // 0=S01 start confirmation, 1=S02 boundary, ...
    std::size_t manualCueKey = kMaxSlices; // existing chop used as the current rehearsal start
    std::atomic<bool> previewPlaying{false};
    double previewPosition = 0.0;
    std::size_t previewStart = 0;
    std::size_t previewEnd = 0;
    AuditionMode auditionMode = AuditionMode::None;
    bool auditionGateHeld = false;
    std::string sourceName = "EMPTY";
    std::string sourcePath;
};

struct UiState {
    std::size_t activeTrack = 0;
    InstrumentMode mode = InstrumentMode::Sampler;
    InstrumentMode homeSelection = InstrumentMode::Sampler;
    ScreenPage page = ScreenPage::Home;
    // SEQ behaves like a temporary performance view: pressing it again returns
    // to the last working page for the current instrument. This keeps HOME as
    // the deliberate top-level instrument switch rather than routine navigation.
    ScreenPage samplerSeqReturnPage = ScreenPage::Edit;
    ScreenPage synthSeqReturnPage = ScreenPage::Synth;
    ScreenPage drumSeqReturnPage = ScreenPage::Drum;
    EditStage editStage = EditStage::Trim;
    bool punchArmed = false;
    bool autoAudition = true;
    bool panning = false;
    Vector2 panAnchorMouse{};
    std::size_t panAnchorStart = 0;
    std::size_t panAnchorEnd = 0;
    int auditionKeyCode = 0;
    bool auditionFromMouse = false;
    std::size_t synthSelectedOperator = 0;
    std::size_t synthEnvStage = 0;
    int synthMouseNote = -1;
    int synthOctave = 0;
    bool synthSeqNoteEdit = false;
    bool drumPadMuteMode = false;
    bool seqToolsOpen = false;
    SeqTool seqTool = SeqTool::Half;
    MixerView mixerView = MixerView::Level;
    // FX is a temporary performance view outside SEQ: remember the exact
    // instrument/page (and mixer strip when relevant) so FX1 -> FX2 returns
    // exactly where the performer came from.
    bool fxQuickActive = false;
    InstrumentMode fxReturnMode = InstrumentMode::Sampler;
    ScreenPage fxReturnPage = ScreenPage::Edit;
    MixerView fxReturnMixerView = MixerView::Level;
    std::size_t synthSeqEventCursor = 0;
    std::array<int, kMaxSlices> synthHeldMidiByKey = [] { std::array<int, kMaxSlices> a{}; a.fill(-1); return a; }();
    std::string status = "HOME: choose SAMPLER / SYNTH / DRUM / MIXER.";
};

std::array<TrackState, kTrackCount> gTracks;
fm1::FmSynth gSynth{kOutputSampleRate};
DrumState gDrums;
fm1::MixerFx gMixerFx{kOutputSampleRate};
std::array<std::vector<float>, fm1::MixerFx::kChannelCount> gMixerScratch;
UiState gUi;

enum class RecordTimingMode : int { Quantized = 0, Free, CurrentStep };

struct SequencerState {
    fm1::Sequencer engine;
    fm1::DrumPattern drums;
    fm1::RecordWorkflow workflow;
    std::array<std::size_t, fm1::Sequencer::kTrackCount> editStep{};
    std::array<std::size_t, kDrumPadCount> drumEditStep{};
    bool running = false;
    // REC / OVR / WAIT is shared by all five sequencer lanes. recordingTrack
    // is latched when a take begins so changing the visible lane cannot
    // accidentally redirect a destructive first pass.
    bool recordingActive = false;
    std::size_t armedRecordTrack = kNoSeqTrack;
    std::size_t recordingTrack = kNoSeqTrack;
    bool countInActive = false;
    std::uint64_t countInTick = 0;
    double countInPhaseFrames = 0.0;
    RecordTimingMode recordMode = RecordTimingMode::Quantized;
    std::uint8_t velocity = 110;
    std::uint64_t globalTick = 0;
    double phaseFrames = 0.0;

    bool clickEnabled = false;
    unsigned int clickFramesRemaining = 0;
    unsigned int clickFramesTotal = 1;
    double clickPhase = 0.0;
    double clickFrequency = 1200.0;
    float clickAmplitude = 0.15f;
};

struct PendingSynthNoteOff {
    bool active = false;
    int midiNote = 60;
    std::uint64_t offTick = 0;
};

struct PendingSynthPhraseCapture {
    bool active = false;
    std::size_t step = 0;
    std::uint32_t serial = 0;
    double startTransportTick = 0.0;
    std::uint32_t unitTicks = 24;
};

struct SynthPerformanceState {
    fm1::SynthPerformance config;
    std::array<bool, 128> heldRoots{};
    std::array<std::uint32_t, 128> heldSerial{};
    std::array<float, 128> heldVelocity{};
    std::uint32_t nextHeldSerial = 1;
    int monoCurrentRoot = -1;
    std::array<std::array<std::uint8_t, fm1::NoteSet::kMaxNotes>, 128> generatedNotes{};
    std::array<std::uint8_t, 128> generatedCount{};
    std::array<std::uint8_t, 128> generatedRefCount{};
    int arpCurrentNote = -1;
    std::size_t arpIndex = 0;
    int arpDirection = 1;
    std::uint32_t randomState = 0x1f2e3d4cU;
    std::uint64_t arpOffTick = 0;
    std::uint64_t localTick = 0;
    double localPhaseFrames = 0.0;
    bool localClockRunning = false;
};

SequencerState gSeq;

struct SequencerUndoState {
    bool valid = false;
    bool drumPattern = false;
    std::size_t trackIndex = 0;
    fm1::SequenceTrack track{};
    fm1::TickNoteLane synthTickLane{};
    fm1::DrumPattern drums{};
    std::size_t editStep = 0;
    std::array<std::size_t, kDrumPadCount> drumEditStep{};
    std::size_t synthEventCursor = 0;
    const char* label = "pattern edit";
};

SequencerUndoState gSeqUndo;
SynthPerformanceState gSynthPerf;
std::array<PendingSynthNoteOff, 32> gSynthSeqNoteOffs{};
std::array<PendingSynthPhraseCapture, 128> gSynthPhraseCaptures{};
std::array<std::uint32_t, fm1::SequenceTrack::kMaxSteps> gSynthPhraseSerialByStep{};
std::array<std::uint16_t, fm1::SequenceTrack::kMaxSteps> gSynthPhraseMaxGateByStep{};
std::uint32_t gNextSynthPhraseSerial = 1;

const std::array<int, kMaxSlices> kTriggerKeys = {
    // Mirrors the FM-1's F-based chromatic keybed on a two-row QWERTY layout.
    // F F# G G# A A# B C C# D D# E | F F# G G# A A# B C C# D D# E
    KEY_Z, KEY_S, KEY_X, KEY_D, KEY_C, KEY_F,
    KEY_V, KEY_B, KEY_H, KEY_N, KEY_J, KEY_M,
    KEY_Q, KEY_TWO, KEY_W, KEY_THREE, KEY_E, KEY_FOUR,
    KEY_R, KEY_T, KEY_SIX, KEY_Y, KEY_SEVEN, KEY_U
};

const std::array<std::size_t, 5> kMasterAuditionPhysicalKeys = {0, 2, 4, 6, 7};
const std::array<const char*, 5> kMasterAuditionLabels = {"PRE", "GATE", "1SHOT", "LOOP", "TAIL"};
const std::array<const char*, 5> kMixerChannelLabels = {"A", "B", "C", "FM", "DR"};

int mixerMuteChannelForKey(std::size_t keyIndex) {
    for (std::size_t channel = 0; channel < kMasterAuditionPhysicalKeys.size(); ++channel)
        if (kMasterAuditionPhysicalKeys[channel] == keyIndex) return static_cast<int>(channel);
    return -1;
}

const std::array<const char*, kDrumPadCount> kDrumFiles = {
    "01_KICK_TIGHT.wav", "02_KICK_SUB.wav", "03_SNARE_DRY.wav", "04_SNARE_THICK.wav",
    "05_CLAP.wav", "06_CHH_TIGHT.wav", "07_CHH_LOFI.wav", "08_OHH.wav",
    "09_CONGA.wav", "10_BONGO.wav", "11_SHAKER.wav", "12_RIM.wav",
    "13_CRASH.wav", "14_RIDE.wav", "15_TRIANGLE.wav", "16_THUMBS.wav"
};

const std::array<const char*, kDrumPadCount> kDrumPadLabels = {
    "KICK 1", "KICK 2", "SNARE 1", "SNARE 2",
    "CLAP", "CHH 1", "CHH 2", "OHH",
    "CONGA", "BONGO", "SHAKER", "RIM",
    "CRASH", "RIDE", "TRI", "THUMBS"
};

TrackState& activeTrack() { return gTracks[gUi.activeTrack]; }
const TrackState& activeTrackConst() { return gTracks[gUi.activeTrack]; }

const char* trackLetter(std::size_t index) {
    static constexpr std::array<const char*, 3> labels{"A", "B", "C"};
    return labels[std::min<std::size_t>(index, 2)];
}

const char* modeLabel(InstrumentMode mode) {
    switch (mode) {
        case InstrumentMode::Sampler: return "SAMPLER";
        case InstrumentMode::Synth: return "SYNTH";
        case InstrumentMode::Drum: return "DRUM";
        case InstrumentMode::Mixer: return "MIXER";
        case InstrumentMode::Count: break;
    }
    return "MODE";
}

std::size_t activeSequencerTrackIndex() {
    if (gUi.mode == InstrumentMode::Synth) return kSynthSeqTrack;
    if (gUi.mode == InstrumentMode::Drum) return kDrumSeqTrack;
    if (gUi.mode == InstrumentMode::Sampler) return gUi.activeTrack;
    return kNoSeqTrack;
}

void captureSequencerUndo(std::size_t seqIndex, const char* label);
void undoLastSequencerEdit();

const char* sequencerTrackLabel(std::size_t index) {
    if (index == kSynthSeqTrack) return "FM";
    if (index == kDrumSeqTrack) return "DR";
    return trackLetter(index);
}

InstrumentMode cycleHomeMode(InstrumentMode mode, int delta) {
    const int count = static_cast<int>(InstrumentMode::Count);
    int value = static_cast<int>(mode);
    value = (value + (delta > 0 ? 1 : -1)) % count;
    if (value < 0) value += count;
    return static_cast<InstrumentMode>(value);
}

int synthMidiForKey(std::size_t keyIndex) {
    const int base = 53 + static_cast<int>(std::min<std::size_t>(keyIndex, 26));
    return std::clamp(base + gUi.synthOctave * 12, 0, 127);
}

std::string synthNoteLabel(int midiNote) {
    midiNote = std::clamp(midiNote, 0, 127);
    return std::string(fm1::FmSynth::noteName(midiNote)) + std::to_string(midiNote / 12 - 1);
}

bool anyHeldSynthRoots() {
    for (bool held : gSynthPerf.heldRoots) if (held) return true;
    return false;
}

void resetSynthPerformanceVoices(bool clearHeld = true) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    for (std::size_t note = 0; note < gSynthPerf.generatedRefCount.size(); ++note) {
        if (gSynthPerf.generatedRefCount[note] > 0) gSynth.noteOff(static_cast<int>(note));
    }
    if (gSynthPerf.arpCurrentNote >= 0) gSynth.noteOff(gSynthPerf.arpCurrentNote);
    gSynthPerf.generatedRefCount.fill(0);
    gSynthPerf.generatedCount.fill(0);
    for (auto& notes : gSynthPerf.generatedNotes) notes.fill(0);
    if (gSynthPerf.monoCurrentRoot >= 0) gSynth.noteOff(gSynthPerf.monoCurrentRoot);
    gSynthPerf.monoCurrentRoot = -1;
    if (clearHeld) {
        gSynthPerf.heldRoots.fill(false);
        gSynthPerf.heldSerial.fill(0);
        gSynthPerf.heldVelocity.fill(0.0f);
        gSynthPerf.nextHeldSerial = 1;
    }
    gSynthPerf.arpCurrentNote = -1;
    gSynthPerf.arpIndex = 0;
    gSynthPerf.arpDirection = 1;
    gSynthPerf.arpOffTick = 0;
    gSynthPerf.localTick = 0;
    gSynthPerf.localPhaseFrames = 0.0;
    gSynthPerf.localClockRunning = false;
    if (clearHeld) {
        gUi.synthHeldMidiByKey.fill(-1);
        gUi.synthMouseNote = -1;
    }
}

struct ArpPool {
    std::array<int, 128> notes{};
    std::size_t count = 0;
};

ArpPool buildArpPool() {
    std::array<bool, 128> present{};
    for (std::size_t root = 0; root < gSynthPerf.heldRoots.size(); ++root) {
        if (!gSynthPerf.heldRoots[root]) continue;
        const auto expanded = gSynthPerf.config.notesForRoot(static_cast<int>(root));
        for (std::size_t i = 0; i < expanded.count; ++i) present[expanded.notes[i]] = true;
    }
    ArpPool pool{};
    for (std::size_t note = 0; note < present.size(); ++note)
        if (present[note]) pool.notes[pool.count++] = static_cast<int>(note);
    return pool;
}

int chooseNextArpNote(const ArpPool& pool) {
    if (pool.count == 0) return -1;
    const auto pattern = gSynthPerf.config.arpPattern();
    if (pattern == fm1::ArpPattern::Random) {
        auto x = gSynthPerf.randomState;
        x ^= x << 13; x ^= x >> 17; x ^= x << 5;
        gSynthPerf.randomState = x;
        return pool.notes[x % pool.count];
    }
    if (pattern == fm1::ArpPattern::Down) {
        const std::size_t index = pool.count - 1 - (gSynthPerf.arpIndex % pool.count);
        gSynthPerf.arpIndex = (gSynthPerf.arpIndex + 1) % pool.count;
        return pool.notes[index];
    }
    if (pattern == fm1::ArpPattern::UpDown) {
        gSynthPerf.arpIndex = std::min(gSynthPerf.arpIndex, pool.count - 1);
        const int note = pool.notes[gSynthPerf.arpIndex];
        if (pool.count > 1) {
            if (gSynthPerf.arpDirection > 0) {
                if (gSynthPerf.arpIndex + 1 >= pool.count) {
                    gSynthPerf.arpDirection = -1;
                    --gSynthPerf.arpIndex;
                } else ++gSynthPerf.arpIndex;
            } else {
                if (gSynthPerf.arpIndex == 0) {
                    gSynthPerf.arpDirection = 1;
                    ++gSynthPerf.arpIndex;
                } else --gSynthPerf.arpIndex;
            }
        }
        return note;
    }
    const int note = pool.notes[gSynthPerf.arpIndex % pool.count];
    gSynthPerf.arpIndex = (gSynthPerf.arpIndex + 1) % pool.count;
    return note;
}

void printArpNoteToSequencer(int midiNote, std::uint64_t tick, std::uint64_t rateTicks) {
    if (!gSeq.running || !gSeq.recordingActive || gSeq.recordingTrack != kSynthSeqTrack) return;
    if (gSynthPerf.config.mode() != fm1::SynthPlayMode::Arp) return;
    const auto period = gSeq.engine.patternTicks(kSynthSeqTrack);
    if (period == 0) return;
    const auto patternTick = static_cast<std::uint16_t>(tick % period);
    (void)gSeq.engine.synthTickLane().upsertSingle(
        patternTick,
        static_cast<std::uint16_t>(std::max<std::uint64_t>(1, rateTicks)),
        static_cast<std::uint8_t>(std::clamp(midiNote, 0, 127)),
        gSeq.velocity,
        static_cast<std::uint16_t>(gSynthPerf.config.gatePercent()));
}

bool liveArpPrintOwnsTick(std::uint64_t tick) {
    // Once a printed ARP reaches its second pass, the stored tick-lane event
    // and the still-live arpeggiator would otherwise sound on the same clock
    // edge. Let the live performance own that destination while a held ARP is
    // actively recording/overdubbing; when the keys are released, normal
    // printed-sequence playback resumes immediately.
    if (!gSeq.running || !gSeq.recordingActive || gSeq.recordingTrack != kSynthSeqTrack) return false;
    if (gSynthPerf.config.mode() != fm1::SynthPlayMode::Arp || !anyHeldSynthRoots()) return false;
    const auto rateTicks = gSynthPerf.config.arpTicks();
    return rateTicks > 0 && (tick % rateTicks) == 0;
}

void processSynthArpTick(std::uint64_t tick) {
    if (gSynthPerf.config.mode() != fm1::SynthPlayMode::Arp) return;

    if (gSynthPerf.arpCurrentNote >= 0 && tick >= gSynthPerf.arpOffTick) {
        gSynth.noteOff(gSynthPerf.arpCurrentNote);
        gSynthPerf.arpCurrentNote = -1;
    }

    const std::uint64_t rateTicks = gSynthPerf.config.arpTicks();
    if (rateTicks == 0 || (tick % rateTicks) != 0) return;
    const auto pool = buildArpPool();
    if (pool.count == 0) return;

    if (gSynthPerf.arpCurrentNote >= 0) gSynth.noteOff(gSynthPerf.arpCurrentNote);
    const int note = chooseNextArpNote(pool);
    if (note < 0) return;
    gSynth.noteOff(note);
    gSynth.noteOn(note, 0.9f);
    printArpNoteToSequencer(note, tick, rateTicks);
    gSynthPerf.arpCurrentNote = note;
    const auto gateTicks = std::max<std::uint64_t>(1,
        rateTicks * static_cast<std::uint64_t>(gSynthPerf.config.gatePercent()) / 100ULL);
    gSynthPerf.arpOffTick = tick + gateTicks;
}

void synthPerformanceNoteOn(int midiNote, float velocity = 1.0f) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    midiNote = std::clamp(midiNote, 0, 127);
    const auto rootIndex = static_cast<std::size_t>(midiNote);
    if (gSynthPerf.heldRoots[rootIndex]) return;
    gSynthPerf.heldRoots[rootIndex] = true;
    gSynthPerf.heldSerial[rootIndex] = gSynthPerf.nextHeldSerial++;
    gSynthPerf.heldVelocity[rootIndex] = velocity;

    if (gSynthPerf.config.mode() == fm1::SynthPlayMode::Arp) {
        if (!gSeq.running && !gSynthPerf.localClockRunning) {
            gSynthPerf.localClockRunning = true;
            gSynthPerf.localTick = 0;
            gSynthPerf.localPhaseFrames = 0.0;
            gSynthPerf.arpIndex = 0;
            gSynthPerf.arpDirection = 1;
            processSynthArpTick(0);
        }
        return;
    }

    if (gSynthPerf.config.mode() == fm1::SynthPlayMode::Mono) {
        if (gSynthPerf.monoCurrentRoot >= 0) gSynth.noteOff(gSynthPerf.monoCurrentRoot);
        gSynth.noteOn(midiNote, velocity);
        gSynthPerf.monoCurrentRoot = midiNote;
        return;
    }

    const auto notes = gSynthPerf.config.notesForRoot(midiNote);
    auto& stored = gSynthPerf.generatedNotes[rootIndex];
    auto& count = gSynthPerf.generatedCount[rootIndex];
    count = notes.count;
    for (std::size_t i = 0; i < notes.count; ++i) {
        const auto note = notes.notes[i];
        stored[i] = note;
        auto& refs = gSynthPerf.generatedRefCount[note];
        if (refs++ == 0) gSynth.noteOn(note, velocity);
    }
}

void synthPerformanceNoteOff(int midiNote) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    midiNote = std::clamp(midiNote, 0, 127);
    const auto rootIndex = static_cast<std::size_t>(midiNote);
    gSynthPerf.heldRoots[rootIndex] = false;
    gSynthPerf.heldSerial[rootIndex] = 0;

    if (gSynthPerf.config.mode() == fm1::SynthPlayMode::Mono) {
        if (gSynthPerf.monoCurrentRoot == midiNote) {
            gSynth.noteOff(midiNote);
            gSynthPerf.monoCurrentRoot = -1;

            std::uint32_t newest = 0;
            int fallback = -1;
            for (std::size_t note = 0; note < gSynthPerf.heldRoots.size(); ++note) {
                if (gSynthPerf.heldRoots[note] && gSynthPerf.heldSerial[note] >= newest) {
                    newest = gSynthPerf.heldSerial[note];
                    fallback = static_cast<int>(note);
                }
            }
            if (fallback >= 0) {
                gSynth.noteOn(fallback, gSynthPerf.heldVelocity[static_cast<std::size_t>(fallback)]);
                gSynthPerf.monoCurrentRoot = fallback;
            }
        }
        return;
    }

    const auto count = gSynthPerf.generatedCount[rootIndex];
    const auto& notes = gSynthPerf.generatedNotes[rootIndex];
    for (std::size_t i = 0; i < count; ++i) {
        auto& refs = gSynthPerf.generatedRefCount[notes[i]];
        if (refs > 0 && --refs == 0) gSynth.noteOff(notes[i]);
    }
    gSynthPerf.generatedCount[rootIndex] = 0;

    if (gSynthPerf.config.mode() == fm1::SynthPlayMode::Arp && !anyHeldSynthRoots()) {
        if (gSynthPerf.arpCurrentNote >= 0) gSynth.noteOff(gSynthPerf.arpCurrentNote);
        gSynthPerf.arpCurrentNote = -1;
        gSynthPerf.localClockRunning = false;
        gSynthPerf.localTick = 0;
        gSynthPerf.localPhaseFrames = 0.0;
    }
}

void enterInstrumentMode(InstrumentMode mode) {
    gUi.fxQuickActive = false;
    if (gUi.mode == InstrumentMode::Synth && mode != InstrumentMode::Synth) resetSynthPerformanceVoices(true);
    gUi.mode = mode;
    gUi.homeSelection = mode;
    gUi.punchArmed = false;
    if (mode == InstrumentMode::Synth) {
        gUi.page = ScreenPage::Synth;
        gUi.synthSeqReturnPage = ScreenPage::Synth;
        gUi.status = std::string("SYNTH: ") + gSynth.patchName() + " - keybed is live.";
    } else if (mode == InstrumentMode::Sampler) {
        gUi.page = ScreenPage::Edit;
        gUi.samplerSeqReturnPage = ScreenPage::Edit;
        gUi.status = std::string("SAMPLER: SAMPLE ") + trackLetter(gUi.activeTrack) + ".";
    } else if (mode == InstrumentMode::Drum) {
        gUi.page = ScreenPage::Drum;
        gUi.drumSeqReturnPage = ScreenPage::Drum;
        gUi.drumPadMuteMode = false;
        gUi.status = gDrums.loaded ? "DRUM: BB-01 PROTOTYPE - 16 one-shots."
                                   : std::string("DRUM KIT ERROR: ") + gDrums.loadError;
    } else if (mode == InstrumentMode::Mixer) {
        gUi.page = ScreenPage::Mixer;
        gUi.mixerView = MixerView::Level;
        gUi.status = "MIXER LEVEL: K1=A K2=B K3=C K4=FM SELECT=DRUM.";
    }
}

const char* chopModeLabel(ChopMode mode) {
    switch (mode) {
        case ChopMode::Equal8: return "8";
        case ChopMode::Equal16: return "16";
        case ChopMode::Equal24: return "24";
        case ChopMode::Manual: return "MAN";
    }
    return "?";
}

const char* auditionModeLabel(AuditionMode mode) {
    switch (mode) {
        case AuditionMode::Pre: return "PRE";
        case AuditionMode::Gate: return "GATE";
        case AuditionMode::OneShot: return "1SHOT";
        case AuditionMode::Loop: return "LOOP";
        case AuditionMode::Tail: return "TAIL";
        case AuditionMode::None: break;
    }
    return "STOP";
}

int masterAuditionOrdinal(std::size_t physicalKeyIndex) {
    for (std::size_t i = 0; i < kMasterAuditionPhysicalKeys.size(); ++i)
        if (kMasterAuditionPhysicalKeys[i] == physicalKeyIndex) return static_cast<int>(i);
    return -1;
}

AuditionMode auditionModeForOrdinal(int ordinal) {
    switch (ordinal) {
        case 0: return AuditionMode::Pre;
        case 1: return AuditionMode::Gate;
        case 2: return AuditionMode::OneShot;
        case 3: return AuditionMode::Loop;
        case 4: return AuditionMode::Tail;
        default: return AuditionMode::None;
    }
}

std::string fileNameOnly(const std::string& path) {
    try { return std::filesystem::path(path).filename().string(); }
    catch (...) { return path; }
}

std::string extensionLower(const std::string& path) {
    std::string ext;
    try { ext = std::filesystem::path(path).extension().string(); }
    catch (...) { return {}; }
    std::transform(ext.begin(), ext.end(), ext.begin(), [](unsigned char c) {
        return static_cast<char>(std::tolower(c));
    });
    return ext;
}

bool isSupportedDesktopAudio(const std::string& path) {
    const auto ext = extensionLower(path);
    return ext == ".wav" || ext == ".mp3" || ext == ".flac" || ext == ".ogg";
}

fm1::SampleBuffer loadWithRaylib(const std::string& path) {
    Wave wave = LoadWave(path.c_str());
    if (wave.data == nullptr || wave.frameCount == 0 || wave.sampleRate == 0 || wave.channels == 0) {
        if (wave.data != nullptr) UnloadWave(wave);
        throw std::runtime_error("Raylib could not decode this audio file");
    }
    float* samples = LoadWaveSamples(wave);
    if (samples == nullptr) {
        UnloadWave(wave);
        throw std::runtime_error("Decoded audio could not be converted to float samples");
    }

    fm1::SampleBuffer result;
    result.name = path;
    result.sampleRate = wave.sampleRate;
    result.mono.resize(wave.frameCount);
    const std::size_t channels = std::max<unsigned int>(1U, wave.channels);
    for (std::size_t frame = 0; frame < wave.frameCount; ++frame) {
        double sum = 0.0;
        for (std::size_t channel = 0; channel < channels; ++channel)
            sum += samples[frame * channels + channel];
        result.mono[frame] = static_cast<float>(sum / static_cast<double>(channels));
    }
    UnloadWaveSamples(samples);
    UnloadWave(wave);
    return result;
}

std::filesystem::path prototypeDrumDirectory() {
    std::vector<std::filesystem::path> candidates;
#ifdef FM1_ASSET_DIR
    candidates.emplace_back(std::filesystem::path(FM1_ASSET_DIR) / "drums" / "prototype");
#endif
    try {
        const std::filesystem::path appDir = GetApplicationDirectory();
        if (!appDir.empty()) {
            candidates.emplace_back(appDir / ".." / "Resources" / "drums" / "prototype");
            candidates.emplace_back(appDir / "assets" / "drums" / "prototype");
        }
        candidates.emplace_back(std::filesystem::current_path() / "assets" / "drums" / "prototype");
    } catch (...) {
        // The compile-time source-tree path above remains a valid fallback.
    }

    for (const auto& candidate : candidates) {
        std::error_code ec;
        if (std::filesystem::exists(candidate / kDrumFiles.front(), ec)) return candidate;
    }
    return {};
}

std::string loadPrototypeDrumKit() {
    try {
        const auto directory = prototypeDrumDirectory();
        if (directory.empty()) throw std::runtime_error("prototype drum assets were not found");

        fm1::SampleBuffer bank;
        bank.name = "BB-01 PROTOTYPE";
        bank.sampleRate = kOutputSampleRate;
        std::array<std::pair<std::size_t, std::size_t>, kDrumPadCount> ranges{};

        for (std::size_t pad = 0; pad < kDrumPadCount; ++pad) {
            const auto path = (directory / kDrumFiles[pad]).string();
            auto hit = fm1::WavFile::load16BitPcm(path);
            if (hit.sampleRate != kOutputSampleRate)
                throw std::runtime_error(std::string(kDrumFiles[pad]) + " is not 44.1 kHz");
            const auto start = bank.mono.size();
            bank.mono.insert(bank.mono.end(), hit.mono.begin(), hit.mono.end());
            const auto end = bank.mono.size();
            ranges[pad] = {start, end};
        }

        std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
        gDrums.sampleBank = std::move(bank);
        gDrums.originalRanges = ranges;
        gDrums.sampler.setSample(&gDrums.sampleBank);
        gDrums.sampler.setMonophonic(false);
        gDrums.sampler.setGlobalGain(0.90f);
        gDrums.sampler.setGlobalSemitones(0.0f);
        for (std::size_t pad = 0; pad < kDrumPadCount; ++pad) {
            fm1::Slice slice;
            slice.startFrame = ranges[pad].first;
            slice.endFrame = ranges[pad].second;
            slice.gain = 1.0f;
            slice.semitones = 0.0f;
            slice.mode = fm1::PlaybackMode::OneShot;
            if (pad == 5 || pad == 6 || pad == 7) slice.chokeGroup = 1; // CHH/CHH/OHH
            gDrums.sampler.setSlice(pad, slice);
        }
        for (std::size_t pad = kDrumPadCount; pad < kMaxSlices; ++pad)
            gDrums.sampler.setSlice(pad, fm1::Slice{});
        gDrums.selectedPad = 0;
        gDrums.loaded = true;
        gDrums.loadError.clear();
        return "DRUM: BB-01 PROTOTYPE loaded (16 one-shots).";
    } catch (const std::exception& e) {
        gDrums.loaded = false;
        gDrums.loadError = e.what();
        return std::string("DRUM KIT ERROR: ") + e.what();
    }
}

void invalidateUnusedSlices(TrackState& t, std::size_t count) {
    for (std::size_t i = count; i < kMaxSlices; ++i) t.sampler.setSlice(i, fm1::Slice{});
}

void makeEqualSlices(TrackState& t, std::size_t count) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    if (t.sample.empty()) return;
    count = std::clamp<std::size_t>(count, 1, kMaxSlices);
    const std::size_t start = std::min(t.masterStart, t.sample.frames());
    const std::size_t end = std::clamp(t.masterEnd, start + 1, t.sample.frames());
    const std::size_t length = end - start;

    for (std::size_t i = 0; i < count; ++i) {
        auto old = t.sampler.slice(i);
        const std::size_t s = start + (length * i) / count;
        const std::size_t e = (i + 1 == count) ? end : start + (length * (i + 1)) / count;
        old.startFrame = s;
        old.endFrame = std::max(s + 1, e);
        if (old.gain <= 0.0f) old.gain = 1.0f;
        t.sampler.setSlice(i, old);
    }
    t.activeSlices = count;
    invalidateUnusedSlices(t, count);
    t.selectedSlice = std::min(t.selectedSlice, count - 1);
}

void syncManualSlices(TrackState& t) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    if (t.sample.empty()) return;
    const std::size_t start = t.masterStart;
    const std::size_t end = t.masterEnd;
    if (t.manualMarkers.size() < 2) t.manualMarkers = {start, end};

    for (auto& marker : t.manualMarkers) marker = std::clamp(marker, start, end);
    std::sort(t.manualMarkers.begin(), t.manualMarkers.end());
    t.manualMarkers.erase(std::unique(t.manualMarkers.begin(), t.manualMarkers.end()), t.manualMarkers.end());
    if (t.manualMarkers.empty() || t.manualMarkers.front() != start) t.manualMarkers.insert(t.manualMarkers.begin(), start);
    if (t.manualMarkers.back() != end) t.manualMarkers.push_back(end);
    while (t.manualMarkers.size() > kMaxSlices + 1) t.manualMarkers.erase(t.manualMarkers.end() - 2);

    t.activeSlices = std::min<std::size_t>(kMaxSlices, t.manualMarkers.size() - 1);
    for (std::size_t i = 0; i < t.activeSlices; ++i) {
        auto old = t.sampler.slice(i);
        old.startFrame = t.manualMarkers[i];
        old.endFrame = t.manualMarkers[i + 1];
        if (old.gain <= 0.0f) old.gain = 1.0f;
        t.sampler.setSlice(i, old);
    }
    invalidateUnusedSlices(t, t.activeSlices);
    t.selectedSlice = std::min(t.selectedSlice, t.activeSlices - 1);
}

void rebuildChops(TrackState& t) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    if (t.sample.empty()) return;
    switch (t.chopMode) {
        case ChopMode::Equal8: makeEqualSlices(t, 8); break;
        case ChopMode::Equal16: makeEqualSlices(t, 16); break;
        case ChopMode::Equal24: makeEqualSlices(t, 24); break;
        case ChopMode::Manual: syncManualSlices(t); break;
    }
}

void setChopMode(TrackState& t, ChopMode mode) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    t.chopMode = mode;
    gUi.punchArmed = false;
    if (t.sample.empty()) return;
    if (mode == ChopMode::Manual) {
        t.manualMarkers = {t.masterStart, t.masterEnd};
        t.manualPunchStarted = false;
        t.manualNextKey = 0;
        t.manualCueKey = kMaxSlices;
    }
    rebuildChops(t);
    gUi.status = std::string("SAMPLE ") + trackLetter(gUi.activeTrack) + "  " + chopModeLabel(mode) + " chop mode.";
}

void cycleChopMode(int delta) {
    auto& t = activeTrack();
    int mode = static_cast<int>(t.chopMode);
    mode = (mode + delta) % 4;
    if (mode < 0) mode += 4;
    setChopMode(t, static_cast<ChopMode>(mode));
}

std::array<fm1::Slice, kMaxSlices> snapshotSlices(const TrackState& t) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    std::array<fm1::Slice, kMaxSlices> result{};
    for (std::size_t i = 0; i < result.size(); ++i) result[i] = t.sampler.slice(i);
    return result;
}

void resetView(TrackState& t) {
    t.viewStart = 0;
    t.viewEnd = t.sample.frames();
}

std::size_t selectedFocusFrame(const TrackState& t) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    if (t.sample.empty()) return 0;
    if (gUi.editStage == EditStage::Trim) return (t.masterStart + t.masterEnd) / 2;
    if (t.selectedSlice < t.activeSlices) {
        const auto s = t.sampler.slice(t.selectedSlice);
        if (s.valid()) return (s.startFrame + s.endFrame) / 2;
    }
    return (t.masterStart + t.masterEnd) / 2;
}

void centerViewOn(TrackState& t, std::size_t frame) {
    if (t.sample.empty()) return;
    const std::size_t total = t.sample.frames();
    if (t.viewEnd <= t.viewStart || t.viewEnd > total) resetView(t);
    const std::size_t span = t.viewEnd - t.viewStart;
    if (span >= total) { resetView(t); return; }
    frame = std::min(frame, total);
    long long start = static_cast<long long>(frame) - static_cast<long long>(span / 2);
    start = std::clamp<long long>(start, 0, static_cast<long long>(total - span));
    t.viewStart = static_cast<std::size_t>(start);
    t.viewEnd = t.viewStart + span;
}

void zoomView(TrackState& t, double factor, std::size_t anchorFrame) {
    if (t.sample.empty()) return;
    const std::size_t total = t.sample.frames();
    if (t.viewEnd <= t.viewStart || t.viewEnd > total) resetView(t);
    const std::size_t currentSpan = t.viewEnd - t.viewStart;
    const std::size_t minSpan = std::min<std::size_t>(total, std::max<std::size_t>(128, total / 2000));
    const std::size_t newSpan = static_cast<std::size_t>(std::clamp<double>(
        currentSpan * factor, static_cast<double>(minSpan), static_cast<double>(total)));
    if (newSpan >= total) { resetView(t); return; }
    anchorFrame = std::min(anchorFrame, total);
    long long start = static_cast<long long>(anchorFrame) - static_cast<long long>(newSpan / 2);
    start = std::clamp<long long>(start, 0, static_cast<long long>(total - newSpan));
    t.viewStart = static_cast<std::size_t>(start);
    t.viewEnd = t.viewStart + newSpan;
}

void panView(TrackState& t, long long deltaFrames) {
    if (t.sample.empty() || t.viewEnd <= t.viewStart) return;
    const std::size_t total = t.sample.frames();
    const std::size_t span = t.viewEnd - t.viewStart;
    long long start = static_cast<long long>(t.viewStart) + deltaFrames;
    start = std::clamp<long long>(start, 0, static_cast<long long>(total - std::min(span, total)));
    t.viewStart = static_cast<std::size_t>(start);
    t.viewEnd = std::min(total, t.viewStart + span);
}

std::size_t visibleBoundaryStep(const TrackState& t) {
    if (t.sample.empty()) return 1;
    const std::size_t span = t.viewEnd > t.viewStart ? t.viewEnd - t.viewStart : t.sample.frames();
    return std::max<std::size_t>(1, span / 240);
}

void selectTrack(std::size_t index) {
    if (index >= kTrackCount) return;
    gUi.activeTrack = index;
    gUi.punchArmed = false;
    auto& t = activeTrack();
    if (!t.sample.empty()) centerViewOn(t, selectedFocusFrame(t));
    if (gUi.page == ScreenPage::Seq) {
        const auto& sequence = gSeq.engine.track(index);
        gUi.status = sequence.swingApplies()
            ? TextFormat("SEQ %s selected: %s SW%.0f.", trackLetter(index), sequence.gridLabel(), sequence.swing())
            : TextFormat("SEQ %s selected: %s SW--.", trackLetter(index), sequence.gridLabel());
    } else {
        gUi.status = std::string("SAMPLE ") + trackLetter(index) + " selected" + (t.sample.empty() ? " (empty)." : ".");
    }
}

const char* recordModeLabel(RecordTimingMode mode) {
    switch (mode) {
        case RecordTimingMode::Quantized: return "QNTZ";
        case RecordTimingMode::Free: return "FREE";
        case RecordTimingMode::CurrentStep: return "CURR";
    }
    return "QNTZ";
}

std::uint64_t sequencerPatternTicks(std::size_t trackIndex) {
    return trackIndex == kDrumSeqTrack ? gSeq.drums.patternTicks() : gSeq.engine.patternTicks(trackIndex);
}

std::size_t sequencerTrackStep(std::size_t trackIndex, std::uint64_t globalTick) {
    if (trackIndex == kDrumSeqTrack) {
        const auto period = gSeq.drums.patternTicks();
        if (period == 0) return 0;
        const auto pad = std::min<std::size_t>(gDrums.selectedPad, kDrumPadCount - 1);
        return gSeq.drums.lane(pad).currentStep(globalTick % period, period);
    }
    const auto& track = gSeq.engine.track(trackIndex);
    if (track.length() == 0) return 0;
    const auto period = gSeq.engine.patternTicks(trackIndex);
    if (period == 0) return 0;
    const auto patternTick = globalTick % period;

    // Follow the actual swung grid rather than the straight mathematical step
    // boundary so the playhead/CURR mode agree with what the listener hears.
    std::size_t current = 0;
    for (std::size_t step = 0; step < track.length(); ++step) {
        if (gSeq.engine.gridStepTick(trackIndex, step) <= patternTick) current = step;
        else break;
    }
    return current;
}

double transportTickPosition() {
    const double tickFrames = gSeq.engine.framesPerTick(kOutputSampleRate);
    const double fraction = tickFrames > 0.0 ? std::clamp(gSeq.phaseFrames / tickFrames, 0.0, 0.999999) : 0.0;
    return static_cast<double>(gSeq.globalTick) + fraction;
}

double currentPatternTick(std::size_t trackIndex) {
    const double period = static_cast<double>(sequencerPatternTicks(trackIndex));
    if (period <= 0.0) return 0.0;
    double tick = std::fmod(transportTickPosition(), period);
    if (tick < 0.0) tick += period;
    return tick;
}

void beginSynthPhraseCapture(int rootMidi, std::size_t step, bool shareActivePolyStep) {
    rootMidi = std::clamp(rootMidi, 0, 127);
    step = std::min<std::size_t>(step, fm1::SequenceTrack::kMaxSteps - 1);

    std::uint32_t serial = 0;
    if (shareActivePolyStep) {
        const auto currentSerial = gSynthPhraseSerialByStep[step];
        for (const auto& other : gSynthPhraseCaptures) {
            if (other.active && other.step == step && other.serial == currentSerial) {
                serial = currentSerial;
                break;
            }
        }
    }
    if (serial == 0) {
        serial = gNextSynthPhraseSerial++;
        if (gNextSynthPhraseSerial == 0) gNextSynthPhraseSerial = 1;
        gSynthPhraseSerialByStep[step] = serial;
        gSynthPhraseMaxGateByStep[step] = fm1::StepEvent::kMinGatePercent;
    }

    auto& pending = gSynthPhraseCaptures[static_cast<std::size_t>(rootMidi)];
    pending.active = true;
    pending.step = step;
    pending.serial = serial;
    pending.startTransportTick = transportTickPosition();
    pending.unitTicks = std::max<std::uint32_t>(1, gSeq.engine.track(kSynthSeqTrack).ticksPerStep());
}

void finishSynthPhraseCaptureAt(int rootMidi, double endTransportTick) {
    rootMidi = std::clamp(rootMidi, 0, 127);
    auto& pending = gSynthPhraseCaptures[static_cast<std::size_t>(rootMidi)];
    if (!pending.active) return;
    pending.active = false;

    if (pending.step >= fm1::SequenceTrack::kMaxSteps ||
        gSynthPhraseSerialByStep[pending.step] != pending.serial) return;

    auto& track = gSeq.engine.track(kSynthSeqTrack);
    if (!track.event(pending.step).active) return;
    const double heldTicks = std::max(1.0, endTransportTick - pending.startTransportTick);
    const auto gate = fm1::RecordWorkflow::heldGatePercent(heldTicks, pending.unitTicks);
    auto& sharedGate = gSynthPhraseMaxGateByStep[pending.step];
    sharedGate = std::max(sharedGate, gate);
    track.setEventGatePercent(pending.step, sharedGate);
    if (gUi.mode == InstrumentMode::Synth && gUi.page == ScreenPage::Seq) {
        gUi.status = TextFormat("FM PHRASE %s: %.2f steps (%i%%).",
                                synthNoteLabel(rootMidi).c_str(),
                                static_cast<double>(sharedGate) / 100.0,
                                static_cast<int>(sharedGate));
    }
}

void finishSynthPhraseCapture(int rootMidi) {
    finishSynthPhraseCaptureAt(rootMidi, transportTickPosition());
}

void finishAllSynthPhraseCaptures() {
    const double endTick = transportTickPosition();
    for (std::size_t note = 0; note < gSynthPhraseCaptures.size(); ++note)
        if (gSynthPhraseCaptures[note].active) finishSynthPhraseCaptureAt(static_cast<int>(note), endTick);
}

void cancelAllSynthPhraseCaptures() {
    for (auto& pending : gSynthPhraseCaptures) pending.active = false;
}

void triggerClick(int accentLevel, bool force = false) {
    if (!force && !gSeq.clickEnabled) return;
    gSeq.clickFramesTotal = std::max(1U, static_cast<unsigned int>(kOutputSampleRate * 0.028));
    gSeq.clickFramesRemaining = gSeq.clickFramesTotal;
    gSeq.clickPhase = 0.0;
    if (accentLevel >= 2) {
        gSeq.clickFrequency = 1950.0;
        gSeq.clickAmplitude = 0.23f;
    } else if (accentLevel == 1) {
        gSeq.clickFrequency = 1500.0;
        gSeq.clickAmplitude = 0.17f;
    } else {
        gSeq.clickFrequency = 1080.0;
        gSeq.clickAmplitude = 0.11f;
    }
}

void processClickTick(std::uint64_t tick, bool force = false) {
    const auto divisionTicks = static_cast<std::uint64_t>(gSeq.workflow.clickTicks());
    if (divisionTicks == 0 || (tick % divisionTicks) != 0) return;
    const bool downbeat = (tick % (fm1::Sequencer::kPpqn * 4ULL)) == 0U;
    const bool quarter = (tick % fm1::Sequencer::kPpqn) == 0U;
    triggerClick(downbeat ? 2 : (quarter ? 1 : 0), force);
}

void scheduleSynthNoteOff(int midiNote, std::uint64_t offTick) {
    // Retriggering the same pitch replaces its older pending release. This is
    // important now that note length can exceed 100%: a stale note-off from
    // the previous event must not cut a newly retriggered note short.
    for (auto& pending : gSynthSeqNoteOffs) {
        if (pending.active && pending.midiNote == midiNote) {
            pending.offTick = offTick;
            return;
        }
    }
    for (auto& pending : gSynthSeqNoteOffs) {
        if (!pending.active) {
            pending.active = true;
            pending.midiNote = midiNote;
            pending.offTick = offTick;
            return;
        }
    }
    auto& stolen = gSynthSeqNoteOffs.front();
    gSynth.noteOff(stolen.midiNote);
    stolen = PendingSynthNoteOff{true, midiNote, offTick};
}

void playDrumVoice(std::size_t pad, float velocity) {
    gMixerFx.triggerDuckFromPad(pad);
    gDrums.sampler.noteOn(pad, velocity);
}

void triggerSequencerTick(std::uint64_t globalTick) {
    processClickTick(globalTick, false);

    for (auto& pending : gSynthSeqNoteOffs) {
        if (pending.active && pending.offTick <= globalTick) {
            gSynth.noteOff(pending.midiNote);
            pending.active = false;
        }
    }

    for (std::size_t trackIndex = 0; trackIndex < kTrackCount; ++trackIndex) {
        auto& sequence = gSeq.engine.track(trackIndex);
        if (sequence.muted()) continue;
        const auto period = gSeq.engine.patternTicks(trackIndex);
        if (period == 0) continue;
        const auto patternTick = globalTick % period;
        auto& samplerTrack = gTracks[trackIndex];
        if (samplerTrack.sample.empty()) continue;

        for (std::size_t step = 0; step < sequence.length(); ++step) {
            const auto& event = sequence.event(step);
            if (!event.active || event.sliceIndex >= samplerTrack.activeSlices) continue;
            if (gSeq.engine.eventTick(trackIndex, step, event) != patternTick) continue;
            samplerTrack.sampler.noteOn(event.sliceIndex, static_cast<float>(event.velocity) / 127.0f);
        }
    }

    auto& drumContainer = gSeq.engine.track(kDrumSeqTrack);
    if (!drumContainer.muted() && gDrums.loaded) {
        const auto period = gSeq.drums.patternTicks();
        if (period > 0) {
            const auto patternTick = static_cast<std::uint16_t>(globalTick % period);
            // DR is one instrument but sixteen independent trigger lanes. Every
            // pad can therefore fire on the same master-clock tick.
            for (std::size_t pad = 0; pad < kDrumPadCount; ++pad) {
                const auto& lane = gSeq.drums.lane(pad);
                if (lane.muted()) continue;
                for (std::size_t i = 0; i < lane.size(); ++i) {
                    const auto& event = lane.event(i);
                    if (!event.active || event.tick != patternTick) continue;
                    playDrumVoice(pad, static_cast<float>(event.velocity) / 127.0f);
                }
            }
        }
    }

    if (gSeq.recordingActive && gSeq.recordingTrack < fm1::Sequencer::kTrackCount &&
        fm1::RecordWorkflow::shouldAutoOverdub(
            gSeq.workflow.recordMode(), globalTick, sequencerPatternTicks(gSeq.recordingTrack))) {
        gSeq.workflow.setRecordMode(fm1::SequenceRecordMode::Overdub);
        gUi.status = TextFormat("%s first pass complete - OVR active.",
                                sequencerTrackLabel(gSeq.recordingTrack));
    }

    auto& synthSequence = gSeq.engine.track(kSynthSeqTrack);
    if (!synthSequence.muted()) {
        const auto period = gSeq.engine.patternTicks(kSynthSeqTrack);
        if (period > 0) {
            const auto patternTick = globalTick % period;
            for (std::size_t step = 0; step < synthSequence.length(); ++step) {
                const auto& event = synthSequence.event(step);
                if (!event.active) continue;
                if (gSeq.engine.eventTick(kSynthSeqTrack, step, event) != patternTick) continue;

                const auto gate = std::max<std::uint64_t>(1, synthSequence.ticksPerStep() *
                    static_cast<std::uint64_t>(std::clamp<int>(event.gatePercent, 10, 200)) / 100ULL);
                if (event.noteCount > 0) {
                    for (std::size_t i = 0; i < event.noteCount; ++i) {
                        const int midi = event.notes[i];
                        gSynth.noteOff(midi);
                        gSynth.noteOn(midi, static_cast<float>(event.velocity) / 127.0f);
                        scheduleSynthNoteOff(midi, globalTick + gate);
                    }
                } else if (event.sliceIndex < kMaxSlices) {
                    // v0.5.0 compatibility: older in-memory FM events stored a
                    // key index. New v0.5.1 events store absolute MIDI pitches.
                    const int midi = synthMidiForKey(event.sliceIndex);
                    gSynth.noteOff(midi);
                    gSynth.noteOn(midi, static_cast<float>(event.velocity) / 127.0f);
                    scheduleSynthNoteOff(midi, globalTick + gate);
                }
            }
        }
    }

    // Printed arpeggios use their own tick-resolution event lane. This means
    // 1/32 or triplet arp timing is preserved even when the visible FM grid is
    // something else.
    if (!synthSequence.muted()) {
        const auto period = gSeq.engine.patternTicks(kSynthSeqTrack);
        if (period > 0) {
            const auto patternTick = globalTick % period;
            const auto& tickLane = gSeq.engine.synthTickLane();
            for (std::size_t i = 0; i < tickLane.size(); ++i) {
                const auto& event = tickLane.event(i);
                if (!event.active || event.tick >= period || event.tick != patternTick) continue;
                // While live ARP print is actively driving this same clock edge,
                // do not double-monitor the already stored event underneath it.
                // This removes the loop-boundary/second-pass doubling without
                // changing intentional >100% NOTE EDIT overlaps on playback.
                if (liveArpPrintOwnsTick(globalTick)) continue;
                const auto gate = std::max<std::uint64_t>(1,
                    static_cast<std::uint64_t>(event.unitTicks) *
                    static_cast<std::uint64_t>(std::clamp<int>(event.gatePercent, 10, 200)) / 100ULL);
                for (std::size_t n = 0; n < event.noteCount; ++n) {
                    const int midi = event.notes[n];
                    gSynth.noteOff(midi);
                    gSynth.noteOn(midi, static_cast<float>(event.velocity) / 127.0f);
                    scheduleSynthNoteOff(midi, globalTick + gate);
                }
            }
        }
    }

    // The live synth arpeggiator shares the same 96-PPQN clock. It runs after
    // sequence playback so a newly printed event is not immediately replayed
    // a second time on the same tick.
    processSynthArpTick(globalTick);

}

void silenceForTransportStart(bool clearHeld = true) {
    for (auto& t : gTracks) {
        t.sampler.stopAllVoices();
        t.previewPlaying.store(false);
        t.auditionMode = AuditionMode::None;
        t.auditionGateHeld = false;
    }
    gDrums.sampler.stopAllVoices();
    resetSynthPerformanceVoices(clearHeld);
    gSynth.panic();
    for (auto& pending : gSynthSeqNoteOffs) pending.active = false;
    cancelAllSynthPhraseCaptures();
    gUi.auditionKeyCode = 0;
    gUi.auditionFromMouse = false;
    gSeq.clickFramesRemaining = 0;
}

void startGlobalTransportNow(bool recording = false, std::size_t recordTrack = kNoSeqTrack,
                             bool clearRecordTrack = false, bool clearHeld = true) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    silenceForTransportStart(clearHeld);
    if (clearRecordTrack && recordTrack < fm1::Sequencer::kTrackCount) {
        if (recordTrack == kDrumSeqTrack) {
            gSeq.drums.clearAll();
            gSeq.drumEditStep.fill(0);
        } else {
            gSeq.engine.track(recordTrack).clearAll();
            if (recordTrack == kSynthSeqTrack) gSeq.engine.synthTickLane().clearAll();
            gSeq.editStep[recordTrack] = 0;
            if (recordTrack == kSynthSeqTrack) gUi.synthSeqEventCursor = 0;
        }
    }
    gSeq.countInActive = false;
    gSeq.countInTick = 0;
    gSeq.countInPhaseFrames = 0.0;
    gSeq.running = true;
    gSeq.recordingActive = recording && recordTrack < fm1::Sequencer::kTrackCount;
    gSeq.recordingTrack = gSeq.recordingActive ? recordTrack : kNoSeqTrack;
    gSeq.armedRecordTrack = gSeq.recordingActive ? recordTrack : gSeq.armedRecordTrack;
    gSeq.globalTick = 0;
    gSeq.phaseFrames = 0.0;
    triggerSequencerTick(0);
}

void beginArmedTake() {
    const auto mode = gSeq.workflow.recordMode();
    const std::size_t track = gSeq.armedRecordTrack < fm1::Sequencer::kTrackCount
        ? gSeq.armedRecordTrack : activeSequencerTrackIndex();
    const bool clear = mode == fm1::SequenceRecordMode::Record;
    captureSequencerUndo(track, mode == fm1::SequenceRecordMode::Record ? "REC take" : "OVR take");
    startGlobalTransportNow(true, track, clear);
    gUi.status = TextFormat("%s %s started - %s timing.", sequencerTrackLabel(track),
                            gSeq.workflow.recordModeLabel(), recordModeLabel(gSeq.recordMode));
}

void startRecordCountIn(std::size_t track) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    silenceForTransportStart();
    gSeq.running = false;
    gSeq.recordingActive = false;
    gSeq.recordingTrack = kNoSeqTrack;
    gSeq.armedRecordTrack = track;
    gSeq.countInActive = true;
    gSeq.countInTick = 0;
    gSeq.countInPhaseFrames = 0.0;
    processClickTick(0, true);
    gUi.status = TextFormat("COUNT-IN %s - %s click, then %s %s.", gSeq.workflow.countInLabel(),
                            gSeq.workflow.clickDivisionLabel(), sequencerTrackLabel(track),
                            gSeq.workflow.recordModeLabel());
}

void startWaitTake(std::size_t track) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    gSeq.armedRecordTrack = track;
    captureSequencerUndo(track, "WAIT take");
    gSeq.workflow.setRecordMode(fm1::SequenceRecordMode::Record);
    // Do not clear held synth roots here: the key/chord which woke WAIT must
    // survive long enough to become the first event at transport tick zero.
    startGlobalTransportNow(true, track, true, false);
    gUi.status = TextFormat("%s WAIT -> REC: first hit is step 01.", sequencerTrackLabel(track));
}

void stopGlobalTransport(bool resetPosition = true) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    // If a recorded synth phrase is still being held when STOP is pressed,
    // close it at the punch-out position before transport time is reset.
    finishAllSynthPhraseCaptures();
    gSeq.running = false;
    gSeq.recordingActive = false;
    gSeq.recordingTrack = kNoSeqTrack;
    gSeq.armedRecordTrack = kNoSeqTrack;
    gSeq.countInActive = false;
    gSeq.countInTick = 0;
    gSeq.countInPhaseFrames = 0.0;
    gSeq.workflow.setRecordMode(fm1::SequenceRecordMode::Off);
    gSeq.clickFramesRemaining = 0;

    // PLAY/STOP is the hardware-wide transport/panic control. STOP silences
    // sequencer voices and any edit/audition playback, regardless of page.
    silenceForTransportStart();

    if (resetPosition) {
        gSeq.globalTick = 0;
        gSeq.phaseFrames = 0.0;
    }
}

bool anyPreviewPlaying() {
    for (const auto& t : gTracks)
        if (t.previewPlaying.load()) return true;
    return false;
}

void toggleGlobalTransport() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);

    if (gSeq.running || gSeq.countInActive || anyPreviewPlaying() || gSynth.hasActiveVoices()) {
        stopGlobalTransport(true);
        gUi.status = "GLOBAL STOP.";
        return;
    }

    const auto mode = gSeq.workflow.recordMode();
    const std::size_t track = gSeq.armedRecordTrack < fm1::Sequencer::kTrackCount
        ? gSeq.armedRecordTrack : activeSequencerTrackIndex();
    if (mode == fm1::SequenceRecordMode::Wait) {
        gUi.status = TextFormat("%s WAIT armed - hit a key/chop to start on step 01.",
                                sequencerTrackLabel(track));
        return;
    }
    if (mode == fm1::SequenceRecordMode::Record || mode == fm1::SequenceRecordMode::Overdub) {
        gSeq.armedRecordTrack = track;
        if (gSeq.workflow.countInTicks() > 0) startRecordCountIn(track);
        else beginArmedTake();
        return;
    }

    startGlobalTransportNow(false, kNoSeqTrack, false);
    gUi.status = TextFormat("GLOBAL PLAY %.0f BPM.", gSeq.engine.bpm());
}

const char* seqToolLabel(SeqTool tool) {
    switch (tool) {
        case SeqTool::Half: return "HALF";
        case SeqTool::Double: return "DOUBLE";
        case SeqTool::Count: break;
    }
    return "HALF";
}

void captureSequencerUndo(std::size_t seqIndex, const char* label) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    if (seqIndex >= fm1::Sequencer::kTrackCount) return;
    gSeqUndo.valid = true;
    gSeqUndo.drumPattern = seqIndex == kDrumSeqTrack;
    gSeqUndo.trackIndex = seqIndex;
    gSeqUndo.label = label;
    gSeqUndo.synthEventCursor = gUi.synthSeqEventCursor;
    if (gSeqUndo.drumPattern) {
        gSeqUndo.drums = gSeq.drums;
        gSeqUndo.drumEditStep = gSeq.drumEditStep;
    } else {
        gSeqUndo.track = gSeq.engine.track(seqIndex);
        gSeqUndo.editStep = gSeq.editStep[seqIndex];
        if (seqIndex == kSynthSeqTrack) gSeqUndo.synthTickLane = gSeq.engine.synthTickLane();
    }
}

void undoLastSequencerEdit() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    if (gSeq.recordingActive || gSeq.countInActive) {
        gUi.status = "UNDO: stop/cancel recording first.";
        return;
    }
    if (!gSeqUndo.valid) {
        gUi.status = "UNDO: nothing to restore yet.";
        return;
    }
    const auto track = gSeqUndo.trackIndex;
    const char* label = gSeqUndo.label;
    if (gSeqUndo.drumPattern) {
        // Drum pad mutes are live performance state, not sequence edit history.
        // Undo restores pattern data while preserving the current 16-lane mute mix.
        const auto liveMuteMask = gSeq.drums.muteMask();
        gSeq.drums = gSeqUndo.drums;
        gSeq.drums.setMuteMask(liveMuteMask);
        gSeq.drumEditStep = gSeqUndo.drumEditStep;
    } else if (track < fm1::Sequencer::kTrackCount) {
        gSeq.engine.track(track) = gSeqUndo.track;
        gSeq.editStep[track] = std::min(gSeqUndo.editStep, gSeq.engine.track(track).length() - 1);
        if (track == kSynthSeqTrack) {
            gSeq.engine.synthTickLane() = gSeqUndo.synthTickLane;
            gUi.synthSeqEventCursor = gSeqUndo.synthEventCursor;
        }
    }
    gSeqUndo.valid = false;
    gUi.status = TextFormat("UNDO %s: %s restored.", label, sequencerTrackLabel(track));
}

void setSequencerLength(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto seqIndex = activeSequencerTrackIndex();
    if (seqIndex == kDrumSeqTrack) {
        const int bars = std::clamp(static_cast<int>(gSeq.drums.bars()) + delta,
                                    static_cast<int>(fm1::DrumPattern::kMinBars),
                                    static_cast<int>(fm1::DrumPattern::kMaxBars));
        gSeq.drums.setBars(static_cast<std::size_t>(bars));
        for (std::size_t pad = 0; pad < kDrumPadCount; ++pad) {
            const auto steps = gSeq.drums.lane(pad).stepsForPattern(gSeq.drums.patternTicks());
            gSeq.drumEditStep[pad] = std::min(gSeq.drumEditStep[pad], steps - 1);
        }
        gUi.status = TextFormat("SEQ DR length %i BAR%s.", bars, bars == 1 ? "" : "S");
        return;
    }
    auto& sequence = gSeq.engine.track(seqIndex);
    const int current = static_cast<int>(sequence.length());
    sequence.setLength(static_cast<std::size_t>(std::clamp(current + delta, 1, static_cast<int>(fm1::SequenceTrack::kMaxSteps))));
    gSeq.editStep[seqIndex] = std::min(gSeq.editStep[seqIndex], sequence.length() - 1);
    const double beats = static_cast<double>(sequence.length() * sequence.ticksPerStep()) / fm1::Sequencer::kPpqn;
    gUi.status = TextFormat("SEQ %s length %02i steps (%.2f beats).", sequencerTrackLabel(seqIndex),
                            static_cast<int>(sequence.length()), beats);
}

void nudgeSequencerEditStep(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto seqIndex = activeSequencerTrackIndex();
    if (seqIndex == kDrumSeqTrack) {
        const auto pad = std::min<std::size_t>(gDrums.selectedPad, kDrumPadCount - 1);
        const auto length = gSeq.drums.lane(pad).stepsForPattern(gSeq.drums.patternTicks());
        int next = static_cast<int>(gSeq.drumEditStep[pad]) + delta;
        while (next < 0) next += static_cast<int>(length);
        next %= static_cast<int>(length);
        gSeq.drumEditStep[pad] = static_cast<std::size_t>(next);
        gUi.status = TextFormat("DR P%02i %s step %02i/%02i.", static_cast<int>(pad + 1),
                                kDrumPadLabels[pad], next + 1, static_cast<int>(length));
        return;
    }
    const auto length = gSeq.engine.track(seqIndex).length();
    if (length == 0) return;
    int next = static_cast<int>(gSeq.editStep[seqIndex]) + delta;
    while (next < 0) next += static_cast<int>(length);
    next %= static_cast<int>(length);
    gSeq.editStep[seqIndex] = static_cast<std::size_t>(next);
    gUi.status = TextFormat("SEQ %s step %02i/%02i.", sequencerTrackLabel(seqIndex), next + 1, static_cast<int>(length));
}

void nudgeSequencerBpm(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const double oldFrames = gSeq.engine.framesPerTick(kOutputSampleRate);
    const double progress = oldFrames > 0.0 ? std::clamp(gSeq.phaseFrames / oldFrames, 0.0, 1.0) : 0.0;
    gSeq.engine.setBpm(gSeq.engine.bpm() + static_cast<float>(delta));
    const double newFrames = gSeq.engine.framesPerTick(kOutputSampleRate);
    gSeq.phaseFrames = progress * newFrames;
    gUi.status = TextFormat("Tempo %.0f BPM.", gSeq.engine.bpm());
}

void nudgeSequencerVelocity(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    int velocity = static_cast<int>(gSeq.velocity) + delta * 4;
    velocity = std::clamp(velocity, 1, 127);
    gSeq.velocity = static_cast<std::uint8_t>(velocity);
    gUi.status = TextFormat("Step velocity %i.", velocity);
}

struct SynthEditableEventRef {
    bool tickEvent = false;
    std::size_t index = 0; // tick-lane index or step index
    std::uint64_t tick = 0;
};

std::vector<SynthEditableEventRef> synthEditableEvents() {
    std::vector<SynthEditableEventRef> refs;
    const auto& sequence = gSeq.engine.track(kSynthSeqTrack);
    const auto period = gSeq.engine.patternTicks(kSynthSeqTrack);
    refs.reserve(sequence.length() + gSeq.engine.synthTickLane().size());
    for (std::size_t step = 0; step < sequence.length(); ++step) {
        const auto& event = sequence.event(step);
        if (!event.active) continue;
        refs.push_back(SynthEditableEventRef{false, step, gSeq.engine.eventTick(kSynthSeqTrack, step, event)});
    }
    const auto& tickLane = gSeq.engine.synthTickLane();
    for (std::size_t i = 0; i < tickLane.size(); ++i) {
        const auto& event = tickLane.event(i);
        if (!event.active || event.tick >= period) continue;
        refs.push_back(SynthEditableEventRef{true, i, event.tick});
    }
    std::sort(refs.begin(), refs.end(), [](const auto& a, const auto& b) {
        if (a.tick != b.tick) return a.tick < b.tick;
        return static_cast<int>(a.tickEvent) < static_cast<int>(b.tickEvent);
    });
    return refs;
}

void syncSynthEventCursorToVisibleStep() {
    auto refs = synthEditableEvents();
    if (refs.empty()) {
        gUi.synthSeqEventCursor = 0;
        return;
    }
    const auto target = static_cast<std::uint64_t>(gSeq.editStep[kSynthSeqTrack]) *
                        gSeq.engine.track(kSynthSeqTrack).ticksPerStep();
    std::size_t best = 0;
    std::uint64_t bestDistance = std::numeric_limits<std::uint64_t>::max();
    for (std::size_t i = 0; i < refs.size(); ++i) {
        const auto distance = refs[i].tick > target ? refs[i].tick - target : target - refs[i].tick;
        if (distance < bestDistance) { bestDistance = distance; best = i; }
    }
    gUi.synthSeqEventCursor = best;
}

void nudgeSynthSeqEventCursor(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto refs = synthEditableEvents();
    if (refs.empty()) {
        gUi.status = "FM NOTE EDIT: no events yet.";
        gUi.synthSeqEventCursor = 0;
        return;
    }
    int next = static_cast<int>(std::min(gUi.synthSeqEventCursor, refs.size() - 1));
    next = (next + delta) % static_cast<int>(refs.size());
    if (next < 0) next += static_cast<int>(refs.size());
    gUi.synthSeqEventCursor = static_cast<std::size_t>(next);
    const auto& ref = refs[gUi.synthSeqEventCursor];
    const auto stepTicks = std::max<std::uint32_t>(1, gSeq.engine.track(kSynthSeqTrack).ticksPerStep());
    gSeq.editStep[kSynthSeqTrack] = std::min<std::size_t>(
        static_cast<std::size_t>(ref.tick / stepTicks), gSeq.engine.track(kSynthSeqTrack).length() - 1);
    gUi.status = TextFormat("FM NOTE %02i/%02i @ tick %i.", next + 1,
                            static_cast<int>(refs.size()), static_cast<int>(ref.tick));
}

int selectedSynthSeqGatePercent() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto refs = synthEditableEvents();
    if (refs.empty()) return 75;
    gUi.synthSeqEventCursor = std::min(gUi.synthSeqEventCursor, refs.size() - 1);
    const auto& ref = refs[gUi.synthSeqEventCursor];
    if (ref.tickEvent) return gSeq.engine.synthTickLane().event(ref.index).gatePercent;
    return gSeq.engine.track(kSynthSeqTrack).event(ref.index).gatePercent;
}

void nudgeSynthSeqGate(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto refs = synthEditableEvents();
    if (refs.empty()) {
        gUi.status = "FM NOTE EDIT: no event selected.";
        return;
    }
    gUi.synthSeqEventCursor = std::min(gUi.synthSeqEventCursor, refs.size() - 1);
    const auto& ref = refs[gUi.synthSeqEventCursor];
    int gate = 75;
    if (ref.tickEvent) {
        // Printed arps remain an articulation control: 10-200% of the arp unit.
        auto& event = gSeq.engine.synthTickLane().eventMutable(ref.index);
        gate = std::clamp(static_cast<int>(event.gatePercent) + delta * 5, 10, 200);
        event.gatePercent = static_cast<std::uint16_t>(gate);
    } else {
        // Phrase-recorded step events can span the full 64-step pattern. Use
        // progressively larger increments so long notes remain practical to edit.
        const auto& current = gSeq.engine.track(kSynthSeqTrack).event(ref.index);
        const int currentGate = static_cast<int>(current.gatePercent);
        const int increment = currentGate < 200 ? 5 : (currentGate < 800 ? 25 : 100);
        gate = std::clamp(currentGate + delta * increment,
                          static_cast<int>(fm1::StepEvent::kMinGatePercent),
                          static_cast<int>(fm1::StepEvent::kMaxGatePercent));
        gSeq.engine.track(kSynthSeqTrack).setEventGatePercent(ref.index, gate);
    }
    gUi.status = TextFormat("FM NOTE %02i GATE %i%%.", static_cast<int>(gUi.synthSeqEventCursor + 1), gate);
}

void cycleSeqTool(int delta) {
    int value = static_cast<int>(gUi.seqTool);
    const int count = static_cast<int>(SeqTool::Count);
    value = (value + (delta > 0 ? 1 : -1)) % count;
    if (value < 0) value += count;
    gUi.seqTool = static_cast<SeqTool>(value);
    gUi.status = TextFormat("SEQ TOOLS: %s selected - press SEL.", seqToolLabel(gUi.seqTool));
}

void executeSelectedSeqTool() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    if (gSeq.recordingActive || gSeq.countInActive) {
        gUi.status = "SEQ TOOLS: stop/cancel recording first.";
        return;
    }
    const auto seqIndex = activeSequencerTrackIndex();
    if (seqIndex >= fm1::Sequencer::kTrackCount) return;

    if (gUi.seqTool == SeqTool::Half) {
        bool canHalf = false;
        if (seqIndex == kDrumSeqTrack)
            canHalf = gSeq.drums.bars() > 1 && (gSeq.drums.bars() % 2) == 0;
        else {
            const auto length = gSeq.engine.track(seqIndex).length();
            canHalf = length > 1 && (length % 2) == 0;
        }
        if (!canHalf) {
            gUi.status = seqIndex == kDrumSeqTrack
                ? "HALF unavailable: DR must be 2 or 4 bars."
                : "HALF unavailable: sequence length must divide cleanly by 2.";
            return;
        }
        captureSequencerUndo(seqIndex, "HALF");
        const bool ok = seqIndex == kDrumSeqTrack ? gSeq.drums.halvePattern()
                                                   : gSeq.engine.halveTrackPattern(seqIndex);
        if (!ok) { gSeqUndo.valid = false; gUi.status = "HALF unavailable."; return; }
        if (seqIndex == kDrumSeqTrack) {
            for (std::size_t pad = 0; pad < kDrumPadCount; ++pad) {
                const auto steps = gSeq.drums.lane(pad).stepsForPattern(gSeq.drums.patternTicks());
                gSeq.drumEditStep[pad] = std::min(gSeq.drumEditStep[pad], steps - 1);
            }
            gUi.status = TextFormat("SEQ DR HALF -> %i BAR%s. Hold SEL to undo.",
                                    static_cast<int>(gSeq.drums.bars()), gSeq.drums.bars() == 1 ? "" : "S");
        } else {
            const auto length = gSeq.engine.track(seqIndex).length();
            gSeq.editStep[seqIndex] = std::min(gSeq.editStep[seqIndex], length - 1);
            if (seqIndex == kSynthSeqTrack) gUi.synthSeqEventCursor = 0;
            gUi.status = TextFormat("SEQ %s HALF -> %02i steps. Hold SEL to undo.",
                                    sequencerTrackLabel(seqIndex), static_cast<int>(length));
        }
    } else {
        const bool canDouble = seqIndex == kDrumSeqTrack ? gSeq.drums.canDoublePattern()
                                                          : gSeq.engine.canDoubleTrackPattern(seqIndex);
        if (!canDouble) {
            gUi.status = seqIndex == kDrumSeqTrack
                ? "DOUBLE unavailable: DR is at 4 bars or lane capacity is full."
                : "DOUBLE unavailable: 64-step/event capacity limit reached.";
            return;
        }
        captureSequencerUndo(seqIndex, "DOUBLE");
        const bool ok = seqIndex == kDrumSeqTrack ? gSeq.drums.doublePattern()
                                                   : gSeq.engine.doubleTrackPattern(seqIndex);
        if (!ok) { gSeqUndo.valid = false; gUi.status = "DOUBLE unavailable."; return; }
        if (seqIndex == kDrumSeqTrack) {
            gUi.status = TextFormat("SEQ DR DOUBLE -> %i BARS. Hold SEL to undo.", static_cast<int>(gSeq.drums.bars()));
        } else {
            gUi.status = TextFormat("SEQ %s DOUBLE -> %02i steps. Hold SEL to undo.",
                                    sequencerTrackLabel(seqIndex), static_cast<int>(gSeq.engine.track(seqIndex).length()));
        }
    }
    gUi.seqToolsOpen = false;
}

void cycleSequencerGrid(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto seqIndex = activeSequencerTrackIndex();
    const int count = static_cast<int>(fm1::GridResolution::Count);
    if (seqIndex == kDrumSeqTrack) {
        const auto pad = std::min<std::size_t>(gDrums.selectedPad, kDrumPadCount - 1);
        auto& lane = gSeq.drums.lane(pad);
        int grid = static_cast<int>(lane.grid());
        grid = (grid + delta) % count;
        if (grid < 0) grid += count;
        lane.setGrid(static_cast<fm1::GridResolution>(grid));
        const auto steps = lane.stepsForPattern(gSeq.drums.patternTicks());
        gSeq.drumEditStep[pad] = std::min(gSeq.drumEditStep[pad], steps - 1);
        gUi.status = TextFormat("DR P%02i %s GRID %s (%u ticks/step).", static_cast<int>(pad + 1),
                                kDrumPadLabels[pad], lane.gridLabel(), lane.ticksPerStep());
        return;
    }
    auto& sequence = gSeq.engine.track(seqIndex);
    int grid = static_cast<int>(sequence.grid());
    grid = (grid + delta) % count;
    if (grid < 0) grid += count;
    sequence.setGrid(static_cast<fm1::GridResolution>(grid));
    gSeq.editStep[seqIndex] = std::min(gSeq.editStep[seqIndex], sequence.length() - 1);
    gUi.status = TextFormat("SEQ %s GRID %s (%u ticks/step).", sequencerTrackLabel(seqIndex),
                            sequence.gridLabel(), sequence.ticksPerStep());
}

void nudgeSequencerSwing(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto seqIndex = activeSequencerTrackIndex();
    if (seqIndex == kDrumSeqTrack) {
        const auto pad = std::min<std::size_t>(gDrums.selectedPad, kDrumPadCount - 1);
        auto& lane = gSeq.drums.lane(pad);
        lane.setSwing(lane.swing() + static_cast<float>(delta));
        if (lane.swingApplies())
            gUi.status = TextFormat("DR P%02i %s SWING %.0f%%.", static_cast<int>(pad + 1), kDrumPadLabels[pad], lane.swing());
        else
            gUi.status = TextFormat("DR P%02i %s SWING %.0f%% stored; triplet grid supplies triplet feel.",
                                    static_cast<int>(pad + 1), kDrumPadLabels[pad], lane.swing());
        return;
    }
    auto& sequence = gSeq.engine.track(seqIndex);
    sequence.setSwing(sequence.swing() + static_cast<float>(delta));
    if (sequence.swingApplies())
        gUi.status = TextFormat("SEQ %s SWING %.0f%%.", sequencerTrackLabel(seqIndex), sequence.swing());
    else
        gUi.status = TextFormat("SEQ %s SWING %.0f%% stored; triplet grid supplies triplet feel.",
                                sequencerTrackLabel(seqIndex), sequence.swing());
}

void cycleRecordTimingMode() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    int mode = (static_cast<int>(gSeq.recordMode) + 1) % 3;
    gSeq.recordMode = static_cast<RecordTimingMode>(mode);
    if (gSeq.recordMode == RecordTimingMode::Free)
        gUi.status = "LIVE REC FREE: timing is preserved until APPLY Q.";
    else if (gSeq.recordMode == RecordTimingMode::CurrentStep)
        gUi.status = "LIVE REC CURR: hits write to the currently passing step.";
    else
        gUi.status = "LIVE REC QNTZ: hits snap to nearest swung grid step.";
}

void cycleClickDivision(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    gSeq.workflow.cycleClickDivision(delta);
    gUi.status = TextFormat("CLICK DIV %s.", gSeq.workflow.clickDivisionLabel());
}

void cycleCountIn() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    gSeq.workflow.cycleCountIn(1);
    gUi.status = TextFormat("COUNT-IN %s.", gSeq.workflow.countInLabel());
}

void cycleRecordActionMode() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto seqIndex = activeSequencerTrackIndex();

    if (gSeq.countInActive) {
        gSeq.countInActive = false;
        gSeq.workflow.setRecordMode(fm1::SequenceRecordMode::Off);
        gSeq.recordingActive = false;
        gSeq.recordingTrack = kNoSeqTrack;
        gSeq.armedRecordTrack = kNoSeqTrack;
        gSeq.clickFramesRemaining = 0;
        gUi.status = "Record/count-in cancelled.";
        return;
    }

    if (gSeq.running) {
        if (gSeq.recordingActive) {
            if (gSeq.recordingTrack == kSynthSeqTrack) finishAllSynthPhraseCaptures();
            gSeq.recordingActive = false;
            gSeq.recordingTrack = kNoSeqTrack;
            gSeq.armedRecordTrack = kNoSeqTrack;
            gSeq.workflow.setRecordMode(fm1::SequenceRecordMode::Off);
            gUi.status = "Recording OFF - transport keeps playing.";
        } else {
            captureSequencerUndo(seqIndex, "OVR punch-in");
            gSeq.workflow.setRecordMode(fm1::SequenceRecordMode::Overdub);
            gSeq.recordingActive = true;
            gSeq.recordingTrack = seqIndex;
            gSeq.armedRecordTrack = seqIndex;
            gUi.status = TextFormat("%s OVR punch-in active.", sequencerTrackLabel(seqIndex));
        }
        return;
    }

    // Changing lanes while stopped starts a fresh REC/OVR/WAIT cycle for the
    // newly selected lane instead of inheriting another lane's armed state.
    if (gSeq.armedRecordTrack != kNoSeqTrack && gSeq.armedRecordTrack != seqIndex)
        gSeq.workflow.setRecordMode(fm1::SequenceRecordMode::Off);
    gSeq.armedRecordTrack = seqIndex;
    gSeq.workflow.cycleRecordMode(1);

    const auto mode = gSeq.workflow.recordMode();
    if (mode == fm1::SequenceRecordMode::Wait)
        gUi.status = TextFormat("%s WAIT armed: first key/chop starts step 01 (no count-in).",
                                sequencerTrackLabel(seqIndex));
    else if (mode == fm1::SequenceRecordMode::Record)
        gUi.status = TextFormat("%s REC armed: clears on start, then auto-OVR. CI %s.",
                                sequencerTrackLabel(seqIndex), gSeq.workflow.countInLabel());
    else if (mode == fm1::SequenceRecordMode::Overdub)
        gUi.status = TextFormat("%s OVR armed: preserves pattern. CI %s.",
                                sequencerTrackLabel(seqIndex), gSeq.workflow.countInLabel());
    else {
        gSeq.armedRecordTrack = kNoSeqTrack;
        gUi.status = "Record mode OFF.";
    }
}

void toggleClickTrack() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    gSeq.clickEnabled = !gSeq.clickEnabled;
    if (!gSeq.clickEnabled) gSeq.clickFramesRemaining = 0;
    gUi.status = gSeq.clickEnabled
        ? TextFormat("CLICK ON: %s subdivision.", gSeq.workflow.clickDivisionLabel())
        : "CLICK OFF.";
}

void quantizeActiveSequencerTrack() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto seqIndex = activeSequencerTrackIndex();
    captureSequencerUndo(seqIndex, "APPLY Q");
    if (seqIndex == kDrumSeqTrack) {
        const auto pad = std::min<std::size_t>(gDrums.selectedPad, kDrumPadCount - 1);
        auto& lane = gSeq.drums.lane(pad);
        const auto result = lane.quantize(gSeq.drums.patternTicks());
        gUi.status = TextFormat("APPLY Q DR P%02i: %i snapped, %i collision%s -> %s SW%.0f.",
                                static_cast<int>(pad + 1), static_cast<int>(result.moved),
                                static_cast<int>(result.collisions), result.collisions == 1 ? "" : "s",
                                lane.gridLabel(), lane.swing());
        return;
    }
    const auto result = gSeq.engine.quantizeTrack(seqIndex);
    gUi.status = TextFormat("APPLY Q %s: %i snapped, %i collision%s -> %s SW%.0f.",
                            sequencerTrackLabel(seqIndex), static_cast<int>(result.moved),
                            static_cast<int>(result.collisions), result.collisions == 1 ? "" : "s",
                            gSeq.engine.gridLabel(seqIndex), gSeq.engine.swing(seqIndex));
}

void clearCurrentSequencerStep() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto seqIndex = activeSequencerTrackIndex();
    captureSequencerUndo(seqIndex, "CLEAR step");
    if (seqIndex == kDrumSeqTrack) {
        const auto pad = std::min<std::size_t>(gDrums.selectedPad, kDrumPadCount - 1);
        auto& lane = gSeq.drums.lane(pad);
        const auto steps = lane.stepsForPattern(gSeq.drums.patternTicks());
        const auto step = std::min(gSeq.drumEditStep[pad], steps - 1);
        const auto removed = lane.eraseStep(step, gSeq.drums.patternTicks());
        gUi.status = TextFormat("DR P%02i step %02i cleared (%i hit%s).", static_cast<int>(pad + 1),
                                static_cast<int>(step + 1), static_cast<int>(removed), removed == 1 ? "" : "s");
        return;
    }
    auto& sequence = gSeq.engine.track(seqIndex);
    const std::size_t step = std::min(gSeq.editStep[seqIndex], sequence.length() - 1);
    sequence.clearEvent(step);
    if (seqIndex == kSynthSeqTrack) {
        const auto begin = static_cast<std::uint16_t>(step * sequence.ticksPerStep());
        const auto end = static_cast<std::uint16_t>((step + 1) * sequence.ticksPerStep());
        gSeq.engine.synthTickLane().eraseRange(begin, end);
        gUi.synthSeqEventCursor = 0;
    }
    gUi.status = TextFormat("SEQ %s step %02i cleared.", sequencerTrackLabel(seqIndex), static_cast<int>(step + 1));
}

void sequencerKeyHit(std::size_t keyIndex) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    if (keyIndex >= kMaxSlices) return;
    const auto seqIndex = activeSequencerTrackIndex();
    auto& sequence = gSeq.engine.track(seqIndex);
    std::size_t step = 0;
    if (seqIndex == kDrumSeqTrack) {
        const auto pad = std::min<std::size_t>(keyIndex, kDrumPadCount - 1);
        const auto steps = gSeq.drums.lane(pad).stepsForPattern(gSeq.drums.patternTicks());
        step = std::min(gSeq.drumEditStep[pad], steps - 1);
    } else {
        step = std::min(gSeq.editStep[seqIndex], sequence.length() - 1);
    }

    fm1::NoteSet synthNotes{};
    int synthRoot = -1;
    if (seqIndex == kSynthSeqTrack) {
        synthRoot = synthMidiForKey(keyIndex);
        synthNotes = gSynthPerf.config.notesForRoot(synthRoot);
    } else if (seqIndex == kDrumSeqTrack) {
        if (!gDrums.loaded || keyIndex >= kDrumPadCount) return;
        gDrums.selectedPad = keyIndex;
    } else {
        auto& samplerTrack = gTracks[seqIndex];
        if (samplerTrack.sample.empty() || keyIndex >= samplerTrack.activeSlices) return;
        samplerTrack.selectedSlice = keyIndex;
    }

    const bool armedHere = gSeq.armedRecordTrack == seqIndex &&
        gSeq.workflow.recordMode() != fm1::SequenceRecordMode::Off;
    bool waitStartedThisHit = false;
    if (!gSeq.running && !gSeq.countInActive && armedHere &&
        gSeq.workflow.recordMode() == fm1::SequenceRecordMode::Wait) {
        startWaitTake(seqIndex);
        waitStartedThisHit = true;
    }

    // Always audition the performed event, including during count-in/rehearsal.
    if (seqIndex == kSynthSeqTrack) {
        synthPerformanceNoteOn(synthRoot, static_cast<float>(gSeq.velocity) / 127.0f);
        // WAIT starts transport before the root is held, so give a synced arp
        // an explicit tick-zero pulse once the first chord/key exists.
        if (waitStartedThisHit && gSynthPerf.config.mode() == fm1::SynthPlayMode::Arp)
            processSynthArpTick(0);
    } else if (seqIndex == kDrumSeqTrack) {
        playDrumVoice(keyIndex, static_cast<float>(gSeq.velocity) / 127.0f);
    } else {
        gTracks[seqIndex].sampler.noteOn(keyIndex, static_cast<float>(gSeq.velocity) / 127.0f);
    }

    // During count-in the keybed is rehearsal-only on every lane. This avoids
    // accidentally step-writing another lane while a take is counting in.
    if (!gSeq.running && gSeq.countInActive) {
        gUi.status = TextFormat("COUNT-IN: %s - %s rehearsal only.", gSeq.workflow.countInLabel(),
                                sequencerTrackLabel(seqIndex));
        return;
    }

    // REC/OVR can be armed and rehearsed before PLAY without silently writing
    // steps. WAIT is the exception: startWaitTake() above starts transport and
    // deliberately falls through so this first gesture becomes step 01.
    if (!gSeq.running && armedHere) {
        gUi.status = TextFormat("%s %s armed - press PLAY%s.", sequencerTrackLabel(seqIndex),
                                gSeq.workflow.recordModeLabel(),
                                gSeq.workflow.recordMode() == fm1::SequenceRecordMode::Wait ? " or hit a key/chop" : "");
        return;
    }

    const bool liveRecordActive = gSeq.recordingActive && gSeq.recordingTrack == seqIndex;
    if (gSeq.running && liveRecordActive && seqIndex == kSynthSeqTrack &&
        gSynthPerf.config.mode() == fm1::SynthPlayMode::Arp) {
        gUi.status = TextFormat("%s ARP PRINT %s @ %s, gate %i%%.",
                                gSeq.workflow.recordModeLabel(),
                                gSynthPerf.config.arpPatternLabel(),
                                gSynthPerf.config.arpGridLabel(),
                                gSynthPerf.config.gatePercent());
        return;
    }
    if (gSeq.running && liveRecordActive) {
        if (seqIndex == kDrumSeqTrack) {
            const auto pad = std::min<std::size_t>(keyIndex, kDrumPadCount - 1);
            auto& lane = gSeq.drums.lane(pad);
            const auto period = gSeq.drums.patternTicks();
            const double patternTick = currentPatternTick(seqIndex);
            std::uint16_t writeTick = 0;
            if (gSeq.recordMode == RecordTimingMode::Quantized) {
                step = lane.nearestGridStep(patternTick, period);
                writeTick = static_cast<std::uint16_t>(lane.gridStepTick(step, period));
            } else if (gSeq.recordMode == RecordTimingMode::Free) {
                step = lane.nearestStraightStep(patternTick, period);
                writeTick = static_cast<std::uint16_t>(std::llround(patternTick)) % static_cast<std::uint16_t>(period);
            } else {
                step = lane.currentStep(gSeq.globalTick % period, period);
                writeTick = static_cast<std::uint16_t>(lane.gridStepTick(step, period));
            }
            gSeq.drumEditStep[pad] = step;
            lane.upsertTick(writeTick, gSeq.velocity, period);
            gUi.status = TextFormat("%s %s DR P%02i %s -> %s step %02i.", gSeq.workflow.recordModeLabel(),
                                    recordModeLabel(gSeq.recordMode), static_cast<int>(pad + 1),
                                    kDrumPadLabels[pad], lane.gridLabel(), static_cast<int>(step + 1));
            return;
        }
        const double patternTick = currentPatternTick(seqIndex);
        std::int16_t timingTicks = 0;
        bool freeTiming = false;

        if (gSeq.recordMode == RecordTimingMode::Quantized) {
            step = gSeq.engine.nearestGridStep(seqIndex, patternTick);
        } else if (gSeq.recordMode == RecordTimingMode::Free) {
            step = gSeq.engine.nearestStraightStep(seqIndex, patternTick);
            timingTicks = gSeq.engine.freeTimingOffset(seqIndex, step, patternTick);
            freeTiming = true;
        } else {
            step = sequencerTrackStep(seqIndex, gSeq.globalTick);
        }

        gSeq.editStep[seqIndex] = step;
        const auto rawTick = static_cast<std::uint16_t>(std::llround(patternTick));

        if (seqIndex == kSynthSeqTrack) {
            std::array<std::uint8_t, fm1::StepEvent::kMaxPolyNotes> merged{};
            std::size_t count = 0;
            const auto existing = sequence.event(step);

            // FM OVR deliberately merges chord tones. During a fresh REC pass
            // the pattern was cleared at take start, so this same rule groups
            // near-simultaneous key presses into the chord being performed.
            // MONO remains last-note-wins for bass and lead lines.
            const bool monoInput = gSynthPerf.config.mode() == fm1::SynthPlayMode::Mono;
            if (!monoInput && existing.active && existing.noteCount > 0) {
                for (std::size_t i = 0; i < existing.noteCount && count < merged.size(); ++i)
                    merged[count++] = existing.notes[i];
            }
            for (std::size_t i = 0; i < synthNotes.count && count < merged.size(); ++i) {
                const auto note = synthNotes.notes[i];
                if (monoInput) {
                    merged[0] = note;
                    count = 1;
                    break;
                }
                bool duplicate = false;
                for (std::size_t j = 0; j < count; ++j) if (merged[j] == note) duplicate = true;
                if (!duplicate) merged[count++] = note;
            }

            const bool keepExistingTiming = !monoInput && existing.active && existing.noteCount > 0;
            const auto velocity = static_cast<std::uint8_t>(keepExistingTiming
                ? std::max<int>(existing.velocity, gSeq.velocity) : gSeq.velocity);
            sequence.setPolyEvent(step, merged, count, velocity,
                                  static_cast<std::uint16_t>(gSynthPerf.config.gatePercent()),
                                  keepExistingTiming ? existing.timingTicks : timingTicks,
                                  keepExistingTiming ? existing.freeTiming : freeTiming,
                                  keepExistingTiming ? existing.rawTick : rawTick);
            // v0.8.0 phrase capture: key-down writes/merges the event, while
            // key-up later replaces the placeholder gate with actual held
            // duration. Poly/chord notes that genuinely overlap in one compact
            // step event share the longest held duration; MONO remains last-note-wins.
            beginSynthPhraseCapture(synthRoot, step, !monoInput);
            gUi.status = TextFormat("%s %s %s: %i note%s -> step %02i.", gSeq.workflow.recordModeLabel(),
                                    recordModeLabel(gSeq.recordMode), sequencerTrackLabel(seqIndex),
                                    static_cast<int>(count), count == 1 ? "" : "s", static_cast<int>(step + 1));
        } else {
            // A/B/C store one chop per step, so OVR replaces only the touched
            // destination step while every other event is kept. DR is handled
            // above by its independent per-pad trigger lanes.
            sequence.setEvent(step, keyIndex, gSeq.velocity, timingTicks, freeTiming, rawTick);
            const char* eventPrefix = seqIndex == kDrumSeqTrack ? "P" : "S";
            if (freeTiming)
                gUi.status = TextFormat("%s FREE %s: %s%02i -> step %02i %+it.",
                                        gSeq.workflow.recordModeLabel(), sequencerTrackLabel(seqIndex),
                                        eventPrefix, static_cast<int>(keyIndex + 1), static_cast<int>(step + 1),
                                        static_cast<int>(timingTicks));
            else
                gUi.status = TextFormat("%s %s %s: %s%02i -> step %02i.", gSeq.workflow.recordModeLabel(),
                                        recordModeLabel(gSeq.recordMode), sequencerTrackLabel(seqIndex),
                                        eventPrefix, static_cast<int>(keyIndex + 1), static_cast<int>(step + 1));
        }
    } else if (!gSeq.running) {
        captureSequencerUndo(seqIndex, "STEP entry");
        if (seqIndex == kDrumSeqTrack) {
            const auto pad = std::min<std::size_t>(keyIndex, kDrumPadCount - 1);
            auto& lane = gSeq.drums.lane(pad);
            const auto period = gSeq.drums.patternTicks();
            const auto steps = lane.stepsForPattern(period);
            step = std::min(gSeq.drumEditStep[pad], steps - 1);
            // Step-entry edits one cell on this pad lane; other drum pads at the
            // same musical moment are completely independent and remain intact.
            lane.eraseStep(step, period);
            lane.upsertTick(static_cast<std::uint16_t>(lane.gridStepTick(step, period)), gSeq.velocity, period);
            gUi.status = TextFormat("SEQ DR P%02i %s step %02i = HIT (%s).", static_cast<int>(pad + 1),
                                    kDrumPadLabels[pad], static_cast<int>(step + 1), lane.gridLabel());
        } else if (seqIndex == kSynthSeqTrack) {
            std::array<std::uint8_t, fm1::StepEvent::kMaxPolyNotes> notes{};
            std::size_t count = 0;
            const auto existing = sequence.event(step);

            if (gSynthPerf.config.mode() == fm1::SynthPlayMode::Poly && existing.active && existing.noteCount > 0) {
                for (std::size_t i = 0; i < existing.noteCount && count < notes.size(); ++i)
                    notes[count++] = existing.notes[i];
                const auto note = synthNotes.notes[0];
                auto found = std::find(notes.begin(), notes.begin() + static_cast<std::ptrdiff_t>(count), note);
                if (found != notes.begin() + static_cast<std::ptrdiff_t>(count)) {
                    std::move(found + 1, notes.begin() + static_cast<std::ptrdiff_t>(count), found);
                    --count;
                } else if (count < notes.size()) {
                    notes[count++] = note;
                }
            } else {
                for (std::size_t i = 0; i < synthNotes.count && count < notes.size(); ++i)
                    notes[count++] = synthNotes.notes[i];
            }

            if (count == 0) {
                sequence.clearEvent(step);
                gUi.status = TextFormat("SEQ FM step %02i cleared.", static_cast<int>(step + 1));
            } else {
                sequence.setPolyEvent(step, notes, count, gSeq.velocity,
                                      static_cast<std::uint8_t>(gSynthPerf.config.gatePercent()));
                gUi.status = TextFormat("SEQ FM step %02i = %i note%s.", static_cast<int>(step + 1),
                                        static_cast<int>(count), count == 1 ? "" : "s");
            }
        } else {
            sequence.setEvent(step, keyIndex, gSeq.velocity, 0, false);
            gUi.status = TextFormat("SEQ %s step %02i = S%02i.", sequencerTrackLabel(seqIndex),
                                    static_cast<int>(step + 1), static_cast<int>(keyIndex + 1));
        }
    }
}

void triggerDrumPad(std::size_t index, float velocity = 1.0f) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    if (!gDrums.loaded || index >= kDrumPadCount) return;
    gDrums.selectedPad = index;
    playDrumVoice(index, velocity);
    gUi.status = TextFormat("DRUM P%02i %s.", static_cast<int>(index + 1), kDrumPadLabels[index]);
}

void toggleDrumLaneMute(std::size_t index) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    if (index >= kDrumPadCount) return;
    gDrums.selectedPad = index;
    auto& lane = gSeq.drums.lane(index);
    lane.toggleMuted();
    gUi.status = TextFormat("DRUM P%02i %s %s.", static_cast<int>(index + 1), kDrumPadLabels[index],
                            lane.muted() ? "MUTED" : "LIVE");
}

void selectDrumPad(int delta) {
    if (!gDrums.loaded || delta == 0) return;
    const int count = static_cast<int>(kDrumPadCount);
    int pad = static_cast<int>(gDrums.selectedPad);
    pad = (pad + (delta > 0 ? 1 : -1)) % count;
    if (pad < 0) pad += count;
    gDrums.selectedPad = static_cast<std::size_t>(pad);
    if (gUi.page == ScreenPage::Seq) {
        const auto& lane = gSeq.drums.lane(gDrums.selectedPad);
        gUi.status = TextFormat("DR P%02i %s lane: %s SW%.0f.", pad + 1, kDrumPadLabels[gDrums.selectedPad],
                                lane.gridLabel(), lane.swing());
    } else {
        gUi.status = TextFormat("DRUM P%02i %s selected.", pad + 1, kDrumPadLabels[gDrums.selectedPad]);
    }
}

void nudgeDrumLevel(int delta) {
    if (!gDrums.loaded || delta == 0) return;
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto slice = gDrums.sampler.slice(gDrums.selectedPad);
    slice.gain = std::clamp(slice.gain + static_cast<float>(delta) * 0.05f, 0.0f, 2.0f);
    gDrums.sampler.setSlice(gDrums.selectedPad, slice);
    gUi.status = TextFormat("DRUM P%02i LEVEL %.0f%%.", static_cast<int>(gDrums.selectedPad + 1), slice.gain * 100.0f);
}

void nudgeDrumTune(int delta) {
    if (!gDrums.loaded || delta == 0) return;
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto slice = gDrums.sampler.slice(gDrums.selectedPad);
    slice.semitones = std::clamp(slice.semitones + static_cast<float>(delta), -24.0f, 24.0f);
    gDrums.sampler.setSlice(gDrums.selectedPad, slice);
    gUi.status = TextFormat("DRUM P%02i TUNE %+.0f.", static_cast<int>(gDrums.selectedPad + 1), slice.semitones);
}

void nudgeDrumBoundary(int delta, bool moveEnd) {
    if (!gDrums.loaded || delta == 0) return;
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto pad = gDrums.selectedPad;
    auto slice = gDrums.sampler.slice(pad);
    const auto [originalStart, originalEnd] = gDrums.originalRanges[pad];
    const std::size_t span = std::max<std::size_t>(1, originalEnd - originalStart);
    const long long step = std::max<long long>(1, static_cast<long long>(span / 100));
    if (moveEnd) {
        long long value = static_cast<long long>(slice.endFrame) + step * delta;
        value = std::clamp<long long>(value, static_cast<long long>(slice.startFrame + 1), static_cast<long long>(originalEnd));
        slice.endFrame = static_cast<std::size_t>(value);
    } else {
        long long value = static_cast<long long>(slice.startFrame) + step * delta;
        value = std::clamp<long long>(value, static_cast<long long>(originalStart), static_cast<long long>(slice.endFrame - 1));
        slice.startFrame = static_cast<std::size_t>(value);
    }
    gDrums.sampler.setSlice(pad, slice);
    const float startPc = 100.0f * static_cast<float>(slice.startFrame - originalStart) / static_cast<float>(span);
    const float endPc = 100.0f * static_cast<float>(slice.endFrame - originalStart) / static_cast<float>(span);
    gUi.status = TextFormat("DRUM P%02i %s %.0f%%.", static_cast<int>(pad + 1), moveEnd ? "END" : "START",
                            moveEnd ? endPc : startPc);
}

float mixerChannelGain(std::size_t channel) {
    if (channel < 3) return gTracks[channel].sampler.globalGain();
    if (channel == 3) return gSynth.gain();
    return gDrums.sampler.globalGain();
}

void nudgeMixerChannel(std::size_t channel, int delta) {
    if (delta == 0 || channel >= 5) return;
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const float current = mixerChannelGain(channel);
    const float maximum = channel == 3 ? 1.5f : 2.0f;
    const float value = std::clamp(current + static_cast<float>(delta) * 0.05f, 0.0f, maximum);
    if (channel < 3) gTracks[channel].sampler.setGlobalGain(value);
    else if (channel == 3) gSynth.setGain(value);
    else gDrums.sampler.setGlobalGain(value);
    gUi.status = TextFormat("MIXER %s %.0f%%.", kMixerChannelLabels[channel], value * 100.0f);
}

void toggleMixerMute(std::size_t channel) {
    if (channel >= fm1::MixerFx::kChannelCount) return;
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& settings = gMixerFx.channel(channel);
    settings.muted = !settings.muted;
    gUi.status = TextFormat("MIXER %s %s.", kMixerChannelLabels[channel], settings.muted ? "MUTED" : "LIVE");
}


const char* mixerViewLabel(MixerView view) {
    switch (view) {
        case MixerView::Level: return "LEVEL";
        case MixerView::Filter: return "FILTER";
        case MixerView::Compressor: return "COMP";
        case MixerView::Duck: return "DUCK";
        case MixerView::DelaySend: return "FX1 DELAY";
        case MixerView::LofiSend: return "FX2 LOFI";
        case MixerView::MasterFx: return "FX MASTER";
    }
    return "LEVEL";
}

float mixerViewValue(std::size_t channel) {
    channel = std::min<std::size_t>(channel, fm1::MixerFx::kChannelCount - 1);
    const auto& fx = gMixerFx.channel(channel);
    switch (gUi.mixerView) {
        case MixerView::Level: return mixerChannelGain(channel);
        case MixerView::Filter: return fx.filter;
        case MixerView::Compressor: return fx.compressor;
        case MixerView::Duck: return fx.duck;
        case MixerView::DelaySend: return fx.delaySend;
        case MixerView::LofiSend: return fx.lofiSend;
        case MixerView::MasterFx: return 0.0f;
    }
    return 0.0f;
}

float mixerViewNormalised(std::size_t channel) {
    const float v = mixerViewValue(channel);
    switch (gUi.mixerView) {
        case MixerView::Level:
            return std::clamp(v / (channel == 3 ? 1.5f : 2.0f), 0.0f, 1.0f);
        case MixerView::Filter: return std::clamp((v + 1.0f) * 0.5f, 0.0f, 1.0f);
        case MixerView::Compressor:
        case MixerView::Duck:
        case MixerView::DelaySend:
        case MixerView::LofiSend: return std::clamp(v, 0.0f, 1.0f);
        case MixerView::MasterFx: return 0.0f;
    }
    return 0.0f;
}

std::string mixerValueText(std::size_t channel) {
    const float value = mixerViewValue(channel);
    switch (gUi.mixerView) {
        case MixerView::Level: return TextFormat("%.0f", value * 100.0f);
        case MixerView::Filter:
            if (std::abs(value) < 0.025f) return "OPEN";
            return value < 0.0f ? TextFormat("LP %.0f", -value * 100.0f)
                                : TextFormat("HP %.0f", value * 100.0f);
        case MixerView::Compressor: return TextFormat("%.0f", value * 100.0f);
        case MixerView::Duck: return TextFormat("%.0f", value * 100.0f);
        case MixerView::DelaySend: return TextFormat("%.0f", value * 100.0f);
        case MixerView::LofiSend: return TextFormat("%.0f", value * 100.0f);
        case MixerView::MasterFx: break;
    }
    return "--";
}

void nudgeMixerViewChannel(std::size_t channel, int delta) {
    if (delta == 0 || channel >= fm1::MixerFx::kChannelCount) return;
    if (gUi.mixerView == MixerView::Level) {
        nudgeMixerChannel(channel, delta);
        return;
    }
    if (gUi.mixerView == MixerView::MasterFx) return;
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& fx = gMixerFx.channel(channel);
    const float step = 0.05f * static_cast<float>(delta);
    switch (gUi.mixerView) {
        case MixerView::Filter: fx.filter = std::clamp(fx.filter + step, -1.0f, 1.0f); break;
        case MixerView::Compressor: fx.compressor = std::clamp(fx.compressor + step, 0.0f, 1.0f); break;
        case MixerView::Duck: fx.duck = std::clamp(fx.duck + step, 0.0f, 1.0f); break;
        case MixerView::DelaySend: fx.delaySend = std::clamp(fx.delaySend + step, 0.0f, 1.0f); break;
        case MixerView::LofiSend: fx.lofiSend = std::clamp(fx.lofiSend + step, 0.0f, 1.0f); break;
        case MixerView::Level:
        case MixerView::MasterFx: break;
    }
    static constexpr std::array<const char*, 5> labels{"A", "B", "C", "FM", "DR"};
    gUi.status = std::string("MIXER ") + mixerViewLabel(gUi.mixerView) + " " + labels[channel] + " " + mixerValueText(channel) + ".";
}

void nudgeDuckSourcePad(int delta) {
    if (delta == 0) return;
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const int count = static_cast<int>(fm1::MixerFx::kDuckSourcePadCount);
    int pad = static_cast<int>(gMixerFx.duckSourcePad());
    pad = (pad + (delta > 0 ? 1 : -1)) % count;
    if (pad < 0) pad += count;
    gMixerFx.setDuckSourcePad(static_cast<std::size_t>(pad));
    gUi.status = TextFormat("DUCK SOURCE P%02i %s.", pad + 1, kDrumPadLabels[static_cast<std::size_t>(pad)]);
}

void cycleMixerStripView() {
    // Deliberately moving into a normal mixer strip cancels any temporary FX
    // return target so a later FX press cannot jump somewhere unexpected.
    gUi.fxQuickActive = false;
    switch (gUi.mixerView) {
        case MixerView::Level: gUi.mixerView = MixerView::Filter; break;
        case MixerView::Filter: gUi.mixerView = MixerView::Compressor; break;
        case MixerView::Compressor: gUi.mixerView = MixerView::Duck; break;
        default: gUi.mixerView = MixerView::Level; break;
    }
    gUi.page = ScreenPage::Mixer;
    if (gUi.mixerView == MixerView::Duck) {
        const auto pad = gMixerFx.duckSourcePad();
        gUi.status = TextFormat("MIXER DUCK: K1=A K2=B K3=C K4=FM SELECT=DR / PRESETS=P%02i %s.",
                                static_cast<int>(pad + 1), kDrumPadLabels[pad]);
    } else {
        gUi.status = std::string("MIXER ") + mixerViewLabel(gUi.mixerView) + ": K1=A K2=B K3=C K4=FM SELECT=DR.";
    }
}

void openMixerMasterFx() {
    gUi.fxQuickActive = false;
    gUi.mixerView = MixerView::MasterFx;
    gUi.page = ScreenPage::Mixer;
    gUi.status = "FX MASTER: PRESETS duck attack / ALGORITHM duck release / K1-K4 shared FX.";
}

void nudgeMixerMasterFx(std::size_t control, int delta) {
    if (delta == 0) return;
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    if (control == 0) {
        const int count = static_cast<int>(fm1::DelayMode::Count);
        int value = static_cast<int>(gMixerFx.delayMode());
        value = (value + (delta > 0 ? 1 : -1)) % count;
        if (value < 0) value += count;
        gMixerFx.setDelayMode(static_cast<fm1::DelayMode>(value));
        gUi.status = std::string("DELAY ") + gMixerFx.delayModeLabel() + ".";
    } else if (control == 1) {
        gMixerFx.setDelayFeedback(gMixerFx.delayFeedback() + static_cast<float>(delta) * 0.04f);
        gUi.status = TextFormat("DELAY FEEDBACK %.0f%%.", gMixerFx.delayFeedback() * 100.0f);
    } else if (control == 2) {
        gMixerFx.setLofiCharacter(gMixerFx.lofiCharacter() + static_cast<float>(delta) * 0.05f);
        gUi.status = TextFormat("LOFI CHARACTER %.0f%%.", gMixerFx.lofiCharacter() * 100.0f);
    } else if (control == 3) {
        gMixerFx.setMasterCompressor(gMixerFx.masterCompressor() + static_cast<float>(delta) * 0.05f);
        gUi.status = TextFormat("MASTER COMP %.0f%%.", gMixerFx.masterCompressor() * 100.0f);
    }
}

void nudgeMixerDuckAttack(int delta) {
    if (delta == 0) return;
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    gMixerFx.setDuckAttackMs(gMixerFx.duckAttackMs() + static_cast<float>(delta) * 5.0f);
    gUi.status = TextFormat("DUCK ATTACK %.0fms.", gMixerFx.duckAttackMs());
}

void nudgeMixerDuckRelease(int delta) {
    if (delta == 0) return;
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    gMixerFx.setDuckReleaseMs(gMixerFx.duckReleaseMs() + static_cast<float>(delta) * 20.0f);
    gUi.status = TextFormat("DUCK RELEASE %.0fms.", gMixerFx.duckReleaseMs());
}

void triggerSlice(std::size_t index) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& t = activeTrack();
    if (index >= t.activeSlices || t.sample.empty()) return;
    t.selectedSlice = index;
    t.sampler.noteOn(index, 1.0f);

    // On the hardware, pressing a chop key while on the edit page is the most
    // natural way to say "edit this chop". Switch to CHOP automatically so
    // the zoom anchor follows the selected slice instead of the master trim.
    if (gUi.page == ScreenPage::Edit) {
        gUi.editStage = EditStage::Chop;
        centerViewOn(t, selectedFocusFrame(t));
        gUi.status = TextFormat("S%02i selected - zoom follows chop.", static_cast<int>(index + 1));
    }
}

void autoAuditionSelected() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& t = activeTrack();
    if (gUi.autoAudition && !t.sample.empty() && t.selectedSlice < t.activeSlices) t.sampler.noteOn(t.selectedSlice, 1.0f);
}

void nudgeSliceBoundary(long long deltaFrames, bool moveEnd) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& t = activeTrack();
    if (t.sample.empty() || t.selectedSlice >= t.activeSlices) return;

    auto slice = t.sampler.slice(t.selectedSlice);
    if (!slice.valid()) return;

    if (t.linkChops) {
        // LINK CHOPS treats each internal chop marker as one shared boundary.
        // Moving the start of this chop therefore moves the end of the previous
        // chop; moving the end moves the start of the next chop. The outermost
        // boundaries remain owned by MASTER TRIM.
        if (!moveEnd) {
            if (t.selectedSlice == 0) {
                gUi.status = "LINK CHOPS: first START is MASTER START.";
                centerViewOn(t, t.masterStart);
                return;
            }

            auto previous = t.sampler.slice(t.selectedSlice - 1);
            const long long minimum = static_cast<long long>(previous.startFrame + 1);
            const long long maximum = static_cast<long long>(slice.endFrame - 1);
            if (minimum > maximum) {
                gUi.status = "LINK CHOPS: no room to move this boundary.";
                return;
            }
            long long boundary = static_cast<long long>(slice.startFrame) + deltaFrames;
            boundary = std::clamp(boundary, minimum, maximum);

            previous.endFrame = static_cast<std::size_t>(boundary);
            slice.startFrame = static_cast<std::size_t>(boundary);
            t.sampler.setSlice(t.selectedSlice - 1, previous);
            t.sampler.setSlice(t.selectedSlice, slice);

            if (t.chopMode == ChopMode::Manual && t.manualMarkers.size() > t.selectedSlice)
                t.manualMarkers[t.selectedSlice] = static_cast<std::size_t>(boundary);

            centerViewOn(t, static_cast<std::size_t>(boundary));
            gUi.status = TextFormat("LINK CHOPS: S%02i END = S%02i START.",
                                    static_cast<int>(t.selectedSlice),
                                    static_cast<int>(t.selectedSlice + 1));
        } else {
            if (t.selectedSlice + 1 >= t.activeSlices) {
                gUi.status = "LINK CHOPS: last END is MASTER END.";
                centerViewOn(t, t.masterEnd);
                return;
            }

            auto next = t.sampler.slice(t.selectedSlice + 1);
            const long long minimum = static_cast<long long>(slice.startFrame + 1);
            const long long maximum = static_cast<long long>(next.endFrame - 1);
            if (minimum > maximum) {
                gUi.status = "LINK CHOPS: no room to move this boundary.";
                return;
            }
            long long boundary = static_cast<long long>(slice.endFrame) + deltaFrames;
            boundary = std::clamp(boundary, minimum, maximum);

            slice.endFrame = static_cast<std::size_t>(boundary);
            next.startFrame = static_cast<std::size_t>(boundary);
            t.sampler.setSlice(t.selectedSlice, slice);
            t.sampler.setSlice(t.selectedSlice + 1, next);

            const std::size_t markerIndex = t.selectedSlice + 1;
            if (t.chopMode == ChopMode::Manual && t.manualMarkers.size() > markerIndex)
                t.manualMarkers[markerIndex] = static_cast<std::size_t>(boundary);

            centerViewOn(t, static_cast<std::size_t>(boundary));
            gUi.status = TextFormat("LINK CHOPS: S%02i END = S%02i START.",
                                    static_cast<int>(t.selectedSlice + 1),
                                    static_cast<int>(t.selectedSlice + 2));
        }
    } else if (!moveEnd) {
        long long newStart = static_cast<long long>(slice.startFrame) + deltaFrames;
        newStart = std::clamp<long long>(newStart, static_cast<long long>(t.masterStart),
                                         static_cast<long long>(slice.endFrame - 1));
        slice.startFrame = static_cast<std::size_t>(newStart);
        t.sampler.setSlice(t.selectedSlice, slice);
        centerViewOn(t, slice.startFrame);
        gUi.status = "FREE CHOP START adjusted.";
    } else {
        long long newEnd = static_cast<long long>(slice.endFrame) + deltaFrames;
        newEnd = std::clamp<long long>(newEnd, static_cast<long long>(slice.startFrame + 1),
                                       static_cast<long long>(t.masterEnd));
        slice.endFrame = static_cast<std::size_t>(newEnd);
        t.sampler.setSlice(t.selectedSlice, slice);
        centerViewOn(t, slice.endFrame);
        gUi.status = "FREE CHOP END adjusted.";
    }

    autoAuditionSelected();
}

void setSliceBoundaryAbsolute(std::size_t frame, bool moveEnd) {
    auto& t = activeTrack();
    if (t.selectedSlice >= t.activeSlices) return;
    const auto s = t.sampler.slice(t.selectedSlice);
    const std::size_t old = moveEnd ? s.endFrame : s.startFrame;
    nudgeSliceBoundary(static_cast<long long>(frame) - static_cast<long long>(old), moveEnd);
}

void nudgeMasterBoundary(long long deltaFrames, bool moveEnd) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& t = activeTrack();
    if (t.sample.empty()) return;
    if (!moveEnd) {
        long long value = static_cast<long long>(t.masterStart) + deltaFrames;
        value = std::clamp<long long>(value, 0, static_cast<long long>(t.masterEnd - 1));
        t.masterStart = static_cast<std::size_t>(value);
        centerViewOn(t, t.masterStart);
    } else {
        long long value = static_cast<long long>(t.masterEnd) + deltaFrames;
        value = std::clamp<long long>(value, static_cast<long long>(t.masterStart + 1), static_cast<long long>(t.sample.frames()));
        t.masterEnd = static_cast<std::size_t>(value);
        centerViewOn(t, t.masterEnd);
    }
    if (t.chopMode == ChopMode::Manual) {
        if (t.manualMarkers.empty()) t.manualMarkers = {t.masterStart, t.masterEnd};
        syncManualSlices(t);
    } else {
        rebuildChops(t);
    }
    gUi.status = moveEnd ? "MASTER END adjusted." : "MASTER START adjusted.";
}

void tuneSelected(float delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& t = activeTrack();
    if (t.selectedSlice >= t.activeSlices) return;
    auto s = t.sampler.slice(t.selectedSlice);
    s.semitones = std::clamp(s.semitones + delta, -36.0f, 36.0f);
    t.sampler.setSlice(t.selectedSlice, s);
    autoAuditionSelected();
}

void tuneMaster(float delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& t = activeTrack();
    if (t.sample.empty()) return;
    const float tuned = std::clamp(t.sampler.globalSemitones() + delta, -36.0f, 36.0f);
    t.sampler.setGlobalSemitones(tuned);
    gUi.status = TextFormat("MASTER TUNE %+.0f st.", tuned);
}

void gainSelected(float delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& t = activeTrack();
    if (t.selectedSlice >= t.activeSlices) return;
    auto s = t.sampler.slice(t.selectedSlice);
    s.gain = std::clamp(s.gain + delta, 0.0f, 2.0f);
    t.sampler.setSlice(t.selectedSlice, s);
    autoAuditionSelected();
}

void gainTrack(float delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& t = activeTrack();
    if (t.sample.empty()) return;
    const float gain = std::clamp(t.sampler.globalGain() + delta, 0.0f, 2.0f);
    t.sampler.setGlobalGain(gain);
    gUi.status = TextFormat("SAMPLE %s LEVEL %.0f%%.", trackLetter(gUi.activeTrack), gain * 100.0f);
}


void cycleSynthPatch(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    resetSynthPerformanceVoices(true);
    for (auto& pending : gSynthSeqNoteOffs) pending.active = false;
    int index = static_cast<int>(gSynth.factoryPatchIndex()) + delta;
    const int count = static_cast<int>(fm1::FmSynth::kFactoryPatchCount);
    while (index < 0) index += count;
    index %= count;
    gSynth.setFactoryPatch(static_cast<std::size_t>(index));
    gUi.status = TextFormat("SYNTH PRESET %02i: %s.", index + 1, gSynth.patchName());
}

void nudgeSynthAlgorithm(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    int value = gSynth.patch().algorithm + delta;
    while (value < 0) value += 32;
    value %= 32;
    gSynth.setAlgorithm(value);
    gUi.status = TextFormat("SYNTH ALGORITHM %02i.", value + 1);
}

void selectSynthOperator(int delta) {
    int op = static_cast<int>(gUi.synthSelectedOperator) + delta;
    while (op < 0) op += static_cast<int>(fm1::FmSynth::kOperatorCount);
    op %= static_cast<int>(fm1::FmSynth::kOperatorCount);
    gUi.synthSelectedOperator = static_cast<std::size_t>(op);
    gUi.status = TextFormat("SYNTH OP%i selected.", op + 1);
}

void cycleSynthPlayMode(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    resetSynthPerformanceVoices(true);
    const int count = static_cast<int>(fm1::SynthPlayMode::Count);
    int mode = static_cast<int>(gSynthPerf.config.mode()) + delta;
    while (mode < 0) mode += count;
    mode %= count;
    gSynthPerf.config.setMode(static_cast<fm1::SynthPlayMode>(mode));
    if (gSynthPerf.config.mode() != fm1::SynthPlayMode::Poly) gSynth.setMonophonic(false);
    gUi.status = TextFormat("SYNTH PLAY MODE %s.", gSynthPerf.config.modeLabel());
}

void cycleSynthChordType(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    resetSynthPerformanceVoices(true);
    const int count = static_cast<int>(fm1::ChordType::Count);
    int type = static_cast<int>(gSynthPerf.config.chordType()) + delta;
    while (type < 0) type += count;
    type %= count;
    gSynthPerf.config.setChordType(static_cast<fm1::ChordType>(type));
    gUi.status = TextFormat("CHORD SHAPE %s.", gSynthPerf.config.chordLabel());
}

void cycleSynthArpPattern(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const int count = static_cast<int>(fm1::ArpPattern::Count);
    int pattern = static_cast<int>(gSynthPerf.config.arpPattern()) + delta;
    while (pattern < 0) pattern += count;
    pattern %= count;
    gSynthPerf.config.setArpPattern(static_cast<fm1::ArpPattern>(pattern));
    gSynthPerf.arpIndex = 0;
    gSynthPerf.arpDirection = 1;
    gUi.status = TextFormat("ARP PATTERN %s.", gSynthPerf.config.arpPatternLabel());
}

void cycleSynthArpRate(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const int count = static_cast<int>(fm1::GridResolution::Count);
    int grid = static_cast<int>(gSynthPerf.config.arpGrid()) + delta;
    while (grid < 0) grid += count;
    grid %= count;
    gSynthPerf.config.setArpGrid(static_cast<fm1::GridResolution>(grid));
    gUi.status = TextFormat("ARP RATE %s.", gSynthPerf.config.arpGridLabel());
}

void nudgeSynthPerformanceGate(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    gSynthPerf.config.setGatePercent(gSynthPerf.config.gatePercent() + delta * 5);
    gUi.status = TextFormat("SYNTH GATE %i%%.", gSynthPerf.config.gatePercent());
}

void captureHeldUserChord() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    std::array<int, fm1::NoteSet::kMaxNotes> notes{};
    notes.fill(-1);
    std::size_t count = 0;
    for (std::size_t midi = 0; midi < gSynthPerf.heldRoots.size() && count < notes.size(); ++midi) {
        if (gSynthPerf.heldRoots[midi]) notes[count++] = static_cast<int>(midi);
    }
    if (!gSynthPerf.config.captureUserChord(notes, count)) {
        gUi.status = "USER CHORD: hold 2-6 notes in POLY, then press SEL.";
        return;
    }
    gUi.status = TextFormat("USER CHORD captured: %i notes. K2 selects USER.", static_cast<int>(count));
}

void selectSynthEnvStage(int delta) {
    int stage = static_cast<int>(gUi.synthEnvStage) + delta;
    while (stage < 0) stage += 4;
    stage %= 4;
    gUi.synthEnvStage = static_cast<std::size_t>(stage);
    gUi.status = TextFormat("ENV OP%i STAGE %i.", static_cast<int>(gUi.synthSelectedOperator + 1), stage + 1);
}

void nudgeSynthOperatorLevel(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto op = gUi.synthSelectedOperator;
    gSynth.setOperatorLevel(op, gSynth.patch().op[op].outputLevel + delta * 2);
    gUi.status = TextFormat("OP%i LEVEL %02i.", static_cast<int>(op + 1), gSynth.patch().op[op].outputLevel);
}

void nudgeSynthOperatorCoarse(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto op = gUi.synthSelectedOperator;
    gSynth.setOperatorCoarse(op, gSynth.patch().op[op].coarse + delta);
    gUi.status = TextFormat("OP%i COARSE %02i.", static_cast<int>(op + 1), gSynth.patch().op[op].coarse);
}

void nudgeSynthOperatorFine(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto op = gUi.synthSelectedOperator;
    gSynth.setOperatorFine(op, gSynth.patch().op[op].fine + delta * 2);
    gUi.status = TextFormat("OP%i FINE %02i.", static_cast<int>(op + 1), gSynth.patch().op[op].fine);
}

void nudgeSynthOperatorDetune(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto op = gUi.synthSelectedOperator;
    gSynth.setOperatorDetune(op, gSynth.patch().op[op].detune + delta);
    gUi.status = TextFormat("OP%i DETUNE %+i.", static_cast<int>(op + 1), gSynth.patch().op[op].detune);
}

void nudgeSynthEnvRate(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto op = gUi.synthSelectedOperator;
    const auto stage = gUi.synthEnvStage;
    gSynth.setOperatorRate(op, stage, gSynth.patch().op[op].rates[stage] + delta * 2);
    gUi.status = TextFormat("ENV OP%i R%i %02i.", static_cast<int>(op + 1), static_cast<int>(stage + 1), gSynth.patch().op[op].rates[stage]);
}

void nudgeSynthEnvLevel(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto op = gUi.synthSelectedOperator;
    const auto stage = gUi.synthEnvStage;
    gSynth.setOperatorEnvLevel(op, stage, gSynth.patch().op[op].levels[stage] + delta * 2);
    gUi.status = TextFormat("ENV OP%i L%i %02i.", static_cast<int>(op + 1), static_cast<int>(stage + 1), gSynth.patch().op[op].levels[stage]);
}

void nudgeSynthLfoRate(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    gSynth.patch().lfoRate = std::clamp(gSynth.patch().lfoRate + delta * 2, 0, 99);
    gUi.status = TextFormat("LFO RATE %02i.", gSynth.patch().lfoRate);
}

void nudgeSynthLfoDepth(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    gSynth.patch().lfoDepth = std::clamp(gSynth.patch().lfoDepth + delta * 2, 0, 99);
    gUi.status = TextFormat("LFO DEPTH %02i.", gSynth.patch().lfoDepth);
}

void nudgeSynthFeedback(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    gSynth.setFeedback(gSynth.patch().feedback + delta);
    gUi.status = TextFormat("FEEDBACK %i.", gSynth.patch().feedback);
}

void nudgeSynthGain(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    gSynth.setGain(gSynth.gain() + static_cast<float>(delta) * 0.03f);
    gUi.status = TextFormat("SYNTH LEVEL %.0f%%.", gSynth.gain() * 100.0f);
}

void stopPreview(TrackState& t) {
    t.previewPlaying.store(false);
    t.auditionMode = AuditionMode::None;
    t.auditionGateHeld = false;
}

void stopAllPreviews() {
    for (auto& t : gTracks) stopPreview(t);
}

void startMasterAudition(AuditionMode mode, int keyCode = 0, bool fromMouse = false) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& t = activeTrack();
    if (t.sample.empty() || mode == AuditionMode::None) return;

    stopAllPreviews();
    const std::size_t total = t.sample.frames();
    const std::size_t contextFrames = static_cast<std::size_t>(t.sample.sampleRate); // 1 second PRE/TAIL context.

    t.auditionMode = mode;
    t.auditionGateHeld = mode == AuditionMode::Gate || mode == AuditionMode::Loop;
    t.previewStart = t.masterStart;
    t.previewEnd = t.masterEnd;

    if (mode == AuditionMode::Pre) {
        if (t.masterStart == 0) {
            gUi.status = "PRE: no audio before MASTER START.";
            return;
        }
        t.previewStart = t.masterStart > contextFrames ? t.masterStart - contextFrames : 0;
        t.previewEnd = t.masterStart;
    } else if (mode == AuditionMode::Tail) {
        if (t.masterEnd >= total) {
            gUi.status = "TAIL: no audio after MASTER END.";
            return;
        }
        t.previewStart = t.masterEnd;
        t.previewEnd = std::min(total, t.masterEnd + contextFrames);
    }

    if (t.previewEnd <= t.previewStart) return;
    t.previewPosition = static_cast<double>(t.previewStart);
    t.previewPlaying.store(true);
    gUi.auditionKeyCode = keyCode;
    gUi.auditionFromMouse = fromMouse;
    gUi.status = std::string("MASTER AUDITION: ") + auditionModeLabel(mode) + ".";
}

void releaseMasterAuditionGateIfNeeded() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& t = activeTrack();
    if (!t.previewPlaying.load()) return;
    if (t.auditionMode != AuditionMode::Gate && t.auditionMode != AuditionMode::Loop) return;

    const bool released = gUi.auditionFromMouse
        ? IsMouseButtonReleased(MOUSE_BUTTON_LEFT)
        : (gUi.auditionKeyCode != 0 && IsKeyReleased(gUi.auditionKeyCode));
    if (released) {
        t.auditionGateHeld = false;
        gUi.auditionKeyCode = 0;
        gUi.auditionFromMouse = false;
    }
}

void togglePreview() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& t = activeTrack();
    if (t.sample.empty()) return;
    if (t.previewPlaying.load()) {
        stopPreview(t);
        gUi.status = "Preview stopped.";
    } else {
        startMasterAudition(AuditionMode::OneShot);
    }
}

std::size_t previewFrameSnapshot(const TrackState& t) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    if (t.sample.empty()) return 0;
    return std::min<std::size_t>(t.sample.frames(), static_cast<std::size_t>(t.previewPosition));
}

void showManualCaptureView(TrackState& t) {
    if (t.sample.empty()) return;
    t.viewStart = std::min(t.masterStart, t.sample.frames());
    t.viewEnd = std::clamp(t.masterEnd, t.viewStart + 1, t.sample.frames());
}

std::size_t manualExpectedKey(const TrackState& t) {
    if (!t.manualPunchStarted) return 0;
    return std::min<std::size_t>(t.manualNextKey, kMaxSlices);
}

void startManualRehearsal(TrackState& t, std::size_t keyIndex) {
    if (t.sample.empty() || !t.manualPunchStarted || t.manualMarkers.size() < 2 ||
        keyIndex >= t.manualNextKey || keyIndex >= t.manualMarkers.size() - 1) return;

    stopAllPreviews();
    const std::size_t start = std::clamp(t.manualMarkers[keyIndex], t.masterStart, t.masterEnd);
    if (start >= t.masterEnd) return;

    t.auditionMode = AuditionMode::OneShot;
    t.auditionGateHeld = false;
    t.previewStart = start;
    t.previewEnd = t.masterEnd;
    t.previewPosition = static_cast<double>(start);
    t.previewPlaying.store(true);
    t.manualCueKey = keyIndex;
    t.selectedSlice = std::min<std::size_t>(keyIndex, t.activeSlices > 0 ? t.activeSlices - 1 : 0);
    gUi.auditionKeyCode = 0;
    gUi.auditionFromMouse = false;
    showManualCaptureView(t);
}

void manualPunchKeyHit(std::size_t keyIndex) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& t = activeTrack();
    if (t.sample.empty() || keyIndex >= kMaxSlices) return;

    if (t.chopMode != ChopMode::Manual) {
        setChopMode(t, ChopMode::Manual);
        gUi.punchArmed = true;
    }

    // S01 is a deliberate 'start the pass' gesture. It resets the capture map
    // to MASTER START/END and always restarts playback at MASTER START.
    if (!t.manualPunchStarted) {
        if (keyIndex != 0) {
            gUi.status = "MAN REC: hit S01 first.";
            return;
        }
        t.manualMarkers = {t.masterStart, t.masterEnd};
        syncManualSlices(t);
        t.selectedSlice = 0;
        t.manualPunchStarted = true;
        t.manualNextKey = 1;
        t.manualCueKey = 0;
        showManualCaptureView(t);
        startMasterAudition(AuditionMode::OneShot);
        gUi.status = "MAN REC: S01 = MASTER START. Listening for S02.";
        return;
    }

    const std::size_t expectedKey = manualExpectedKey(t);

    // Any chop that already exists becomes a rehearsal/cue key while REC is
    // armed. It never changes the chop map: it simply restarts playback from
    // that chop so you can regain the groove before punching the next boundary.
    if (keyIndex < expectedKey) {
        startManualRehearsal(t, keyIndex);
        if (expectedKey >= kMaxSlices) {
            gUi.status = TextFormat("MAN REC: rehearse from S%02i. Chop map complete.",
                                    static_cast<int>(keyIndex + 1));
        } else {
            gUi.status = TextFormat("MAN REC: rehearse from S%02i. Next S%02i.",
                                    static_cast<int>(keyIndex + 1), static_cast<int>(expectedKey + 1));
        }
        return;
    }

    if (expectedKey >= kMaxSlices) {
        gUi.status = "MAN REC: 24 chops captured. Existing keys rehearse; SEL = undo.";
        return;
    }

    if (keyIndex != expectedKey) {
        gUi.status = TextFormat("MAN REC: next capture is S%02i. Earlier keys rehearse.",
                                static_cast<int>(expectedKey + 1));
        return;
    }

    if (!t.previewPlaying.load()) {
        gUi.status = TextFormat("MAN REC: playback stopped. Cue S01-S%02i, then punch S%02i.",
                                static_cast<int>(expectedKey), static_cast<int>(expectedKey + 1));
        return;
    }

    const std::size_t previousBoundary = t.manualMarkers.size() >= 2
        ? t.manualMarkers[t.manualMarkers.size() - 2]
        : t.masterStart;
    if (previousBoundary + 1 >= t.masterEnd) {
        gUi.status = "MAN REC: no room for another chop.";
        return;
    }

    const std::size_t frame = previewFrameSnapshot(t);
    if (frame <= previousBoundary || frame >= t.masterEnd) {
        gUi.status = TextFormat("MAN REC: wait for playhead, then hit S%02i.", static_cast<int>(expectedKey + 1));
        return;
    }

    t.manualMarkers.insert(t.manualMarkers.end() - 1, frame);
    syncManualSlices(t);
    t.selectedSlice = std::min<std::size_t>(keyIndex, t.activeSlices - 1);
    t.manualNextKey = keyIndex + 1;
    showManualCaptureView(t);

    const double seconds = static_cast<double>(frame) / std::max<uint32_t>(1, t.sample.sampleRate);
    if (t.manualNextKey >= kMaxSlices) {
        gUi.status = TextFormat("MAN REC: S24 @ %.2fs. Chop map complete.", seconds);
    } else {
        gUi.status = TextFormat("MAN REC: S%02i @ %.2fs. Next S%02i.",
                                static_cast<int>(keyIndex + 1), seconds, static_cast<int>(t.manualNextKey + 1));
    }
}

void undoLastManualMarker() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& t = activeTrack();
    if (t.chopMode != ChopMode::Manual) {
        gUi.status = "UNDO is available in MAN chop mode.";
        return;
    }

    if (t.manualMarkers.size() > 2) {
        t.manualMarkers.erase(t.manualMarkers.end() - 2);
        syncManualSlices(t);
        t.selectedSlice = t.activeSlices > 0 ? t.activeSlices - 1 : 0;
        t.manualPunchStarted = true;
        t.manualNextKey = t.activeSlices;
        if (t.manualCueKey >= t.manualNextKey)
            t.manualCueKey = t.manualNextKey > 0 ? t.manualNextKey - 1 : kMaxSlices;
        showManualCaptureView(t);
        gUi.status = TextFormat("MAN UNDO: boundary removed. Next S%02i.",
                                static_cast<int>(t.manualNextKey + 1));
        return;
    }

    if (t.manualPunchStarted) {
        t.manualPunchStarted = false;
        t.manualNextKey = 0;
        t.manualCueKey = kMaxSlices;
        t.selectedSlice = 0;
        showManualCaptureView(t);
        gUi.status = "MAN UNDO: start pass cleared. Hit S01 to begin.";
    } else {
        gUi.status = "MAN UNDO: nothing to remove.";
    }
}

void renderAudioChunk(float* output, unsigned int frames) {
    for (auto& bus : gMixerScratch) {
        if (bus.size() < frames) bus.resize(frames);
        std::fill(bus.begin(), bus.begin() + frames, 0.0f);
    }

    for (std::size_t track = 0; track < kTrackCount; ++track)
        gTracks[track].sampler.renderAdd(gMixerScratch[track].data(), frames, kOutputSampleRate);
    gDrums.sampler.renderAdd(gMixerScratch[4].data(), frames, kOutputSampleRate);
    gSynth.renderAdd(gMixerScratch[3].data(), frames);

    // Trim/master auditions belong to their source channel so they hear the
    // same filter/compressor/duck/send path as sequenced playback.
    for (std::size_t track = 0; track < kTrackCount; ++track) {
        auto& t = gTracks[track];
        if (t.sample.empty() || !t.previewPlaying.load()) continue;
        const double masterPitchRatio = std::pow(2.0, static_cast<double>(t.sampler.globalSemitones()) / 12.0);
        const double increment = (static_cast<double>(t.sample.sampleRate) / static_cast<double>(kOutputSampleRate)) * masterPitchRatio;
        auto* bus = gMixerScratch[track].data();
        for (unsigned int frame = 0; frame < frames; ++frame) {
            if ((t.auditionMode == AuditionMode::Gate || t.auditionMode == AuditionMode::Loop) && !t.auditionGateHeld) {
                stopPreview(t);
                break;
            }
            if (t.previewPosition >= static_cast<double>(t.previewEnd)) {
                if (t.auditionMode == AuditionMode::Loop && t.auditionGateHeld) {
                    t.previewPosition = static_cast<double>(t.previewStart);
                } else {
                    stopPreview(t);
                    break;
                }
            }
            if (!t.previewPlaying.load()) break;
            const auto i0 = std::min<std::size_t>(static_cast<std::size_t>(t.previewPosition), t.sample.frames() - 1);
            const auto i1 = std::min(i0 + 1, t.sample.frames() - 1);
            const float frac = static_cast<float>(t.previewPosition - static_cast<double>(i0));
            const float value = t.sample.mono[i0] + (t.sample.mono[i1] - t.sample.mono[i0]) * frac;
            bus[frame] += value * 0.75f * t.sampler.globalGain();
            t.previewPosition += increment;
        }
    }

    std::array<float*, fm1::MixerFx::kChannelCount> buses{};
    for (std::size_t channel = 0; channel < buses.size(); ++channel)
        buses[channel] = gMixerScratch[channel].data();
    gMixerFx.process(buses, output, frames, gSeq.engine.bpm());
}

void renderClickTrack(float* output, unsigned int frames) {
    constexpr double kTwoPi = 6.28318530717958647692;
    for (unsigned int frame = 0; frame < frames; ++frame) {
        if (gSeq.clickFramesRemaining == 0) break;
        const float progress = 1.0f - static_cast<float>(gSeq.clickFramesRemaining) /
            static_cast<float>(std::max(1U, gSeq.clickFramesTotal));
        const float envelope = std::exp(-7.5f * progress);
        output[frame] += static_cast<float>(std::sin(gSeq.clickPhase)) * gSeq.clickAmplitude * envelope;
        gSeq.clickPhase += kTwoPi * gSeq.clickFrequency / static_cast<double>(kOutputSampleRate);
        if (gSeq.clickPhase >= kTwoPi) gSeq.clickPhase -= kTwoPi;
        --gSeq.clickFramesRemaining;
    }
}

void audioCallback(void* bufferData, unsigned int frames) {
    auto* output = static_cast<float*>(bufferData);
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    std::fill(output, output + frames, 0.0f);

    unsigned int rendered = 0;
    while (rendered < frames) {
        unsigned int chunk = frames - rendered;

        const bool localArpClock = !gSeq.running && !gSeq.countInActive && gSynthPerf.localClockRunning &&
            gSynthPerf.config.mode() == fm1::SynthPlayMode::Arp;
        const double tickFrames = gSeq.engine.framesPerTick(kOutputSampleRate);
        if ((gSeq.running || localArpClock || gSeq.countInActive) && tickFrames > 0.0) {
            const double phase = gSeq.running ? gSeq.phaseFrames
                : (gSeq.countInActive ? gSeq.countInPhaseFrames : gSynthPerf.localPhaseFrames);
            const double remaining = std::max(0.0, tickFrames - phase);
            const auto framesToBoundary = static_cast<unsigned int>(std::max(1.0, std::ceil(remaining)));
            chunk = std::min(chunk, framesToBoundary);
        }

        renderAudioChunk(output + rendered, chunk);
        renderClickTrack(output + rendered, chunk);
        rendered += chunk;

        if (gSeq.running && tickFrames > 0.0) {
            gSeq.phaseFrames += chunk;
            while (gSeq.phaseFrames + 1e-9 >= tickFrames) {
                gSeq.phaseFrames -= tickFrames;
                ++gSeq.globalTick;
                triggerSequencerTick(gSeq.globalTick);
            }
        } else if (gSeq.countInActive && tickFrames > 0.0) {
            gSeq.countInPhaseFrames += chunk;
            while (gSeq.countInActive && gSeq.countInPhaseFrames + 1e-9 >= tickFrames) {
                gSeq.countInPhaseFrames -= tickFrames;
                ++gSeq.countInTick;
                if (gSeq.countInTick >= gSeq.workflow.countInTicks()) {
                    beginArmedTake();
                } else {
                    processClickTick(gSeq.countInTick, true);
                }
            }
        } else if (localArpClock && tickFrames > 0.0) {
            gSynthPerf.localPhaseFrames += chunk;
            while (gSynthPerf.localPhaseFrames + 1e-9 >= tickFrames) {
                gSynthPerf.localPhaseFrames -= tickFrames;
                ++gSynthPerf.localTick;
                processSynthArpTick(gSynthPerf.localTick);
            }
        }
    }

    for (unsigned int frame = 0; frame < frames; ++frame)
        output[frame] = std::clamp(output[frame] * gMasterVolume.load(), -1.0f, 1.0f);
}

void clearSampleTrack(std::size_t trackIndex) {
    if (trackIndex >= kTrackCount) return;
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& t = gTracks[trackIndex];
    stopPreview(t);
    t.sample = fm1::SampleBuffer{};
    t.sampler.setSample(&t.sample);
    t.activeSlices = 16;
    t.chopMode = ChopMode::Equal16;
    t.manualMarkers.clear();
    t.masterStart = 0;
    t.masterEnd = 0;
    t.selectedSlice = 0;
    t.viewStart = 0;
    t.viewEnd = 0;
    t.previewPosition = 0.0;
    t.previewStart = 0;
    t.previewEnd = 0;
    t.manualPunchStarted = false;
    t.manualNextKey = 0;
    t.manualCueKey = kMaxSlices;
    t.sourceName = "EMPTY";
    t.sourcePath.clear();
    for (std::size_t slice = 0; slice < kMaxSlices; ++slice) t.sampler.setSlice(slice, fm1::Slice{});
}

bool loadSampleIntoTrack(std::size_t trackIndex, const std::string& path, std::string* error = nullptr) {
    if (trackIndex >= kTrackCount) return false;
    try {
        auto loaded = loadWithRaylib(path);
        auto& t = gTracks[trackIndex];
        const auto frames = loaded.frames();
        std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
        t.sample = std::move(loaded);
        t.sampler.setSample(&t.sample);
        t.sampler.setMonophonic(t.mono);
        t.sampler.setGlobalSemitones(0.0f);
        t.sampler.setGlobalGain(1.0f);
        t.masterStart = 0;
        t.masterEnd = frames;
        t.selectedSlice = 0;
        t.manualMarkers.clear();
        t.manualPunchStarted = false;
        t.manualCueKey = kMaxSlices;
        t.manualNextKey = 0;
        stopPreview(t);
        t.previewPosition = 0.0;
        t.previewStart = 0;
        t.previewEnd = frames;
        t.viewStart = 0;
        t.viewEnd = frames;
        std::error_code ec;
        const auto absolute = std::filesystem::absolute(std::filesystem::path(path), ec);
        t.sourcePath = ec ? path : absolute.lexically_normal().string();
        t.sourceName = fileNameOnly(path);
        rebuildChops(t);
        if (error) error->clear();
        return true;
    } catch (const std::exception& e) {
        if (error) *error = e.what();
        return false;
    }
}

std::string loadSampleIntoActiveTrack(const std::string& path) {
    const auto trackIndex = gUi.activeTrack;
    std::string error;
    if (!loadSampleIntoTrack(trackIndex, path, &error))
        return std::string("Could not load audio: ") + error;

    auto& t = gTracks[trackIndex];
    gUi.mode = InstrumentMode::Sampler;
    gUi.homeSelection = InstrumentMode::Sampler;
    gUi.editStage = EditStage::Trim;
    gUi.page = ScreenPage::Edit;
    gUi.punchArmed = false;

    std::ostringstream message;
    message << "Loaded " << t.sourceName << " into SAMPLE " << trackLetter(trackIndex)
            << "  " << t.sample.sampleRate << "Hz  " << std::fixed << std::setprecision(2)
            << (t.sample.sampleRate == 0 ? 0.0 : static_cast<double>(t.sample.frames()) / t.sample.sampleRate) << "s";
    return message.str();
}

struct SavedSamplerTrack {
    std::string sourcePath;
    std::size_t activeSlices = 16;
    ChopMode chopMode = ChopMode::Equal16;
    std::vector<std::size_t> manualMarkers;
    std::size_t masterStart = 0;
    std::size_t masterEnd = 0;
    std::size_t selectedSlice = 0;
    bool mono = true;
    bool linkChops = true;
    float globalSemitones = 0.0f;
    float globalGain = 1.0f;
    std::array<fm1::Slice, kMaxSlices> slices{};
};

struct ProjectSnapshot {
    float masterVolume = 0.82f;
    std::size_t activeTrack = 0;
    int synthOctave = 0;
    RecordTimingMode recordTiming = RecordTimingMode::Quantized;
    bool clickEnabled = false;
    fm1::CountInBars countIn = fm1::CountInBars::Off;
    fm1::ClickDivision clickDivision = fm1::ClickDivision::Eighth;

    fm1::Sequencer sequencer{};
    fm1::DrumPattern drums{};

    std::size_t synthFactoryPatch = 0;
    fm1::FmSynth::Patch synthPatch{};
    float synthGain = 0.55f;
    bool synthMonophonic = false;
    fm1::SynthPlayMode synthPlayMode = fm1::SynthPlayMode::Poly;
    fm1::ChordType chordType = fm1::ChordType::Single;
    fm1::ArpPattern arpPattern = fm1::ArpPattern::Up;
    fm1::GridResolution arpGrid = fm1::GridResolution::Sixteenth;
    int arpGate = 75;
    std::array<std::int8_t, fm1::NoteSet::kMaxNotes> userIntervals{};
    std::size_t userIntervalCount = 0;

    std::array<fm1::ChannelFxSettings, fm1::MixerFx::kChannelCount> mixerChannels{};
    float masterCompressor = 0.0f;
    fm1::DelayMode delayMode = fm1::DelayMode::Eighth;
    float delayFeedback = 0.32f;
    float delayReturn = 0.62f;
    float lofiCharacter = 0.62f;
    float lofiReturn = 0.70f;
    float duckAttackMs = 10.0f;
    float duckReleaseMs = 120.0f;
    std::size_t duckSourcePad = 0;

    std::array<SavedSamplerTrack, kTrackCount> samplerTracks{};
    std::array<fm1::Slice, kDrumPadCount> drumSlices{};
    float drumGlobalGain = 0.90f;
    std::size_t selectedDrumPad = 0;
};

constexpr std::array<char, 8> kProjectMagic{'F','M','1','P','R','J','0','1'};
constexpr std::uint32_t kProjectFileVersion = 1;

template <typename T>
bool writeProjectValue(std::ostream& out, const T& value) {
    out.write(reinterpret_cast<const char*>(&value), static_cast<std::streamsize>(sizeof(T)));
    return static_cast<bool>(out);
}

template <typename T>
bool readProjectValue(std::istream& in, T& value) {
    in.read(reinterpret_cast<char*>(&value), static_cast<std::streamsize>(sizeof(T)));
    return static_cast<bool>(in);
}

bool writeProjectBool(std::ostream& out, bool value) {
    const std::uint8_t stored = value ? 1U : 0U;
    return writeProjectValue(out, stored);
}

bool readProjectBool(std::istream& in, bool& value) {
    std::uint8_t stored = 0;
    if (!readProjectValue(in, stored)) return false;
    value = stored != 0;
    return true;
}

bool writeProjectSize(std::ostream& out, std::size_t value) {
    return writeProjectValue(out, static_cast<std::uint64_t>(value));
}

bool readProjectSize(std::istream& in, std::size_t& value, std::uint64_t maximum = std::numeric_limits<std::uint64_t>::max()) {
    std::uint64_t stored = 0;
    if (!readProjectValue(in, stored) || stored > maximum) return false;
    value = static_cast<std::size_t>(stored);
    return true;
}

bool writeProjectString(std::ostream& out, const std::string& value) {
    if (value.size() > 65535U) return false;
    const auto length = static_cast<std::uint32_t>(value.size());
    if (!writeProjectValue(out, length)) return false;
    out.write(value.data(), static_cast<std::streamsize>(value.size()));
    return static_cast<bool>(out);
}

bool readProjectString(std::istream& in, std::string& value) {
    std::uint32_t length = 0;
    if (!readProjectValue(in, length) || length > 65535U) return false;
    value.assign(length, '\0');
    if (length > 0) in.read(value.data(), static_cast<std::streamsize>(length));
    return static_cast<bool>(in);
}

bool writeSlice(std::ostream& out, const fm1::Slice& slice) {
    return writeProjectSize(out, slice.startFrame) &&
           writeProjectSize(out, slice.endFrame) &&
           writeProjectValue(out, slice.gain) &&
           writeProjectValue(out, slice.semitones) &&
           writeProjectValue(out, static_cast<std::uint8_t>(slice.mode)) &&
           writeProjectValue(out, slice.chokeGroup);
}

bool readSlice(std::istream& in, fm1::Slice& slice) {
    std::uint8_t mode = 0;
    if (!readProjectSize(in, slice.startFrame) || !readProjectSize(in, slice.endFrame) ||
        !readProjectValue(in, slice.gain) || !readProjectValue(in, slice.semitones) ||
        !readProjectValue(in, mode) || !readProjectValue(in, slice.chokeGroup)) return false;
    if (mode > static_cast<std::uint8_t>(fm1::PlaybackMode::Loop)) return false;
    slice.mode = static_cast<fm1::PlaybackMode>(mode);
    return true;
}

bool writeStepEvent(std::ostream& out, const fm1::StepEvent& event) {
    if (!writeProjectBool(out, event.active) || !writeProjectValue(out, event.sliceIndex) ||
        !writeProjectValue(out, event.velocity) || !writeProjectValue(out, event.noteCount)) return false;
    for (auto note : event.notes) if (!writeProjectValue(out, note)) return false;
    return writeProjectValue(out, event.gatePercent) &&
           writeProjectValue(out, event.timingTicks) &&
           writeProjectValue(out, event.rawTick) &&
           writeProjectBool(out, event.freeTiming);
}

bool readStepEvent(std::istream& in, fm1::StepEvent& event) {
    if (!readProjectBool(in, event.active) || !readProjectValue(in, event.sliceIndex) ||
        !readProjectValue(in, event.velocity) || !readProjectValue(in, event.noteCount)) return false;
    if (event.noteCount > fm1::StepEvent::kMaxPolyNotes) return false;
    for (auto& note : event.notes) if (!readProjectValue(in, note)) return false;
    if (!readProjectValue(in, event.gatePercent) || !readProjectValue(in, event.timingTicks) ||
        !readProjectValue(in, event.rawTick) || !readProjectBool(in, event.freeTiming)) return false;
    event.gatePercent = static_cast<std::uint16_t>(std::clamp<int>(event.gatePercent,
        fm1::StepEvent::kMinGatePercent, fm1::StepEvent::kMaxGatePercent));
    return true;
}

bool writeSequencer(std::ostream& out, const fm1::Sequencer& sequencer) {
    if (!writeProjectValue(out, sequencer.bpm())) return false;
    for (std::size_t trackIndex = 0; trackIndex < fm1::Sequencer::kTrackCount; ++trackIndex) {
        const auto& track = sequencer.track(trackIndex);
        if (!writeProjectSize(out, track.length()) ||
            !writeProjectValue(out, static_cast<std::uint8_t>(track.grid())) ||
            !writeProjectValue(out, track.swing()) || !writeProjectBool(out, track.muted())) return false;
        for (std::size_t step = 0; step < fm1::SequenceTrack::kMaxSteps; ++step)
            if (!writeStepEvent(out, track.event(step))) return false;
    }
    const auto& tickLane = sequencer.synthTickLane();
    if (!writeProjectSize(out, tickLane.size())) return false;
    for (std::size_t i = 0; i < tickLane.size(); ++i) {
        const auto& event = tickLane.event(i);
        if (!writeProjectBool(out, event.active) || !writeProjectValue(out, event.tick) ||
            !writeProjectValue(out, event.unitTicks) || !writeProjectValue(out, event.gatePercent) ||
            !writeProjectValue(out, event.velocity) || !writeProjectValue(out, event.noteCount)) return false;
        for (auto note : event.notes) if (!writeProjectValue(out, note)) return false;
    }
    return true;
}

bool readSequencer(std::istream& in, fm1::Sequencer& sequencer) {
    float bpm = 90.0f;
    if (!readProjectValue(in, bpm)) return false;
    sequencer.setBpm(bpm);
    for (std::size_t trackIndex = 0; trackIndex < fm1::Sequencer::kTrackCount; ++trackIndex) {
        std::size_t length = 16;
        std::uint8_t grid = 0;
        float swing = 50.0f;
        bool muted = false;
        if (!readProjectSize(in, length, fm1::SequenceTrack::kMaxSteps) || !readProjectValue(in, grid) ||
            !readProjectValue(in, swing) || !readProjectBool(in, muted)) return false;
        if (grid >= static_cast<std::uint8_t>(fm1::GridResolution::Count) || length == 0) return false;
        auto& track = sequencer.track(trackIndex);
        track.clearAll();
        track.setLength(length);
        track.setGrid(static_cast<fm1::GridResolution>(grid));
        track.setSwing(swing);
        track.setMuted(muted);
        for (std::size_t step = 0; step < fm1::SequenceTrack::kMaxSteps; ++step) {
            fm1::StepEvent event{};
            if (!readStepEvent(in, event)) return false;
            if (!event.active) continue;
            if (event.noteCount > 0)
                track.setPolyEvent(step, event.notes, event.noteCount, event.velocity, event.gatePercent,
                                   event.timingTicks, event.freeTiming, event.rawTick);
            else {
                track.setEvent(step, event.sliceIndex, event.velocity, event.timingTicks, event.freeTiming, event.rawTick);
                track.setEventGatePercent(step, event.gatePercent);
            }
        }
    }
    auto& tickLane = sequencer.synthTickLane();
    tickLane.clearAll();
    std::size_t tickCount = 0;
    if (!readProjectSize(in, tickCount, fm1::TickNoteLane::kMaxEvents)) return false;
    for (std::size_t i = 0; i < tickCount; ++i) {
        fm1::TickNoteEvent event{};
        if (!readProjectBool(in, event.active) || !readProjectValue(in, event.tick) ||
            !readProjectValue(in, event.unitTicks) || !readProjectValue(in, event.gatePercent) ||
            !readProjectValue(in, event.velocity) || !readProjectValue(in, event.noteCount)) return false;
        if (event.noteCount > fm1::StepEvent::kMaxPolyNotes) return false;
        for (auto& note : event.notes) if (!readProjectValue(in, note)) return false;
        if (event.active && !tickLane.upsert(event.tick, event.unitTicks, event.notes, event.noteCount,
                                             event.velocity, event.gatePercent)) return false;
    }
    return true;
}

bool writeDrumPattern(std::ostream& out, const fm1::DrumPattern& drums) {
    if (!writeProjectSize(out, drums.bars())) return false;
    for (std::size_t pad = 0; pad < kDrumPadCount; ++pad) {
        const auto& lane = drums.lane(pad);
        if (!writeProjectValue(out, static_cast<std::uint8_t>(lane.grid())) ||
            !writeProjectValue(out, lane.swing()) || !writeProjectBool(out, lane.muted()) ||
            !writeProjectSize(out, lane.size())) return false;
        for (std::size_t i = 0; i < lane.size(); ++i) {
            const auto& event = lane.event(i);
            if (!writeProjectBool(out, event.active) || !writeProjectValue(out, event.tick) ||
                !writeProjectValue(out, event.velocity)) return false;
        }
    }
    return true;
}

bool readDrumPattern(std::istream& in, fm1::DrumPattern& drums) {
    std::size_t bars = 1;
    if (!readProjectSize(in, bars, fm1::DrumPattern::kMaxBars) || bars < fm1::DrumPattern::kMinBars) return false;
    drums.setBars(bars);
    drums.clearAll();
    const auto period = drums.patternTicks();
    for (std::size_t pad = 0; pad < kDrumPadCount; ++pad) {
        std::uint8_t grid = 0;
        float swing = 50.0f;
        bool muted = false;
        std::size_t count = 0;
        if (!readProjectValue(in, grid) || !readProjectValue(in, swing) || !readProjectBool(in, muted) ||
            !readProjectSize(in, count, fm1::DrumLane::kMaxEvents)) return false;
        if (grid >= static_cast<std::uint8_t>(fm1::GridResolution::Count)) return false;
        auto& lane = drums.lane(pad);
        lane.setGrid(static_cast<fm1::GridResolution>(grid));
        lane.setSwing(swing);
        lane.setMuted(muted);
        for (std::size_t i = 0; i < count; ++i) {
            bool active = false;
            std::uint16_t tick = 0;
            std::uint8_t velocity = 127;
            if (!readProjectBool(in, active) || !readProjectValue(in, tick) || !readProjectValue(in, velocity)) return false;
            if (active && !lane.upsertTick(tick, velocity, period)) return false;
        }
    }
    return true;
}

std::filesystem::path projectSlotPath() {
    const char* home = std::getenv("HOME");
    std::filesystem::path directory = home && *home
        ? std::filesystem::path(home) / "Documents" / "FM1 Projects"
        : std::filesystem::current_path() / "FM1 Projects";
    std::error_code ec;
    std::filesystem::create_directories(directory, ec);
    return directory / "FM1_Last_Project.fm1p";
}

ProjectSnapshot captureProjectSnapshot() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    ProjectSnapshot snapshot{};
    snapshot.masterVolume = gMasterVolume.load();
    snapshot.activeTrack = gUi.activeTrack;
    snapshot.synthOctave = gUi.synthOctave;
    snapshot.recordTiming = gSeq.recordMode;
    snapshot.clickEnabled = gSeq.clickEnabled;
    snapshot.countIn = gSeq.workflow.countInBars();
    snapshot.clickDivision = gSeq.workflow.clickDivision();
    snapshot.sequencer = gSeq.engine;
    snapshot.drums = gSeq.drums;

    snapshot.synthFactoryPatch = gSynth.factoryPatchIndex();
    snapshot.synthPatch = gSynth.patch();
    snapshot.synthGain = gSynth.gain();
    snapshot.synthMonophonic = gSynth.monophonic();
    snapshot.synthPlayMode = gSynthPerf.config.mode();
    snapshot.chordType = gSynthPerf.config.chordType();
    snapshot.arpPattern = gSynthPerf.config.arpPattern();
    snapshot.arpGrid = gSynthPerf.config.arpGrid();
    snapshot.arpGate = gSynthPerf.config.gatePercent();
    snapshot.userIntervals = gSynthPerf.config.userIntervals();
    snapshot.userIntervalCount = gSynthPerf.config.userIntervalCount();

    for (std::size_t c = 0; c < fm1::MixerFx::kChannelCount; ++c)
        snapshot.mixerChannels[c] = gMixerFx.channel(c);
    snapshot.masterCompressor = gMixerFx.masterCompressor();
    snapshot.delayMode = gMixerFx.delayMode();
    snapshot.delayFeedback = gMixerFx.delayFeedback();
    snapshot.delayReturn = gMixerFx.delayReturn();
    snapshot.lofiCharacter = gMixerFx.lofiCharacter();
    snapshot.lofiReturn = gMixerFx.lofiReturn();
    snapshot.duckAttackMs = gMixerFx.duckAttackMs();
    snapshot.duckReleaseMs = gMixerFx.duckReleaseMs();
    snapshot.duckSourcePad = gMixerFx.duckSourcePad();

    for (std::size_t trackIndex = 0; trackIndex < kTrackCount; ++trackIndex) {
        const auto& t = gTracks[trackIndex];
        auto& saved = snapshot.samplerTracks[trackIndex];
        saved.sourcePath = t.sourcePath;
        saved.activeSlices = t.activeSlices;
        saved.chopMode = t.chopMode;
        saved.manualMarkers = t.manualMarkers;
        saved.masterStart = t.masterStart;
        saved.masterEnd = t.masterEnd;
        saved.selectedSlice = t.selectedSlice;
        saved.mono = t.mono;
        saved.linkChops = t.linkChops;
        saved.globalSemitones = t.sampler.globalSemitones();
        saved.globalGain = t.sampler.globalGain();
        for (std::size_t slice = 0; slice < kMaxSlices; ++slice) saved.slices[slice] = t.sampler.slice(slice);
    }
    for (std::size_t pad = 0; pad < kDrumPadCount; ++pad) snapshot.drumSlices[pad] = gDrums.sampler.slice(pad);
    snapshot.drumGlobalGain = gDrums.sampler.globalGain();
    snapshot.selectedDrumPad = gDrums.selectedPad;
    return snapshot;
}

bool writeProjectSnapshot(const std::filesystem::path& path, const ProjectSnapshot& snapshot, std::string& error) {
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) { error = "could not open project file for writing"; return false; }
    out.write(kProjectMagic.data(), static_cast<std::streamsize>(kProjectMagic.size()));
    if (!writeProjectValue(out, kProjectFileVersion) ||
        !writeProjectValue(out, snapshot.masterVolume) || !writeProjectSize(out, snapshot.activeTrack) ||
        !writeProjectValue(out, snapshot.synthOctave) ||
        !writeProjectValue(out, static_cast<std::uint8_t>(snapshot.recordTiming)) ||
        !writeProjectBool(out, snapshot.clickEnabled) ||
        !writeProjectValue(out, static_cast<std::uint8_t>(snapshot.countIn)) ||
        !writeProjectValue(out, static_cast<std::uint8_t>(snapshot.clickDivision)) ||
        !writeSequencer(out, snapshot.sequencer) || !writeDrumPattern(out, snapshot.drums)) {
        error = "could not write sequencer state"; return false;
    }

    if (!writeProjectSize(out, snapshot.synthFactoryPatch) || !writeProjectString(out, snapshot.synthPatch.name) ||
        !writeProjectValue(out, snapshot.synthPatch.algorithm) || !writeProjectValue(out, snapshot.synthPatch.feedback) ||
        !writeProjectValue(out, snapshot.synthPatch.lfoRate) || !writeProjectValue(out, snapshot.synthPatch.lfoDepth) ||
        !writeProjectValue(out, snapshot.synthPatch.transpose)) { error = "could not write synth state"; return false; }
    for (const auto& op : snapshot.synthPatch.op) {
        if (!writeProjectValue(out, op.outputLevel) || !writeProjectValue(out, op.coarse) ||
            !writeProjectValue(out, op.fine) || !writeProjectValue(out, op.detune)) return false;
        for (auto rate : op.rates) if (!writeProjectValue(out, rate)) return false;
        for (auto level : op.levels) if (!writeProjectValue(out, level)) return false;
    }
    if (!writeProjectValue(out, snapshot.synthGain) || !writeProjectBool(out, snapshot.synthMonophonic) ||
        !writeProjectValue(out, static_cast<std::uint8_t>(snapshot.synthPlayMode)) ||
        !writeProjectValue(out, static_cast<std::uint8_t>(snapshot.chordType)) ||
        !writeProjectValue(out, static_cast<std::uint8_t>(snapshot.arpPattern)) ||
        !writeProjectValue(out, static_cast<std::uint8_t>(snapshot.arpGrid)) ||
        !writeProjectValue(out, snapshot.arpGate) || !writeProjectSize(out, snapshot.userIntervalCount)) return false;
    for (auto interval : snapshot.userIntervals) if (!writeProjectValue(out, interval)) return false;

    for (const auto& channel : snapshot.mixerChannels) {
        if (!writeProjectBool(out, channel.muted) || !writeProjectValue(out, channel.filter) ||
            !writeProjectValue(out, channel.compressor) || !writeProjectValue(out, channel.duck) ||
            !writeProjectValue(out, channel.delaySend) || !writeProjectValue(out, channel.lofiSend) ||
            !writeProjectValue(out, channel.fxSend3)) return false;
    }
    if (!writeProjectValue(out, snapshot.masterCompressor) ||
        !writeProjectValue(out, static_cast<std::uint8_t>(snapshot.delayMode)) ||
        !writeProjectValue(out, snapshot.delayFeedback) || !writeProjectValue(out, snapshot.delayReturn) ||
        !writeProjectValue(out, snapshot.lofiCharacter) || !writeProjectValue(out, snapshot.lofiReturn) ||
        !writeProjectValue(out, snapshot.duckAttackMs) || !writeProjectValue(out, snapshot.duckReleaseMs) ||
        !writeProjectSize(out, snapshot.duckSourcePad)) return false;

    for (const auto& saved : snapshot.samplerTracks) {
        if (!writeProjectString(out, saved.sourcePath) || !writeProjectSize(out, saved.activeSlices) ||
            !writeProjectValue(out, static_cast<std::int32_t>(saved.chopMode)) ||
            !writeProjectSize(out, saved.manualMarkers.size())) return false;
        for (auto marker : saved.manualMarkers) if (!writeProjectSize(out, marker)) return false;
        if (!writeProjectSize(out, saved.masterStart) || !writeProjectSize(out, saved.masterEnd) ||
            !writeProjectSize(out, saved.selectedSlice) || !writeProjectBool(out, saved.mono) ||
            !writeProjectBool(out, saved.linkChops) || !writeProjectValue(out, saved.globalSemitones) ||
            !writeProjectValue(out, saved.globalGain)) return false;
        for (const auto& slice : saved.slices) if (!writeSlice(out, slice)) return false;
    }
    for (const auto& slice : snapshot.drumSlices) if (!writeSlice(out, slice)) return false;
    if (!writeProjectValue(out, snapshot.drumGlobalGain) || !writeProjectSize(out, snapshot.selectedDrumPad)) return false;
    if (!out) { error = "project write failed"; return false; }
    return true;
}

bool readProjectSnapshot(const std::filesystem::path& path, ProjectSnapshot& snapshot, std::string& error) {
    std::ifstream in(path, std::ios::binary);
    if (!in) { error = "no saved project in the default slot"; return false; }
    std::array<char, 8> magic{};
    in.read(magic.data(), static_cast<std::streamsize>(magic.size()));
    std::uint32_t version = 0;
    if (!in || magic != kProjectMagic || !readProjectValue(in, version) || version != kProjectFileVersion) {
        error = "project file is not a compatible FM-1 v0.8 project"; return false;
    }
    std::uint8_t recordTiming = 0, countIn = 0, clickDivision = 0;
    if (!readProjectValue(in, snapshot.masterVolume) || !readProjectSize(in, snapshot.activeTrack, kTrackCount - 1) ||
        !readProjectValue(in, snapshot.synthOctave) || !readProjectValue(in, recordTiming) ||
        !readProjectBool(in, snapshot.clickEnabled) || !readProjectValue(in, countIn) ||
        !readProjectValue(in, clickDivision)) { error = "project header is truncated"; return false; }
    if (recordTiming > static_cast<std::uint8_t>(RecordTimingMode::CurrentStep) ||
        countIn >= static_cast<std::uint8_t>(fm1::CountInBars::Count) ||
        clickDivision >= static_cast<std::uint8_t>(fm1::ClickDivision::Count)) {
        error = "project header contains invalid control state"; return false;
    }
    snapshot.recordTiming = static_cast<RecordTimingMode>(recordTiming);
    snapshot.countIn = static_cast<fm1::CountInBars>(countIn);
    snapshot.clickDivision = static_cast<fm1::ClickDivision>(clickDivision);
    if (!readSequencer(in, snapshot.sequencer) || !readDrumPattern(in, snapshot.drums)) {
        error = "project sequencer data is invalid"; return false;
    }

    if (!readProjectSize(in, snapshot.synthFactoryPatch, fm1::FmSynth::kFactoryPatchCount - 1) ||
        !readProjectString(in, snapshot.synthPatch.name) || !readProjectValue(in, snapshot.synthPatch.algorithm) ||
        !readProjectValue(in, snapshot.synthPatch.feedback) || !readProjectValue(in, snapshot.synthPatch.lfoRate) ||
        !readProjectValue(in, snapshot.synthPatch.lfoDepth) || !readProjectValue(in, snapshot.synthPatch.transpose)) {
        error = "project synth data is invalid"; return false;
    }
    for (auto& op : snapshot.synthPatch.op) {
        if (!readProjectValue(in, op.outputLevel) || !readProjectValue(in, op.coarse) ||
            !readProjectValue(in, op.fine) || !readProjectValue(in, op.detune)) return false;
        for (auto& rate : op.rates) if (!readProjectValue(in, rate)) return false;
        for (auto& level : op.levels) if (!readProjectValue(in, level)) return false;
    }
    std::uint8_t playMode = 0, chordType = 0, arpPattern = 0, arpGrid = 0;
    if (!readProjectValue(in, snapshot.synthGain) || !readProjectBool(in, snapshot.synthMonophonic) ||
        !readProjectValue(in, playMode) || !readProjectValue(in, chordType) ||
        !readProjectValue(in, arpPattern) || !readProjectValue(in, arpGrid) ||
        !readProjectValue(in, snapshot.arpGate) ||
        !readProjectSize(in, snapshot.userIntervalCount, fm1::NoteSet::kMaxNotes)) return false;
    if (playMode >= static_cast<std::uint8_t>(fm1::SynthPlayMode::Count) ||
        chordType >= static_cast<std::uint8_t>(fm1::ChordType::Count) ||
        arpPattern >= static_cast<std::uint8_t>(fm1::ArpPattern::Count) ||
        arpGrid >= static_cast<std::uint8_t>(fm1::GridResolution::Count)) return false;
    snapshot.synthPlayMode = static_cast<fm1::SynthPlayMode>(playMode);
    snapshot.chordType = static_cast<fm1::ChordType>(chordType);
    snapshot.arpPattern = static_cast<fm1::ArpPattern>(arpPattern);
    snapshot.arpGrid = static_cast<fm1::GridResolution>(arpGrid);
    for (auto& interval : snapshot.userIntervals) if (!readProjectValue(in, interval)) return false;

    for (auto& channel : snapshot.mixerChannels) {
        if (!readProjectBool(in, channel.muted) || !readProjectValue(in, channel.filter) ||
            !readProjectValue(in, channel.compressor) || !readProjectValue(in, channel.duck) ||
            !readProjectValue(in, channel.delaySend) || !readProjectValue(in, channel.lofiSend) ||
            !readProjectValue(in, channel.fxSend3)) return false;
    }
    std::uint8_t delayMode = 0;
    if (!readProjectValue(in, snapshot.masterCompressor) || !readProjectValue(in, delayMode) ||
        !readProjectValue(in, snapshot.delayFeedback) || !readProjectValue(in, snapshot.delayReturn) ||
        !readProjectValue(in, snapshot.lofiCharacter) || !readProjectValue(in, snapshot.lofiReturn) ||
        !readProjectValue(in, snapshot.duckAttackMs) || !readProjectValue(in, snapshot.duckReleaseMs) ||
        !readProjectSize(in, snapshot.duckSourcePad, fm1::MixerFx::kDuckSourcePadCount - 1)) return false;
    if (delayMode >= static_cast<std::uint8_t>(fm1::DelayMode::Count)) return false;
    snapshot.delayMode = static_cast<fm1::DelayMode>(delayMode);

    for (auto& saved : snapshot.samplerTracks) {
        std::int32_t chopMode = 0;
        std::size_t markerCount = 0;
        if (!readProjectString(in, saved.sourcePath) || !readProjectSize(in, saved.activeSlices, kMaxSlices) ||
            !readProjectValue(in, chopMode) || !readProjectSize(in, markerCount, kMaxSlices + 1)) return false;
        if (saved.activeSlices == 0 || chopMode < static_cast<int>(ChopMode::Equal8) || chopMode > static_cast<int>(ChopMode::Manual)) return false;
        saved.chopMode = static_cast<ChopMode>(chopMode);
        saved.manualMarkers.resize(markerCount);
        for (auto& marker : saved.manualMarkers) if (!readProjectSize(in, marker)) return false;
        if (!readProjectSize(in, saved.masterStart) || !readProjectSize(in, saved.masterEnd) ||
            !readProjectSize(in, saved.selectedSlice, kMaxSlices - 1) || !readProjectBool(in, saved.mono) ||
            !readProjectBool(in, saved.linkChops) || !readProjectValue(in, saved.globalSemitones) ||
            !readProjectValue(in, saved.globalGain)) return false;
        for (auto& slice : saved.slices) if (!readSlice(in, slice)) return false;
    }
    for (auto& slice : snapshot.drumSlices) if (!readSlice(in, slice)) return false;
    if (!readProjectValue(in, snapshot.drumGlobalGain) ||
        !readProjectSize(in, snapshot.selectedDrumPad, kDrumPadCount - 1)) return false;
    if (!in) { error = "project file is truncated"; return false; }
    return true;
}

std::string saveProjectToDefaultSlot() {
    if (gSeq.recordingActive || gSeq.countInActive)
        return "SAVE: stop/cancel recording first so held phrases close cleanly.";
    const auto snapshot = captureProjectSnapshot();
    const auto path = projectSlotPath();
    std::string error;
    if (!writeProjectSnapshot(path, snapshot, error)) {
        if (error.empty()) error = "project write failed";
        return std::string("SAVE FAILED: ") + error + ".";
    }
    return std::string("PROJECT SAVED: ") + path.filename().string() + " (hold SAVE to load).";
}

std::string loadProjectFromDefaultSlot() {
    ProjectSnapshot snapshot{};
    std::string error;
    const auto path = projectSlotPath();
    if (!readProjectSnapshot(path, snapshot, error)) {
        if (error.empty()) error = "project read failed";
        return std::string("LOAD FAILED: ") + error + ".";
    }

    stopGlobalTransport(true);
    for (std::size_t trackIndex = 0; trackIndex < kTrackCount; ++trackIndex) clearSampleTrack(trackIndex);
    std::size_t missingSamples = 0;
    for (std::size_t trackIndex = 0; trackIndex < kTrackCount; ++trackIndex) {
        const auto& saved = snapshot.samplerTracks[trackIndex];
        if (saved.sourcePath.empty()) continue;
        std::string loadError;
        if (!loadSampleIntoTrack(trackIndex, saved.sourcePath, &loadError)) ++missingSamples;
    }

    {
        std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
        gMasterVolume.store(std::clamp(snapshot.masterVolume, 0.0f, 1.0f));
        gUi.activeTrack = std::min<std::size_t>(snapshot.activeTrack, kTrackCount - 1);
        gUi.synthOctave = std::clamp(snapshot.synthOctave, -2, 2);
        gSeq.recordMode = snapshot.recordTiming;
        gSeq.clickEnabled = snapshot.clickEnabled;
        gSeq.workflow.setCountInBars(snapshot.countIn);
        gSeq.workflow.setClickDivision(snapshot.clickDivision);
        gSeq.workflow.setRecordMode(fm1::SequenceRecordMode::Off);
        gSeq.engine = snapshot.sequencer;
        gSeq.drums = snapshot.drums;
        gSeq.editStep.fill(0);
        gSeq.drumEditStep.fill(0);
        gSeqUndo.valid = false;
        cancelAllSynthPhraseCaptures();

        gSynth.setFactoryPatch(snapshot.synthFactoryPatch);
        gSynth.patch() = snapshot.synthPatch;
        gSynth.setGain(snapshot.synthGain);
        gSynth.setMonophonic(snapshot.synthMonophonic);
        gSynthPerf.config.setMode(snapshot.synthPlayMode);
        gSynthPerf.config.setChordType(snapshot.chordType);
        gSynthPerf.config.setArpPattern(snapshot.arpPattern);
        gSynthPerf.config.setArpGrid(snapshot.arpGrid);
        gSynthPerf.config.setGatePercent(snapshot.arpGate);
        gSynthPerf.config.setUserIntervals(snapshot.userIntervals, snapshot.userIntervalCount);
        resetSynthPerformanceVoices(true);

        for (std::size_t c = 0; c < fm1::MixerFx::kChannelCount; ++c) gMixerFx.channel(c) = snapshot.mixerChannels[c];
        gMixerFx.setMasterCompressor(snapshot.masterCompressor);
        gMixerFx.setDelayMode(snapshot.delayMode);
        gMixerFx.setDelayFeedback(snapshot.delayFeedback);
        gMixerFx.setDelayReturn(snapshot.delayReturn);
        gMixerFx.setLofiCharacter(snapshot.lofiCharacter);
        gMixerFx.setLofiReturn(snapshot.lofiReturn);
        gMixerFx.setDuckAttackMs(snapshot.duckAttackMs);
        gMixerFx.setDuckReleaseMs(snapshot.duckReleaseMs);
        gMixerFx.setDuckSourcePad(snapshot.duckSourcePad);
        gMixerFx.reset();

        for (std::size_t trackIndex = 0; trackIndex < kTrackCount; ++trackIndex) {
            auto& t = gTracks[trackIndex];
            const auto& saved = snapshot.samplerTracks[trackIndex];
            if (!saved.sourcePath.empty()) {
                t.sourcePath = saved.sourcePath;
                t.sourceName = fileNameOnly(saved.sourcePath);
            }
            t.activeSlices = saved.activeSlices;
            t.chopMode = saved.chopMode;
            t.manualMarkers = saved.manualMarkers;
            t.masterStart = std::min(saved.masterStart, t.sample.frames());
            t.masterEnd = std::min(saved.masterEnd, t.sample.frames());
            if (!t.sample.empty() && t.masterEnd <= t.masterStart) t.masterEnd = t.sample.frames();
            t.selectedSlice = std::min(saved.selectedSlice, saved.activeSlices - 1);
            t.mono = saved.mono;
            t.linkChops = saved.linkChops;
            t.sampler.setMonophonic(t.mono);
            t.sampler.setGlobalSemitones(saved.globalSemitones);
            t.sampler.setGlobalGain(saved.globalGain);
            for (std::size_t sliceIndex = 0; sliceIndex < kMaxSlices; ++sliceIndex) {
                auto slice = saved.slices[sliceIndex];
                if (!t.sample.empty()) {
                    slice.startFrame = std::min(slice.startFrame, t.sample.frames());
                    slice.endFrame = std::min(slice.endFrame, t.sample.frames());
                } else {
                    slice = fm1::Slice{};
                }
                t.sampler.setSlice(sliceIndex, slice);
            }
            t.viewStart = 0;
            t.viewEnd = t.sample.frames();
            t.previewStart = t.masterStart;
            t.previewEnd = t.masterEnd;
            t.manualPunchStarted = false;
            t.manualNextKey = 0;
            t.manualCueKey = kMaxSlices;
        }
        if (gDrums.loaded) {
            for (std::size_t pad = 0; pad < kDrumPadCount; ++pad) {
                auto slice = snapshot.drumSlices[pad];
                slice.startFrame = std::min(slice.startFrame, gDrums.sampleBank.frames());
                slice.endFrame = std::min(slice.endFrame, gDrums.sampleBank.frames());
                gDrums.sampler.setSlice(pad, slice);
            }
            gDrums.sampler.setGlobalGain(snapshot.drumGlobalGain);
            gDrums.selectedPad = snapshot.selectedDrumPad;
        }

        gUi.mode = InstrumentMode::Sampler;
        gUi.homeSelection = InstrumentMode::Sampler;
        gUi.page = ScreenPage::Edit;
        gUi.editStage = EditStage::Trim;
        gUi.punchArmed = false;
        gUi.seqToolsOpen = false;
        gUi.fxQuickActive = false;
        gUi.drumPadMuteMode = false;
    }

    std::ostringstream message;
    message << "PROJECT LOADED: " << path.filename().string();
    if (missingSamples > 0) message << " - " << missingSamples << " sample source" << (missingSamples == 1 ? "" : "s") << " missing";
    message << ".";
    return message.str();
}

bool pointInCircle(Vector2 point, Vector2 centre, float radius) {
    const float dx = point.x - centre.x;
    const float dy = point.y - centre.y;
    return dx * dx + dy * dy <= radius * radius;
}

int knobDelta(Vector2 centre, float radius, float mouseWheel) {
    const Vector2 mouse = GetMousePosition();
    if (!pointInCircle(mouse, centre, radius + 5.0f)) return 0;
    if (mouseWheel > 0.0f) return 1;
    if (mouseWheel < 0.0f) return -1;
    if (IsMouseButtonPressed(MOUSE_BUTTON_LEFT)) return 1;
    if (IsMouseButtonPressed(MOUSE_BUTTON_RIGHT)) return -1;
    return 0;
}

bool buttonPressed(Rectangle r) {
    return CheckCollisionPointRec(GetMousePosition(), r) && IsMouseButtonPressed(MOUSE_BUTTON_LEFT);
}


ButtonGesture buttonGesture(Rectangle r, ButtonHoldState& state, double holdSeconds = 0.55) {
    if (IsMouseButtonPressed(MOUSE_BUTTON_LEFT) && CheckCollisionPointRec(GetMousePosition(), r)) {
        state.tracking = true;
        state.longFired = false;
        state.pressedAt = GetTime();
    }
    if (!state.tracking) return ButtonGesture::None;
    if (!state.longFired && IsMouseButtonDown(MOUSE_BUTTON_LEFT) && GetTime() - state.pressedAt >= holdSeconds) {
        state.longFired = true;
        return ButtonGesture::LongPress;
    }
    if (IsMouseButtonReleased(MOUSE_BUTTON_LEFT)) {
        const bool shortPress = !state.longFired;
        state = ButtonHoldState{};
        return shortPress ? ButtonGesture::ShortPress : ButtonGesture::None;
    }
    return ButtonGesture::None;
}

void drawButton(Rectangle r, const char* label, bool active = false, bool rec = false) {
    const bool hovered = CheckCollisionPointRec(GetMousePosition(), r);
    Color fill = active ? kButtonOrangeActive : kButtonOrange;
    if (rec && active) fill = Color{95, 28, 29, 255};
    if (hovered) fill = active ? Color{128, 45, 31, 255} : Color{188, 67, 43, 255};
    DrawRectangleRounded(r, 0.18f, 5, fill);
    DrawRectangleRoundedLinesEx(r, 0.18f, 5, 1.0f, Color{102, 39, 29, 255});
    const int fontSize = std::string(label).size() > 6 ? 9 : 12;
    const int textWidth = MeasureText(label, fontSize);
    DrawText(label, static_cast<int>(r.x + (r.width - textWidth) * 0.5f),
             static_cast<int>(r.y + (r.height - fontSize) * 0.5f - 1), fontSize, kCream);
}

void drawKnob(Vector2 centre, float radius, const char* label, float normalized = 0.5f, bool highlighted = false) {
    DrawCircleV(centre, radius + 3.0f, Color{92, 34, 25, 255});
    DrawCircleV(centre, radius, highlighted ? Color{39, 34, 29, 255} : Color{24, 24, 24, 255});
    DrawCircleLines(static_cast<int>(centre.x), static_cast<int>(centre.y), radius, Color{8, 8, 8, 255});
    const float angle = (-135.0f + std::clamp(normalized, 0.0f, 1.0f) * 270.0f) * DEG2RAD;
    const Vector2 p2{centre.x + std::cos(angle) * radius * 0.72f,
                     centre.y + std::sin(angle) * radius * 0.72f};
    DrawLineEx(centre, p2, 2.3f, kCream);
    const int fs = 12;
    const int tw = MeasureText(label, fs);
    DrawText(label, static_cast<int>(centre.x - tw * 0.5f), static_cast<int>(centre.y + radius + 7.0f), fs, kCream);
}

void drawGraffitiText(const char* textValue, Vector2 position, float fontSize, float reveal) {
    const Font font = GetFontDefault();
    const Vector2 size = MeasureTextEx(font, textValue, fontSize, 1.0f);
    const Rectangle clip{position.x - 16.0f, position.y - 18.0f,
                         std::max(0.0f, (size.x + 32.0f) * std::clamp(reveal, 0.0f, 1.0f)), size.y + 42.0f};
    BeginScissorMode(static_cast<int>(clip.x), static_cast<int>(clip.y),
                     static_cast<int>(clip.width), static_cast<int>(clip.height));
    for (int ox = -4; ox <= 4; ox += 2) {
        for (int oy = -4; oy <= 4; oy += 2) {
            if (ox == 0 && oy == 0) continue;
            DrawTextEx(font, textValue, Vector2{position.x + static_cast<float>(ox), position.y + static_cast<float>(oy)},
                       fontSize, 1.0f, Color{7, 7, 7, 255});
        }
    }
    DrawTextEx(font, textValue, position, fontSize, 1.0f, Color{244, 80, 29, 255});
    const int dotCount = 70;
    const float revealedWidth = size.x * std::clamp(reveal, 0.0f, 1.0f);
    for (int i = 0; i < dotCount; ++i) {
        const unsigned int seed = static_cast<unsigned int>(i * 1103515245U + 12345U);
        const float fx = static_cast<float>((seed >> 8U) % 1000U) / 1000.0f;
        const float fy = static_cast<float>((seed >> 18U) % 1000U) / 1000.0f;
        const float x = position.x - 10.0f + fx * (size.x + 20.0f);
        if (x > position.x + revealedWidth) continue;
        const float y = position.y - 12.0f + fy * (size.y + 30.0f);
        DrawCircleV(Vector2{x, y}, 0.8f + static_cast<float>(seed % 3U) * 0.55f, Color{244, 80, 29, 150});
    }
    EndScissorMode();
}


void drawRetroSynthText(const char* textValue, Vector2 position, float fontSize, bool selected = true) {
    const Font font = GetFontDefault();
    DrawTextEx(font, textValue, Vector2{position.x + 3.0f, position.y + 4.0f}, fontSize, 1.0f,
               selected ? Color{255, 57, 188, 180} : Color{101, 57, 116, 150});
    DrawTextEx(font, textValue, Vector2{position.x + 1.0f, position.y + 2.0f}, fontSize, 1.0f,
               selected ? kSynthPurple : Color{71, 64, 89, 180});
    DrawTextEx(font, textValue, position, fontSize, 1.0f,
               selected ? kSynthCyan : Color{108, 151, 161, 190});
}

void drawHomeScreen(Rectangle screen) {
    DrawRectangleRec(screen, Color{9, 12, 18, 255});
    DrawRectangleLinesEx(screen, 2.0f, Color{77, 67, 90, 255});
    DrawText("B-BOY EDITION", static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 7), 11, kCream);
    DrawText(TextFormat("%.0f BPM  %s", gSeq.engine.bpm(), gSeq.running ? "PLAY" : "STOP"),
             static_cast<int>(screen.x + screen.width - 82), static_cast<int>(screen.y + 7), 9,
             gSeq.running ? kMarker : kScreenDim);

    const float gap = 8.0f;
    const float boxW = (screen.width - 28.0f) * 0.5f;
    const float boxH = 84.0f;
    const float left = screen.x + 10.0f;
    const float top = screen.y + 34.0f;
    const std::array<Rectangle, 4> boxes = {
        Rectangle{left, top, boxW, boxH},
        Rectangle{left + boxW + gap, top, boxW, boxH},
        Rectangle{left, top + boxH + gap, boxW, boxH},
        Rectangle{left + boxW + gap, top + boxH + gap, boxW, boxH}
    };

    const bool samplerSelected = gUi.homeSelection == InstrumentMode::Sampler;
    const bool synthSelected = gUi.homeSelection == InstrumentMode::Synth;
    const bool drumSelected = gUi.homeSelection == InstrumentMode::Drum;
    const bool mixerSelected = gUi.homeSelection == InstrumentMode::Mixer;

    DrawRectangleRounded(boxes[0], 0.12f, 5, samplerSelected ? Color{41, 27, 21, 255} : Color{20, 22, 22, 255});
    DrawRectangleRoundedLinesEx(boxes[0], 0.12f, 5, samplerSelected ? 2.0f : 1.0f,
                                samplerSelected ? Color{244, 80, 29, 255} : Color{72, 73, 72, 255});
    drawGraffitiText("SAMPLER", Vector2{boxes[0].x + 11.0f, boxes[0].y + 13.0f}, 17.0f, 1.0f);
    DrawText("A/B/C  CHOP", static_cast<int>(boxes[0].x + 18), static_cast<int>(boxes[0].y + 61), 7,
             samplerSelected ? kCream : kScreenDim);

    DrawRectangleRounded(boxes[1], 0.12f, 5, synthSelected ? Color{15, 20, 42, 255} : Color{17, 20, 26, 255});
    DrawRectangleRoundedLinesEx(boxes[1], 0.12f, 5, synthSelected ? 2.0f : 1.0f,
                                synthSelected ? kSynthPink : Color{70, 73, 92, 255});
    drawRetroSynthText("SYNTH", Vector2{boxes[1].x + 29.0f, boxes[1].y + 12.0f}, 20.0f, synthSelected);
    DrawText("6-OP FM / ARP", static_cast<int>(boxes[1].x + 17), static_cast<int>(boxes[1].y + 61), 7,
             synthSelected ? kSynthCyan : kScreenDim);

    DrawRectangleRounded(boxes[2], 0.12f, 5, drumSelected ? Color{45, 32, 13, 255} : Color{24, 23, 19, 255});
    DrawRectangleRoundedLinesEx(boxes[2], 0.12f, 5, drumSelected ? 2.0f : 1.0f,
                                drumSelected ? kDrumGold : Color{82, 71, 51, 255});
    DrawText("DRUM", static_cast<int>(boxes[2].x + 35), static_cast<int>(boxes[2].y + 14), 22,
             drumSelected ? kDrumGold : Color{139, 118, 78, 255});
    for (int i = 0; i < 4; ++i)
        DrawCircleV(Vector2{boxes[2].x + 31.0f + i * 24.0f, boxes[2].y + 49.0f}, 5.0f,
                    drumSelected ? (i % 2 == 0 ? kDrumRed : kDrumGold) : Color{82, 67, 48, 255});
    DrawText("16 ONE-SHOTS", static_cast<int>(boxes[2].x + 19), static_cast<int>(boxes[2].y + 66), 7,
             drumSelected ? kCream : kScreenDim);

    DrawRectangleRounded(boxes[3], 0.12f, 5, mixerSelected ? Color{13, 31, 41, 255} : Color{19, 24, 28, 255});
    DrawRectangleRoundedLinesEx(boxes[3], 0.12f, 5, mixerSelected ? 2.0f : 1.0f,
                                mixerSelected ? kMixerBlue : Color{59, 77, 86, 255});
    DrawText("MIXER", static_cast<int>(boxes[3].x + 28), static_cast<int>(boxes[3].y + 10), 18,
             mixerSelected ? kMixerBlue : Color{95, 121, 132, 255});
    for (int i = 0; i < 5; ++i) {
        const float x = boxes[3].x + 22.0f + i * 20.0f;
        DrawLine(static_cast<int>(x), static_cast<int>(boxes[3].y + 36), static_cast<int>(x),
                 static_cast<int>(boxes[3].y + 62), mixerSelected ? Color{91, 147, 170, 255} : Color{55, 71, 78, 255});
        const float knobY = boxes[3].y + 41.0f + static_cast<float>((i * 7) % 17);
        DrawCircleV(Vector2{x, knobY}, 3.5f, mixerSelected ? kCream : Color{93, 98, 99, 255});
    }
    DrawText("A B C FM DR", static_cast<int>(boxes[3].x + 23), static_cast<int>(boxes[3].y + 68), 7,
             mixerSelected ? kCream : kScreenDim);

    DrawText("SELECT=CHOOSE   SEL=ENTER", static_cast<int>(screen.x + 19),
             static_cast<int>(screen.y + screen.height - 28), 8, kCream);
    DrawText("5 TRACKS / SHARED TRANSPORT", static_cast<int>(screen.x + 55),
             static_cast<int>(screen.y + screen.height - 14), 7, kScreenDim);
}

void drawSynthScreen(Rectangle screen, ScreenPage page) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    DrawRectangleRec(screen, Color{7, 10, 25, 255});
    DrawRectangleLinesEx(screen, 2.0f, kSynthPurple);

    // Lightweight outrun-style grid: procedural, so the hardware version does
    // not need a full-screen bitmap just to have personality.
    const float horizon = screen.y + 105.0f;
    DrawLine(static_cast<int>(screen.x + 4), static_cast<int>(horizon),
             static_cast<int>(screen.x + screen.width - 4), static_cast<int>(horizon), kSynthPink);
    for (int i = 1; i <= 5; ++i) {
        const float y = horizon + (screen.height - 112.0f) * static_cast<float>(i * i) / 25.0f;
        DrawLine(static_cast<int>(screen.x + 5), static_cast<int>(y),
                 static_cast<int>(screen.x + screen.width - 5), static_cast<int>(y), Color{63, 49, 109, 160});
    }
    for (int i = -4; i <= 4; ++i) {
        const float bottomX = screen.x + screen.width * 0.5f + static_cast<float>(i) * screen.width * 0.16f;
        DrawLine(static_cast<int>(screen.x + screen.width * 0.5f), static_cast<int>(horizon),
                 static_cast<int>(bottomX), static_cast<int>(screen.y + screen.height - 4), Color{42, 80, 124, 145});
    }

    drawRetroSynthText("SYNTH", Vector2{screen.x + 7.0f, screen.y + 5.0f}, 14.0f, true);
    DrawText(gSynth.patchName(), static_cast<int>(screen.x + 70), static_cast<int>(screen.y + 8), 10, kCream);
    DrawText(TextFormat("ALG %02i  FB%i", gSynth.patch().algorithm + 1, gSynth.patch().feedback),
             static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 28), 9, kSynthCyan);
    const char* performanceLabel = gSynthPerf.config.modeLabel();
    DrawText(TextFormat("%s  LV%.0f%%", performanceLabel, gSynth.gain() * 100.0f),
             static_cast<int>(screen.x + screen.width - 78), static_cast<int>(screen.y + 28), 8, kSynthPink);

    const float opY = screen.y + 47.0f;
    const float gap = 3.0f;
    const float opW = (screen.width - 16.0f - gap * 5.0f) / 6.0f;
    for (std::size_t op = 0; op < fm1::FmSynth::kOperatorCount; ++op) {
        const Rectangle r{screen.x + 8.0f + static_cast<float>(op) * (opW + gap), opY, opW, 43.0f};
        const bool selected = op == gUi.synthSelectedOperator;
        DrawRectangleRounded(r, 0.14f, 4, selected ? Color{38, 29, 73, 255} : Color{16, 22, 45, 235});
        DrawRectangleRoundedLinesEx(r, 0.14f, 4, selected ? 2.0f : 1.0f,
                                    selected ? kSynthPink : Color{58, 74, 107, 255});
        DrawText(TextFormat("%i", static_cast<int>(op + 1)), static_cast<int>(r.x + 4), static_cast<int>(r.y + 4),
                 9, selected ? kSynthCyan : kCream);
        const float level = static_cast<float>(gSynth.patch().op[op].outputLevel) / 99.0f;
        DrawRectangle(static_cast<int>(r.x + 5), static_cast<int>(r.y + 31), static_cast<int>((r.width - 10) * level), 5,
                      selected ? kSynthPink : kSynthBlue);
    }

    const auto& op = gSynth.patch().op[gUi.synthSelectedOperator];
    if (page == ScreenPage::Env) {
        DrawText(TextFormat("ENV  OP%i  STAGE %i", static_cast<int>(gUi.synthSelectedOperator + 1),
                            static_cast<int>(gUi.synthEnvStage + 1)),
                 static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 100), 10, kSynthCyan);
        for (std::size_t st = 0; st < 4; ++st) {
            const int y = static_cast<int>(screen.y + 119 + st * 17);
            const bool selected = st == gUi.synthEnvStage;
            DrawText(TextFormat("%i", static_cast<int>(st + 1)), static_cast<int>(screen.x + 8), y, 8,
                     selected ? kMarker : kCream);
            DrawText(TextFormat("R%02i", op.rates[st]), static_cast<int>(screen.x + 25), y, 8, kSynthPink);
            DrawText(TextFormat("L%02i", op.levels[st]), static_cast<int>(screen.x + 62), y, 8, kSynthCyan);
            DrawRectangle(static_cast<int>(screen.x + 101), y + 1, static_cast<int>(96.0f * op.levels[st] / 99.0f), 6,
                          selected ? kSynthPink : kSynthBlue);
        }
        DrawText("SELECT=STAGE  K1=RATE  K2=LEVEL  K3=OP", static_cast<int>(screen.x + 8),
                 static_cast<int>(screen.y + screen.height - 16), 7, kScreenDim);
    } else if (page == ScreenPage::Arp) {
        std::size_t held = 0;
        for (bool value : gSynthPerf.heldRoots) if (value) ++held;
        DrawText("SYNTH // PERFORMANCE", static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 102), 10, kSynthCyan);
        DrawText(TextFormat("MODE %-5s   CHORD %-6s", gSynthPerf.config.modeLabel(), gSynthPerf.config.chordLabel()),
                 static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 121), 10, kCream);
        DrawText(TextFormat("ARP %-4s   RATE %-5s   GATE %3i%%", gSynthPerf.config.arpPatternLabel(),
                            gSynthPerf.config.arpGridLabel(), gSynthPerf.config.gatePercent()),
                 static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 139), 9, kSynthPink);
        DrawText(TextFormat("HELD %02i   USER", static_cast<int>(held)), static_cast<int>(screen.x + 8),
                 static_cast<int>(screen.y + 157), 8, kSynthCyan);
        int x = static_cast<int>(screen.x + 81);
        for (std::size_t i = 0; i < gSynthPerf.config.userIntervalCount(); ++i) {
            const int interval = static_cast<int>(gSynthPerf.config.userIntervals()[i]);
            DrawText(TextFormat("%+i", interval), x, static_cast<int>(screen.y + 157), 8, kCream);
            x += 25;
        }
        DrawText("K1=MODE K2=CHORD K3=RATE K4=GATE  PRESETS=ARP PAT", static_cast<int>(screen.x + 8),
                 static_cast<int>(screen.y + screen.height - 27), 6, kScreenDim);
        DrawText("Hold 2-6 notes + SEL = capture USER chord", static_cast<int>(screen.x + 8),
                 static_cast<int>(screen.y + screen.height - 15), 6, kSynthCyan);
    } else if (page == ScreenPage::Lfo) {
        DrawText("LFO / GLOBAL MOTION", static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 103), 10, kSynthCyan);
        DrawText(TextFormat("RATE %02i   DEPTH %02i", gSynth.patch().lfoRate, gSynth.patch().lfoDepth),
                 static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 126), 11, kCream);
        DrawText(TextFormat("FEEDBACK %i   SYNTH LV %.0f%%", gSynth.patch().feedback, gSynth.gain() * 100.0f),
                 static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 148), 9, kSynthPink);
        DrawText("K1=RATE K2=DEPTH K3=FB K4=LEVEL", static_cast<int>(screen.x + 8),
                 static_cast<int>(screen.y + screen.height - 16), 7, kScreenDim);
    } else if (page == ScreenPage::Global) {
        DrawText("SYNTH GLOBAL", static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 105), 11, kSynthCyan);
        DrawText(TextFormat("VOICE MODE  %s", gSynth.monophonic() ? "MONO" : "POLY (12)"),
                 static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 130), 11, kCream);
        DrawText("OCT+ toggles MONO / POLY", static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 153), 9, kSynthPink);
        DrawText("DX7 BANK / SYSEX IMPORT RESERVED FOR NEXT PASS", static_cast<int>(screen.x + 8),
                 static_cast<int>(screen.y + screen.height - 16), 6, kScreenDim);
    } else {
        DrawText(TextFormat("OP%i  LV%02i  C%02i  F%02i  D%+i", static_cast<int>(gUi.synthSelectedOperator + 1),
                            op.outputLevel, op.coarse, op.fine, op.detune),
                 static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 111), 10, kCream);
        DrawText("PRESETS=PATCH  ALGORITHM=ROUTING", static_cast<int>(screen.x + 8),
                 static_cast<int>(screen.y + 137), 8, kSynthCyan);
        DrawText("SELECT=OP  K1=LEVEL K2=COARSE K3=FINE K4=DETUNE", static_cast<int>(screen.x + 8),
                 static_cast<int>(screen.y + 153), 7, kSynthPink);
        DrawText("ENV + LFO open original-style edit areas", static_cast<int>(screen.x + 8),
                 static_cast<int>(screen.y + screen.height - 16), 7, kScreenDim);
    }
}

void drawBootScreen(double elapsed, int screenWidth, int screenHeight) {
    ClearBackground(Color{8, 9, 9, 255});
    const char* base = "M-VAVE FM-1";
    const int baseSize = 38;
    const int baseWidth = MeasureText(base, baseSize);
    const int centreX = screenWidth / 2;
    const int centreY = screenHeight / 2;
    DrawText(base, centreX - baseWidth / 2, centreY - 76, baseSize, Color{224, 224, 221, 255});
    if (elapsed > 0.38) {
        const float reveal = static_cast<float>(std::clamp((elapsed - 0.38) / 0.88, 0.0, 1.0));
        const char* graffiti = "B-BOY EDITION";
        const float size = 46.0f;
        const Vector2 measured = MeasureTextEx(GetFontDefault(), graffiti, size, 1.0f);
        const Vector2 pos{static_cast<float>(centreX) - measured.x * 0.5f + 10.0f,
                          static_cast<float>(centreY) - 5.0f};
        drawGraffitiText(graffiti, pos, size, reveal);
        if (reveal < 1.0f) {
            const float sprayX = pos.x + measured.x * reveal;
            DrawCircleV(Vector2{sprayX + 8.0f, pos.y + measured.y * 0.50f}, 4.5f, Color{244, 80, 29, 180});
            DrawCircleV(Vector2{sprayX + 15.0f, pos.y + measured.y * 0.37f}, 2.0f, Color{244, 80, 29, 130});
        }
    }
}

void drawWaveform(Rectangle bounds, const TrackState& t,
                  const std::array<fm1::Slice, kMaxSlices>& slices, bool punchArmed) {
    DrawRectangleRec(bounds, kScreenBg);
    DrawRectangleLinesEx(bounds, 1.0f, Color{72, 105, 86, 255});
    if (t.sample.empty()) {
        DrawText("DROP AUDIO", static_cast<int>(bounds.x + 16), static_cast<int>(bounds.y + bounds.height * 0.40f),
                 22, kScreenGreen);
        DrawText("WAV  MP3  FLAC  OGG", static_cast<int>(bounds.x + 16), static_cast<int>(bounds.y + bounds.height * 0.58f),
                 12, kScreenDim);
        return;
    }

    std::size_t viewStart = t.viewStart;
    std::size_t viewEnd = std::min(t.viewEnd, t.sample.frames());
    if (viewEnd <= viewStart) { viewStart = 0; viewEnd = t.sample.frames(); }
    const std::size_t span = viewEnd - viewStart;

    // Dim material outside the master trim window.
    if (t.masterStart > viewStart) {
        const auto edge = std::min(t.masterStart, viewEnd);
        const float x = bounds.x + bounds.width * static_cast<float>(edge - viewStart) / static_cast<float>(span);
        DrawRectangleRec(Rectangle{bounds.x, bounds.y, std::max(0.0f, x - bounds.x), bounds.height}, Color{4, 6, 6, 125});
    }
    if (t.masterEnd < viewEnd) {
        const auto edge = std::max(t.masterEnd, viewStart);
        const float x = bounds.x + bounds.width * static_cast<float>(edge - viewStart) / static_cast<float>(span);
        DrawRectangleRec(Rectangle{x, bounds.y, std::max(0.0f, bounds.x + bounds.width - x), bounds.height}, Color{4, 6, 6, 125});
    }

    if (gUi.editStage == EditStage::Chop && t.selectedSlice < t.activeSlices && slices[t.selectedSlice].valid()) {
        const auto s = slices[t.selectedSlice];
        const auto s0 = std::max(s.startFrame, viewStart);
        const auto s1 = std::min(s.endFrame, viewEnd);
        if (s1 > s0) {
            const float x0 = bounds.x + bounds.width * static_cast<float>(s0 - viewStart) / static_cast<float>(span);
            const float x1 = bounds.x + bounds.width * static_cast<float>(s1 - viewStart) / static_cast<float>(span);
            DrawRectangle(static_cast<int>(x0), static_cast<int>(bounds.y), std::max(1, static_cast<int>(x1 - x0)),
                          static_cast<int>(bounds.height), Color{93, 73, 24, 105});
        }
    }

    const int columns = std::max(1, static_cast<int>(bounds.width));
    const float centreY = bounds.y + bounds.height * 0.5f;
    const float amplitudeScale = bounds.height * 0.43f;
    for (int x = 0; x < columns; ++x) {
        const std::size_t start = viewStart + static_cast<std::size_t>((static_cast<double>(x) / columns) * span);
        const std::size_t end = std::min(viewEnd, viewStart + static_cast<std::size_t>((static_cast<double>(x + 1) / columns) * span) + 1);
        float peak = 0.0f;
        for (std::size_t i = start; i < end; ++i) peak = std::max(peak, std::abs(t.sample.mono[i]));
        DrawLine(static_cast<int>(bounds.x) + x, static_cast<int>(centreY - peak * amplitudeScale),
                 static_cast<int>(bounds.x) + x, static_cast<int>(centreY + peak * amplitudeScale), kScreenGreen);
    }

    auto drawFrameLine = [&](std::size_t frame, Color color, float thick = 1.0f) {
        if (frame < viewStart || frame > viewEnd) return;
        const float x = bounds.x + bounds.width * static_cast<float>(frame - viewStart) / static_cast<float>(span);
        DrawLineEx(Vector2{x, bounds.y}, Vector2{x, bounds.y + bounds.height}, thick, color);
    };

    drawFrameLine(t.masterStart, Color{246, 113, 63, 255}, 2.0f);
    drawFrameLine(t.masterEnd, Color{246, 113, 63, 255}, 2.0f);

    // Always show the chop map, even while MASTER TRIM is selected. During a
    // manual capture pass, internal boundaries are promoted and labelled so
    // you can see the map being built in real time.
    for (std::size_t i = 0; i < t.activeSlices; ++i) {
        if (!slices[i].valid()) continue;
        const bool selected = gUi.editStage == EditStage::Chop && i == t.selectedSlice;
        const bool manualCapture = punchArmed && t.chopMode == ChopMode::Manual;
        const Color marker = manualCapture ? kMarker
                                           : (selected ? kMarker
                                                       : (gUi.editStage == EditStage::Chop
                                                              ? Color{93, 145, 112, 225}
                                                              : Color{76, 116, 94, 170}));
        drawFrameLine(slices[i].startFrame, marker, (manualCapture || selected) ? 2.0f : 1.0f);
    }
    if (gUi.editStage == EditStage::Chop && t.selectedSlice < t.activeSlices && slices[t.selectedSlice].valid())
        drawFrameLine(slices[t.selectedSlice].endFrame, kMarker, 2.0f);

    if (punchArmed && t.chopMode == ChopMode::Manual && t.manualMarkers.size() > 2) {
        for (std::size_t markerIndex = 1; markerIndex + 1 < t.manualMarkers.size(); ++markerIndex) {
            const std::size_t frame = t.manualMarkers[markerIndex];
            if (frame < viewStart || frame > viewEnd) continue;
            const float x = bounds.x + bounds.width * static_cast<float>(frame - viewStart) / static_cast<float>(span);
            const char* label = TextFormat("S%02i", static_cast<int>(markerIndex + 1));
            DrawText(label, static_cast<int>(x + 3.0f), static_cast<int>(bounds.y + 3.0f), 8, kMarker);
        }
    }

    if (punchArmed && t.chopMode == ChopMode::Manual && t.manualPunchStarted &&
        t.manualCueKey < t.manualNextKey && t.manualCueKey < t.manualMarkers.size() - 1) {
        const std::size_t cueFrame = t.manualMarkers[t.manualCueKey];
        if (cueFrame >= viewStart && cueFrame <= viewEnd) {
            drawFrameLine(cueFrame, kCream, 2.5f);
            const float x = bounds.x + bounds.width * static_cast<float>(cueFrame - viewStart) / static_cast<float>(span);
            DrawText("CUE", static_cast<int>(x + 3.0f), static_cast<int>(bounds.y + bounds.height - 12.0f), 8, kCream);
        }
    }

    const std::size_t preview = previewFrameSnapshot(t);
    if (t.previewPlaying.load() && preview >= viewStart && preview <= viewEnd) {
        const Color playhead = punchArmed ? Color{239, 80, 67, 255} : Color{230, 232, 225, 220};
        drawFrameLine(preview, playhead, punchArmed ? 3.0f : 2.0f);
        if (punchArmed) {
            const float x = bounds.x + bounds.width * static_cast<float>(preview - viewStart) / static_cast<float>(span);
            DrawCircleV(Vector2{x, bounds.y + 5.0f}, 3.5f, playhead);
        }
    }
}

struct PianoKeyVisual {
    std::size_t index = 0;
    Rectangle rect{};
    bool upper = false;
    int upperOrdinal = -1;
};

std::vector<PianoKeyVisual> buildPianoKeys(Rectangle bounds) {
    const std::array<int, 7> naturalPcs{0, 2, 4, 5, 7, 9, 11};
    auto isNatural = [&](int midi) {
        const int pc = midi % 12;
        return std::find(naturalPcs.begin(), naturalPcs.end(), pc) != naturalPcs.end();
    };
    constexpr int lowerCount = 16;
    const float lowerStep = bounds.width / static_cast<float>(lowerCount);
    const float lowerWidth = lowerStep * 0.78f;
    const float lowerHeight = bounds.height * 0.47f;
    const float lowerY = bounds.y + bounds.height * 0.48f;
    const float upperWidth = lowerStep * 0.68f;
    const float upperHeight = bounds.height * 0.30f;
    const float upperY = bounds.y + bounds.height * 0.05f;

    std::vector<PianoKeyVisual> keys;
    keys.reserve(27);
    int naturalOrdinal = 0;
    int upperOrdinal = 0;
    for (int i = 0; i < 27; ++i) {
        const int midi = 53 + i;
        if (isNatural(midi)) {
            const float cx = bounds.x + (naturalOrdinal + 0.5f) * lowerStep;
            keys.push_back(PianoKeyVisual{static_cast<std::size_t>(i),
                Rectangle{cx - lowerWidth * 0.5f, lowerY, lowerWidth, lowerHeight}, false, -1});
            ++naturalOrdinal;
        } else {
            const float cx = bounds.x + static_cast<float>(naturalOrdinal) * lowerStep;
            keys.push_back(PianoKeyVisual{static_cast<std::size_t>(i),
                Rectangle{cx - upperWidth * 0.5f, upperY, upperWidth, upperHeight}, true, upperOrdinal++});
        }
    }
    return keys;
}

bool handlePianoMouse(const std::vector<PianoKeyVisual>& keys, std::size_t& pressedIndex) {
    if (!IsMouseButtonPressed(MOUSE_BUTTON_LEFT)) return false;
    const Vector2 mouse = GetMousePosition();
    for (const auto& key : keys) {
        if (CheckCollisionPointRec(mouse, key.rect)) { pressedIndex = key.index; return true; }
    }
    return false;
}

void drawPiano(const std::vector<PianoKeyVisual>& keys, const TrackState& t) {
    if (gUi.page == ScreenPage::Home) {
        for (const auto& key : keys) {
            DrawRectangleRounded(key.rect, 0.46f, 10, key.upper ? Color{77, 55, 45, 255} : Color{104, 67, 51, 255});
            DrawRectangleRoundedLinesEx(key.rect, 0.46f, 10, 1.0f, Color{82, 45, 34, 255});
        }
        DrawText("HOME - KEYBED SAFE / INACTIVE", static_cast<int>(keys.front().rect.x),
                 static_cast<int>(keys.back().rect.y + keys.back().rect.height + 18.0f), 9, kCream);
        return;
    }

    if (gUi.mode == InstrumentMode::Mixer) {
        for (const auto& key : keys) {
            const int channel = mixerMuteChannelForKey(key.index);
            const bool assigned = channel >= 0 && !key.upper;
            const bool muted = assigned && gMixerFx.channel(static_cast<std::size_t>(channel)).muted;
            Color fill = key.upper ? Color{91, 62, 48, 255} : Color{119, 72, 51, 255};
            Color outline = Color{91, 48, 34, 255};
            if (assigned) {
                fill = muted ? Color{57, 45, 41, 255} : Color{62, 90, 103, 255};
                outline = muted ? kDrumRed : kMixerBlue;
            }
            DrawRectangleRounded(key.rect, 0.46f, 10, fill);
            DrawRectangleRoundedLinesEx(key.rect, 0.46f, 10, assigned ? 2.0f : 1.0f, outline);
            if (assigned) {
                const char* label = kMixerChannelLabels[static_cast<std::size_t>(channel)];
                DrawText(label, static_cast<int>(key.rect.x + 5.0f),
                         static_cast<int>(key.rect.y + key.rect.height - 15.0f), 9, muted ? kDrumRed : kCream);
                if (muted) DrawText("M", static_cast<int>(key.rect.x + key.rect.width - 12.0f),
                                    static_cast<int>(key.rect.y + 5.0f), 9, kDrumRed);
            }
        }
        DrawText("MIXER MUTES - FIRST 5 WHITE KEYS: A B C FM DR", static_cast<int>(keys.front().rect.x),
                 static_cast<int>(keys.back().rect.y + keys.back().rect.height + 18.0f), 9, kCream);
        return;
    }

    if (gUi.mode == InstrumentMode::Sampler && gUi.page != ScreenPage::Edit && gUi.page != ScreenPage::Seq) {
        for (const auto& key : keys) {
            DrawRectangleRounded(key.rect, 0.46f, 10, key.upper ? Color{77, 55, 45, 255} : Color{104, 67, 51, 255});
            DrawRectangleRoundedLinesEx(key.rect, 0.46f, 10, 1.0f, Color{82, 45, 34, 255});
        }
        DrawText("SAMPLER UTILITY PAGE - KEYBED SAFE / INACTIVE", static_cast<int>(keys.front().rect.x),
                 static_cast<int>(keys.back().rect.y + keys.back().rect.height + 18.0f), 9, kCream);
        return;
    }

    if (gUi.mode == InstrumentMode::Drum) {
        const bool muteSurface = gUi.page == ScreenPage::Drum && gUi.drumPadMuteMode;
        for (const auto& key : keys) {
            const bool assigned = key.index < kDrumPadCount;
            const bool selected = assigned && key.index == gDrums.selectedPad;
            const bool muted = assigned && gSeq.drums.lane(key.index).muted();
            Color fill = assigned ? (key.upper ? Color{113, 62, 34, 255} : Color{142, 76, 37, 255})
                                  : (key.upper ? Color{76, 49, 38, 255} : Color{91, 55, 43, 255});
            Color outline = selected ? kDrumGold : Color{121, 57, 31, 255};
            if (muteSurface && assigned) {
                fill = muted ? Color{55, 39, 34, 255} : Color{78, 73, 35, 255};
                outline = muted ? kDrumRed : kDrumGold;
            } else if (selected) {
                fill = Color{85, 57, 24, 255};
            }
            DrawRectangleRounded(key.rect, 0.46f, 10, fill);
            DrawRectangleRoundedLinesEx(key.rect, 0.46f, 10,
                                        (selected || (muteSurface && assigned)) ? 2.0f : 1.0f, outline);
            if (assigned) {
                const char* label = TextFormat("%02i", static_cast<int>(key.index + 1));
                DrawText(label, static_cast<int>(key.rect.x + 4.0f),
                         static_cast<int>(key.rect.y + key.rect.height - 13.0f), 9,
                         (muteSurface && muted) ? kDrumRed : (selected ? kDrumGold : kCream));
                if (muted) DrawText("M", static_cast<int>(key.rect.x + key.rect.width - 12.0f),
                                    static_cast<int>(key.rect.y + 5.0f), 9, kDrumRed);
            }
        }
        const char* drumKeybedLabel = gUi.page == ScreenPage::Seq ? "SEQ DR - KEY = PAD LANE"
            : (muteSurface ? "DRUM PAD MUTES 01-16 - TOGGLE" : "DRUM PADS 01-16");
        DrawText(drumKeybedLabel, static_cast<int>(keys.back().rect.x - 170.0f),
                 static_cast<int>(keys.back().rect.y + keys.back().rect.height + 18.0f), 10,
                 muteSurface ? kDrumGold : kCream);
        return;
    }

    static constexpr std::array<const char*, 11> upperLabels = {
        "OP1", "OP2", "OP3", "OP4", "OP5", "OP6", "PIT", "GLO", "MONO", "POLY", ""
    };

    int seqAssignedSlice = -1;
    const bool manualCapture = gUi.page != ScreenPage::Seq && gUi.editStage == EditStage::Chop &&
                               gUi.punchArmed && t.chopMode == ChopMode::Manual;
    const std::size_t manualExpected = manualCapture ? manualExpectedKey(t) : kMaxSlices;
    if (gUi.page == ScreenPage::Seq) {
        std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
        const auto seqIndex = activeSequencerTrackIndex();
        const auto& sequence = gSeq.engine.track(seqIndex);
        const std::size_t step = std::min(gSeq.editStep[seqIndex], sequence.length() - 1);
        const auto& event = sequence.event(step);
        if (event.active) seqAssignedSlice = static_cast<int>(event.sliceIndex);
    }

    for (const auto& key : keys) {
        if (!key.upper) continue;
        const float ledY = key.rect.y + key.rect.height + 10.0f;
        bool selected = false;
        if (gUi.mode == InstrumentMode::Synth) {
            selected = gUi.page == ScreenPage::Seq && key.index < kMaxSlices && static_cast<int>(key.index) == seqAssignedSlice;
        } else if (key.index < kMaxSlices) {
            if (gUi.page == ScreenPage::Seq) selected = static_cast<int>(key.index) == seqAssignedSlice;
            else if (manualCapture) selected = key.index <= manualExpected;
            else selected = key.index == t.selectedSlice && key.index < t.activeSlices;
        } else selected = (key.index - kMaxSlices) == gUi.activeTrack;
        const bool expectedManualKey = manualCapture && key.index < kMaxSlices && key.index == manualExpected;
        DrawCircleV(Vector2{key.rect.x + key.rect.width * 0.5f, ledY}, expectedManualKey ? 4.0f : 2.8f,
                    expectedManualKey ? Color{239, 80, 67, 255} : (selected ? kMarker : Color{87, 31, 24, 255}));
        if (key.upperOrdinal >= 0 && key.upperOrdinal < static_cast<int>(upperLabels.size())) {
            const char* label = upperLabels[static_cast<std::size_t>(key.upperOrdinal)];
            if (label[0] != '\0') {
                const int fs = 9;
                DrawText(label, static_cast<int>(key.rect.x + (key.rect.width - MeasureText(label, fs)) * 0.5f),
                         static_cast<int>(key.rect.y - 13.0f), fs, kCream);
            }
        }
    }

    for (const auto& key : keys) {
        const bool synthKeybed = gUi.mode == InstrumentMode::Synth;
        const bool trackKey = !synthKeybed && key.index >= kMaxSlices;
        const bool sliceAssigned = synthKeybed ? key.index < 27 : (!trackKey && key.index < t.activeSlices);
        const bool trimContext = !synthKeybed && gUi.page != ScreenPage::Seq && gUi.editStage == EditStage::Trim;
        const int auditionOrdinal = trimContext && !trackKey ? masterAuditionOrdinal(key.index) : -1;
        const AuditionMode keyAuditionMode = auditionModeForOrdinal(auditionOrdinal);
        const bool auditionActive = auditionOrdinal >= 0 && t.previewPlaying.load() && t.auditionMode == keyAuditionMode;
        const bool capturedManualKey = manualCapture && !trackKey && t.manualPunchStarted && key.index < t.manualNextKey;
        const bool expectedManualKey = manualCapture && !trackKey && key.index == manualExpected;
        const bool cueManualKey = manualCapture && !trackKey && t.manualPunchStarted &&
                                  key.index == t.manualCueKey && key.index < t.manualNextKey;
        const bool selected = trackKey ? (key.index - kMaxSlices) == gUi.activeTrack
                                       : (gUi.page == ScreenPage::Seq
                                              ? static_cast<int>(key.index) == seqAssignedSlice
                                              : (manualCapture ? (capturedManualKey || expectedManualKey)
                                                               : (gUi.editStage == EditStage::Trim ? auditionActive
                                                                                                   : (key.index == t.selectedSlice && sliceAssigned))));
        Color fill = synthKeybed ? (key.upper ? Color{31, 38, 82, 255} : Color{24, 31, 68, 255})
                                 : (key.upper ? Color{148, 52, 34, 255} : Color{161, 57, 35, 255});
        if (!sliceAssigned && !trackKey) fill = synthKeybed ? Color{18, 23, 45, 255} : Color{130, 48, 34, 255};
        if (capturedManualKey) fill = Color{72, 51, 31, 255};
        if (cueManualKey) fill = Color{91, 78, 62, 255};
        if (expectedManualKey) fill = Color{187, 69, 42, 255};
        if (trackKey) fill = selected ? Color{58, 44, 35, 255} : Color{83, 46, 37, 255};
        if (selected && !trackKey && !expectedManualKey && !cueManualKey)
            fill = synthKeybed ? Color{50, 34, 92, 255} : Color{72, 51, 31, 255};

        DrawRectangleRounded(key.rect, 0.46f, 10, fill);
        DrawRectangleRoundedLinesEx(key.rect, 0.46f, 10, expectedManualKey ? 3.0f : (cueManualKey ? 2.5f : (selected ? 2.0f : 1.0f)),
                                    expectedManualKey ? Color{239, 80, 67, 255}
                                                      : (cueManualKey ? kCream : (selected ? (synthKeybed ? kSynthPink : kMarker)
                                                                                         : (synthKeybed ? Color{65, 91, 139, 255} : Color{111, 40, 29, 255}))));
        Rectangle stripe{key.rect.x + key.rect.width * 0.47f, key.rect.y + key.rect.height * 0.23f,
                         std::max(2.0f, key.rect.width * 0.07f), key.rect.height * 0.45f};
        DrawRectangleRounded(stripe, 0.8f, 4, trackKey ? Color{236, 218, 196, 185}
                                                       : (synthKeybed ? (sliceAssigned ? kSynthCyan : Color{70, 103, 124, 160})
                                                                      : (sliceAssigned ? Color{229, 190, 166, 210} : Color{174, 112, 91, 160})));

        const int fs = 9;
        if (trackKey) {
            const std::size_t ti = key.index - kMaxSlices;
            const char* label = trackLetter(ti);
            DrawText(label, static_cast<int>(key.rect.x + 5.0f), static_cast<int>(key.rect.y + key.rect.height - 14.0f),
                     11, selected ? kMarker : kCream);
        } else if (auditionOrdinal >= 0) {
            const char* label = kMasterAuditionLabels[static_cast<std::size_t>(auditionOrdinal)];
            const int auditionFs = std::string(label).size() > 4 ? 7 : 8;
            DrawText(label, static_cast<int>(key.rect.x + (key.rect.width - MeasureText(label, auditionFs)) * 0.5f),
                     static_cast<int>(key.rect.y + key.rect.height - 13.0f), auditionFs,
                     Color{255, 230, 207, 235});
        } else {
            const char* label = synthKeybed ? fm1::FmSynth::noteName(53 + static_cast<int>(key.index))
                                            : TextFormat("%02i", static_cast<int>(key.index + 1));
            DrawText(label, static_cast<int>(key.rect.x + 4.0f), static_cast<int>(key.rect.y + key.rect.height - 13.0f), fs,
                     synthKeybed ? kSynthCyan : Color{242, 221, 206, 220});
        }
    }

    DrawText(gUi.mode == InstrumentMode::Synth ? (gUi.page == ScreenPage::Seq ? "SEQ TRACK FM" : "SYNTH KEYBED")
                                                : (gUi.page == ScreenPage::Seq ? "SEQ TRACK A / B / C" : "SAMPLE A / B / C"),
             static_cast<int>(keys.back().rect.x - 124.0f),
             static_cast<int>(keys.back().rect.y + keys.back().rect.height + 18.0f), 10, kCream);
}

void drawPlaceholderScreen(Rectangle screen, const char* title, const char* line1, const char* line2 = "") {
    DrawRectangleRec(screen, kScreenBg);
    DrawRectangleLinesEx(screen, 2.0f, Color{63, 91, 77, 255});
    DrawText(title, static_cast<int>(screen.x + 12), static_cast<int>(screen.y + 14), 18, kCream);
    DrawLine(static_cast<int>(screen.x + 10), static_cast<int>(screen.y + 40),
             static_cast<int>(screen.x + screen.width - 10), static_cast<int>(screen.y + 40), kScreenDim);
    DrawText(line1, static_cast<int>(screen.x + 12), static_cast<int>(screen.y + 76), 13, kScreenGreen);
    if (line2[0] != '\0') DrawText(line2, static_cast<int>(screen.x + 12), static_cast<int>(screen.y + 100), 13, kScreenDim);
}

void drawDrumScreen(Rectangle screen) {
    DrawRectangleRec(screen, Color{20, 18, 13, 255});
    DrawRectangleLinesEx(screen, 2.0f, Color{119, 83, 33, 255});
    DrawText("DRUM // BB-01", static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 7), 12, kCream);
    const char* drumModeLabel = !gDrums.loaded ? "NO KIT" : (gUi.drumPadMuteMode ? "PAD MUTE" : "16 HIT");
    DrawText(drumModeLabel, static_cast<int>(screen.x + screen.width - MeasureText(drumModeLabel, 9) - 8),
             static_cast<int>(screen.y + 8), 9, !gDrums.loaded ? kDrumRed : kDrumGold);

    const float gap = 4.0f;
    const float gridX = screen.x + 8.0f;
    const float gridY = screen.y + 31.0f;
    const float cellW = (screen.width - 16.0f - gap * 3.0f) / 4.0f;
    const float cellH = 37.0f;
    for (std::size_t pad = 0; pad < kDrumPadCount; ++pad) {
        const int col = static_cast<int>(pad % 4);
        const int row = static_cast<int>(pad / 4);
        const Rectangle cell{gridX + col * (cellW + gap), gridY + row * (cellH + gap), cellW, cellH};
        const bool selected = pad == gDrums.selectedPad;
        const bool muted = gSeq.drums.lane(pad).muted();
        const bool hat = pad == 5 || pad == 6 || pad == 7;
        Color fill = selected ? Color{76, 47, 20, 255} : Color{39, 31, 22, 255};
        Color outline = selected ? kDrumGold : (hat ? Color{128, 75, 47, 255} : Color{82, 63, 42, 255});
        if (muted) {
            fill = Color{45, 31, 29, 255};
            outline = kDrumRed;
        }
        DrawRectangleRounded(cell, 0.16f, 4, fill);
        DrawRectangleRoundedLinesEx(cell, 0.16f, 4, (selected || muted) ? 2.0f : 1.0f, outline);
        DrawText(TextFormat("%02i", static_cast<int>(pad + 1)), static_cast<int>(cell.x + 4),
                 static_cast<int>(cell.y + 4), 7, muted ? kDrumRed : (selected ? kDrumGold : kScreenDim));
        const char* label = kDrumPadLabels[pad];
        const int fs = std::strlen(label) > 7 ? 6 : 7;
        DrawText(label, static_cast<int>(cell.x + 5), static_cast<int>(cell.y + 19), fs,
                 muted ? Color{190, 91, 75, 255} : (selected ? kCream : Color{203, 184, 148, 255}));
        if (muted) DrawText("M", static_cast<int>(cell.x + cell.width - 11.0f),
                            static_cast<int>(cell.y + 4.0f), 8, kDrumRed);
        else if (hat) DrawCircleV(Vector2{cell.x + cell.width - 7.0f, cell.y + 7.0f}, 2.2f, kDrumRed);
    }

    if (gDrums.loaded) {
        const auto pad = std::min<std::size_t>(gDrums.selectedPad, kDrumPadCount - 1);
        const auto slice = gDrums.sampler.slice(pad);
        const auto [baseStart, baseEnd] = gDrums.originalRanges[pad];
        const auto span = std::max<std::size_t>(1, baseEnd - baseStart);
        const float startPc = 100.0f * static_cast<float>(slice.startFrame - baseStart) / static_cast<float>(span);
        const float endPc = 100.0f * static_cast<float>(slice.endFrame - baseStart) / static_cast<float>(span);
        DrawText(TextFormat("P%02i %-8s  LV%.0f%%  T%+.0f", static_cast<int>(pad + 1), kDrumPadLabels[pad],
                            slice.gain * 100.0f, slice.semitones), static_cast<int>(screen.x + 8),
                 static_cast<int>(screen.y + 201), 8, kCream);
        DrawText(TextFormat("START %.0f%%  END %.0f%%  %s  %s", startPc, endPc,
                            slice.chokeGroup ? "CHOKE 1" : "FREE",
                            gSeq.drums.lane(pad).muted() ? "MUTED" : "LIVE"), static_cast<int>(screen.x + 8),
                 static_cast<int>(screen.y + 216), 8,
                 gSeq.drums.lane(pad).muted() ? kDrumRed : (slice.chokeGroup ? kDrumRed : kDrumGold));
    } else {
        DrawText(gDrums.loadError.c_str(), static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 202), 7, kDrumRed);
    }
    DrawText(gUi.drumPadMuteMode ? "PAD MUTE: KEYS 01-16=TOGGLE  OCT+=EXIT"
                                 : "SELECT=PAD K1=LEVEL K2=TUNE K3=START K4=END OCT+=PAD MUTE",
             static_cast<int>(screen.x + 8), static_cast<int>(screen.y + screen.height - 15), 7, kScreenDim);
}

void drawMixerScreen(Rectangle screen) {
    DrawRectangleRec(screen, Color{10, 21, 28, 255});
    DrawRectangleLinesEx(screen, 2.0f, Color{47, 112, 141, 255});
    DrawText("MIXER", static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 7), 14, kMixerBlue);
    DrawText(mixerViewLabel(gUi.mixerView), static_cast<int>(screen.x + 64), static_cast<int>(screen.y + 9), 10,
             gUi.mixerView == MixerView::DelaySend ? kMarker :
             (gUi.mixerView == MixerView::LofiSend ? kDrumGold : kCream));
    DrawText(TextFormat("MASTER %.0f%%", gMasterVolume.load() * 100.0f),
             static_cast<int>(screen.x + screen.width - 84), static_cast<int>(screen.y + 8), 9, kCream);

    if (gUi.mixerView == MixerView::MasterFx) {
        const int x = static_cast<int>(screen.x + 12);
        const int y = static_cast<int>(screen.y + 45);
        DrawText("SHARED FX / MASTER", x, y, 11, kMixerBlue);
        DrawText(TextFormat("K1 DELAY      %s", gMixerFx.delayModeLabel()), x, y + 28, 10, kCream);
        DrawText(TextFormat("K2 FEEDBACK   %.0f%%", gMixerFx.delayFeedback() * 100.0f), x, y + 50, 10, kCream);
        DrawText(TextFormat("K3 LOFI       %.0f%%", gMixerFx.lofiCharacter() * 100.0f), x, y + 72, 10, kCream);
        DrawText(TextFormat("K4 MASTER CMP %.0f%%", gMixerFx.masterCompressor() * 100.0f), x, y + 94, 10, kCream);
        DrawText(TextFormat("PRE DUCK ATK  %.0fms", gMixerFx.duckAttackMs()), x, y + 116, 10, kCream);
        DrawText(TextFormat("ALG DUCK REL  %.0fms", gMixerFx.duckReleaseMs()), x, y + 136, 10, kCream);
        DrawText("FX1=DELAY  FX2=LOFI  FX3=RESERVED", x, y + 163, 8, kMarker);
        DrawText("WHITE KEYS 1-5 = MUTE A/B/C/FM/DR", x, y + 184, 8, kCream);
        DrawText("GLO=MASTER  EDIT=STRIP  FX=SENDS", static_cast<int>(screen.x + 8),
                 static_cast<int>(screen.y + screen.height - 15), 7, kScreenDim);
        return;
    }

    static constexpr std::array<const char*, 5> controls{"K1", "K2", "K3", "K4", "SEL"};
    const float left = screen.x + 13.0f;
    const float top = screen.y + 42.0f;
    const float spacing = (screen.width - 26.0f) / 5.0f;
    const float faderH = 126.0f;
    for (std::size_t channel = 0; channel < 5; ++channel) {
        const float x = left + spacing * (static_cast<float>(channel) + 0.5f);
        const float norm = mixerViewNormalised(channel);
        const bool muted = gMixerFx.channel(channel).muted;
        const Color channelColor = muted ? kScreenDim : (channel == 4 ? kDrumGold : (channel == 3 ? kSynthCyan : kCream));
        DrawText(kMixerChannelLabels[channel], static_cast<int>(x - MeasureText(kMixerChannelLabels[channel], 10) * 0.5f),
                 static_cast<int>(top - 16), 10, channelColor);
        if (muted) DrawText("M", static_cast<int>(x + 9), static_cast<int>(top - 16), 9, kDrumRed);
        DrawRectangle(static_cast<int>(x - 4), static_cast<int>(top), 8, static_cast<int>(faderH), Color{20, 48, 61, 255});
        if (gUi.mixerView == MixerView::Filter) {
            const float centreY = top + faderH * 0.5f;
            DrawRectangle(static_cast<int>(x - 8), static_cast<int>(centreY - 1), 16, 2, Color{96, 145, 166, 255});
        }
        const float fillH = faderH * norm;
        const Color fillColor = muted ? Color{54, 79, 88, 255}
                                      : (channel == 4 ? kDrumGold : (channel == 3 ? kSynthPink : kMixerBlue));
        DrawRectangle(static_cast<int>(x - 4), static_cast<int>(top + faderH - fillH), 8, static_cast<int>(fillH), fillColor);
        const float markerY = top + faderH * (1.0f - norm);
        DrawRectangle(static_cast<int>(x - 10), static_cast<int>(markerY - 2), 20, 4, muted ? kScreenDim : kCream);
        const std::string value = mixerValueText(channel);
        DrawText(value.c_str(), static_cast<int>(x - MeasureText(value.c_str(), 7) * 0.5f),
                 static_cast<int>(top + faderH + 8), 7, muted ? kScreenDim : kCream);
        DrawText(controls[channel], static_cast<int>(x - 9), static_cast<int>(top + faderH + 23), 7, kScreenDim);
    }

    DrawLine(static_cast<int>(screen.x + 10), static_cast<int>(screen.y + 219),
             static_cast<int>(screen.x + screen.width - 10), static_cast<int>(screen.y + 219), Color{36, 81, 100, 255});
    if (gUi.mixerView == MixerView::Duck) {
        const auto pad = gMixerFx.duckSourcePad();
        DrawText(TextFormat("SIDECHAIN SOURCE: P%02i %s  PRESETS=SOURCE", static_cast<int>(pad + 1), kDrumPadLabels[pad]),
                 static_cast<int>(screen.x + 14), static_cast<int>(screen.y + 229), 7, kMarker);
    }
    else if (gUi.mixerView == MixerView::DelaySend)
        DrawText(TextFormat("FX1 %s / FB %.0f%%", gMixerFx.delayModeLabel(), gMixerFx.delayFeedback() * 100.0f),
                 static_cast<int>(screen.x + 14), static_cast<int>(screen.y + 229), 7, kMarker);
    else if (gUi.mixerView == MixerView::LofiSend)
        DrawText(TextFormat("FX2 LOFI CHARACTER %.0f%%", gMixerFx.lofiCharacter() * 100.0f),
                 static_cast<int>(screen.x + 14), static_cast<int>(screen.y + 229), 7, kDrumGold);
    else if (gUi.mixerView == MixerView::Compressor)
        DrawText("PER-TRACK COMP MACRO", static_cast<int>(screen.x + 14), static_cast<int>(screen.y + 229), 7, kMixerBlue);
    else if (gUi.mixerView == MixerView::Filter)
        DrawText("LEFT=LP  CENTRE=OPEN  RIGHT=HP", static_cast<int>(screen.x + 14), static_cast<int>(screen.y + 229), 7, kMixerBlue);
    else
        DrawText("EDIT=FILTER/COMP/DUCK  FX=DELAY/LOFI  GLO=MASTER", static_cast<int>(screen.x + 14),
                 static_cast<int>(screen.y + 229), 7, Color{96, 145, 166, 255});
    DrawText(gUi.mixerView == MixerView::Duck
                 ? "K1=A K2=B K3=C K4=FM SELECT=DR  PRESETS=SRC"
                 : "K1=A K2=B K3=C K4=FM SELECT=DR   WHITE KEYS=MUTE",
             static_cast<int>(screen.x + 8),
             static_cast<int>(screen.y + screen.height - 15), 7, kScreenDim);
}

void drawSamplerScreen(Rectangle screen, const TrackState& t,
                       const std::array<fm1::Slice, kMaxSlices>& slices,
                       bool globalTransportRunning) {
    DrawRectangleRec(screen, kScreenBg);
    DrawRectangleLinesEx(screen, 2.0f, Color{58, 91, 75, 255});
    const int topY = static_cast<int>(screen.y + 7);
    DrawText(TextFormat("SAMPLE %s  %s", trackLetter(gUi.activeTrack), gUi.editStage == EditStage::Trim ? "TRIM" : "CHOP"),
             static_cast<int>(screen.x + 8), topY, 12, kCream);
    DrawText(TextFormat("%s", chopModeLabel(t.chopMode)), static_cast<int>(screen.x + screen.width - 42), topY, 12, kMarker);

    const Rectangle waveform{screen.x + 7.0f, screen.y + 28.0f, screen.width - 14.0f, screen.height - 86.0f};
    drawWaveform(waveform, t, slices, gUi.punchArmed);

    const bool manualCapture = gUi.punchArmed && t.chopMode == ChopMode::Manual && gUi.editStage == EditStage::Chop;
    if (!t.sample.empty()) {
        if (manualCapture) {
            const std::size_t expected = manualExpectedKey(t);
            const double position = static_cast<double>(previewFrameSnapshot(t)) / std::max<uint32_t>(1, t.sample.sampleRate);
            if (!t.manualPunchStarted) {
                DrawText("MAN REC  START WITH S01", static_cast<int>(screen.x + 8),
                         static_cast<int>(screen.y + screen.height - 50), 11, kMarker);
            } else if (expected < kMaxSlices) {
                const std::size_t cue = t.manualCueKey < t.manualNextKey ? t.manualCueKey : 0;
                DrawText(TextFormat("MAN REC  FROM S%02i -> S%02i  %.2fs", static_cast<int>(cue + 1),
                                    static_cast<int>(expected + 1), position),
                         static_cast<int>(screen.x + 8), static_cast<int>(screen.y + screen.height - 50), 10, kMarker);
            } else {
                const std::size_t cue = t.manualCueKey < t.manualNextKey ? t.manualCueKey : 0;
                DrawText(TextFormat("MAN REC  FROM S%02i  COMPLETE  %.2fs", static_cast<int>(cue + 1), position),
                         static_cast<int>(screen.x + 8), static_cast<int>(screen.y + screen.height - 50), 10, kMarker);
            }
            DrawText(TextFormat("%02i CHOPS  OLD KEY=CUE  SEL=UNDO", static_cast<int>(t.activeSlices)),
                     static_cast<int>(screen.x + 8), static_cast<int>(screen.y + screen.height - 34), 9, kScreenGreen);
        } else if (gUi.editStage == EditStage::Trim) {
            const double start = static_cast<double>(t.masterStart) / t.sample.sampleRate;
            const double end = static_cast<double>(t.masterEnd) / t.sample.sampleRate;
            DrawText(TextFormat("MASTER %.2f-%.2fs  T%+.0f  LV%.0f%%", start, end, t.sampler.globalSemitones(),
                                t.sampler.globalGain() * 100.0f), static_cast<int>(screen.x + 8),
                     static_cast<int>(screen.y + screen.height - 50), 11, kCream);
            DrawText("K1 START K2 END K3 TUNE K4 LEVEL | PRE GATE 1SHOT LOOP TAIL", static_cast<int>(screen.x + 8),
                     static_cast<int>(screen.y + screen.height - 34), 8, kScreenGreen);
        } else if (t.selectedSlice < t.activeSlices) {
            const auto& s = slices[t.selectedSlice];
            const double start = static_cast<double>(s.startFrame) / t.sample.sampleRate;
            const double end = static_cast<double>(s.endFrame) / t.sample.sampleRate;
            DrawText(TextFormat("S%02i %.2f-%.2fs", static_cast<int>(t.selectedSlice + 1), start, end),
                     static_cast<int>(screen.x + 8), static_cast<int>(screen.y + screen.height - 50), 11, kCream);
            DrawText(TextFormat("T%+.0f LV%.0f%% %s", s.semitones, s.gain * 100.0f, t.linkChops ? "LINK" : "FREE"),
                     static_cast<int>(screen.x + 8), static_cast<int>(screen.y + screen.height - 34), 11,
                     t.linkChops ? kMarker : kScreenGreen);
        }
    }

    const char* voice = t.mono ? "MONO" : "POLY";
    DrawText(voice, static_cast<int>(screen.x + screen.width - MeasureText(voice, 11) - 8),
             static_cast<int>(screen.y + screen.height - 50), 11, t.mono ? kMarker : kScreenGreen);
    const char* transport = globalTransportRunning ? "PLAY" : (t.previewPlaying.load() ? auditionModeLabel(t.auditionMode) : "STOP");
    std::string punchTransport;
    if (gUi.punchArmed && t.chopMode == ChopMode::Manual) {
        if (t.manualPunchStarted && t.activeSlices >= kMaxSlices) {
            punchTransport = "REC DONE";
        } else {
            const std::size_t expected = t.manualPunchStarted ? manualExpectedKey(t) + 1 : 1;
            punchTransport = TextFormat("REC S%02i", static_cast<int>(expected));
        }
        transport = punchTransport.c_str();
    }
    if (!manualCapture) {
        DrawText(transport, static_cast<int>(screen.x + screen.width - MeasureText(transport, 11) - 8),
                 static_cast<int>(screen.y + screen.height - 34), 11, gUi.punchArmed ? Color{233, 84, 72, 255} : kScreenGreen);
    }
}

void drawDrumSequencerScreen(Rectangle screen) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto pad = std::min<std::size_t>(gDrums.selectedPad, kDrumPadCount - 1);
    const auto& lane = gSeq.drums.lane(pad);
    const auto period = gSeq.drums.patternTicks();
    const auto length = lane.stepsForPattern(period);
    const auto editStep = std::min(gSeq.drumEditStep[pad], length - 1);
    const auto playStep = lane.currentStep(gSeq.globalTick % period, period);
    const auto pageStart = (editStep / 16) * 16;

    DrawRectangleRec(screen, Color{20, 18, 13, 255});
    DrawRectangleLinesEx(screen, 2.0f, Color{119, 83, 33, 255});
    DrawText(TextFormat("SEQ DR // P%02i %s", static_cast<int>(pad + 1), kDrumPadLabels[pad]),
             static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 7), 12, kDrumGold);
    DrawText(TextFormat("%.0f BPM", gSeq.engine.bpm()), static_cast<int>(screen.x + screen.width - 66),
             static_cast<int>(screen.y + 7), 11, kMarker);

    const char* groove = lane.swingApplies()
        ? TextFormat("%s SW%.0f  CLK %s %s", lane.gridLabel(), lane.swing(),
                     gSeq.workflow.clickDivisionLabel(), gSeq.clickEnabled ? "ON" : "OFF")
        : TextFormat("%s SW--  CLK %s %s", lane.gridLabel(),
                     gSeq.workflow.clickDivisionLabel(), gSeq.clickEnabled ? "ON" : "OFF");
    DrawText(groove, static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 25), 9,
             gSeq.clickEnabled ? kMarker : kDrumGold);
    DrawText(TextFormat("%i BAR%s  %03i STEPS  EDIT %03i", static_cast<int>(gSeq.drums.bars()),
                        gSeq.drums.bars() == 1 ? "" : "S", static_cast<int>(length),
                        static_cast<int>(editStep + 1)),
             static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 38), 8, kScreenDim);

    const float gridX = screen.x + 8.0f;
    const float gridY = screen.y + 55.0f;
    const float gap = 4.0f;
    const float cellW = (screen.width - 16.0f - gap * 3.0f) / 4.0f;
    const float cellH = 34.0f;
    for (std::size_t local = 0; local < 16; ++local) {
        const auto step = pageStart + local;
        const int col = static_cast<int>(local % 4);
        const int row = static_cast<int>(local / 4);
        const Rectangle cell{gridX + col * (cellW + gap), gridY + row * (cellH + gap), cellW, cellH};
        const bool inRange = step < length;
        const bool isEdit = inRange && step == editStep;
        const bool isPlay = gSeq.running && inRange && step == playStep;
        const auto hitCount = inRange ? lane.eventCountInStep(step, period) : 0;
        const auto* first = inRange ? lane.firstEventInStep(step, period) : nullptr;
        Color fill = inRange ? Color{39, 31, 22, 255} : Color{18, 20, 18, 255};
        if (hitCount > 0) fill = Color{76, 47, 20, 255};
        DrawRectangleRounded(cell, 0.16f, 4, fill);
        DrawRectangleRoundedLinesEx(cell, 0.16f, 4, isEdit ? 2.0f : 1.0f,
                                    isEdit ? kMarker : (isPlay ? kCream : Color{128, 88, 43, 255}));
        if (isPlay) DrawCircleV(Vector2{cell.x + cell.width - 7.0f, cell.y + 7.0f}, 2.5f, kMarker);
        DrawText(TextFormat("%02i", static_cast<int>(step + 1)), static_cast<int>(cell.x + 4),
                 static_cast<int>(cell.y + 4), 8, inRange ? kScreenDim : Color{48, 53, 45, 255});
        if (hitCount > 0 && first) {
            DrawText(hitCount > 1 ? TextFormat("HIT x%i", static_cast<int>(hitCount)) : "HIT",
                     static_cast<int>(cell.x + 5), static_cast<int>(cell.y + 16), 8, kDrumGold);
            DrawText(TextFormat("%03i", static_cast<int>(first->velocity)),
                     static_cast<int>(cell.x + cell.width - 25), static_cast<int>(cell.y + 18), 7, kDrumRed);
        }
    }

    const int bottomY = static_cast<int>(screen.y + screen.height - 61);
    DrawText(TextFormat("PAD P%02i  %s  %i HIT%s", static_cast<int>(pad + 1), lane.gridLabel(),
                        static_cast<int>(lane.size()), lane.size() == 1 ? "" : "S"),
             static_cast<int>(screen.x + 8), bottomY, 8, kDrumGold);
    const bool laneRecordSelected = (gSeq.armedRecordTrack == kDrumSeqTrack || gSeq.recordingTrack == kDrumSeqTrack) &&
                                    gSeq.workflow.recordMode() != fm1::SequenceRecordMode::Off;
    const char* laneRecordLabel = laneRecordSelected ? gSeq.workflow.recordModeLabel() : "OFF";
    DrawText(TextFormat("VEL %03i %s  %s  CI %s", static_cast<int>(gSeq.velocity), recordModeLabel(gSeq.recordMode),
                        laneRecordLabel, gSeq.workflow.countInLabel()),
             static_cast<int>(screen.x + 8), bottomY + 14, 8,
             gSeq.recordMode == RecordTimingMode::Free ? kMarker : kDrumRed);

    const bool muted = gSeq.engine.track(kDrumSeqTrack).muted();
    DrawText(muted ? "MUTE" : "LIVE", static_cast<int>(screen.x + screen.width - 36), bottomY, 9,
             muted ? Color{233, 84, 72, 255} : kDrumGold);
    const char* transport = gSeq.countInActive ? "COUNT" :
        ((gSeq.recordingActive && gSeq.recordingTrack == kDrumSeqTrack) ? gSeq.workflow.recordModeLabel() :
         (gSeq.running ? "PLAY" : ((gSeq.armedRecordTrack == kDrumSeqTrack &&
          gSeq.workflow.recordMode() != fm1::SequenceRecordMode::Off) ? gSeq.workflow.recordModeLabel() : "STOP")));
    DrawText(transport, static_cast<int>(screen.x + screen.width - MeasureText(transport, 9) - 8), bottomY + 14, 9,
             (gSeq.recordingActive || gSeq.countInActive || (!gSeq.running && gSeq.armedRecordTrack == kDrumSeqTrack))
                 ? kDrumRed : (gSeq.running ? kMarker : kDrumGold));

    DrawText("KEY=PAD  PRESETS=GRID  ALG=SWING  K1=BARS  K2=STEP", static_cast<int>(screen.x + 8),
             static_cast<int>(screen.y + screen.height - 16), 7, kScreenDim);
}

void drawSequencerScreen(Rectangle screen) {
    const auto seqIndex = activeSequencerTrackIndex();
    if (seqIndex == kDrumSeqTrack) {
        drawDrumSequencerScreen(screen);
        return;
    }
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto& sequence = gSeq.engine.track(seqIndex);
    const std::size_t length = sequence.length();
    const bool synthLane = seqIndex == kSynthSeqTrack;
    const bool drumLane = seqIndex == kDrumSeqTrack;
    std::size_t editStep = std::min(gSeq.editStep[seqIndex], length - 1);
    std::vector<SynthEditableEventRef> synthRefs;
    std::uint64_t selectedNoteTick = 0;
    bool selectedNoteValid = false;
    if (synthLane && gUi.synthSeqNoteEdit) {
        synthRefs = synthEditableEvents();
        if (!synthRefs.empty()) {
            gUi.synthSeqEventCursor = std::min(gUi.synthSeqEventCursor, synthRefs.size() - 1);
            selectedNoteTick = synthRefs[gUi.synthSeqEventCursor].tick;
            selectedNoteValid = true;
            editStep = std::min<std::size_t>(static_cast<std::size_t>(selectedNoteTick /
                std::max<std::uint32_t>(1, sequence.ticksPerStep())), length - 1);
        }
    }
    const std::size_t playStep = sequencerTrackStep(seqIndex, gSeq.globalTick);
    const std::size_t pageStart = (editStep / 16) * 16;
    const double beats = static_cast<double>(length * sequence.ticksPerStep()) / fm1::Sequencer::kPpqn;

    DrawRectangleRec(screen, synthLane ? Color{7, 10, 25, 255} : (drumLane ? Color{20, 18, 13, 255} : kScreenBg));
    DrawRectangleLinesEx(screen, 2.0f, synthLane ? kSynthPurple : (drumLane ? Color{119, 83, 33, 255} : Color{58, 91, 75, 255}));
    DrawText(TextFormat("SEQ %s", sequencerTrackLabel(seqIndex)), static_cast<int>(screen.x + 8),
             static_cast<int>(screen.y + 7), 13, synthLane ? kSynthCyan : (drumLane ? kDrumGold : kCream));
    DrawText(TextFormat("%.0f BPM", gSeq.engine.bpm()), static_cast<int>(screen.x + screen.width - 66),
             static_cast<int>(screen.y + 7), 11, kMarker);

    const char* grooveLine = sequence.swingApplies()
        ? TextFormat("%s  SW%.0f  CLK %s %s", sequence.gridLabel(), sequence.swing(),
                     gSeq.workflow.clickDivisionLabel(), gSeq.clickEnabled ? "ON" : "OFF")
        : TextFormat("%s  SW--  CLK %s %s", sequence.gridLabel(),
                     gSeq.workflow.clickDivisionLabel(), gSeq.clickEnabled ? "ON" : "OFF");
    DrawText(grooveLine, static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 25), 9,
             gSeq.clickEnabled ? kMarker : (synthLane ? kSynthPink : (drumLane ? kDrumGold : kScreenGreen)));
    if (synthLane && gUi.synthSeqNoteEdit) {
        DrawText(TextFormat("LEN %02i  %.2f BEAT  NOTE %02i/%02i", static_cast<int>(length), beats,
                            synthRefs.empty() ? 0 : static_cast<int>(gUi.synthSeqEventCursor + 1),
                            static_cast<int>(synthRefs.size())),
                 static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 38), 8, kScreenDim);
    } else {
        DrawText(TextFormat("LEN %02i  %.2f BEAT  EDIT %02i", static_cast<int>(length), beats,
                            static_cast<int>(editStep + 1)),
                 static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 38), 8, kScreenDim);
    }

    const float gridX = screen.x + 8.0f;
    const float gridY = screen.y + 55.0f;
    const float gap = 4.0f;
    const float cellW = (screen.width - 16.0f - gap * 3.0f) / 4.0f;
    const float cellH = 34.0f;

    for (std::size_t local = 0; local < 16; ++local) {
        const std::size_t step = pageStart + local;
        const int col = static_cast<int>(local % 4);
        const int row = static_cast<int>(local / 4);
        const Rectangle cell{gridX + col * (cellW + gap), gridY + row * (cellH + gap), cellW, cellH};
        const bool inRange = step < length;
        const bool isEdit = inRange && step == editStep;
        const bool isPlay = gSeq.running && inRange && step == playStep;
        const auto& event = sequence.event(step);
        std::size_t fineCount = 0;
        const fm1::TickNoteEvent* firstFine = nullptr;
        bool selectedFineCell = false;
        if (synthLane && inRange) {
            const auto beginTick = static_cast<std::uint64_t>(step) * sequence.ticksPerStep();
            const auto endTick = beginTick + sequence.ticksPerStep();
            const auto& tickLane = gSeq.engine.synthTickLane();
            for (std::size_t i = 0; i < tickLane.size(); ++i) {
                const auto& fine = tickLane.event(i);
                if (!fine.active || fine.tick < beginTick || fine.tick >= endTick) continue;
                if (!firstFine) firstFine = &fine;
                ++fineCount;
            }
            selectedFineCell = selectedNoteValid && selectedNoteTick >= beginTick && selectedNoteTick < endTick;
        }

        Color fill = inRange ? (synthLane ? Color{18, 23, 52, 255}
                                         : (drumLane ? Color{39, 31, 22, 255} : Color{22, 37, 31, 255}))
                             : Color{18, 25, 22, 255};
        if ((event.active || fineCount > 0) && inRange)
            fill = event.active && event.freeTiming ? Color{67, 58, 34, 255}
                                                   : (synthLane ? Color{45, 34, 83, 255}
                                                                : (drumLane ? Color{76, 47, 20, 255} : Color{36, 69, 52, 255}));
        DrawRectangleRounded(cell, 0.16f, 4, fill);
        const bool noteEditCell = synthLane && gUi.synthSeqNoteEdit && selectedFineCell;
        const bool editOutline = isEdit || noteEditCell;
        DrawRectangleRoundedLinesEx(cell, 0.16f, 4, editOutline ? 2.0f : 1.0f,
                                    editOutline ? kMarker : (isPlay ? kCream : (synthLane ? kSynthPurple
                                                                                       : (drumLane ? Color{128, 88, 43, 255}
                                                                                                   : Color{65, 96, 79, 255}))));
        if (isPlay) DrawCircleV(Vector2{cell.x + cell.width - 7.0f, cell.y + 7.0f}, 2.5f, kMarker);

        DrawText(TextFormat("%02i", static_cast<int>(step + 1)), static_cast<int>(cell.x + 4),
                 static_cast<int>(cell.y + 4), 8, inRange ? kScreenDim : Color{48, 61, 54, 255});
        if ((event.active || fineCount > 0) && inRange) {
            if (synthLane) {
                if (event.active && event.noteCount > 0) {
                    const std::string root = synthNoteLabel(event.notes[0]);
                    DrawText(event.noteCount > 1 ? TextFormat("%s+%i", root.c_str(), static_cast<int>(event.noteCount - 1)) : root.c_str(),
                             static_cast<int>(cell.x + 5), static_cast<int>(cell.y + 16), 8, kSynthCyan);
                } else if (event.active) {
                    DrawText(fm1::FmSynth::noteName(synthMidiForKey(event.sliceIndex)), static_cast<int>(cell.x + 7),
                             static_cast<int>(cell.y + 16), 10, kSynthCyan);
                } else if (firstFine && firstFine->noteCount > 0) {
                    const std::string root = synthNoteLabel(firstFine->notes[0]);
                    DrawText(fineCount > 1 ? TextFormat("%s x%i", root.c_str(), static_cast<int>(fineCount)) : root.c_str(),
                             static_cast<int>(cell.x + 5), static_cast<int>(cell.y + 16), 8, kSynthCyan);
                }
                if (fineCount > 0 && event.active)
                    DrawText(TextFormat("A%i", static_cast<int>(fineCount)), static_cast<int>(cell.x + cell.width - 19),
                             static_cast<int>(cell.y + 4), 7, kSynthPink);
            } else {
                DrawText(TextFormat("%c%02i", drumLane ? 'P' : 'S', static_cast<int>(event.sliceIndex + 1)),
                         static_cast<int>(cell.x + 7), static_cast<int>(cell.y + 16), 10,
                         drumLane ? kDrumGold : kCream);
            }
            if (event.active && event.freeTiming) {
                DrawText(TextFormat("%+it", static_cast<int>(event.timingTicks)),
                         static_cast<int>(cell.x + cell.width - 27), static_cast<int>(cell.y + 18), 7, kMarker);
            } else if (event.active) {
                DrawText(TextFormat("%03i", static_cast<int>(event.velocity)),
                         static_cast<int>(cell.x + cell.width - 25), static_cast<int>(cell.y + 18), 7,
                         synthLane ? kSynthPink : (drumLane ? kDrumRed : kScreenGreen));
            }
        }
    }

    const int bottomY = static_cast<int>(screen.y + screen.height - 61);
    DrawText(TextFormat("A%02i B%02i C%02i FM%02i DR%iB", static_cast<int>(gSeq.engine.track(0).length()),
                        static_cast<int>(gSeq.engine.track(1).length()), static_cast<int>(gSeq.engine.track(2).length()),
                        static_cast<int>(gSeq.engine.track(3).length()), static_cast<int>(gSeq.drums.bars())),
             static_cast<int>(screen.x + 8), bottomY, 7,
             synthLane ? kSynthCyan : (drumLane ? kDrumGold : kScreenGreen));
    const bool laneRecordSelected = (gSeq.armedRecordTrack == seqIndex || gSeq.recordingTrack == seqIndex) &&
                                    gSeq.workflow.recordMode() != fm1::SequenceRecordMode::Off;
    const char* laneRecordLabel = laneRecordSelected ? gSeq.workflow.recordModeLabel() : "OFF";
    if (synthLane && gUi.synthSeqNoteEdit) {
        DrawText(TextFormat("GATE %03i%% NOTE EDIT  %s  CI %s", selectedSynthSeqGatePercent(),
                            laneRecordLabel, gSeq.workflow.countInLabel()),
                 static_cast<int>(screen.x + 8), bottomY + 14, 8, kSynthPink);
    } else {
        DrawText(TextFormat("VEL %03i %s  %s  CI %s", static_cast<int>(gSeq.velocity), recordModeLabel(gSeq.recordMode),
                            laneRecordLabel, gSeq.workflow.countInLabel()),
                 static_cast<int>(screen.x + 8), bottomY + 14, 8,
                 gSeq.recordMode == RecordTimingMode::Free ? kMarker : (synthLane ? kSynthPink : (drumLane ? kDrumRed : kScreenGreen)));
    }

    const char* mute = sequence.muted() ? "MUTE" : "LIVE";
    DrawText(mute, static_cast<int>(screen.x + screen.width - MeasureText(mute, 10) - 8), bottomY, 10,
             sequence.muted() ? Color{233, 84, 72, 255} : (synthLane ? kSynthCyan : (drumLane ? kDrumGold : kScreenGreen)));

    const char* transport = "STOP";
    bool recordColour = false;
    if (gSeq.countInActive) {
        transport = "COUNT";
        recordColour = true;
    } else if (gSeq.recordingActive && gSeq.recordingTrack == seqIndex) {
        transport = gSeq.workflow.recordModeLabel();
        recordColour = true;
    } else if (!gSeq.running && gSeq.armedRecordTrack == seqIndex &&
               gSeq.workflow.recordMode() != fm1::SequenceRecordMode::Off) {
        transport = gSeq.workflow.recordModeLabel();
        recordColour = true;
    } else if (gSeq.running) {
        transport = "PLAY";
    }
    DrawText(transport, static_cast<int>(screen.x + screen.width - MeasureText(transport, 10) - 8), bottomY + 14, 10,
             recordColour ? Color{233, 84, 72, 255}
                          : (gSeq.running ? kMarker : (synthLane ? kSynthPink : (drumLane ? kDrumRed : kScreenGreen))));

    DrawText(synthLane ? "HOLD SEL=UNDO  HOLD GLO=TOOLS  EDIT=NOTE LEN  REC=REC/OVR/WAIT"
                       : "HOLD SEL=UNDO  HOLD GLO=TOOLS  SELECT=CLK DIV  REC=REC/OVR/WAIT",
             static_cast<int>(screen.x + 8), static_cast<int>(screen.y + screen.height - 16), 7, kScreenDim);
}

const char* screenPageLabel(ScreenPage page) {
    switch (page) {
        case ScreenPage::Edit: return "EDIT";
        case ScreenPage::Synth: return "SYNTH";
        case ScreenPage::Drum: return "DRUM";
        case ScreenPage::Mixer: return "MIXER";
        case ScreenPage::Env: return "ENV";
        case ScreenPage::Lfo: return "LFO";
        case ScreenPage::Arp: return "ARP";
        case ScreenPage::Global: return "GLO";
        case ScreenPage::Seq: return "SEQ";
        case ScreenPage::Home: return "HOME";
    }
    return "PAGE";
}

void startQuickMixerFx() {
    if (gUi.page == ScreenPage::Home || gUi.page == ScreenPage::Seq) return;
    gUi.fxQuickActive = true;
    gUi.fxReturnMode = gUi.mode;
    gUi.fxReturnPage = gUi.page;
    gUi.fxReturnMixerView = gUi.mixerView;

    // This is a temporary performance surface, not an instrument-mode change:
    // do not call enterInstrumentMode(), because synth notes/arp state should
    // continue underneath it and HOME selection should remain untouched.
    gUi.mode = InstrumentMode::Mixer;
    gUi.page = ScreenPage::Mixer;
    gUi.mixerView = MixerView::DelaySend;
    gUi.status = TextFormat("FX1 DELAY SEND: FX -> FX2 -> BACK TO %s %s.",
                            modeLabel(gUi.fxReturnMode), screenPageLabel(gUi.fxReturnPage));
}

void cycleQuickMixerFx() {
    if (!gUi.fxQuickActive) {
        startQuickMixerFx();
        return;
    }

    if (gUi.mode == InstrumentMode::Mixer && gUi.page == ScreenPage::Mixer &&
        gUi.mixerView == MixerView::DelaySend) {
        gUi.mixerView = MixerView::LofiSend;
        gUi.status = TextFormat("FX2 LOFI SEND: FX -> BACK TO %s %s.",
                                modeLabel(gUi.fxReturnMode), screenPageLabel(gUi.fxReturnPage));
        return;
    }

    if (gUi.mode == InstrumentMode::Mixer && gUi.page == ScreenPage::Mixer &&
        gUi.mixerView == MixerView::LofiSend) {
        const auto returnMode = gUi.fxReturnMode;
        const auto returnPage = gUi.fxReturnPage;
        const auto returnMixerView = gUi.fxReturnMixerView;
        gUi.fxQuickActive = false;
        gUi.mode = returnMode;
        gUi.page = returnPage;
        if (returnMode == InstrumentMode::Mixer) gUi.mixerView = returnMixerView;
        gUi.status = TextFormat("BACK TO %s %s.", modeLabel(returnMode), screenPageLabel(returnPage));
        return;
    }

    // If some other control deliberately moved away from the temporary send
    // pages, treat the next FX press as a fresh visit rather than keeping a
    // stale hidden return target.
    gUi.fxQuickActive = false;
    startQuickMixerFx();
}

ScreenPage seqReturnPageForCurrentMode() {
    if (gUi.mode == InstrumentMode::Synth) return gUi.synthSeqReturnPage;
    if (gUi.mode == InstrumentMode::Drum) return gUi.drumSeqReturnPage;
    return gUi.samplerSeqReturnPage;
}

void setPage(ScreenPage page, const char* status) {
    // Any explicit page navigation abandons the temporary FX excursion. The
    // FX helper restores its own return page directly when the cycle completes.
    gUi.fxQuickActive = false;
    // Remember the page we were actually working on before entering SEQ.
    if (page == ScreenPage::Seq && gUi.page != ScreenPage::Seq && gUi.page != ScreenPage::Home) {
        if (gUi.mode == InstrumentMode::Synth) gUi.synthSeqReturnPage = gUi.page;
        else if (gUi.mode == InstrumentMode::Drum) gUi.drumSeqReturnPage = gUi.page;
        else if (gUi.mode == InstrumentMode::Sampler) gUi.samplerSeqReturnPage = gUi.page;
    } else if (page != ScreenPage::Seq && page != ScreenPage::Home) {
        if (gUi.mode == InstrumentMode::Synth) gUi.synthSeqReturnPage = page;
        else if (gUi.mode == InstrumentMode::Drum) gUi.drumSeqReturnPage = page;
        else if (gUi.mode == InstrumentMode::Sampler) gUi.samplerSeqReturnPage = page;
    }
    if (page != ScreenPage::Seq) gUi.seqToolsOpen = false;
    gUi.page = page;
    gUi.status = status;
}

} // namespace

int main(int argc, char** argv) {
    SetConfigFlags(FLAG_WINDOW_RESIZABLE | FLAG_MSAA_4X_HINT);
    InitWindow(kInitialWidth, kInitialHeight, "M-VAVE FM-1 B-Boy Edition v0.8.0");
    SetTargetFPS(60);

    for (auto& t : gTracks) t.sampler.setMonophonic(true);
    const std::string drumLoadStatus = loadPrototypeDrumKit();

    InitAudioDevice();
    SetAudioStreamBufferSizeDefault(512);
    AudioStream stream = LoadAudioStream(kOutputSampleRate, 32, 1);
    SetAudioStreamCallback(stream, audioCallback);
    PlayAudioStream(stream);

    if (argc > 1 && isSupportedDesktopAudio(argv[1])) gUi.status = loadSampleIntoActiveTrack(argv[1]);
    else gUi.status = drumLoadStatus;

    const double bootStart = GetTime();
    bool bootComplete = false;
    ButtonHoldState seqSelHold{};
    ButtonHoldState seqGloHold{};
    ButtonHoldState saveHold{};

    while (!WindowShouldClose()) {
        const double elapsed = GetTime() - bootStart;
        if (!bootComplete) {
            if (elapsed >= kBootDurationSeconds || IsKeyPressed(KEY_ENTER) || IsMouseButtonPressed(MOUSE_BUTTON_LEFT)) bootComplete = true;
            BeginDrawing();
            drawBootScreen(elapsed, GetScreenWidth(), GetScreenHeight());
            EndDrawing();
            if (!bootComplete) continue;
        }

        if (IsFileDropped()) {
            FilePathList dropped = LoadDroppedFiles();
            if (dropped.count > 0) {
                const std::string path = dropped.paths[0];
                gUi.status = isSupportedDesktopAudio(path) ? loadSampleIntoActiveTrack(path)
                                                           : "Supported desktop imports: WAV, MP3, FLAC, OGG.";
            }
            UnloadDroppedFiles(dropped);
        }

        const int screenWidth = GetScreenWidth();
        const int screenHeight = GetScreenHeight();
        const float scale = std::min(static_cast<float>(screenWidth) / 1320.0f,
                                     static_cast<float>(screenHeight) / 840.0f);
        const float deviceW = 1240.0f * scale;
        const float deviceH = 740.0f * scale;
        const float deviceX = (screenWidth - deviceW) * 0.5f;
        const float deviceY = (screenHeight - deviceH) * 0.5f;
        const Rectangle device{deviceX, deviceY, deviceW, deviceH};
        const float mouseWheel = GetMouseWheelMove();

        const Vector2 masterC{device.x + 88.0f * scale, device.y + 90.0f * scale};
        const Vector2 selectC{device.x + 205.0f * scale, device.y + 90.0f * scale};
        const Vector2 presetsC{device.x + 88.0f * scale, device.y + 200.0f * scale};
        const Vector2 algorithmC{device.x + 205.0f * scale, device.y + 200.0f * scale};
        const float leftKnobR = 29.0f * scale;
        const Rectangle screen{device.x + 365.0f * scale, device.y + 48.0f * scale, 300.0f * scale, 300.0f * scale};
        const std::array<Vector2, 4> kC = {
            Vector2{device.x + 765.0f * scale, device.y + 82.0f * scale},
            Vector2{device.x + 885.0f * scale, device.y + 82.0f * scale},
            Vector2{device.x + 1005.0f * scale, device.y + 82.0f * scale},
            Vector2{device.x + 1125.0f * scale, device.y + 82.0f * scale}
        };
        const float kR = 27.0f * scale;

        auto buttonRect = [&](int column, float y0) {
            const float width = 61.0f * scale;
            const float height = 30.0f * scale;
            const float gap = 7.0f * scale;
            const float total = 6 * width + 5 * gap;
            const float x0 = device.x + 748.0f * scale + (410.0f * scale - total) * 0.5f;
            return Rectangle{x0 + column * (width + gap), device.y + y0 * scale, width, height};
        };
        const std::array<Rectangle, 6> topButtons = {buttonRect(0,145),buttonRect(1,145),buttonRect(2,145),buttonRect(3,145),buttonRect(4,145),buttonRect(5,145)};
        const std::array<Rectangle, 6> bottomButtons = {buttonRect(0,205),buttonRect(1,205),buttonRect(2,205),buttonRect(3,205),buttonRect(4,205),buttonRect(5,205)};
        const Rectangle octMinus{device.x + 90.0f * scale, device.y + 292.0f * scale, 62.0f * scale, 30.0f * scale};
        const Rectangle octPlus{device.x + 166.0f * scale, device.y + 292.0f * scale, 62.0f * scale, 30.0f * scale};
        const Rectangle pianoBounds{device.x + 48.0f * scale, device.y + 435.0f * scale, device.width - 96.0f * scale, 265.0f * scale};
        const auto pianoKeys = buildPianoKeys(pianoBounds);

        // A/B/C selectors belong to the sampler personality. In SYNTH mode the
        // physical keybed is restored as a musical keyboard.
        if (gUi.mode == InstrumentMode::Sampler &&
            (gUi.page == ScreenPage::Edit || gUi.page == ScreenPage::Seq)) {
            if (IsKeyPressed(KEY_F1)) selectTrack(0);
            if (IsKeyPressed(KEY_F2)) selectTrack(1);
            if (IsKeyPressed(KEY_F3)) selectTrack(2);
        }

        // HOME is a true mode chooser, not another working page. One click on
        // any tile enters that area; SELECT + SEL mirrors hardware.
        if (gUi.page == ScreenPage::Home && IsMouseButtonPressed(MOUSE_BUTTON_LEFT)) {
            const Vector2 mouse = GetMousePosition();
            const float gap = 8.0f;
            const float boxW = (screen.width - 28.0f) * 0.5f;
            const float boxH = 84.0f;
            const float left = screen.x + 10.0f;
            const float top = screen.y + 34.0f;
            const std::array<Rectangle, 4> boxes = {
                Rectangle{left, top, boxW, boxH}, Rectangle{left + boxW + gap, top, boxW, boxH},
                Rectangle{left, top + boxH + gap, boxW, boxH},
                Rectangle{left + boxW + gap, top + boxH + gap, boxW, boxH}
            };
            if (CheckCollisionPointRec(mouse, boxes[0])) enterInstrumentMode(InstrumentMode::Sampler);
            else if (CheckCollisionPointRec(mouse, boxes[1])) enterInstrumentMode(InstrumentMode::Synth);
            else if (CheckCollisionPointRec(mouse, boxes[2])) enterInstrumentMode(InstrumentMode::Drum);
            else if (CheckCollisionPointRec(mouse, boxes[3])) enterInstrumentMode(InstrumentMode::Mixer);
        }

        std::size_t mousePianoIndex = 0;
        if (gUi.page != ScreenPage::Home && handlePianoMouse(pianoKeys, mousePianoIndex)) {
            if (gUi.mode == InstrumentMode::Mixer) {
                if (gUi.page == ScreenPage::Mixer) {
                    const int channel = mixerMuteChannelForKey(mousePianoIndex);
                    if (channel >= 0) toggleMixerMute(static_cast<std::size_t>(channel));
                }
            } else if (gUi.mode == InstrumentMode::Synth) {
                const bool waitStart = !gSeq.running && gSeq.armedRecordTrack == kSynthSeqTrack &&
                    gSeq.workflow.recordMode() == fm1::SequenceRecordMode::Wait;
                if (gUi.page == ScreenPage::Seq || waitStart) {
                    if (mousePianoIndex < kMaxSlices) {
                        const int midi = synthMidiForKey(mousePianoIndex);
                        gUi.synthMouseNote = midi;
                        sequencerKeyHit(mousePianoIndex);
                    }
                } else if (mousePianoIndex < 27) {
                    const int midi = synthMidiForKey(mousePianoIndex);
                    synthPerformanceNoteOn(midi, 1.0f);
                    gUi.synthMouseNote = midi;
                    gUi.status = TextFormat("SYNTH %s %s.", gSynthPerf.config.modeLabel(), synthNoteLabel(midi).c_str());
                }
            } else if (gUi.mode == InstrumentMode::Drum) {
                if (mousePianoIndex < kDrumPadCount) {
                    const bool waitStart = !gSeq.running && gSeq.armedRecordTrack == kDrumSeqTrack &&
                        gSeq.workflow.recordMode() == fm1::SequenceRecordMode::Wait;
                    if (gUi.page == ScreenPage::Seq || waitStart) sequencerKeyHit(mousePianoIndex);
                    else if (gUi.page == ScreenPage::Drum && gUi.drumPadMuteMode) toggleDrumLaneMute(mousePianoIndex);
                    else triggerDrumPad(mousePianoIndex);
                }
            } else if (gUi.mode == InstrumentMode::Sampler) {
                if (gUi.page == ScreenPage::Seq) {
                    if (mousePianoIndex < kMaxSlices) sequencerKeyHit(mousePianoIndex);
                    else selectTrack(mousePianoIndex - kMaxSlices);
                } else if (gUi.page == ScreenPage::Edit) {
                    if (mousePianoIndex >= kMaxSlices) {
                        selectTrack(mousePianoIndex - kMaxSlices);
                    } else if (gUi.editStage == EditStage::Trim) {
                        const int ordinal = masterAuditionOrdinal(mousePianoIndex);
                        if (ordinal >= 0) startMasterAudition(auditionModeForOrdinal(ordinal), 0, true);
                        else gUi.status = "MASTER TRIM: use PRE / GATE / 1SHOT / LOOP / TAIL white keys.";
                    } else if (gUi.punchArmed) {
                        manualPunchKeyHit(mousePianoIndex);
                    } else {
                        triggerSlice(mousePianoIndex);
                    }
                }
            }
        }
        if (gUi.mode == InstrumentMode::Synth && gUi.synthMouseNote >= 0 && IsMouseButtonReleased(MOUSE_BUTTON_LEFT)) {
            finishSynthPhraseCapture(gUi.synthMouseNote);
            synthPerformanceNoteOff(gUi.synthMouseNote);
            gUi.synthMouseNote = -1;
        }

        auto& t = activeTrack();

        // Same desktop key map: sampler chops in SAMPLER, chromatic notes in
        // SYNTH, and event entry/live record on the shared sequencer page.
        for (std::size_t i = 0; i < kTriggerKeys.size(); ++i) {
            if (IsKeyPressed(kTriggerKeys[i]) && gUi.page != ScreenPage::Home) {
                if (gUi.mode == InstrumentMode::Mixer) {
                    if (gUi.page == ScreenPage::Mixer) {
                        const int channel = mixerMuteChannelForKey(i);
                        if (channel >= 0) toggleMixerMute(static_cast<std::size_t>(channel));
                    }
                } else if (gUi.mode == InstrumentMode::Synth) {
                    const int midi = synthMidiForKey(i);
                    gUi.synthHeldMidiByKey[i] = midi;
                    const bool waitStart = !gSeq.running && gSeq.armedRecordTrack == kSynthSeqTrack &&
                        gSeq.workflow.recordMode() == fm1::SequenceRecordMode::Wait;
                    if (gUi.page == ScreenPage::Seq || waitStart) sequencerKeyHit(i);
                    else synthPerformanceNoteOn(midi, 1.0f);
                } else if (gUi.mode == InstrumentMode::Drum) {
                    if (i < kDrumPadCount) {
                        const bool waitStart = !gSeq.running && gSeq.armedRecordTrack == kDrumSeqTrack &&
                            gSeq.workflow.recordMode() == fm1::SequenceRecordMode::Wait;
                        if (gUi.page == ScreenPage::Seq || waitStart) sequencerKeyHit(i);
                        else if (gUi.page == ScreenPage::Drum && gUi.drumPadMuteMode) toggleDrumLaneMute(i);
                        else triggerDrumPad(i);
                    }
                } else if (gUi.mode == InstrumentMode::Sampler) {
                    if (gUi.page == ScreenPage::Seq) {
                        sequencerKeyHit(i);
                    } else if (gUi.page == ScreenPage::Edit) {
                        if (gUi.editStage == EditStage::Trim) {
                            const int ordinal = masterAuditionOrdinal(i);
                            if (ordinal >= 0) startMasterAudition(auditionModeForOrdinal(ordinal), kTriggerKeys[i], false);
                        } else if (gUi.punchArmed) {
                            manualPunchKeyHit(i);
                        } else {
                            triggerSlice(i);
                        }
                    }
                }
            }
            if (gUi.mode == InstrumentMode::Synth && IsKeyReleased(kTriggerKeys[i])) {
                const int midi = gUi.synthHeldMidiByKey[i];
                if (midi >= 0) {
                    finishSynthPhraseCapture(midi);
                    synthPerformanceNoteOff(midi);
                }
                gUi.synthHeldMidiByKey[i] = -1;
            }
        }
        if (gUi.mode == InstrumentMode::Sampler && gUi.page != ScreenPage::Seq) releaseMasterAuditionGateIfNeeded();

        if (IsKeyPressed(KEY_SPACE)) toggleGlobalTransport();
        if (IsKeyPressed(KEY_ENTER) && gUi.page == ScreenPage::Home) enterInstrumentMode(gUi.homeSelection);
        else if (IsKeyPressed(KEY_ENTER) && gUi.mode == InstrumentMode::Sampler && gUi.page == ScreenPage::Edit) togglePreview();

        if (IsKeyPressed(KEY_BACKSPACE)) {
            if (gUi.page == ScreenPage::Seq) {
                clearCurrentSequencerStep();
            } else if (gUi.page == ScreenPage::Edit && gUi.mode == InstrumentMode::Sampler && t.chopMode == ChopMode::Manual) {
                undoLastManualMarker();
            }
        }

        const int masterDelta = knobDelta(masterC, leftKnobR, mouseWheel);
        if (masterDelta != 0) {
            const float v = std::clamp(gMasterVolume.load() + masterDelta * 0.04f, 0.0f, 1.0f);
            gMasterVolume.store(v);
            gUi.status = TextFormat("Master %.0f%%", v * 100.0f);
        }

        const int selectDelta = knobDelta(selectC, leftKnobR, mouseWheel);
        if (selectDelta != 0) {
            if (gUi.page == ScreenPage::Seq) {
                if (gUi.seqToolsOpen) cycleSeqTool(selectDelta);
                else cycleClickDivision(selectDelta);
            } else if (gUi.page == ScreenPage::Home) {
                gUi.homeSelection = cycleHomeMode(gUi.homeSelection, selectDelta);
                gUi.status = std::string("HOME: ") + modeLabel(gUi.homeSelection) + " selected - press SEL.";
            } else if (gUi.mode == InstrumentMode::Synth) {
                if (gUi.page == ScreenPage::Env) selectSynthEnvStage(selectDelta);
                else if (gUi.page == ScreenPage::Synth) selectSynthOperator(selectDelta);
            } else if (gUi.mode == InstrumentMode::Drum && gUi.page == ScreenPage::Drum) {
                selectDrumPad(selectDelta);
            } else if (gUi.mode == InstrumentMode::Mixer && gUi.page == ScreenPage::Mixer) {
                if (gUi.mixerView != MixerView::MasterFx) nudgeMixerViewChannel(4, selectDelta);
            } else if (gUi.mode == InstrumentMode::Sampler && gUi.page == ScreenPage::Edit) {
                gUi.editStage = gUi.editStage == EditStage::Trim ? EditStage::Chop : EditStage::Trim;
                centerViewOn(t, selectedFocusFrame(t));
                gUi.status = gUi.editStage == EditStage::Trim ? "MASTER TRIM page." : "CHOP EDIT page.";
            }
        }

        const int presetsDelta = knobDelta(presetsC, leftKnobR, mouseWheel);
        if (presetsDelta != 0) {
            if (gUi.page == ScreenPage::Seq) {
                if (!gUi.seqToolsOpen) cycleSequencerGrid(presetsDelta);
            } else if (gUi.mode == InstrumentMode::Synth && gUi.page == ScreenPage::Synth) cycleSynthPatch(presetsDelta);
            else if (gUi.mode == InstrumentMode::Synth && gUi.page == ScreenPage::Arp) cycleSynthArpPattern(presetsDelta);
            else if (gUi.mode == InstrumentMode::Mixer && gUi.page == ScreenPage::Mixer &&
                     gUi.mixerView == MixerView::MasterFx) nudgeMixerDuckAttack(presetsDelta);
            else if (gUi.mode == InstrumentMode::Mixer && gUi.page == ScreenPage::Mixer &&
                     gUi.mixerView == MixerView::Duck) nudgeDuckSourcePad(presetsDelta);
            else if (gUi.mode == InstrumentMode::Sampler && gUi.page == ScreenPage::Edit) cycleChopMode(presetsDelta);
        }

        const int algorithmDelta = knobDelta(algorithmC, leftKnobR, mouseWheel);
        if (algorithmDelta != 0) {
            if (gUi.page == ScreenPage::Seq) {
                if (!gUi.seqToolsOpen) nudgeSequencerSwing(algorithmDelta);
            } else if (gUi.mode == InstrumentMode::Synth && gUi.page == ScreenPage::Synth) {
                nudgeSynthAlgorithm(algorithmDelta);
            } else if (gUi.mode == InstrumentMode::Mixer && gUi.page == ScreenPage::Mixer &&
                       gUi.mixerView == MixerView::MasterFx) {
                nudgeMixerDuckRelease(algorithmDelta);
            } else if (gUi.page == ScreenPage::Edit && gUi.mode == InstrumentMode::Sampler && !t.sample.empty()) {
                zoomView(t, algorithmDelta > 0 ? 0.75 : 1.333333, selectedFocusFrame(t));
                gUi.status = algorithmDelta > 0 ? "Zoom in (auto-centred)." : "Zoom out (auto-centred).";
            }
        }

        const std::size_t editStep = visibleBoundaryStep(t);
        const int k1Delta = knobDelta(kC[0], kR, mouseWheel);
        const int k2Delta = knobDelta(kC[1], kR, mouseWheel);
        const int k3Delta = knobDelta(kC[2], kR, mouseWheel);
        const int k4Delta = knobDelta(kC[3], kR, mouseWheel);
        if (gUi.page == ScreenPage::Seq) {
            if (!gUi.seqToolsOpen) {
                if (k1Delta != 0) setSequencerLength(k1Delta);
            if (k2Delta != 0) {
                if (activeSequencerTrackIndex() == kSynthSeqTrack && gUi.synthSeqNoteEdit)
                    nudgeSynthSeqEventCursor(k2Delta);
                else
                    nudgeSequencerEditStep(k2Delta);
            }
            if (k3Delta != 0) nudgeSequencerBpm(k3Delta);
            if (k4Delta != 0) {
                if (activeSequencerTrackIndex() == kSynthSeqTrack && gUi.synthSeqNoteEdit)
                    nudgeSynthSeqGate(k4Delta);
                else
                    nudgeSequencerVelocity(k4Delta);
            }
            }
        } else if (gUi.mode == InstrumentMode::Synth) {
            if (gUi.page == ScreenPage::Arp) {
                if (k1Delta != 0) cycleSynthPlayMode(k1Delta);
                if (k2Delta != 0) cycleSynthChordType(k2Delta);
                if (k3Delta != 0) cycleSynthArpRate(k3Delta);
                if (k4Delta != 0) nudgeSynthPerformanceGate(k4Delta);
            } else if (gUi.page == ScreenPage::Env) {
                if (k1Delta != 0) nudgeSynthEnvRate(k1Delta);
                if (k2Delta != 0) nudgeSynthEnvLevel(k2Delta);
                if (k3Delta != 0) selectSynthOperator(k3Delta);
                if (k4Delta != 0) nudgeSynthGain(k4Delta);
            } else if (gUi.page == ScreenPage::Lfo) {
                if (k1Delta != 0) nudgeSynthLfoRate(k1Delta);
                if (k2Delta != 0) nudgeSynthLfoDepth(k2Delta);
                if (k3Delta != 0) nudgeSynthFeedback(k3Delta);
                if (k4Delta != 0) nudgeSynthGain(k4Delta);
            } else if (gUi.page == ScreenPage::Synth) {
                if (k1Delta != 0) nudgeSynthOperatorLevel(k1Delta);
                if (k2Delta != 0) nudgeSynthOperatorCoarse(k2Delta);
                if (k3Delta != 0) nudgeSynthOperatorFine(k3Delta);
                if (k4Delta != 0) nudgeSynthOperatorDetune(k4Delta);
            }
        } else if (gUi.page == ScreenPage::Drum && gUi.mode == InstrumentMode::Drum) {
            if (k1Delta != 0) nudgeDrumLevel(k1Delta);
            if (k2Delta != 0) nudgeDrumTune(k2Delta);
            if (k3Delta != 0) nudgeDrumBoundary(k3Delta, false);
            if (k4Delta != 0) nudgeDrumBoundary(k4Delta, true);
        } else if (gUi.page == ScreenPage::Mixer && gUi.mode == InstrumentMode::Mixer) {
            if (gUi.mixerView == MixerView::MasterFx) {
                if (k1Delta != 0) nudgeMixerMasterFx(0, k1Delta);
                if (k2Delta != 0) nudgeMixerMasterFx(1, k2Delta);
                if (k3Delta != 0) nudgeMixerMasterFx(2, k3Delta);
                if (k4Delta != 0) nudgeMixerMasterFx(3, k4Delta);
            } else {
                if (k1Delta != 0) nudgeMixerViewChannel(0, k1Delta);
                if (k2Delta != 0) nudgeMixerViewChannel(1, k2Delta);
                if (k3Delta != 0) nudgeMixerViewChannel(2, k3Delta);
                if (k4Delta != 0) nudgeMixerViewChannel(3, k4Delta);
            }
        } else if (gUi.page == ScreenPage::Edit && gUi.mode == InstrumentMode::Sampler && gUi.editStage == EditStage::Trim) {
            if (k1Delta != 0) nudgeMasterBoundary(static_cast<long long>(editStep) * k1Delta, false);
            if (k2Delta != 0) nudgeMasterBoundary(static_cast<long long>(editStep) * k2Delta, true);
            if (k3Delta != 0) tuneMaster(static_cast<float>(k3Delta));
            if (k4Delta != 0) gainTrack(static_cast<float>(k4Delta) * 0.05f);
        } else if (gUi.page == ScreenPage::Edit && gUi.mode == InstrumentMode::Sampler) {
            if (k1Delta != 0) nudgeSliceBoundary(static_cast<long long>(editStep) * k1Delta, false);
            if (k2Delta != 0) nudgeSliceBoundary(static_cast<long long>(editStep) * k2Delta, true);
            if (k3Delta != 0) tuneSelected(static_cast<float>(k3Delta));
            if (k4Delta != 0) gainSelected(static_cast<float>(k4Delta) * 0.05f);
        }

        if (buttonPressed(octMinus)) {
            if (gUi.page == ScreenPage::Seq) {
                if (!gUi.seqToolsOpen) cycleRecordTimingMode();
            } else if (gUi.mode == InstrumentMode::Synth && gUi.page != ScreenPage::Home) {
                gUi.synthOctave = std::max(-2, gUi.synthOctave - 1);
                gUi.status = TextFormat("SYNTH OCTAVE %+i.", gUi.synthOctave);
            } else if (gUi.page == ScreenPage::Edit && gUi.mode == InstrumentMode::Sampler) {
                t.linkChops = !t.linkChops;
                gUi.status = t.linkChops ? "LINK CHOPS ON." : "LINK CHOPS OFF.";
            }
        }
        if (buttonPressed(octPlus)) {
            if (gUi.page == ScreenPage::Seq) {
                if (!gUi.seqToolsOpen) {
                    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
                    const auto seqIndex = activeSequencerTrackIndex();
                    auto& sequence = gSeq.engine.track(seqIndex);
                    sequence.setMuted(!sequence.muted());
                    gUi.status = std::string("SEQ ") + sequencerTrackLabel(seqIndex) + (sequence.muted() ? " muted." : " live.");
                }
            } else if (gUi.mode == InstrumentMode::Synth && gUi.page != ScreenPage::Home) {
                gUi.synthOctave = std::min(2, gUi.synthOctave + 1);
                gUi.status = TextFormat("SYNTH OCTAVE %+i.", gUi.synthOctave);
            } else if (gUi.mode == InstrumentMode::Drum && gUi.page == ScreenPage::Drum) {
                gUi.drumPadMuteMode = !gUi.drumPadMuteMode;
                gUi.status = gUi.drumPadMuteMode
                    ? "DRUM PAD MUTE ON: keys 01-16 toggle sequencer lanes."
                    : "DRUM PAD MUTE OFF: keys 01-16 audition pads.";
            } else if (gUi.page == ScreenPage::Edit && gUi.mode == InstrumentMode::Sampler) {
                t.mono = !t.mono;
                t.sampler.setMonophonic(t.mono);
                gUi.status = std::string("SAMPLE ") + trackLetter(gUi.activeTrack) + (t.mono ? " MONO." : " POLY.");
            }
        }

        // Mouse waveform manipulation remains as a desktop convenience; hardware zoom is auto-centred.
        if (gUi.mode == InstrumentMode::Sampler && !t.sample.empty() && gUi.page == ScreenPage::Edit) {
            const Rectangle waveform{screen.x + 7.0f, screen.y + 28.0f, screen.width - 14.0f, screen.height - 86.0f};
            const Vector2 mouse = GetMousePosition();
            if (CheckCollisionPointRec(mouse, waveform)) {
                if (mouseWheel != 0.0f) {
                    const double rel = std::clamp((mouse.x - waveform.x) / waveform.width, 0.0f, 1.0f);
                    const std::size_t span = t.viewEnd > t.viewStart ? t.viewEnd - t.viewStart : t.sample.frames();
                    const std::size_t anchor = t.viewStart + static_cast<std::size_t>(rel * span);
                    zoomView(t, mouseWheel > 0.0f ? 0.78 : 1.28, anchor);
                }
                if (IsMouseButtonPressed(MOUSE_BUTTON_LEFT)) {
                    const double rel = std::clamp((mouse.x - waveform.x) / waveform.width, 0.0f, 1.0f);
                    const std::size_t span = t.viewEnd > t.viewStart ? t.viewEnd - t.viewStart : t.sample.frames();
                    const std::size_t frame = std::min(t.sample.frames(), t.viewStart + static_cast<std::size_t>(rel * span));
                    const bool moveEnd = IsKeyDown(KEY_LEFT_SHIFT) || IsKeyDown(KEY_RIGHT_SHIFT);
                    if (gUi.editStage == EditStage::Trim) {
                        const long long old = static_cast<long long>(moveEnd ? t.masterEnd : t.masterStart);
                        nudgeMasterBoundary(static_cast<long long>(frame) - old, moveEnd);
                    } else {
                        setSliceBoundaryAbsolute(frame, moveEnd);
                    }
                }
                if (IsMouseButtonPressed(MOUSE_BUTTON_RIGHT)) {
                    gUi.panning = true;
                    gUi.panAnchorMouse = mouse;
                    gUi.panAnchorStart = t.viewStart;
                    gUi.panAnchorEnd = t.viewEnd;
                }
            }
        }
        if (gUi.panning && IsMouseButtonDown(MOUSE_BUTTON_RIGHT) && !t.sample.empty()) {
            const float dx = GetMousePosition().x - gUi.panAnchorMouse.x;
            const std::size_t span = gUi.panAnchorEnd - gUi.panAnchorStart;
            const long long delta = static_cast<long long>(-dx / std::max(1.0f, screen.width - 14.0f) * span);
            t.viewStart = gUi.panAnchorStart;
            t.viewEnd = gUi.panAnchorEnd;
            panView(t, delta);
        }
        if (IsMouseButtonReleased(MOUSE_BUTTON_RIGHT)) gUi.panning = false;

        if (gUi.page != ScreenPage::Home && !(gUi.page == ScreenPage::Seq && gUi.seqToolsOpen) && buttonPressed(topButtons[0])) {
            if (gUi.page == ScreenPage::Seq) quantizeActiveSequencerTrack();
            else cycleQuickMixerFx();
        }
        if (gUi.page == ScreenPage::Seq) {
            const auto selGesture = buttonGesture(topButtons[1], seqSelHold);
            if (selGesture == ButtonGesture::LongPress) {
                undoLastSequencerEdit();
            } else if (selGesture == ButtonGesture::ShortPress) {
                if (gUi.seqToolsOpen) executeSelectedSeqTool();
                else clearCurrentSequencerStep();
            }
        } else if (buttonPressed(topButtons[1])) {
            if (gUi.page == ScreenPage::Home) {
                enterInstrumentMode(gUi.homeSelection);
            } else if (gUi.mode == InstrumentMode::Synth) {
                if (gUi.page == ScreenPage::Global) {
                    const auto perfMode = gSynthPerf.config.mode();
                    if ((perfMode == fm1::SynthPlayMode::Chord || perfMode == fm1::SynthPlayMode::Arp) &&
                        !gSynth.monophonic()) {
                        gUi.status = "CHORD / ARP needs the engine in POLY voice mode.";
                    } else {
                        gSynth.setMonophonic(!gSynth.monophonic());
                        gUi.status = gSynth.monophonic() ? "SYNTH MONO." : "SYNTH POLY (12 voices).";
                    }
                } else if (gUi.page == ScreenPage::Arp) {
                    captureHeldUserChord();
                } else if (gUi.page == ScreenPage::Synth) {
                    selectSynthOperator(1);
                }
            } else if (gUi.mode == InstrumentMode::Mixer && gUi.page == ScreenPage::Mixer) {
                gUi.status = std::string("MIXER ") + mixerViewLabel(gUi.mixerView) + ": white keys mute A/B/C/FM/DR.";
            } else if (gUi.mode == InstrumentMode::Sampler && gUi.page == ScreenPage::Edit &&
                       t.chopMode == ChopMode::Manual && gUi.punchArmed) {
                undoLastManualMarker();
            }
        }
        if (gUi.page != ScreenPage::Home && !(gUi.page == ScreenPage::Seq && gUi.seqToolsOpen) && buttonPressed(topButtons[2])) {
            if (gUi.mode == InstrumentMode::Synth)
                setPage(ScreenPage::Env, "SYNTH ENV: SELECT stage, K1 rate, K2 level.");
            else if (gUi.mode == InstrumentMode::Sampler)
                setPage(ScreenPage::Env, "Sampler ENV reserved for later.");
            else gUi.status = std::string(modeLabel(gUi.mode)) + ": ENV not used on this page.";
        }
        if (gUi.page != ScreenPage::Home && !(gUi.page == ScreenPage::Seq && gUi.seqToolsOpen) && buttonPressed(topButtons[3])) {
            if (gUi.mode == InstrumentMode::Synth)
                setPage(ScreenPage::Lfo, "SYNTH LFO: rate / depth / feedback / level.");
            else if (gUi.mode == InstrumentMode::Sampler)
                setPage(ScreenPage::Lfo, "Sampler LFO reserved for later.");
            else gUi.status = std::string(modeLabel(gUi.mode)) + ": LFO not used on this page.";
        }
        if (gUi.page != ScreenPage::Home && !(gUi.page == ScreenPage::Seq && gUi.seqToolsOpen) && buttonPressed(topButtons[4])) {
            if (gUi.page == ScreenPage::Seq && activeSequencerTrackIndex() == kSynthSeqTrack) {
                gUi.synthSeqNoteEdit = !gUi.synthSeqNoteEdit;
                if (gUi.synthSeqNoteEdit) {
                    syncSynthEventCursorToVisibleStep();
                    gUi.status = "FM NOTE EDIT: K2 selects event, K4 changes note length.";
                } else {
                    gUi.status = "FM STEP EDIT: K2 selects step, K4 sets entry velocity.";
                }
            } else if (gUi.mode == InstrumentMode::Synth) setPage(ScreenPage::Synth, "SYNTH main edit.");
            else if (gUi.mode == InstrumentMode::Drum) setPage(ScreenPage::Drum, "DRUM pad edit.");
            else if (gUi.mode == InstrumentMode::Mixer) cycleMixerStripView();
            else setPage(ScreenPage::Edit, "Sample trim / chop edit.");
        }
        if (gUi.page == ScreenPage::Seq) {
            const auto gloGesture = buttonGesture(topButtons[5], seqGloHold);
            if (gloGesture == ButtonGesture::LongPress) {
                gUi.seqToolsOpen = !gUi.seqToolsOpen;
                gUi.status = gUi.seqToolsOpen
                    ? TextFormat("SEQ TOOLS: %s selected - SELECT chooses, SEL executes.", seqToolLabel(gUi.seqTool))
                    : "SEQ TOOLS closed.";
            } else if (gloGesture == ButtonGesture::ShortPress) {
                if (gUi.seqToolsOpen) gUi.status = "SEQ TOOLS: hold GLO to close, or SEL to execute.";
                else cycleCountIn();
            }
        } else if (gUi.page != ScreenPage::Home && buttonPressed(topButtons[5])) {
            if (gUi.mode == InstrumentMode::Sampler || gUi.mode == InstrumentMode::Synth)
                setPage(ScreenPage::Global, gUi.mode == InstrumentMode::Synth ? "SYNTH global / voice mode." : "Global sampler settings placeholder.");
            else if (gUi.mode == InstrumentMode::Mixer)
                openMixerMasterFx();
            else
                gUi.status = std::string(modeLabel(gUi.mode)) + ": global options reserved.";
        }

        if (buttonPressed(bottomButtons[0])) {
            gUi.homeSelection = gUi.mode;
            setPage(ScreenPage::Home, "HOME: choose SAMPLER / SYNTH / DRUM / MIXER.");
        }
        const auto saveGesture = buttonGesture(bottomButtons[1], saveHold);
        if (saveGesture == ButtonGesture::LongPress)
            gUi.status = loadProjectFromDefaultSlot();
        else if (saveGesture == ButtonGesture::ShortPress)
            gUi.status = saveProjectToDefaultSlot();
        if (gUi.page != ScreenPage::Home && !(gUi.page == ScreenPage::Seq && gUi.seqToolsOpen) && buttonPressed(bottomButtons[2])) {
            if (gUi.page == ScreenPage::Seq) toggleClickTrack();
            else if (gUi.mode == InstrumentMode::Synth)
                setPage(ScreenPage::Arp, "SYNTH PERFORMANCE: POLY / MONO / CHORD / ARP.");
            else if (gUi.mode == InstrumentMode::Sampler)
                setPage(ScreenPage::Arp, "Sampler note repeat / stutter reserved.");
            else
                gUi.status = std::string(modeLabel(gUi.mode)) + ": ARP button not assigned here.";
        }
        if (gUi.page != ScreenPage::Home && buttonPressed(bottomButtons[3])) {
            if (gUi.page == ScreenPage::Seq) {
                const auto returnPage = seqReturnPageForCurrentMode();
                setPage(returnPage, TextFormat("BACK TO %s %s.", modeLabel(gUi.mode), screenPageLabel(returnPage)));
            } else if (gUi.mode != InstrumentMode::Mixer) {
                setPage(ScreenPage::Seq, TextFormat("SEQ %s: shared transport, local grid/swing.", sequencerTrackLabel(activeSequencerTrackIndex())));
            } else {
                gUi.status = "MIXER has no sequence lane - choose SAMPLER / SYNTH / DRUM.";
            }
        }
        if (buttonPressed(bottomButtons[4])) toggleGlobalTransport();
        if (gUi.page != ScreenPage::Home && !(gUi.page == ScreenPage::Seq && gUi.seqToolsOpen) && buttonPressed(bottomButtons[5])) {
            if (gUi.page == ScreenPage::Seq) {
                cycleRecordActionMode();
            } else if (gUi.mode == InstrumentMode::Sampler && gUi.page == ScreenPage::Edit) {
                auto& at = activeTrack();
                if (at.chopMode != ChopMode::Manual) setChopMode(at, ChopMode::Manual);
                gUi.editStage = EditStage::Chop;
                gUi.punchArmed = !gUi.punchArmed;
                if (gUi.punchArmed) {
                    at.manualPunchStarted = false;
                    at.manualNextKey = 0;
                    at.manualCueKey = kMaxSlices;
                    showManualCaptureView(at);
                    gUi.status = "MAN REC armed. Hit S01 to start, then S02..S24.";
                } else {
                    gUi.status = "MAN PUNCH disarmed.";
                }
            } else {
                gUi.status = std::string(modeLabel(gUi.mode)) + ": REC belongs to the shared SEQ page.";
            }
        }

        const auto slices = snapshotSlices(activeTrack());
        bool seqRunning = false, seqCountInActive = false, seqRecordArmed = false, seqMuted = false, seqClick = false;
        float seqBpm = 90.0f, seqSwing = 50.0f;
        std::size_t seqLength = 16, seqEdit = 0;
        int seqVelocity = 110, seqGridIndex = 1;
        RecordTimingMode seqRecordMode = RecordTimingMode::Quantized;
        {
            std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
            const auto seqIndex = activeSequencerTrackIndex();
            seqRunning = gSeq.running;
            seqCountInActive = gSeq.countInActive;
            seqRecordMode = gSeq.recordMode;
            seqClick = gSeq.clickEnabled;
            seqBpm = gSeq.engine.bpm();
            seqVelocity = static_cast<int>(gSeq.velocity);
            if (seqIndex < fm1::Sequencer::kTrackCount) {
                const auto& sequence = gSeq.engine.track(seqIndex);
                seqRecordArmed = (gSeq.armedRecordTrack == seqIndex &&
                                  gSeq.workflow.recordMode() != fm1::SequenceRecordMode::Off) ||
                                 (gSeq.recordingActive && gSeq.recordingTrack == seqIndex);
                seqMuted = sequence.muted();
                if (seqIndex == kDrumSeqTrack) {
                    const auto pad = std::min<std::size_t>(gDrums.selectedPad, kDrumPadCount - 1);
                    const auto& lane = gSeq.drums.lane(pad);
                    seqSwing = lane.swing();
                    seqGridIndex = static_cast<int>(lane.grid());
                    seqLength = lane.stepsForPattern(gSeq.drums.patternTicks());
                    seqEdit = std::min(gSeq.drumEditStep[pad], seqLength - 1);
                } else {
                    seqSwing = sequence.swing();
                    seqGridIndex = static_cast<int>(sequence.grid());
                    seqLength = sequence.length();
                    seqEdit = std::min(gSeq.editStep[seqIndex], seqLength - 1);
                }
            }
        }

        BeginDrawing();
        ClearBackground(Color{24, 17, 15, 255});
        DrawRectangleRounded(device, 0.035f, 10, kBodyOrange);
        DrawRectangleRoundedLinesEx(device, 0.035f, 10, 2.0f, Color{116, 39, 24, 255});

        DrawText("M-VAVE", static_cast<int>(device.x + 45.0f * scale), static_cast<int>(device.y + 24.0f * scale),
                 static_cast<int>(18.0f * scale), kCream);
        DrawText("FM-1", static_cast<int>(device.x + 287.0f * scale), static_cast<int>(device.y + 24.0f * scale),
                 static_cast<int>(15.0f * scale), Color{255, 214, 191, 255});
        DrawText("B-BOY EDITION", static_cast<int>(device.x + 760.0f * scale), static_cast<int>(device.y + 25.0f * scale),
                 static_cast<int>(15.0f * scale), kPanelInk);

        drawKnob(masterC, leftKnobR, "MASTER", gMasterVolume.load());
        float selectNorm = 0.0f;
        if (gUi.page == ScreenPage::Home)
            selectNorm = static_cast<float>(static_cast<int>(gUi.homeSelection)) /
                         static_cast<float>(std::max(1, static_cast<int>(InstrumentMode::Count) - 1));
        else if (gUi.page == ScreenPage::Seq)
            selectNorm = gUi.seqToolsOpen
                ? static_cast<float>(static_cast<int>(gUi.seqTool)) / static_cast<float>(std::max(1, static_cast<int>(SeqTool::Count) - 1))
                : static_cast<float>(static_cast<int>(gSeq.workflow.clickDivision())) /
                  static_cast<float>(std::max(1, static_cast<int>(fm1::ClickDivision::Count) - 1));
        else if (gUi.mode == InstrumentMode::Synth) {
            if (gUi.page == ScreenPage::Env) selectNorm = static_cast<float>(gUi.synthEnvStage) / 3.0f;
            else if (gUi.page == ScreenPage::Synth)
                selectNorm = static_cast<float>(gUi.synthSelectedOperator) / 5.0f;
        } else if (gUi.mode == InstrumentMode::Drum && gUi.page == ScreenPage::Drum) {
            selectNorm = static_cast<float>(gDrums.selectedPad) / static_cast<float>(kDrumPadCount - 1);
        } else if (gUi.mode == InstrumentMode::Mixer && gUi.page == ScreenPage::Mixer) {
            if (gUi.mixerView != MixerView::MasterFx)
                selectNorm = mixerViewNormalised(4);
        } else if (gUi.mode == InstrumentMode::Sampler && gUi.page == ScreenPage::Edit) {
            selectNorm = gUi.editStage == EditStage::Chop ? 1.0f : 0.0f;
        }
        drawKnob(selectC, leftKnobR, "SELECT", selectNorm);

        const float seqGridNorm = static_cast<float>(seqGridIndex) /
            static_cast<float>(std::max(1, static_cast<int>(fm1::GridResolution::Count) - 1));
        float presetNorm = 0.0f;
        if (gUi.page == ScreenPage::Seq) presetNorm = seqGridNorm;
        else if (gUi.mode == InstrumentMode::Synth && gUi.page == ScreenPage::Synth)
            presetNorm = static_cast<float>(gSynth.factoryPatchIndex()) /
                         static_cast<float>(fm1::FmSynth::kFactoryPatchCount - 1);
        else if (gUi.mode == InstrumentMode::Synth && gUi.page == ScreenPage::Arp)
            presetNorm = static_cast<float>(static_cast<int>(gSynthPerf.config.arpPattern())) /
                         static_cast<float>(std::max(1, static_cast<int>(fm1::ArpPattern::Count) - 1));
        else if (gUi.mode == InstrumentMode::Mixer && gUi.page == ScreenPage::Mixer &&
                 gUi.mixerView == MixerView::MasterFx)
            presetNorm = std::clamp(gMixerFx.duckAttackMs() / 250.0f, 0.0f, 1.0f);
        else if (gUi.mode == InstrumentMode::Mixer && gUi.page == ScreenPage::Mixer &&
                 gUi.mixerView == MixerView::Duck)
            presetNorm = static_cast<float>(gMixerFx.duckSourcePad()) /
                         static_cast<float>(fm1::MixerFx::kDuckSourcePadCount - 1);
        else if (gUi.mode == InstrumentMode::Sampler && gUi.page == ScreenPage::Edit)
            presetNorm = static_cast<float>(static_cast<int>(activeTrack().chopMode)) / 3.0f;
        drawKnob(presetsC, leftKnobR, "PRESETS", presetNorm);

        const float zoomNorm = activeTrack().sample.empty() || activeTrack().viewEnd <= activeTrack().viewStart
            ? 0.0f : 1.0f - static_cast<float>(activeTrack().viewEnd - activeTrack().viewStart) / static_cast<float>(activeTrack().sample.frames());
        const float seqSwingNorm = (seqSwing - fm1::Sequencer::kMinSwing) /
            (fm1::Sequencer::kMaxSwing - fm1::Sequencer::kMinSwing);
        float algorithmNorm = 0.0f;
        if (gUi.page == ScreenPage::Seq) algorithmNorm = seqSwingNorm;
        else if (gUi.mode == InstrumentMode::Synth && gUi.page == ScreenPage::Synth) algorithmNorm = static_cast<float>(gSynth.patch().algorithm) / 31.0f;
        else if (gUi.mode == InstrumentMode::Mixer && gUi.page == ScreenPage::Mixer && gUi.mixerView == MixerView::MasterFx)
            algorithmNorm = std::clamp((gMixerFx.duckReleaseMs() - 40.0f) / 1160.0f, 0.0f, 1.0f);
        else if (gUi.mode == InstrumentMode::Sampler && gUi.page == ScreenPage::Edit) algorithmNorm = zoomNorm;
        drawKnob(algorithmC, leftKnobR, "ALGORITHM", algorithmNorm);

        const bool synthPanel = gUi.mode == InstrumentMode::Synth && gUi.page != ScreenPage::Home;
        const bool samplerPanel = gUi.mode == InstrumentMode::Sampler && gUi.page == ScreenPage::Edit;
        drawButton(octMinus, "OCT-", gUi.page == ScreenPage::Seq ? seqRecordMode == RecordTimingMode::Quantized
                                                                 : (samplerPanel && activeTrack().linkChops));
        drawButton(octPlus, "OCT+", gUi.page == ScreenPage::Seq ? seqMuted
            : (gUi.mode == InstrumentMode::Drum && gUi.page == ScreenPage::Drum ? gUi.drumPadMuteMode
               : (samplerPanel && activeTrack().mono)));
        const char* octMinusLabel = gUi.page == ScreenPage::Seq ? recordModeLabel(seqRecordMode)
            : (synthPanel ? "OCTAVE" : (samplerPanel ? "LINK" : "--"));
        const char* octPlusLabel = gUi.page == ScreenPage::Seq ? "MUTE"
            : (synthPanel ? TextFormat("%+i", gUi.synthOctave)
               : (gUi.mode == InstrumentMode::Drum && gUi.page == ScreenPage::Drum ? "P.MUTE"
                  : (samplerPanel ? (activeTrack().mono ? "MONO" : "POLY") : "--")));
        DrawText(octMinusLabel, static_cast<int>(octMinus.x + 13.0f * scale), static_cast<int>(octMinus.y + 36.0f * scale),
                 std::max(8, static_cast<int>(9.0f * scale)), kPanelInk);
        DrawText(octPlusLabel, static_cast<int>(octPlus.x + 13.0f * scale), static_cast<int>(octPlus.y + 36.0f * scale),
                 std::max(8, static_cast<int>(9.0f * scale)), kPanelInk);

        if (gUi.page == ScreenPage::Home) {
            drawHomeScreen(screen);
        } else if (gUi.page == ScreenPage::Seq) {
            if (gUi.seqToolsOpen)
                drawPlaceholderScreen(screen, "SEQ TOOLS", seqToolLabel(gUi.seqTool),
                                      "SELECT=CHOOSE  SEL=GO  HOLD SEL=UNDO");
            else
                drawSequencerScreen(screen);
        } else if (gUi.mode == InstrumentMode::Synth &&
                   (gUi.page == ScreenPage::Synth || gUi.page == ScreenPage::Env ||
                    gUi.page == ScreenPage::Lfo || gUi.page == ScreenPage::Arp ||
                    gUi.page == ScreenPage::Global)) {
            drawSynthScreen(screen, gUi.page);
        } else if (gUi.mode == InstrumentMode::Sampler && gUi.page == ScreenPage::Edit) {
            drawSamplerScreen(screen, activeTrack(), slices, seqRunning);
        } else if (gUi.mode == InstrumentMode::Drum && gUi.page == ScreenPage::Drum) {
            drawDrumScreen(screen);
        } else if (gUi.mode == InstrumentMode::Mixer && gUi.page == ScreenPage::Mixer) {
            drawMixerScreen(screen);
        } else if (gUi.page == ScreenPage::Env) {
            drawPlaceholderScreen(screen, "ENV", "Sampler envelope", "planned for later build");
        } else if (gUi.page == ScreenPage::Lfo) {
            drawPlaceholderScreen(screen, "LFO", "Sampler modulation", "planned for later build");
        } else if (gUi.page == ScreenPage::Arp) {
            drawPlaceholderScreen(screen, "ARP", "Sampler note repeat / stutter", "planned performance page");
        } else {
            drawPlaceholderScreen(screen, "GLO", gUi.mode == InstrumentMode::Synth ? "Synth globals" : "Sampler globals",
                                  "storage / MIDI / quality later");
        }

        float n1 = 0.0f, n2 = 0.0f, n3 = 0.5f, n4 = 0.5f;
        const auto& at = activeTrack();
        const char* k1Label = nullptr;
        const char* k2Label = nullptr;
        const char* k3Label = nullptr;
        const char* k4Label = nullptr;
        bool k4Highlighted = false;

        if (gUi.page == ScreenPage::Seq && gUi.seqToolsOpen) {
            n1 = n2 = n3 = n4 = 0.0f;
            k1Label = "K1 --";
            k2Label = "K2 --";
            k3Label = "K3 --";
            k4Label = "K4 --";
        } else if (gUi.page == ScreenPage::Seq) {
            const bool drumSeq = activeSequencerTrackIndex() == kDrumSeqTrack;
            n1 = drumSeq ? static_cast<float>(gSeq.drums.bars() - fm1::DrumPattern::kMinBars) /
                               static_cast<float>(fm1::DrumPattern::kMaxBars - fm1::DrumPattern::kMinBars)
                         : static_cast<float>(seqLength - 1) / 63.0f;
            n2 = seqLength > 1 ? static_cast<float>(seqEdit) / static_cast<float>(seqLength - 1) : 0.0f;
            n3 = (seqBpm - fm1::Sequencer::kMinBpm) / (fm1::Sequencer::kMaxBpm - fm1::Sequencer::kMinBpm);
            const bool fmNoteEdit = activeSequencerTrackIndex() == kSynthSeqTrack && gUi.synthSeqNoteEdit;
            if (fmNoteEdit) {
                const int gate = selectedSynthSeqGatePercent();
                n4 = std::clamp(static_cast<float>(gate - 10) / 190.0f, 0.0f, 1.0f);
                k2Label = "K2 EVENT";
                k4Label = "K4 GATE";
            } else {
                n4 = static_cast<float>(seqVelocity - 1) / 126.0f;
                k2Label = "K2 STEP";
                k4Label = "K4 VEL";
            }
            k1Label = drumSeq ? "K1 BARS" : "K1 LEN";
            k3Label = "K3 BPM";
            k4Highlighted = true;
        } else if (gUi.page == ScreenPage::Home) {
            n1 = n2 = n3 = n4 = 0.0f;
            k1Label = "K1 --";
            k2Label = "K2 --";
            k3Label = "K3 --";
            k4Label = "K4 --";
        } else if (gUi.mode == InstrumentMode::Synth) {
            const auto& patch = gSynth.patch();
            const auto& op = patch.op[gUi.synthSelectedOperator];
            if (gUi.page == ScreenPage::Arp) {
                n1 = static_cast<float>(static_cast<int>(gSynthPerf.config.mode())) /
                     static_cast<float>(std::max(1, static_cast<int>(fm1::SynthPlayMode::Count) - 1));
                n2 = static_cast<float>(static_cast<int>(gSynthPerf.config.chordType())) /
                     static_cast<float>(std::max(1, static_cast<int>(fm1::ChordType::Count) - 1));
                n3 = static_cast<float>(static_cast<int>(gSynthPerf.config.arpGrid())) /
                     static_cast<float>(std::max(1, static_cast<int>(fm1::GridResolution::Count) - 1));
                n4 = static_cast<float>(gSynthPerf.config.gatePercent() - 10) / 90.0f;
                k1Label = "K1 MODE";
                k2Label = "K2 CHORD";
                k3Label = "K3 RATE";
                k4Label = "K4 GATE";
            } else if (gUi.page == ScreenPage::Env) {
                const std::size_t stage = std::min<std::size_t>(gUi.synthEnvStage, 3);
                n1 = static_cast<float>(op.rates[stage]) / 99.0f;
                n2 = static_cast<float>(op.levels[stage]) / 99.0f;
                n3 = static_cast<float>(gUi.synthSelectedOperator) / 5.0f;
                n4 = gSynth.gain() / 1.5f;
                k1Label = "K1 RATE";
                k2Label = "K2 LEVEL";
                k3Label = "K3 OP";
                k4Label = "K4 S.LEVEL";
            } else if (gUi.page == ScreenPage::Lfo) {
                n1 = static_cast<float>(patch.lfoRate) / 99.0f;
                n2 = static_cast<float>(patch.lfoDepth) / 99.0f;
                n3 = static_cast<float>(patch.feedback) / 7.0f;
                n4 = gSynth.gain() / 1.5f;
                k1Label = "K1 LFO RATE";
                k2Label = "K2 LFO DEP";
                k3Label = "K3 FB";
                k4Label = "K4 S.LEVEL";
            } else if (gUi.page == ScreenPage::Synth) {
                n1 = static_cast<float>(op.outputLevel) / 99.0f;
                n2 = static_cast<float>(op.coarse) / 31.0f;
                n3 = static_cast<float>(op.fine) / 99.0f;
                n4 = static_cast<float>(op.detune + 7) / 14.0f;
                k1Label = "K1 OP LEVEL";
                k2Label = "K2 COARSE";
                k3Label = "K3 FINE";
                k4Label = "K4 DETUNE";
            } else {
                n1 = n2 = n3 = n4 = 0.0f;
                k1Label = "K1 --";
                k2Label = "K2 --";
                k3Label = "K3 --";
                k4Label = "K4 --";
            }
            k4Highlighted = gUi.page == ScreenPage::Synth || gUi.page == ScreenPage::Env ||
                            gUi.page == ScreenPage::Lfo || gUi.page == ScreenPage::Arp;
        } else if (gUi.mode == InstrumentMode::Drum && gUi.page == ScreenPage::Drum) {
            if (gDrums.loaded) {
                const auto pad = std::min<std::size_t>(gDrums.selectedPad, kDrumPadCount - 1);
                const auto slice = gDrums.sampler.slice(pad);
                const auto [baseStart, baseEnd] = gDrums.originalRanges[pad];
                const auto span = std::max<std::size_t>(1, baseEnd - baseStart);
                n1 = slice.gain / 2.0f;
                n2 = (slice.semitones + 24.0f) / 48.0f;
                n3 = static_cast<float>(slice.startFrame - baseStart) / static_cast<float>(span);
                n4 = static_cast<float>(slice.endFrame - baseStart) / static_cast<float>(span);
            }
            k1Label = "K1 LEVEL";
            k2Label = "K2 TUNE";
            k3Label = "K3 START";
            k4Label = "K4 END";
            k4Highlighted = true;
        } else if (gUi.page == ScreenPage::Mixer && gUi.mode == InstrumentMode::Mixer) {
            if (gUi.mixerView == MixerView::MasterFx) {
                n1 = static_cast<float>(static_cast<int>(gMixerFx.delayMode())) /
                     static_cast<float>(std::max(1, static_cast<int>(fm1::DelayMode::Count) - 1));
                n2 = gMixerFx.delayFeedback() / 0.88f;
                n3 = gMixerFx.lofiCharacter();
                n4 = gMixerFx.masterCompressor();
                k1Label = "K1 DELAY";
                k2Label = "K2 FEEDBACK";
                k3Label = "K3 LOFI";
                k4Label = "K4 M.COMP";
            } else {
                n1 = mixerViewNormalised(0);
                n2 = mixerViewNormalised(1);
                n3 = mixerViewNormalised(2);
                n4 = mixerViewNormalised(3);
                k1Label = "K1 A";
                k2Label = "K2 B";
                k3Label = "K3 C";
                k4Label = "K4 FM";
            }
            k4Highlighted = true;
        } else if (gUi.mode == InstrumentMode::Sampler && gUi.page == ScreenPage::Edit) {
            if (!at.sample.empty()) {
                if (gUi.editStage == EditStage::Trim) {
                    n1 = static_cast<float>(at.masterStart) / static_cast<float>(at.sample.frames());
                    n2 = static_cast<float>(at.masterEnd) / static_cast<float>(at.sample.frames());
                    n3 = (at.sampler.globalSemitones() + 36.0f) / 72.0f;
                    n4 = at.sampler.globalGain() / 2.0f;
                } else if (at.selectedSlice < at.activeSlices) {
                    const auto& s = slices[at.selectedSlice];
                    n1 = static_cast<float>(s.startFrame) / static_cast<float>(at.sample.frames());
                    n2 = static_cast<float>(s.endFrame) / static_cast<float>(at.sample.frames());
                    n3 = (s.semitones + 36.0f) / 72.0f;
                    n4 = s.gain / 2.0f;
                }
            }
            k1Label = gUi.editStage == EditStage::Trim ? "K1 M.START" : "K1 START";
            k2Label = gUi.editStage == EditStage::Trim ? "K2 M.END" : "K2 END";
            k3Label = gUi.editStage == EditStage::Trim ? "K3 M.TUNE" : "K3 TUNE";
            k4Label = gUi.editStage == EditStage::Trim ? "K4 T.LEVEL" : "K4 LEVEL";
            k4Highlighted = true;
        } else {
            n1 = n2 = n3 = n4 = 0.0f;
            k1Label = "K1 --";
            k2Label = "K2 --";
            k3Label = "K3 --";
            k4Label = "K4 --";
        }
        drawKnob(kC[0], kR, k1Label, n1, true);
        drawKnob(kC[1], kR, k2Label, n2, true);
        drawKnob(kC[2], kR, k3Label, n3, true);
        drawKnob(kC[3], kR, k4Label, n4, k4Highlighted);

        const bool synthContext = gUi.mode == InstrumentMode::Synth && gUi.page != ScreenPage::Home;
        const bool selLit = gUi.page == ScreenPage::Home ? true
            : (gUi.page == ScreenPage::Seq ? (gUi.seqToolsOpen || gSeqUndo.valid)
               : (synthContext ? ((gUi.page == ScreenPage::Global && gSynth.monophonic()) ||
                                  (gUi.page == ScreenPage::Arp && gSynthPerf.config.chordType() == fm1::ChordType::User))
                               : (gUi.mode == InstrumentMode::Sampler && gUi.page == ScreenPage::Edit ? at.linkChops
                                  : (gUi.mode == InstrumentMode::Drum && gUi.page == ScreenPage::Drum))));
        drawButton(topButtons[0], "FX", gUi.mode == InstrumentMode::Mixer && gUi.page == ScreenPage::Mixer &&
                   (gUi.mixerView == MixerView::DelaySend || gUi.mixerView == MixerView::LofiSend));
        drawButton(topButtons[1], "SEL", selLit);
        drawButton(topButtons[2], "ENV", gUi.page == ScreenPage::Env);
        drawButton(topButtons[3], "LFO", gUi.page == ScreenPage::Lfo);
        drawButton(topButtons[4], "EDIT", gUi.page == ScreenPage::Edit || gUi.page == ScreenPage::Synth ||
                   gUi.page == ScreenPage::Drum ||
                   (gUi.mode == InstrumentMode::Mixer && (gUi.mixerView == MixerView::Filter ||
                    gUi.mixerView == MixerView::Compressor || gUi.mixerView == MixerView::Duck)) ||
                   (gUi.page == ScreenPage::Seq && activeSequencerTrackIndex() == kSynthSeqTrack && gUi.synthSeqNoteEdit));
        drawButton(topButtons[5], "GLO", gUi.page == ScreenPage::Global ||
                   (gUi.mode == InstrumentMode::Mixer && gUi.mixerView == MixerView::MasterFx) ||
                   (gUi.page == ScreenPage::Seq &&
                    (gUi.seqToolsOpen || gSeq.workflow.countInBars() != fm1::CountInBars::Off)));
        drawButton(bottomButtons[0], "HOME", gUi.page == ScreenPage::Home);
        drawButton(bottomButtons[1], "SAVE", false);
        drawButton(bottomButtons[2], "ARP", gUi.page == ScreenPage::Seq ? seqClick : gUi.page == ScreenPage::Arp);
        drawButton(bottomButtons[3], "SEQ", gUi.page == ScreenPage::Seq);
        drawButton(bottomButtons[4], "PLAY/STOP", seqRunning || seqCountInActive);
        drawButton(bottomButtons[5], "REC", gUi.page == ScreenPage::Seq ? seqRecordArmed
                                                    : (gUi.mode == InstrumentMode::Sampler && gUi.page == ScreenPage::Edit ? gUi.punchArmed : false), true);

        drawPiano(pianoKeys, at);

        const int statusSize = std::max(10, static_cast<int>(12.0f * scale));
        DrawText(gUi.status.c_str(), static_cast<int>(device.x + 48.0f * scale),
                 static_cast<int>(device.y + 708.0f * scale), statusSize, kCream);
        const char* footer = nullptr;
        if (gUi.page == ScreenPage::Home)
            footer = "HOME: SELECT=MODE  SEL=ENTER  PLAY/STOP=GLOBAL";
        else if (gUi.page == ScreenPage::Seq)
            footer = gUi.seqToolsOpen
                ? "SEQ TOOLS: SELECT=HALF/DOUBLE  SEL=EXECUTE  HOLD SEL=UNDO  HOLD GLO=BACK"
                : (activeSequencerTrackIndex() == kSynthSeqTrack
                    ? "SEQ FM: HOLD SEL=UNDO  HOLD GLO=TOOLS  EDIT=NOTE LENGTH  REC=REC/OVR/WAIT"
                    : "SEQ: HOLD SEL=UNDO  HOLD GLO=TOOLS  REC=REC/OVR/WAIT  OCT-=QNTZ MODE");
        else if (gUi.mode == InstrumentMode::Synth) {
            if (gUi.page == ScreenPage::Arp)
                footer = "SYNTH PERF: PRESETS=ARP PAT K1=MODE K2=CHORD K3=RATE K4=GATE SEL=CAPTURE";
            else if (gUi.page == ScreenPage::Env)
                footer = "SYNTH ENV: SELECT=STAGE K1=RATE K2=LEVEL K3=OP K4=S.LEVEL  OCT=RANGE";
            else if (gUi.page == ScreenPage::Lfo)
                footer = "SYNTH LFO: K1=RATE K2=DEPTH K3=FB K4=S.LEVEL  OCT=RANGE";
            else if (gUi.page == ScreenPage::Global)
                footer = "SYNTH GLO: SEL=MONO/POLY  KEYBED=PLAY  OCT=RANGE  OTHER EDIT CONTROLS SAFE";
            else
                footer = "SYNTH: PRESETS=PATCH ALG=ALGORITHM SELECT=OP ENV/LFO=EDIT OCT=RANGE";
        } else if (gUi.mode == InstrumentMode::Drum)
            footer = gUi.drumPadMuteMode && gUi.page == ScreenPage::Drum
                ? "DRUM PAD MUTE: KEYS 01-16=TOGGLE LANES  OCT+=EXIT  TAILS KEEP RINGING"
                : "DRUM: 16 ONE-SHOTS  OCT+=PAD MUTE  SELECT=PAD K1=LEVEL K2=TUNE K3=START K4=END";
        else if (gUi.mode == InstrumentMode::Mixer)
            footer = gUi.fxQuickActive
                ? "QUICK FX: FX=NEXT/RETURN  K1=A K2=B K3=C K4=FM SELECT=DR  WHITE KEYS=MUTE"
                : "MIXER: WHITE KEYS=MUTE A/B/C/FM/DR  EDIT=STRIP  FX=FX1>FX2>RETURN  GLO=MASTER";
        else if (gUi.mode == InstrumentMode::Sampler && gUi.page == ScreenPage::Edit)
            footer = "SELECT=TRIM/CHOP  PRESETS=8/16/24/MAN  OCT-=LINK  OCT+=MONO/POLY  MAN+REC: SEL=UNDO";
        else
            footer = "SAMPLER UTILITY: EDIT/SEQ/HOME=NAV  MASTER + PLAY/STOP=GLOBAL  EDIT CONTROLS SAFE";
        DrawText(footer, static_cast<int>(device.x + 565.0f * scale), static_cast<int>(device.y + 708.0f * scale),
                 std::max(8, static_cast<int>(9.0f * scale)), kPanelInk);

        EndDrawing();
    }

    StopAudioStream(stream);
    UnloadAudioStream(stream);
    CloseAudioDevice();
    CloseWindow();
    return 0;
}
