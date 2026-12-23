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

include(LibretroCommon)

# libretro.py's own C code, for drivers and utilities that Python alone can't provide.
# Not a sample core, so LIBRETRO_PY_BUILD_CORES doesn't affect it.
add_library(_libretropy MODULE
    src/libretro/drivers/environment/_log.c
)
target_link_libraries(_libretropy PRIVATE libretro::common)
set_target_properties(_libretropy PROPERTIES PREFIX "")
if(APPLE)
    set_target_properties(_libretropy PROPERTIES SUFFIX ".dylib")
elseif(MINGW)
    target_link_options(_libretropy PRIVATE -static)
endif()
install(TARGETS _libretropy LIBRARY DESTINATION "libretro")

include(SampleCore)

if(LIBRETRO_PY_BUILD_CORES)
    include(LibretroSamples)
    add_subdirectory(cores/custom)
endif()
