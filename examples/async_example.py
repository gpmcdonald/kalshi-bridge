"""Use async Python to ask the same bridge for exchange status and schedule."""

import asyncio
import json

import httpx

from examples.endpoint_examples import call_params, config, message, unpack


async def main():
    url, headers = config()
    async with httpx.AsyncClient(headers=headers, timeout=15, follow_redirects=False, trust_env=False) as client:
        init = await client.post(url, json=message("initialize", {"protocolVersion": "2025-11-25",
                                 "capabilities": {}, "clientInfo": {"name": "kalshi-async-example", "version": "1.0"}}))
        init.raise_for_status()
        protocol = {"MCP-Protocol-Version": init.json()["result"]["protocolVersion"]}
        ready = await client.post(url, headers=protocol, json=message("notifications/initialized", request_id=None))
        ready.raise_for_status()

        async def read(name, request_id):
            response = await client.post(url, headers=protocol,
                                         json=message("tools/call", call_params(name, {}), request_id))
            response.raise_for_status()
            return unpack(response.json())

        status, schedule = await asyncio.gather(read("get_exchange_status", 2), read("get_exchange_schedule", 3))
        print(json.dumps({"status": status, "schedule": schedule}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
