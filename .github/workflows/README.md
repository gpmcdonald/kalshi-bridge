# CI workflows

`bridge-ci.yml` defines separate Python and Docker jobs. When adding a check,
prefer fixture data and a short explicit timeout. Keep third-party actions
pinned and validate the matching local command first.
