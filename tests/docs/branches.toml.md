# tests/cases/branches.toml

The group `branches` checks `testing/branch_coverage.py`, and the parts of `test.py`, `affected_tests.py` and `code_rewriter.py` that `test --branches` uses.
The first 5 cases are rule cases and tables. They run in the process of Python, and build nothing with zig.
The last 4 cases run `test --branches` on a project of `tests/data/branches`, with the output in `{case}/out`.

## The rule cases

Each rule case runs `tests/data/branches/rules.py <root> <rule> <case> <seeds>`. Each line of its input is a mode, and each row runs 1 mode.
For each row, `rules.py` loads `check_exceptions.py`, `affected_tests.py`, `code_rewriter.py`, `branch_coverage.py` and `test.py` again from their text.
Before the load, it drops each module that uses one of these 5 modules, such as `failing_calls.py` and `resource_leaks.py`. Thus no row uses a module of a different row.
The mode `kept` loads the text as it is. Each other mode is a cut: it replaces 1 exact text of 1 tool before the load.
If the tool no longer holds that text, `rules.py` writes `the cut <mode> finds no text of <tool>.py to change`.
The row `kept` also counts the text of each cut in its tool, and writes `the cuts of <rule>: <n>, <k> stale`. Each row claims 0 stale cuts.
Each row has a folder `{case}/row<n>` for the files that it writes. Each tool gets a copy of the dicts and lists of each input, so a tool cannot change the input of the next row.
A mode that comes again, such as `kept` in each row, prints the lines of its first run and runs no more.

For each seed, `rules.py` makes its inputs with xorshift, and checks each input against the rule. It writes `seed <n>: <rule>: <fault>` for each fault. An exception of the code is a fault too.
Then it takes 1 forced input for each kind of the rule: the first input of a fixed stream, from the seed 2^40, that reaches the kind.
For each fault of a forced input, it writes `forced <kind> (seed 2^40+<n>): <rule>: <fault>`, with the number of the input in the stream.
Then it writes 1 digest of the inputs of each seed. Then it writes `the reach of <kind>: <n>`, the count of the generated inputs of each kind. Then it writes `the forced inputs of <rule>: <n>, <k> fail` and `<rule>: <n> seeds, <k> fail`.
A row claims 0 faults and a reach of 1 or more for each kind that its cut changes. Thus the kept row fails when the seeds no longer reach a kind that it claims.
The input of each row is `kept`, and its false input is a cut. Each table below gives the cut of each row.

### report

For each seed, `report` makes 32 inputs: up to 4 files with up to 4 probes each, the bits of the hits, branches in macros, up to 3 exemptions, and the named parts.
A file can have no probe, or belong to a different target.
An exemption names an unreached branch, a file with no probe, a branch in a macro, each branch in a macro of a file, a reached branch with `may_reach = true`, or no branch. It can name a pattern of paths, or a system.
The rule: `report_branches` writes the lines of `.toolchain/docs/branch_coverage.py.md`, *The report*, and *Exemptions*, in order, and no other line. It stops with `branches not reached: <m>; branches not measured: <g>`, and with the count of the files with no probe, only when a line names a fault.
The first exemption that matches an unreached branch or a branch in a macro excuses it. An exemption that excuses nothing is a fault.

| Kind | Input |
| --- | --- |
| `empty` | No probe and no branch in a macro. |
| `all-reached` | Each branch is reached. |
| `true`, `false`, `function`, `case` | An unreached branch of that side. |
| `gap` | A branch in a macro that no exemption excuses. |
| `decided` | A condition that the build decides. |
| `exempt-branch`, `exempt-gap`, `exempt-whole` | An exemption excuses a branch, a branch in a macro, or each branch in a macro of its file. |
| `file`, `exempt-file` | A file with no probe that no exemption excuses, or that one excuses. |
| `macro-on-file` | An exemption of the side `macro` names a file with no probe, and does not excuse it. |
| `other-target` | A file that only a different target compiles. |
| `language` | A file of a different language with no probe. |
| `may-reach` | An exemption with `may_reach = true` names a reached branch. |
| `stale` | An exemption excuses nothing. |
| `elsewhere` | An exemption for the system `elsewhere` names an unreached branch or a branch in a macro. |
| `other-system` | An exemption for the system `elsewhere`. It excuses nothing, and it is not stale. |
| `named`, `glob`, `empty-file` | Named parts, a pattern of paths that excuses, and a file with no probe. |

