# .toolchain/tests/cases/test.toml

The group `test` checks `.toolchain/tools/test.py`.
The first fourteen cases use the keys of a case. Their commands are short Python programs, thus they need no build.
The other cases run `test.py` on a project in `{case}`. Their `folders` copy the files of `.toolchain/tests/data/test` into it.

| File | Content |
| --- | --- |
| `.toolchain/project.toml` | A project with no artifact, and a timeout of 60 seconds. |
| `note.txt` | The line `written at the prompt`. |
| `held_put/holder.py` | A program that opens a file, writes `open`, and waits for a line. It then reads the file by the handle that it holds and by its path, and writes both. On Windows, the handle shares the read, the write and the delete. |
| `held_put/new.txt` | The line `new`. |
| `false/*.toml` and `uses/false/plain.toml` | The false input of a row: the fixture of the same name, with one change, which the row names. It keeps the name of the file and of each case, so the false variant fails only by that change. |
| `false/seeded/rule.toml` | `rule.toml` with the seeds 3 and 4, whose lists are short, so the mutant passes. |
| `false/still/table.toml` | `table.toml`, whose first row has its true input as its false input. |
| `passes.toml` | The case `passes`, which passes. |
| `fails.toml` | The case `fails`, which ends with the status 1. |
| `not_text.toml` | The case `bytes`, which ends with the status 1. Its command writes `a`, the byte 255, which is not UTF-8, and `b`. |
| `table.toml` | The table `greet` with 3 rows, which claims the status 0. Its command answers each name with `hello, <name>`, and an empty line with `no name`. Each program of a table writes `row <n>:` before each answer, and `row <n> done` after it. |
| `table_still.toml` | The same table. The false input of its first row is the input of the row. |
| `table_ends.toml` | The same table. Its command ends at the name `Bob`, which the second row gives. |
| `table_many.toml` | The same table. Its command writes 2 answers for each row. |
| `long_table.py` | A program that writes the table `long` into the project, and runs `test` on it. The table has 60 rows. Each input has 2000 characters, and each answer is 10 times its input. Each row claims the text that the program gets. |
| `table_paced.toml` | The table `paced`: 4 rows, and each row answers after 0.7 seconds. |
| `table_state.toml` | A table of 2 rows. Its command writes the number of each line before the name. |
| `table_exit.toml` | The same table as `table.toml`. Its command ends with the status 1. |
| `table_none.toml` | A table with `rows = []`. |
| `table_false.toml` | A table that also states `false`. |
| `table_short.toml` | A table whose first row has no `false`. |
| `table_status.toml` | A table whose first row claims `status`. |
| `table_whole.toml` | The table `words` with 2 rows. Its command answers a line with each of its words on a line. Each row claims `output`, with a file of `said`. |
| `table_whole_differs.toml` | The same table with 3 rows whose claim `output` is false: a file with 1 line less than the answer, a file that is not there, and an empty file. |
| `table_mute.toml` | A table whose first row has `claims = {}`. |
| `table_silent.toml` | The table of `table.toml` with no `claims` for its run. |
| `tabled/project.toml` | The project of `project.toml`, with `tables = true` in `[test]`. |
| `own_stated.toml` | The case `stated`, which passes and states `process = "status"`. The case `fed`, which passes with a `stdin` and states `process = "script"`. |
| `own_word.toml` | The case `worded`, which states `process = "speed"`. |
| `systems.toml` | The case `on windows`, with `systems = ["windows"]`, and the case `on posix`, with `systems = ["posix"]`. Each passes. |
| `false/systems.toml` | The same 2 cases, with no `systems`. |
| `systems_wrong.toml` | The case `on linux`, with `systems = ["linux"]`. |
| `own_script.toml` | The case `silent`, which states `process = "script"` with no `script` and no `stdin`. |
| `table_own.toml` | The table of `table.toml`, which also states `process`. |
| `swept_by_hand.toml` | 3 cases with one command. Each one states `process`, and makes one call of `malloc` fail: the first, the second, the third. |
| `alone.toml` | The case `alone`, which has no false variant. |
| `removes.toml` | The case `removes`, whose script removes `gone.txt` of its folder. No case writes that file. |
| `false/removes.toml` | The case `removes` of `removes.toml`, with `files` that writes `gone.txt` first. |
| `puts.toml` | The case `puts`, whose script puts `here.txt` onto `a.txt` and `gone.txt` onto `b.txt`. Its `files` write `here.txt`, and no case writes `gone.txt`. |
| `false/puts.toml` | The case `puts` of `puts.toml`, with `files` that writes `gone.txt` too. |
| `puts_folder.toml` and `false/puts_folder.toml` | The case `puts`, whose script puts the folder `gone` onto `b.txt`. Its `files` write `here.txt` and `gone/x.txt`. In `false/puts_folder.toml`, the script puts `gone/x.txt`. |
| `silent.toml` | The case `silent`, which claims nothing. |
| `apart_value.toml` | The case `apart`, with `apart = "yes"`. |
| `crash_value.toml` | The case `crash`, whose false variant has `crash = "yes"`. |
| `apart_rows.toml` | The case `apart`, with `apart = true` and no `rows`. |
| `colour.toml` | The case `colour`, which has the key `colour`. |
| `signals.py` | A program that writes `ready`, reads a line, and writes `done`. It writes `paused` before `done` if 1 second went by after `ready`. It writes each line with no buffer, so a signal that comes during a write cannot make a write inside a write. |
| `signals.py`, the signals | For each signal, `signals.py` writes `got <signal>`. After a hang-up it ends with 0. If it cannot write `done`, it ends with 3. |
| `signals.py`, the wait for the line | On a system other than Windows, `signals.py` waits with `select` on the input and on the wakeup fd of `signal.set_wakeup_fd`, before it reads the line. A signal can come after the last check of the flags of Python and before `read` starts. Then `read` blocks, and the handler does not run until the line comes. The cause is in Python: "the low-level signal handler sets a flag which tells the virtual machine to execute the corresponding Python signal handler at a later point (for example, at the next bytecode instruction)", https://github.com/python/cpython/blob/3.13/Doc/library/signal.rst. A call checks the flags only after it returns: "macro(CALL) = _SPECIALIZE_CALL + unused/2 + _CALL + _CHECK_PERIODIC;", https://github.com/python/cpython/blob/3.13/Python/bytecodes.c. The low-level handler writes the wakeup fd, so `select` returns, and the check after it runs the handler: "This can be used by a library to wakeup a poll or select call, allowing the signal to be fully processed", https://github.com/python/cpython/blob/3.13/Doc/library/signal.rst. On Windows, the handler of the console runs on its own thread, so it has no such wait. |
| `unknown_signal.toml`, `closed_input.toml`, `zero_pause.toml` and `ignored_termination.toml` | Each has one case with a value that a script or `ignore` does not allow. |
| `interrupt_termination.toml`, `after_hang_up.toml` and `wait_after_close.toml` | Each has one case with a script that cannot run the same way on each system. |
| `deaf.toml` and `late/project.toml` | The case `deaf`, which ignores its interrupt and waits 9 seconds, the case `deaf ends`, which ignores it and ends by itself, and a timeout of 2 seconds. |
| `said.toml` and `ruled/project.toml` | The case `said`, which writes `ended after`, and a rule that refuses this text, but not in the group `free/said`. |
| `still.toml` | The case `still`, whose false variant also passes. |
| `later/project.toml` | An artifact that links `linked.txt`, which is not there. Its kind has `unlinked` steps. |
| `nowhere/project.toml` | The project of `.toolchain/project.toml`, and the target `nowhere`, whose `runs_on` is empty. |
| `port/project.toml` and `unported.toml` | A project whose variable `address` holds `{port}`. The case `unported` names `{address}` only. |
| `patterned.toml` | The case `patterned`, whose `folders` copy each file of the pattern `data/*.txt` into `{case}/got`. |
| `met.py` | A program that writes its mark into a folder, and looks for the mark of another case for some seconds. With `meet`, it ends with 0 if it sees the mark. With `apart`, it ends with 0 if it does not see the mark, and then removes its own mark. |
| `met.toml` | The cases `a meets b` and `b meets a`, which wait 5 seconds for each other with `met.py`. |
| `order_1.toml` and `order_2.toml` | The case `slow`, which waits 2 seconds, and the case `quick`. |
| `table_ran.toml` and `table_lone.toml` | The table `greet`, whose command writes `ran.txt` in its folder and answers each row. In `table_lone.toml`, the table states `alone = true`. |
| `table_differs.toml` | The table `greet`, whose first row claims `hello, Eve` for the input `Ada`. |
| `eleven.toml` | 11 cases, `quick 1` to `quick 11`, which pass. |
| `slowed/project.toml` and `badslow/project.toml` | The project of `.toolchain/project.toml`, with `[test] slow` of 0, or of -1 in `badslow`. |
| `envied/project.toml` and `badenv/project.toml` | The project of `.toolchain/project.toml`, with `[test] env` of `MARK = "on"`, or of `MARK = 1` in `badenv`. |
| `env_show.toml` and `env_case.toml` | The case `mark`, which writes the variable `MARK`. `env_show.toml` claims `on`. `env_case.toml` states `env` of `MARK = "case"`, and claims `case`. |
| `floored/project.toml`, `unfloored/project.toml` and `badfloor/project.toml` | The project of `.toolchain/project.toml` with `memory_floor` 2 to the power 62, 0, and -1. |
| `linked.toml` | The case `linked`, which places `{build}/prog.txt` into `{case}/got` and writes if the placed file is the same file as its source. |
| `writer.toml` and `false/writer.toml` | The case `writer`, which places `{build}/prog.txt` into `{case}/got`. In `writer.toml` its command opens the placed file and writes `changed`; in `false/writer.toml` it writes a new file and renames it over the placed one. |
| `overwritten.toml` | The case `overwritten`, which places `{build}/prog.txt` into `{case}/got`, and whose `files` write `changed` into the placed file. |
| `uses/project.toml` | The project of `.toolchain/project.toml`, with the use `gpu` for `src/gpu/**` and the use `display` for `src/screen/**`. `uses/one` has only `gpu`, `uses/none` gives `gpu` no pattern, `uses/nofile` gives it `src/none/**`, and `uses/nouse` has no use. |
| `uses/drawn.toml`, `uses/both.toml` and `uses/plain.toml` | The cases `drawn`, `both` and `plain`, which pass. Their groups test `src/gpu`, `src/gpu` and `src/screen`, and `src/other`. |
| `uses/probe.toml` | The case `probe`, which writes `taken` if another process holds the lock of `gpu`, and `free` if not. |
| `uses/apart_one.toml` and `uses/apart_two.toml` | The cases `one stays apart from two` and `two stays apart from one`, which look for each other for 2 seconds with `met.py apart`. Their groups test `src/gpu`, and `src/gpu` and `src/screen`. |
| `uses/crash.py` | A program that holds the lock of `gpu` in another process, kills that process or not, and then tries the lock. It writes `free` if it gets the lock, and `taken` if not. |
| `refusal/project.toml` and `badrefusal/project.toml` | The project of `.toolchain/project.toml`, with `[test] refusal` of `^tool: refused: `. In `badrefusal`, the pattern has a parenthesis that does not close. |
| `masked/project.toml` | The project of `.toolchain/project.toml`, with `[test] masks` of 2. |
| `refused.toml`, `refused_claimed.toml`, `refused_reason.toml`, `false/refused.toml`, `false/refused_claimed.toml` and `false/refused_reason.toml` | A case whose command writes `tool: refused: the size is 0`, then `done`. `refused.toml` has the case name `refused` and no `refused`. `refused_claimed.toml` is the same case with `refused = ["the size is 0"]`, which starts at the end of the match of `^tool: refused: `. `refused_reason.toml` has the case name `reason` and `refused = ["is 0"]`, which starts later. `false/refused_reason.toml` is the same case with `refused = ["the size is 0"]`. `false/refused.toml` is a copy of `refused_claimed.toml`, and `false/refused_claimed.toml` a copy of `refused.toml`. Thus each false variant changes only `refused`. |
| `refused_table.toml`, `refused_table_named.toml` and `refused_table_lined.toml` | A table of 2 rows. Its command answers `a` also with `tool: refused: the size of a`. In `refused_table_named.toml`, the row of `a` names it with `refused`. In `refused_table_lined.toml`, the row of `a` claims that line with `line`. |
| `refused_false.toml` and `refused_meant.toml` | A case whose false variant writes only `tool: refused: bad input`. In `refused_meant.toml`, the false variant names that refusal with `refused`. |
| `refused_row.toml` and `false/refused_row.toml` | A table whose first row has the false input `bad`, which gives only `tool: refused: bad input`. In `false/refused_row.toml`, that row names it with `refused`. |
| `refused_rows.toml` and `false/refused_rows.toml` | A table of 3 rows. The false input `bad` of the first row gives only `tool: refused: bad input`. The rows 0 and 2 get their false input in 1 world. In `false/refused_rows.toml`, the command also writes `tool: refused: at the start` before the first answer, outside each answer. |
| `mute.py` | A table program that answers `got <line>`. A line that starts with `mute` gets `muting`. With `all`, each later line gets `muted`. With `named`, a later line equal to the text after `mute:` gets `muted`. With `own`, no later line changes. |
| `mute_all.toml` and `false/mute_all.toml` | The table `mute` of 2 rows on `mute.py all` and `mute.py own`. The false input of the first row is `mute`. |
| `mute_named.toml` | The table `mute` of 3 rows on `mute.py named`. The false input of the first row is `mute:c`, which takes the answer of the third row. Rows 0 and 2 are both even, so 1 bit puts them in the same worlds. |
| `rule.py` | A rule program. It reads the seeds from the file that its second argument names. For each seed, a xorshift generator makes a list of 0 to 11 numbers. The rule: a list turned 2 times is the same list. The mode `broken` is the mutant: it drops an item of a list of more than 5 numbers, and writes `seed <n>: <fault>`. The mode `silent` drops the item too, and writes no seed. The program writes `<seeds> seeds, <failed> fail`. |
| `rule.toml` and `rule_broken.toml` | A rule case on `rule.py`. `rule.toml` has the seeds 1, 2 and 3, and its false variant is the mutant. `rule_broken.toml` runs the mutant. |
| `rule_silent.toml`, `rule_count.toml`, `rule_many.toml`, `rule_unused.toml` and `rule_wrong.toml` | `rule_silent.toml` runs `rule.py silent`. `rule_count.toml` has 2 seeds, and claims `5 seeds, 0 fail`. `rule_many.toml` has 2 seeds, and claims `5002 seeds, 0 fail`. `rule_unused.toml` states seeds and holds no variable seeds. `rule_wrong.toml` has the seed -1. |
| `refused_output.toml` and `false/refused_output.toml` | A case that writes `tool: refused: the size is 0` and `done`, and claims the `output` of `said.txt`. In `false/refused_output.toml`, it also names the refusal with `refused`. |
| `refused_meant_rows.toml` and `false/refused_meant_rows.toml` | A table of 3 rows. The false inputs `bad` of the first row and `worse` of the third row give `tool: refused: bad input`. Only the first row names it with `refused`. In `false/refused_meant_rows.toml`, the third row names it too. |
| `refused_poison_leak.toml` and `false/refused_poison_leak.toml` | A table of 2 rows. The false input `poison` of the first row makes the command write `tool: refused: poisoned` in the answer to the next row, with `leak`. With `own`, it writes no such line. |
| `refused_helper.toml` and `false/refused_helper.toml` | A table of 2 rows with a helper. The false input `stop` of the first row ends the command before its answer. The helper writes `tool: refused: from the helper`, or `the helper is done` in `false/refused_helper.toml`. |
| `refused_expanded.toml` and `false/refused_expanded.toml` | A case that writes `tool: refused: target <word>`, and names `target {target}` with `refused`. The word is `{target}`, or `elsewhere` in `false/refused_expanded.toml`. |
| `sanitized.toml` and `false/sanitized.toml` | 5 cases that each write 1 line of a sanitizer or of `assert`, then `done`: `ERROR: AddressSanitizer`, `runtime error:`, `ERROR: LeakSanitizer`, `Assertion <text> failed.` and `Assertion failed:`. In `false/sanitized.toml`, the lines name the sanitizers, but are no errors. |
| `rule_claimed.toml` and `rule_false_only.toml` | A rule case whose claim `has` holds `{seeds}`, and a rule case whose `{seeds}` is only in the run of its false variant. |
| `seeds_kept.py` | A program that runs `test.py --seeds 2` on a project 2 times: first with the case of its argument, then with `rule.toml`. It writes `kept:` and the count of seeds in each file that a verdict names and that is still there, or `none`. |
| `crash_row.toml` and `false/crash_row.toml` | A table of 2 rows, which claims a status that is not 1, so a crash does not fail the claim of the run. The false input `crash` of the first row makes the command crash after `row 1:`, with no output. In `false/crash_row.toml`, the false input is `wrong`, which the command answers. |
| `crash_last.toml` and `false/crash_last.toml` | A table of 1 row that claims a status that is not 0. The command writes the whole answer and its end line, then crashes. In `false/crash_last.toml`, it ends with the status 1. |
| `table_unended.toml` | The table `greet` of 2 rows, whose command writes no line `row <n> done`. |
| `exit_refusal.toml`, `false/exit_refusal.toml`, `exit_refusal_named.toml`, `exit_refusal_reason.toml` and `false/exit_refusal_reason.toml` | A table of 3 rows. After the last answer, the command writes `tool: refused: leaked at the exit` if a row got `leak`. `leak` is the false input of the first row. In `false/exit_refusal.toml`, it is the false input of the third row. In `exit_refusal_named.toml`, the first row names the refusal with `refused`. In `exit_refusal_reason.toml`, it names only `at the exit`, and in `false/exit_refusal_reason.toml`, `leaked at the exit`. |
| `table_spaced.toml` and `false/table_spaced.toml` | The table `greet` of 2 rows, whose command writes spaces around `row <n>:` and `row <n> done`. In `false/table_spaced.toml`, it writes `row <n> :`, which is no mark. |
| `exit_two.toml`, `exit_two_reverse.toml`, `false/exit_two.toml` and `false/exit_two_reverse.toml` | A table of 4 rows. After the last answer, the command writes `tool: refused: leaked` if a row got `leak`, and `tool: refused: poisoned` if a row got `poison`. `leak` is the false input of row 0, which names `leaked`. `poison` is the false input of row 2. In the files `reverse`, the command writes the 2 lines in the reverse order. In the files of `false`, row 2 also names `poisoned`. |
| `refused_empty.toml` and `false/refused_empty.toml` | A case named `empty` whose claim `refused` holds a text of 1 space. In `false/refused_empty.toml`, it holds `the size is 0`. |
| `trees.py` | A program of a table that builds a project with `test.py --build`, and then runs `test.py` on it, with the words of `-k` that it gets. Between the 2 runs, it gives each program of the fail tree a time 2 s later. It writes the last line of the build, whether the fail tree has its program after the build, and the status and the last line of the run. For each row, it writes whether the run kept that program, built it, or has none. With the input `bytes`, it compares the size and the start of the SHA-256 of each program. With `times`, it also compares the time, as it is after the change. When the program changed, it writes `changed: <path>: <before>, then <after>`, then each line of the run with the prefix `the run said: `. These lines come before the line of kept or built. Thus a run that builds it again tells what changed. |
| `foreign.py` | A program of a table that runs `test.py --target <target> --build --branches --leaks` on a project, with the words of `-k` that it gets, for each target that does not run here. The build of zig and the 3 writers of the trees are stand-ins that only tell their target, so the case compiles nothing. Before a pull request, step 4 of `docs/contributing/pull_request.md` builds the real trees. For each row, it writes each different answer: `ended with <status>: <last 2 lines>`. With the input `refused` or `trees-refused`, step 1 or the step of the trees has the old refusal, `build.ready(args, True)`. With `no-trees`, `changed` builds no tree. |
| `no_result.py` | A program of a table that writes a project with a table of 3 rows, and runs `test.py` on it. The program of that table ends at the input `end`: with the status 143 for `shell`, by the signal 9 for `signal`. For `claimed`, the table claims 143. For `false`, only the false input of the row b is `end`, the false input of the row a changes nothing, and the run has `--break`. For `unclaimed`, the case claims no status, and the program ends after the row c. For the 4 inputs that start with `case`, the project has 1 case with no table, which ends by the status 143, by the signal 9 or by a crash. All of them but `case-claimed` have `--break`. The second word of the input is a cut of `test.py`, or `none`. |
| `built_trees.py` | A program that runs `test.py` with the arguments that it gets on a project, and writes its status and its last line. Then for each tree of `fail`, `branches` and `leaks`, it writes `there` if the tree holds a file, else `missing`. |
| `picked.toml` | 3 cases of the program of `fail/failed`: `plain` states `fail` nowhere, `flipped` states `fail` only in its false variant, and `failing` states `fail`. |
| `swept.py` | A program that runs `measured` and `tallied` of `test.py` with stand-ins of the build, of `test` and of the reports. With `pass`, `test` gives no failed case. It writes whether the seeds folder of the run is still there after each. |
| `templated.py` | A program that copies `.toolchain/project.toml` of the template into the case with the name `templated` and with each target of `.toolchain/toolchain.toml`, so that the case runs on each host of CI, and runs `test.py` on the case. |
| `table_numbers.toml` | The table `greet` of 2 rows, whose command numbers its answers from `row 0:`. |
| `worlds.py` | A program that runs `masked` of `test.py` on a table of 4 rows with 1 bit, with a `raced` of its own. With `all`, the false input of row 0 takes the answers of each later row. With `none`, it takes no answer. With `alone`, the row 1 fails in each world, also with no false row. It writes the count of runs and the verdict of each row. |
| `late_false.toml` | The case `slow false`, which passes. Its false variant waits 9 seconds. |
The cases of the parts run `test.py` on `.toolchain/tests/data/build/family`, as `.toolchain/tests/docs/build.toml.md` tells, or on `.toolchain/tests/data/test/parted`.
`parted` has the parts `alpha` and `beta`, each with a program and a group. The folder of `beta` is `deep/beta`.
The cases of `alpha` reach both sides of its condition. The case of `beta` reaches one side, and keeps one block of memory.
The project exempts that side and that block, so a run of `alpha` meets two exemptions of a different part.

