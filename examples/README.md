# Protocol examples

- [endpoint_examples.py](endpoint_examples.py): synchronous Python calls, offline recipes, and GET previews.
- [async_example.py](async_example.py): runs two independent bridge reads concurrently using HTTPX.
- [typescript_example.ts](typescript_example.ts): makes the same reads from Node.
- [Python recipe guide](PYTHON_EXAMPLES.md) and [sync, async, and TypeScript comparison](SYNC_ASYNC_TYPESCRIPT.md): explanations and copyable commands.

Start with `python -m examples.endpoint_examples --check` from the repo root.
To add a recipe, include representative tool arguments and keep the offline
check passing. For a new language, show the same initialize/list/call sequence
and compare the returned fixture with the Python client.