| Mode of the false input | Cut |
| --- | --- |
| `no-unreached` | No branch is unreached. |
| `side-bit` | A function or a label reads the bit of the false side. |
| `no-gaps` | No branch in a macro gives a line. |
| `no-decided-line` | The report does not count the conditions that the build decides. |
| `decided-is-gap` | A condition that the build decides is a branch that is not measured. |
| `elsewhere-is-gap` | A file of a different target is a branch that is not measured. |
| `no-elsewhere-line` | The report has no line on the files of a different target, or of a different language. |
| `foreign-other-target` | A file of a different target counts as a file of a different language. |
| `each-foreign` | Each file with no probe counts as a file of a different language. |
| `no-file-fault` | A file with no probe is a branch in a macro. |
| `file-place` | The line of a file with no probe has a line and a column. |
| `no-file-count` | The last line leaves out the count of the files. |
| `file-is-branch` | The count of the branches holds the files. |
| `no-file-excuse` | No exemption excuses a file. |
| `macro-excuses-file` | An exemption of the side `macro` excuses a file. |
| `no-excuse` | No exemption excuses a branch. |
| `no-macro-excuse` | No exemption excuses a branch in a macro. |
| `no-whole` | An exemption of the side `macro` with no line excuses nothing. |
| `no-may` | `may_reach` does not count a reached branch. |
| `no-system` | An exemption applies on each system. |
| `stale-system` | An exemption for a different system is stale. |
| `no-named` | The report does not name the measured parts. |
| `no-exempt` | The summary leaves out the count of the excused branches. |

### refusals

For each seed, `refusals` makes 32 inputs, each with 1 trigger, and branches that are all reached.
The exemption of a trigger can name a branch. Then that branch is not reached, and the exemption must not excuse it.
The rule: each trigger gives its text 1 time, and the run ends with an error. The probes, the exemption and the file of the hits do not change.
With no flag, `measured` of `test.py` goes on to build the tree. A stand-in of `probed_tree` stops it there.

| Kind | Trigger | Text |
| --- | --- | --- |
| `why`, `blank-why` | An exemption with no `why`, or an empty one. | `<place>: the exception for '<path>' states no why` |
| `may` | A `may_reach` that is `yes`, `1`, `true` as a text, or `0`. | `<place>: the exception for '<path>' has a may_reach that is not true or false` |
| `nothing` | An exemption at line 99. | `<place>: branches the exception for '<path>' excuses nothing` |
| `flags` | `measured` with `--break`, `--toolchain`, `--copies` or `--rounds`. It must not call `probed_tree`. | `--branches runs each case one time: it takes no --break, --toolchain, --copies or --rounds` |
| `no-flags` | `measured` with none of the 4 flags. It must call `probed_tree`. | No text. |
| `held` | The exemption of the trigger names an unreached branch. Its line stays. | The line of the branch. |

| Mode of the false input | Cut |
| --- | --- |
| `no-why` | `check_exceptions.py` does not need a `why`. |
| `no-kinds` | `check_exceptions.py` does not check the types of the keys. |
| `no-wrong` | The report does not write the faults of the exemptions. |
| `no-stale` | The report does not write an exemption that excuses nothing. |
| `no-flags` | `measured` takes the 4 flags. |

### walk

For each seed, `walk` makes 12 translation units with `tests/data/branches/units.py`. Each unit is the text of `src/w.c` and `src/w.h`, and the syntax tree of clang in JSON that the text gives.
`units.py` writes the text and the tree together, so each node has the offsets of its tokens. A token of a macro has a `spellingLoc` and an `expansionLoc`, as in a dump of clang.
`src/w.c` defines the macros `SAME`, `WRAP`, `TWICE`, `LIMIT`, `PICK`, `BOTH`, `IFPOS` and `MAKE`. `src/w.h` defines `HBODY`, and can hold functions. It declares the `constexpr` variable `CFLAG`, the `constexpr` references `RFLAG` and `AFLAG`, the variable `KFLAG` and the `enum` constant `EFLAG`.
The functions hold `if`, `while`, `do`, `for`, `switch`, assignments, local and `static` variables, `sizeof`, calls and blocks. The conditions hold `&&`, `||`, `!`, parentheses, `?:` and calls of the macros.
The unit also holds prototypes, a global variable, a function of `/usr/include/sys.h`, and calls of `MAKE` and `HBODY` that write functions.

