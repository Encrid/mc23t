# testing/branch_coverage.py

`branch_coverage.py` measures the branches of the code that the cases run, for `test --branches`.
`branch_probes.py` finds the place of each probe in the syntax trees, and `branch_writer.py` writes the files with the probes. Their functions are in the table of this page too.
Each branch of the code must run in a case: `docs/contributing/tests.md`, *The branches*.

## What it measures

In each function of `src` and of `include`, in the files `.c` and `.h`, it finds:

- each condition that no case makes true, and each condition that no case makes false;
- each `case` and `default` of a `switch` that no case reaches;
- each function that no case calls.

A branch is one of these: 1 of the 2 ways of a condition, a `case`, a `default`, or a function.
An outcome is a different thing: `docs/contributing/tests.md`, *The words*.

A condition is the test of an `if`, a `while`, a `do`, a `for` or a `?:`, or an operand of `&&` or `||`.
A test that holds `&&` or `||` counts by its parts: `a && b` holds the two conditions `a` and `b`.
The parentheses, the casts and `!` do not change a condition.
The measure does not probe a constant part: `static_assert`, `sizeof`, `_Generic`, a `case` label, an `enum`, and the value of a `static` or `constexpr` variable.

A condition that the build decides gets no probe, because no case can change it.
Each leaf of such a condition is a literal, an `enum` constant, or a `constexpr` variable. The compiler knows the value of each.
A condition with one other leaf, such as a parameter, a member, a call or a `sizeof`, keeps its probe. So does each other operand of `&&` and `||`.

A `constexpr` reference of C++ is not such a leaf, because the value behind it can change.
A condition that starts or ends in the body of a macro stays in the report as not measured, also if the build decides it.
If 2 builds compile the same condition and only one of them decides it, it keeps its probe.
A cut that is a constant in the shipped build and a variable in a test build is such a condition: `.toolchain/docs/fault_switches.py.md`.
That document gives the branches that the report leaves out.
The report names each condition that it leaves out, and their count: *The report*.

## The steps

`probed` does these steps:

1. `code_rewriter.each` gives a syntax tree for each command that compiles a file `.c` of `src`: `.toolchain/docs/code_rewriter.py.md`, *The steps*.
2. In each syntax tree, `walked` finds the conditions, the labels and the functions of `src` and `include`.
   `headers_probed` then looks for the files that got no probe: *A file with no probe*.
3. `code_rewriter.found` finds the functions of `failing_calls` of `failing_calls.py` that the file uses. `code_rewriter.united` joins the trees of a file, and `failing_calls.layer` gives the layer.
4. With `--part`, `gets_probes` keeps only the probes and the gaps of the files of the named parts. With `--group`, it keeps only those of the code of the named groups.
5. `written` copies `src` and `include` into `<build>/branches/tree.new`, and writes the probes and the layers into the copies.

A header gets the probes of each tree of a file of `src` that includes it.
A file that 2 artifacts compile with different flags, for example a different `defines`, gets the probes of both trees.
`test.py` then builds the copies, runs the cases and calls `report_branches`: `.toolchain/docs/test.py.md`, *The branches*.

## A file with no probe

A header that no file of `src` includes, such as a public header for the users of a library, is in none of these trees.
`unmeasured_files.py` finds each file of `src` and `include` that has a condition and got no probe: `.toolchain/docs/unmeasured_files.py.md`.

If such a file is a header, `code_rewriter.each` gives a tree for each test source that reads it, of each kind of artifact.
The header then gets the probes of these trees. No other file gets a probe from them, and with no such header, no test source gets a tree.
A test source that reads the header by a path outside the copies, such as `../../include/a.h`, does not reach the probes. Then the report gives each branch of the header.

Each file that still has a condition and no probe is a fault. Nothing compiles it, or it is a file of a different language, such as `.wat` or `.cpp`.
Only an exemption of the side `file`, with its reason, excuses it: *Exemptions*.
A file that only a different target of the project compiles is no fault, because a machine of that target measures it. The report names it.

