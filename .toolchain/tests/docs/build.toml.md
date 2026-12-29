# .toolchain/tests/cases/build.toml

The group `build` checks `.toolchain/tools/build.py`, and the parts of `.toolchain/tools/shared.py` that the tools share.
6 rule cases check the logic of the tools with generated inputs, and with no zig. The last case, on the modules of the tools, is a rule case too.
The other cases run `build.py` or `test.py` on a project in `.toolchain/tests/data/build`, with the output in `{case}/out`.
They keep 1 end-to-end build for each path that only zig shows, and 1 second build of a changed project.
The cases of the options, of the report and of the files of a project run a short Python program that calls `shared`.

## The rule cases

Each rule case runs `.toolchain/tests/data/build/rules.py` with the root, the file of the seeds, the name of a rule and `{case}`. The name `again` runs `rule_graph.py` with its table `again`.
`rules.py` reads 1 input for each row from its input: `kept`, or the name of a cut.
A cut replaces an exact text of `build.py` or `shared.py` in memory, and runs the changed code.
If the text is not there exactly 1 time, the row writes `the cut <mode> finds no text of <tool> to change`.
`rules.py` runs `kept` 1 time, and gives its lines to each row with the input `kept`.
In a world of `test --break`, it writes the lines of `kept` into a file beside the file of the seeds, with a key of the tools, the rules and the seeds. The other worlds of the same run read that file, and do not run `kept` again. This is so only when `kept` is the first answer of the world. Thus the run as written in each round, its copies, the reverse order, and a `kept` after a cut still run `kept`.

`.toolchain/tests/data/build/rule_base.py` holds the parts that each rule shares.
It holds the xorshift generator, the load of the tools with a cut, a fake zig, and the report.
The fake zig records each command, and writes each output of the graph with the bytes `made <path>`.
The tools run in the process, with a fixed free memory of 6 GiB and no host of macOS.
Each exception of the tools is a fault of its input, so no row stops or waits.

Each rule writes `seed <n>: <rule>: <fault>` for each fault, and `<rule>: 8 seeds, <k> fail`.
It writes `the reach of <kind>: <n>` for each kind of input, and the faults of its forced inputs. It also writes the line `inputs:`.
A forced input is a fixed seed that gives 1 kind, so each kind runs on each machine.
It writes `the forced inputs of <rule>: <n>, <k> fail`.
A row with a cut of the values, the refusals, the graph or the deliverable runs only the inputs that the cut can change.
Thus the false rows of `--break` stay fast. A row with a cut of the steps runs each input.

`.toolchain/tests/data/build/rule_front.py` makes a project for `build.py` from a seed, and gives the model of its graph.
A project has 1 to 3 artifacts of the kinds `file`, `cc` and `hid`, the file `gen.h` that a step makes, and parts or no parts.
The kind `hid` has steps with `{flags}` and no `{inputs}`.
`rule_front.py` also makes 1 fault of a project for each input of the rule of the refusals.

| Rule | File | Its inputs |
| --- | --- | --- |
| the values | `rule_values.py` | Values, jobs, the cache of zig, the SDK of macOS, texts with variables, files of config, tags and the macros of paths. |
| the steps | `rule_steps.py` | Kinds with the steps `copy`, `rename`, `section`, `contains`, `cwd` and `run`, which `build_one` does, and counts for `leb`. |
| the refusals | `rule_refusals.py` | A fault of a project or of a run. The rule checks the text of the stop, and that no stage after the fault writes a file. |
| the graph | `rule_graph.py` | Builds of a project, of its tests and of the same project 3 times. It checks the graph, the commands of zig, the moves and the specs. |
| the deliverable | `rule_deliver.py` | Deliverables, zips and their proof, joins of the zips of the targets, and files that hold a path of the machine. |

The second build of a project of `again` runs with fewer jobs. No spec changes, and each spec keeps its time.
The third build runs with `--set word=two`, and each spec of an artifact changes.

### the values

The rule case of the values has a row for each cut of `rule_values.py`.

