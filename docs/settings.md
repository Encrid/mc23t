# Settings

A project states here what differs from other projects. It never changes a file of my_toolchain, and it holds no copy of a tool.

A project has only 2 things of its own: its settings and its own tools in `tools/`.
Its `project.py` and its workflows come from my_toolchain: `python project.py pin <commit>`.
If a project needs something that no key gives, my_toolchain gets a new key, or the project writes a tool in `tools/`.

## The files

`.toolchain/project.toml` holds `[toolchain]`, `[project]`, `[test]` and `[ci]`. Each other table is in a file of `.toolchain/config`, 1 file for each concern.
The tools read all these files and `src/code/toolchain.toml` as 1 configuration.

- 2 files can give keys of the same table. 2 files that give the same key are a fault.
- 2 files that give the same list, for example `[[artifact]]`, make 1 longer list.
- No file of a project can give a key that `src/code/toolchain.toml` has.
- An unknown table or key is a fault. Else a wrong name would have no effect, and nobody would see it. A value with a wrong form, for example a text for a list, is a fault too.
- No rule has an exception, so a key `exception` stops each tool. Repair the code.

A tool of the project reads its settings from `[own.<tool>]`.

git ignores each file whose name ends with `.local.toml`, since it is for 1 machine. The configuration reads only 1 of them.
That is `words.local.toml`, with `[check.retired]`: the words that must not leave this machine.

## Variables

A text can hold a variable, for example `{out}`. Its value can hold variables too. A path in a variable uses `/` on each system.

| Variable | Value |
| --- | --- |
| `{root}` | The folder of the project. |
| `{build}` | The output folder. |
| `{dist}` | The folder of the deliverable, `{build}/{target}`. |
| `{out}` | The folder of the outputs that are no deliverable, `{dist}/scratch`. |
| `{target}`, `{home}` | The target of the build, and the target of this machine. |
| `{toolchain}` | The folder of the tools that run. |
| `{python}`, `{zig}` | The programs that run the tools and compile the code. |
| `{paths}` | The macros of the test modules: *Modules*. |

Each key of the target is a variable too, for example `{exe}` and `{system}`. So is each key of `[variables]`, and each name of a source or a tool.

A value can be a list. As a whole item, `"{list}"` gives each of its items. As a part of a longer text, it takes a separator after a colon, for example `'{list:\0}'`.

## [toolchain]

| Key | Value |
| --- | --- |
| `repository` | The address of my_toolchain. |
| `commit` | The commit whose tools the project uses, with its 40 characters. |

An old release of the project still builds, since it names the tools of its time. No tag and no branch can stand here, since both can move.

## [project]

| Key | Value |
| --- | --- |
| `name` | The name of the project, for the readme, `package.txt` and the zips. |
| `license` | The SPDX name of the license, for example `AGPL-3.0-only`. |
| `notice` | The lines that start each file of code. `<year>` and `<holder>` stand for the year of the first version and the holder of the rights. It must have `<holder>` and the name of the license. |
| `targets` | The names of the targets. A build, a fetch and CI see only these. |

```toml
[project]
name = "sample"
license = "AGPL-3.0-only"
notice = ["SPDX-FileCopyrightText: <year> <holder>", "", "SPDX-License-Identifier: AGPL-3.0-only"]
targets = ["x86_64-windows-gnu", "x86_64-linux-gnu"]
```

The line of the copyright can come 1 time for each holder. The code of another person keeps its own notice: *[[source]]*.

## [variables] and [tools]

Each key of `[variables]` is a variable of the project. `--set <name>=<value>` changes it for 1 run.
Each key of `[tools]` names a program, and its value is its path with no extension.

## [[source]]

A source is an archive of another maker. `fetch` gets it, and a build with a source that is not fetched stops.

| Key | Value |
| --- | --- |
| `name` | The name. The variable `{<name>}` is the folder of its files. |
| `url` | The address. A text with no `://` is a file of the project. |
| `sha256` | The digest of the archive. |
| `into` | The folder that gets the files, in `{build}/third_party`. `fetch` removes all that was in it before. |
| `license` | The file of its license, for example `{sample}/LICENSE`. If the archive has none, write `third_party/sample/license`, and keep the text there. A list names more than 1: *Code of others in a source*. |
| `top` | Optional. The folder of the archive that holds them. With `{target}`, 1 archive serves each target. |
| `patches` | Optional. The patches of the project, in their order. A patch whose lines do not fit is a fault. |

