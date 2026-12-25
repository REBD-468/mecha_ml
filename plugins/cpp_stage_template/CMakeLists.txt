cmake_minimum_required(VERSION 3.18)
project(cpp_stage_plugin LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(pybind11 CONFIG REQUIRED)

# 可访问 mecha_ml 的 C++ 契约头（规格镜像）
include_directories(${CMAKE_CURRENT_SOURCE_DIR}/../../native/include)

pybind11_add_module(_core src/my_policy.cpp)

# scikit-build 会把 _core 装进 cpp_stage_plugin 包目录
install(TARGETS _core LIBRARY DESTINATION cpp_stage_plugin)
