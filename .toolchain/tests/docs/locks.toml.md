# .toolchain/tests/cases/locks.toml

The group `locks` checks `.toolchain/tools/locks.py`, through its command:

```sh
python .toolchain/tools/locks.py <folder> <seconds> <use> ...
```

The command takes the lock of each use in `<folder>`, writes `held <uses>`, and holds them for `<seconds>` or until its input ends.
The helper of a case holds a use for 2 seconds. Thus the command waits for it, then takes it.
The group `test` runs `uses_locked` through the uses of the groups: `.toolchain/tests/docs/test.toml.md`.

| Case | Claim | False variant |
| --- | --- | --- |
| the uses are held in the order of their names | `zeta` and `alpha` give `held alpha zeta`. | Only `alpha`. |
| a use that another run holds | The helper holds `gpu`. The command writes the line of the wait, then `held gpu`. | The helper holds `display`. |
| a run with no use | The command stops with its usage. | The use `gpu`. |
