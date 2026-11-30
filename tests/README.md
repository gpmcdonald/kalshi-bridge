# Python tests

`test_bridge.py` checks tool arguments, request signing, fixtures, HTTP and
stdio. Run `python -m unittest discover -s tests -v` from the root after
installing the [dev requirements](../requirements/README.md).

For a new test, use a fixture or fake provider rather than live credentials.
Add a regression test at the same boundary as the change (tool handler,
transport or provider) and include an invalid-input case.
