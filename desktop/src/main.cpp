#include "fm1/Sampler.h"
#include "fm1/Sequencer.h"
#include "fm1/WavFile.h"

#include "raylib.h"

#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cctype>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <iomanip>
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
constexpr std::size_t kTrackCount = 3;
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

std::recursive_mutex gAudioMutex;
std::atomic<float> gMasterVolume{0.82f};

enum class ChopMode : int { Equal8 = 0, Equal16, Equal24, Manual };
enum class ScreenPage : int { Home = 0, Edit, Fx, Env, Lfo, Arp, Seq, Global };
enum class EditStage : int { Trim = 0, Chop };
enum class AuditionMode : int { None = 0, Pre, Gate, OneShot, Loop, Tail };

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
};

struct UiState {
    std::size_t activeTrack = 0;
    ScreenPage page = ScreenPage::Edit;
    EditStage editStage = EditStage::Trim;
    bool punchArmed = false;
    bool autoAudition = true;
    bool panning = false;
    Vector2 panAnchorMouse{};
    std::size_t panAnchorStart = 0;
    std::size_t panAnchorEnd = 0;
    int auditionKeyCode = 0;
    bool auditionFromMouse = false;
    std::string status = "Drop audio onto SAMPLE A to begin.";
};

std::array<TrackState, kTrackCount> gTracks;
UiState gUi;

enum class RecordTimingMode : int { Quantized = 0, Free, CurrentStep };

struct SequencerState {
    fm1::Sequencer engine;
    std::array<std::size_t, kTrackCount> editStep{};
    bool running = false;
    bool recordArmed = false;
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

SequencerState gSeq;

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

TrackState& activeTrack() { return gTracks[gUi.activeTrack]; }
const TrackState& activeTrackConst() { return gTracks[gUi.activeTrack]; }

const char* trackLetter(std::size_t index) {
    static constexpr std::array<const char*, 3> labels{"A", "B", "C"};
    return labels[std::min<std::size_t>(index, 2)];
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

std::size_t sequencerTrackStep(std::size_t trackIndex, std::uint64_t globalTick) {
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
    const double period = static_cast<double>(gSeq.engine.patternTicks(trackIndex));
    if (period <= 0.0) return 0.0;
    double tick = std::fmod(transportTickPosition(), period);
    if (tick < 0.0) tick += period;
    return tick;
}

void triggerClick(bool accent) {
    if (!gSeq.clickEnabled) return;
    gSeq.clickFramesTotal = std::max(1U, static_cast<unsigned int>(kOutputSampleRate * 0.028));
    gSeq.clickFramesRemaining = gSeq.clickFramesTotal;
    gSeq.clickPhase = 0.0;
    gSeq.clickFrequency = accent ? 1900.0 : 1250.0;
    gSeq.clickAmplitude = accent ? 0.22f : 0.14f;
}

void triggerSequencerTick(std::uint64_t globalTick) {
    if ((globalTick % fm1::Sequencer::kPpqn) == 0U)
        triggerClick((globalTick % (fm1::Sequencer::kPpqn * 4ULL)) == 0U);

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
}

void stopGlobalTransport(bool resetPosition = true) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    gSeq.running = false;
    gSeq.recordArmed = false;
    gSeq.clickFramesRemaining = 0;

    // PLAY/STOP is the hardware-wide transport/panic control. STOP silences
    // sequencer voices and any edit/audition playback, regardless of page.
    for (auto& t : gTracks) {
        t.sampler.stopAllVoices();
        t.previewPlaying.store(false);
        t.auditionMode = AuditionMode::None;
        t.auditionGateHeld = false;
    }
    gUi.auditionKeyCode = 0;
    gUi.auditionFromMouse = false;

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

    // If transport OR an edit audition is currently sounding, PLAY/STOP means
    // STOP. This keeps the physical button dependable as a global silence key.
    if (gSeq.running || anyPreviewPlaying()) {
        stopGlobalTransport(true);
        gUi.status = "GLOBAL STOP.";
        return;
    }

    // Starting transport always begins cleanly from tick zero. Keybed/manual
    // audition remains independent and can be started again from its own keys.
    for (auto& t : gTracks) {
        t.sampler.stopAllVoices();
        t.previewPlaying.store(false);
        t.auditionMode = AuditionMode::None;
        t.auditionGateHeld = false;
    }
    gUi.auditionKeyCode = 0;
    gUi.auditionFromMouse = false;
    gSeq.running = true;
    gSeq.globalTick = 0;
    gSeq.phaseFrames = 0.0;
    gSeq.clickFramesRemaining = 0;
    triggerSequencerTick(0);
    gUi.status = TextFormat("GLOBAL PLAY %.0f BPM.", gSeq.engine.bpm());
}

void setSequencerLength(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& sequence = gSeq.engine.track(gUi.activeTrack);
    const int current = static_cast<int>(sequence.length());
    sequence.setLength(static_cast<std::size_t>(std::clamp(current + delta, 1, static_cast<int>(fm1::SequenceTrack::kMaxSteps))));
    gSeq.editStep[gUi.activeTrack] = std::min(gSeq.editStep[gUi.activeTrack], sequence.length() - 1);
    const double beats = static_cast<double>(sequence.length() * sequence.ticksPerStep()) / fm1::Sequencer::kPpqn;
    gUi.status = TextFormat("SEQ %s length %02i steps (%.2f beats).", trackLetter(gUi.activeTrack),
                            static_cast<int>(sequence.length()), beats);
}

void nudgeSequencerEditStep(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto length = gSeq.engine.track(gUi.activeTrack).length();
    if (length == 0) return;
    int next = static_cast<int>(gSeq.editStep[gUi.activeTrack]) + delta;
    while (next < 0) next += static_cast<int>(length);
    next %= static_cast<int>(length);
    gSeq.editStep[gUi.activeTrack] = static_cast<std::size_t>(next);
    gUi.status = TextFormat("SEQ %s step %02i/%02i.", trackLetter(gUi.activeTrack), next + 1, static_cast<int>(length));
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

void cycleSequencerGrid(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const int count = static_cast<int>(fm1::GridResolution::Count);
    auto& sequence = gSeq.engine.track(gUi.activeTrack);
    int grid = static_cast<int>(sequence.grid());
    grid = (grid + delta) % count;
    if (grid < 0) grid += count;
    sequence.setGrid(static_cast<fm1::GridResolution>(grid));
    gSeq.editStep[gUi.activeTrack] = std::min(gSeq.editStep[gUi.activeTrack], sequence.length() - 1);
    gUi.status = TextFormat("SEQ %s GRID %s (%u ticks/step).", trackLetter(gUi.activeTrack),
                            sequence.gridLabel(), sequence.ticksPerStep());
}

void nudgeSequencerSwing(int delta) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& sequence = gSeq.engine.track(gUi.activeTrack);
    sequence.setSwing(sequence.swing() + static_cast<float>(delta));
    if (sequence.swingApplies())
        gUi.status = TextFormat("SEQ %s SWING %.0f%%.", trackLetter(gUi.activeTrack), sequence.swing());
    else
        gUi.status = TextFormat("SEQ %s SWING %.0f%% stored; triplet grid already supplies triplet feel.",
                                trackLetter(gUi.activeTrack), sequence.swing());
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

void toggleClickTrack() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    gSeq.clickEnabled = !gSeq.clickEnabled;
    if (!gSeq.clickEnabled) gSeq.clickFramesRemaining = 0;
    gUi.status = gSeq.clickEnabled ? "CLICK ON: quarter-note metronome." : "CLICK OFF.";
}

void quantizeActiveSequencerTrack() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto result = gSeq.engine.quantizeTrack(gUi.activeTrack);
    gUi.status = TextFormat("APPLY Q %s: %i snapped, %i collision%s -> %s SW%.0f.",
                            trackLetter(gUi.activeTrack), static_cast<int>(result.moved),
                            static_cast<int>(result.collisions), result.collisions == 1 ? "" : "s",
                            gSeq.engine.gridLabel(gUi.activeTrack), gSeq.engine.swing(gUi.activeTrack));
}