| Cut | Tool | Row |
| --- | --- | --- |
| `no-variable-check` | `shared.py` | a variable that has no value stops the build |
| `no-config` | `shared.py` | the files of .toolchain/config merge into the config |
| `no-debug-folder` | `shared.py` | the output folder is --out or build, and a build for debugging writes into the folder of the target with -debug |
| `no-sanitize-folder` | `shared.py` | a build with sanitizers writes into the folder of the target with -sanitize |
| `no-toolchain` | `shared.py` | the variable toolchain names the toolchain of the tools |
| `no-debug-values` | `shared.py` | a build for debugging takes the values of [debug] |
| `no-set` | `shared.py` | --set gives a variable its value |
| `jobs-floor` | `shared.py` | a run with no free memory runs 1 job |
| `jobs-free` | `shared.py` | the free memory divides the jobs, and jobs is the most |
| `jobs-memory` | `shared.py` | a job_memory that is not a count of bytes above 0 is refused |
| `cache-whole` | `build.py` | the cache of zig is a whole path, with each .. of the path resolved |
| `cache-disk` | `build.py` | the path of the cache of zig comes from its text only, so a process that makes the folder at that time does not change it |
| `sdk-host` | `shared.py` | the SDK of macOS on a host that is not a Mac is refused |
| `sdk-start` | `shared.py` | an xcrun that does not start is refused |
| `sdk-path` | `shared.py` | an xcrun that fails or gives no path is refused, and the path of xcrun is the SDK |
| `no-unset` | `shared.py` | a variable with no value gives the reason of the variable |
| `no-splice` | `shared.py` | a list variable as an item gives its items |
| `no-list-check` | `shared.py` | a list variable inside a text is refused, and with a separator it joins |
| `no-recurse` | `shared.py` | a variable in the value of a variable expands too |
| `no-subfolders` | `shared.py` | a file in a folder of .toolchain/config merges too |
| `no-list-join` | `shared.py` | a list of tables in 2 files joins |
| `no-clash` | `shared.py` | a key in 2 files of config is refused |
| `no-local` | `shared.py` | a local file of config other than the file of the machine is refused |
| `no-targets` | `shared.py` | a project with no targets is refused |
| `no-unknown-target` | `shared.py` | a target in [project] targets that the toolchain does not have is refused |
| `no-twice-target` | `shared.py` | a target 2 times in [project] targets is refused |
| `tag-form` | `shared.py` | a tag that is not the tag of a release is refused |
| `tag-part` | `shared.py` | the tag of a part names the part, and the tag of the project names no part |
| `no-defaults` | `build.py` | a module gets the defaults of [module] |
| `no-variants` | `build.py` | a variant of a module is a module too |
| `path-folder` | `build.py` | the path of a library starts from its folder |
| `path-name` | `build.py` | the macro of a library with a dash in its name has an underscore in place of the dash |

### the steps

The rule case of the steps has a row for each cut of `rule_steps.py`.

| Cut | Tool | Row |
| --- | --- | --- |
| `no-contains` | `build.py` | a step with contains stops the build when the output does not hold the text |
| `no-section` | `build.py` | a step with section adds the section with its name and its leb128 size |
| `no-unstamped` | `build.py` | an unstamped artifact gets no section |
| `leb-short` | `build.py` | a count under 128 takes 1 byte of leb128, and a count of 128 or more takes more |
| `no-copy` | `build.py` | a step with copy copies the file |
| `no-rename` | `build.py` | a step with rename renames the work file to the output |
| `no-wrote` | `build.py` | steps that write no output stop the build |
| `no-cwd` | `build.py` | a step that runs in a folder that is not there stops the build |
| `cwd-paths` | `build.py` | a step runs in the root, or in its folder with whole paths of its files |
| `no-known` | `build.py` | a step with a key that a step does not have is refused, and a valid step is taken |

### the refusals

The rule case of the refusals has a row for each cut of `rule_refusals.py`.

