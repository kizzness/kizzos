cmake_minimum_required(VERSION 3.25)
project(kizz-audio VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

include(GNUInstallDirs)
include(CTest)
find_package(Qt6 6.8 REQUIRED COMPONENTS Core Gui Qml Quick QuickControls2)
qt_standard_project_setup(REQUIRES 6.8)

add_library(kizz-audio-core STATIC src/core/sound.cpp src/core/sound.h)
target_include_directories(kizz-audio-core PUBLIC src/core)
target_link_libraries(kizz-audio-core PUBLIC Qt6::Core)
target_compile_options(kizz-audio-core PRIVATE -Wall -Wextra)

qt_add_executable(kizz-audio src/ui/main.cpp src/ui/backend.cpp src/ui/backend.h)
set_source_files_properties(qml/Theme.qml PROPERTIES QT_QML_SINGLETON_TYPE TRUE)
qt_add_qml_module(kizz-audio
    URI Kizz.Audio
    VERSION 1.0
    RESOURCE_PREFIX /qt/qml
    QML_FILES qml/Main.qml qml/Theme.qml qml/Card.qml qml/Choice.qml qml/PushButton.qml qml/VolumeRow.qml)
target_compile_definitions(kizz-audio PRIVATE KIZZ_VERSION="${PROJECT_VERSION}")
target_compile_options(kizz-audio PRIVATE -Wall -Wextra)
target_link_libraries(kizz-audio PRIVATE kizz-audio-core Qt6::Gui Qt6::Qml Qt6::Quick Qt6::QuickControls2)

include(../single_window.cmake)
kizz_single_window(kizz-audio)

install(TARGETS kizz-audio RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
install(FILES data/org.kizzos.Audio.desktop DESTINATION ${CMAKE_INSTALL_DATADIR}/applications)

if(BUILD_TESTING)
    find_package(Qt6 REQUIRED COMPONENTS Test)
    set(sample SAMPLE="${CMAKE_CURRENT_SOURCE_DIR}/tests/sample.json")

    qt_add_executable(test_sound tests/test_sound.cpp)
    target_link_libraries(test_sound PRIVATE kizz-audio-core Qt6::Test)
    target_compile_definitions(test_sound PRIVATE ${sample})
    add_test(NAME sound COMMAND test_sound)

    # The real backend with pretend pw-dump, wpctl, systemctl and systemd-run
    qt_add_executable(test_backend tests/test_backend.cpp src/ui/backend.cpp src/ui/backend.h)
    target_include_directories(test_backend PRIVATE src/ui)
    target_link_libraries(test_backend PRIVATE kizz-audio-core Qt6::Test)
    target_compile_definitions(test_backend PRIVATE ${sample})
    add_test(NAME backend COMMAND test_backend)

    add_test(NAME window COMMAND kizz-audio --demo --screenshot ${CMAKE_CURRENT_BINARY_DIR}/audio.png)
    set_tests_properties(window PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen;QT_QUICK_BACKEND=software")
    set_tests_properties(sound backend window PROPERTIES TIMEOUT 120)
endif()
