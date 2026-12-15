# Shared files of a suite

`shared/<suite>/` holds files every skill of that suite uses. `python tools/build_catalog.py` copies them into each
suite skill's `references/_shared/`, so every skill still works when installed alone. Edit them here, never in the copies.