| Cut | Tool | Row |
| --- | --- | --- |
| `no-target-check` | `build.py` | a target that the toolchain does not have is refused |
| `no-zig-check` | `build.py` | a zig that is not fetched is refused |
| `no-builtin` | `shared.py` | a built-in variable in [variables] is refused |
| `no-set-check` | `shared.py` | a --set of a variable that [variables] does not have is refused |
| `jobs-zero` | `shared.py` | a count of jobs of 0 is refused |
| `jobs-digit` | `shared.py` | a count of jobs that is not a whole number is refused |
| `no-memory-check` | `shared.py` | a job_memory of 0 is refused |
| `no-tool-check` | `build.py` | a tool that is not there is refused |
| `no-part-key` | `build.py` | a part that states no name, folder, uses or third_party is refused |
| `no-part-known` | `build.py` | a key that a part does not have is refused |
| `no-part-name` | `build.py` | a part that the project does not have, in --part or in uses, is refused |
| `no-part-stated` | `build.py` | an artifact or a table of [compose] with no part, in a project with parts, is refused |
| `no-part-known-of` | `build.py` | an artifact of a part that [parts] does not have is refused |
| `no-cycle` | `build.py` | parts that use each other are refused |
| `no-tag-project` | `build.py` | the tag of the project in a project with parts is refused |
| `no-sources-check` | `build.py` | sources that match no file are refused |
| `no-link-check` | `build.py` | a link that is not there is refused |
| `no-reads-check` | `build.py` | an input that no artifact before it makes is refused |
| `no-shadow` | `build.py` | an input with the name of a file in the folder of a source is refused |
| `no-twice` | `build.py` | 2 inputs with the same name are refused |
| `case-twice` | `build.py` | 2 inputs whose names differ only in case are refused on each host |
| `no-forced` | `build.py` | a made header of -include or -imacros, in each form, is refused for a kind with a step that hides it |
| `forced-short` | `build.py` | a made header of a flag joined to its name is refused |
| `forced-long` | `build.py` | a made header of --include or --imacros, apart or with =, is refused |
| `no-kind-flags` | `build.py` | a made header of -include or -imacros in the flags of the kind is refused |
| `no-clash` | `build.py` | 2 artifacts that make the same file are refused |
| `clash-tests` | `build.py` | 2 test artifacts of 2 parts that make the same file are refused |
| `no-leave-check` | `build.py` | a --leave of a file that the deliverable does not hold is refused |
| `no-license-check` | `build.py` | a folder of third_party with no licence is refused |

### the graph

The rule cases of the graph have a row for each cut of `rule_graph.py`, in 2 tables that run at the same time.
The table `graph` builds 3 projects and the tests of 1 project for each seed. The table `again` builds 1 project 3 times for each seed.
The rows of `no-self`, `spec-always`, `spec-jobs`, `spec-values` and `graph-always` are in the table `again`.

| Cut | Tool | Row |
| --- | --- | --- |
| `tests-built` | `build.py` | a build skips the test artifacts |
| `no-rank` | `build.py` | a build makes each part after the parts that it uses |
| `no-needed` | `build.py` | a build of a part makes the parts that it uses, and their uses |
| `no-part-filter` | `build.py` | a build of a part makes no other part |
| `no-made-link` | `build.py` | an artifact waits for the artifact that it links |
| `inputs-not-folder` | `build.py` | a made input is a folder of the step |
| `sources-as-files` | `build.py` | the step of an artifact takes its sources as inputs, and not as arguments |
| `no-deps` | `build.py` | each compile writes its file of deps, so a changed header builds the artifact again |
| `object-plain` | `build.py` | 2 sources with 1 name give 2 objects, each with the number of its source |
| `defines-all` | `build.py` | a compile gets only the defines that its source uses, when the artifact has no made inputs |
| `work-by-name` | `build.py` | 2 artifacts with 1 name and 2 outputs each have their own spec |
| `no-jobs-flag` | `build.py` | zig build gets the count of jobs |
| `no-stage` | `build.py` | a build with staged outputs installs them into the stage |
| `no-move` | `build.py` | a build with staged outputs moves them into place after zig build |
| `no-target-values` | `build.py` | an artifact for a different target takes the values of its target |
| `no-made-source` | `build.py` | a source in the output folder is a made file, and not a file of the root |
| `no-unlinked` | `build.py` | a test artifact with a link that is not there compiles, and is not linked |
| `no-runtime` | `build.py` | an artifact of Windows takes its runtime files as inputs |
| `forced-prefix` | `build.py` | a flag --include-directory= adds only a folder, and a kind with a step that hides the inputs is taken |
| `clash-parts` | `build.py` | 2 shipped artifacts of 2 parts can make the same file |
| `no-self` | `build.py` | a second build keeps an input that is in the folder of a made source |
| `spec-always` | `build.py` | an unchanged spec keeps its file and its time |
| `spec-jobs` | `build.py` | a change of the free memory changes no spec |
| `spec-values` | `build.py` | a change of a value of a step changes its spec |
| `graph-always` | `build.py` | an unchanged graph keeps its file and its time |
| `wait-all` | `build.py` | 2 artifacts that do not wait for each other have no edge between them |
| `spec-unstamped` | `build.py` | the spec of an artifact states if it is unstamped |
| `spec-unset` | `build.py` | the spec of an artifact holds the reason of each variable with no value |
| `hides-always` | `build.py` | a made header of -include builds when each step of the kind has {inputs} |
| `stage-twice` | `build.py` | 2 shipped artifacts that make the same file move it into its place one time, with staged outputs |
| `stage-text` | `build.py` | 2 shipped artifacts whose outputs differ in text, and not in place, move the file one time |

