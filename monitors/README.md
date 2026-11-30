# Monitors

Each monitor runs one read-only check through the bridge and exits. No model
or prompt is required. From the repository root, start the bridge in
[fixture mode](../README.md#1-add-the-hosted-bridge-to-the-claude-app-desktop-or-web)
and set the same `BRIDGE_TOKEN` in the terminal running the monitor:

```sh
python -m monitors.watch_exchange
```

The script prints JSON, including the bridge's source label. In fixture mode,
that label is `FIXTURE - NOT LIVE`. A failed check writes to stderr and exits
nonzero. For a trusted remote bridge, set `BRIDGE_EXAMPLE_URL` to its HTTPS
`/mcp` address. Keep the token out of files and logs.

## Add another monitor

1. Copy `watch_exchange.py` to a new file in this folder, such as
   `watch_schedule.py`.
2. Replace the tool name and arguments in `run_bridge_sync`. For example,
   `run_bridge_sync("get_exchange_schedule", {})`. Use
   [the Python recipes](../examples/PYTHON_EXAMPLES.md) to find valid tools and arguments.
3. From the repo root, test it with fixtures, using
   `python -m monitors.watch_schedule`. Check the source label and confirm
   that missing credentials or an unavailable bridge produce a nonzero exit.

If you want a recurring check, configure your OS scheduler to run the module
from the repo root with the bridge token supplied securely. This repository
does not install a schedule, send alerts, or place orders.