| Case | Claim | False variant |
| --- | --- | --- |
| a script | The script waits for `? name`, puts `note.txt` and types `you`. The lines come in order, and the file is there. | The script types `nobody`, and puts no file. |
| a put replaces a file that the program holds open | `holder.py` holds `x.txt` open, and the script puts `new.txt` onto it. The handle still reads `old`, and the path reads `new`. | The script puts no file. |
| a put of 3 files makes each copy before a rename, and lands the first file last | `landed.py` writes an 8 MiB `{case}/big.bin`, writes `ready`, and reads the listings of the folders, which open no file. It reads a listing again after an error other than a missing file, for up to 10 seconds, then it stops. When the 60 seconds of its wait end first, it stops and names the end of the wait. The script puts `big.bin` onto `a.txt`, `b.txt` and `c.txt`. When a target first changes, each other target is new, or its copy `<case>.put<n>` has each byte: `yes`. When `a.txt` is new, so are `b.txt` and `c.txt`: `2 of 2`. | The put of `a.txt` alone: `b.txt` and `c.txt` stay old and have no copy, so the first claim gives `no`, and the second `0 of 2`. A put that copies and renames each file in turn fails the true case too, but not in each run: the miss grows with the load. |
| a helper | The command writes the line that the helper wrote into a file. | No helper. |
| a variable of the environment, given | `env` gives `C23_SAID` the value `port {port}`. | No `env`. |
| a variable of the environment, taken away | `env` removes `ZIG_LOCAL_CACHE_DIR`, thus the command writes `unset`. | No `env`. |
| claims on the status and on the output | `stdin` gives `two`. The command writes `one two`, and ends with 3. `status`, `status_not`, `has` and `lacks` hold. | `stdin` gives `three`. |
| a script that removes a file | The script removes `gone.txt` that `files` wrote, thus the command writes `False`. | The script removes no file. |
| a script that removes a file that does not exist | `test.py` on the case of `removes.toml`, whose script removes `gone.txt` that no case wrote, stops: `the script removes <path>/gone.txt, and it does not exist`, with no traceback. | The case of `false/removes.toml` writes `gone.txt` first. |
| a script that removes a file that does not exist waits for the killed program before it stops | `killed.py gone` calls `scripted` with stand-ins of the program and of its watch, which note each call. The script removes `gone.txt`, which is not there: `calls before the stop: cancel, kill, wait`, then the stop. An exit of Python before the wait can write an error of a closed handle, but only in a race, so a run of the program does not prove the wait. | `killed.py here`: the file is there, and the script removes it: `calls before the stop: none`, and `stop: no stop`. |
| a script that puts a file that does not exist | `test.py` on the case of `puts.toml` stops before the first copy: `the script puts <path>/gone.txt, and it does not exist`, with no traceback. | The case of `false/puts.toml`. |
| a script that puts a folder | `test.py` on the case of `puts_folder.toml` stops before the first copy: `the script puts <path>/gone, and it is not a file`, with no traceback. | The case of `false/puts_folder.toml`, which puts a file of the folder. |
| a folder of files | `folders` copies `note.txt` into `{case}/in`. | The folder is empty. |
| a script that sends an interrupt | The script waits for `ready`, sends an interrupt, and waits for `got`. The output has `got interrupt`, then `done`. | The script sends a hang-up. |
| a script that sends a termination | The output has `got termination`, then `done`. | The script sends an interrupt. |
| a script that sends a hang-up | The output has `got hang-up`, and no `done`. | The script sends an interrupt. |
| an interrupt that the command ignores | `ignore` is `["interrupt"]`, so the output has no `got interrupt`. | `ignore` is empty. |
| a script that closes the output | The script closes the output after `ready`, thus `signals.py` ends with 3. | The script closes nothing. |
| a step with no wait that pauses | The second step has no `wait`, and pauses 2 seconds. The output has `paused`. | No second step. |
| a case with no false variant | `test` stops: `the case alone has no false variant`. | `false/alone.toml`: `alone` has a false variant. |
| a case whose apart is not true or false | `test` stops: `the case apart states apart 'yes', and it must be true or false`. | `false/apart_value.toml`: `apart` has no `apart`. |
| a false variant whose crash is not true or false | `test` stops: `the false variant of the case crash states crash, and it must be true or false`. | `false/crash_value.toml`: `crash` has no `crash`. |
| a case with apart and no rows | `test` stops: `the case apart states apart, and it has no rows`. | `false/apart_rows.toml`: `apart` has no `apart`. |
| a case that claims nothing | `test` stops: `the case silent claims nothing`. | `false/silent.toml`: `silent` claims the status 0. |
| a case with a key that no case has | `test` stops: `a case has no key colour`. | `false/colour.toml`: no `colour`. |
| a signal that is not known | `test` stops: `the case unknown sends stop`. | `false/unknown_signal.toml`: `unknown` ignores the interrupt, and gets it after its line `ready`. |
| a close of the input | `test` stops: `the case input closes input`. | `false/closed_input.toml`: the script closes the output. |
| a pause of no time | `test` stops: `the case zero pauses 0`. | `false/zero_pause.toml`: a pause of 0.1 seconds. |
| an ignored termination | `test` stops: `the case deaf ignores ['termination']`. | `false/ignored_termination.toml`: `deaf` ignores `interrupt`. |
| an interrupt and a termination in one script | `test` stops: `the case both sends an interrupt and a termination`. | `false/interrupt_termination.toml`: only the interrupt, after the line `ready` of a command that ignores it. |
| a signal after a hang-up | `test` stops: `the case after sends a signal after a hang-up`. | `false/after_hang_up.toml`: only the hang-up. |
| a wait after a close of the output | `test` stops: `the case blind waits for a line after it closes the output`. | `false/wait_after_close.toml`: no wait. |
| a case that differs | `test` writes `fails: differs`, the status and the output. Then it stops: `not as written: fails`. | `false/fails.toml`: `fails` ends with 0. |
| a case that differs, with a byte in its output that is not text | `test` writes `bytes: differs` and the output, with the character U+FFFD in place of the byte. Then it stops: `not as written: bytes`. | `false/not_text.toml`: `bytes` ends with 0. |
| a program that ignores the interrupt of its script fails, at its limit or by its claim | `deaf.toml`: `deaf` runs past its limit, and `deaf ends` ends with the status 1. Neither one is as written. | `false/deaf.toml`: each one hears the interrupt. |
| a rule of the tests | The group `held/said` fails, and the group `free/said` passes. | `false/said.toml` in `held`: the case writes `ended`. |
| no case | `test` writes `no case: tests/cases holds no case`, and ends with 0. | `passes.toml`. |
| a false variant that still holds | `test --break` stops: `still as written with their claims made false: still`. | `false/still.toml`: the false variant ends with 1. |
| a target that does not run here | `nowhere/project.toml` is the project. `test --target nowhere` stops: `nowhere does not run here`. | No `--target`. |
| --build takes each target that does not run here, and asks for the build of its artifacts and its trees | `foreign.py` on `fail/failed` with `-k second`. Each target gives 1 same answer: the command ends with 0, and asks for the build of the artifacts of that target and of its trees fail, branches and leaks. | `refused`: step 1 refuses the target. `trees-refused`: the trees of `--branches` and `--leaks` refuse it. `no-trees`: no tree is built. |
| --build builds each artifact and runs no case | With `fails.toml`, `--build` writes `built 0 artifacts`, and the case `fails` does not run. | With no `--build`, `fails` runs and fails. |
| --build stops when an artifact is not linked | In `later`, `--build` stops: `the cases need what is linked: later`. | `linked.txt` is there. |
| --build with --break stops | `--build builds each artifact and runs no case: it takes no --toolchain or --break`. | `--build` alone. |
| a case that needs what is not linked | `test` writes `compiled, not linked: later:`. Then it stops: `the cases need what is linked: later`. | `linked.txt` is there. |
| the output of the cases | `test` runs the case `said`, and `{case}/out/{target}/said.txt` holds its output `ended after`. | `test --break`, which writes no `said.txt`. |
| a claim of a pattern | The output matches `first.*second: \d+` over two lines. | The two lines in the other order. |
| a claim of a pattern that is not found | The output has `hop A` one time, and the claim refuses `hop A.*hop A`. | The output has `hop A` two times. |
| a claim of the whole output | The output is the same as `.toolchain/tests/data/test/output.txt`. | The output lacks its second line. |
| copies of a case | `test --copies 3` runs 3 copies of `ran.toml`; the third copy writes `cases/ran/0/2/ran.txt`. | No `--copies`, thus one copy and no folder `2`. |
| a case that runs alone | With `--copies 3`, the case `lone` (`alone = true`) runs one time, in `cases/lone/0`. | `false/lone.toml`: `lone` with no `alone`. |
| copies that differ | `test --copies 2` on `fails.toml` writes `fails: differs in 2 of 2 copies`. | No `--copies`. |
| rounds of the cases | `test --rounds 2` writes `round 2 of 2`. | No `--rounds`. |
| the cases whose name holds a text | `test -k second` runs `second case` of `two.toml`, and not `first case`. | `-k first`. |
| a text that no name holds | `test -k nothing` stops: `no case has nothing in its name`. | `-k second`. |
| a project with no copies | The `.toolchain/project.toml` of the project has no `[test] copies`: `test` stops. | The project gives `copies = 1`. |
| a case that holds no port gets no port | The case `unported` holds no `{port}`, so `{address}` has no value: `test` stops with `no variable {port} for 127.0.0.1:{port}`. | `false/unported.toml`: `unported` names `{port}` too. |
| the groups of a part | `test --part alpha` on `family` runs the group `alpha/alpha`, and not `beta/beta`. | `--part beta`. |
| the groups of a part in a deep folder | `test --part beta` on `parted` runs the group `deep/beta/beta`, and not `alpha/alpha`. | `--part alpha`. |
| a part with no group | `test --part gamma` on `family` stops: `no case group is in the parts gamma`. | `--part alpha`. |
| the branches of a part | `test --branches --part alpha` on `parted` probes only `alpha`, and does not read the exemption of `beta`: `branches: 3 branches, 3 reached`. | No `--part`: 6 branches. |
| the leaks of a part | `test --leaks --part alpha` on `parted` runs the 2 cases of `alpha`, and does not read the exemption of `beta`: `leaks: 2 cases, 2 give back what they take`. | No `--part`: 3 cases. |
| a changed run makes each part after the parts that it uses | `test --branches` on `.toolchain/tests/data/build/ordered` builds `zeta.txt` before `alpha.txt`, and writes `branches: 0 branches, 0 reached`. | `unordered`: the link of `alpha.txt` is not there. |
| a named group runs alone | `test --group deep/beta/beta` on `parted` runs that group, and not `alpha/alpha`. | `--group alpha/alpha`. |
| a named group that is not there | `test --group nowhere` on `parted` stops: `no case group nowhere`. | `--group alpha/alpha`. |
| a table gives a verdict for each row | It writes `<row>: as written` for each of the 3 rows, and then `table: 3 cases: 3 as written`. | `false/table.toml`: the command ends at the input `Bob`. |
| the break run gives each row its false input | `test --break` writes `<row>, made false: fails, as it must` for each of the 3 rows. | `false/still/table.toml`. |
| a row whose false input still holds | `test --break` stops, and names the row. | `false/table_still.toml`. |
| a row that claims its whole answer | The 2 rows of `table_whole.toml` pass. The case writes the files `said/two.txt` and `said/one.txt`. | `said/two.txt` holds 1 line. |
| the break run of a row that claims its whole answer | `test --break` writes `table_whole: 2 claims made false: 2 cases failed`. | `said/two.txt` holds 1 line, which is the answer to the false input. |
| a whole answer that is not the text of the file | Each of the 3 rows of `table_whole_differs.toml` gets `differs`. | `false/table_whole_differs.toml`: the first row gets `one`, so its answer is the text of the file. |
| a table whose command ends before its last row | The row at which the command ended, and the row after it, fail. `test` names the first one. | `false/table_ends.toml`: the command does not end at `Bob`. |
| a table whose command gives more answers than rows | Each row fails: `is one of 3 rows, and the command gave 6 answers`. | `false/table_many.toml`. |
| a table whose inputs and answers are longer than a pipe holds | `long_table.py` gets `aaaa`, the text of each answer. `test` reads the answers while it writes the inputs, thus each row passes: `long: 60 cases: 60 as written`. | `long_table.py` gets `bbbb`, which no answer has. |
| a table that is longer than the timeout, with each row in time | The timeout is 2 seconds, and the 4 rows of `table_paced.toml` take 2.8 seconds. The time starts again at each answer, thus each row passes: `table_paced: 4 cases: 4 as written`. | `false/table_paced.toml`: the third row answers after 3 seconds. |
| a table whose rows need their order | The table passes in its order, and fails in the reverse order: `differs in the reverse order`. | `false/table_state.toml`: the number comes from the name, not from the count of rows. |
| a table whose command ends with another status | Each row fails: `is in a run that differs`. | `false/table_exit.toml`. |
| a table with no row | `test` stops: `the table greet has no row`. | `false/table_none.toml`: 1 row. |
| a table with a false variant | `test` stops: `the table greet has rows, and a table has no key false`. | `false/table_false.toml`: no `false`. |
| a row with no false input | `test` stops: `a row of the table greet has no key false`. | `false/table_short.toml`: the first row has the false input `Bob`. |
| a row that claims a status | `test` stops: `a claim of a row has no key status`. | `false/table_status.toml`: the first row claims a line. |
| a row that claims nothing | `test` stops: `the row greet writes the name that it gets claims nothing`. | `false/table_mute.toml`: the first row claims a line. |
| a table that claims nothing for its run | `test` stops: `the case greet claims nothing`. | `false/table_silent.toml`: the run claims the status 0. |
| -k chooses the rows of a table | `test -k second` runs 1 row of `table.toml`: `table: 1 cases: 1 as written`. | `-k greet`, which runs the 3 rows. |
| a case with no reason for its own process, in a project with tables | `test` stops: `the case passes has its own process and states no reason`. | The project with no `tables`. |
| a case that states the reason of its own process | With `tables`, `stated: as written` and `fed: as written`. | `false/own_stated.toml`: `stated` states no `process`. |
| a process that is no reason | `test` stops, also with no `tables`: `the case worded states the process speed`. | `false/own_word.toml`: `worded` states the process `status`. |
| a case runs only on the systems that it states | `test` on `systems.toml` writes `on {system}: as written`, `systems: 1 cases for another system: ` and `systems: 1 cases: 1 as written`. | `false/systems.toml`: both cases run, and none is left out. |
| a system that no target has is refused | `test` stops: `the case on linux states systems ['linux'], and each must be the system of a target: posix windows`. | `false/systems_wrong.toml`: `on linux` states `posix`. |
| a case that states the process script, with no script and no standard input | `test` stops, also with no `tables`: `the case silent states the process script, and it has no script and no stdin`. | `false/own_script.toml`: `silent` has a `stdin`. |
| a table that states a process, in a project with tables | `test` stops: `the table greet states process`. | The project with no `tables`. |
| 3 cases that refuse the calls of one function by hand, in a project with tables | `test` stops: `3 cases refuse the calls of malloc one after the other, from the case refused 1: write a sweep`. | `false/swept_by_hand.toml`: the third case has another run. |
| copies of a table | `test --copies 3` on `table_ran.toml`: the third copy writes `cases/table_ran/0/2/ran.txt`. | No `--copies`, thus one copy and no folder `2`. |
| a table that runs alone | With `--copies 3`, the table `greet` of `table_lone.toml` (`alone = true`) runs one time, in `cases/table_lone/0`. | `false/table_lone.toml`: no `alone`. |
| copies of a table that differ | `test --copies 2` on `table_differs.toml` writes `greet writes the name that it gets: differs in 2 of 2 copies`. | No `--copies`. |
| a pattern of folders that matches no file stops the run | In the project of `uses/one/project.toml` with the group `patterned.toml`, `test` stops: `data/*.txt: no file matches the pattern`. | The file `{case}/data/a.txt` is there. |
| a group waits for the lock of its use | `locks.py` holds `gpu` in a helper, and `test` writes `drawn: waits for the use gpu, which another run holds`, then `drawn: 1 cases: 1 as written`. | The helper holds `display`. |
| a group with no use runs while a use is held | The helper holds `gpu`, and `plain` passes with no line of a wait. | `uses/false/plain.toml`: `plain` tests `src/gpu`. |
| a group takes its uses in the order of their names | The helper holds `display` and `gpu`. `both` waits for `display`, and not for `gpu`. | The helper holds only `gpu`. |
| a group holds the lock of its use while its cases run | `probe` writes `taken`. | `uses/nouse`: no lock is taken. |
| a group gives the lock of its use back after its cases | `drawn` and `both` pass in 1 run. | Only `drawn`. |
| a use with no pattern stops the run | `[test] uses: gpu has no pattern`. | `uses/one`. |
| a pattern of a use that matches no file stops the run | `[test] uses: src/none/** matches no file`. | `uses/one`. |
| the cases of a group run at the same time | With `--workers 2`, the 2 cases of `met.toml` see each other: `met: 2 cases: 2 as written`. | `--workers 1`: `a meets b` waits 5 seconds alone, and fails. |
| 2 groups that share a use take turns in 1 run | With `--workers 2`, `apart_one` and `apart_two` share `gpu`, so their cases do not see each other. No line of a wait comes, since only 1 run holds the locks. | `uses/nouse`: the 2 cases run at the same time, and see each other. |
| the groups write their verdicts in their order | With `--workers 2`, `quick` ends first, and the output still holds `slow`, `order_1`, `quick` and `order_2` in this order. | Only `order_2.toml`. |
| a file of the build folder is placed by a link | The folder of the build holds `prog.txt`, and `linked` writes `True`: `linked: as written`. | `false/linked.toml`: the source is `prog.txt` of the project, and a copy is not the same file. |
| a file of a case does not write into a linked file | After `overwritten`, `{case}/out/prog.txt` still holds `p`. | `false/overwritten.toml`: the `files` write into `{build}/prog.txt`. |
| a case that writes into a linked build output fails | `writer` writes into the linked `prog.txt`: `writer: wrote into the build output <path>`, and `test` fails. | `false/writer.toml`: a rename leaves the build output as it was. |
| a case waits while the free memory is below the floor | With `floored`, no memory is ever enough, so `apart_one` and `apart_two` run one after the other with 2 workers, and pass. | `unfloored`: the 2 cases run at the same time, see each other, and fail. |
| a floor of memory that is no count of bytes stops the run | `badfloor`: `[test] memory_floor is a count of bytes, 0 or more`. | `unfloored`. |
| a count of 0 workers stops the run | `--workers 0`: `[test] workers and --workers are a count of 1 or more`. | `--workers 1`. |
| a run that is killed gives its lock back | `crash.py` kills the process that holds `gpu`, and writes `free`. | The process is not killed: `taken`. |
| a run writes the time of the build, of the cases of each group, and of the run | `test` on `order_2.toml` writes `the build took <n> s`, `order_2: its cases took <n> s` and `the run of the cases took <n> s`. | `--build`: the run stops after the build, so it writes no time of `order_2` and no time of the run. |
| a run lists its slowest cases, the slowest first | `order_1.toml` and `order_2.toml`: `the 2 slowest cases:`, then `order_1: slow` before `order_2: quick`, each with its time. | Only `order_2.toml`: `the 1 slowest cases:`. |
| a run of 11 cases lists only the 10 slowest | `eleven.toml`: `the 10 slowest cases:`. | `order_2.toml`, with 1 case: `the 1 slowest cases:`. |
| a case above [test] slow writes the line of a slow case | With `slowed/project.toml`, whose `[test] slow` is 0, `test` writes `a slow case: order_2: quick took <n> s`. | `.toolchain/project.toml`, with no `slow`. |
| a [test] slow below 0 stops the run | `badslow`: `[test] slow is a count of seconds, 0 or more`. | `slowed/project.toml`. |
| [test] env gives its variables to each case | With `envied/project.toml`, `env_show.toml` writes `on`: `env_show: 1 cases: 1 as written`. | `.toolchain/project.toml`, with no `env`. |
| the env of a case replaces a variable of [test] env | With `envied/project.toml`, `env_case.toml` writes `case`: `env_case: 1 cases: 1 as written`. | `false/env_case.toml`: the case has no `env`, so it writes `on`. |
| a [test] env with a value that is no text and no false stops the run | `badenv`: `[test] env: write a table of names, each with a text or false`. | `envied/project.toml`. |
| a refusal that no claim names fails the case | With `refusal`, `test` writes `refused: refused, and no claim names it: tool: refused: the size is 0`, and stops. | `false/refused.toml`: the same case name, and `refused` names the line. |
| a claim refused with only the reason of a refusal does not name it | `refused_reason.toml`: `reason: refused, and no claim names it: tool: refused: the size is 0`. A test of a substring would name it. | `false/refused_reason.toml`: the same case name, and `refused = ["the size is 0"]` names the line. |
| a claim refused names a refusal | `refused_claimed.toml`, with `refusal`: `refused: as written`. | `false/refused_claimed.toml`: the same case with no `refused`. |
| a project with no refusal pattern does not judge the refusals | With `.toolchain/project.toml`, `refused: as written`. | The project of `refusal`. |
| a refusal that no claim names fails each row of its table | The row of `c` fails too: `is in a run that refused, and no claim names it`. | `false/refused_table.toml`. |
| a claim refused of a row names a refusal of its answer | `refused_table_named: 2 cases: 2 as written`. | `false/refused_table_named.toml`. |
| a false variant that fails only by a refusal fails the break run | `test --break` writes `bad, made false: fails only by a refusal, not by its claim: tool: refused: bad input`. | `false/refused_false.toml`: the false variant names the refusal with `refused`. |
| a false variant that names its refusal fails, as it must | `test --break` writes `meant, made false: fails, as it must`. | `false/refused_meant.toml`: the false variant has no `refused`. |
| a false row that fails only by a refusal fails the break run | `test --break` writes `the row a, made false: fails only by a refusal, not by its claim`. | `false/refused_row.toml`. |
| a refusal goes only to the false row whose answer holds it | `test --break`: the row a fails only by a refusal, and the row e, in the same world, fails by its claim. | `false/refused_rows.toml`: a refusal before the first answer goes to each false row that failed by its claim, so the row e fails only by a refusal too. |
| a [test] refusal that is no regular expression stops the run | `badrefusal`: `[test] refusal is a regular expression that matches a line of output that names a refusal`. | The project of `refusal`. |
| a false row that takes the true lines of another row fails the break run | `mute_all.toml`: `second, made false: loses its true lines in the world where the row "first" runs its false input`. | `false/mute_all.toml`. |
| --masks all runs each 2 rows of a table apart | `test --break --masks all` on `mute_named.toml` names the row `first` for the row `third`. | `test --break` with 1 bit: rows 0 and 2 never run apart, and the table passes. |
| [test] masks gives the count of bits of the worlds | `masked/project.toml` with `mute_named.toml` names the row `first` for the row `third`. | `.toolchain/project.toml`, with 1 bit. |
| --masks with no --break stops the run | `--masks sets the worlds of the tables of --break: give --break too`. | `--break --masks all`. |
| a count of masks above 16 stops the run | `--masks 17`: `[test] masks and --masks are a count from 1 to 16, or all`. | `--masks 16`. |
| a rule case gives its seeds to its command | `rule.toml`: `rule: as written`. | `false/rule.toml`: the run is the mutant. |
| a rule case that breaks its rule names the seeds that fail | `broken: differs: the seeds that fail are 1, 2: write them in the seeds of the case`. | `false/rule_broken.toml`: the run keeps the rule. |
| a rule case whose fault names no seed | `silent: differs, and no line seed <n>: names the seed of the fault`. | `false/rule_silent.toml`: the run keeps the rule. |
| the false variant of a rule case fails on its fixed seeds | `test --break` on `rule.toml`: the mutant fails on the seeds 1 and 2. | `false/seeded/rule.toml`: the seeds 3 and 4, and no fixed seed reaches the mutant. |
| --seeds adds random seeds to each rule case | `--seeds 3` gives `counted` 5 seeds: `counted: as written`. | No `--seeds`: 2 seeds. |
| --seeds with --break stops the run | `--seeds adds seeds to a run of the cases: it takes no --break, --branches, --leaks or --build`. | No `--break`. |
| a count of 0 seeds stops the run | `--seeds 0`: `--seeds is a count of seeds from 1 to 100000`. | `--seeds 3`. |
| a case that states seeds and holds no variable seeds stops the run | `the case unused states seeds, and its run does not hold {seeds}`. | `false/rule_unused.toml`: the run holds `{seeds}`. |
| a seed below 0 stops the run | `the case wrong states seeds, and seeds is a list of 1 or more whole numbers from 0 to 2^63 - 1`. | `false/rule_wrong.toml`: the seed 1. |
| a false variant that does not end in time fails the break run | `late_false.toml` with a timeout of 2 seconds: `slow false, made false: did not end in 2 seconds`. | `false/late_false.toml`: the false variant fails at once. |
| a claim line that holds a refusal does not name it | `refused_table_lined.toml`: `the row a: is in a run that refused, and no claim names it`. | `false/refused_table_lined.toml`, which names it with `refused`. |
| a claim output does not turn the refusal guard off | `refused_output.toml`, whose `output` holds the refusal: `whole: refused, and no claim names it`. | `false/refused_output.toml`. |
| the refused text of 1 false row does not name the refusal of another | `test --break` on `refused_meant_rows.toml`: the third row fails only by a refusal, in the world of the first row. | `false/refused_meant_rows.toml`. |
| a refusal in the answer of a true row goes to the false row that causes it | `test --break` on `refused_poison_leak.toml`: `the row c, made false: refuses in the world where the row "the row a" runs its false input`. | `false/refused_poison_leak.toml`. |
| a refusal outside each answer in the world with no false row fails the rows | `test --break` on `refused_helper.toml`: the helper writes its refusal in each world, so the row c fails: `is in a run that refused, and no claim names it`. | `false/refused_helper.toml`: the row c only loses its answer in the world of the row a. |
| a refused text names the refusal after test replaces its variables | `refused_expanded.toml`: `expanded: as written`. | `false/refused_expanded.toml`, whose refusal holds no target. |
| the refusal pattern of the template matches the lines of the sanitizers and of assert | `templated.py`: with the pattern of `.toolchain/project.toml`, each case of `sanitized.toml` fails: `refused, and no claim names it`. | `false/sanitized.toml`. |
| answers whose numbers are not in order fail each row | `table_numbers.toml`: `is in a run whose answers are not row 1: to row 2: in order`. | `false/table_numbers.toml`: the numbers start at 1. |
| --seeds with no rule case in the run stops the run | `--seeds 2` on `passes.toml`: `--seeds adds seeds to the rule cases, and no case of the run states seeds`. | `rule_count.toml`. |
| a failed rule case keeps the file of its seeds | `--seeds 2` on `rule_silent.toml`: the verdict names `out/tmp/seeds/<run>/rule_silent/0.txt`. | `false/rule_silent.toml`, which passes. |
| a rule case takes more seeds than a command line holds | `--seeds 5000` on `rule_many.toml`: `many: as written`. | `--seeds 4999`: `5001 seeds`. |
| each command gets PYTHONUNBUFFERED with the value 1 | The command writes `1`. | `env` removes the variable. |
| the search for the row that takes the true lines runs each world once | `worlds.py all`: `runs: 4`, with the world with no false row, and the rows 1 and 3 name the row 0. | `worlds.py none`: 2 runs, and no row loses its answer. |
| a false row that crashes with no answer fails, and does not pass | `test --break` on `crash_row.toml`: `the row a, made false: has no answer: crashed: the program python`. | `false/crash_row.toml`. |
| a row has no answer when the command crashes after it | `crash_last.toml`: `the row a: has no answer: crashed: the program python`. | `false/crash_last.toml`, which ends with a normal status: `as written`. |
| for each way that a kill ends the command of a table, test tells 1 run with no result, its status and its last row | `no_result.py`: `the table: has no result: the command ended with 143 (0x0000008F) at row 2 of 3, the row b`, and the group has 1 case, which fails. | `no-shell`, `no-signal`: 1 of the 2 kinds of status is a normal end. `rows-told`: each row gets a line. `no-claim`: the claim of the status does not count. `no-asked`: a case with no claim of the status claims each status. `no-other`: the row a has no line. `no-world`: the worlds of `--break` do not count. `case-kill`, `case-shell`, `case-minus`: a kill, 1 status of a shell or 1 signal is a result of a false variant. On Windows, `case-minus` reads the status -9 as a signal. `no-crash`: a crash of a false variant is a failure of its claim, and a crash with no claim of the status passes. `no-stated`, `each-stated`: `crash = true` counts for no program, or also for the helper. `no-calm`: a false variant with `crash = true` passes with no crash. `not-stated`: `status_not` states a crash. `no-shells`, `no-panic`: 1 kind of crash is a normal end. `each-three`: each status 3 is a panic. `main-only`, `no-table`: a crash of the helper does not count. `case-claim`: the claim of a case does not count. `no-result`: the old behavior, `is in a run that differs` for each row. |
| an answer with no end line is no answer | `table_unended.toml`: the first row has no answer. | `false/table_unended.toml`: each answer has its end line. |
| a refusal after the last answer goes to the false row that causes it | `test --break --masks all` on `exit_refusal.toml`: the row a fails only by the refusal, and the row e fails, as it must. | `false/exit_refusal.toml`, where the row e causes it. |
| test finds the marks of an answer with spaces around them | `table_spaced.toml`: each row as written. | `false/table_spaced.toml`. |
| a case with seeds and the text {seeds} in a claim stops the run | `rule_claimed.toml`: `the case claimed holds {seeds} outside its run and the run of its false variant`. | `false/rule_claimed.toml`: no claim holds `{seeds}`. |
| a case with seeds only in the run of its false variant stops the run | `rule_false_only.toml`: `the case false only states seeds, and its run does not hold {seeds}`. | `false/rule_false_only.toml`: the run holds `{seeds}`. |
| a run that passes keeps the file of seeds of an earlier run that failed | `seeds_kept.py` with `rule_silent.toml`: `kept: 5`. | `seeds_kept.py` with `rule.toml`: no run fails, so `kept: none`. |
| a true row that fails with no false row is blamed on itself | `worlds.py alone`: `runs: 3`, and `row 1: differs`. | `worlds.py all`. |
| a false row names a refusal after the last answer that its false input causes | `test --break --masks all` on `exit_refusal_named.toml`: `the row a, made false: fails, as it must`. | `false/exit_refusal_named.toml`, whose row a does not name it. |
| a false row that names only the reason of a refusal after the last answer does not name it | `test --break --masks all` on `exit_refusal_reason.toml`: `the row a, made false: fails only by a refusal, not by its claim: tool: refused: leaked at the exit`. | `false/exit_refusal_reason.toml`, whose text `leaked at the exit` starts at the end of the match: `fails, as it must`. |
| a run of --branches or --leaks that passes removes the seeds of the run | `swept.py pass`: `measured` and `tallied` remove the folder. | `swept.py fail`: the folder is still there. |
| each refusal after the last answer goes to the false row that causes it | `test --break --masks 1` on `exit_two.toml`: row 0 names `leaked` and fails, as it must. Row 2 fails only by `tool: refused: poisoned`. A judge of the first line only finds row 0 for each line. | `false/exit_two.toml`. |
| each refusal after the last answer goes to the false row that causes it, in the reverse order | The same with `exit_two_reverse.toml`, which writes `poisoned` first. | `false/exit_two_reverse.toml`. |
| an empty refused text stops the run | `refused_empty.toml`: `the case empty has a refused text that is empty, and an empty text names each line`. | `false/refused_empty.toml`: the same case, with a text that is not empty. |
| a [test] refusal that is no text stops the run | `refusal = 1`: `[test] refusal is a regular expression that matches a line of output that names a refusal`. | `refusal = "1"`. |
| a [test] with no copies stops the run | `write [test] copies`. | `--copies 1`. |
| --branches stops when an artifact is not linked | A stand-in gives a counted tree whose artifact `later` is not linked: `the cases need what is linked: later`. | The stand-in gives a linked file. |
| --build builds the fail tree of the cases of the run, so their run changes no byte of it | `trees.py` on `fail/failed` with `-k second`: `and the trees fail`, the fail tree is there after `--build`, and the run ends with 0. Its 1 row: the run keeps each program, also when its time changes after `--build`. A rebuild that writes the same bytes again is no change. | `times`: the row also compares the time of each program. The run writes each program again with the same bytes and its first time, so the row finds it built. |
| --build with --branches and --leaks builds their trees too | `built_trees.py` on `fail/rowed`: the trees `branches, leaks`, no case runs, and the trees of `branches` and `leaks` hold files. | `--build` alone. |
| --build with -k builds no fail tree for a case that states fail nowhere | `built_trees.py` on a copy of `fail/failed` with `picked.toml`, and `-k plain`: no tree, and the fail tree is missing. | No `-k`, as if `--build` took no notice of it: the case `failing` gets the fail tree. |
| --build with -k builds the fail tree for a case that states fail only in its false variant | The same with `-k flipped`: `and the trees fail`, and the fail tree is there. | `-k plain`. |

