# Local model inference on NVIDIA CUDA

`transformers_cuda.py` loads a local safetensors model with Transformers and
runs inference on CUDA through PyTorch. It stops when CUDA is unavailable.
See [the client setup](../README.md) for the full command.

There are no `.cu` files or custom CUDA kernels to compile in this repo.
Install a CUDA-enabled PyTorch build for your GPU. If a future client actually
builds custom kernels, put its source, build files, and exact compiler/test
commands in their own documented CUDA subfolder.

For the alternative backend, follow [Build llama.cpp on Windows 11 or Debian 13
for RTX Blackwell](LLAMA_CPP_BLACKWELL.md). That guide clones the upstream
C++/CUDA source and verifies the model layers actually land in VRAM.