The rule, from the stated measure of `.toolchain/docs/branch_coverage.py.md`:
- `walked` gives a probe for each function of `src`, each label, each call of `MAKE`, and each condition. A condition is the test of a decision, or an operand of `&&` or `||` that is not itself such a test.
- A condition gets no probe if each of its leaves is a literal, `EFLAG` or `CFLAG`. `walked` keeps its place. A condition with `KFLAG`, `RFLAG`, `AFLAG` or `x0` in it keeps its probe.
- A condition that holds each token of each call of a macro that it touches gets a probe. Its probe starts at the name of a call, and ends after the `)` of the call, or after the name of `LIMIT`.
- A condition that holds only a part of a call is not measured, at the name of the call. So is a function whose body `HBODY` of a different file writes.
- `probed_text` gives the text with each probe, and the text without the probes is the same text. The probes of the conditions nest as the conditions do.
- Each probe has the row of its place, and each call of `MAKE` gets the row of its place in the order of the calls, through `__COUNTER__`.
- A small preprocessor reads the probed text as C, as C++ and as wasm. Only C includes `branches.h`, and only wasm has the chunk. A header read 2 times declares its probes 1 time.

| Kind | Input |
| --- | --- |
| `if`, `while`, `do`, `for`, `for-empty`, `ternary`, `logical` | The decisions and the operands. |
| `stripped` | A test with `&&` or `||` in parentheses, a cast or `!`. |
| `case`, `default`, `case-colon` | Labels, and a constant of a label that holds a `:`. |
| `static`, `sizeof`, `global` | A constant part, and a variable outside a function. |
| `header`, `outside`, `prototype` | A function of `src/w.h`, of a file outside the project, and with no body. |
| `decided`, `enum-decided` | A leaf with a literal or `CFLAG`, or with `EFLAG`. |
| `one-runtime`, `const-runtime` | A leaf that adds `x0` to one of these, and a leaf with `KFLAG`. |
| `reference`, `alias` | A leaf with the `constexpr` reference `RFLAG`, or with `AFLAG`, whose type is a name of a reference. |
| `same-begin`, `same-end` | 2 probes that start or end at 1 place. |
| `macro-whole`, `macro-object`, `macro-partial`, `ifpos` | A condition that holds a whole call, that ends in `LIMIT`, or that holds a part of a call. |
| `macro-written`, `macro-other` | A function that `MAKE` or `HBODY` writes. |
| `cxx`, `wasm`, `guard` | The probed text of `src/w.c` for C++ and wasm, and of `src/w.h`. |

| Mode of the false input | Cut |
| --- | --- |
| `no-depth` | The probes do not order their ends by depth. |
| `no-logical` | The operands of `&&` and `||` are not conditions. |
| `no-strip` | A test does not look through parentheses, casts and `!`. |
| `no-unmeasured` | The constant parts get probes. |
| `no-fixed` | Each condition gets a probe. |
| `no-enum` | An `enum` constant is a runtime leaf. |
| `any-leaf` | A condition with 1 decided leaf gets no probe. |
| `any-variable` | Each variable is a decided leaf. |
| `any-reference` | A `constexpr` reference is a decided leaf. |
| `no-alias` | The name of a type hides its reference. |
| `no-decided` | The test of `if`, of `while` and of `?:` is not a condition. |
| `no-do`, `no-for` | The wrong child is the test of `do` or of `for`. |
| `no-label` | A label gets its probe at the first `:` after `case`. |
| `no-function` | A function gets no probe. |
| `no-edge` | A probe ends at the name of a call. |
| `no-partial` | A condition that holds a part of a call gets a probe. |
| `no-arg-edge` | An end in an argument of a macro does not go to the call. |
| `no-inward` | A function that a `#define` of its own file writes is not measured. |
| `no-macro-function` | A function whose body a different file writes is not named. |
| `cxx-map` | A C++ file includes `branches.h`. |

