# Native CUDA smoke test for GeForce Blackwell

This folder owns a minimal CUDA program and CMake build. It does not require
llama.cpp, PyTorch, model weights, or NVIDIA sample source. The example checks
an `sm_120` GPU, copies input to it, launches one kernel, copies results back,
and verifies all 513 outputs. Missing GPU, wrong architecture, CUDA errors,
or wrong results are failures, not CPU fallback.

- `blackwell_smoke.cu`: the host program and GPU kernel.
- `CMakeLists.txt`: CUDA C++17, native `sm_120`, and a CTest entry.

Read the [Windows and Debian prerequisites](../LLAMA_CPP_BLACKWELL.md#before-building)
for the Toolkit and host compiler, but do not clone llama.cpp yet.
Use CMake 3.24 or newer; use a version supported by both your CUDA Toolkit and
chosen generator. For an existing working NVIDIA driver, install only the
compatible Toolkit if needed. No driver, kernel module, or Secure Boot changes
are necessary for this test.

## 1. NVIDIA baseline (CUDA Toolkit 13.5)

Use [NVIDIA CUDA Samples v13.5](https://github.com/NVIDIA/cuda-samples/releases/tag/v13.5)
with **Toolkit 13.5**. If keeping another Toolkit release, choose its matching
samples tag instead; do not upgrade a working driver simply to match this
guide. NVIDIA's `deviceQuery` enumerates devices. Its pass is a prerequisite
check, not proof that our own kernel executed.

In a separate workspace, not inside Kalshi Bridge:

```sh
git clone --depth 1 --branch v13.5 https://github.com/NVIDIA/cuda-samples.git
cd cuda-samples
```

Windows x64 Developer PowerShell (VS 2022):

```powershell
cmake -S cpp/1_Utilities/deviceQuery -B build-device-query -G "Visual Studio 17 2022" -A x64 -DCMAKE_CUDA_ARCHITECTURES=120
cmake --build build-device-query --config Release
.\build-device-query\Release\deviceQuery.exe
```

Debian 13 amd64 Bash:

```bash
cmake -S cpp/1_Utilities/deviceQuery -B build-device-query -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=120
cmake --build build-device-query
./build-device-query/deviceQuery
```

Look for the intended NVIDIA card, compute capability **12.0**, and a passed
result. RTX 5070 Ti and RTX 5080 are `sm_120`; the samples release's mention
of `sm_121` is not the architecture for those cards.

## 2. Compile and run our own kernel

Return to the Kalshi Bridge repo root. Stop if an earlier command fails.

Windows x64 Developer PowerShell (VS 2022):

```powershell
cmake -S clients/cuda/native -B clients/cuda/native/build-blackwell -G "Visual Studio 17 2022" -A x64 -DCMAKE_CUDA_ARCHITECTURES=120-real
cmake --build clients/cuda/native/build-blackwell --config Release
ctest --test-dir clients/cuda/native/build-blackwell -C Release -V --output-on-failure
```

Debian 13 amd64 Bash:

```bash
cmake -S clients/cuda/native -B clients/cuda/native/build-blackwell -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=120-real
cmake --build clients/cuda/native/build-blackwell
ctest --test-dir clients/cuda/native/build-blackwell -V --output-on-failure
```

Pass: the program prints the intended GPU, compute capability `12.0`, and
`PASS: CUDA kernel returned 513 correct values.` CTest uses device 0.
If your Blackwell card is not device 0, run the built binary directly with
its device index as the first argument. The binary is at
`build-blackwell/Release/blackwell-smoke.exe` on Windows and
`build-blackwell/blackwell-smoke` on Debian, relative to this folder.

## 3. Extend it without losing the baseline

Keep this test small and add another target for new kernels. Check host/device
copies, asynchronous errors, and exact expected outputs before optimizing.
The [CUDA Runtime API types chapter](https://docs.nvidia.com/cuda/cuda-runtime-api/cuda_runtime_api/group__CUDART__TYPES.html)
covers the `cudaError_t`, `cudaDeviceProp`, and `cudaMemcpyKind` used here.
If this passes, the [llama.cpp build](../LLAMA_CPP_BLACKWELL.md) is an optional
downstream check, not the foundation of the toolchain.
