# tests/cases/leaks.toml

The group `leaks` checks `testing/resource_leaks.py`, through `test --leaks` of `testing/test.py`.

## The rules

The first case is a rule case and a table: `tests/data/leaks/rules.py <root> <seeds> <case>`.
Each line of its input is a rule, and at times a mode that cuts 1 part of a tool.
For each seed, it makes 8 inputs of the rule with xorshift. Then it checks the forced inputs of the rule: inputs at the edges, which the seeds can miss.
It runs the code of the tool on each input in the process of `rules.py`. Thus it builds nothing, and it runs no zig.
It writes `seed <n>: the <rule>: <fault>` for each generated input that breaks the rule, and `the forced inputs: <fault>` for each forced input.
A stop of the rule itself on an input is a fault of that input, so the next rows still run.

Then it writes `the <rule>: <n> seeds, <n> fail`, `the forced inputs: <n>, <n> fail`, and `the reach of <kind>: <n>` for each kind of input that it checked. It also writes the line `inputs:`.
Each kind of reach counts the inputs that its cut changes. A row claims 0 faults, and a reach of 1 or more for the kind of its cut.
Thus a cut that the inputs do not reach fails its row too.
The rule writes `the cut <mode> finds no text of <tool> to change` if the tool no longer holds that part. Then the false row passes, and `test --break` names it.

| Rule | The inputs | The rule |
| --- | --- | --- |
| `effects` | Tables of `[resource_leaks]`, with `memory`, `pairs` and `kinds`, and up to 2 more files of `[resource_leaks] with`. A file of `with` is at times not there. | `counted_effects` gives the builtins of memory, then for each table, in order: each name of `memory` takes memory at its result, and each pair takes at its result and gives back at argument 1. Then each kind adds each of its places one time. The kinds are `memory`, then each pair and kind one time. A file of `with` that is not there stops the run: `[resource_leaks] with: <path> is not there`. |
| `places` | A table of a kind, with places that fit the table of *The places* of `.toolchain/docs/resource_leaks.py.md`, and places that do not. At times the table has a key other than `takes` and `gives`. | `kinded` stops at the first place that does not fit: `[resource_leaks.kinds.<kind>]: <name> cannot take at <place>`, or `cannot give back at <place>`. A key that is not known stops it first: `a kind has no key <keys>`. Else it adds each place one time. |
| `fit` | A declaration, with types that are pointers, also with qualifiers after the pointer, and types that are not. Effects of memory, of `realloc`, and of a kind at each form of place. | `fitted` gives the first fault, effect by effect, in the order of the list of *The count in a file* of `.toolchain/docs/resource_leaks.py.md`, or no fault. |
| `counters` | A counted function, its effects at each form of place, and the state of the call: null arguments, fields, the values before the call, and what the call writes. At times the function has `...`, or about 1 time in 6 a declaration that does not fit its effects. | `rules.py` reads the function that `counter_of` writes, line by line, on that state. Each count of a kind changes as *What it counts* tells: a give at an argument reads its value before the call, and the rest after the call. A null argument is not read through. `realloc` counts a call with 0 bytes, and a take when its pointer is null. With `...`, it stops: `<name> takes a list of arguments of no fixed length`. A declaration that does not fit stops it with the fault of `fit`. |
| `reports` | Cases with lines of counts, for counted files and for a file that is not counted, at times with counts that do not fit the kinds, with CRLF, or with a byte that is not UTF-8. Exemptions with a path, a kind, a case, a system and at times no `why`. | `report_leaks` writes each line of *The report* of `.toolchain/docs/resource_leaks.py.md`, case after case, then the lines of the exemptions with a fault, and the line of the count. It stops when a case or an exemption has a fault. A line that does not fit the kinds stops it first. The first exemption that matches a kept resource excuses it. |
| `flags` | `--break`, `--toolchain`, `--copies`, `--rounds` and `--branches`, each at times. | `tallied` stops if one of them is there: `--leaks runs each case one time: it takes no --break, --toolchain, --copies, --rounds or --branches`. Else it goes on to the tree. |
| `refusals` | Only forced inputs: 1 trigger for each refusal of `resource_leaks.py` and of `test --leaks`. | Each trigger gives its exact text, as *The count in a file* and *The report* of `.toolchain/docs/resource_leaks.py.md` state, and no other output. A refused kind leaves the effects as they were. |

