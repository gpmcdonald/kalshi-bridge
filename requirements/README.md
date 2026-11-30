# Python dependencies

- `requirements.txt`: normal FastAPI server and request signing.
- `requirements-dev.txt`: server dependencies plus HTTPX for tests and the async example.
- `requirements-websocket.txt`: server dependencies plus the optional live WebSocket client.

Install from the repo root: `python -m pip install -r requirements/requirements.txt`.
To upgrade, change a pin in the smallest relevant file and rerun tests and the
Docker demo. CUDA packages are installed separately; see [the CUDA guide](../clients/cuda/README.md).
