# .toolchain/tests/cases/children.toml

The group `children` checks the environment that `.toolchain/tools/shared.py` gives to each child of a tool, and the folder of the locks of `.toolchain/tools/locks.py`.

The case is a rule case and a table: `.toolchain/tests/data/children/children_rule.py <root> <seeds> <case>`. Each line of its input is a mode, and each row runs 1 mode.
For each seed, it makes 6 pairs of trees in the folder of the case. Each tree has a drawn build folder and cache folder, and some have the settings of one machine.
The user of each tree has drawn values of the 5 variables: none, a folder, or a folder that is not there. `MC23T_LOCKS` and `MC23T_MACHINE` are set or not. On Windows, the registry of some users states no `TEMP`.

A tool of a tree starts through `project.py`, as `cla` or as `clean`. It starts a grandchild, which writes its variables and its temporary folder.
The tool of the first tree then takes the lock `gpu`, and starts a tool of the second tree while it holds it. With no stated folder, no tool takes a lock, so that the case writes nothing outside its folder.

The rule has 4 parts:

1. Each grandchild has the temporary folder and the caches of its tree, and its temporary folder is there.
2. A child of `clean` has the variables of the user, and the build folder is not made.
3. Both trees give 1 folder of the locks. It is the stated one, and else it is in no tree and in no temporary folder of the user.
4. The second tree cannot take the lock that the first one holds.

It writes 1 digest of the pairs of each seed, then `the reach of <kind>: <n>`, then `the environment of the children: <n> seeds, <n> fail`.
The input of each row is `kept`, and its false input is a mode that cuts 1 part:

| Mode of the false input | Cut |
| --- | --- |
| `no-tmp` | `TMP` keeps the value of the user. |
| `no-temp` | `TEMP` keeps the value of the user. |
| `no-tmpdir` | `TMPDIR` keeps the value of the user. |
| `no-caches` | The caches keep the values of the user. |
| `no-local-file` | The settings of one machine do not count. |
| `no-folder` | No tool makes the temporary folder. |
| `one-build` | The build folder has a fixed name. |
| `one-cache` | The cache folder has a fixed name. |
| `not-alone` | `shared.py` sets no environment. |
| `clean-too` | `clean.py` sets the environment as each other tool. |
| `locks-of-the-run` | The folder of the locks is in the temporary folder of the run. |
| `temp-of-the-run` | On Windows, with no `TEMP` of the user in the registry, the folder of the locks is in the temporary folder of the run. |
| `no-stated-place` | `MC23T_LOCKS` does not count. |