`rules.py` reads the counter line by line, and stops at a line that it does not know.
The head must take `typeof(<type>) a<n>` for each argument, in order. A function with a result sets `r` with its 1 call, and ends with `return (r);`.
A function with no result calls the function with no `r`.
The lines of counts of `reports` are files of the folder of the case for about 1 input in 4. For the other inputs, a stand-in gives the bytes, which `added` decodes as it decodes a file.

| Row | Rule | Mode of the false input | Cut | Reach |
| --- | --- | --- | --- | --- |
| each [resource_leaks] memory name takes memory at its result, after the builtins of memory | `effects` | `no-memory` | `counted_effects` reads no `memory`. | `memory-name` |
| a pair takes at its result and gives back at its first argument | `effects` | `pair-give` | A pair gives back at `result`. | `pair` |
| a function gets each place of a kind one time | `effects` | `no-repeat` | `kinded` adds a place again. | `repeat` |
| a file of [resource_leaks] with that is not there stops the run, with its path | `effects` | `with-gone` | `tables` of `shared.py` does not look for the file. | `gone` |
| a take at 0 or at *0 stops the run, and each take at a place of the table passes | `places` | `take-zero` | A take at an argument can be at 0. | `take-zero` |
| a give at a field of the result stops the run | `places` | `give-field` | A give can be at a field of the result. | `give-field-result` |
| a give at a field of an argument stops the run | `places` | `give-arg-field` | A give can be at a field of an argument. | `give-field-arg` |
| a kind with a key other than takes and gives stops the run | `places` | `no-key` | `kinded` does not check the keys. | `key` |
| a qualifier after the pointer changes nothing | `fit` | `no-qualifier` | `pointer` keeps the qualifiers. | `qualified` |
| a take of memory or of a pair that gives no pointer stops the run | `fit` | `no-take-pointer` | No check of the result of a take. | `take` |
| a give of memory or of a pair that does not get a pointer first stops the run | `fit` | `no-give-pointer` | No check of the first argument of a give. | `give` |
| a place at the result of a function that gives void stops the run | `fit` | `no-void` | No check of `void`. | `void` |
| a place at an argument that the function does not have stops the run | `fit` | `no-index` | No check of the number of the argument. | `index` |
| a place through an argument that is not a pointer stops the run | `fit` | `no-deref` | No check of the type of the argument. | `deref` |
| the counter reads each give at an argument before the call | `counters` | `give-after` | Each give reads its value after the call. | `give-through-moved` |
| the counter reads each take through an argument after the call | `counters` | `take-before` | Each place that is not the result reads its value before the call. | `take-through-moved` |
| the counter reads through an argument only when the argument is not null | `counters` | `no-guard` | No check of a null argument. | `null` |
| a take adds 1 and a give subtracts 1, when the value is not zero | `counters` | `sign` | A take subtracts, and a give adds. | `take-counted`, `give-counted` |
| each kind has a count of its own | `counters` | `slot` | Each kind counts in the count of memory. | `slot-nonmemory` |
| a place at a field reads only that field | `counters` | `no-field` | A place at a field reads the whole struct. | `field-differs` |
| realloc counts a call with 0 bytes, and a take when its pointer is null | `counters` | `move-zero` | `realloc` counts a call with more than 0 bytes. | `realloc-zero`, `realloc-take` |
| a counted function with no fixed list of arguments stops the run | `counters` | `no-variadic` | `signed` of `code_rewriter.py` does not check `...`. | `variadic` |
| a counted function that does not fit its kind stops the run before its counter is written | `counters` | `no-fit` | `counter_of` does not call `fitted`. | `misfit` |
| the counter of a function with a result sets r with the call | `counters` | `no-assign` | The counter calls the function, and does not set `r`. | `result-read` |
| the counter of a function with a result gives r back | `counters` | `no-return` | The counter has no `return (r);`. | `result-read` |
| the counter takes each argument of the function, in order | `counters` | `head-args` | `signed` of `code_rewriter.py` counts the arguments from 1. | `arguments` |
| a case that gives back what it did not take gets its line | `reports` | `no-gives-back` | No line for a count below 0. | `gives-back` |
| the report counts the cases that ran no counted file | `reports` | `no-empty` | No line for these cases. | `ran-none` |
| a case that calls realloc with 0 bytes gets its line | `reports` | `no-realloc` | No line for the count of `realloc`. | `realloc-zero` |
| the lines of a file that is not counted add nothing | `reports` | `other-files` | `added` reads each line. | `foreign-counts` |
| a line whose counts do not fit the kinds stops the report | `reports` | `no-spoil` | `added` does not check the counts. | `spoiled` |
| a byte that is not UTF-8 in a file of lines changes only its line | `reports` | `strict-read` | `added` stops at a byte that is not UTF-8. | `bad-byte`, `real` |
| an exemption for a different system excuses nothing | `reports` | `no-system` | `excused` does not check the system. | `system-other` |
| an exemption for this system excuses a kept resource | `reports` | `system-none` | `report_leaks` gives no system to `excused`. | `system-here` |
| only the first exemption that matches a kept resource excuses it | `reports` | `all-hits` | Each exemption that matches counts a use. | `double-match` |
| an exemption for a different case excuses nothing | `reports` | `no-case` | `excused` does not check the case. | `case-other` |
| an exemption that excuses nothing is a fault | `reports` | `no-stale` | No line for an exemption that excuses nothing. | `stale` |
| an exemption with no why is a fault | `reports` | `no-wrong` | No line for an exemption with a fault of its keys. | `no-why` |
| a case whose kept resources are all excused counts as exempt | `reports` | `no-exempt` | The line of the count does not tell the exempt cases. | `exempt` |
| test --leaks refuses --break, --toolchain, --copies, --rounds and --branches | `flags` | `no-branches` | `tallied` takes `--branches`. | `branches-only` |
| each refusal of resource_leaks.py and of test --leaks gives its exact text, and changes no state | `refusals` | `verb` | A give that does not fit says `cannot give at`. | None: the row claims the forced inputs. |

