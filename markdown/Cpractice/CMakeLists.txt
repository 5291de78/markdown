cmake_minimum_required(VERSION 4.3)
project(Cpractice)

set(CMAKE_CXX_STANDARD 14)

include_directories(12.6)

add_executable(Cpractice
        12.6/Fp.cpp
        12.6/Fp.h
        12.6/miniECC.CPP
        12.6/test.cpp)

add_executable(
        git.cpp
        git_push.cpp)

add_executable(c_only 12.11/C.c)