The table `the picks of a run` runs `picks.py`, a rule case with the seeds 1 to 4. Each row names a mode, and each mode other than `dumped`, `built` and `picks` cuts 1 text of a tool.
A cut is a text replace in the source of `test.py` or `rewrite.py`, which the program then runs. If the text is not there, the program writes a line that says so, and the claim fails.

The dump rule: each seed draws a project of 2 parts, with programs that take their sources from 1 pool, and 1 archive.
It draws the programs that the picked cases run, and forces 2 programs that no case runs: 1 with a source of its own, and 1 of the other part with a source of a picked program.
`changed` of `test.py` gets the uses of the picked cases, and its `write` gives the jobs of `dump_jobs` of `rewrite.py`. `build.made` and `settled` are stubs, so nothing compiles.
The jobs must dump each source of the picked programs and of the archive, and no other source. Each source must have the parts of each artifact of the whole project that compiles it.
The reach is the count of the dropped sources, and of the sources that get a part from a program that no case runs.

The build rule: each seed draws the project of the dump rule. It also forces the picked program `pt` of the kind `tool`, whose file is `t_pt`, the program `pd` with `test = true`, and the file `pd` of the kind `file`, whose file is `pd`.
The case of `pt` runs it by the name of the artifact. `build.made` is a stub that keeps the names of the artifacts that it gets.
`changed` with the uses of the picked cases must build each picked program, each archive and the file, and no other artifact.
`built_of` with the cases of `-k` must also build each program with no `test = true`.
The reach is the count of the artifacts that `changed` drops, of the shipped programs that only `built_of` keeps, of the cases that name the artifact, and of the files with the name of a dropped program.