## The projects

The next cases each run `test.py --leaks` on a project of `tests/data/leaks`, with its output in `{case}/out`.
They build the project with its counts, so they show that the counts compile and run. The false variant of each runs 1 case of the project with `-k`.

| Project | Content |
| --- | --- |
| `held` | The programs `held`, `pointed` and `tested`. Each case of the project gives one argument, which picks what the program does. The case `silent` runs Python, which writes no line. `.toolchain/project.toml` of `held` holds 2 exemptions. |
| `opened` | The library `chunk`, which takes memory in `chunk_make` and frees it in `chunk_drop`, and the test program `loader`. `loader` opens the library, calls it and closes it. The case `kept` closes the library with its memory. |
| `flagged` | The program `flagged`, whose source includes `side.h` of the folder `side`. Only the `flags` of its kind name that folder, through the variable `side`. |

### The program held

The program `held` is made from the files of `src` and `third_party/grab/grab.c`. Its cases are in `tests/cases/held.toml`.
The case `whole` frees each block that it takes: with `free`, and with `free` given as a pointer.
It takes a block in `src/pool.c` and frees it in `src/main.c`, and it opens and closes a box of the pair `box_open` and a handle of the pair `handle_open`.
The last `#include` of `src/main.c` is in an `#if` that holds only lines of the preprocessor.
The includes and the code of `src/wrapped.c` are in one `#if`. `src/plain.c` uses no counted function.
`box_close` gives back a box and returns a number, and `free` returns nothing.

`[resource_leaks] with` of the project names the file of the variable `counted`, which is `tests/leaks.toml` by default.
That file names `grab` as a function that takes memory, and the pairs `box_open`, `handle_open` and `open_thing`.
`handle_open` gives a `handle_t`, which is a `typedef` of a pointer.
`grab` and `seize` of `third_party/grab/grab.c` take memory with no count. The case `named` frees the result of `grab`, and `foreign` frees the result of `seize`.
The case `copies` takes a copy with `strdup` and a copy with `strndup`, and frees both. `copylost` frees only the copy of `strdup`.
The case `aligned` takes a block with `aligned_alloc` and frees it. Windows has no `aligned_alloc`, so on Windows the case does what `whole` does.

`kept` keeps a block, `zero` calls `realloc` with 0 bytes, and `boxed` does not close its box. The helper of `helped` keeps a block.
`third_party/grab/grab.c` also holds a small library that the count does not count. It has notes, and parts that `part_new` writes through its second argument.
It has tickets, which are handles by value, and texts, which `text_fill` fills through a `restrict` pointer and `text_join` gives back two at a time.
`sheet_fill` writes a part into the field `part` of a sheet, `sheet_make` gives a sheet by value with a part in its field `part`, and `part_lend` gives a part to a function of the code as its argument 2.
`note_hand` calls a function of the code, and deletes the note that the function gives it.