### scope

For each seed, `scope` makes 16 inputs of 4 sorts. `written` writes files, so it is 1 input in 10, and each other sort is 3 in 10:
- `gets_probes`, with generated parts, paths, named parts and a function of the claimed files. The rule: a file gets probes only if it is claimed, and, with named parts, if it is a file of `src` or `include` of a named part.
- `probed_of` of `test.py` with `group_filter` of `affected_tests.py`, for generated groups, their `code` and the named ones. Stand-ins give the groups and the files. The rule: a file is measured only if a group tests it and each group that tests it is named. The run stops with the names of the missing groups if it measures no file and needs other groups. With `--unmeasured` it goes on.
- `written`, on the 4 files of `{case}/row<n>/root`, with generated probes and layers. The row writes these files 1 time. The rule: a probed file holds its probes, its part of the hits and its layer. A file with a layer and no probes holds its layer, and each other file is a copy. 2 probed files never share the names of their probes. A condition that has a probe is not in the list of the conditions that the build decides.
- `measured` of `test.py`, with stand-ins of `probed_tree`, `test`, `swept` and `report_branches`. The rule: the file of the hits has 2 zero bytes for each probe, and 2 for a probed file with no probe. `C23_BRANCHES` names the file while the cases run, and the stand-in of `test` reads both. With `--group`, the run writes the count of the measured files, and of the files that need more groups. With `--part` or `--group`, it keeps only the exemptions of the probed files and of the files with no probe.

| Kind | Input |
| --- | --- |
| `full-run`, `part-in`, `part-out`, `claimed-out` | A run with no part, a file of a named part or of no named part, and a file that is not claimed. |
| `nested-part`, `test-file` | A file of the part `app/ui` in the part `app`, and a file of `tests`. |
| `group-none`, `group-some`, `group-all` | A file whose groups are named: none, some, or each one. |
| `group-nothing`, `group-bare`, `left-line` | A run whose groups measure no file, with no `--unmeasured` and with it, and a run with files that need more groups. |
| `decided-once`, `decided-each` | A condition that some builds decide, and one that each build decides. |
| `probed`, `probed-layer`, `layer-only`, `plain-copy`, `two-headers` | The files of `written`. |
| `document-line` | A run of groups with `--unmeasured`. |
| `group-line`, `part-named`, `scoped-out`, `gap-named`, `whole-exemptions`, `hits` | The runs of `measured`: a run of groups, of parts, a run that drops an exemption, one that keeps that of a file with no probe, a full run with exemptions, and a run with probes. |

| Mode of the false input | Cut |
| --- | --- |
| `no-claimed` | A file that the groups do not claim gets probes. |
| `no-named-part` | Each file gets probes in a run of parts. |
| `no-full` | A run with no part probes no file. |
| `any-group` | A file is measured when 1 group that tests it is named, as before the fix. |
| `decided-hides` | The report counts a condition that only some builds decide. |
| `no-layer` | A file with no probes loses its layer. |
| `one-prefix` | Each header gets the names of the probes of a source. |
| `no-group-line` | The run does not write what the groups measure. |
| `no-left-line` | The run does not tell the files that need more groups. |
| `no-nothing` | A run of groups that measures no file goes on. |
| `no-unmeasured` | The run stops with `--unmeasured` too. |
| `no-document-line` | The run does not write why it needs no measured file. |
| `gap-nothing` | A file with a gap and no probe is no measured file. |
| `any-left` | A file that no named group tests counts as a file that needs more groups. |
| `no-scoped` | A run of parts or groups keeps each exemption. |
| `no-gap-names` | A run of parts or groups drops the exemption of a file with no probe. |
| `short-hits` | The file of the hits has half of its bytes. |
| `no-env` | `C23_BRANCHES` names the output folder. |

### dumps