void clearCurrentSequencerStep() {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& sequence = gSeq.engine.track(gUi.activeTrack);
    const std::size_t step = std::min(gSeq.editStep[gUi.activeTrack], sequence.length() - 1);
    sequence.clearEvent(step);
    gUi.status = TextFormat("SEQ %s step %02i cleared.", trackLetter(gUi.activeTrack), static_cast<int>(step + 1));
}

void sequencerKeyHit(std::size_t sliceIndex) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    auto& samplerTrack = activeTrack();
    if (samplerTrack.sample.empty() || sliceIndex >= samplerTrack.activeSlices) return;

    samplerTrack.selectedSlice = sliceIndex;
    samplerTrack.sampler.noteOn(sliceIndex, static_cast<float>(gSeq.velocity) / 127.0f);

    auto& sequence = gSeq.engine.track(gUi.activeTrack);
    std::size_t step = std::min(gSeq.editStep[gUi.activeTrack], sequence.length() - 1);

    if (gSeq.running && gSeq.recordArmed) {
        const double patternTick = currentPatternTick(gUi.activeTrack);
        std::int16_t timingTicks = 0;
        bool freeTiming = false;

        if (gSeq.recordMode == RecordTimingMode::Quantized) {
            step = gSeq.engine.nearestGridStep(gUi.activeTrack, patternTick);
        } else if (gSeq.recordMode == RecordTimingMode::Free) {
            step = gSeq.engine.nearestStraightStep(gUi.activeTrack, patternTick);
            timingTicks = gSeq.engine.freeTimingOffset(gUi.activeTrack, step, patternTick);
            freeTiming = true;
        } else {
            step = sequencerTrackStep(gUi.activeTrack, gSeq.globalTick);
        }

        gSeq.editStep[gUi.activeTrack] = step;
        const auto rawTick = static_cast<std::uint16_t>(std::llround(patternTick));
        sequence.setEvent(step, sliceIndex, gSeq.velocity, timingTicks, freeTiming, rawTick);
        if (freeTiming)
            gUi.status = TextFormat("REC FREE: S%02i -> step %02i  %+it.", static_cast<int>(sliceIndex + 1),
                                    static_cast<int>(step + 1), static_cast<int>(timingTicks));
        else
            gUi.status = TextFormat("REC %s: S%02i -> step %02i.", recordModeLabel(gSeq.recordMode),
                                    static_cast<int>(sliceIndex + 1), static_cast<int>(step + 1));
    } else if (!gSeq.running) {
        sequence.setEvent(step, sliceIndex, gSeq.velocity, 0, false);
        gUi.status = TextFormat("SEQ %s step %02i = S%02i.", trackLetter(gUi.activeTrack),
                                static_cast<int>(step + 1), static_cast<int>(sliceIndex + 1));
    }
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
    for (auto& t : gTracks) t.sampler.renderAdd(output, frames, kOutputSampleRate);

    for (auto& t : gTracks) {
        if (t.sample.empty() || !t.previewPlaying.load()) continue;
        const double masterPitchRatio = std::pow(2.0, static_cast<double>(t.sampler.globalSemitones()) / 12.0);
        const double increment = (static_cast<double>(t.sample.sampleRate) / static_cast<double>(kOutputSampleRate)) * masterPitchRatio;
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
            output[frame] += value * 0.75f * t.sampler.globalGain();
            t.previewPosition += increment;
        }
    }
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

        if (gSeq.running) {
            const double tickFrames = gSeq.engine.framesPerTick(kOutputSampleRate);
            if (tickFrames > 0.0) {
                const double remaining = std::max(0.0, tickFrames - gSeq.phaseFrames);
                const auto framesToBoundary = static_cast<unsigned int>(std::max(1.0, std::ceil(remaining)));
                chunk = std::min(chunk, framesToBoundary);
            }
        }

        renderAudioChunk(output + rendered, chunk);
        renderClickTrack(output + rendered, chunk);
        rendered += chunk;

        if (gSeq.running) {
            const double tickFrames = gSeq.engine.framesPerTick(kOutputSampleRate);
            if (tickFrames > 0.0) {
                gSeq.phaseFrames += chunk;
                while (gSeq.phaseFrames + 1e-9 >= tickFrames) {
                    gSeq.phaseFrames -= tickFrames;
                    ++gSeq.globalTick;
                    triggerSequencerTick(gSeq.globalTick);
                }
            }
        }
    }

    for (unsigned int frame = 0; frame < frames; ++frame)
        output[frame] = std::clamp(output[frame] * gMasterVolume.load(), -1.0f, 1.0f);
}

