# .toolchain/tests/cases/shape.toml

The group `shape` checks `shaped` of `.toolchain/tools/build.py`: `.toolchain/docs/build.py.md`, *The key of a compile*.
Its case is a table. It runs `shape_rule.py` of `.toolchain/tests/data/shape` on 6 seeds, and the program answers each row.

For each seed, the program draws a project of 4 sources and 4 headers, with includes, macros, a `##`, an `#include` of a macro and `assert`.
It draws the `-D` flags of the artifact, and a copy in a tree with 1 changed file.
For each source, in the project and in the tree, `zig cc -E -P` of the command of `shaped` must give the text of the whole command.
A source of the tree that compiles from the project names its file in the project, so the rule reads each path of the tree as its path in the project.
Each row names a mode. Each mode other than `kept` cuts one part of `shaped`, and each row claims the reach of the rule.

| Row | Claim | False variant |
| --- | --- | --- |
| each command of shaped preprocesses to the text of the whole command | 0 fail, and at least 1 drop of a `-D`, 1 source that leaves the tree, and 1 `-D` that `system_read` keeps. | `named`. |
| a drop of each named define fails the shape rule | `named` drops each `-D` that the scan finds: at least 1 fail. | `kept`. |
| a tree with no changed file fails the shape rule | `tree` takes no file of the tree as changed: at least 1 fail, and at least 1 source that leaves the tree. | `kept`. |
| a drop of the defines of the system fails the shape rule | `system` keeps no `-D` for the headers of the system: at least 1 fail. | `kept`. |
