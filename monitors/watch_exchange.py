"""Read exchange status once through Kalshi Bridge and print JSON."""

import json
import sys

from examples.endpoint_examples import run_bridge_sync


def main():
    try:
        status = run_bridge_sync("get_exchange_status", {})
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Exchange status check failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(status, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