The pick rule: each seed draws groups of cases and tables, and 8 runs of options: only `-k`, only `--group`, or both.
Each `-k` is a word of a name, or the mark `c<n>` of 1 case. With `--group`, each `-k` comes from a name of a named group.
Each seed also forces 1 run with 2 named groups and a `-k` from each, and the same run with the `-k` `none`.
`options` of `test.py` reads the command line of each run, and `chosen_groups` picks the cases.
`--group` keeps only the named groups. In the kept groups, a case is picked whole if its name holds a `-k`. Else a table keeps the rows whose name holds a `-k`.
With no `-k`, each case of the kept groups stays. A `-k` that no name of the kept groups holds stops the run: `no case has <text> in its name`.
The reach is the count of the picks that only a later `-k` makes, of the names outside the named groups that a `-k` holds, and of the runs with `none`.

| Row | Claim | False variant |
| --- | --- | --- |
| a run with picked cases dumps only the sources that they need, with the parts of each artifact | The dump rule holds in each seed, and both reaches are 1 or more. | `whole`. |
| a run that dumps each artifact breaks the dump rule | `whole`: `changed` gives `write` the whole configuration, as it did. The jobs dump the sources of the programs that no case runs. | `dumped`. |
| a dump with the parts of the picked artifacts only breaks the dump rule | `parts`: `dump_jobs` takes no part from the artifacts outside `dumped`. A shared source loses a part. | `dumped`. |
| a run with picked cases builds only the artifacts that they need, and a build of -k also the shipped programs | The build rule holds in each seed, and each of its 4 reaches is 1 or more. | `made`. |
| a run that builds each artifact breaks the build rule | `made`: `changed` gives `build.made` the whole configuration, as it did. | `built`. |
| a build of -k that builds each artifact breaks the build rule | `every`: `built_of` builds the whole configuration. | `built`. |
| a build of -k with no shipped program breaks the build rule | `unshipped`: `built_of` keeps no program that no case runs. | `built`. |
| a search by the name of the file only breaks the build rule | `stem`: `needed_only` finds an artifact only by the name of its file, so the case of `pt` finds no artifact. | `built`. |
| a keep by the file name of an artifact that is not a program breaks the build rule | `twin`: `needed_only` keeps each artifact whose name is the file name of an artifact that is not a program, as it did. It keeps the dropped program `pd` with the file `pd`. | `built`. |
| a search by the last output in a text only breaks the build rule | `last-output`: `stems` gives only the last name in a text, as it did. The case of `pu` names 2 outputs in 1 text, and `pu` is the first. | `built`. |
| a true run that builds the programs of the false variants breaks the build rule | `false-named`: `run_of` also gives the false variant to a true run, as it did. Only the false variant of the first case names the program `pf`. | `built`. |
| a true run that builds the programs of the false inputs of rows breaks the build rule | `false-row`: `run_of` keeps the `false` of each row. If the first picked program is `p0`, `pf` is the false input of a row. | `built`. |
| a case of the kept groups is picked if one of the -k is in its name | The pick rule holds in each seed, and each of its 3 reaches is 1 or more. | `first`. |
| a pick by the first -k only breaks the pick rule | `first`: `chosen` reads only the first `-k`. | `picks`. |
| a -k that keeps only its last value breaks the pick rule | `stored`: `options` reads `-k` with no `append`, as it did. | `picks`. |
| a -k that picks outside the named groups breaks the pick rule | `wide`: with `-k`, `chosen_groups` keeps each group, also with `--group`. | `picks`. |
| a run that goes on past a -k that no name holds breaks the pick rule | `quiet`: `chosen` does not stop for such a `-k`. | `picks`. |

