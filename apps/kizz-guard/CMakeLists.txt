cmake_minimum_required(VERSION 3.25)
project(kizz-guard VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

include(GNUInstallDirs)
include(CTest)
find_package(Qt6 6.8 REQUIRED COMPONENTS Core DBus)
qt_standard_project_setup(REQUIRES 6.8)

# What an app is and what the desktop needs is decided by the task manager's own files, so the two can't disagree
set(KIZZTM_CORE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../kizz-taskmanager/src/core" CACHE PATH "Kizz Task Manager's src/core")
if(NOT EXISTS "${KIZZTM_CORE_DIR}/grouper.cpp")
    message(FATAL_ERROR "Kizz Task Manager's src/core isn't at ${KIZZTM_CORE_DIR}. Put both apps next to each other or set KIZZTM_CORE_DIR.")
endif()
set(shared actions desktop grouper procreader protect text)
list(TRANSFORM shared PREPEND "${KIZZTM_CORE_DIR}/")
list(TRANSFORM shared APPEND .cpp)
add_library(kizz-guard-shared STATIC ${shared})
target_include_directories(kizz-guard-shared PUBLIC ${KIZZTM_CORE_DIR})
# The shared files use "signals" as a normal word, which Qt would otherwise replace
target_compile_definitions(kizz-guard-shared PUBLIC _GNU_SOURCE QT_NO_KEYWORDS)

add_library(kizz-guard-core STATIC
    src/core/facts.cpp src/core/facts.h src/core/guard.cpp src/core/guard.h src/core/never.cpp src/core/never.h
    src/core/names.cpp src/core/names.h src/core/rules.cpp src/core/rules.h)
target_include_directories(kizz-guard-core PUBLIC src/core)
target_link_libraries(kizz-guard-core PUBLIC kizz-guard-shared Qt6::Core)
target_compile_options(kizz-guard-core PRIVATE -Wall -Wextra)

add_library(kizz-guard-system STATIC
    src/system/live.cpp src/system/live.h src/system/peek.cpp src/system/peek.h src/system/runner.cpp src/system/runner.h
    src/system/store.cpp src/system/store.h src/system/watcher.cpp src/system/watcher.h)
target_include_directories(kizz-guard-system PUBLIC src/system)
target_link_libraries(kizz-guard-system PUBLIC kizz-guard-core Qt6::DBus)
target_compile_options(kizz-guard-system PRIVATE -Wall -Wextra)

qt_add_executable(kizz-guard src/main.cpp)
target_compile_definitions(kizz-guard PRIVATE KIZZ_VERSION="${PROJECT_VERSION}")
target_compile_options(kizz-guard PRIVATE -Wall -Wextra)
target_link_libraries(kizz-guard PRIVATE kizz-guard-system)

install(TARGETS kizz-guard RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
install(FILES data/kizz-guard.service DESTINATION lib/systemd/user)
install(DIRECTORY data/kizzos-guard DESTINATION ${CMAKE_INSTALL_DATADIR}/kwin/scripts)

if(BUILD_TESTING)
    find_package(Qt6 REQUIRED COMPONENTS Test)
    foreach(name IN ITEMS guard inputs)
        qt_add_executable(test_${name} tests/test_${name}.cpp)
        target_link_libraries(test_${name} PRIVATE kizz-guard-system Qt6::Test)
        add_test(NAME ${name} COMMAND test_${name})
    endforeach()
    # The real command, with settings in a throwaway folder and no session bus
    add_test(NAME command COMMAND ${CMAKE_COMMAND} -DGUARD=$<TARGET_FILE:kizz-guard> -DWORK=${CMAKE_CURRENT_BINARY_DIR}/command
        -P ${CMAKE_CURRENT_SOURCE_DIR}/tests/command.cmake)
    # The background part on a private bus, with a pretend KWin
    # Required, so the test can't go missing quietly. From the dbus-daemon package
    find_program(DBUS_RUN_SESSION dbus-run-session REQUIRED)
    qt_add_executable(test_watcher tests/test_watcher.cpp)
    target_link_libraries(test_watcher PRIVATE kizz-guard-system Qt6::Test)
    add_test(NAME watcher COMMAND ${DBUS_RUN_SESSION} -- $<TARGET_FILE:test_watcher>)
endif()
