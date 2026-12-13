# .toolchain/tests/cases/signals.toml

The group `signals` checks `allowed` of `.toolchain/tools/signals.py`.
Each case runs `.toolchain/tests/data/signals/drive.py <file>`, which gives each case of `<file>` to `allowed`, and writes `allowed: <name>`.
The files are in `.toolchain/tests/data/signals`.

The group `test` runs the other functions, `started`, `sent` and `Console`, with the cases of a script: `.toolchain/tests/docs/test.toml.md`.

| Case | Claim | False variant |
| --- | --- | --- |
| a script that the checks allow | `good.toml` waits, sends an interrupt, ignores it and closes the output: `allowed: stop`. | `both.toml`. |
| an interrupt and a termination in 1 case | `both.toml` stops with the message of the 2 signals. | `good.toml`. |
| a signal other than interrupt that the case ignores | `ignored.toml` ignores a termination, and stops. | `good.toml`. |
| a wait after the output is closed | `closed.toml` waits after it closes the output, and stops. | `good.toml`. |
