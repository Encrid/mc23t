# tests/cases/fail.toml

The group `fail` checks `testing/failing_calls.py`, through `test`, `test --branches` and `test --leaks` of `testing/test.py`.
Each case runs `test.py` on a project of `tests/data/fail`, with its output in `{case}/out`: `failed`, `typed` for three cases, `library` for five cases, `swept` for four cases, or `rowed` for three cases.

The program `failed` takes a block with `first_block` of `src/first.c`, and a second block with `malloc` in `src/main.c`.
Then it takes a block with `calloc`, makes it bigger with `realloc`, and opens and shuts a door.
At each step that fails, it writes a line through `said` of `src/said.c`, and ends with the status of the step. It gives back each block that it took.
With an argument, a failed second block keeps the first block.

`tests/door.c` holds `door_open`, `door_lock`, `door_shut` and `say`, as a different project holds its functions. No count counts them.
`[failing_calls] with` names the file of the variable `listed`, which is `tests/fail.toml` by default.
That file lists `door_open` with `-1`, and `door_lock` with `false`. No file of `src` calls `door_lock`.
`tests/no_door.toml` lists only `door_lock`. `tests/misfit_list.toml` also lists `say`, and `tests/misfit_result.toml` also lists `door_shut`.
`tests/twice.toml` also lists `malloc`, which is always in the list.
The project has the dependency `door`, from the folder of the variable `lists`, which is `tests` by default.
Its list `tests/door.txt` holds one key and no file. Thus `take` writes one line `taken: door, package door` each time that it prepares the build.
The list `tests/kept/door.txt` holds the key `package kept`.

The program `typed` calls `start_one` and `start_two` of `tests/started.c`, and `[failing_calls.calls]` lists them with `-1`.
`tests/started.h` declares them as a header of a system does, with `#pragma clang system_header`.
The callback of `start_one` has the type `start_fn_t`, a `typedef` with `__attribute__((stdcall))`. The types of `start_two` hold `_Nullable` and `_Nonnull`.
Then `typed` starts a thread: with `pthread_create` in `src/posix/thread.c`, and with `CreateThread` in `src/windows/thread.c`.
The declaration of `pthread_create` on macOS holds `_Nullable` and `_Nonnull`, and the callback of `CreateThread` is a `typedef` with `__attribute__((stdcall))`.
`[failing_calls.calls]` lists `pthread_create` with `EAGAIN` and `CreateThread` with `nullptr`. The project builds with the flags of a project.

Its case `both` states no `fail`. The case `first` makes `start_one` fail, and `second` makes `start_two` fail.
The case `third` makes `pthread_create` and `CreateThread` fail, and each system calls one of them. The false variants state no `fail`.

The program `library` reads a byte with `fread`, finds a byte with `memchr` and a key with `bsearch`, takes an aligned block, and takes 2 copies of a text.
It takes the block with `aligned_alloc` in `src/posix/aligned.c`, and with `_aligned_malloc` in `src/windows/aligned.c`.
It takes the copies with `strdup` and `strndup`, and writes `no copy` with the status 5 when one of them fails.
`[failing_calls.calls]` of `library` does not list `aligned_alloc`, `strdup` and `strndup`, because they are always in the list.
The result of `fread` is a `size_t`, and the compiler spells it `__size_t`. The headers of glibc make `memchr` a macro with arguments.
The declaration of `bsearch` on Windows writes `__cdecl` in the type of its callback. The declaration of `aligned_alloc` checks its alignment.
Each case writes `a` to the program. The cases `read`, `byte`, `key`, `aligned`, `copy` and `copy of a part` each make one of these calls fail, and their false variants state no `fail`.

The project `parted` has the parts `alpha` and `beta`, and `alpha` uses `beta`. The program `beta` calls `malloc` once, and writes `made` or `no memory`.
The case `other part` of the group `alpha/alpha` runs `beta` with `fail = { malloc = 1 }`, and claims `made`. Its false variant runs `alpha`.
The case `own part` of the group `beta/beta` runs `beta` with the same `fail`, and claims `no memory`. Its false variant states no `fail`.
The case `alpha` runs `alpha`, so that a run of branches reaches its `main`.

| Case of the project | `fail` | Claim | False variant |
| --- | --- | --- | --- |
| `whole` | None. | `a door, opened and shut`, and the status 0. | The first call of `malloc` fails. |
| `first` | The first call of `malloc`. | `no first block`, and the status 1. | No `fail`. |
| `second` | The second call of `malloc`. | `no second block`, and the status 2. | The first call of `malloc` fails. |
| `leaky` | The second call of `malloc`, with the argument `keep`. | `no second block, and the first is kept`, and the status 2. | No `fail`. |
| `lost calloc` | The first call of `calloc`. | `no zeroed block`, and the status 3. | No `fail`. |
| `lost realloc` | The first call of `realloc`. | `no bigger block`, and the status 4. | No `fail`. |
| `door` | The first call of `door_open`. | `no door`, and the status 5. | No `fail`. |
| `nowhere` | The first call of `door_lock`. | `a door, opened and shut`, and the status 0. | The first call of `malloc` fails. |

