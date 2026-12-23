cmake_minimum_required(VERSION 3.25)
project(kizz-control VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

include(GNUInstallDirs)
include(CTest)
find_package(Qt6 6.8 REQUIRED COMPONENTS Core Gui Qml Quick QuickControls2 Concurrent)
qt_standard_project_setup(REQUIRES 6.8)

add_library(kizz-control-core STATIC src/core/parse.cpp src/core/parse.h src/core/cleanup.cpp src/core/cleanup.h src/core/care.cpp src/core/care.h)
target_include_directories(kizz-control-core PUBLIC src/core)
target_link_libraries(kizz-control-core PUBLIC Qt6::Core)
target_compile_options(kizz-control-core PRIVATE -Wall -Wextra)

qt_add_executable(kizz-control src/ui/main.cpp src/ui/backend.cpp src/ui/backend.h)
set_source_files_properties(qml/Theme.qml PROPERTIES QT_QML_SINGLETON_TYPE TRUE)
qt_add_qml_module(kizz-control
    URI Kizz.Control
    VERSION 1.0
    RESOURCE_PREFIX /qt/qml
    QML_FILES qml/Main.qml qml/Theme.qml qml/Card.qml qml/Tile.qml qml/PushButton.qml qml/Level.qml qml/Tick.qml qml/Look.qml qml/CareCard.qml)
target_compile_definitions(kizz-control PRIVATE KIZZ_VERSION="${PROJECT_VERSION}")
target_compile_options(kizz-control PRIVATE -Wall -Wextra)
target_link_libraries(kizz-control PRIVATE kizz-control-core Qt6::Gui Qt6::Qml Qt6::Quick Qt6::QuickControls2 Qt6::Concurrent)

include(../single_window.cmake)
kizz_single_window(kizz-control)

install(TARGETS kizz-control RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
install(PROGRAMS data/kizz-control-helper DESTINATION libexec)
install(FILES data/org.kizzos.control.policy DESTINATION ${CMAKE_INSTALL_DATADIR}/polkit-1/actions)
install(FILES data/org.kizzos.Control.desktop DESTINATION ${CMAKE_INSTALL_DATADIR}/applications)
install(FILES data/org.kizzos.control-key.desktop DESTINATION ${CMAKE_INSTALL_DATADIR}/kglobalaccel)

if(BUILD_TESTING)
    find_package(Qt6 REQUIRED COMPONENTS Test)
    qt_add_executable(test_core tests/test_core.cpp)
    target_link_libraries(test_core PRIVATE kizz-control-core Qt6::Test)
    add_test(NAME core COMMAND test_core)
    qt_add_executable(test_looks tests/test_looks.cpp src/ui/backend.cpp src/ui/backend.h)
    target_include_directories(test_looks PRIVATE src/ui)
    target_link_libraries(test_looks PRIVATE kizz-control-core Qt6::Test Qt6::Concurrent)
    add_test(NAME looks_command COMMAND test_looks)
    qt_add_executable(test_care tests/test_care.cpp src/ui/backend.cpp src/ui/backend.h)
    target_include_directories(test_care PRIVATE src/ui)
    target_link_libraries(test_care PRIVATE kizz-control-core Qt6::Test Qt6::Concurrent)
    add_test(NAME care COMMAND test_care)
    add_test(NAME helper COMMAND bash ${CMAKE_CURRENT_SOURCE_DIR}/tests/test_helper.sh ${CMAKE_CURRENT_SOURCE_DIR}/data/kizz-control-helper)
    add_test(NAME window COMMAND kizz-control --demo --screenshot ${CMAKE_CURRENT_BINARY_DIR}/control.png)
    add_test(NAME looks COMMAND kizz-control --demo --looks --screenshot ${CMAKE_CURRENT_BINARY_DIR}/looks.png)
    set_tests_properties(window looks PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen;QT_QUICK_BACKEND=software" TIMEOUT 60)
endif()
