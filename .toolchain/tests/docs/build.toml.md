# .toolchain/tests/cases/build.toml

The group `build` checks `.toolchain/tools/build.py`, and the parts of `.toolchain/tools/shared.py` that the tools share.
Its cases run `build.py` or `test.py` on a project in `.toolchain/tests/data/build`, with the output in `{case}/out`.
The cases of the options, of the report and of the files of a project run a short Python program that calls `shared`.

| Project | Content |
| --- | --- |
| `built` | The library `greet`, the program `greeter`, the archive `greet_static` (with the flag `-DGREETING`), the program `greeter_static` that links it, and the artifact `stamped`, with its variant `plain`. |
| `copy` | The artifact `copy.txt` of the kind `file`. The variables `tool`, `source` and `linked` give its tool, its source and its link. |
| `twice` | `[variables] language`, a key that `.toolchain/toolchain.toml` also gives. |
| `builtin` | `[variables] root`, the name of a variable that the tools give. |
| `sdk` | The artifact `noted`, whose step writes `{macos_sdk}`. Its cases replace the system of the host and `xcrun` in a short Python program, so they run on each machine. |
| `unknown` | An artifact with the name `{named}`. The variable `named` is `{nothing}`, which has no value. |
| `listed` | An artifact with the name `{named}`. The variable `named` is `{language}`, a list in a text. |
| `targeted` | The artifact `near-{target}.txt`, and its variant `far-{target}.txt` with the target `nowhere`. The project adds `nowhere`, whose `runs_on` is empty. |
| `untargeted` | The same artifact and variant, but the variant has no `target`. |
| `module` | The modules `mod`, `two` and its variant `three`, over the defaults of `[module]`, and the program `pathcheck` that reads their `*_PATH` macros. |
| `config` | The artifact `thing`, stated in a file of `.toolchain/config` and not in `project.toml`. |
| `joined` | The artifact `alpha` in `project.toml`, and the artifact `beta` in `more.toml` of `.toolchain/config`. |
| `clash` | `[variables] word` in `one.toml` and in `two.toml` of `.toolchain/config`. |
| `same_file` | The parts `alpha` and `beta`, and 6 artifacts of the kind `file`: `same.txt` and `{second}` of `alpha`; `shared.txt` of each part; and the test artifacts `{probe}` of `alpha` and `probe.txt` of `beta`. By default, `second` is `same.txt` and `probe` is `probe_alpha.txt`. |
| `leaky` | The artifact `stamped`, whose section holds `[variables] stamp`. `stamp` is `{root}`: the folder of the project. |
| `archived` | The archive `one`. |
| `started` | The program `sizer`, which calls `stat`. |
| `placed` | The program `placed`, whose kind compiles `src/main.c` with the folder `include`, and `side.c` by its bare name, in the folder `{side}`. `side` is `side`, the folder that holds `side.c`. |
| `composed` | No artifact, and the table `[compose.base]`, whose `from` is the variable `place`. `place` is `kept`, the folder that holds `include/kept.h`. |
| `family` | The parts `alpha`, `beta` and `gamma`, each with one artifact `<part>.txt` of the kind `file`. `beta` uses `alpha`, and `gamma` uses `beta`. |
| `ordered` | The parts `alpha` and `zeta`, in `alpha.toml` and `zeta.toml` of `.toolchain/config`. `alpha.txt` links `zeta.txt`, and `alpha` uses `zeta`. |
| `unordered` | The same parts, but `alpha` uses no part. |
| `spliced` | The artifact `spliced.txt` of the kind `file`. Its sources are the list variable `inputs`, which holds `.toolchain/project.toml`. |
| `toolchained` | The artifact `notice.txt` of the kind `taken`, which copies `{place}/header.txt`. `[variables] place` is `{toolchain}`. `other/header.txt` holds no notice. |
| `runtime` | The library `small` of the kind `library`, the same library `bare` of the kind `bare_library`, which adds no `runtime`, the library `checked`, and the program `checker`, which links `checked`. `tools/inspect.py` builds the project that its last argument names, for `x86_64-windows-gnu`, and gives the size or the imports of one library. |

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

