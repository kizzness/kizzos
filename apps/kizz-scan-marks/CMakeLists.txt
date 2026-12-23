cmake_minimum_required(VERSION 3.25)
project(kizz-scan-marks VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

include(CTest)
find_package(ECM 6.0 REQUIRED NO_MODULE)
list(APPEND CMAKE_MODULE_PATH ${ECM_MODULE_PATH})
include(KDEInstallDirs)
include(KDECMakeSettings)

find_package(Qt6 6.8 REQUIRED COMPONENTS Core)
find_package(KF6 6.0 REQUIRED COMPONENTS CoreAddons KIO)

kcoreaddons_add_plugin(kizzscanmarks INSTALL_NAMESPACE "kf6/overlayicon" SOURCES plugin.cpp marks.cpp marks.h)
target_link_libraries(kizzscanmarks Qt6::Core KF6::CoreAddons KF6::KIOCore)

if(BUILD_TESTING)
    find_package(Qt6 REQUIRED COMPONENTS Test)
    add_executable(test_marks test_marks.cpp marks.cpp marks.h)
    target_link_libraries(test_marks Qt6::Core Qt6::Test)
    add_test(NAME marks COMMAND test_marks)
endif()
