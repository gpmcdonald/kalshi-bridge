# Local model inference on NVIDIA CUDA

`transformers_cuda.py` loads a local safetensors model with Transformers and
runs inference on CUDA through PyTorch. It stops when CUDA is unavailable.
See [the client setup](../README.md) for the full command.

Use [native/](native/README.md) to verify the NVIDIA toolchain and build our
own small CUDA kernel independently of PyTorch and llama.cpp. The native
source, CMake build, and Windows/Debian commands live together.

For the alternative backend, follow [Build llama.cpp on Windows 11 or Debian 13
for RTX Blackwell](LLAMA_CPP_BLACKWELL.md). That guide clones the upstream
C++/CUDA source and verifies the model layers actually land in VRAM.
