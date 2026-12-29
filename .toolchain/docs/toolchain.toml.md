# toolchain.toml

`toolchain.toml` holds the values of the tools.
It is the same in each project, and a project does not change it.
`shared.config_of` adds `.toolchain/project.toml` to it, and refuses a key that the two files give.

## [zig]

| Key | Value |
| --- | --- |
| `version` | The pinned version of zig. |
| `folder` | The folder that `fetch` fills with zig, from the folder of `project.py`. |
| `url` | The address of the archive. `fetch` puts the values in `{version}`, `{host}` and `{format}`. |
| `mirrors` | The address of the list of the community mirrors of zig: `.toolchain/docs/fetch.py.md`, *The mirrors*. |
| `source` | The name that `fetch` gives to a mirror in the parameter `source` of the address. The rules of the mirrors ask for it. |
| `archives.<target>` | For a machine of the target: the `host` and the `format` of the archive, and its `sha256` digest. |

## [llvm]

| Key | Value |
| --- | --- |
| `version` | The pinned version of LLVM. |
| `folder` | The folder that `fetch --llvm` fills, from the folder of `project.py`. |
| `url` | The address of the archive. `fetch` puts the values in `{version}` and `{file}`. |
| `keep` | The files of the archive that `fetch --llvm` unpacks, as paths inside its top folder: `clang`, `clang-tidy`, and the files and libraries of clang. |
| `archives.<target>` | For a machine of the target: the `file` of the archive and its `sha256` digest. Only `x86_64-linux-gnu` and `x86_64-windows-gnu` have one. |

`clang_tidy.py` and `test --sanitize` use LLVM: `.toolchain/docs/clang_tidy.py.md`.

## [fetch]

| Key | Value |
| --- | --- |
| `archives` | The folder of the archives that `fetch` downloads: `.toolchain/docs/fetch.py.md`, *The shared archives*. |
| `timeout` | The seconds that a download waits for its next bytes. |
| `mirror_timeout` | The seconds that a download from a mirror waits for its next bytes. After this time, `fetch` also measures the speed of the mirror. |
| `mirror_rate` | The fewest bytes for each second that a mirror gives, on average from its start. `fetch` leaves a slower mirror. |
| `mirror_size` | The most bytes that `fetch` takes from a mirror in 1 download. |
| `mirrors_age` | The seconds that `fetch` keeps the list of the mirrors. The rules of the mirrors tell 1 day. |

## [build]

| Key | Value |
| --- | --- |
| `folder` | The default output folder, in the root. |
| `cache` | The folder of the caches of zig, from the folder of `project.py`. |
| `job_memory` | The memory of 1 job, in bytes: *The jobs*. The default is 1610612736, 1.5 GiB. |
| `staged` | Optional, in `.toolchain/project.toml`. With `true`, the build writes each output into `{out}/stage`, then moves each changed output into its place. `.toolchain/docs/build.py.md`, *The graph* tells it. The default is `false`. |

## [variables] and [debug]

| Key | Value |
| --- | --- |
| `language` | The flags of the language: C23 and the pedantic errors. The warnings `-Wall`, `-Wextra`, `-Wconversion`, `-Wshadow`, `-Wcast-qual`, `-Wvla` and `-Wformat=2` are errors. |
| `optimize` | The flags of the optimization. `-s` tells the linker to drop the debug information, also of the objects that zig builds for the C library. Without it, a Linux program holds the folder of the project. `[debug] optimize` gives the flags of a debug build, with the sanitizer of undefined behaviour. |
| `float` | The flags of the rules of floating point: `-ffp-contract=off`, `-fno-fast-math` and `-fno-rounding-math`. *The rules of floating point* tells why. |
| `strip` | The flag of `zig build-lib` for the debug information. `-fstrip` drops it, as `-g0` does for the compiler. `[debug] strip` is `-fno-strip`, which keeps it. |
| `debug_info` | The flag of the compiler for the debug information, for the kinds that do not take `optimize`, such as the kinds of wasm. It is `-g0`, so an object of a release holds no folder of the machine. `[debug] debug_info` is `-g`. |
| `jobs` | The most jobs that a tool runs at the same time: *The jobs*. The default is 8. |

## The jobs

