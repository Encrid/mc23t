# .toolchain/tests/cases/calls.toml

The group `calls` checks `.toolchain/tools/calls.py`.
Each case runs it on a project of `.toolchain/tests/data/calls`, with `--out` in the folder of the case.

| Project | Content |
| --- | --- |
| `graph` | `src/start.c` takes memory, and `[check] init` names it. `src/walk.c` holds a function that calls itself, 2 functions that call each other, a long jump, a call of `realloc`, and a call of `make_pool` of `src/start.c`. |
| `excused` | The same sources, with an exception of C4 for `walk`, and an exception of A6 for `src/walk.c`. |
| `flat` | 1 source with a loop and no fault. |

| Case | Claim | False variant |
| --- | --- | --- |
| a function that calls itself | `src/walk.c:6: C4 'walk' calls itself`. | The project `flat`. |
| two functions that call each other | A fault of C4 for `is_even` and for `is_odd`. | The project `flat`. |
| a long jump | `src/walk.c:42: C4 'jump' calls longjmp`. | The project `flat`. |
| a call of realloc outside the files of init | A fault of A6 for `grow`. | The project `flat`. |
| a call of a function of init that takes memory | A fault of A6 for `refill`. No fault names `src/start.c`. | The project `flat`. |
| an exception for one function and one for a file | 4 faults, and none names `walk` or A6. | The project `graph`. |
| calls reads a source that includes a header that only a step makes | The project of `graph/cut` of the build cases, in a clean folder. `calls` builds `cut.h` before the dump, and finds no fault. | `graph/cut_none`: `show` has no `inputs`, so no step makes `cut.h` before the dump, and the dump stops. |
| a cycle of made inputs stops the dumps, and names its artifacts | `graph/cut_cycle` of the build cases: `cut.h` reads `b.h`, and `b.h` reads `cut.h`: `the made inputs of the dumps form a cycle: cut.h, b.h, cut.h`. | `graph/cut_chain`: `b.h` has no `inputs`, so there is no cycle, and `calls` finds no fault. |
| a made input of the dumps that does not compile stops the dumps, and says so | `graph/cut_broken`: `show` reads `{out}/bad.a`, and `data/bad.c` has no `;`: `the build of a made input of the dumps stopped: cut.h, bad`. | `fixed/bad.c` compiles, and `calls` finds no fault. |
| an input that no step makes stops the dumps | `graph/cut_gone`: `show` reads `{out}/gone.h`: `the dumps of show need <path>/gone.h, and no step of the build makes it`. | `graph/cut`: each input is made. |
