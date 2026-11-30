# Service integrations

`ravencalc.py` adds a narrow RavenCalc tool alongside the existing market-data
tools at a separate, opt-in MCP endpoint. The normal `server.py` and Docker demo
do not advertise this tool.

## Run RavenCalc locally

1. Start your RavenCalc server on **127.0.0.1:8791** with its programmatic
   `POST /api/compute` route enabled. Configure `RAVENCALC_API_KEY` in
   RavenCalc. This integration sends the key as `X-API-KEY` to that loopback
   endpoint only.
2. In a shell at this repo's root, set the same `RAVENCALC_API_KEY` and a
   `BRIDGE_TOKEN`. Set `DEMO_FIXTURES=1` if you want Kalshi tools to use
   test data while RavenCalc does real local math. Then run:

   ```sh
   python -m integrations.ravencalc
   ```

3. Point a client to `http://127.0.0.1:8788/mcp`. Discover
   `ravencalc_differentiate_monomial` with `tools/list`. Try
   `{"coefficient": 2, "exponent": 3}` and expect `6*x**2`.

The client needs the bridge token only. The adapter builds the math expression
from two tightly bounded integers. It cannot forward arbitrary expressions or
URLs. Keep this test deployment on loopback; it is not wired to a hosted Claude
connector.

## Add or upgrade an integration

1. Give each service a module and a narrowly named tool with an explicit schema.
2. Fix the destination and allowed operation in code. Validate arguments before
   calling the service, keep credentials server-side, and limit request time
   and response size.
3. Test discovery, a successful result, rejection of invalid inputs, and
   behavior when the upstream service is unavailable before expanding access.