In `family`, `beta.txt` links `alpha.txt`, and `gamma.txt` links `beta.txt`. Thus a build of a part fails if a part of its `uses` is not built.
`[compose.alpha]` and `[compose.beta]` take `<part>.h` from `include/<part>`, into the folder of the variable `place`, which is `include`.
The `third_party` of `alpha` is `sample`, and the other parts have none. `beta` has the package proof `tests/beta/package/proof.c`, which includes `beta.h`.
The groups `alpha/alpha` and `beta/beta` each have one case. `gamma` has no group.
The cases of the checks of the parts write a project in `{case}/p` with `files`, with one part `a` and the artifact `note`.

The case of an archive of a release copies `archived` into `{case}/proj`, and builds it there, with its output folder in the root, as in a project.
The caches of zig stay in the template. With a new cache, zig builds its build runner again, which takes more than a minute.
The cases of a release build for a named target: the archive for Windows, and the program for Linux.
Thus each machine checks a file that holds a path of its machine without the fix.

| Case | Claim | False variant |
| --- | --- | --- |
| a program linked with a library | `test` on `built` passes the cases `greeter` and `greeter_static`: the archive and its flag work. | `test --break`. |
| a build skips the test artifacts | `build` on `built` writes `greet_static.a`, and does not build `greeter_static`, which has `test = true`. | `test.py` on `built`, which builds the test artifacts too. |
| a list variable as the sources | `build` on `spliced` writes `spliced.txt`: the items of `inputs` are its sources. | `--set inputs=none.txt`: no file matches the sources, thus `build` stops. |
| a variant without its section | With `--set said=first,second`, `build` stops: `plain.txt does not hold 'first,second'`. | No `--set`. |
| a build for debugging | With `--debug`, `package.txt` is in `{case}/out/{target}-debug`. | No `--debug`. |
| a package in a zip | `build --pack` writes the path of the zip, and the names of the files in it. The proof builds with the nested header `include/sub/extra.h`. `greeter_static` has `test = true`, thus no name of the zip starts with `greeter_static/`. | `--leave LICENSES/AGPL-3.0-only.txt`: no line is `LICENSES/AGPL-3.0-only.txt`, and the proof still runs. |
| a file that --leave names is not in the deliverable and not in the zip | `build --pack --leave license` writes the zip and `third_party/sample/license`, but no line `LICENSES/AGPL-3.0-only.txt`. The proof runs, because it needs no licence. | `--leave third_party/sample/license`: the deliverable holds `LICENSES/AGPL-3.0-only.txt`, and not `third_party/sample/license`. |
| a --leave of a file that the deliverable does not hold is refused | `build --leave none.txt` stops: `--leave none.txt: the deliverable holds no none.txt`. | `--leave LICENSES/AGPL-3.0-only.txt`: the deliverable holds `LICENSES/AGPL-3.0-only.txt`, thus `build` goes on. |
| the proof links the files of [package] link | `build --pack` writes `package proof: built ran`. The proof calls `outside`, and only the linked `outside.c` gives it. | `--set outside={case}/none.c`, a file that is not there. Thus `build` stops before the proof links. |
| the proof includes the folders of [package] include | `build --pack` writes `package proof: built ran`. The proof includes `outside.h`, and only the folder that `[package] include` names holds it. | `--set outside_include={case}/none`, a folder that is not there. Thus the proof does not compile. |
| a module over the defaults, with a path | `build` on `module` builds `mod` from the default sources, `two` and its variant `three`, and `pathcheck` with their `*_PATH` macros. | `build` on `copy`. |
| a library with a path gets its macro in any folder | The library `far-lib` of the folder `side` and the library `bare` of no folder have `path = true`. `path_defines` gives `FAR_LIB_PATH` with `side/far-lib`, and `BARE_PATH` with `bare`. The case writes each `{` as `<` and each `}` as `>`. | No library has `path = true`. |
| the files of config merge | `build` on `config` makes `thing`, whose `[[artifact]]` is in a file of `.toolchain/config`, not `project.toml`. | `build` on `copy`. |
| a variable that [variables] does not have | `--set nowhere=1` stops `build`: `--set nowhere=1: [variables] has no nowhere`. | No `--set`. |
| a key in project.toml and in toolchain.toml | `build` on `twice` stops: `project.toml states variables.language, and toolchain.toml states it too`. | `build` on `copy`. |
| a list of tables in two files | `build` on `joined` makes `alpha` and `beta`. | `build` on `config`. |
| a key in two files of config | `build` on `clash` stops: `config/two.toml states variables.word, and config/one.toml states it too`. | `build` on `copy`. |
| a file in a folder of config | `project.toml` and `config/more/word.toml` both state `[variables] word`: `config/more/word.toml states variables.word, and project.toml states it too`. | `project.toml` states no `word`. |
| a built-in variable in [variables] | `build` on `builtin` stops: `[variables] names a built-in variable or a key of a target: root`. | `build` on `copy`. |
| a text with the SDK of macOS on a host that is not a Mac | `build` on `sdk` stops: `{macos_sdk} needs a macOS host with xcrun: this host is not a Mac`. | A macOS host whose `xcrun` gives a path. |
| the SDK of macOS that xcrun gives | On a macOS host, the step writes `/fake/MacOSX.sdk`, the path of `xcrun`. | An `xcrun` that fails. |
| an xcrun that gives no path | `build` on `sdk` stops: `{macos_sdk} needs a macOS host with xcrun: xcrun gave no path`. | An `xcrun` that gives a path. |
| an xcrun that does not start | `build` on `sdk` stops: `{macos_sdk} needs a macOS host with xcrun: xcrun did not start`. | An `xcrun` that gives a path. |
| the SDK of macOS in [variables] | `build` stops: `[variables] names a built-in variable or a key of a target: macos_sdk`. | `build` on `copy`. |
| a target that the toolchain does not have | `--target nowhere` stops `build`: `no target nowhere; the targets:`. | No `--target`. |
| a tool that is not there | `--set tool=nowhere` stops `build`: `the tool interpreter is not at nowhere`. | No `--set`. |
| sources that match no file | `--set source=none.txt` stops `build`: `no file matches the sources of copy.txt`. | No `--set`. |
| a link that is not there | `--set linked=missing.txt` stops `build`: `missing.txt is not there, and copy.txt is linked with it`. | No `--set`. |
| a variable that has no value | `build` on `unknown` stops: `no variable`. | `--set named=named.txt`. |
| a list variable in a text | `build` on `listed` stops: `is a list inside a text`. | `--set named=named.txt`. |
| an artifact for a different target | `build` on `targeted` lists `far-nowhere.txt` in `package.txt`. No machine runs that target. | `build` on `untargeted`. |
| an option with a value | `shared.arguments('--commits')` gets `--commits a..b`, and the program writes `a..b`. | No `--commits`, thus the program writes `None`. |
| a report with faults | `shared.report` gets two faults. It writes them and `faults: 2`, and the status is 1. | No fault. |
| a report with no fault | `shared.report` gets no fault, 12 and `commits`. It writes `no fault in 12 commits`, and the status is 0. | One fault. |
| the files of a project, walked | `shared.repository` writes `False` for `{case}/w`. `shared.ours` gives `{case}/w/a.txt` and `{case}/w/src/build/e.txt`. It leaves out `tests`, the folder `build` at the root and `__pycache__`. | `{case}/w/src/b.txt` is also there. |
| the files of a project, from git | The program makes `{case}/g` a repository of git, and `shared.repository` writes `True`. `shared.ours` gives `a.txt` and `.gitignore`, but not `tests` or a file that git ignores. | `{case}/g/src/b.txt` is also there. |
| a package that holds a path of its machine is refused | `build --pack` on `leaky` stops: `stamped.txt` holds the folder of the project. | `--set stamp=leaky`: `stamped.txt` holds no folder, thus `pack` writes the zip. |
| a zig that runs in another folder writes no cache of zig there | `cache_cwd.py` runs `build.prepared` on mc23t, then `zig build-obj` in `{case}/other`. The compile ends with 0, and `{case}/other` holds no cache of zig. | `relative`: the local cache is `build/zig-cache/local`, its path from the root, as before. The compile writes it in `{case}/other`. |
| an archive of a release holds no path of its machine | `build --pack --target x86_64-windows-gnu` on the copy of `archived` writes its zip, thus `one.a` holds no folder of the machine. Without `-fstrip`, each object of `one.a` holds its own path. | `--debug`: the debug information of `one.a` holds the folder of the project, thus `pack` stops. |
| a program of a release holds no path of its machine | `build --pack --target x86_64-linux-gnu` on `started` writes its zip, thus `sizer` holds no folder of the machine. `sizer` links objects that zig builds for glibc, with their debug information. Without `-s`, `sizer` keeps it. | `--debug`: the debug information of `sizer` holds the folder of the project, thus `pack` stops. |
| the headers of a table start from its folder | `build` on `composed` writes `include/kept.h`, and `{case}/out/{target}/include/kept.h` holds the header of `kept`. | `--set place=.`: the folder of the project has no `include/kept.h`. |
| a step that runs in a folder | `build` on `placed` builds `placed{exe}`: from the folder `side`, the step finds `side.c`, `src/main.c` and `include/placed.h`. | `--set side=.`: the folder of the project has no `side.c`. |
| a step that runs in a folder that is not there | With `--set side=nowhere`, `build` stops: `<folder>/nowhere is not there, and a step of placed runs in it`. | No `--set`. |
| a program of a package keeps its execute bits | A short Python program runs `build --pack` on `built`, and writes `True`: the zip records an execute bit for `greeter{exe}`. On Windows, the name `greeter.exe` gives the bit. | The program reads the mode of `include/greet.h`, a header with no execute bit. |
| a build of a part makes the parts that it uses, and their uses | `build --part gamma` on `family` builds `alpha.txt`, `beta.txt` and `gamma.txt`. | `--part beta`, which does not build `gamma.txt`. |
| a source that a command before the build makes in the output folder | The project `.toolchain/tests/data/build/made/plain` copies `{out}/made.txt` into `copy.txt`, and `files` writes `made.txt` into the output folder of `x86_64-linux-gnu` first. No file of the root matches the source, and the build takes it as named: `copy.txt` holds `made`. | `made.txt` holds `other`. |
| a build with staged outputs moves them into place after zig build | The project `made/staged` is the same, with `[build] staged = true`. The build writes `build.py: moved 2 files into place, `, and `copy.txt` and `note.txt` are in their places. | The project `made/plain`: the build moves no file. |
| a build of a part makes no other part | `build --part alpha` on `family` builds `alpha.txt`, and not `beta.txt` or `gamma.txt`. | No `--part`. |
| a part that the project does not have | `build --part nowhere` on `family` stops: `no part nowhere; the parts: alpha beta gamma`. | `--part alpha`. |
| an artifact with no part, in a project with parts | The artifact `note` states no part: `note states no part, and the project has parts`. | `note` states the part `a`. |
| the readme of a part in its deliverable | `build` writes `readme.md`, the readme of the part `a`, among the files of the deliverable. | A project with no readme of the part. |
| a table of [compose] with no part, in a project with parts | `[compose.headers]` states no part: `[compose.headers] states no part, and the project has parts`. | The table states the part `a`. |
| an artifact of a part that [parts] does not have | In a project with no `[parts]`, `note` states the part `a`: `note states the part a, and [parts] does not have it`. | `note` states no part. |
| a part that states no uses | `[parts.a]` has no `uses`: `[parts.a] states no uses`. | `uses = []`. |
| a part that states no folder | `[parts.a]` has no `folder`: `[parts.a] states no folder`. | `folder = "a"`. |
| a key that a part does not have | `[parts.a]` has the key `use`: `[parts.a]: a part has no key use`. | No `use`. |
| a pack of a part writes the zip of the part | `pack --part beta` on `family` writes `Family-Beta-{target}.zip` with `beta.txt`, `include/beta.h` and `LICENSES/AGPL-3.0-only.txt`, and runs the proof of `beta`. The zip holds no `alpha.txt` and no licence of `third_party`. | `--part alpha`. |
| the zip of a part holds the licences of its third_party | `pack --part alpha` on `family` writes `Family-Alpha-{target}.zip` with `third_party/sample/license`. | `--part gamma`. |
| a folder of third_party with no licence | The `third_party` of `a` is `sample`, which has no licence: `third_party/sample/license is not there, and the deliverable needs it`. | The project has the licence. |
| a pack with no part writes the zip of each part | `pack` on `family` writes `Family-Alpha-{target}.zip`, `Family-Beta-{target}.zip` and `Family-Gamma-{target}.zip`, and runs the proof of `beta`. | `--part alpha`. |
| the headers of a table go into the folder into | `build --part alpha` on `family` writes `include/alpha.h`, and `{case}/out/{target}/include/alpha.h` holds the header. | `--set place=other`. |
| a join makes one zip with a folder for each target | A short Python program packs `alpha` of `family` for each of the 6 targets, then runs `build --join --part alpha`. `Family-Alpha.zip` holds `<target>/alpha.txt` for each target. | The program packs 5 targets, thus `join` stops. |
| a join with no part joins nothing | `build --join` on `family` writes no zip and ends with 0. | `--part alpha`: the zips of the targets are not there. |
| the tag of a part names the part | `build --tag alpha-v0.1.0` on `family` builds `alpha.txt` and not `beta.txt`. The name of the part does not start with `v`. | `--tag v0.1.0`, the tag of the project. |
| the tag of the project in a project with parts | `build --tag v0.1.0` on `family` stops: `the project has parts, so the tag v0.1.0 must name a part: <part>-v<major>.<minor>.<patch>`. | `--tag alpha-v0.1.0`. |
| a tag that is not the tag of a release | `build --tag alpha-0.1.0` stops: `the tag alpha-0.1.0 is not v<major>.<minor>.<patch> or <part>-v<major>.<minor>.<patch>`. | `--tag alpha-v0.1.0`. |
| a build makes each part after the parts that it uses | `build` on `ordered` builds `zeta.txt`, then `alpha.txt`, though `alpha.toml` comes first. | `unordered`: `alpha.txt` comes first, and its link is not there. |
| a build of a part makes the parts that it uses first | `build --part alpha` on `ordered` builds `zeta.txt`, then `alpha.txt`. | `unordered`, which builds only `alpha.txt`. |
| parts that use each other | `a` uses `b`, and `b` uses `a`: `the uses of the parts make a cycle: `, and the parts. | `b` uses no part. |
| a part that uses a part that [parts] does not have | With no `--part`, `uses = ["nowhere"]` stops: `no part nowhere; the parts: a`. | `uses = []`. |
| the variable toolchain names the toolchain of the tools | `build` on `toolchained` copies `header.txt` of the toolchain that runs, though the root holds no toolchain. | `--set place=other`: `build` copies `other/header.txt`, which holds no notice. |
| a library of x86_64-windows-gnu links no compiler_rt | `inspect.py size` writes `small.dll: under 16 KB`. | `bare.dll`, which links compiler_rt: `16 KB or more`. |
| a library of x86_64-windows-gnu takes its moves and its fills from Windows | `inspect.py imports` writes `KERNEL32.dll: RtlMoveMemory` and `KERNEL32.dll: RtlFillMemory` for `small.dll`. | `bare.dll`, which imports neither. |
| a library moves, fills, compares and counts each byte, and touches no byte outside its buffers | `test` on `runtime` builds for the target of the machine, and the case `checker` writes `bad 0`: `checker: 1 cases: 1 as written`. | `--break`: `checker` gets the argument `wrong`, and writes `bad 1`. |
| a program that writes past a local buffer stops before it returns | `smash.py program` builds `runtime` for the target of the machine, and `smasher` writes 64 bytes into a buffer of 16 bytes of its own frame. The guard of the stack stops it: `the program stops before it returns`. On Windows the status must be 0xC0000602, the status of `RaiseFailFastException`. | 8 bytes, which fit: `the program returns`. |
| a library that writes past a local buffer stops before it returns | The same, with the buffer in the frame of `smash` of `smashed`, a shared library: `the library stops before it returns`. | 8 bytes: `the library returns`. |
| each run of a program of Windows fills its guard of the stack from the system | `smash.py guard` runs `guarded` 2 times, and each run writes its `__stack_chk_guard`: `2 runs of guarded have 2 guards`. | `bare_guarded`, which links no `windows_guard.c` and keeps the constant guard of zig: `1 guards`. |
| an unchanged artifact does not build again | 2 builds with no change: the step of `note` runs one time, so `log.txt.note.log` holds 1 start and 1 end. | `note.txt` changes between the 2 builds. |
| a change of the free memory builds no artifact again | The first build runs with no free memory, so 1 job, and the second with 100 GiB, so more jobs. The step of `note` runs one time: `jobs` is no part of the spec of an artifact. | `note.txt` changes between the 2 builds. |
| a change of a value of a step builds the artifact again | `word` changes from `one` to `two` between the 2 builds, so the command of the step changes, and it runs 2 times. | `word` does not change. |
| 2 artifacts that do not wait for each other build at the same time | The steps of `a` and `b` run `mark.py` with `meet`: each one waits until the other one starts, for 20 seconds at most. So each one starts before the other one ends, also on a slow machine, and `order.py` writes `together`. `C23_FREE_MEMORY` is 100 GB, so `build.py` runs more than 1 job also with little free memory. | `b` links the output of `a`. |
| 2 steps at the same time each keep each line of their own log | The steps of `a` and `b` run at the same time. `mark.py` writes the lines of each step to `log.txt.<name>.log`, so no 2 processes append to 1 file. On Windows such appends can lose a line. | `graph/shared_log`: each step writes to `log.txt.x.log`, so `log.txt.a.log` is not there. |
| 2 artifacts with 1 name and 2 outputs | The artifacts `a` of the kinds `one` and `two` write `a.txt` and `a.md`, each with its own spec. | The second artifact is `b`, so no `a.md` is there. |
| an artifact waits for the artifact that it links | `b` links `{out}/a.txt`, so `b` starts after `a` ends, and `order.py` writes `apart`. | `b` links nothing. |
| a kind that passes a file between its steps, with a section | `note.txt` changes from `old` to `new` between the 2 builds. The output starts with `new` and ends with the section. | `note.txt` does not change. |
| a program that embeds the file of an input prints it | `show` has `inputs = ["{out}/word.txt"]`, and embeds `word.txt` with `#embed`. The program writes `one`. The source is `data/word.txt`, so `#embed` finds only the file that the build makes. | The root of the build holds no project, so `build` stops. |
| a clean build compiles a source that includes a header that only a step makes | `graph/cut`: `show` has `inputs = ["{out}/cut.h"]`, and `src/show.c` has `#include "cut.h"`. The artifact `cut.h` copies `data/cut.h`, so the header is only in `{out}`. The program writes `cut`. | `graph/cut_old`: the kind gives `--embed-dir={out}` in place of `{inputs}`, as `{inputs}` was. The compile does not find `cut.h`, and the build stops. |
| an input with the name of a file in the folder of a source stops the build | `src` of `graph/cut` also holds a `cut.h`, which the compile finds before the made `cut.h`: `show: the input <file> has the name of <case>/p/src/cut.h, which the compile finds first`. | `src` holds only `show.c`, so the build ends with 0. |
| 2 inputs with the same name stop the build | `graph/cut_twice`: the artifacts `cut.h` of the folders `a` and `b` are both inputs of `show`: `show: 2 inputs have the name cut.h, and the compile finds only the first`. | `graph/cut_once`: only `{out}/a/cut.h` is an input, and the build ends with 0. |
| 2 inputs whose names differ only in case stop the build on each host | `graph/cut_case`: the inputs `{out}/a/cut.h` and `{out}/b/Cut.h`: `show: 2 inputs have the name cut.h, and the compile finds only the first`. | `graph/cut_once`: only `{out}/a/cut.h`. |
| a second build keeps an input that is in the folder of a made source | `graph/cut_made`: the source `{out}/gen.c` includes the input `{out}/gen.h`. Before the second build, `{out}` holds `gen.h`, and it is the input itself, so both builds end with 0. | `inc/gen.h` is in the folder of `include`, so the build stops. |
| a made header of -include builds when each step of the kind has {inputs} | `graph/cut_include`: the kind `direct` compiles and links in 1 step, with `{flags}` and `{inputs}`. `show` has `flags = ["-include", "cut.h"]`, and its source has no `#include`. The program writes `cut`. | `graph/cut_include_old`: the step has no `{inputs}`, so `build` stops. |
| a kind with {flags} and no {inputs} in a step is refused for a made header of -include | `graph/cut_include_old`: `show: the flag -include can name a made input, and a step of the kind direct has {flags} with no {inputs}`. | `graph/cut_include`. |
| a made header of -include joined to its name is refused for a kind with a step that hides it | `graph/cut_joined`: `flags = ["-includecut.h"]`, and the step has no `{inputs}`. The build stops with the same message, which names its flag. | `graph/cut_include`: the step has `{inputs}`, so the build passes. |
| a made header of -include in the flags of the kind is refused for a kind with a step that hides it | `graph/cut_kind_flag`: the `flags` of the kind `direct` hold `-include cut.h`, and the step has no `{inputs}`. The build stops with the same message, which names its flag. | `graph/cut_include`. |
| a made header of -imacros is refused for a kind with a step that hides it | `graph/cut_imacros`: `flags = ["-imacros", "cut.h"]`, and the step has no `{inputs}`. The build stops with the same message, which names its flag. | `graph/cut_imacros_reached`: the same flag, and the step has `{inputs}`, so the build passes. |
| a made header of -imacros joined to its name is refused for a kind with a step that hides it | `graph/cut_imacros_joined`: `flags = ["-imacroscut.h"]`. The build stops with the same message, which names its flag. | `graph/cut_imacros_reached`: the same flag, and the step has `{inputs}`, so the build passes. |
| a made header of --include= is refused for a kind with a step that hides it | `graph/cut_long_include`: `flags = ["--include=cut.h"]`, and the step has no `{inputs}`. The build stops, and names `--include=cut.h`. | `graph/cut_long_include_reached`: the same flag, and the step has `{inputs}`, so the build passes. |
| a made header of --imacros= is refused for a kind with a step that hides it | `graph/cut_imacros_long`: `flags = ["--imacros=cut.h"]`, and the step has no `{inputs}`. The build stops, and names `--imacros=cut.h`. | `graph/cut_imacros_long_reached`: the same flag, and the step has `{inputs}`, so the build passes. |
| a made header of --imacros apart from its name is refused for a kind with a step that hides it | `graph/cut_imacros_apart`: `flags = ["--imacros", "cut.h"]`, and the step has no `{inputs}`. The build stops, and names `--imacros`. | `graph/cut_imacros_apart_reached`: the same flags, and the step has `{inputs}`, so the build passes. |
| a flag --include-directory= adds only a folder, and a kind with a step that hides the inputs is taken | `graph/cut_include_directory`: `flags = ["--include-directory=data"]`, the made `cut.h` in `inputs`, and the step has no `{inputs}`. The compile finds `cut.h` in the folder of its source, and the build passes. | `graph/cut_long_include`: `--include=cut.h` with the same step is refused. |
| a step that hides the inputs finds a header in a folder of the sources, not in {out}, also with staged outputs | `graph/cut_include_directory_staged`: the project of `graph/cut_include_directory` with `[build] staged = true`. The build passes. | `graph/cut_include_out_staged`: `--include-directory={out}`. The graph copies `cut.h` into `{out}/stage`, so the compile does not find it: `file not found`. Without `staged`, a copy into `{out}` has no order to the compile, so such a build passes or fails by chance. |
| a changed input builds the program again | `data/word.txt` changes from `one` to `two` between the 2 builds, and the program writes `two`. | The input does not change, so `rebuilt2.py` stops. |
| a changed header builds the artifact again | `src/h.h` changes from `VALUE 1` to `VALUE 2` between the 2 builds, and the program writes `2`. | The header does not change. |
| the steps of a kind that write no output | The step of `silent` prints `1` and writes no `{output}`: `the steps of note wrote no note.txt`. | The kind `marked`, which writes its output. |
| an archive built outside the root holds no path of its machine | With the output folder and the cache of zig outside the project, `--pack` of `archived` for `x86_64-windows-gnu` passes the check of the paths. | `--debug`: the debug data holds the folder of the project. |
| the step of an artifact takes its sources as inputs, and not as arguments | After a build of the project of `graph/output`, `obj/graph.json` holds `"kind": "input"`: the source `note.txt` is an input of the step, and no argument. | A project with no artifact, whose graph has no input. |
| the default of float joins no product and no sum | `build.py` builds `mad` of `.toolchain/tests/data/build/contract`. Its function `add_product` gives `a * b + c`, with the target feature `fma` on x86_64. Thus on x86_64, the 2 cases need a processor with FMA, as each runner of CI has. `mad` writes `separate`: the result is the product, rounded, plus `c`. | The artifact has the flag `-ffp-contract=on`. |
| the flags of an artifact override float | The same build, with `--set override=-ffp-contract=on`. `{flags}` comes after `{float}`, thus `mad` writes `fused`: 1 fused multiply-add. | The artifact has no flag of its own. |
| a count of jobs that is not a whole number above 0 | `--set jobs=0`: `build.py` stops with `[variables] jobs is 0, and it must be a whole number above 0`. | `--set jobs=1`: the build runs 1 job at a time, and ends with 0. |
| a run with no free memory runs 1 job | `jobs.py` calls `jobs_of` with `jobs` 8 and `C23_FREE_MEMORY` 0, and writes `1`: a run always has 1 job. | 3 GiB of free memory gives 2 jobs. |
| the free memory divides the jobs | With 3 GiB of free memory and the default `job_memory` of 1.5 GiB, `jobs_of` gives `2`. | No free memory gives 1 job. |
| a free memory that is not a count of bytes | `C23_FREE_MEMORY` is `lots`: the tool stops with `C23_FREE_MEMORY is lots, and it must be a count of bytes`. | `C23_FREE_MEMORY` is `0`. |