## The runs of a table

`.toolchain/tests/data/test/runs.py <root> <seeds>` checks 4 rules over generated tables, with stand-ins of the runs. It writes 1 digest of its tables for each seed.
Each row cuts the text of `test.py` in memory, as the other rule programs do, and prints a guard line if the cut text is missing.

The rule `the worlds`: `masked` gives the verdicts and the output that a model of a serial run gives.
The model judges the worlds in the order of `worlds_of`. The generator draws the cause of each lost answer and of each refusal after the last answer.
A cause is the row itself, any of some false rows, or 2 false rows together. No fault has 2 kinds of causes.
A stand-in pool runs the tasks in a drawn order, so the worlds end in an order that is not theirs.
Each world runs 1 time at most, in its own folder. The first pass makes 1 pool of the worlds, with at most the slots of the run.
A table with `alone` or with 1 world makes no pool. Each world takes a slot, and the count of free slots never goes below 0.

The rule `the reverse order`: `tabled` with a stand-in of `run_copies` starts the command 1 time in the order of the table and 1 time in the reverse order.
A row that needs the state of an earlier row fails ` in the reverse order`. The programs count rows, keep a memo, or keep no state.
Half of the tables give each row the same input, as the rule programs do with `kept`.
A third of the tables state `apart = true`. Such a table starts the command only 1 time, in its order, and gives the verdicts of that run.