std::string loadSampleIntoActiveTrack(const std::string& path) {
    try {
        auto loaded = loadWithRaylib(path);
        auto& t = activeTrack();
        const auto frames = loaded.frames();
        const auto rate = loaded.sampleRate;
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
        t.sourceName = fileNameOnly(path);
        rebuildChops(t);
        gUi.editStage = EditStage::Trim;
        gUi.page = ScreenPage::Edit;
        gUi.punchArmed = false;

        std::ostringstream message;
        message << "Loaded " << t.sourceName << " into SAMPLE " << trackLetter(gUi.activeTrack)
                << "  " << rate << "Hz  " << std::fixed << std::setprecision(2)
                << (rate == 0 ? 0.0 : static_cast<double>(frames) / rate) << "s";
        return message.str();
    } catch (const std::exception& e) {
        return std::string("Could not load audio: ") + e.what();
    }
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
    static constexpr std::array<const char*, 11> upperLabels = {
        "OP1", "OP2", "OP3", "OP4", "OP5", "OP6", "PIT", "GLO", "MONO", "POLY", ""
    };

    int seqAssignedSlice = -1;
    const bool manualCapture = gUi.page != ScreenPage::Seq && gUi.editStage == EditStage::Chop &&
                               gUi.punchArmed && t.chopMode == ChopMode::Manual;
    const std::size_t manualExpected = manualCapture ? manualExpectedKey(t) : kMaxSlices;
    if (gUi.page == ScreenPage::Seq) {
        std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
        const auto& sequence = gSeq.engine.track(gUi.activeTrack);
        const std::size_t step = std::min(gSeq.editStep[gUi.activeTrack], sequence.length() - 1);
        const auto& event = sequence.event(step);
        if (event.active) seqAssignedSlice = static_cast<int>(event.sliceIndex);
    }

    for (const auto& key : keys) {
        if (!key.upper) continue;
        const float ledY = key.rect.y + key.rect.height + 10.0f;
        bool selected = false;
        if (key.index < kMaxSlices) {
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
        const bool trackKey = key.index >= kMaxSlices;
        const bool sliceAssigned = !trackKey && key.index < t.activeSlices;
        const bool trimContext = gUi.page != ScreenPage::Seq && gUi.editStage == EditStage::Trim;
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
        Color fill = key.upper ? Color{148, 52, 34, 255} : Color{161, 57, 35, 255};
        if (!sliceAssigned && !trackKey) fill = Color{130, 48, 34, 255};
        if (capturedManualKey) fill = Color{72, 51, 31, 255};
        if (cueManualKey) fill = Color{91, 78, 62, 255};
        if (expectedManualKey) fill = Color{187, 69, 42, 255};
        if (trackKey) fill = selected ? Color{58, 44, 35, 255} : Color{83, 46, 37, 255};
        if (selected && !trackKey && !expectedManualKey && !cueManualKey) fill = Color{72, 51, 31, 255};

        DrawRectangleRounded(key.rect, 0.46f, 10, fill);
        DrawRectangleRoundedLinesEx(key.rect, 0.46f, 10, expectedManualKey ? 3.0f : (cueManualKey ? 2.5f : (selected ? 2.0f : 1.0f)),
                                    expectedManualKey ? Color{239, 80, 67, 255}
                                                      : (cueManualKey ? kCream : (selected ? kMarker : Color{111, 40, 29, 255})));
        Rectangle stripe{key.rect.x + key.rect.width * 0.47f, key.rect.y + key.rect.height * 0.23f,
                         std::max(2.0f, key.rect.width * 0.07f), key.rect.height * 0.45f};
        DrawRectangleRounded(stripe, 0.8f, 4, trackKey ? Color{236, 218, 196, 185}
                                                       : (sliceAssigned ? Color{229, 190, 166, 210} : Color{174, 112, 91, 160}));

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
            const char* label = TextFormat("%02i", static_cast<int>(key.index + 1));
            DrawText(label, static_cast<int>(key.rect.x + 4.0f), static_cast<int>(key.rect.y + key.rect.height - 13.0f), fs,
                     Color{242, 221, 206, 220});
        }
    }

    DrawText(gUi.page == ScreenPage::Seq ? "SEQ TRACK A / B / C" : "SAMPLE A / B / C",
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

void drawSequencerScreen(Rectangle screen) {
    std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
    const auto& sequence = gSeq.engine.track(gUi.activeTrack);
    const std::size_t length = sequence.length();
    const std::size_t editStep = std::min(gSeq.editStep[gUi.activeTrack], length - 1);
    const std::size_t playStep = sequencerTrackStep(gUi.activeTrack, gSeq.globalTick);
    const std::size_t pageStart = (editStep / 16) * 16;
    const double beats = static_cast<double>(length * sequence.ticksPerStep()) / fm1::Sequencer::kPpqn;

    DrawRectangleRec(screen, kScreenBg);
    DrawRectangleLinesEx(screen, 2.0f, Color{58, 91, 75, 255});
    DrawText(TextFormat("SEQ %s", trackLetter(gUi.activeTrack)), static_cast<int>(screen.x + 8),
             static_cast<int>(screen.y + 7), 13, kCream);
    DrawText(TextFormat("%.0f BPM", gSeq.engine.bpm()), static_cast<int>(screen.x + screen.width - 66),
             static_cast<int>(screen.y + 7), 11, kMarker);

    const char* grooveLine = sequence.swingApplies()
        ? TextFormat("%s  SW%.0f  CLK %s", sequence.gridLabel(), sequence.swing(), gSeq.clickEnabled ? "ON" : "OFF")
        : TextFormat("%s  SW--  CLK %s", sequence.gridLabel(), gSeq.clickEnabled ? "ON" : "OFF");
    DrawText(grooveLine, static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 25), 9,
             gSeq.clickEnabled ? kMarker : kScreenGreen);
    DrawText(TextFormat("LEN %02i  %.2f BEAT  EDIT %02i", static_cast<int>(length), beats,
                        static_cast<int>(editStep + 1)),
             static_cast<int>(screen.x + 8), static_cast<int>(screen.y + 38), 8, kScreenDim);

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

        Color fill = inRange ? Color{22, 37, 31, 255} : Color{18, 25, 22, 255};
        if (event.active && inRange) fill = event.freeTiming ? Color{67, 58, 34, 255} : Color{36, 69, 52, 255};
        DrawRectangleRounded(cell, 0.16f, 4, fill);
        DrawRectangleRoundedLinesEx(cell, 0.16f, 4, isEdit ? 2.0f : 1.0f,
                                    isEdit ? kMarker : (isPlay ? kCream : Color{65, 96, 79, 255}));
        if (isPlay) DrawCircleV(Vector2{cell.x + cell.width - 7.0f, cell.y + 7.0f}, 2.5f, kMarker);

        DrawText(TextFormat("%02i", static_cast<int>(step + 1)), static_cast<int>(cell.x + 4),
                 static_cast<int>(cell.y + 4), 8, inRange ? kScreenDim : Color{48, 61, 54, 255});
        if (event.active && inRange) {
            DrawText(TextFormat("S%02i", static_cast<int>(event.sliceIndex + 1)), static_cast<int>(cell.x + 7),
                     static_cast<int>(cell.y + 16), 10, kCream);
            if (event.freeTiming) {
                DrawText(TextFormat("%+it", static_cast<int>(event.timingTicks)),
                         static_cast<int>(cell.x + cell.width - 27), static_cast<int>(cell.y + 18), 7, kMarker);
            } else {
                DrawText(TextFormat("%03i", static_cast<int>(event.velocity)),
                         static_cast<int>(cell.x + cell.width - 25), static_cast<int>(cell.y + 18), 7, kScreenGreen);
            }
        }
    }

    const int bottomY = static_cast<int>(screen.y + screen.height - 61);
    DrawText(TextFormat("A%02i:%s B%02i:%s C%02i:%s", static_cast<int>(gSeq.engine.track(0).length()),
                        gSeq.engine.gridLabel(0), static_cast<int>(gSeq.engine.track(1).length()),
                        gSeq.engine.gridLabel(1), static_cast<int>(gSeq.engine.track(2).length()),
                        gSeq.engine.gridLabel(2)), static_cast<int>(screen.x + 8), bottomY, 7, kScreenGreen);
    DrawText(TextFormat("VEL %03i  REC %s", static_cast<int>(gSeq.velocity), recordModeLabel(gSeq.recordMode)),
             static_cast<int>(screen.x + 8), bottomY + 14, 9,
             gSeq.recordMode == RecordTimingMode::Free ? kMarker : kScreenGreen);

    const char* mute = sequence.muted() ? "MUTE" : "LIVE";
    DrawText(mute, static_cast<int>(screen.x + screen.width - MeasureText(mute, 10) - 8), bottomY, 10,
             sequence.muted() ? Color{233, 84, 72, 255} : kScreenGreen);
    const char* transport = gSeq.recordArmed ? "REC" : (gSeq.running ? "PLAY" : "STOP");
    DrawText(transport, static_cast<int>(screen.x + screen.width - MeasureText(transport, 10) - 8), bottomY + 14, 10,
             gSeq.recordArmed ? Color{233, 84, 72, 255} : (gSeq.running ? kMarker : kScreenGreen));

    DrawText("PRESETS=GRID ALG=SWING FX=APPLY-Q ARP=CLICK", static_cast<int>(screen.x + 8),
             static_cast<int>(screen.y + screen.height - 16), 7, kScreenDim);
}

