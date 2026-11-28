# QNX SDP 8.0 CMake toolchain file for aarch64le target
# Usage:
#   source /opt/qnx800/qnxsdp-env.sh
#   cmake -B build -DCMAKE_TOOLCHAIN_FILE=toolchains/qnx-aarch64le.cmake

if(NOT DEFINED ENV{QNX_HOST} OR NOT DEFINED ENV{QNX_TARGET})
  message(FATAL_ERROR
    "QNX_HOST and QNX_TARGET environment variables are not set. "
    "Source your QNX SDP 8.0 environment first (e.g., `source /opt/qnx800/qnxsdp-env.sh`)."
  )
endif()

set(CMAKE_SYSTEM_NAME QNX)
set(CMAKE_SYSTEM_PROCESSOR aarch64)

# TODO-verify: Confirm exact QNX SDP 8.0 -V compiler target variant for aarch64le
# (e.g. gcc_ntoaarch64le vs gcc_ntoaarch64le_cxx / gcc_ntoaarch64le_gpp).
set(QNX_COMPILER_TARGET "gcc_ntoaarch64le")

set(CMAKE_C_COMPILER "$ENV{QNX_HOST}/usr/bin/qcc")
set(CMAKE_CXX_COMPILER "$ENV{QNX_HOST}/usr/bin/q++")
set(CMAKE_C_COMPILER_TARGET "${QNX_COMPILER_TARGET}")
set(CMAKE_CXX_COMPILER_TARGET "${QNX_COMPILER_TARGET}")

set(CMAKE_AR "$ENV{QNX_HOST}/usr/bin/ntoaarch64-ar" CACHE FILEPATH "QNX archiver")
set(CMAKE_RANLIB "$ENV{QNX_HOST}/usr/bin/ntoaarch64-ranlib" CACHE FILEPATH "QNX ranlib")
set(CMAKE_STRIP "$ENV{QNX_HOST}/usr/bin/ntoaarch64-strip" CACHE FILEPATH "QNX strip")

set(CMAKE_SYSROOT "$ENV{QNX_TARGET}")
set(CMAKE_FIND_ROOT_PATH "$ENV{QNX_TARGET}/aarch64le")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)

set(CMAKE_C_FLAGS_INIT "-V${QNX_COMPILER_TARGET}")
set(CMAKE_CXX_FLAGS_INIT "-V${QNX_COMPILER_TARGET}")
