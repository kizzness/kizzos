cmake_minimum_required(VERSION 3.25)
project(kizz-gamemode VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

include(GNUInstallDirs)
include(CTest)
find_package(Qt6 6.8 REQUIRED COMPONENTS Core Gui Qml Quick QuickControls2)
qt_standard_project_setup(REQUIRES 6.8)

add_library(kizz-gamemode-core STATIC
    src/core/clips.cpp src/core/clips.h src/core/hud.cpp src/core/hud.h src/core/power.cpp src/core/power.h)
target_include_directories(kizz-gamemode-core PUBLIC src/core)
target_link_libraries(kizz-gamemode-core PUBLIC Qt6::Core)
target_compile_options(kizz-gamemode-core PRIVATE -Wall -Wextra)

qt_add_executable(kizz-gamemode
    src/ui/main.cpp src/ui/backend.cpp src/ui/backend.h src/ui/runner.cpp src/ui/runner.h src/ui/saveclip.cpp src/ui/saveclip.h)
set_source_files_properties(qml/Theme.qml PROPERTIES QT_QML_SINGLETON_TYPE TRUE)
qt_add_qml_module(kizz-gamemode
    URI Kizz.GameMode
    VERSION 1.0
    RESOURCE_PREFIX /qt/qml
    QML_FILES qml/Main.qml qml/Theme.qml qml/Card.qml qml/Tile.qml qml/PushButton.qml)
target_compile_definitions(kizz-gamemode PRIVATE KIZZ_VERSION="${PROJECT_VERSION}")
target_compile_options(kizz-gamemode PRIVATE -Wall -Wextra)
target_link_libraries(kizz-gamemode PRIVATE kizz-gamemode-core Qt6::Gui Qt6::Qml Qt6::Quick Qt6::QuickControls2)

include(../single_window.cmake)
kizz_single_window(kizz-gamemode)

install(TARGETS kizz-gamemode RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
install(FILES data/org.kizzos.GameMode.desktop DESTINATION ${CMAKE_INSTALL_DATADIR}/applications)
install(FILES data/org.kizzos.gamemode-key.desktop data/org.kizzos.save-clip.desktop
    DESTINATION ${CMAKE_INSTALL_DATADIR}/kglobalaccel)

if(BUILD_TESTING)
    find_package(Qt6 REQUIRED COMPONENTS Test)
    qt_add_executable(test_core tests/test_core.cpp)
    target_link_libraries(test_core PRIVATE kizz-gamemode-core Qt6::Test)
    add_test(NAME core COMMAND test_core)
    add_test(NAME window COMMAND kizz-gamemode --demo --screenshot ${CMAKE_CURRENT_BINARY_DIR}/gamemode.png)
    set_tests_properties(window PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen;QT_QUICK_BACKEND=software")
endif()