void setPage(ScreenPage page, const char* status) {
    gUi.page = page;
    gUi.status = status;
}

} // namespace

int main(int argc, char** argv) {
    SetConfigFlags(FLAG_WINDOW_RESIZABLE | FLAG_MSAA_4X_HINT);
    InitWindow(kInitialWidth, kInitialHeight, "M-VAVE FM-1 B-Boy Edition v0.4.2");
    SetTargetFPS(60);

    for (auto& t : gTracks) t.sampler.setMonophonic(true);

    InitAudioDevice();
    SetAudioStreamBufferSizeDefault(512);
    AudioStream stream = LoadAudioStream(kOutputSampleRate, 32, 1);
    SetAudioStreamCallback(stream, audioCallback);
    PlayAudioStream(stream);

    if (argc > 1 && isSupportedDesktopAudio(argv[1])) gUi.status = loadSampleIntoActiveTrack(argv[1]);

    const double bootStart = GetTime();
    bool bootComplete = false;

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

        // The final three physical keys are SAMPLE A/B/C. Desktop F1-F3 mirror them.
        if (IsKeyPressed(KEY_F1)) selectTrack(0);
        if (IsKeyPressed(KEY_F2)) selectTrack(1);
        if (IsKeyPressed(KEY_F3)) selectTrack(2);

        std::size_t mousePianoIndex = 0;
        if (handlePianoMouse(pianoKeys, mousePianoIndex)) {
            if (mousePianoIndex >= kMaxSlices) {
                selectTrack(mousePianoIndex - kMaxSlices);
            } else if (gUi.page == ScreenPage::Seq) {
                sequencerKeyHit(mousePianoIndex);
            } else {
                if (gUi.editStage == EditStage::Trim) {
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

        auto& t = activeTrack();

        // The same 24-key performance map becomes step-entry/live-record input
        // on the sequencer page. Everywhere else it retains the sampler workflow.
        for (std::size_t i = 0; i < kTriggerKeys.size(); ++i) {
            if (!IsKeyPressed(kTriggerKeys[i])) continue;
            if (gUi.page == ScreenPage::Seq) {
                sequencerKeyHit(i);
            } else if (gUi.editStage == EditStage::Trim) {
                const int ordinal = masterAuditionOrdinal(i);
                if (ordinal >= 0) startMasterAudition(auditionModeForOrdinal(ordinal), kTriggerKeys[i], false);
            } else if (gUi.punchArmed) {
                manualPunchKeyHit(i);
            } else {
                triggerSlice(i);
            }
        }
        if (gUi.page != ScreenPage::Seq) releaseMasterAuditionGateIfNeeded();

        if (IsKeyPressed(KEY_SPACE)) toggleGlobalTransport();
        if (IsKeyPressed(KEY_ENTER) && gUi.page != ScreenPage::Seq) togglePreview();

        if (IsKeyPressed(KEY_BACKSPACE)) {
            if (gUi.page == ScreenPage::Seq) {
                clearCurrentSequencerStep();
            } else if (t.chopMode == ChopMode::Manual) {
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
        if (selectDelta != 0 && gUi.page != ScreenPage::Seq) {
            gUi.editStage = gUi.editStage == EditStage::Trim ? EditStage::Chop : EditStage::Trim;
            centerViewOn(t, selectedFocusFrame(t));
            gUi.status = gUi.editStage == EditStage::Trim ? "MASTER TRIM page." : "CHOP EDIT page.";
        }

        const int presetsDelta = knobDelta(presetsC, leftKnobR, mouseWheel);
        if (presetsDelta != 0) {
            if (gUi.page == ScreenPage::Seq) cycleSequencerGrid(presetsDelta);
            else cycleChopMode(presetsDelta);
        }

        const int algorithmDelta = knobDelta(algorithmC, leftKnobR, mouseWheel);
        if (algorithmDelta != 0) {
            if (gUi.page == ScreenPage::Seq) {
                nudgeSequencerSwing(algorithmDelta);
            } else if (!t.sample.empty()) {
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
            if (k1Delta != 0) setSequencerLength(k1Delta);
            if (k2Delta != 0) nudgeSequencerEditStep(k2Delta);
            if (k3Delta != 0) nudgeSequencerBpm(k3Delta);
            if (k4Delta != 0) nudgeSequencerVelocity(k4Delta);
        } else if (gUi.editStage == EditStage::Trim) {
            if (k1Delta != 0) nudgeMasterBoundary(static_cast<long long>(editStep) * k1Delta, false);
            if (k2Delta != 0) nudgeMasterBoundary(static_cast<long long>(editStep) * k2Delta, true);
            if (k3Delta != 0) tuneMaster(static_cast<float>(k3Delta));
            if (k4Delta != 0) gainTrack(static_cast<float>(k4Delta) * 0.05f);
        } else {
            if (k1Delta != 0) nudgeSliceBoundary(static_cast<long long>(editStep) * k1Delta, false);
            if (k2Delta != 0) nudgeSliceBoundary(static_cast<long long>(editStep) * k2Delta, true);
            if (k3Delta != 0) tuneSelected(static_cast<float>(k3Delta));
            if (k4Delta != 0) gainSelected(static_cast<float>(k4Delta) * 0.05f);
        }

        if (buttonPressed(octMinus)) {
            if (gUi.page == ScreenPage::Seq) {
                cycleRecordTimingMode();
            } else {
                t.linkChops = !t.linkChops;
                gUi.status = t.linkChops ? "LINK CHOPS ON." : "LINK CHOPS OFF.";
            }
        }
        if (buttonPressed(octPlus)) {
            if (gUi.page == ScreenPage::Seq) {
                std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
                auto& sequence = gSeq.engine.track(gUi.activeTrack);
                sequence.setMuted(!sequence.muted());
                gUi.status = std::string("SEQ ") + trackLetter(gUi.activeTrack) + (sequence.muted() ? " muted." : " live.");
            } else {
                t.mono = !t.mono;
                t.sampler.setMonophonic(t.mono);
                gUi.status = std::string("SAMPLE ") + trackLetter(gUi.activeTrack) + (t.mono ? " MONO." : " POLY.");
            }
        }

        // Mouse waveform manipulation remains as a desktop convenience; hardware zoom is auto-centred.
        if (!t.sample.empty() && (gUi.page == ScreenPage::Edit || gUi.page == ScreenPage::Home)) {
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

        if (buttonPressed(topButtons[0])) {
            if (gUi.page == ScreenPage::Seq) quantizeActiveSequencerTrack();
            else setPage(ScreenPage::Fx, "FX page reserved for sampler/filter effects.");
        }
        if (buttonPressed(topButtons[1])) {
            if (gUi.page == ScreenPage::Seq) clearCurrentSequencerStep();
            else if (t.chopMode == ChopMode::Manual && gUi.punchArmed) undoLastManualMarker();
            else {
                t.linkChops = !t.linkChops;
                gUi.status = t.linkChops ? "LINK CHOPS ON." : "LINK CHOPS OFF.";
            }
        }
        if (buttonPressed(topButtons[2])) setPage(ScreenPage::Env, "ENV page reserved for amp/filter envelopes.");
        if (buttonPressed(topButtons[3])) setPage(ScreenPage::Lfo, "LFO page reserved for modulation.");
        if (buttonPressed(topButtons[4])) setPage(ScreenPage::Edit, "Sample trim / chop edit.");
        if (buttonPressed(topButtons[5])) setPage(ScreenPage::Global, "Global sampler settings placeholder.");

        if (buttonPressed(bottomButtons[0])) setPage(ScreenPage::Home, "Sampler home.");
        if (buttonPressed(bottomButtons[1])) gUi.status = "SAVE reserved for bank/project save.";
        if (buttonPressed(bottomButtons[2])) {
            if (gUi.page == ScreenPage::Seq) toggleClickTrack();
            else setPage(ScreenPage::Arp, "ARP reserved for note-repeat / performance tools.");
        }
        if (buttonPressed(bottomButtons[3])) setPage(ScreenPage::Seq, "SEQ: PRESETS grid, ALGORITHM swing, FX apply quantize, ARP click.");
        if (buttonPressed(bottomButtons[4])) toggleGlobalTransport();
        if (buttonPressed(bottomButtons[5])) {
            if (gUi.page == ScreenPage::Seq) {
                std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
                gSeq.recordArmed = !gSeq.recordArmed;
                gUi.status = gSeq.recordArmed
                    ? TextFormat("SEQ REC armed: %s timing.", recordModeLabel(gSeq.recordMode))
                    : "SEQ REC disarmed.";
            } else {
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
            }
        }

        const auto slices = snapshotSlices(activeTrack());
        bool seqRunning = false, seqRecordArmed = false, seqMuted = false, seqClick = false;
        float seqBpm = 90.0f, seqSwing = 50.0f;
        std::size_t seqLength = 16, seqEdit = 0;
        int seqVelocity = 110, seqGridIndex = 1;
        RecordTimingMode seqRecordMode = RecordTimingMode::Quantized;
        {
            std::lock_guard<std::recursive_mutex> lock(gAudioMutex);
            const auto& sequence = gSeq.engine.track(gUi.activeTrack);
            seqRunning = gSeq.running;
            seqRecordArmed = gSeq.recordArmed;
            seqRecordMode = gSeq.recordMode;
            seqMuted = sequence.muted();
            seqClick = gSeq.clickEnabled;
            seqBpm = gSeq.engine.bpm();
            seqSwing = sequence.swing();
            seqGridIndex = static_cast<int>(sequence.grid());
            seqLength = sequence.length();
            seqEdit = std::min(gSeq.editStep[gUi.activeTrack], seqLength - 1);
            seqVelocity = static_cast<int>(gSeq.velocity);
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
        drawKnob(selectC, leftKnobR, "SELECT", gUi.page == ScreenPage::Seq ? 0.5f : (gUi.editStage == EditStage::Chop ? 1.0f : 0.0f));
        const float seqGridNorm = static_cast<float>(seqGridIndex) /
            static_cast<float>(std::max(1, static_cast<int>(fm1::GridResolution::Count) - 1));
        drawKnob(presetsC, leftKnobR, "PRESETS", gUi.page == ScreenPage::Seq ? seqGridNorm : static_cast<float>(static_cast<int>(activeTrack().chopMode)) / 3.0f);
        const float zoomNorm = activeTrack().sample.empty() || activeTrack().viewEnd <= activeTrack().viewStart
            ? 0.0f : 1.0f - static_cast<float>(activeTrack().viewEnd - activeTrack().viewStart) / static_cast<float>(activeTrack().sample.frames());
        const float seqSwingNorm = (seqSwing - fm1::Sequencer::kMinSwing) /
            (fm1::Sequencer::kMaxSwing - fm1::Sequencer::kMinSwing);
        drawKnob(algorithmC, leftKnobR, "ALGORITHM", gUi.page == ScreenPage::Seq ? seqSwingNorm : zoomNorm);

        drawButton(octMinus, "OCT-", gUi.page == ScreenPage::Seq ? seqRecordMode == RecordTimingMode::Quantized : activeTrack().linkChops);
        drawButton(octPlus, "OCT+", gUi.page == ScreenPage::Seq ? seqMuted : activeTrack().mono);
        const char* octMinusLabel = gUi.page == ScreenPage::Seq ? recordModeLabel(seqRecordMode) : "LINK";
        const char* octPlusLabel = gUi.page == ScreenPage::Seq ? "MUTE" : (activeTrack().mono ? "MONO" : "POLY");
        DrawText(octMinusLabel, static_cast<int>(octMinus.x + 13.0f * scale), static_cast<int>(octMinus.y + 36.0f * scale),
                 std::max(8, static_cast<int>(9.0f * scale)), kPanelInk);
        DrawText(octPlusLabel, static_cast<int>(octPlus.x + 13.0f * scale), static_cast<int>(octPlus.y + 36.0f * scale),
                 std::max(8, static_cast<int>(9.0f * scale)), kPanelInk);

        if (gUi.page == ScreenPage::Home || gUi.page == ScreenPage::Edit) {
            drawSamplerScreen(screen, activeTrack(), slices, seqRunning);
        } else if (gUi.page == ScreenPage::Fx) {
            drawPlaceholderScreen(screen, "FX", "Filter / drive / delay", "planned for later build");
        } else if (gUi.page == ScreenPage::Env) {
            drawPlaceholderScreen(screen, "ENV", "Amp + filter envelope", "planned for later build");
        } else if (gUi.page == ScreenPage::Lfo) {
            drawPlaceholderScreen(screen, "LFO", "Modulation", "planned for later build");
        } else if (gUi.page == ScreenPage::Arp) {
            drawPlaceholderScreen(screen, "ARP", "Note repeat / stutter", "planned performance page");
        } else if (gUi.page == ScreenPage::Seq) {
            drawSequencerScreen(screen);
        } else {
            drawPlaceholderScreen(screen, "GLO", "Sampler globals", "storage / MIDI / quality later");
        }

        float n1 = 0.0f, n2 = 0.0f, n3 = 0.5f, n4 = 0.5f;
        const auto& at = activeTrack();
        const char* k1Label = nullptr;
        const char* k2Label = nullptr;
        const char* k3Label = nullptr;
        const char* k4Label = nullptr;
        bool k4Highlighted = false;

        if (gUi.page == ScreenPage::Seq) {
            n1 = static_cast<float>(seqLength - 1) / 63.0f;
            n2 = seqLength > 1 ? static_cast<float>(seqEdit) / static_cast<float>(seqLength - 1) : 0.0f;
            n3 = (seqBpm - fm1::Sequencer::kMinBpm) / (fm1::Sequencer::kMaxBpm - fm1::Sequencer::kMinBpm);
            n4 = static_cast<float>(seqVelocity - 1) / 126.0f;
            k1Label = "K1 LEN";
            k2Label = "K2 STEP";
            k3Label = "K3 BPM";
            k4Label = "K4 VEL";
            k4Highlighted = true;
        } else {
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
        }
        drawKnob(kC[0], kR, k1Label, n1, true);
        drawKnob(kC[1], kR, k2Label, n2, true);
        drawKnob(kC[2], kR, k3Label, n3, true);
        drawKnob(kC[3], kR, k4Label, n4, k4Highlighted);

        drawButton(topButtons[0], "FX", gUi.page == ScreenPage::Fx);
        drawButton(topButtons[1], "SEL", gUi.page == ScreenPage::Seq ? false : at.linkChops);
        drawButton(topButtons[2], "ENV", gUi.page == ScreenPage::Env);
        drawButton(topButtons[3], "LFO", gUi.page == ScreenPage::Lfo);
        drawButton(topButtons[4], "EDIT", gUi.page == ScreenPage::Edit);
        drawButton(topButtons[5], "GLO", gUi.page == ScreenPage::Global);
        drawButton(bottomButtons[0], "HOME", gUi.page == ScreenPage::Home);
        drawButton(bottomButtons[1], "SAVE", false);
        drawButton(bottomButtons[2], "ARP", gUi.page == ScreenPage::Seq ? seqClick : gUi.page == ScreenPage::Arp);
        drawButton(bottomButtons[3], "SEQ", gUi.page == ScreenPage::Seq);
        drawButton(bottomButtons[4], "PLAY/STOP", seqRunning);
        drawButton(bottomButtons[5], "REC", gUi.page == ScreenPage::Seq ? seqRecordArmed : gUi.punchArmed, true);

        drawPiano(pianoKeys, at);

        const int statusSize = std::max(10, static_cast<int>(12.0f * scale));
        DrawText(gUi.status.c_str(), static_cast<int>(device.x + 48.0f * scale),
                 static_cast<int>(device.y + 708.0f * scale), statusSize, kCream);
        const char* footer = gUi.page == ScreenPage::Seq
            ? "SEQ: PRESETS=GRID ALG=SWING FX=APPLY-Q ARP=CLICK OCT-=REC MODE"
            : "SELECT=TRIM/CHOP  PRESETS=8/16/24/MAN  OCT-=LINK  OCT+=MONO/POLY  MAN+REC: SEL=UNDO";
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