The rule `the ports`: `free_port` with a stand-in of `bound` that gives a port again gives a new port for each call.

The rule `the ends`: `answered` gives each row of a table the verdict of a model, for a command that ends with 0, 1, 3, a panic of zig, a crash or a kill.
The command ends after a drawn count of answers, with or without the first line of the next one. The table claims the status, `status_not`, or nothing about the end.
A helper can crash too. A true run and a run with false inputs are both drawn.

| Row | Mode of the false input |
| --- | --- |
| the worlds of the first pass run at the same time | `serial` |
| the worlds of a table with alone run one after the other | `no-alone` |
| the worlds that run at the same time are at most the slots | `no-cap` |
| each world keeps its own result, in each order in which the worlds end | `completed` |
| each world has a folder of its own | `one-folder` |
| each world runs 1 time at most | `no-memo` |
| a table lends its own slot to its worlds while it waits for them | `no-lend` |
| each world of the first pass takes a slot | `no-slot` |
| 2 runs of the cases never get the same port | `ports` |
| a table with apart runs no reverse order | `apart` |
| a table whose rows have the same input still runs again in the reverse order | `kept-once` |
| a crash after the last answer fails each row of the table | `no-crash` |
| a crash before the last answer keeps the verdict of each row that has an answer | `crash-status` |
| the first row with no answer tells the crash | `crash-text` |
| each answer of a table that crashes after its last row fails with the crash | `crash-each` |
| a crash of the helper fails each row, also when the command gave fewer answers | `crash-of-helper` |
| a crash of the helper fails each row, also when the case claims the crash of the command | `crash-claimed` |
| a refusal after the last answer fails only the false row that causes it | `blame-all`: `owned` blames each false row of the world. |
| a false row that names a refusal after the last answer does not fail by it | `blame-none`: With a refusal that 2 rows cause together, `owned` also blames the rows that name it. |
| each refusal after the last answer gets a search of its own | `blame-one-line`: The search for a line takes each refusal of the world. |
| a refusal that comes with no false row fails each row | `self-passes`: Such a refusal fails no row. |
| a lost row names a false row that takes its own answer | `guilty-of-first`: `lost_of` takes the cause of the first lost row for each lost row. |
| a row that fails with no false row names no other row | `self-blamed`: `lost_of` does not look at the world with no false row first, as it did. |

