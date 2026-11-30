# How the API, Claude, and GitHub Actions fit together

## Follow one request through Kalshi Bridge

1. Someone asks Claude, “Is the exchange active?” In the Claude app, the configured connector lets Claude discover the bridge's tools with MCP `tools/list`.
2. Claude calls `get_exchange_status` with MCP `tools/call`. The request is a JSON-RPC message sent to FastAPI at `/mcp`. For a hosted connector, it travels over HTTPS.
3. The bridge checks the token and arguments, then calls a specific upstream REST GET. In demo mode, it uses a synthetic fixture instead. There is no general-purpose tool that can hit arbitrary URLs.
4. The bridge returns structured data for Claude to explain, including a source label. For live ticker and trade samples, a separate read-only tool briefly connects to a WebSocket. Claude does not hold that connection open.

FastAPI serves the bridge. MCP describes the tools and how to call them. REST and WebSockets are ways for the bridge to get data. Claude uses the results to answer. See the [Python API examples](../examples/PYTHON_EXAMPLES.md), [sync vs. async guide](../examples/SYNC_ASYNC_TYPESCRIPT.md), and [tool coverage](COVERAGE.md).

## What to automate

| Concept | Role in Kalshi Bridge |
| --- | --- |
| Continuous integration (CI) | GitHub Actions runs tests on main pushes and pull requests targeting main. It verifies the Python tests, all 51 example recipes against fixtures, and an HTTP request to the built demo container. |
| Containerization | The Dockerfile gives the local demo a repeatable Python environment. The process runs as a non-root user. A build-context allowlist excludes local keys and unrelated files. |
| Continuous delivery | A verified build can be ready to release while a human controls when it goes live. This repository's workflow does not publish an image. |
| Continuous deployment | A passing change automatically goes live. This project deliberately does not do that. |
| Infrastructure as code (IaC) | A future deployment could version its hosting, DNS, and proxy setup. The Dockerfile describes the app image; it does not provision those resources. |
| GitHub App vs. Actions | Actions runs these checks in response to repository events. A GitHub App would make sense if another service needed its own GitHub identity and permissions. The bridge doesn't need one. |

The [Bridge CI workflow](../.github/workflows/bridge-ci.yml) has read-only repository access and uses a throwaway token and synthetic data. It does not request Kalshi credentials, deploy a service, or call the live APIs. To check a change on GitHub, open the pull request's **Checks** tab or the repo's **Actions** tab. Start with the first failed step.

## Run the same demo locally

The following uses a POSIX shell (Git Bash on Windows). Start Docker, then run this from the project directory:

```sh
docker build -f deployment/Dockerfile -t kalshi-bridge-demo .
export BRIDGE_TOKEN="$(python -c 'import secrets; print(secrets.token_hex(32))')"
docker run --rm -d --name kalshi-bridge-demo -p 127.0.0.1:8787:8787 -e BRIDGE_TOKEN kalshi-bridge-demo
python -m deployment.smoke_demo
docker stop kalshi-bridge-demo
unset BRIDGE_TOKEN
```

Keep the port bound to `127.0.0.1` on the host. This image always serves labeled fixtures, even if live settings are present in your shell. It tests the app locally; it does not make Claude's hosted connector able to reach your PC. For that separate step, see the [Claude app setup notes](../README.md#1-add-the-hosted-bridge-to-the-claude-app-desktop-or-web).

## Further reading

- [GitHub: Model Context Protocol](https://github.com/resources/articles/what-is-mcp-model-context-protocol)
- [GitHub Docs: Understand GitHub Actions](https://docs.github.com/en/actions/get-started/understand-github-actions)
- [Docker Learn: Write your first Dockerfile](https://docs.docker.com/learn/content/write-your-first-dockerfile/)
