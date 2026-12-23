# .toolchain/tests/cases/calls.toml

The group `calls` checks `.toolchain/tools/calls.py`, and the made inputs of the dumps in `.toolchain/tools/rewrite.py`.

The first case is a rule case and a table: `.toolchain/tests/data/calls/rules.py <root> <seeds>`. Each line of its input is a mode, and each row runs 1 mode.
It runs the code of `calls.py` and of `rewrite.py` in its own process, so an input runs no clang and no zig.

The rule of the graph: for each seed, it makes 16 projects with xorshift, and the last one is forced. A project has 1 to 3 sources of `src` and at times `include/g.h`, each with 1 to 3 functions.
A function is `static` or not, and it calls 0 to 3 names: the functions of the project, `setjmp` or `longjmp`, `malloc` or `free`, or `printf`. `[check] init` is a random list of globs.
`rules.py` writes the text of each file, and the tree of clang for each source: the functions with their places, a call at times in a macro, a declaration with no body, and a function outside `src` and `include`.
It gives the trees to `defined`, `graph_of` and `faults`, with a root that holds the texts. `faults` must give the faults of `.toolchain/docs/calls.py.md`, *The checks*, at their lines, and no other fault.
The forced project has `make` and `grow` in `src/a.c`, the file of init, and `walk` in `src/b.c`, which calls both. Thus each seed has an A6 fault through other calls.

The rule of the made inputs: for each seed, it makes 16 sets of 2 to 6 artifacts, and the last one is a forced chain of 3. Each artifact makes a file, and reads 0 to 2 files of other artifacts, mostly of the artifacts before it.
Some artifacts need the dumps, at times with an input that no artifact makes, and at times the build of the makers stops.
`inputs_made` must stop with the text of an input that no step makes, or name a closed ring of the graph for a cycle, or build each maker of a needed input, also through other inputs, in the order of the artifacts. When that build stops, it names the makers.

For each mode, it writes `seed <n>: <rule>: <fault>` for each input that breaks a rule. Then it writes `the reach of <kind>: <n>`, the count of the inputs of each kind, and `<rule>: <n> seeds, <n> fail`.
A row claims 0 faults for the 2 rules, and a reach of 1 or more for each kind of its part. Thus a cut that the seeds do not reach fails its row too.
The input of each row is `kept`, and its false input is a mode that cuts 1 part of `calls.py` or of `rewrite.py`. The rule writes `the cut <mode> finds no text of <file> to change` if the file no longer holds that part.

| Kind | The inputs |
| --- | --- |
| `self`, `mutual` | A function that calls itself, or functions that call each other. |
| `static-twin` | 2 functions with 1 name. |
| `jump`, `direct` | A call of `setjmp` or `longjmp`, or of `malloc` or `free` outside the files of init. |
| `indirect`, `deep` | A call of a function of init that takes memory, directly or only through other calls. |
| `init` | A function of a file of init that calls `malloc` or `free`. |
| `macro`, `prototype`, `outside`, `header` | A reference in a macro, a declaration with no body, a function outside `src` and `include`, and functions of `include/g.h`. |
| `made-unmade`, `made-cycle`, `made-stopped` | An input that no step makes, a cycle, and a build that stops. |
| `made-direct`, `made-deep`, `made-none` | The makers of the needed inputs, makers through other inputs too, and no maker. |

| Mode of the false input | Cut |
| --- | --- |
| `no-self` | A function that calls itself is no cycle. |
| `no-mutual` | A group of functions is no cycle. |
| `no-static` | A `static` function is known by its name only. |
| `no-jumps` | No check of `setjmp` and `longjmp`. |
| `no-direct` | No check of a call of `malloc` and the others. |
| `no-indirect` | No check of a call of a function of init that takes memory. |
| `no-depth` | Only a direct call of `malloc` takes memory. |
| `no-init` | No file is a file of init. |
| `no-expansion` | A reference in a macro has the place of its spelling. |
| `no-body` | A declaration with no body is a function too. |
| `no-tops` | A function outside `src` and `include` is a function too. |
| `line-from-0` | The line of a fault counts from 0. |
| `no-unmade` | No check of an input that no step makes. |
| `open-cycle` | The text of a cycle does not end with its first artifact. |
| `no-transitive` | The dumps build only the direct makers of the needed inputs. |
| `no-stopped` | A build that stops gives no text. |

The other cases run `calls.py` with clang and zig.

| Project | Content |
| --- | --- |
| `.toolchain/tests/data/calls/graph` | `src/start.c` takes memory, and `[check] init` names it. `src/walk.c` holds a function that calls itself, 2 functions that call each other, a long jump, a call of `realloc`, and a call of `make_pool` of `src/start.c`. |
| `.toolchain/tests/data/calls/excused` | The same sources, with an exception of C4 for `walk`, and an exception of A6 for `src/walk.c`. |

| Case | Claim | False variant |
| --- | --- | --- |
| an exception for one function and one for a file | 4 faults, and none names `walk` or A6. | The project `graph`. |
| calls reads a source that includes a header that only a step makes | The project of `graph/cut` of the build cases, in a clean folder. `calls` builds `cut.h` before the dump, and finds no fault. | `graph/cut_none`: `show` has no `inputs`, so no step makes `cut.h` before the dump, and the dump stops. |