`rebuilt.py` sets the variable of the environment that its first argument names after a `$`, between the 2 builds.
The cases of the jobs run `.toolchain/tests/data/build/jobs.py` with the folder of the tools and `jobs`, and set the free memory with `C23_FREE_MEMORY`.
The case `the free memory divides the jobs` needs a machine with 2 processors or more, as each runner of CI has.

`.toolchain/docs/build.py.md` gives the limits of these cases.
| 2 artifacts of 1 part that make the same file are refused | `build.py` on `same_file` stops: `the artifacts same.txt of alpha, same.txt of alpha make the same file same.txt`. | `--set second=other.txt`. |
| 2 test artifacts of 2 parts that make the same file are refused | `test.py --build` on `same_file`, with `second=other.txt` and `probe=probe.txt`, stops: `the artifacts probe.txt of alpha, probe.txt of beta make the same file probe.txt`. | `probe` keeps its default. |
| 2 shipped artifacts of 2 parts can make the same file | `test.py --build` on `same_file` with `second=other.txt` builds 6 artifacts, `shared.txt` of each part among them. | `second` keeps `same.txt`, so the build stops. |

## The modules of the tools

The last case is a rule case and a table: `.toolchain/tests/data/build/modules.py <root> <seeds> <case>`. Each line of its input is a mode, and each row runs 1 mode.
For each seed, it makes 2 folders of tools with xorshift: `build.py` and 2 to 6 other modules, each with imports of some others.
An import is `import <module>` or `from <module> import x`, at the top or inside a function. Each module also imports a module of the library and a module that is not there.

