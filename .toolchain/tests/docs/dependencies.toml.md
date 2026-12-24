# .toolchain/tests/cases/dependencies.toml

The group `dependencies` checks `.toolchain/tools/dependencies.py`.

The first case is a rule case and a table: `.toolchain/tests/data/dependencies/rules.py <root> <seeds>`. Each line of its input is a mode, and each row runs 1 mode.
It runs `take` of `dependencies.py` in its own process, on files in memory: `located` gives a path of a disk in memory, and `make` copies a folder of that disk.
For each seed, it makes 24 projects with xorshift, and the last one is forced. A project has 1 to 4 dependencies, each from a folder or made first, at times optional, with a list in its folder or in the project.
A list holds the key `package` or not, at times `version`, and 1 to 3 files with their digests, at times with an empty line. A file is at times not there or not what its list states, and its copy is at times there, right or changed.
At times a folder or a list is not there. An `[[agree]]` compares the key `package` of some of the dependencies, with a length from 3 to 6.
The forced project has 2 dependencies, with the packages `alpha` and `alphabet`, and a length of 4 or 5. Its third dependency is optional, and its folder has no list.

The rule: `take` writes the lines of `.toolchain/docs/dependencies.py.md`, *take*, and sets the variable of each dependency that it reads to its `into` folder.
When it stops, it gives the text of the first fault, in the order of the steps, and writes no copy. Else it writes each copy that is not there with its digest, and no other copy. Each copy holds the data of its file in the folder of the dependency, also for a made dependency.
For each mode, it writes `seed <n>: the dependencies: <fault>` for each project that breaks the rule. Then it writes `the reach of <kind>: <n>`, the count of the projects of each kind, and `the dependencies: <n> seeds, <n> fail`. It also writes the line `inputs:`.
A row claims 0 faults, and a reach of 1 or more for the kind of its part. Thus a cut that the seeds do not reach fails its row too.
The input of each row is `kept`, and its false input is a mode that cuts 1 part of `dependencies.py`. The rule writes `the cut <mode> finds no text of dependencies.py to change` if the file no longer holds that part.

| Kind | The projects |
| --- | --- |
| `optional-gone`, `optional-list-gone` | An optional dependency whose folder, or list, is not there. |
| `list-gone` | A dependency that is not optional, and whose list is not there. |
| `copy-kept` | A copy that is there with the digest of its list. |
| `source-gone`, `tampered` | A file of a list that is not there, or that is not what the list states. |
| `disagree`, `prefix-agree`, `empty-key` | Values of an agree that differ, that differ only after the length, or that hold an empty value. |
| `made`, `taken` | A dependency with `make`, and a project that takes its dependencies. |
| `made-copy` | A copy from the folder of a made dependency. |
| `project-list` | A dependency that it reads by a list of the project. |

| Mode of the false input | Cut |
| --- | --- |
| `no-optional-dir` | No check of the folder of an optional dependency. |
| `no-list-check` | A list that is not there does not stop a dependency that is not optional. |
| `no-skip` | A right copy is written again. |
| `no-source` | No check that a file is there. |
| `no-digest` | No check of the digest of a file. |
| `no-agree` | No check of an agree. |
| `no-length` | An agree compares the whole values. |
| `no-make` | `make` does not run. |
| `no-optional-list` | No check of the list of an optional dependency. |
| `no-values` | No variable for a dependency. |
| `no-empty-key` | A list with no key of an agree stops `take`. |
| `list-in-source` | A list of the project is read in the folder of the dependency. |

The other cases run `fetch.py` on the project in `.toolchain/tests/data/dependencies`, with the output in `{case}/out`. Thus they read and write real files, and `make` runs as a command.
That project has four dependencies:

- `sample` takes the folder `{sample}`. The default of `sample` is `sample`.
- `made` copies the folder `{made}` into `{build}/made` with its `make`, then takes it. The default of `made` is `sample`.
- `maybe` takes the folder `{maybe}`, and is optional. The default of `maybe` is `nothing`, a folder that is not there.
- `pinned` takes the folder `{pinned}` by the list `pins.txt` of the project, and is optional. The default of `pinned` is `absent`, a folder that is not there.

An `[[agree]]` compares the key `package` of the three dependencies.

| Folder | Content |
| --- | --- |
| `sample` | `greeting.txt` and its list. The list gives the key `package` the value `sample`. |
| `tampered` | A `greeting.txt` that does not have the digest of its list. |
| `other` | A different `greeting.txt` and its list. The list gives the key `package` the value `other`. |
| `pins.txt` | The list of `pinned`, in the project: the key `package` with the value `pinned`, and the digest of `greeting.txt`. |

| Case | Claim | False variant |
| --- | --- | --- |
| a dependency, taken | With `--set pinned=sample`: the copies of `greeting.txt` in `taken/sample` and in `taken/pinned` hold `hello from a dependency`. `fetch` writes `taken: sample, package sample` and `taken: pinned, package pinned`, so it reads `pins.txt` by its path in the project. | Also `--set sample=tampered`. |
| a dependency that is made first | `fetch` writes `taken: made, package sample`. | `--set made=other`: `make` copies `other`, whose package does not agree with `sample`, thus `fetch` writes no line `taken: made, package sample`. |