## The files of the named parts

With `--part`, a file gets probes only if it belongs to a named part. `part_of` of `shared.py` gives the part of the file, from its path after `src/` or `include/`.
A file of a different part, or of no part, compiles with no probes. Its own part measures it, and so does a run with no `--part`.
Thus a part that compiles a source or includes a header of a different part does not get the branches of that code.

A source with no probes still gets its layer of fail, so a case with `fail` acts as in a run with no `--part`.
The report then starts with `branches: measured parts <part>, <part>`.

## The files of the named groups

With `--group`, a file gets probes only if each group that tests it is named: `.toolchain/docs/affected_tests.py.md`, *The code of a group*.
Some groups test a file together, for example each group of a part with no `code`. A run of only one of them does not judge that file.
Thus the cases of a group must reach each branch of the code that the group tests. A group does not get the branches of the code of a different group.
A source with no probes still gets its layer of fail.

A run of groups that measures no file proves nothing. If the named groups test a file and other groups test each such file too, the run stops before its build:
`the groups <groups> measure no file, because other groups test each of their files too: add the groups <groups>`.
With `--unmeasured` it goes on: `affected_tests.py` gives this option when a pull request changes only documents.

The report then starts with `branches: the pull request changes only documents, so this run needs no measured file`.
The next line, or the first one with no `--unmeasured`, is `branches: the groups <groups> measure <number> files`.
If a part of the files is missing, the next line tells it: `branches: <number> files of these groups are not measured: the run has not the groups <groups>, which test them too`.
Groups that test no code measure 0 files, and the run passes: they have nothing to prove.

## The probes

- A condition `c` becomes `c23b_((c), <number>)`. `c23b_` records if `c` was true or false, and gives `c`.
- After the `:` of a label and after the `{` of a function, `c23b_hit_(<number>);` records that it ran.
- A file `.c` starts with an array of `_Atomic` bytes, one for each branch, a pointer to the bytes, and these two functions.
- At its end, a file `.c` has a `[[gnu::constructor]]` that gives its bytes to the file of the hits: *The hits*.
- In a wasm module, the array is in a chunk of the module, and the file has no constructor: *A wasm module*.
- A file `.c` also gets its layer: `.toolchain/docs/failing_calls.py.md`, *The layer*. Thus a case that states `fail` reaches the branch of the failed call.
- A header starts with one block, under a guard of its own, with the same parts under names of its own.

The probes come before the first line of the file, and `#line 1` keeps the numbers of the lines.
A file `.c` includes no header before its own lines. Thus its own macros, such as `_POSIX_C_SOURCE`, come first.

## The hits

The file of the hits holds one byte for each branch of each file, in the order of the paths. `parts` gives the part of each file.
`test.py` writes the file with a byte 0 for each branch, and the variable `C23_BRANCHES` names it.

The constructor of a file calls `c23_branches_keep` of `testing/runtime/branches.h` with its bytes, its first byte and its number of bytes.
`c23_branches_keep` maps the file of the hits into memory, and sets the byte of each branch that the probes set before the constructor ran.
Then the pointer of the probes points to the mapped part: `.toolchain/docs/branches.h.md`.
A probe sets the byte of its branch to 1 only the first time that the branch is reached. After that, the probe only reads the byte.

The system keeps the bytes of a mapped file when the program ends. Thus a branch stays, also when the program ends with `_Exit` or `abort`.
Each program, and each library that a program opens, maps the same file. Thus the file holds the branches of all the programs of the cases.

`test.py` writes the file of the hits only before the cases run. During the cases, each write goes through the mapping of `c23_branches_keep`.
A probe writes into the mapping, after the constructor of its file. A host of wasm modules gives each chunk to `c23_branches_keep`.

## A C++ file

