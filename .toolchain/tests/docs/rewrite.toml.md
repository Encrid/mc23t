# .toolchain/tests/cases/rewrite.toml

The group `rewrite` checks how `parsed` of `.toolchain/tools/rewrite.py` reads a syntax tree: `.toolchain/docs/rewrite.py.md`, *The syntax tree*.
Each case of `parsed` writes a small tree into `{case}/tree.json` with `files`. The root of the project is `/r`.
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

## The files that a run keeps

The 2 last cases are tables. Both run `.toolchain/tests/data/rewrite/kept_files.py <root> <seeds> <case> <rule>`, where the rule is `trees` or `names`. Each line of the input is a mode, and each row runs 1 mode.
For each seed, the program makes 40 inputs, and it writes 1 digest of them. It writes `the reach of <kind>: <n>`, then `the kept <rule>: <n> seeds, <n> fail`.

An input of `trees` is what zig gives: a whole tree, a tree that is cut, no byte or a different text, with 0 to 8 lines of errors and a status. Some inputs have no memory for the tree.
The program puts a stand-in in the place of the run of zig. It compares the result of `dumped` with the cause that the input has, and it compares the files that stay in the folder.

An input of `names` is a folder of zig: headers with known names, a kept file that is there, held or gone, and files of an older scan.
In some inputs the folder refuses the new file, the disk is full, the rename fails, or an older file is in use.
The program compares the result of `names_kept` with the names that it wrote into the headers, and it compares each file beside `lib`.

The input of each row is `kept`, and its false input is a mode that cuts 1 part:

| Mode of the false input | Cut |
| --- | --- |
| `no-bad` | No file `.bad` stays. |
| `no-status` | The status is always 0. |
| `no-size` | The size is always 0. |
| `every-line` | The stop tells each line of zig. |
| `no-json` | The error of the read of the tree goes on. |
| `no-unlink` | No file goes away. |
| `every-error` | Each error stops the dump. |
| `no-error` | No error stops the dump. |
| `no-memory` | The error of the memory goes on. |
| `no-guard` | No failed write is caught. |
| `rename-only` | Only a refusal of the rights is caught. |
| `part-stays` | The temporary file stays. |
| `no-rename` | The names go away with the temporary file. |
| `no-read` | The kept names are not read. |
| `read-stops` | An error of the read goes on. |
| `old-stays` | No older file goes away. |
| `new-goes` | The new file goes away too. |
| `old-stops` | An error of the removal goes on. |
| `no-libc` | Only the folder `include` is read. |

### kept_use

`kept_use.py` makes 12 inputs for each seed: a source of 0 to 6 lines, names, callbacks, and a row of 3 to 7 changes. `dumps` runs once at the start and once after each change.
A change gives new names, new callbacks, a new source, a new `rewrite.py` or `shared.py`, or removes the kept trees, or cuts each kept file. Or a different run uses the result, or the disk is full, or nothing changes. A full disk also has new names, so there is a result to write.
1 source in 5 includes a file by a macro that `scan.py` cannot read. The rule starts no zig: a stub of `dumped` makes the tree from the lines of the source.

The rule: after each change, the result is that of `found` for the tree of the present source, names and callbacks.
A run reads a tree only if no run before it kept a result for the same source, names, callbacks, `rewrite.py` and `shared.py`, or if it cannot read that result.
No part of a file stays.

| Mode of the false input | Cut |
| --- | --- |
| `any-mark` | The file of a result has the same mark for all names. |
| `any-key` | The file of a result has no key. |
| `no-names` | The mark holds no names. |
| `no-callbacks` | The mark holds no callbacks. |
| `no-keep` | No result is kept. |
| `keeps-unscanned` | A source with a key of `UNSCANNED` keeps its result. |
| `read-stops` | A result in use stops the run. |
| `write-stops` | A result that cannot be written stops the run. |
| `part-stays` | The part of a file stays after an error of the rename. |
| `no-shared` | The mark does not hold `shared.py`. |
| `cut-stops` | A file that is no JSON stops the run. |
| `write-outside` | The part of a file stays after an error of the write. |
| `raw` | The first run gives the result with the types of Python, and a later run gives the types of JSON. |

## The refusals

`refusals.toml.md` describes the program of this table.

| Case | Claim | False variant |
| --- | --- | --- |
| a dump of a file that is not there | `the dump of a.c needs <path>/a.c, and it is not there`. | The file is there. |
