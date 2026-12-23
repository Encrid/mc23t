# .toolchain/tests/cases/rewrite.toml

The group `rewrite` checks how `parsed` of `.toolchain/tools/rewrite.py` reads a syntax tree: `.toolchain/docs/rewrite.py.md`, *The syntax tree*.
Each case writes a small tree into `{case}/tree.json` with `files`. The root of the project is `/r`.
Each case sets the size of a part to 100 characters. Thus a node continues into the next part, and `parsed` also drops the text that it read.
The cases of the groups `branches`, `leaks` and `fail` run `parsed` on the trees of real files, in parts of 16 MiB.

The 3 rule cases of `settled` run `.toolchain/tests/data/rewrite/settled.py` on their seeds: `.toolchain/docs/rewrite.py.md`, *The tree*.
For each seed, it writes a project of 6 to 11 files in `src`, `src/x`, `include` and `include/y`, with an empty folder, and runs `copy_area` and `settled` on it.
Then it changes the bytes of a file, removes a file, makes a file into a folder and the folder `src/x` into a file, changes the case of a name, and adds a file and an empty folder.
It leaves `tree.new` with a file in it, and a file in the tree that the run does not write, as a run that stopped halfway. Then it runs `copy_area` and `settled` again.
It checks 3 rules, and writes `seed <n>: <rule>: <fault>` for each fault, and `<rule>: <count> seeds, <count> fail` for each rule:

- The copies: the tree holds each file of the project and `c23b_area.c`, with its exact name and bytes, and each folder, also an empty one.
- The removed files: the tree holds no other file or folder, and `tree.new` is gone. `copy_area` clears the left-over `tree.new`, and `settled` removes the new one.
- The stamps: each file whose name and bytes did not change keeps its time and its number of file of the system.

If `settled` stops on a seed, each rule fails on it. The program ends with 0, so the line of each rule gives the verdict.
The false variant of each case cuts `settled`: `no-replace` moves no copy, `no-unlink` removes no file, and `no-compare` replaces each file.
With `no-unlink`, no file becomes a folder, because `settled` cannot make a folder where the file stays. Thus the cut fails by `is still there`.

| Case | Claim | False variant |
| --- | --- | --- |
| a syntax tree read in small parts keeps the nodes that a run reads | The tree holds a `typedef` with no location, `malloc` of a header of the system with 1 parameter, a `struct` of that header, the function `go` of `/r/src/a.c` with its body, and the variable `kept` with no file in its location. `parsed` keeps `malloc` with its parameter, `go` whole, and `kept` with the file `/r/src/a.c` of the location before it. It drops the `struct`. | `go` is in the header `/usr/include/go.h`. Thus `kept` is in that header too. |
| a syntax tree that ends too soon is not JSON | The tree has no `]` at the end of its top. `parsed` gives `ValueError`, and the case writes `the tree ends too soon`. | The tree ends with `]}`. |
| settled leaves each copy of a run in the tree, with its exact name, its bytes and its folders | `the copies: <count> seeds, 0 fail`. | `no-replace`. |
| settled removes each file and folder that a run no longer writes, and copy_area clears a left-over tree.new | `the removed files: <count> seeds, 0 fail`. | `no-unlink`: a removed file and the stray file stay. |
| settled keeps the stamp of each copy whose bytes did not change | `the stamps: <count> seeds, 0 fail`. | `no-compare`. |
