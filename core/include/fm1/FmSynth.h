#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>

namespace fm1 {

class FmSynth {
public:
    static constexpr std::size_t kOperatorCount = 6;
    static constexpr std::size_t kVoiceCount = 12;
    static constexpr std::size_t kFactoryPatchCount = 8;

    struct OperatorParams {
        int outputLevel = 85;     // 0..99
        int coarse = 1;           // 0..31, DX-style ratio selector
        int fine = 0;             // 0..99
        int detune = 0;           // -7..+7
        std::array<int, 4> rates{92, 70, 55, 45};
        std::array<int, 4> levels{99, 78, 72, 0};
    };

    struct Patch {
        std::string name{"INIT FM"};
        std::array<OperatorParams, kOperatorCount> op{};
        int algorithm = 31;       // 0..31 (displayed as 1..32)
        int feedback = 2;         // 0..7
        int lfoRate = 24;         // 0..99
        int lfoDepth = 8;         // 0..99
        int transpose = 0;        // semitones
    };

    explicit FmSynth(std::uint32_t sampleRate = 44100);

    void setSampleRate(std::uint32_t sampleRate) noexcept;
    [[nodiscard]] std::uint32_t sampleRate() const noexcept { return sampleRate_; }

    void noteOn(int midiNote, float velocity = 1.0f) noexcept;
    void noteOff(int midiNote) noexcept;
    void allNotesOff() noexcept;
    void panic() noexcept;
    [[nodiscard]] bool hasActiveVoices() const noexcept;
    void renderAdd(float* output, unsigned int frames) noexcept;

    void setGain(float gain) noexcept;
    [[nodiscard]] float gain() const noexcept { return gain_; }
    void setMonophonic(bool mono) noexcept { monophonic_ = mono; }
    [[nodiscard]] bool monophonic() const noexcept { return monophonic_; }

    void setFactoryPatch(std::size_t index) noexcept;
    [[nodiscard]] std::size_t factoryPatchIndex() const noexcept { return factoryPatchIndex_; }
    [[nodiscard]] const Patch& patch() const noexcept { return patch_; }
    [[nodiscard]] Patch& patch() noexcept { return patch_; }
    [[nodiscard]] const char* patchName() const noexcept { return patch_.name.c_str(); }

    void setAlgorithm(int algorithm) noexcept;
    void setFeedback(int feedback) noexcept;
    void setOperatorLevel(std::size_t op, int value) noexcept;
    void setOperatorCoarse(std::size_t op, int value) noexcept;
    void setOperatorFine(std::size_t op, int value) noexcept;
    void setOperatorDetune(std::size_t op, int value) noexcept;
    void setOperatorRate(std::size_t op, std::size_t stage, int value) noexcept;
    void setOperatorEnvLevel(std::size_t op, std::size_t stage, int value) noexcept;

    [[nodiscard]] static const char* noteName(int midiNote) noexcept;

private:
    struct Envelope {
        std::array<int, 4> rates{};
        std::array<int, 4> levels{};
        int stage = 0;
        double value = 0.0;
        double target = 1.0;
        bool released = false;
        bool finished = false;

        void start(const OperatorParams& params) noexcept;
        void release() noexcept;
        double advance(double sampleRate) noexcept;
    };

    struct Voice {
        bool active = false;
        bool keyDown = false;
        int midiNote = 60;
        float velocity = 1.0f;
        std::uint64_t age = 0;
        std::array<double, kOperatorCount> phase{};
        std::array<Envelope, kOperatorCount> env{};
        double feedbackSample = 0.0;
        double feedbackPrev = 0.0;
    };

    [[nodiscard]] static Patch factoryPatch(std::size_t index) noexcept;
    [[nodiscard]] static double ratioFor(const OperatorParams& op) noexcept;
    [[nodiscard]] static double levelFor(int level) noexcept;
    [[nodiscard]] Voice& allocateVoice() noexcept;
    [[nodiscard]] double renderVoice(Voice& voice, double lfo) noexcept;

    std::uint32_t sampleRate_ = 44100;
    std::array<Voice, kVoiceCount> voices_{};
    Patch patch_{};
    std::size_t factoryPatchIndex_ = 0;
    float gain_ = 0.55f;
    bool monophonic_ = false;
    std::uint64_t ageCounter_ = 1;
    double lfoPhase_ = 0.0;
};

} // namespace fm1