```toml
[[source]]
name = "sample"
url = "https://example.org/sample-1.0.tar.gz"
sha256 = "<digest>"
into = "{build}/third_party/sample"
license = "{sample}/LICENSE"
top = "sample-1.0"
patches = ["third_party/sample/fix.patch"]
```

A source with patches and `top = "{target}"` needs `{target}` in `into` too. Else a fetch for 1 target patches only that one.

The archive holds its license in most cases, and a copy in the project can differ from it. So name the file of the archive.
A run stops if that file is not there, for example after a new version moved it. A package with the code of the source gets it as `third_party/<name>/license`.

### Code of others in a source

An archive can hold code of others with a license of its own. If the package gets that code, name each license in a list:

```toml
license = ["{sample}/LICENSE", "{sample}/external/part/LICENSE"]
```

The first one is that of the source. The package gets the others as `license_2`, `license_3` and so on, in the same folder.
No tool finds such code. So read the archive before you add the source, and again with each new version.

Code of others comes only from a `[[source]]`, with its digest. `check` refuses each file of code that git holds in `third_party`.
A wrapper of ours around a library of others is our own code. It is in `src`, and each rule reads it.

## [kinds.\<kind\>]

A kind gives the steps that make an artifact. my_toolchain has `program`, `library`, `archive` and `file`. The first 3 have a form for each language, and the end of the sources selects it. So an artifact has sources of 1 language.

`docs/languages.md` says which kinds each language has. A shader has 1 source, and imports its modules from the folders of `include`.

A project can add its own. It needs one for a build system of others: *A build of others*.

A source of C++ has no library of C++. If it includes a header of a C++ library of others, its artifact gets that library, and so does each program that links the artifact.
Such an artifact keeps the information about its types. If its `flags` hold `-fno-rtti` and a library asks an object for its type, the link stops with a text.

| Key | Value |
| --- | --- |
| `output` | The name of the file. |
| `each` | Optional. The step that compiles 1 source. A change of a file then compiles only what reads it. On Windows, its `PATH` holds only the folder of the system. |
| `steps` | The steps that make the artifact. |
| `always` | Optional. `true` runs `steps` on each build. A step needs it if it writes a file that the build does not know, for example through another build tool. |
| `flags` | Optional. The flags for each artifact of the kind. |
| `probed` | Optional. The flags and files of `{probed}`, only for a build that counts the branches. |
| `starts` | Optional. The commands that start a program of the kind, if it is a file for another program. `{program}` is its place, and `""` is any word. |

A step has 1 action or more. They run in this order:

| Action | Result |
| --- | --- |
| `run` | Runs a command in the root, or in `cwd`. |
| `section`, `text` | Adds a section of WebAssembly with this name and text. |
| `contains` | Stops if the output does not hold this text. |
| `copy`, `rename` | Copies or moves the first file to the second. |

These variables of the artifact are for the steps: `{name}`, `{output}`, `{work}`, `{sources}`, `{defines}`, `{include}`, `{inputs}`, `{flags}`, `{link}`, `{archives}`, `{manifest}` and `{objects}`.
`each` also has `{source}`, `{object}` and `{deps}`, the file for the names of the headers.
`{work}` is the start of a name for a file that the step itself needs.

A step writes only into `{out}`. A script that a step runs must be an argument of the command. The build then sees a change of it.

## [[artifact]]

