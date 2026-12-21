cmake_minimum_required(VERSION 4.3)
project(Cpractice)

set(CMAKE_CXX_STANDARD 14)
set(CMAKE_C_STANDARD 99)

include_directories(12.6)

add_executable(Cpractice
        12.6/Fp.cpp
        12.6/Fp.h
        12.6/miniECC.CPP
        12.6/test.cpp)

add_executable(git_push git.cpp git_push.cpp)

add_executable(C_functions C_grammar/C_functions.c)

add_executable(C_test C_grammar/test.c)

add_executable(C_warehouse C_grammar/main.c)

add_executable(linked_list C_grammar/linked_list.c)

add_executable(loop C_grammar/loop.c)
