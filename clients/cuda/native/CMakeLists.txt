cmake_minimum_required(VERSION 3.24)

# Emit native Blackwell code by default, without relying on PTX JIT.
if(NOT DEFINED CMAKE_CUDA_ARCHITECTURES)
    set(CMAKE_CUDA_ARCHITECTURES 120-real)
endif()

project(kalshi_bridge_cuda_smoke LANGUAGES CXX CUDA)

add_executable(blackwell-smoke blackwell_smoke.cu)
set_target_properties(blackwell-smoke PROPERTIES
    CUDA_STANDARD 17
    CUDA_STANDARD_REQUIRED ON
    CUDA_EXTENSIONS OFF
)

enable_testing()
add_test(NAME blackwell-kernel-smoke COMMAND blackwell-smoke)
