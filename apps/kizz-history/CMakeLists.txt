cmake_minimum_required(VERSION 3.25)
project(kizz-history VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

include(GNUInstallDirs)
include(CTest)
find_package(Qt6 6.8 REQUIRED COMPONENTS Core Gui Qml Quick QuickControls2)
qt_standard_project_setup(REQUIRES 6.8)

# The program itself is /usr/bin/kizz-history (Python). This is only its window
qt_add_executable(kizz-history-window src/main.cpp src/backend.cpp src/backend.h)
set_source_files_properties(qml/Theme.qml PROPERTIES QT_QML_SINGLETON_TYPE TRUE)
qt_add_qml_module(kizz-history-window
    URI Kizz.History
    VERSION 1.0
    RESOURCE_PREFIX /qt/qml
    QML_FILES qml/Main.qml qml/Theme.qml qml/PushButton.qml)
target_compile_definitions(kizz-history-window PRIVATE KIZZ_VERSION="${PROJECT_VERSION}")
target_compile_options(kizz-history-window PRIVATE -Wall -Wextra)
target_link_libraries(kizz-history-window PRIVATE Qt6::Gui Qt6::Qml Qt6::Quick Qt6::QuickControls2)

install(TARGETS kizz-history-window RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
install(FILES data/org.kizzos.History.desktop DESTINATION ${CMAKE_INSTALL_DATADIR}/applications)

if(BUILD_TESTING)
    find_package(Qt6 REQUIRED COMPONENTS Test)
    qt_add_executable(test_backend tests/test_backend.cpp src/backend.cpp src/backend.h)
    target_include_directories(test_backend PRIVATE src)
    target_link_libraries(test_backend PRIVATE Qt6::Core Qt6::Test)
    add_test(NAME backend COMMAND test_backend)
    foreach(page earlier deleted empty)
        add_test(NAME window-${page} COMMAND kizz-history-window --demo --screenshot ${CMAKE_CURRENT_BINARY_DIR}/${page}.png ${page})
        set_tests_properties(window-${page} PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen;QT_QUICK_BACKEND=software" TIMEOUT 60)
    endforeach()
endif()
