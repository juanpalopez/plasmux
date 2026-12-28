# plasmux

A terminal multiplexer written in Blood (`package.blood` + `.blood` files).

- Run `blood guide` for the language, `blood guide std` for the standard library, and `blood guide list` for all topics.
- Run `blood test` while editing, then `blood check` and `blood lint` once at the end.
- Tests live next to the code in `*_tests.blood`.
- Look for an existing Blood package before writing one. `pty`, `vt`, `terminal` and `tui` in the Blood repository cover much of what a multiplexer needs.
- Speed and footprint are goals. Measure before and after a change that claims to improve them.
- Never put a benchmark number in the docs without the command that reproduces it.
