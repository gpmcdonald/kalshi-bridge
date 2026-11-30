#include <cuda_runtime.h>

#include <array>
#include <cerrno>
#include <cstdio>
#include <cstdlib>

namespace {
constexpr int count = 513;
constexpr int block_size = 128;
constexpr int bias = 17;

bool check(cudaError_t status, const char* step) {
    if (status == cudaSuccess) {
        return true;
    }
    std::fprintf(stderr, "%s failed: %s\n", step, cudaGetErrorString(status));
    return false;
}

__global__ void translate(int* values, int size, int offset) {
    const int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i < size) {
        values[i] += offset;
    }
}
}  // namespace

int main(int argc, char** argv) {
    int devices = 0;
    if (!check(cudaGetDeviceCount(&devices), "cudaGetDeviceCount") || devices == 0) {
        std::fprintf(stderr, "No CUDA device available. No CPU fallback.\n");
        return EXIT_FAILURE;
    }
    long selected = 0;
    if (argc == 2) {
        char* end = nullptr;
        errno = 0;
        selected = std::strtol(argv[1], &end, 10);
        if (errno != 0 || end == argv[1] || *end != '\0' || selected < 0 || selected >= devices) {
            std::fprintf(stderr, "Invalid device index. Valid range: 0 to %d.\n", devices - 1);
            return EXIT_FAILURE;
        }
    } else if (argc != 1) {
        std::fprintf(stderr, "Usage: blackwell-smoke [device-index]\n");
        return EXIT_FAILURE;
    }

    const int device = static_cast<int>(selected);
    cudaDeviceProp prop{};
    if (!check(cudaGetDeviceProperties(&prop, device), "cudaGetDeviceProperties") ||
        !check(cudaSetDevice(device), "cudaSetDevice")) {
        return EXIT_FAILURE;
    }
    std::printf("CUDA device %d: %s (compute capability %d.%d)\n",
                device, prop.name, prop.major, prop.minor);
    if (prop.major != 12 || prop.minor != 0) {
        std::fprintf(stderr, "This smoke test requires an sm_120 target GPU.\n");
        return EXIT_FAILURE;
    }

    std::array<int, count> values{};
    for (int i = 0; i < count; ++i) {
        values[i] = i - count / 2;
    }
    constexpr auto bytes = count * sizeof(int);
    int* device_values = nullptr;
    if (!check(cudaMalloc(reinterpret_cast<void**>(&device_values), bytes), "cudaMalloc")) {
        return EXIT_FAILURE;
    }
    bool ok = check(cudaMemcpy(device_values, values.data(), bytes, cudaMemcpyHostToDevice),
                    "Copy host to device");
    if (ok) {
        translate<<<(count + block_size - 1) / block_size, block_size>>>(device_values, count, bias);
        ok = check(cudaGetLastError(), "Kernel launch") &&
             check(cudaDeviceSynchronize(), "Kernel execution") &&
             check(cudaMemcpy(values.data(), device_values, bytes, cudaMemcpyDeviceToHost),
                   "Copy device to host");
    }
    if (!check(cudaFree(device_values), "cudaFree") || !ok) {
        return EXIT_FAILURE;
    }
    for (int i = 0; i < count; ++i) {
        if (values[i] != i - count / 2 + bias) {
            std::fprintf(stderr, "FAIL: result mismatch at element %d.\n", i);
            return EXIT_FAILURE;
        }
    }
    std::printf("PASS: CUDA kernel returned %d correct values.\n", count);
    return EXIT_SUCCESS;
}