| Key | Value |
| --- | --- |
| `name` | The name. 2 artifacts cannot make 1 file, unless 2 parts ship it apart. No output can have the name of one of the tools, for example `obj` or `license`. |
| `kind` | The kind. |
| `sources` | The patterns of the sources. A file of C# that no artifact has is a fault, since no type in it is known. |
| `include` | Optional. The folders of the headers. |
| `defines` | Optional. The macros, with no `-D`. |
| `flags` | Optional. More flags of the compiler and the linker: *Flags*. |
| `link` | Optional. The files that it links. In C#, the library of an artifact above it in the list. |
| `archives` | Optional. The static libraries for a kind that links them apart from `link`. |
| `inputs` | Optional. The files that another artifact makes and that the sources read: *Made files*. |
| `commands` | The file of the compile commands, for sources of C or C++ that a build of others compiles: *A build of others*. |
| `beside` | Optional. The files to copy beside the output. |
| `manifest` | Optional. Texts for the steps. |
| `folder` | Optional. The folder of the output, in `{out}`. |
| `target` | Optional. Another target than the one of the build. |
| `variants` | Optional. Copies of the artifact with a `name` and other keys. With `unstamped = true`, a variant gets no `section`. |
| `test` | Optional. `true` for what only the tests use. The package does not hold it. |
| `demand` | Optional. `true` for an output of the tests that takes long. A run builds it only if a chosen case names it, as each program of the tests. A full run builds each one, since `check` refuses an output of the tests that nothing names. |
| `path` | Optional. `true` for a module that a test loads: *Modules*. |
| `part` | The part, in a project with parts. |

### Flags

A flag cannot hide a fault of our own code. `check` refuses `-w`, each `-Wno-` and what turns off a sanitizer or the guard of the stack.
It refuses `-DNDEBUG` too, also in `defines`: each `assert` goes then. Only the release build of the tools gives it.
It also refuses `-isystem` for a folder of the project, and a kind that leaves out the flags of its language, as `{c}`.
The files of `third_party` and of a source are free, since we do not repair them.

### A build of others

A kind that runs a command, and has no `each`, runs a build tool of others. A kind that only copies compiles nothing, so it is no such build. The checks on syntax trees need the flags of its compiler, to read the code as that build reads it.
So its artifact states in `commands` a `compile_commands.json`. Most build tools can write one. For another one, the project writes a small tool that does it after the build.

```toml
[[artifact]]
name = "sample_plugin"
kind = "sample_build"
sources = ["src/plugin/*.cpp", "src/plugin/*.h"]
commands = "{build}/sample/compile_commands.json"
```

- The build must run before `check`, on each machine. If the file is not there, `check` is red and says so.
- `cl`, `gcc`, `clang` and `zig` can be the compiler. clang reads their flags, also from a response file. A flag that it does not know is a fault.
- A source can have more than 1 command, for example for 2 configurations. The checks read it with each of them.
- A command can name a source of the build that includes several of ours.
- Each source needs a command, and each header compiles alone with the flags of a source near it.
- A header can include a file that the build made. If the header changed after the build, it is a fault until the build runs again.

For that last rule, the build can write the digests of the headers beside the file, as `compile_commands.json.sha256`. It has the form of `sha256sum`: the digest, and the path from the folder of that file. A header with no digest there counts as changed.
With no such file, the rule compares times. A checkout gives new times, and the rule then asks for a build with no need. A copy that keeps old times can hide a change.

my_toolchain compiles the forced headers of such a build itself, into the folder of the build. It does this again when a flag or one of them changes.

### Made files

Give each file that a step makes and a source reads in `inputs`, and include it by its name. The build then makes it first.
A path of such a file in `defines` tells the build nothing, so a clean build can fail.
A compiler takes the first file of a name that it finds. So a made file cannot have the name of a file beside the source or in `include`.

A made file can also be a source, as `{out}/sample/types.c`. Name the output of its maker in `inputs`: the made file itself, or the output beside which the maker writes it. The compile then waits for it. Without that, the file must be there before the build, from a command of yours.

The maker in `inputs` must write that source, and the tools cannot see if it does. An old file can hide this after a change of the maker, and a build after `clean` shows it.
A check of C# lets the build make such a source first, and compiles it with the written files. It does not judge the text of a made source.

### Modules

`[module]` holds the keys that the test modules share. Each `[[modules]]` is 1 of them, with its `name` and what differs.
With `path = true`, a module `load_bad` gives the tests the macro `LOAD_BAD_PATH`, with its file. `BUILT_DIR` and `BUILT_SUFFIX` give the folder and the extension.

## [compose]