## The verdicts of a run

`.toolchain/tests/data/test/verdicts.py <root> <seeds> <folder>` checks 4 rules over generated runs. No rule starts a program. The seeds files go into the folder.
The generator writes the output of a run, and knows which text names which refusal. The model gives the verdict from that, and reads no output.

- `the verdicts of a table`: `answered`, with `meant_of`. A table has 1 to 4 rows and 0 to 1 answers too many. Refusals come in an answer, outside each answer, in an answer with no end line, or from the helper. A text names a refusal by its whole line, by its part from the match on, or by its reason only.
- `the verdict of a case`: `judged`, for a case with no rows.
- `the refused texts`: `refusals_checked`, with a text at each place where a case can hold `refused`.
- `the seeds`: `seeds_checked`, `seeds_added`, `seeds_file` and `seeded`.

A run ends as it must, too late, with a wrong status, by a crash or by a kill, or it writes into the build output.

| Row | Mode of the false input |
| --- | --- |
| a text that starts after the match names no refusal | `near`: `named_by` takes a text at each place of the line. |
| a text that starts at the end of the match names the refusal | `early-only`: `named_by` refuses a text that starts at the end of the match. |
| a claim that is not refused names no refusal | `any-claim`: A claim `has` names a refusal too. |
| the refused text of a row with its true input names nothing by itself | `meant-of-all`: `meant_of` takes the texts of each row. |
| the refused text of a false row names no refusal in the answer of a different row | `meant-of-others`: Each answer takes the texts of each false row. |
| a claim refused of a row names a refusal in its answer | `no-row-claim`: An answer does not take the claims of its row. |
| a refusal outside each answer fails a true run | `no-tail`: `answered` reads no refusal outside the answers. |
| a refusal of the helper is outside each answer | `no-helper`: `answered` does not read the helper. |
| a refusal in the answer of a row fails that row | `refused-passes`: A refusal in an answer fails no row. |
| a false row whose claims hold is still as written, also with a refusal | `held-refused`: The refusal comes before the claims of a false row. |
| a run that did not end in time has no refusal outside the answers | `late-tail`: Such a run gives its refusals. |
| answers that are not in order fail each row | `no-order`: `answered` does not compare the numbers. |
| more answers than rows fail each row | `no-count`: `answered` does not count the answers. |
| an answer with no end line is no answer | `open-answer`: `answers_of` takes the last answer too. |
| a refusal outside each answer tells the false rows that name it | `no-namers`: No line has a false row that names it. |
| a false variant whose claims hold is still as written, also with a refusal | `case-passes`: `judged` tells the refusal first. |
| the refused text of a false variant names its refusal | `case-meant`: `judged` does not take the texts of the false variant. |
| a refusal of the helper fails a case with no rows | `case-helper`: `judged` reads only the command. |
| a refusal of a case that is not false tells that no claim names it | `case-unnamed`: `judged` tells each refusal as one of a false variant. |
| a blank refused text stops the run | `blank`: A text of spaces passes. |
| the refused text of a row is checked too | `rows-unread`: The check does not read the rows. |
| the file of the seeds has the seeds of the case in their order | `file-order`: The file has the seeds in the order of their size. |
| only a line that starts with the seed names a failed seed | `seed-anywhere`: Each `seed <n>` in the output names a seed. |
| a failed rule case names each failed seed 1 time | `first-seed`: The verdict names only the first seed. |
| true is no seed | `seed-bool`: `true` passes as a seed. |
| 2^63 is no seed | `seed-top`: 2^63 passes as a seed. |
| the seeds outside the 2 runs of a case stop the run | `seeds-claimed`: Such a case passes the check. |
| a run that does not take its seeds stops the run | `seeds-unused`: Such a case passes the check. |
| the added seeds come after the fixed seeds | `more-first`: The added seeds come first. |
| only a rule case gets added seeds | `more-all`: Each case gets seeds. |