A C++ file can include a probed header, for example a C++ library of a third party that includes a header of the project.
On a native target, the constructor of the probes and `branches.h` are only for C: `__cplusplus` leaves them out. Thus the probes of a C++ file keep their bytes in its memory.
So on a native target, a branch that only a C++ file reaches does not reach the file of the hits. The report gives it as not reached.

The probes declare their bytes with the keyword `_Atomic`, which clang reads in C++ as an extension.
Thus such a C++ file compiles with clang, with no `-pedantic-errors`.

## A wasm module

In a wasm module, the probes cannot map a file or read the environment. Thus they choose the target with `__wasm__`, which clang defines for wasm.
The tree of a wasm source comes from the command `dump` of its kind, with the flags of wasm: `tests/docs/wasm.toml.md`.

- The bytes of a file are in a chunk in the section `c23b` of the module. The chunk also tells where the bytes go in the file of the hits.
- The end of the file has no constructor and includes no header.
- The kind adds `c23b_area.c` of the tree to the module, and exports its address as the global `c23b_branches`: `.toolchain/docs/code_rewriter.py.md`, *The area*.

At the end of each instance, a host of the module gives each chunk to `c23_branches_keep`: `.toolchain/docs/branches.h.md`, *A host of wasm modules*.
A module holds only the chunks of its own files, so its memory grows only with its own branches.

## Macros

- An end of a condition in a macro with no arguments, such as `UINT32_MAX`, gets its probe after the name of the macro.
- If a condition starts or ends in a call of a macro, its probe starts or ends at the edge of the full call. This is also true for an argument, such as `y` in `x == SAME(y)`.
- If a condition holds only a part of a call, it cannot get a probe. An example is `x == y` in `x == PICK(y) + 1`, with `#define PICK(c) c ? 0 : 1`. The report writes it as not measured, at the name of the call.
- A function whose body a `#define` of its own file writes, such as `MAKE(x) { ... }`, gets one probe after the `{` of the `#define`.
  The probe is `c23b_hit_(<first> + __COUNTER__ - c23b_count)`, and the line of the first call of the macro starts with `enum { c23b_count = __COUNTER__ + 1 };`.
  So each call of the macro gets its own row, at the call, in the order of the calls. clang names `__COUNTER__` a C2y extension, so a `_Pragma` before the `enum` turns off that warning.
- The branches of a body that a `#define` writes get no probe.
- A function whose body a macro of another file writes gets no probe, and neither do the branches of its body. The report writes it as not measured, at the call of the macro.
  clang writes an offset only when it differs from the last one, so a place in a macro can lack the offset of its call. Then the report writes it at the first byte of the file.

## The report

`report_branches` reads the file of the hits. A branch is reached if its byte is 1.
First it writes `<path>:<line>:<column>: the build decides this condition, so it has no probe` for each such condition.

Then it writes `branches: conditions with no probe, because the build decides them: <number>`, if there is one. These lines are not faults.
Then it writes `branches: files that only a different target compiles, and this run does not measure: <path>, <path>`, if there is one.
It writes `branches: files of a different language, whose branches this run does not count: <number>`, also for a file that an exemption excuses.
Then it writes `branches: branches left out, because the shipped build turns their cut off: <number>`, if there is one: `.toolchain/docs/fault_switches.py.md`.
Such a branch is not in the count of the branches, unless a case reaches it.

Then it writes these lines, in the order of the files, the lines and the columns:

- `<path>:<line>:<column>: no case makes this condition true`
- `<path>:<line>:<column>: no case makes this condition false`
- `<path>:<line>:<column>: no case reaches this case`
- `<path>:<line>:<column>: no case calls this function`
- `<path>:<line>:<column>: this condition is in a macro, and is not measured`, or `this case`, or `this function`
- `<path>: this file has a condition and no probe`
- the faults of the exceptions: `.toolchain/docs/project.toml.md`, *Exceptions*.

