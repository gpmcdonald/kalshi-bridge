# Local Docker demo

- `Dockerfile`: builds the fixture-only demo as a non-root user.
- `Dockerfile.dockerignore`: allows only the files needed from the repo-root build context.
- `demo_container.py`: starts the demo app without live-provider settings.
- `smoke_demo.py`: checks token enforcement and an MCP fixture call across HTTP.

Build from the root with `docker build -f deployment/Dockerfile -t kalshi-bridge-demo .`.
See the [full local smoke-test commands](../docs/ARCHITECTURE_AND_CI.md#run-the-same-demo-locally).
After changing a copied module or dependency, review the copy and allowlist
together. Keep this demo on loopback and do not load provider keys into it.