Each table `[compose.<name>]` adds headers to the deliverable. An artifact of the kind `file` adds 1 other file, and `beside` adds an output of another part. The outputs and the licenses are there with no table. The licenses are that of the project, of each folder in `third_party`, and of each source in the deliverable.
An artifact brings the code of each source that its settings name, and that of the archives in it. A program of `[tools]` brings none, since it only runs.

If such a program copies text of a source into the output, the step names that file, for example `{sample}/start.js`. Then the deliverable has the source too, with its license.

`build` and `pack` stop if a pattern finds no file, if a named file is not there, and if 2 files get the same name.

| Key | Value |
| --- | --- |
| `from` | Optional. The folder that the patterns start from. The default is the root. |
| `headers` | Optional. The patterns of the public headers. |
| `into` | Optional. The folder of the deliverable that gets them. |
| `part` | The part, in a project with parts. |

## [package]

`pack` builds a small program that uses only the zip. So a header that is missing shows here, and not in the project that takes the zip.

| Key | Value |
| --- | --- |
| `proof` | The source of the program. It starts in the folder of the unpacked package. A package with a header or an archive must have it. |
| `run` | The commands that start the programs of the package. `{package}` is the folder of the unpacked zip. |
| `link` | Optional. The files of other projects that a user of the package must link too. |
| `include` | Optional. The folders with headers of other projects that a user of the package needs too. |

`pack` stops if the package has no proof. `run` starts each program that the zip holds. Such a command claims its end in the words of a case: `docs/cases.md`. It must claim its `status`.

The program is the first word. A program of C# comes after `{csharp_run}`, and a shader after `{slang_run}` and `compute` or `draw`. A file at another place is an argument, and does not count.
Such a program has the time of `[test] timeout`. If it leaves a program behind, `pack` stops.

```toml
[package]
run = [
    { run = ["{package}/greet{exe}", "Ada"], claims = { status = 0, line = ["hello, Ada"] } },
]
```

A program of another target cannot start here. Then `pack` names the target whose machine has to start it, and the gate `test` does that.

`check` refuses a file of the project itself in `link` and `include`. The package must hold that file.

## [parts]

A repository can hold parts that build, test and release apart: `[parts.<part>]`. Then each artifact and each table of `[compose]` names its part.

| Key | Value |
| --- | --- |
| `name` | The name of its zips. |
| `folder` | Its folder in `src`, `include`, `tests` and the documents. |
| `uses` | The parts that it needs. They are built first. |
| `third_party` | The sources and the folders of `third_party` whose license its zip holds. It names each source whose code is in the zip, else `check` is red. |
| `package` | Its proof, with the keys of `[package]`. |

## [build]

| Key | Value |
| --- | --- |
| `staged` | Optional. `true` moves all changed outputs into place at the end. A program that loads them again then never sees a mix of 2 builds. A made source goes into place at once, since its compile reads it there. |
| `job_memory` | Optional. The bytes of memory for 1 job. A machine with less free memory runs fewer jobs. |

## [test]

| Key | Value |
| --- | --- |
| `cases` | Optional. The folder of the cases. The default is `tests/cases`. |
| `timeout` | The seconds that a case can take. For a table, it is the time of 1 row. After it, each program that the case started ends too. The most is 600. `test` names each case that takes more than half of it. |
| `workers` | Optional. How many cases run at the same time. The default is the count of the processors. |
| `memory_floor` | Optional. The bytes of memory that must be free when a case starts. The default is 2 GiB. |
| `thread_start` | Optional. The seconds that a thread can take to start, 60 by default. |
| `uses` | Optional. What 2 runs of the machine cannot share, for example the GPU, with the patterns of the code that uses it. `{ files = [...], slots = 4 }` lets 4 cases of the machine use it at the same time. A case with `slots = "all"` takes all of them. |
| `refusal` | Optional. A pattern of a line with which the program refuses its input. It adds to the texts that `test` knows. |

## [ci]

`[ci.packages]` lists what a runner needs beside the downloads, for each system. `posix` names packages of `apt`, each with its version: `<package>=<version>`.
Use it for what only the system can give, for example the driver of a display. Any other tool of others is a `[[source]]`.

