cmake_minimum_required(VERSION 3.21)
project(kizz-taskmanager VERSION 0.1.0 LANGUAGES CXX)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
if(CMAKE_INSTALL_PREFIX_INITIALIZED_TO_DEFAULT)
  set(CMAKE_INSTALL_PREFIX /usr CACHE PATH "Install prefix" FORCE)
endif()
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
include(GNUInstallDirs)
include(CTest)

add_compile_options(-Wall -Wextra)

# Collector, rules and actions. No Qt at all.
add_library(kizztm-core STATIC
  src/core/actions.cpp
  src/core/desktop.cpp
  src/core/grouper.cpp
  src/core/history.cpp
  src/core/monitor.cpp
  src/core/procreader.cpp
  src/core/protect.cpp
  src/core/startup.cpp
  src/core/text.cpp
  src/core/verdict.cpp)
target_include_directories(kizztm-core PUBLIC src/core)
target_compile_definitions(kizztm-core PUBLIC _GNU_SOURCE)

find_package(Qt6 6.6 REQUIRED COMPONENTS Quick QuickControls2)
qt_standard_project_setup(REQUIRES 6.6)

# What the window needs, without the window itself, so tests can use it.
qt_add_library(kizztm-ui STATIC
  src/ui/backend.cpp src/ui/backend.h
  src/ui/demo.cpp src/ui/demo.h
  src/ui/rowmodel.cpp src/ui/rowmodel.h)
target_include_directories(kizztm-ui PUBLIC src/ui)
target_link_libraries(kizztm-ui PUBLIC kizztm-core Qt6::Gui)

qt_add_executable(kizz-taskmanager src/ui/main.cpp)
target_compile_definitions(kizz-taskmanager PRIVATE KIZZ_VERSION="${PROJECT_VERSION}")
set(qml Main AppsPage AppRow Answer GuardPage StartupPage HistoryPage PageHead
        ConfirmDialog KButton KSwitch KScrollBar AppIcon Theme)
list(TRANSFORM qml PREPEND src/ui/qml/)
list(TRANSFORM qml APPEND .qml)
foreach(file IN LISTS qml)
  get_filename_component(name ${file} NAME)
  set_source_files_properties(${file} PROPERTIES QT_RESOURCE_ALIAS ${name})
endforeach()
set_source_files_properties(src/ui/qml/Theme.qml PROPERTIES QT_QML_SINGLETON_TYPE TRUE)
qt_add_qml_module(kizz-taskmanager
  URI Kizz.TaskManager
  VERSION 1.0
  QML_FILES ${qml})
target_link_libraries(kizz-taskmanager PRIVATE kizztm-ui Qt6::Quick Qt6::QuickControls2)

include(../single_window.cmake)
kizz_single_window(kizz-taskmanager)

install(TARGETS kizz-taskmanager RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
install(FILES data/org.kizzos.TaskManager.desktop DESTINATION ${CMAKE_INSTALL_DATADIR}/applications)

if(BUILD_TESTING)
  foreach(name collector grouping verdict actions startup)
    add_executable(test_${name} tests/test_${name}.cpp)
    target_link_libraries(test_${name} PRIVATE kizztm-core)
    add_test(NAME ${name} COMMAND test_${name})
  endforeach()
  add_executable(smoke_real tests/smoke_real.cpp)
  target_link_libraries(smoke_real PRIVATE kizztm-core)
  add_test(NAME real-proc COMMAND smoke_real)

  find_package(Qt6 REQUIRED COMPONENTS Test)
  add_executable(test_backend tests/test_backend.cpp)
  target_link_libraries(test_backend PRIVATE kizztm-ui Qt6::Test)
  add_test(NAME backend COMMAND test_backend)
  set_tests_properties(backend PROPERTIES ENVIRONMENT QT_QPA_PLATFORM=offscreen)
endif()
