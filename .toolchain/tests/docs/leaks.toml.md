# .toolchain/tests/cases/leaks.toml

The group `leaks` checks `.toolchain/tools/leaks.py`, through `test --leaks` of `.toolchain/tools/test.py`.
Each case runs `test.py` on a project of `.toolchain/tests/data/leaks`, with its output in `{case}/out`.

| Project | Content |
| --- | --- |
| `held` | The program `held`, from the files of `src` and `third_party/grab/grab.c`. Its first argument picks what it does, and each case of the project gives one argument. The case `silent` runs Python, which writes no line. |
| `tested` | The program `tested`, from `src/give.c` and the test sources `tests/main.c` and `tests/modes.h`. `give` of `src` takes memory, and `drop` of `src` frees a block. The 4 cases of the project give the argument `frees`, `gives`, `keeps` or `two`. The test source writes its answer with `sprintf`, which the headers of macOS declare as deprecated when `_FORTIFY_SOURCE` is 0: the dump must still read its tree. |
| `opened` | The library `chunk`, which takes memory in `chunk_make` and frees it in `chunk_drop`, and the test program `loader`. `loader` opens the library, calls it and closes it. |
| `excused` | The program `keep`, which keeps one block of memory, and an exemption of `project.toml` that excuses it. |
| `badexempt` | The same program, with an exemption that states no `why` and an exemption for a kind that no case keeps. |
| `systemed` | The same program, with an exemption for the system `elsewhere`. |
| `flagged` | The program `flagged`, whose source includes `side.h` of the folder `side`. Only the `flags` of its kind name that folder, through the variable `side`. |

The case `whole` of `held` frees each block that it takes: with `free`, and with `free` given as a pointer.
It takes a block in `src/pool.c` and frees it in `src/main.c`, and it opens and closes a box of the pair `box_open` and a handle of the pair `handle_open`.
The last `#include` of `src/main.c` is in an `#if` that holds only lines of the preprocessor.
The includes and the code of `src/wrapped.c` are in one `#if`. `src/plain.c` uses no counted function.
`box_close` gives back a box and returns a number, and `free` returns nothing.
`[leaks] with` of `held` names the file of the variable `counted`, which is `tests/leaks.toml` by default.
That file names `grab` as a function that takes memory, and the pairs `box_open` and `handle_open`.
`handle_open` gives a `handle_t`, which is a `typedef` of a pointer.
`grab` and `seize` of `third_party/grab/grab.c` take memory with no count. The case `named` frees the result of `grab`, and `foreign` frees the result of `seize`.
The case `copies` takes a copy with `strdup` and a copy with `strndup`, and frees both. `copylost` frees only the copy of `strdup`.
The case `aligned` takes a block with `aligned_alloc` and frees it, and `alignlost` keeps the block. Windows has no `aligned_alloc`, so on Windows the 2 cases do what `whole` does.

`third_party/grab/grab.c` also holds a small library that the count does not count. It has notes, and parts that `part_new` writes through its second argument.
It has tickets, which are handles by value, and texts, which `text_fill` fills through a `restrict` pointer and `text_join` gives back two at a time.
`sheet_fill` writes a part into the field `part` of a sheet, `sheet_make` gives a sheet by value with a part in its field `part`, and `part_lend` gives a part to a function of the code as its argument 2.
`note_hand` calls a function of the code, and deletes the note that the function gives it.

`src/kinds.c` uses the library in the cases `tickets`, `stub`, `parts`, `texts`, `hands`, `sheets`, `sheetmade`, `sheetlost` and `lends`, and `tests/leaks.toml` names its kinds.
The kind `part` takes at `*2` of `part_new`, at `*2.part` of `sheet_fill`, at `result.part` of `sheet_make`, and at `2` of `part_got`, the callback of `src/kinds.c`.
`refuse` of `src/kinds.c` and `pool_refuse` of `src/pool.c` give back a note at `result`, because `note_hand` deletes it.
`project.toml` of `held` names the give `note_delete` again, with a number as its place.

