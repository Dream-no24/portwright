# QNX SDP 8.0 CMake toolchain file for x86_64 target
# Usage:
#   source /opt/qnx800/qnxsdp-env.sh
#   cmake -B build -DCMAKE_TOOLCHAIN_FILE=toolchains/qnx-x86_64.cmake

if(NOT DEFINED ENV{QNX_HOST} OR NOT DEFINED ENV{QNX_TARGET})
  message(FATAL_ERROR
    "QNX_HOST and QNX_TARGET environment variables are not set. "
    "Source your QNX SDP 8.0 environment first (e.g., `source /opt/qnx800/qnxsdp-env.sh`)."
  )
endif()

set(CMAKE_SYSTEM_NAME QNX)
set(CMAKE_SYSTEM_PROCESSOR x86_64)

# TODO-verify: Confirm exact QNX SDP 8.0 -V compiler target variant for qcc/q++
# (e.g. gcc_ntox86_64 vs gcc_ntox86_64_cxx / gcc_ntox86_64_gpp) against installed SDP 8.0.
set(QNX_COMPILER_TARGET "gcc_ntox86_64")

set(CMAKE_C_COMPILER "$ENV{QNX_HOST}/usr/bin/qcc")
set(CMAKE_CXX_COMPILER "$ENV{QNX_HOST}/usr/bin/q++")
set(CMAKE_C_COMPILER_TARGET "${QNX_COMPILER_TARGET}")
set(CMAKE_CXX_COMPILER_TARGET "${QNX_COMPILER_TARGET}")

set(CMAKE_AR "$ENV{QNX_HOST}/usr/bin/ntox86_64-ar" CACHE FILEPATH "QNX archiver")
set(CMAKE_RANLIB "$ENV{QNX_HOST}/usr/bin/ntox86_64-ranlib" CACHE FILEPATH "QNX ranlib")
set(CMAKE_STRIP "$ENV{QNX_HOST}/usr/bin/ntox86_64-strip" CACHE FILEPATH "QNX strip")

set(CMAKE_SYSROOT "$ENV{QNX_TARGET}")
set(CMAKE_FIND_ROOT_PATH "$ENV{QNX_TARGET}/x86_64")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)

# Expose _QNX_SOURCE for POSIX+QNX extensions when requested by upstream ports.
# TODO-verify: Verify whether -D_QNX_SOURCE should be opt-in per port or global in SDP 8.0.
set(CMAKE_C_FLAGS_INIT "-V${QNX_COMPILER_TARGET}")
set(CMAKE_CXX_FLAGS_INIT "-V${QNX_COMPILER_TARGET}")