For each seed, it also makes a kind with steps, in 3 forms. In the first, the artifact links nothing, and `build_one` does `steps`. In the second, a link is missing, and `build_one` does `unlinked`.
In the third, `{sources}` holds a script that imports `h1`, and a step names `{sources}`. Thus the script is an input already, and its imports must be inputs too. `{sources}` also holds `out/gen.py`, which imports `outmod` in `{out}`, and `outmod` must not be an input.
The arguments of `steps` name scripts, files of the tools and files in the folder of `cwd`. They also use lists, a list with a separator, files in `{out}`, files that are not there, and unset variables.
A variable can hold a path with a variable, an unset variable, or itself.
The first 2 steps name each form of argument once, without and with `cwd`.
A last step has a program with an unset variable, then a script. The script is an input, since `named_files` drops the program and not the first filled item.
Another step has only `{tool}`, a list variable of the program and a script. The script is an input, since `named_files` drops only the first item of the program.
Each module `m<n>.py` with an odd `<n>` starts with a byte order mark.
A named script `s<n>.py` imports some of 4 modules `h0` to `h3` next to it, at the top or inside a function, and these modules import some of the others.

The rule `the modules`: `own_modules`, run with `__file__` in that folder, gives `build.py` and each module that `build.py` reaches through imports, and no other.
The rule `the step of an artifact`: for each form, the step of `build.py --one` takes the real `build.py` as an argument of the kind `file`, and each other module of `own_modules` as an input.
Its other inputs are the files that an argument of a step that `build_one` does names, after the program, and no file in `{out}`.
Each module that a named `.py` file reaches through imports, from the folder of that file, is an input too. A stop of the step is a fault of the seed.

It writes `seed <n>: the modules: <fault>` and `seed <n>: the step of an artifact: <fault>` for each fault. Then it writes `the reach of <kind>: <n>` for each kind, and the 2 counts of faults.
The reach of `from`, `nested`, `depth` and `bom` is the count of modules that the cut of the row takes away from the model. The reach of `tools` is the count of modules of the tools but `build.py`.
The reach of `scripts` and `script-imports` is the count of distinct files and modules that the steps must take. The other kinds count the arguments of their form, `unlinked` counts the seeds, `sourced` counts the modules that the source reaches, and `out-imports`, `program` and `listed` count the seeds.
The input of each row is `kept`. Its false input cuts 1 part of `build.py`.
In the row of `kept`, `modules.py` writes `the cut <mode> finds no text of build.py to change` for each cut whose text is gone, and the rows claim that line is not there. The same holds for the cut of a false row.
The output of a row is the same for the same text of `build.py`, so `modules.py` computes it 1 time for each text.

| Mode of the false input | Cut |
| --- | --- |
| `no-from` | `own_modules` does not follow `from <module> import`. |
| `no-depth` | `own_modules` follows only the imports of `build.py`. |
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