### the deliverable

The rule case of the deliverable has a row for each cut of `rule_deliver.py`.

| Cut | Tool | Row |
| --- | --- | --- |
| `no-leave` | `build.py` | a file that --leave names is not in the deliverable |
| `no-proof-link` | `build.py` | the proof links the files of [package] link |
| `no-proof-include` | `build.py` | the proof includes the folders of [package] include |
| `no-proof-subs` | `build.py` | the proof includes each folder in the include folder of the deliverable |
| `compose-into` | `build.py` | the headers of a table go into the folder into |
| `compose-from` | `build.py` | the headers of a table start from its folder from |
| `no-readme` | `build.py` | the readme of a part is in its deliverable |
| `part-third-party` | `build.py` | the deliverable of a part holds the licences of its own third_party |
| `no-views` | `build.py` | a project with parts has a deliverable for each part |
| `part-view-artifacts` | `build.py` | the deliverable of a part holds only the artifacts of that part |
| `no-mode` | `build.py` | each file of a deliverable keeps its mode, also in the zip |
| `no-beside` | `build.py` | the files of beside are next to the output |
| `no-leak` | `build.py` | a deliverable that holds a path of its machine is refused, and a clean one is taken |
| `leak-build` | `build.py` | a deliverable that holds the build folder is refused |
| `join-folder` | `build.py` | a join makes one zip with a folder for each target |
| `join-mode` | `build.py` | a join keeps the mode of each file |
| `join-missing` | `build.py` | a join with the zip of a target missing is refused |
| `join-every` | `build.py` | a join with no part joins nothing |

## The other cases

| Project | Content |
| --- | --- |
| `built` | The library `greet`, the program `greeter`, the archive `greet_static` (with the flag `-DGREETING`), the program `greeter_static` that links it, and the artifact `stamped`, with its variant `plain`. |
| `archived` | The archive `one`. |
| `started` | The program `sizer`, which calls `stat`. |
| `rebuilt` | The programs `show` and `kept`, and the artifact `word.txt` of the kind `file`. `show` includes `src/value.h`, embeds `word.txt`, and writes `<VALUE> <word>`. |
| `runtime` | The library `small` of the kind `library`, the same library `bare` of the kind `bare_library`, which adds no `runtime`, the library `checked`, and the program `checker`, which links `checked`. `tools/inspect.py` builds the project that its last argument names, for `x86_64-windows-gnu`, and gives the size and the imports of one library. |

In `built`, `greet` gets its greeting from `defines`.
`greeter` includes `.toolchain/tests/data/build/built/include/greet.h`, links `greet`, and has `greet` beside it in its folder.
`greeter` also compiles `.toolchain/tests/data/build/built/src/<system>/system.c`, and writes `hello from a library, on <system>`.
The case `greeter` of `built` runs `greeter`. Its false variant runs a copy of `greeter` without the library.

The proof source includes `.toolchain/tests/data/build/built/include/greet.h` and `.toolchain/tests/data/build/built/include/sub/extra.h`.
So the proof reads a header from a sub-folder of `include`.
The proof also calls `outside`, which only `.toolchain/tests/data/build/built/tests/package/outside.c` gives.
The package does not hold that file, and `[package] link` names it through the variable `outside`.
`build --pack` builds no test artifact, thus the project has no archive outside the package.
zig compiles a source in the list of links, thus the file does the work of an archive of a different project.