| Case | Claim | False variant |
| --- | --- | --- |
| a listed call fails in a case, and the files of a program share one count | `test -k second` writes `second: as written`, and ends with 0. The first call of `malloc` is in `src/first.c`, and the second is in `src/main.c`. | `--break`, thus the false variant runs. |
| a false variant makes a different call fail | `test --break -k second` writes `second, made false: fails, as it must`, and ends with 0. | No `--break`. |
| calloc and realloc fail with nullptr | `test -k lost` writes that each of the two cases is as written. | `--break`. |
| a call of a different project fails with its own value | `test -k door` writes `door: as written`. | `--break`. |
| a listed call that the code does not make fails nothing | `test -k nowhere` writes `nowhere: as written`. | `--break`. |
| cases with and without failed calls in one run | `test` runs the 8 cases, and writes `failed: 8 cases: 8 as written`. | `--break`. |
| a case that states fail prepares the build one time | `test -k second` makes the build and the run `fail`, and writes `taken: door, package door` one time. | With `--set lists=tests/kept`, `test` prepares the build and the run `fail`, and writes `taken: door, package kept`. |
| a listed call whose callback is a typedef with a calling convention fails | `test -k first` on `typed` builds the run `fail`, and writes `first: as written`. | `--break`. |
| a listed call whose types hold nullability marks fails | `test -k second` on `typed` builds the run `fail`, and writes `second: as written`. | `--break`. |
| the thread call of each system fails | `test -k third` on `typed` builds the run `fail` with the declaration of the system, and writes `third: as written`. | `--break`. |
| a listed fread fails, and its result of size_t builds | `test -k read` on `library` writes `read: as written`. | `--break`. |
| a listed memchr fails, also where a macro of its header has its name | `test -k byte` on `library` writes `byte: as written`. | `--break`. |
| a listed bsearch fails, also where its declaration writes a calling convention | `test -k key` on `library` writes `key: as written`. | `--break`. |
| an aligned allocation fails, also where its declaration checks the alignment | `test -k aligned` on `library` writes `aligned: as written`. | `--break`. |
| strdup and strndup fail with nullptr | `test -k copy` on `library` writes `copy: as written` and `copy of a part: as written`. | `--break`. |
| a call that [failing_calls.calls] does not list | With `--set listed=tests/no_door.toml`, `test` stops: `the case door makes door_open fail, and [failing_calls.calls] does not list it`. | No `--set`. |
| a call that two tables list | With `--set listed=tests/twice.toml`, `test` stops: `[failing_calls.calls] lists malloc two times`. | No `--set`. |
| a file of [failing_calls] with that is not there | With `--set listed=tests/none.toml`, `test` stops: `[failing_calls] with: <file> is not there`. | No `--set`. |
| a listed call with no fixed list of arguments | With `tests/misfit_list.toml`, `src/said.c` calls `say`, which has `...`, and `test` stops. | No `--set`. |
| a listed call that gives no result | With `tests/misfit_result.toml`, `src/main.c` calls `door_shut`, which gives `void`, and `test` stops: `door_shut gives no result`. | No `--set`. |
| test --branches reaches the branch of each failed call | `test --branches` writes `branches: 19 branches, 19 reached`, and ends with 0. | `-k whole`, thus no call fails. |
| test --leaks counts the path of a failed call | `test --leaks -k leaky` writes `leaks: leaky keeps 1 memory`, and stops. | The case `second`, which gives back the first block. |
| a failed call takes nothing in test --leaks | `test --leaks -k second` writes `second: as written` and `leaks: 1 cases, 1 give back what they take`. | The case `leaky`. |
| a listed call through a pointer variable fails at its number | `test -k pointed` on `pointed` writes `pointed: as written`: `src/table.c` defines the pointer, and `src/pointed.c` calls it and gets -1. | `--break`. |
| a listed call through a pointer variable with no number calls its function | `test -k whole` on `pointed` writes `whole: as written`: the call through the pointer gives 42. | `--break`. |
| a full run refuses a call only in the programs of the part of the case | `test` on `parted` writes `other part: as written` and `own part: as written`. | `--break`. |
| a case refuses the calls of the parts that it names | `test -k "named parts"` on `parted`: the case of `alpha` runs `beta` with `fail_parts` `alpha` and `beta`, so the 1st `malloc` of `beta` fails, and the case writes `named parts: as written`. | `--break`: `fail_parts` names only `alpha`, so `beta` writes `made`. |
| fail_parts that names no part of the project | A copy of `parted` with `tests/data/fail/named/beta.toml`, whose case names the part `gamma`: `test` stops with `the case own part states fail_parts gamma, and each must name a part of the project`. | The case file of `parted`, with no `fail_parts`. |
| a run of a part gives what a full run gives | `test --part alpha` on `parted` writes `other part: as written`. | `--break`. |
| the run of branches refuses a call only in the part of the case | `test --branches` on `parted` writes `other part: as written` and `own part: as written`. | `-k own`, thus `other part` does not run. |
| the run of leaks refuses a call only in the part of the case | `test --leaks` on `parted` writes `other part: as written` and `own part: as written`. | `-k own`, thus `other part` does not run. |
| a sweep refuses each call in turn, in 1 run of the command | `test` on `swept` writes `each refused malloc of take_two gives nothing: as written`. The case of `swept` claims the line of the first refused `malloc`, of the second, and `2 refused calls, then taken`. | `--break`. |
| the break run of a sweep runs its false variant on the build that can fail | `test --break` on `swept` writes `each refused malloc of take_two gives nothing, made false: fails, as it must`: the false variant sweeps `take_one`, which has 1 `malloc`. | A run with no `--break`. |
| a sweep gives back what the code takes in each turn | `test --leaks` on `swept` writes `leaks: 1 cases, 1 give back what they take`. | `--break`, which `--leaks` refuses. |
| a sweep of a call that no list has | `test` stops for `tests/unlisted.toml` of `swept`, which sweeps `take_one`: `makes take_one fail, and [failing_calls.calls] does not list it`. | The case file `swept.toml`. |
| a hold makes one thread wait for a call of another, so the order of 2 threads is the same in each run | `test` on `held` writes `held: 3 cases: 3 as written`. The case `worker` names its file and its release by the values `{worker_file}` and `{release}` of each target. | `--break`: each hold is in the file of the other thread, so the order turns. |
| a hold with no times is refused | A copy of `held` with `wrong/keys.toml`: `test` stops with `a hold has exactly the keys file, call, at, until and times`. | The case file `wrong/refused.toml`, with no hold. |
| a hold of a call that [failing_calls.calls] does not list is refused | A copy of `held` with `wrong/unlisted.toml`, which holds `puts`: `test` stops with `holds at call puts, and [failing_calls.calls] does not list it`. | The case file `wrong/refused.toml`. |
| a hold in a file that is not a C file is refused | A copy of `held` with `wrong/file.toml`, which holds in `src/held.h`: `test` stops. | The case file `wrong/refused.toml`. |
| a hold at the call 0 is refused | A copy of `held` with `wrong/count.toml`: `test` stops with `states the hold at 0, and it is a count of 1 or more`. | The case file `wrong/refused.toml`. |
| a fail of a call that gives no result is refused | A copy of `held` with `wrong/void.toml`, which makes `done` fail: `test` stops with `done gives no result, so no case can make it fail`. | The case file `wrong/refused.toml`. |
| a call with no result and a value in [failing_calls.calls] is refused | A copy of `held` whose `[failing_calls.calls]` gives `done` the value `0`: `test` stops with `done gives no result, so its value in [failing_calls.calls] is the empty text`. | The project file of `held`. |
| a call with a result and the empty text in [failing_calls.calls] is refused | A copy of `held` whose `[failing_calls.calls]` gives `wait_turn` the empty text, with `wrong/holding.toml`: `test` stops. | The project file of `held`. |
| a file of the layer whose path holds a space is refused | A copy of `held` with `worker.c` in `src/a b`: `test` stops with `src/a b/worker.c holds a space`. | The project file and the folders of `held`. |

