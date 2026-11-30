# Model clients

The Claude app already has an MCP client. For your own model, this folder is the
client layer: it discovers tools, validates a tool request from the model, calls
the bridge, and sends the result back for a plain-language answer.

## Transformers on PyTorch CUDA
See [cuda/](cuda/README.md) for the inference source and CUDA build notes.

`cuda/transformers_cuda.py` uses a local chat model directory. It requires a
CUDA-enabled PyTorch build that supports your GPU, plus Transformers 5.x and
Accelerate. Install PyTorch separately using the [official selector](https://pytorch.org/get-started/locally/)
for your machine, then install the client packages in the same environment:

```sh
python -m pip install "transformers>=5,<6" accelerate
python -c "import torch; print(torch.version.cuda, torch.cuda.is_available())"
```

Use a local safetensors snapshot of an instruction model with a chat template,
such as [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507).
This client does not download weights, run remote model code, or fall back to CPU.
Run from the repo root, with the bridge running and `BRIDGE_TOKEN` set:

```sh
python -m clients.cuda.transformers_cuda --model /path/to/local/model "Check exchange status and say whether this is fixture data."
```

For math, start the [RavenCalc integration](../integrations/README.md), set
`BRIDGE_EXAMPLE_URL=http://127.0.0.1:8788/mcp`, and ask
“What is the first derivative of 2*x^3? Use RavenCalc.”

## Add or upgrade a client

1. Keep the MCP sequence: initialize, notify, list tools, call an approved tool.
2. Replace only the model runner if switching to another backend, such as
   llama.cpp. No server changes are needed.
3. Keep an explicit allowlist. This teaching client accepts a single JSON tool
   request and fails if the model outputs anything else. For a model upgrade,
   verify the chat template and test tool choice, invalid replies, and a real
   answer against the fixture bridge before use.
4. Reuse the bridge-reported source label. Don't pass bridge/provider secrets
   to the model.