The proof finds the declaration of `outside` in `.toolchain/tests/data/build/built/tests/package/include/outside.h`.
The package does not hold that header either, and `[package] include` names its folder through the variable `outside_include`.

The kind `stamped` copies `.toolchain/tests/data/build/built/src/note.txt` to a work file, renames the work file to the output, and adds the section `said`.
Then it checks that the output contains `{said}`. The default of `said` is `written`, a word of `note.txt`.
The section holds the items of `manifest` with commas between them: `first,second`.
The variant `plain` is unstamped.

The case of an archive copies `archived` into `{case}/proj`, and builds it there.
The caches of zig stay in the template. With a new cache, zig builds its build runner again, which takes more than a minute.
The cases of a release build for a named target: the archive for Windows, and the program for Linux.
Thus each machine checks a file that holds a path of its machine without the fix.

| Case | Claim | False variant |
| --- | --- | --- |
| a program linked with a library | `test` on `built` passes the cases `greeter` and `greeter_static`: the archive and its flag work. | `test --break`. |
| a package in a zip | `build --pack` writes the path of the zip, and the names of the files in it. The proof builds with the nested header `include/sub/extra.h`. `greeter_static` has `test = true`, thus no name of the zip starts with `greeter_static/`. | `--leave LICENSES/AGPL-3.0-only.txt`: no line is `LICENSES/AGPL-3.0-only.txt`, and the proof still runs. |
| an option with a value | `shared.arguments('--commits')` gets `--commits a..b`, and the program writes `a..b`. | No `--commits`, thus the program writes `None`. |
| a report with faults | `shared.report` gets two faults. It writes them and `faults: 2`, and the status is 1. | No fault. |
| a report with no fault | `shared.report` gets no fault, 12 and `commits`. It writes `no fault in 12 commits`, and the status is 0. | One fault. |
| the files of a project, walked | `shared.repository` writes `False` for `{case}/w`. `shared.ours` gives `{case}/w/a.txt` and `{case}/w/src/build/e.txt`. It leaves out `tests`, the folder `build` at the root and `__pycache__`. | `{case}/w/src/b.txt` is also there. |
| the files of a project, from git | The program makes `{case}/g` a repository of git, and `shared.repository` writes `True`. `shared.ours` gives `a.txt` and `.gitignore`, but not `tests` or a file that git ignores. | `{case}/g/src/b.txt` is also there. |
| a zig that runs in another folder writes no cache of zig there | `cache_cwd.py` runs `build.prepared` on mc23t, then `zig build-obj` in `{case}/other`. The compile ends with 0, and `{case}/other` holds no cache of zig. | `relative`: the local cache is `build/zig-cache/local`, its path from the root, as before. The compile writes it in `{case}/other`. |
| a program of a release holds no path of its machine | `build --pack --target x86_64-linux-gnu` on `started` writes its zip, thus `sizer` holds no folder of the machine. `sizer` links objects that zig builds for glibc, with their debug information. Without `-s`, `sizer` keeps it. | `--debug`: the debug information of `sizer` holds the folder of the project, thus `pack` stops. |
| a library of x86_64-windows-gnu links no compiler_rt, and takes its moves and its fills from Windows | `inspect.py` writes `small.dll: under 16 KB`, `KERNEL32.dll: RtlMoveMemory` and `KERNEL32.dll: RtlFillMemory`. | `bare.dll`, which links compiler_rt and imports neither: `16 KB or more`. |
| a library moves, fills, compares and counts each byte, and touches no byte outside its buffers | `test` on `runtime` builds for the target of the machine, and the case `checker` writes `bad 0`: `checker: 1 cases: 1 as written`. | `--break`: `checker` gets the argument `wrong`, and writes `bad 1`. |
| a program or a library that writes past a local buffer stops before it returns | `smash.py stack` builds `runtime` for the target of the machine. `smasher` writes 64 bytes into a buffer of 16 bytes of its own frame, and then into the frame of `smash` of `smashed`, a shared library. The guard of the stack stops each: `the program stops before it returns` and `the library stops before it returns`. On Windows the status must be 0xC0000602, the status of `RaiseFailFastException`. | 8 bytes, which fit: `the program returns`. |
| each run of a program of Windows fills its guard of the stack from the system | `smash.py guard` runs `guarded` 2 times, and each run writes its `__stack_chk_guard`: `2 runs of guarded have 2 guards`. | `bare_guarded`, which links no `windows_guard.c` and keeps the constant guard of zig: `1 guards`. |
| a clean build compiles a source that includes a header that only a step makes | `graph/cut`: `show` has `inputs = ["{out}/cut.h"]`, and `src/show.c` has `#include "cut.h"`. The artifact `cut.h` copies `data/cut.h`, so the header is only in `{out}`. The program writes `cut`. | `graph/cut_old`: the kind gives `--embed-dir={out}` in place of `{inputs}`, as `{inputs}` was. The compile does not find `cut.h`, and the build stops. |
| a second build makes again the program whose header and input changed, and keeps the other program | `again.py` builds a copy of `rebuilt`. It writes `#define VALUE 2` to `src/value.h` and `two` to `word.txt`, and builds again. `kept` keeps its time and its bytes: `kept is kept`. `show` writes `2 two`. | No change, thus `show` writes `1 one`. |
| a kind with always = true writes its shared result again after a build with a different output folder | `outside.py` builds a project whose step writes the level of the optimizer into a file outside `{out}`: a release build with the folder `one`, a debug build with `two`, and the first build again. The shared file ends as `-O2`. | `plain`: the kind has no `always`, so zig does not run the step again, and the shared file ends as `-O0`. |
| a step that reads the output of a kind with always = true through inputs gets the new output | `outside.py` builds with the word `a`, and then with `b`. A second artifact reads the output of the kind through `{inputs}`, and gets `a`, then `b`. | `still`: the word stays `a`. |
| a kind whose always is not true or false | The build stops: `the kind shared states always = 'false', and it must be true or false`. | `always`: the value is `true`. |
| an archive built outside the root holds no path of its machine | With the output folder and the cache of zig outside the project, `--pack` of the copy of `archived` for `x86_64-windows-gnu` writes its zip. Thus `one.a` holds no folder of the machine. Without `-fstrip`, each object of `one.a` holds its own path. | `--debug`: the debug data holds the folder of the project, thus `pack` stops. |
| the default of float joins no product and no sum | `build.py` builds `mad` of `.toolchain/tests/data/build/contract`. Its function `add_product` gives `a * b + c`, with the target feature `fma` on x86_64. Thus on x86_64, the 2 cases need a processor with FMA, as each runner of CI has. `mad` writes `separate`: the result is the product, rounded, plus `c`. | The artifact has the flag `-ffp-contract=on`. |
| the flags of an artifact override float | The same build, with `--set override=-ffp-contract=on`. `{flags}` comes after `{float}`, thus `mad` writes `fused`: 1 fused multiply-add. | The artifact has no flag of its own. |