## The old outputs

`.toolchain/tests/data/test/stale.py <root> <seeds> <folder>` checks 1 rule on generated projects, with real files and no build.
Each project has 2 to 6 artifacts of the 4 kinds, in the top folder, in 2 other folders, or outside the folder of the outputs. Some have variants, a file of `beside`, or a target of their own.
The folder holds most of their outputs, old outputs with names of these kinds, and files that are no output.

`stale_removed` runs 2 times. The second run has fewer artifacts in the project, or it needs only some of them.
The model makes the list of the old outputs from the drawn artifacts. It calls no function of the tools.

| Row | Mode of the false input |
| --- | --- |
| an old output is found by the name of its kind, with no list of the run before | `by-pattern`: `stale_removed` reads only the list. |
| an old output with no extension is found by the list of the run before | `by-list`: `stale_removed` reads no list. |
| an output of an artifact stays | `remove-made`: It removes each file that it finds. |
| a file outside the folder of the outputs stays | `remove-outside`: It takes files outside the folder too. |
| the folders of the artifacts are searched too | `top-only`: It looks only in the top folder. |
| an output of a variant stays | `no-variants`: `outputs_of` reads no variant of an artifact. |
| a file beside an output stays | `no-beside`: `outputs_of` leaves out the files of `beside`. |
| a file with no name of an output stays, also when a kind has no extension | `every-name`: A kind with no extension finds each file of the folder. |
| a run that needs some artifacts keeps only their outputs | `no-scope`: It keeps the outputs of each artifact. |
| a run that needs some artifacts finds the outputs of each kind of the project | `scope-patterns`: It takes the names only from the needed artifacts. |
| the outputs of each part stay | `one-part`: It reads only the first artifact. |
| the list holds each output that the run made | `no-list`: The list stays empty. |

## The needed artifacts

`.toolchain/tests/data/test/needed.py <root> <seeds>` checks `needed_only` on generated graphs, and builds nothing.
A graph has 4 to 11 programs, libraries and headers. Each can name others as its inputs, and some are variants of the one before.
The drawn uses name an artifact by its file, by its name, or inside a longer text.
The model walks the drawn numbers of the artifacts, not their names. It checks each graph for a run, or for a build with the shipped programs.

| Row | Mode of the false input |
| --- | --- |
| a program that only a kept artifact names is built | `alone`: Only the uses name programs. |
| a program that no use and no kept artifact names is not built | `every`: Each artifact stays. |
| with the shipped programs, each program that is no test is built | `dropped`: A shipped program is dropped like a test. |
| a program that a use names inside a text is built | `whole`: The text counts as 1 name. |
| a use names a program by its file with no folder | `path`: The name keeps its folder. |
| a use names a program by its name with no extension | `by-file`: Only the file name finds a program. |

## The refusals

`refusals.toml.md` describes the program of this table.

| Case | Claim | False variant |
| --- | --- | --- |
| uses that are no table stop the run | `uses = 5`: `[test] uses: write a table of the uses`. | `gpu = ["src/gpu/**"]`. |
| a use whose name holds a space stops the run | The name is `g u`: `[test] uses: g u is not a name of letters, digits, _ and -`. | The name is `gpu`. |
| a use that is no list of patterns stops the run | `gpu` is a text: `[test] uses: gpu is a list of patterns`. | It is a list. |
| a case with a need that no machine states | `needs = ["sound"]`: `the case passes states needs ['sound'], and each need is llvm, sanitize`. | The case states no need. |
