# .toolchain/tests/cases/shape.toml

The group `shape` checks `shaped` of `.toolchain/tools/build.py`: `.toolchain/docs/build.py.md`, *The key of a compile*.
Its case is a table. It runs `shape_rule.py` of `.toolchain/tests/data/shape` on the 6 seeds of the case, and the program answers each row.

For each seed, the program draws a project of 4 sources and 4 headers, with includes, macros, a `##`, an `#include` of a macro and `assert`.
It draws the `-D` flags of the artifact, and a copy in a tree with 1 changed source. In half of the seeds, a header of the tree also changes.
Each seed also has an artifact with the input folder `gen`. Its source `src/fed.c` includes `gen/g.h`, which reads the macro `SHAPE_G`, and its `-D` flags hold `-DSHAPE_G=7`.
Each seed also has an artifact in the tree whose source `own/given.c` includes `SHAPE_I`. Its `-D` flags hold `-DSHAPE_I="i2.h"`, and the tree changes `own/i2.h`.
For each source, in the project and in the tree, `zig cc -E -P` of the command of `shaped` must give the text of the whole command.
A source of the tree that compiles from the project names its file in the project, so the rule reads each path of the tree as its path in the project.
The program keeps each text of zig in `<build>/shape/oracle/<digest>.txt`, with the store `oracle.py` of `.toolchain/tests/data/keys`: `keys.toml.md` gives the digest.
Thus each world of `--break` and each later run reads the text, and runs zig only for a new job. The command under test is in the digest, and it has the target `x86_64-linux-gnu`, so zig reads only its own headers.
Each row names a mode. Each mode other than `kept` cuts one part of `shaped`, and each row claims the reach of the rule. It also writes the line `inputs:`.
The program also writes if the mode fails in every seed, and if it fails in at least 1 seed.

| Row | Claim | False variant |
| --- | --- | --- |
| each command of shaped preprocesses to the text of the whole command | 0 fail, and at least 1 drop of a `-D`, 1 source that leaves the tree, 1 `-D` that `system_read` keeps, 1 source of an artifact with inputs, and 1 source of `own` that stays in the tree. | `named`. |
| a drop of each named define fails the shape rule | `named` drops each `-D` that the scan finds: it fails in at least 1 seed, and drops at least 1 `-D`. | `kept`. |
| a tree with no changed file fails the shape rule in every seed | `tree` takes no file of the tree as changed. Each seed changes a source that it compiles, so it fails in every seed, and at least 1 source leaves the tree. | `kept`. |
| a drop of the defines of the system fails the shape rule | `system` keeps no `-D` for the headers of the system: it fails in at least 1 seed, and drops at least 1 `-D`. | `kept`. |
| a drop of the defines of an artifact with inputs fails the shape rule in every seed | `inputs` shapes an artifact with inputs as an artifact with none. The scan does not read the input folders, so it drops `-DSHAPE_G=7` in every seed. | `kept`. |
| a reach with no define of the artifact fails the shape rule in every seed | `given` gives `reach` no `-D`. The scan then reads `i1.h`, so `own/given.c` leaves the tree and misses the changed `i2.h`. | `kept`. |
