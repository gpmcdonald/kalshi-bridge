# Build llama.cpp with CUDA on GeForce Blackwell

**Scope:** Windows 11 x64 and Debian 13 amd64, using the NVIDIA GeForce
RTX 5070 Ti or 5080. Both use compute capability **12.0**: pass **120** to
CMake and look for **sm_120** in nvcc. Verify other models in
[NVIDIA's compute capability table](https://developer.nvidia.com/cuda/gpus)
rather than applying 120 to every GPU called Blackwell.

This builds the upstream llama.cpp C++/CUDA source. Keep that source checkout
next to this repo, not inside it. The [PyTorch client](README.md) is a separate
path that uses a CUDA-enabled PyTorch distribution and does not build llama.cpp.

## Before building

- Use a working NVIDIA driver and a CUDA Toolkit supported on your OS.
  [CUDA 12.8 introduced Blackwell support](https://developer.nvidia.com/blog/cuda-toolkit-12-8-delivers-nvidia-blackwell-support/).
  On Debian, use an NVIDIA Toolkit release that explicitly supports Debian 13
  and your GCC version. Reuse the installed Toolkit if it passes the checks below.
- `nvidia-smi` verifies the driver and device. Its “CUDA Version” is not the
  installed Toolkit version; use `nvcc --version` for that.
- Have a small local GGUF model you are allowed to use. Start with a quantized
  4B-class model and a short context to leave room for the KV cache.
- Start in a directory where you keep source checkouts. Record the commit
  printed by `git rev-parse HEAD`; use that SHA when reproducing the build.

## Windows 11 x64

Install Git, Visual Studio 2022 with **Desktop development with C++**
(MSVC x64, Windows SDK, and CMake tools), and a compatible
[NVIDIA Windows CUDA Toolkit](https://docs.nvidia.com/cuda/cuda-installation-guide-microsoft-windows/).
Select the Toolkit components if the NVIDIA driver already works. Verify the
MSVC toolset against the support table for the **installed Toolkit release**.

Open **Developer PowerShell for VS 2022** targeting x64, not Git Bash.
Run these checks before configuring:

```powershell
nvidia-smi
nvcc --version
nvcc --list-gpu-code | Select-String 'sm_120'
Get-Command cl, cmake, git
```

Stop if the GPU or `sm_120` isn't listed. Clone and build:

```powershell
git clone https://github.com/ggml-org/llama.cpp.git
Set-Location llama.cpp
git rev-parse HEAD
cmake -S . -B build-blackwell -G "Visual Studio 17 2022" -A x64 -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=120
if ($LASTEXITCODE -ne 0) { throw "CMake configure failed" }
cmake --build build-blackwell --config Release --target llama-cli llama-server --parallel 8 2>&1 | Tee-Object -FilePath build-blackwell.log
if ($LASTEXITCODE -ne 0) { throw "Build failed; check build-blackwell.log" }
```

Run the GPU check with your real GGUF path:

```powershell
$cli = ".\build-blackwell\bin\Release\llama-cli.exe"
& $cli --list-devices
& $cli -m "D:\models\model.gguf" --device CUDA0 --n-gpu-layers all --fit off -c 2048 --single-turn -p "Reply with GPU test." -n 24 2>&1 | Tee-Object -FilePath gpu-check.log
```

## Debian 13 amd64

Keep your working driver, Secure Boot, and signed modules in place. These are
userspace build steps. Install build tools if missing:

```bash
sudo apt install build-essential cmake ninja-build git libssl-dev
nvidia-smi
nvcc --version
nvcc --list-gpu-code | grep -w sm_120
gcc --version
```

If `nvcc` is missing, check whether the installed Toolkit's `bin` directory
is on PATH before installing anything. Otherwise use
[NVIDIA's Debian Toolkit instructions](https://docs.nvidia.com/cuda/cuda-installation-guide-linux/),
select a toolkit-only package for the intended version, and review the package
manager's simulated transaction before installing. Stop if it proposes replacing
your driver or kernel module. Don't install an extra driver or change MOK for this build.

From your source checkout directory:

```bash
git clone https://github.com/ggml-org/llama.cpp.git
cd llama.cpp
git rev-parse HEAD
cmake -S . -B build-blackwell -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=120
set -o pipefail
cmake --build build-blackwell --target llama-cli llama-server --parallel 8 2>&1 | tee build-blackwell.log
```

Stop on configure/build errors. Run the GPU check:

```bash
./build-blackwell/bin/llama-cli --list-devices
./build-blackwell/bin/llama-cli -m "$HOME/models/model.gguf" \
  --device CUDA0 --n-gpu-layers all --fit off -c 2048 --single-turn \
  -p "Reply with GPU test." -n 24 2>&1 | tee gpu-check.log
```

## What counts as a pass

Use the actual device identifier printed by `--list-devices` if it differs
from `CUDA0`. The log must name the intended GeForce GPU and show that
**all reported model layers were offloaded**. Check VRAM use with
`nvidia-smi` during generation. A successful text reply by itself doesn't
prove GPU offload. llama.cpp can still use the CPU for host tasks.
If VRAM is insufficient, pick a smaller GGUF or reduce context and retest;
do not call a partial/off-CPU run a pass.

If CMake picked the wrong Toolkit, reconfigure in a fresh build directory
with `-DCMAKE_CUDA_COMPILER` set to the full path of the intended nvcc.
If nvcc rejects the host compiler, check the Toolkit's compatibility table
and select a supported compiler rather than bypassing the check. For a
failed build, share the upstream commit, `nvcc --version`, and the relevant
error from `build-blackwell.log` or `gpu-check.log`.

See the [upstream build guide](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md#cuda)
and [CLI option reference](https://github.com/ggml-org/llama.cpp/blob/master/tools/cli/README.md).
This guide does not install or connect a llama.cpp adapter to MCP.