For each seed, `dumps` makes 4 sets of artifacts. Each artifact compiles some of `src/one.c`, `src/two.c`, `src/three.h` and `tests/four.c`, with its flags, its part and the made inputs `made0` and `made1`.
`dump_jobs` of `code_rewriter.py` runs with a stand-in of `build`, whose dump is `zig cc {flags} {inputs} -o {work}.dump {source}`.
The rule: each source `.c` of `src` gets 1 dump for each pair of flags and inputs. After its flags, each dump has `-I` and `--embed-dir` for each input of its artifact.
Each of these folders holds a copy of its input. Each dump has the parts of each artifact that compiles its source.

| Kind | Input |
| --- | --- |
| `variants`, `shared`, `parted`, `inputs` | 2 variants of a source, a source of 2 artifacts, a part, and an input. |

| Mode of the false input | Cut |
| --- | --- |
| `one-tree` | Each source gets 1 dump only. |
| `no-inputs` | A dump has no copy of the inputs. |

## The cases of test --branches

| Project | Content |
| --- | --- |
| `empty` | A project with no source and no case. |
| `loaded` | The library `chooser`, with one condition, and the test program `loader` that opens it, calls it and closes it. The case `both` calls it with 1 and with 0. The case `one` calls it with 1. `chooser` embeds `data/limit.txt` with `#embed`, through the file artifact `limit.txt`. Thus its dump needs `--embed-dir`. |
| `ended` | The program `ender`. With the argument `exit` it ends with `_Exit(1)`, with a different argument it calls `abort`, and with no argument it ends with 0. Its three cases run the three paths. `steady` is the same source with `STEADY`, which makes `level` a `constexpr` variable. `cut` is a test build of it, which has the cut `NO_ABORT` of `src/cuts.h` as a variable. |
| `named` | The C program `told`, with its own `static void tell`, a name of `io.h`. The C++ program `mixed`, which includes the probed header `sign.h` of `told`. Its kind `cxx_program` compiles with `-std=c++17 -Wall -Wextra -Werror`, and links with `-nostdlib++`. Thus zig does not build libc++, which can take more than 5 minutes on a runner with an empty cache. 3 cases of `told` and 1 case of `mixed` reach each branch. |

`ender` also holds 3 forms of a macro that the rule `walk` writes by hand. Thus a real dump of clang and a real build check them.
`MAKE` writes the function `started`. `WRAP(count > 1)` is a whole call in a condition, and the paths of `_Exit` and `abort` make it true.
`LOUD` and `LOWEST > 1` have no probe. `level > LOWEST` keeps its probe, because `ender` does not decide it.
`PICK(count)` holds the whole `?:`, so its test is not measured. An exemption of the side `macro` excuses it.

| Case | Claim | False variant |
| --- | --- | --- |
| a probed file can have a function with a name of io.h | `test` on `named` builds the C and the C++ program with probes, and writes `branches: 9 branches, 9 reached`. With the header of `main` before this fix, the build of `told` stops on `tell` on Windows. | `-k mixed`, thus only the C++ case runs. |
| branches of a project with no source | `test` writes `branches: 0 branches, 0 reached`, and ends with 0. | `--root` of `ended`, which has 11 branches. |
| a branch stays when the program ends with _Exit or abort | `test` on `ended` writes `branches: 11 branches, 11 reached, 1 exempt`, and ends with 0. It leaves out the 3 branches that need `NO_ABORT` on, which only `code_rewriter.each` with the real artifacts shows. The probed text of `MAKE` compiles. | `-k plain`, thus no case ends with `_Exit` or `abort`. |
| a closed library keeps its branches | `test` writes `branches: 3 branches, 3 reached`, and ends with 0. On macOS this needs the constructor that keeps the library mapped. The dump and the build of `chooser` find `limit.txt`. | `-k one`, thus the condition is never false. |

## The refusals

`refusals.toml.md` describes the program of this table.

| Case | Claim | False variant |
| --- | --- | --- |
| a file of cuts that is not there | `[branch_coverage] cuts` names `cuts/none.toml`: `.toolchain/project.toml: [branch_coverage] cuts names no file: cuts/none.toml`. | The file is there. |