`src/kinds.c` uses the library in the cases `tickets`, `stub`, `parts`, `texts`, `hands`, `sheets`, `sheetmade`, `sheetlost` and `lends`, and `tests/leaks.toml` names its kinds.
The kind `part` takes at `*2` of `part_new`, at `*2.part` of `sheet_fill`, at `result.part` of `sheet_make`, and at `2` of `part_got`, the callback of `src/kinds.c`.
`refuse` of `src/kinds.c` and `pool_refuse` of `src/pool.c` give back a note at `result`, because `note_hand` deletes it.
`.toolchain/project.toml` of the project names the give `note_delete` again, with a number as its place.

`tickets` drops a ticket that is 0, and `stub` keeps one ticket. `parts` calls `part_new` with a failure, with no place, and with a place.
`texts` fills a text that is cleared and a text that is not, and deletes a text two times and a null text.
`hands` hands over two notes, and a call of `refuse` that gives no note.
`sheets` fills a sheet with a failure, with no sheet, and with a sheet. `lends` gets a part that is null, and a part.
`handled` keeps one handle, and `sheetmade` frees the part of the sheet that `sheet_make` gives. `sheetlost` keeps that part.

An exemption of `.toolchain/project.toml` excuses the ticket that `stub` keeps. The other exemption excuses the handle of `handled` on the system `elsewhere` only.
Thus `test.py` gives the exemptions and the system of the run to `report_leaks`.

### The programs pointed and tested

The program `pointed` is made from `src/pointed`. Its cases are in `tests/cases/pointed.toml`.
`open_thing` and `close_thing` are pointer variables of a pair. The case `pointers` gives back what it takes, and `pointerkept` keeps 1.

The program `tested` is made from `src/give/give.c` and the test sources `tests/tested/main.c` and `tests/tested/modes.h`. Its cases are in `tests/cases/tested.toml`.
`give` of `src/give` takes memory, and `drop` frees a block. The test source frees the result of `give` with `frees`, and `drop` frees a block of the test source with `gives`.
With `keeps`, the test source never frees its block.
The case `two` states `fail = { malloc = 2 }`. The test source calls `malloc` first, and then `give` 2 times: the second `give` fails, so the case is as written.
The layer of `fail` is in the files of `src` only.
The test source writes its answer with `sprintf`, which the headers of macOS declare as deprecated when `_FORTIFY_SOURCE` is 0: the dump must still read its tree.

| Case | Claim | False variant |
| --- | --- | --- |
| each case of held, with its kinds, places, pairs, test sources and exemptions, gives back what it takes or gets the line of its fault | `two: as written`, the lines of `kept`, `zero`, `foreign`, `boxed`, `helped`, `handled`, `copylost`, `sheetlost`, `pointerkept` and `keeps`, and `leaks: 27 cases, 16 give back what they take, 1 exempt`. No line for `stub`, and no exemption excuses nothing. The run stops. | `-k kept`. |
| a closed library gives its counts | `leaks: kept keeps 1 memory`, and `leaks: 2 cases, 1 give back what they take`: `dropped` gives back its memory. | `-k dropped`. |
| the tree of a source gets the flags of its kind | `test` reads the tree of `src/main.c`, and writes `leaks: 1 cases, 1 give back what they take`. | `--set side=none`: the tree of `src/main.c` cannot be read. |

## The phases

The case `the phases of the leaks pass` runs `tests/data/leaks/phases.py`. For each input line, it runs `tallied` of `test.py` in a process of its own, with each phase made empty, and writes what the pass says.
The input `cut` names the last phase in `C23_PHASES_CUT`. The input `outside` does the same with no `C23_TEST`, as a run outside `test.py`.
With the word `stops`, the stand-in of `report_leaks` stops the run with `die`, as a report with a fault does.

| Row | Claim | False input |
| --- | --- | --- |
| the leaks pass says the time of each phase, in order | The 6 lines of *The leaks* of `.toolchain/docs/test.py.md`, in order. | `cut`: the line of the report is not there. |
| the line of the report comes also when the report stops the run | The line of the report, and `the report stops the run`. | `stops cut`: the line of the report is not there. |
| a cut of a phase outside a case of test.py is refused | `C23_PHASES_CUT is set, and only a case of test.py can set it`. | `cut`: `C23_TEST` is there, so the pass takes the cut. |
