cmake_minimum_required(VERSION 3.20)

message(STATUS "Using CMake ${CMAKE_VERSION} from ${CMAKE_COMMAND}")
project(libretro_py_cores
    LANGUAGES C CXX
    DESCRIPTION "Sample libretro cores for the libretro.py test suite"
)

list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/cmake")

set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_C_VISIBILITY_PRESET hidden)
set(CMAKE_CXX_VISIBILITY_PRESET hidden)
set(CMAKE_VISIBILITY_INLINES_HIDDEN ON)

if(APPLE)
    # Apple's OpenGL deprecation warnings add a lot of noise
    add_compile_definitions(GL_SILENCE_DEPRECATION=1)
endif()

option(LIBRETRO_PY_BUILD_CORES "Build sample libretro cores" ON)

# The C half of FormattedLogDriver. Part of libretro.py itself rather than a
# sample core, so LIBRETRO_PY_BUILD_CORES doesn't affect it.
# The underscore matters: "formatted.so" would hide formatted.py on Linux.
add_library(formatted_log MODULE src/libretro/drivers/log/formatted.c)
set_target_properties(formatted_log PROPERTIES PREFIX "" OUTPUT_NAME "_formatted")
if(APPLE)
    set_target_properties(formatted_log PROPERTIES SUFFIX ".dylib")
elseif(MINGW)
    target_link_options(formatted_log PRIVATE -static)
endif()
install(TARGETS formatted_log LIBRARY DESTINATION "libretro/drivers/log")

include(SampleCore)

if(LIBRETRO_PY_BUILD_CORES)
    include(LibretroCommon)
    include(LibretroSamples)
    add_subdirectory(cores/custom)
endif()