Then it writes `branches: <branches> branches, <reached> reached`. If exemptions excuse some of them, `, <exempt> exempt` follows.
If a branch is not reached, or a branch is not measured, it stops: `branches not reached: <number>; branches not measured: <number>`. With a file that has no probe, `; files with no probe: <number>` follows.

## Exemptions

`[[branch_coverage.exception]]` marks a defensive branch that stays though no test drives it. Its rule is `branches`.
Each exemption names a branch by `path`, `line`, `col` and `side`, and states a `why`.

The `side` is `true`, `false`, `function`, `case`, `macro` or `file`. The side `macro` excuses a branch in the body of a macro, which no probe measures, for example a macro of a third party.

An exemption of the side `macro` with no `line` and no `col` excuses each branch of its file that is not measured. Its `why` tells why no branch of the file needs a probe.
An exemption of the side `file` takes no `line` and no `col`. It excuses a file that has a condition and no probe. Its `why` tells what tests the file instead.

An exemption can also name a `system`. It applies, and is checked, only on that system, so a platform-only branch gets a platform-only exemption.

`report_branches` excuses an unreached branch, or a branch in a macro, that an exemption matches, and counts it as exempt, not as missed.
An exemption with a fault excuses nothing.
An exemption that matches no unreached branch is a fault, so a branch that a case reaches again loses its exemption.

An exemption with `may_reach = true` is for a branch that some runs reach and others do not, by an order outside the code. An example is the order of the callbacks of a library against the rounds.
It excuses the branch when a run does not reach it, and it is no fault when a run reaches it. Its `why` names that order.

It must still name a branch of the code, else it excuses nothing.
`.toolchain/docs/project.toml.md`, *Exceptions*, gives the keys and the faults.

## Limits

- A probe that runs before the constructor of its file keeps its branch only if the constructor runs later.
- A header can have a part that only the macros of a test turn on. If a source of `src` reads the header too, the header gets its probes there. That part then has no probe and no line in the report.
- The measure uses only the target of this machine and wasm. The files of a different system, for example `src/posix` on Windows, are measured on a machine of that system.
- A wasm module gives its branches only through a host that reads its area. If the process of the host ends before the end of an instance, the branches of that instance are lost.
- A header that two artifacts compile with different macros gets the probes of both.
- A probe holds the full text of each call that it touches. Thus an operator at an edge of a body, such as `&&` in `#define AND(a) a &&`, breaks the build of the copy. A parenthesis in a string or in a character constant of an argument does the same.

## Functions