`jobs` limits the jobs that run at the same time: the steps of `zig build`, and the syntax trees of `code_rewriter.py`.
`build.py` gives it to `zig build` as `-j<jobs>`: `.toolchain/docs/build.py.md`, *The graph*. `each` of `code_rewriter.py` runs that many trees at the same time.

The tools use the least of 3 counts, and at least 1 job.
The 3 counts are `jobs`, the processors of the machine, and the free memory divided by `[build] job_memory`.
The free memory is `free_memory` of `.toolchain/docs/shared.py.md`, when the run starts. Thus a machine that runs other builds or test runs runs fewer jobs, and no setting changes.

The default of `job_memory` is the largest compile that a run measured, 1.36 GB, rounded up to 1.5 GiB.
With no measure of the memory, the tools use the least of `jobs` and of the count of processors.
If `jobs` is not a whole number above 0, the tools stop: `[variables] jobs is <jobs>, and it must be a whole number above 0`.

The default 8 is the limit that `code_rewriter.py` had before the setting, so a machine with 8 processors or fewer runs as before.
Without `-j`, `zig build` runs a step on each processor. On a machine with more than 8 processors, the default runs fewer steps.
The copies of a case are no jobs: `[test] copies` gives their count, since the copies must run at the same time.

## The rules of floating point

With `-ffp-contract=on`, the compiler can join a product and a sum into 1 fused multiply-add, with 1 rounding in place of 2.
A processor with such an instruction then gives different bits than a processor with no such instruction.
Thus `float` holds `-ffp-contract=off`, so that the same source gives the same results on each processor, as the need Deterministic of `docs/contributing/needs.md` asks.
A function that needs a fused multiply-add calls `fma` of C23, which gives the same result on each machine.

Each kind of `toolchain.toml` that compiles C passes `{flags}` after `{float}`. A kind of a project does the same.
Thus an artifact can override the default with `-ffp-contract=on` in its `flags`.
An artifact overrides the default only for a gain that a measure shows. The document of its sources states that measure as the reason.

## [targets.\<target\>]

There are 4 targets: Linux and Windows, each on x86_64 and on aarch64. Each project picks its targets with `[project] targets`: `.toolchain/docs/project.toml.md`, *[project]*.

| Key | Value |
| --- | --- |
| `runs_on` | The system and the processor that Python gives for a machine of the target. An empty list means: build only. |
| `system` | The family of the system: `posix` or `windows`. It is also the variable `{system}`. |
| `triple` | The target for zig, with the range of the versions of the system. |
| `cpu` | The model of the processor. |
| `exe` | The extension of a program. |
| `library` | The extension of a shared library. |
| `define` | The macros that the system needs. |
| `pic` | The flags for code that a shared library can hold. |
| `rpath` | The flags that tell a program to find a library in its own folder. |
| `soname` | The flags that give a shared library its name, without its folder. |
| `stack` | The flag of the linker for the size of the stack. |
| `errno` | The flag that tells if a function of the math library sets `errno`. |
| `imports` | The command that makes a library of imports for the shared libraries of the target. Only `x86_64-windows-gnu` has one. |
| `runtime` | The files that each shared library of the target links before the library of the compiler. |
| `guard` | The sources that give each program and each shared library its guard of the stack. Only the 2 targets of Windows have them. |

On `x86_64-windows-gnu`, the start of a shared library needs 6 functions of memory and of the stack.
The library of the compiler has them in 1 object of 225 functions.
So each shared library took about 60 KB of code that it does not use.
`ntdll.dll` is in each process and has these functions. `building/runtime/windows_x86_64.def` names them, and `zig dlltool` makes the library of imports.

Up to 64 bytes, a call of `ntdll.dll` is slower than a copy in the library. So `windows_x86_64_move.c` and `windows_x86_64_fill.c` do the short copies.

A library that needs another function of the compiler, for example a division of 128 bits, still takes the whole object.

## [kinds.\<kind\>]

| Kind | Output | Steps |
| --- | --- | --- |
| `program` | `{name}{exe}` | `each`: `zig cc -c` compiles one source. Then `zig cc` links the objects with the files of `link`, and compiles `guard`. |
| `library` | `{name}{library}` | `each`: `zig cc -c` compiles one source, with `{pic}`. Then `zig cc -shared` links the objects, links `runtime` and compiles `guard`, into a shared library. The first step makes `imports`. A program gets no `runtime`. |
| `archive` | `{name}.a` | `each`: `zig cc -c` compiles one source. Then `zig build-lib -static` puts the objects into a static library, with `{strip}`. Without `-fstrip`, zig asks the compiler for CodeView, and each object of a Windows archive holds its own path. |