`.toolchain/docs/build.py.md` gives the limits of these cases.

## The modules of the tools

The last case is a rule case and a table: `.toolchain/tests/data/build/modules.py <root> <seeds> <case>`. Each line of its input is a mode, and each row runs 1 mode.
For each seed, it makes 6 folders of tools with xorshift: `build.py` and 2 to 6 other modules, each with imports of some others.
Each of them is in the folder of the tools, or in the package `p0`, `p0.p1` or `p2`. A package can have an `__init__.py`, which imports modules too.
An import is `import <module>`, `from <module> import x` or `from <package> import <module>`, at the top or inside a function. Each module also imports a module of the library and a module that is not there.

For each seed, it also makes a kind with steps, in 3 forms. In the first, the artifact links nothing, and `build_one` does `steps`. In the second, a link is missing, and `build_one` does `unlinked`.
In the third, `{sources}` holds a script that imports `h1`, and a step names `{sources}`. Thus the script is an input already, and its imports must be inputs too. `{sources}` also holds `out/gen.py`, which imports `outmod` in `{out}`, and `outmod` must not be an input.
The arguments of `steps` name scripts, files of the tools and files in the folder of `cwd`. They also use lists, a list with a separator, files in `{out}`, files that are not there, and unset variables.
A variable can hold a path with a variable, an unset variable, or itself.
The first 2 steps name each form of argument once, without and with `cwd`.
A last step has a program with an unset variable, then a script. The script is an input, since `named_files` drops the program and not the first filled item.
Another step has only `{tool}`, a list variable of the program and a script. The script is an input, since `named_files` drops only the first item of the program.
Each module `m<n>.py` with an odd `<n>` starts with a byte order mark.
A named script `s<n>.py` imports some of 4 modules `h0` to `h3` next to it, at the top or inside a function, and these modules import some of the others.

