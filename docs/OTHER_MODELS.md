# Use a model other than Claude

For local inference the supported example is
[Transformers with PyTorch CUDA](../clients/README.md), with no CPU fallback.
The model does not connect to MCP itself. Our client discovers tools with
`tools/list`, validates the model's proposed JSON request, executes
`tools/call`, and passes the result back for the model to explain.

The bridge is the same for the Claude app or a custom client. A future llama.cpp
client can reuse the MCP code while swapping out the model runner.