The program `held` runs `worker` of `src/worker.c` on a 2nd thread, and `mine` of `src/held.c` on the main thread.
Each one calls `wait_turn`, then writes its name, then calls `done`, which gives no result.
The case `worker` holds `wait_turn` of `src/worker.c` until 1 call of `done`, and claims `main` before `worker`. The case `main` holds the other thread.
The case `refused` makes the 1st `wait_turn` fail, and claims that each thread still writes its name.

The program `swept` is a test program: `tests/main.c` includes `sweep.h`, and sweeps the `malloc` of `take_two` of `src/take.c`, or of `take_one` with the argument `one`.

The program `rowed` is a test program of rows: `tests/main.c` gives its entry to `rows_run` of `rows.h`. Its table has 5 rows, which call `word_twice` of `src/word.c`, say their words, or give a word with `+` that is no mark.

| Case | Behavior | False variant |
| --- | --- | --- |
| a program of rows runs each line as a command, with its marks and its status | `test` on `rowed` writes `<row>: as written` for each of the 5 rows. | `--break`. |
| each row of a program of rows fails with its false input | `test --break` on `rowed` writes `rowed: 5 claims made false: 5 cases failed`. | A run with no `--break`. |
| a program of rows gives back what it takes | `test --leaks` on `rowed` writes `leaks: 1 cases, 1 give back what they take`. | `--break`, which `--leaks` refuses. |
