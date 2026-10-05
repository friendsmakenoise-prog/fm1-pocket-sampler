cmake_minimum_required(VERSION 3.16)
project(fm1_pocket_sampler VERSION 0.7.4 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

enable_testing()

add_library(fm1_core
    core/src/WavFile.cpp
    core/src/Sampler.cpp
    core/src/Sequencer.cpp
    core/src/FmSynth.cpp
    core/src/SynthPerformance.cpp
    core/src/RecordWorkflow.cpp
    core/src/DrumSequencer.cpp
    core/src/MixerFx.cpp
)

target_include_directories(fm1_core PUBLIC core/include)

target_compile_options(fm1_core PRIVATE
    $<$<CXX_COMPILER_ID:GNU,Clang,AppleClang>:-Wall -Wextra -Wpedantic>
)

add_executable(fm1_tests tests/test_sampler.cpp)
target_link_libraries(fm1_tests PRIVATE fm1_core)
add_test(NAME fm1_tests COMMAND fm1_tests)

add_executable(fm1_sequencer_tests tests/test_sequencer.cpp)
target_link_libraries(fm1_sequencer_tests PRIVATE fm1_core)
add_test(NAME fm1_sequencer_tests COMMAND fm1_sequencer_tests)

add_executable(fm1_synth_performance_tests tests/test_synth_performance.cpp)
target_link_libraries(fm1_synth_performance_tests PRIVATE fm1_core)
add_test(NAME fm1_synth_performance_tests COMMAND fm1_synth_performance_tests)

add_executable(fm1_synth_tests tests/test_fm_synth.cpp)
target_link_libraries(fm1_synth_tests PRIVATE fm1_core)
add_test(NAME fm1_synth_tests COMMAND fm1_synth_tests)

add_executable(fm1_record_workflow_tests tests/test_record_workflow.cpp)
target_link_libraries(fm1_record_workflow_tests PRIVATE fm1_core)
add_test(NAME fm1_record_workflow_tests COMMAND fm1_record_workflow_tests)

add_executable(fm1_drum_sequencer_tests tests/test_drum_sequencer.cpp)
target_link_libraries(fm1_drum_sequencer_tests PRIVATE fm1_core)
add_test(NAME fm1_drum_sequencer_tests COMMAND fm1_drum_sequencer_tests)

add_executable(fm1_mixer_fx_tests tests/test_mixer_fx.cpp)
target_link_libraries(fm1_mixer_fx_tests PRIVATE fm1_core)
add_test(NAME fm1_mixer_fx_tests COMMAND fm1_mixer_fx_tests)

option(FM1_BUILD_DESKTOP "Build the graphical desktop sampler" ON)

if(FM1_BUILD_DESKTOP)
    include(FetchContent)

    set(BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
    set(BUILD_GAMES OFF CACHE BOOL "" FORCE)

    FetchContent_Declare(
        raylib
        URL https://github.com/raysan5/raylib/archive/refs/tags/5.5.tar.gz
        DOWNLOAD_EXTRACT_TIMESTAMP TRUE
    )
    FetchContent_MakeAvailable(raylib)

    if(APPLE)
        add_executable(fm1_desktop MACOSX_BUNDLE desktop/src/main.cpp)
        set_target_properties(fm1_desktop PROPERTIES
            MACOSX_BUNDLE_BUNDLE_NAME "FM-1 B-Boy Edition"
            MACOSX_BUNDLE_GUI_IDENTIFIER "com.friendsmakenoise.fm1bboyedition"
            MACOSX_BUNDLE_SHORT_VERSION_STRING "0.7.4"
            MACOSX_BUNDLE_BUNDLE_VERSION "0.7.4"
        )
    else()
        add_executable(fm1_desktop desktop/src/main.cpp)
    endif()

    target_link_libraries(fm1_desktop PRIVATE fm1_core raylib)
    target_compile_definitions(fm1_desktop PRIVATE
        FM1_VERSION="0.7.4"
        FM1_ASSET_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets"
    )

    # Keep the prototype drum kit alongside the desktop app so the simulator
    # works even when launched by Finder rather than from the source tree.
    if(APPLE)
        add_custom_command(TARGET fm1_desktop POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E make_directory
                "$<TARGET_BUNDLE_DIR:fm1_desktop>/Contents/Resources/drums/prototype"
            COMMAND ${CMAKE_COMMAND} -E copy_directory
                "${CMAKE_CURRENT_SOURCE_DIR}/assets/drums/prototype"
                "$<TARGET_BUNDLE_DIR:fm1_desktop>/Contents/Resources/drums/prototype"
        )
    else()
        add_custom_command(TARGET fm1_desktop POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E make_directory
                "$<TARGET_FILE_DIR:fm1_desktop>/assets/drums/prototype"
            COMMAND ${CMAKE_COMMAND} -E copy_directory
                "${CMAKE_CURRENT_SOURCE_DIR}/assets/drums/prototype"
                "$<TARGET_FILE_DIR:fm1_desktop>/assets/drums/prototype"
        )
    endif()
endif()