`tickets` drops a ticket that is 0, and `stub` keeps one ticket. `parts` calls `part_new` with a failure, with no place, and with a place.
`texts` fills a text that is cleared and a text that is not, and deletes a text two times and a null text.
`hands` hands over two notes, and a call of `refuse` that gives no note.
`sheets` fills a sheet with a failure, with no sheet, and with a sheet. `lends` gets a part that is null, and a part.
`handled` keeps one handle.

| Case | Claim | False variant |
| --- | --- | --- |
| a case that gives back what it takes | `test` on the case `whole` writes `leaks: 1 cases, 1 give back what they take`, and ends with 0. | The case `kept`. |
| a case that writes no line | `test` on `silent` writes `leaks: 1 cases, 1 give back what they take`, and ends with 0. | The case `kept`. |
| a case that keeps memory | `test` on `kept` writes `leaks: kept keeps 1 memory`, and stops. | The case `whole`. |
| a call of realloc with 0 bytes | `test` on `zero` writes `leaks: zero calls realloc with 0 bytes`, and stops. | The case `whole`. |
| memory that no count took | `test` on `foreign` writes `leaks: foreign gives back 1 memory that it did not take`, and stops. | The case `named`. |
| a function of [leaks] memory takes memory | `test` on `named` writes `leaks: 1 cases, 1 give back what they take`, and ends with 0. | The case `foreign`. |
| a copy of strdup and of strndup is counted memory | `test` on `copies` writes `leaks: 1 cases, 1 give back what they take`, and ends with 0. | The case `copylost`. |
| a block of aligned_alloc is counted memory | On a system of POSIX, `test` on `aligned` writes `leaks: 1 cases, 1 give back what they take`, and ends with 0. | The case `alignlost`. |
| a pair keeps a count of its own | `test` on `boxed`, which does not close its box, writes `leaks: boxed keeps 1 box_open`, and stops. | The case `whole`. |
| a helper is counted | `test` on `helped`, whose helper keeps a block, writes `leaks: helped keeps 1 memory`, and stops. | The case `whole`. |
| a line that does not fit the kinds | `test` on `spoiled`, which adds a line for a file that is not counted and a line with one count, stops: `a line of src/main.c does not match its counts`. | The case `whole`. |
| a closed library gives its counts | `test` on the case `dropped` of `opened` writes `leaks: 1 cases, 1 give back what they take`, and ends with 0. | The case `kept`, which closes the library with its memory. |
| an exemption excuses a kept resource | `test` on `excused` writes `leaks: 1 cases, 0 give back what they take, 1 exempt`, and ends with 0. | The project `badexempt`. |
| an exemption for a different system does not apply | `test` on `systemed` writes `leaks: kept keeps 1 memory`, and does not write that the exemption excuses nothing. | The project `excused`. |
| an exemption with no reason or no target is a fault | `test` on `badexempt` writes the kept memory, `states no why` and `excuses nothing`, and stops. | The project `excused`. |
| leaks with a false variant | `test --leaks --break` stops: `--leaks runs each case one time`. | No `--break`. |
| a file of [leaks] with that is not there | With `--set counted=tests/none.toml`, `test` stops: `[leaks] with: <file> is not there`. | No `--set`. |
| a take that gives no pointer | With `tests/misfit_take.toml`, the pair `box_count` gives an `int`, and `test` stops: `box_count takes a resource, and does not give a pointer`. | No `--set`. |
| a give that gets no pointer first | With `tests/misfit_give.toml`, the give `box_number` gets an `int` first, and `test` stops: `box_number gives back a resource, and does not get a pointer first`. | No `--set`. |
| a counted function with no fixed list of arguments | With `tests/misfit_list.toml`, `box_format` takes memory and has `...`, and `test` stops: `box_format takes a list of arguments of no fixed length`. | No `--set`. |
| a kind counts a handle that is not zero | `test` on `tickets` writes that the case is as written, and that 1 case gives back what it takes. | The case `stub`. |
| a kind keeps a count of its own | `test` on `stub` writes `leaks: stub keeps 1 ticket`, and stops. | The case `tickets`. |
| a take through an argument counts what the call writes | `test` on `parts` writes that the case is as written, and that 1 case gives back what it takes. | The case `stub`. |
| a give through an argument counts what the place holds | `test` on `texts` writes that the case is as written, and that 1 case gives back what it takes. | The case `stub`. |
| a function of the code gives back its result | `test` on `hands` writes that the case is as written, and that 1 case gives back what it takes. | The case `stub`. |
| a place that is not a place | With `tests/misfit_place.toml`, `part_new` takes at `0`, and `test` stops: `[leaks.kinds.part]: part_new cannot take at 0`. | No `--set`. |
| a kind with a key that is not known | With `tests/misfit_key.toml`, a kind has the key `hands`, and `test` stops: `[leaks.kinds.note]: a kind has no key hands`. | No `--set`. |
| a count at a result that a function does not give | With `tests/misfit_result.toml`, `note_delete` takes at `result`, and `test` stops: `note_delete gives no result`. | No `--set`. |
| a count at an argument that is not there | With `tests/misfit_index.toml`, `note_delete` gives back at `2`, and `test` stops: `note_delete has no argument 2`. | No `--set`. |
| a take through an argument that is not a pointer | With `tests/misfit_deref.toml`, `ticket_drop` takes at `*1`, and `test` stops: `ticket_drop does not get a pointer as argument 1`. | No `--set`. |
| a pair whose take gives a typedef of a pointer | `test` on `handled` writes `leaks: handled keeps 1 handle_open`, and stops. | The case `whole`, which closes its handle. |
| a take at a field counts what the call writes into the field | `test` on `sheets` writes that the case is as written, and that 1 case gives back what it takes. | The case `stub`. |
| a take at a field of the result counts the field | `sheetmade` frees the part of the sheet that `sheet_make` gives: `sheetmade: as written`, and 1 case gives back what it takes. | The case `sheetlost`, which keeps the part. |
| a callback counts what a library gives it | `test` on `lends` writes that the case is as written, and that 1 case gives back what it takes. | The case `stub`. |
| the tree of a source gets the flags of its kind | `test` on `flagged` reads the tree of `src/main.c`, and writes `leaks: 1 cases, 1 give back what they take`. | `--set side=none`: the tree of `src/main.c` cannot be read. |
| a pair through pointer variables that the case gives back | `test --leaks -k whole` on `pointed` writes `leaks: 1 cases, 1 give back what they take`: `open_thing` and `close_thing` are pointer variables. | The case `kept`. |
| a pair through pointer variables that the case keeps | `test --leaks -k kept` on `pointed` writes `leaks: kept keeps 1 open_thing`, and stops. | The case `whole`. |
| a test that frees what the code took gives it back | With `frees`, the test source frees the result of `give`: `leaks: 1 cases, 1 give back what they take`. | `keeps`. |
| the code that frees what a test took gives it back | With `gives`, the test source takes a block and `drop` frees it: the same line. | `keeps`. |
| a test that keeps memory is a line of the count | With `keeps`, the test source takes a block and never frees it: `leaks: keeps keeps 1 memory`. | `frees`. |
| a failed call is not counted in a test source | The case `two` states `fail = { malloc = 2 }`. The test source calls `malloc` first, and then `give` 2 times: the second `give` fails, so the case is as written. The layer of `fail` is in the files of `src` only. | `keeps`. |

## The phases

The case `the phases of the leaks pass` runs `.toolchain/tests/data/leaks/phases.py`. For each input line, it runs `tallied` of `test.py` in a process of its own, with each phase made empty, and writes what the pass says.
The input `cut` names the last phase in `C23_PHASES_CUT`. The input `outside` does the same with no `C23_TEST`, as a run outside `test.py`.
With the word `stops`, the stand-in of `report_leaks` stops the run with `die`, as a report with a fault does.

| Row | Claim | False input |
| --- | --- | --- |
| the leaks pass says the time of each phase, in order | The 6 lines of *The leaks* of `.toolchain/docs/test.py.md`, in order. | `cut`: the line of the report is not there. |
| the line of the report comes also when the report stops the run | The line of the report, and `the report stops the run`. | `stops cut`: the line of the report is not there. |
| a cut of a phase outside a case of test.py is refused | `C23_PHASES_CUT is set, and only a case of test.py can set it`. | `cut`: `C23_TEST` is there, so the pass takes the cut. |