| Function | Result |
| --- | --- |
| `byte_of(loc, end, root)` | Gives the byte of a location in its file, and the path. With `end`, the byte after the last character. It gives `macro` for an argument of a macro. |
| `stripped(node)` | Gives the node in parentheses, a cast and `!`. |
| `is_reference(kind)` | Tells if a type of a syntax tree is a reference of C++, also behind a name of the type. |
| `is_logical(node)` | Tells if a node is `&&` or `||`. |
| `child(raw, index)` | Gives a child of a node, or `None`. |
| `parents_of(top)` | Gives the parent of each node under `top`. For each call of a macro, it gives the nodes with an end in the call, and the tokens of those ends. |
| `Probing` | Finds the probes of one syntax tree. |
| `Probing.walk(node, inside, depth)` | Walks the tree. `inside` tells that the node is in the body of a function. |
| `Probing.function(node, raw, depth)` | Adds the probe of a function, traces its body with `parents_of`, and walks it. |
| `Probing.inward(begin)` | Adds the probe of a function whose body a `#define` of its own file writes, and tells if it added it: *Macros*. |
| `Probing.label(node, raw)` | Adds the probe of a `case` or a `default`. |
| `Probing.condition(node, depth)` | Adds the probe of a condition, or of each part of a test with `&&` or `||`. A condition that holds only a part of a call is not measured. |
| `Probing.fixed(node)` | Tells if the build decides a condition: each leaf is a literal, an `enum` constant or a `constexpr` variable. |
| `Probing.edge(loc, end)` | Gives the byte and the path of an end of a condition, as `byte_of`. An end in an argument of a macro goes to the name of the call. |
| `Probing.partial(node)` | Tells if a condition leaves out a node of a call that it touches. A node that holds the condition does not count if its tokens in the call are all in the condition. |
| `Probing.called(path, at)` | Gives the end of the call of a macro whose name ends at `at`, or `at` if no parenthesis follows. |
| `Probing.add(path, key, edit)` | Keeps one probe of a file. |
| `Probing.skip(loc, kind)` | Keeps a branch that cannot get a probe. |
| `cut_files_of(config, root)` | Gives the files of `[branch_coverage] cuts`, and stops if one is not there. |
| `mark_cuts(rows, edits, left)` | Adds to each row of `probed_text` its sides that `left_out` of `fault_switches.py` gives. The rows have the order of `probed_text`, with the rows of the macros last. |
| `unreached_of(probes, hits)` | Gives the branches that no case reaches, each branch, and the number of the branches that the report leaves out because of a cut. |
| `walked(root, path, tree, cut_files)` | Gives the probes of the syntax tree of one file and of its headers. |
| `probed_text(text, path, edits, prefix, part, outer)` | Gives a file with its probes and its layer `outer`, and the line and column of each probe. `part` gives the first byte and the number of bytes of the file in the file of the hits. The chunk of a wasm module holds them too. |
| `gathered(found, probings, only)` | Adds the probes, the gaps and the decided conditions of syntax trees to `found`. With `only`, it adds those of these files. |
| `headers_probed(config, values, found, cut_files)` | Adds the probes of the headers that only test sources read. It gives the rows of the files that have none: *A file with no probe*. |
| `gets_probes(config, path, named, claimed)` | Tells if a file gets probes: each file with no `named`, else only a file of a part of `named`. With `claimed`, the file must also pass that function. |
| `measured_some(groups, files, left)` | Stops a run of groups that measures no file. `left` holds the files that need more groups. |
| `absent_of(left)` | Gives the names of these groups, as 1 text. |
| `said_groups(groups, files, left, unmeasured)` | Writes the reason of `--unmeasured`, the count of the measured files, and of the files that need more groups. |
| `probed(config, values, named)` | Writes the copies with the probes and the layers, as *The steps* tells. It gives the probes and the branches that are not measured. `named` holds the parts of `--part`, and `claimed` is the function of `--group`. |
| `written(root, where, edits, skips, outers, decided)` | Copies `src` and `include` with `code_rewriter.copy_area`, and writes the probes and the layer of each file. `outers` gives the layer of each file. `decided` gives the conditions that a build decides, and those with no probe go to the report. A source with a layer and no probes gets its layer with `layered` of `failing_calls.py`. |
| `parts(rows)` | Gives the first byte and the number of bytes of each file in the file of the hits, and the size of that file. `rows` gives the probes of each file. |
| `bits_of(probes, hits)` | Gives the bits of each file, from its part of the file `hits`. |
| `inward(text, rows, pieces, edits, prefix)` | Adds the `enum` of the count and the probe of each `#define` that writes a body, and a row for each call: *Macros*. |
| `matched(entry, system, name, line, col, said)` | Tells if the exemption `entry` names this branch on this system. |
| `excused(listed, system, name, line, col, said)` | Tells if an exemption of `listed` matches this unreached branch on this system, and counts the match: *Exemptions*. |
| `said_first(gaps, named)` | Writes the first lines of the report: the measured parts, the decided conditions, and `tell` of `unmeasured_files.py`. |
| `report_branches(probes, gaps, hits, excepted, system, named)` | Writes the report, as *The report* tells. `excepted` holds the exemptions, and `system` is the system of the build. With `named`, it first names the measured parts. |
| `sided(side, said)` | Tells if a branch matches the `side` of an exemption. The side `macro` matches each branch in a macro, and the side `file` matches a file with no probe. |