The rule `the modules`: `reached_modules`, run with that file and that folder, gives `build.py` and each module that `build.py` reaches through imports, and no other.
The rule `the step of an artifact`: for each form, the step of `build.py --one` takes the real `build.py` as an argument of the kind `file`, and each other module of `own_modules` as an input.
Its other inputs are the files that an argument of a step that `build_one` does names, after the program, and no file in `{out}`.
Each module that a named `.py` file reaches through imports, from the folder of that file, is an input too. A stop of the step is a fault of the seed.

It writes `seed <n>: the modules: <fault>` and `seed <n>: the step of an artifact: <fault>` for each fault. Then it writes `the reach of <kind>: <n>` for each kind, and the 2 counts of faults. It also writes the line `inputs:`.
The reach of `from`, `nested`, `depth` and `bom` is the count of modules that the cut of the row takes away from the model. The reach of `tools` is the count of modules of the tools but `build.py`.
The reach of `scripts` and `script-imports` is the count of distinct files and modules that the steps must take. The other kinds count the arguments of their form, `unlinked` counts the seeds, `sourced` counts the modules that the source reaches, and `out-imports`, `program` and `listed` count the seeds.
The input of each row is `kept`. Its false input cuts 1 part of `build.py`.
In the row of `kept`, `modules.py` writes `the cut <mode> finds no text of build.py to change` for each cut whose text is gone, and the rows claim that line is not there. The same holds for the cut of a false row.
The output of a row is the same for the same text of `build.py`, so `modules.py` computes it 1 time for each text.

| Mode of the false input | Cut |
| --- | --- |
| `no-from` | `own_modules` does not follow `from <module> import`. |
| `no-depth` | `own_modules` follows only the imports of `build.py`. |
| `no-packed` | `own_modules` takes `from a import b` for the module `a` only. |
| `no-dotted` | `own_modules` looks for the last word of a name next to the first file. |
| `no-package` | `own_modules` takes no `__init__.py`. |
| `no-base` | `own_modules` looks for each module in the folder of the first file. |
| `top-only` | `own_modules` reads only the top statements of a module, not the body of a function. |
| `text-read` | `own_modules` reads each module as text. A module that starts with a byte order mark does not parse, and its imports are lost. |
| `text-tool` | The step takes `build.py` as text, so zig does not hash its bytes. |
| `no-inputs` | The step takes no other module as an input. |
| `no-scripts` | The step takes no file that a step of the kind names. |
| `with-out` | The step also takes the files in `{out}` that a step of the kind names. |
| `no-script-imports` | The step takes no module that a named script imports. |
| `steps-only` | The step reads `steps` also when a link is missing. |
| `no-cwd` | A relative argument names a file from the root, not from the folder of `cwd`. |
| `no-flat` | A list variable names no file. |
| `no-unset` | `filled` does not check for an unset variable. |
| `no-recurse` | `filled` does not check the variables in the value of a variable. |
| `no-seen` | `filled` does not stop at a variable that holds itself. |
| `walk-out` | The step also takes a module in `{out}` that a named script imports. |
| `given-unwalked` | `named_files` drops a named file that is an input already, so nobody reads its imports. |
| `program-first` | `named_files` fills the items, then drops the first one. An unset variable of the program drops the script after it. |
| `program-dropped` | `named_files` drops the whole first item before it fills it. A list variable of the program loses its script. |

## The refusals

`refusals.toml.md` describes the program of this table.

| Case | Claim | False variant |
| --- | --- | --- |
| a join on a machine of no target | `build --join` stops: `no target runs here: name one`. | The machine runs a target. |
| a build on a machine of no target | The text names the system and the processor. | The machine runs a target. |
| a sanitizer for another target | `--sanitize builds for x86_64-linux-gnu on a machine of x86_64-linux-gnu only`. | The target is the one of the sanitizer. |
| a sanitizer with no fetched LLVM | `LLVM 1.2.3 is not fetched: run fetch --llvm`. | LLVM is there. |