## [check]

| Key | Value |
| --- | --- |
| `layers` | Needed if `src` has 2 folders or more. The levels of the code from the lowest one, each with its folders. A file uses only its own folder and the levels below: *Layers*. |
| `refuse` | Optional. Files with the names of the calls that the code cannot make, 1 on each line. |
| `retired` | Optional. A table of words that the project no longer uses, each with the word to write, or an empty text. |
| `tags` | Optional. More tags for the blocks of code in the documents. |
| `more` | Optional. The own checks of the project, as paths in `tools/`. `check` starts each one with `--root <folder>`, `--target <target>` and a `--set <name>=<value>` for each one of its own, and it fails if its status is not 0. If its answer depends on the target, it reads `--target`. |

### Layers

```toml
[check]
layers = [["src/text"], ["src/reader", "src/writer"], ["src/server", "include"]]
```

2 folders of 1 level do not use each other. Each file of the code is in a level, but not the tests, the tools and the code of others.

## [\<language\>]

A language can have keys of its own. Only C# has some, in `[csharp]`, and most projects need none of them.
The first 2 are for a library of .NET that no artifact makes and no `[[source]]` gives, for example one of an engine.

| Key | Value |
| --- | --- |
| `references` | The patterns of the libraries. |
| `usings` | The namespaces that the compiler of others opens in each file. |
| `rules` | The patterns of the rules that the project adds. They can only find more faults. |

```toml
[csharp]
references = ["{build}/library/bin/Drawing.*.dll"]
rules = ["tools/rules/*.cs"]
```

An own rule is a static class in the namespace `Syntax`, with the name of its file. It has `public static void Read( SyntaxNode node, Report report )`, and calls `report.Add( what, node )`.
The text `what` starts with the name of the rule, for example `"R1 a value has no unit"`. A name or a number of the place is a third parameter, and `{name}` or `{count}` in the text is its place.
It can only add faults. The names of our rules, such as `D1`, are not free.

## [branch_coverage]

`cuts` names the files that declare the faults that a test can turn on. A shipped build has each one as a constant.
`test --branches` then leaves out the code that only such a fault reaches. It still counts all other code.

## [leaks]

`test --leaks` counts what the cases take and do not give back: `docs/languages.md`.
A project adds what its own functions take:

| Key | Value |
| --- | --- |
| `memory` | Functions that give memory for `free`. |
| `pairs` | A function that takes a resource, and the one that gives it back. |
| `kinds` | The same for a value that is no result: `takes` and `gives` name each function with a place. |
| `disposables` | In C#, functions whose result needs `Dispose`. |
| `with` | Files that give more of these keys, for example of a package. |

A place is `result`, `result.<field>`, `<n>` for an argument, `*<n>` for the value behind it, or `*<n>.<field>`. The first argument is 1.

```toml
[leaks.pairs]
os_reserve = "os_release"

[leaks.kinds.module]
takes = { module_new = "*4" }
gives = { module_delete = "1" }
```

If a call can fail and leave `*<n>` as it was, the code clears that value before the call. Else the count reads an old value.

## [fail]

A test can make a call fail. The functions of memory are there with no setting. In C#, these are the functions of `File` that open, read or write.

| Key | Value |
| --- | --- |
| `calls` | A function, and what it gives when it fails, as a text of its language. In C, `a0` is its first argument. In C#, a text that starts with `throw` makes the call throw. |
| `with` | Files that give more `calls`. |

A function that can fail in 2 ways has a table of names. A function with no result has an empty text: a test can hold it, and cannot make it fail.

```toml
[fail.calls]
os_commit = "-1"
sendto = { full = "(errno = EAGAIN, -1)", broken = "(errno = EPIPE, -1)" }
```

## The settings of 1 machine

`.toolchain/config/toolchain.local.toml` can hold 1 table, and git ignores it. A worktree without this file reads the one of its main clone.

| Key | Value |
| --- | --- |
| `[toolchain] store` | The whole path of the store: `docs/toolchain.md`. |
| `[toolchain] folder` | A clone of my_toolchain. Its tools run in place of those of the commit, and each run says so. Use it to try a change of a tool. |