Each step `each` passes `-MD -MF {deps}`, so zig knows the headers of each source.
It also passes `-Wno-unused-command-line-argument`, because `-c` uses no flag of the linker, for example `-s`.
| `file` | `{name}` | It copies the one source to the output. |

A kind can also have these keys:

| Key | Value |
| --- | --- |
| `flags` | The flags that the kind adds to `{flags}` of each artifact of the kind. |
| `dump` | The command that gives the syntax tree of one source of the kind. With no `dump`, the kind uses `[code_rewriter] dump`. |
| `probed` | The flags and the files of `{probed}`, only when the kind builds the tree of a run of `code_rewriter.py`: `.toolchain/docs/code_rewriter.py.md`. In each other build, `{probed}` is empty. They can name `{tree}`, the folder of that tree. A step that links names `{probed}`, so a step that compiles 1 source does not get a second file. The syntax tree does not get them. |

## [code_rewriter]

`dump` is the command that gives the syntax tree of one source as JSON, for a changed copy of the code.
It has the variables of the kinds, and `{source}`, the path of the source.
Thus `{flags}` gives it the flags that the kind adds, for example the folders of the headers of a source.

It does not report a flag that it does not use, since it compiles nothing.
Its `-o` names a file in the folder `obj`. Without it, zig would leave an empty `a.out` in the root of the project.
`.toolchain/docs/code_rewriter.py.md` tells how the tree is used.

## [style]

These keys are the limits of the style of the code. The check of the style reads them.

| Key | Value |
| --- | --- |
| `columns` | The maximum number of columns in a line. |
| `lines` | The maximum number of lines in the body of a function. |
| `functions` | The maximum number of functions in a file. |
| `arguments` | The maximum number of arguments of a function. |
| `branches` | The maximum number of branches in one `if`. |
| `depth` | The maximum depth of nested branches. |
| `asserted` | The number of lines of a body above which the function needs an assertion: F8. |

`[style.python]` gives the limits of the Python code: `docs/contributing/coding_style_python.md`. `checks/python/python_style.py` reads them.

| Key | Value |
| --- | --- |
| `columns` | The maximum number of columns in a line: P2. |
| `lines` | The maximum number of lines of a function: P3. |

## [simplified_english]

These keys are the tags and the limits of the documents. The check of the documents, `checks/documents/simplified_english.py`, reads them.

| Key | Value |
| --- | --- |
| `tags` | The tags that a block of code can have. `[check] tags` of the configuration adds more. |
| `sentence` | The maximum number of words in a sentence. |
| `step` | The maximum number of words in a sentence of an item of a numbered list. |
| `paragraph` | The maximum number of sentences in a paragraph, in an item of a list and in a cell of a table. |
| `description` | The maximum number of characters in the description of the readme. Standard Readme asks for fewer than 120. |

## [repeated_text]

| Key | Value |
| --- | --- |
| `words` | The minimum number of words of a passage that `checks/documents/repeated_text.py` reports. |

## [branches]

| Key | Value |
| --- | --- |
| `work` | The branch that each pull request goes into: `dev`. `check.py`, `commit_messages.py` and `affected_tests.py` compare a change with it. |
| `release` | The branch of the releases: `main`. A pull request into it runs the groups of the whole: `.toolchain/docs/affected_tests.py.md`. |

`docs/contributing/pull_request.md`, *The branches* tells the flow. A project that names its branches in a different way changes these values in its copy.

## [commit_messages]

| Key | Value |
| --- | --- |
| `types` | The types that the line of a commit can have, for `checks/project/commit_messages.py`. |
| `words` | The maximum number of words in the description of a commit. |
| `verbs` | The verbs that can start the description of a commit, in their base form. |
| `headings` | The headings that the description of a pull request has, in this order. |
| `attribution` | The texts that no line of the description of a pull request starts with, for example `Co-Authored-By`: `.toolchain/docs/commit_messages.py.md`, *Lines of attribution*. |
| `attribution_anywhere` | The texts that no line of the description of a pull request holds, for example `noreply@anthropic.com`. |
