cmake_minimum_required(VERSION 3.16)
project(emptycalls C)

add_library(core STATIC core.c)
add_executable(app main.c)

# Every call below becomes empty (or keeps a dangling keyword) once
# -lpthread/-ldl/pthread/dl are removed for QNX.
add_link_options(-lpthread)
add_compile_options("" -lrt)
target_link_options(app PRIVATE -ldl)
target_link_options(app PUBLIC -lpthread PRIVATE -ldl)
target_link_libraries(app PUBLIC m PRIVATE pthread)
target_link_libraries(core INTERFACE dl PUBLIC m)
set(CMAKE_EXE_LINKER_FLAGS "-lpthread")

# Calls that must stay untouched (negative control).
add_compile_options(-Wall)
target_link_libraries(app PRIVATE m)
