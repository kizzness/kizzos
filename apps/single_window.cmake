# include(../single_window.cmake) after include(CTest), then kizz_single_window(<program>)
find_package(KF6DBusAddons 6.0 REQUIRED)

function(kizz_single_window target)
    target_include_directories(${target} PRIVATE ${CMAKE_CURRENT_FUNCTION_LIST_DIR})
    target_link_libraries(${target} PRIVATE KF6::DBusAddons)
    if(BUILD_TESTING)
        # From the dbus-daemon package. Required, so the test can't go missing quietly
        find_program(DBUS_RUN_SESSION dbus-run-session REQUIRED)
        add_test(NAME single-window
            COMMAND ${DBUS_RUN_SESSION} -- bash ${CMAKE_CURRENT_FUNCTION_LIST_DIR}/test_single_window.sh $<TARGET_FILE:${target}>)
        set_tests_properties(single-window PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen;QT_QUICK_BACKEND=software" TIMEOUT 90)
    endif()
endfunction()
