# .toolchain/project.toml

`.toolchain/project.toml` holds `[project]`, `[test]` and `[ci]`.
The other values are in the files of `.toolchain/config`, one file for each concern.
The files are `artifacts.toml`, `modules.toml`, `targets.toml`, `kinds.toml`, `sources.toml`, `variables.toml`, `package.toml`, `checks.toml`, `resource_leaks.toml`, `failing_calls.toml` and `build.toml`.
zig, the compiler flags and the limits of the style are in `toolchain.toml`.
The tools read every file as one configuration.

- A table of a file adds its keys to the table of another file that has the same name.
- If two files give the same list of tables, for example `[[source]]` or `[[artifact]]`, the list holds the tables of the two files.
- If two files give the same key, the tools stop: `<file> states <key>, and <file> states it too`.
- A file of a project cannot change a value of `toolchain.toml`. Do not change `toolchain.toml`.
- `[project] targets` picks the targets of the project from `toolchain.toml`. It changes no value of that file.

Each section of this document gives the keys of one table.
For example, these lines make a program from the sources of `src`:

```toml
[[artifact]]
name = "hello"
kind = "program"
sources = ["src/*.c"]
```

## Variables

A text of the configuration can contain variables.
A variable is a name in braces, for example `{root}`.
The tools replace each variable with its value before they use the text.
A value can also contain variables.

The tools give these variables:

| Variable | Value |
| --- | --- |
| `{root}` | The folder of the project. |
| `{build}` | The output folder, as `.toolchain/docs/shared.py.md`, *Variables*, gives it. |
| `{dist}` | The deliverable folder of the target, `<build>/<target>`. |
| `{out}` | The scratch folder of the target, `<dist>/scratch`. |
| `{target}` | The name of the target. |
| `{home}` | The name of the target of this machine. |
| `{python}` | The Python program that runs the tool. |
| `{zig}` | The zig program. |
| `{macos_sdk}` | The SDK of macOS that `xcrun --show-sdk-path` gives on a macOS host. A text that uses it on another host, or when `xcrun` gives no path, stops the tool. |
| `{paths}` | The `*_PATH` macros of the test libraries, as `.toolchain/docs/build.py.md`, *Modules*, tells. |

A case has more variables: `docs/contributing/tests.md`, *Variables* gives them.
Each key of `[targets.<target>]` is also a variable, for example `{exe}`, `{library}` and `{system}`.
Each key of `[variables]` is a variable.
Each source, each dependency and each tool is a variable too.
A path in a variable uses `/` as the separator, on all systems.

A variable can have a list as its value.
If a list variable is a full item of a list, the items of the variable replace it.
If a list variable is a part of a text, give a separator after a colon.
For example, in the TOML text `'{manifest:\0}'`, the separator is the two characters `\0`.
In the TOML text `"{manifest:\u0000}"`, the separator is the character with the code 0.

The tools stop if a variable has no value: `no variable {<name>} for <text>`.
They also stop if a list variable is a part of a text, and has no separator.

## [project]

| Key | Value |
| --- | --- |
| `name` | The name of the project. The title of `readme.md`, `package.txt` and the zip of `pack` take it. |
| `template` | Optional. Only the template states `true`. A project that copies the template removes the key. |
| `license` | The SPDX name of the license, for example `AGPL-3.0-only`. The file `license` holds its text: `.toolchain/docs/license.py.md`. |
| `notice` | The lines of the legal notice: *The legal notice*. |
| `targets` | The targets of the project: a list of names of `[targets]` of `toolchain.toml`, for example `["x86_64-windows-gnu", "x86_64-linux-gnu"]`. A target that the project adds is named in the list too. |

If `name` is empty, the tools that need it stop: `.toolchain/project.toml: write the name of the project in [project] name`.
`simplified_english.py` writes the same line as a fault, and still reads each document.
With `template = true`, `simplified_english.py` accepts the empty name while the title of `readme.md` is `# Project Name`, the title of the template.
When the readme names a project, it writes a fault: `.toolchain/docs/simplified_english.py.md`, *The readme*.

The tools see only the targets of `targets`. Thus a build, a fetch, the matrices of the workflows and the zips of a release have only these targets.
A port to one more target is one more name in `targets`, and one more row in each matrix: `.toolchain/docs/github_workflows.py.md`, *The check*.
Each project states its targets. A folder with no `.toolchain/project.toml` is no project, and the tools see each target there.
The tools stop with these faults:

- `.toolchain/project.toml: write the targets of the project in [project] targets`, if the project has no `targets`.
- `[project] targets: <name> is not a target of the toolchain`, for a name that `[targets]` does not have.
- `[project] targets: <name> comes 2 times`, for a name 2 times in the list.

`test --toolchain` and `fetch --toolchain` see each target of `toolchain.toml`, because they test the toolchain itself.

### The legal notice

`notice` holds the lines that start each file of code. `forbidden_text.py` and `style.py` check each file against them.

```toml
notice = ["SPDX-FileCopyrightText: <year> <holder>", "", "SPDX-License-Identifier: AGPL-3.0-only"]
```

- `<year>` is the year of the first version of the file: four digits, or two years with a `-` between them.
- `<holder>` is a holder of the rights in the file.
- The line of the copyright can come more than one time, one line for each holder.
- The other lines are the same in each file.

A file of Python writes each line after `# `, and an empty line as `#`.
A file of C writes the lines between `/*` and `*/`, each line after `** `, and an empty line as `**`.
The license of the code of another holder stays in `third_party/<source>/license`, beside its code.

## [variables]

Each key of `[variables]` is a variable.
A key must not have the name of a variable that the tools give, or of a key of a target.
`toolchain.toml` gives the keys `language`, `optimize`, `float` and `jobs`.
With `--debug`, each key of `[debug]` in `toolchain.toml` replaces the variable with the same name.
`--set <name>=<value>` replaces the value of a key of `[variables]`.

## [tools]

Each key of `[tools]` is the name of a program, and its value is the path of the program.
The path does not include the extension of the program. The tools find the extension.
The tools stop if a program is not there.

## [[source]]

A source is an archive of files that a different maker publishes, for example the source code of a program.
Put the patches of a source and its licence into `third_party/<source>`.

| Key | Value |
| --- | --- |
| `name` | The name of the source. The variable `{<name>}` is its `top` folder, in its `into` folder. |
| `url` | The address of the archive. A text with no `://` names a file of the project. |
| `sha256` | The SHA-256 digest of the archive. |
| `into` | The folder that gets the files, for example `{build}/third_party/<source>`. |
| `top` | Optional. The folder of the archive that holds the files. It can hold variables, for example `{target}`. |
| `patches` | Optional. The patches, as files of the project, in the order that `fetch` applies them. |

For example:

```toml
[[source]]
name = "sample"
url = "https://example.org/sample-1.0.tar.gz"
sha256 = "<digest>"
into = "{build}/third_party/sample"
top = "sample-1.0"
patches = ["third_party/sample/fix.patch"]
```

The command `fetch` does these steps for each source:

1. It removes the files of the `into` folder, and downloads the archive into the folder.
2. It stops if the archive does not have the digest of the source.
3. It unpacks the archive, and deletes it.
4. It applies each patch to the files of the `top` folder, in the order of the list.
5. It writes `fetched.txt` into the `into` folder. The file holds the digest of the archive and of each patch: `.toolchain/docs/fetch.py.md`, *Sources*.

A patch applies only if each line of its context is in the file, at the line that the patch gives.
A patch can end its lines as Windows does or as Linux does.
`fetch` stops if a patch does not apply.
If `fetched.txt` holds the digests of the configuration, `fetch` does not download the archive again.
The commands `build`, `pack` and `test` do not download a source.
They stop if `fetched.txt` does not hold the digests of the configuration.

The archive of a release of a part has a folder for each target: `.toolchain/docs/github_workflows.py.md`, *The release*.
With `top = "{target}"`, one source with one digest takes such an archive for all the targets.
Its variable is the folder of the target of the build:

```toml
[[source]]
name = "sample"
url = "https://example.org/sample-0.1.0/Sample.zip"
sha256 = "<digest>"
into = "{build}/third_party/sample"
top = "{target}"
```

## [[dependency]]

A dependency is a folder of files that a different project makes.
Each dependency has a list of its files. A line of the list is `<key> <value>`, or `<digest>  <file>`.
The `package.txt` of a different project is such a list.

| Key | Value |
| --- | --- |
| `name` | The name of the dependency. The variable `{<name>}` is its `into` folder. |
| `from` | The folder that has the files. |
| `list` | The list of the files, in `from`. It can hold variables. A whole path names a list outside `from`, for example a list of the project for files that each developer puts in `from`. |
| `into` | The folder that gets the copies. |
| `make` | Optional. A command that runs before the tools read the list. |
| `optional` | Optional. If it is `true` and the folder `from` or the list is not there, the tools do not take the dependency, and continue. |

For example, this dependency takes the package of a project beside this project:

```toml
[[dependency]]
name = "sdk"
from = "../sdk/build/{home}"
list = "package.txt"
into = "{build}/taken/sdk"
```

The tools copy the files of each dependency into its `into` folder.
They copy a file only if the copy is not there, or if the copy is different.
They stop if a file does not have the digest that the list gives.
They also stop if two dependencies do not agree, as each `[[agree]]` tells.
In these two cases, the tools do not change a file.

## [[agree]]

| Key | Value |
| --- | --- |
| `keys` | The keys that must have the same value, as `<dependency>.<key>`. The tools ignore a dependency that they did not take. |
| `length` | The number of characters at the start of each value that the tools compare. |

## [kinds.\<kind\>]

A kind gives the steps that make an artifact.
`toolchain.toml` gives the kinds `program`, `library`, `archive` and `file`.
`.toolchain/project.toml` can add more kinds.

| Key | Value |
| --- | --- |
| `output` | The name of the file of an artifact. |
| `steps` | The steps that make an artifact. |
| `each` | Optional. One step that runs once for each source, before `steps`: *Each source*. |
| `always` | Optional. `true` if `steps`, but not `each`, run on each build: `.toolchain/docs/build.py.md`, *The graph*. |
| `unlinked` | Optional. The steps when one of the files of `link` is missing. |
| `flags` | Optional. The flags of the compiler that the kind adds to each of its artifacts. They can contain variables, also the variables of the artifact, for example `{manifest}`. |

A step does one of these actions:

| Key | Action |
| --- | --- |
| `run` | Runs a command, in the folder of the project or in the folder `cwd`. |
| `cwd` | Optional. The folder where `run` runs. It can hold variables. A relative path is from the folder of the project. |
| `section`, `text` | The name and the text of the custom section that the step writes into a WebAssembly artifact. |
| `contains` | Makes sure that the bytes of the artifact contain this text. |
| `copy` | Copies the first file to the second file. |
| `rename` | Moves the first file to the second file. |

In a step with `cwd`, `{sources}`, each folder of `{include}`, `{output}`, `{objects}`, `{link}` and `{archives}` are whole paths, and so are the caches of zig.
Each other relative path of the command is a path from `cwd`.
For example, a command that runs in the folder of a library can link it by its bare name.

The steps can use these variables of the artifact:

| Variable | Value |
| --- | --- |
| `{name}` | The name of the artifact. |
| `{output}` | The file of the artifact. |
| `{work}` | The start of the name of a temporary file: `{out}/obj/` and the path of `{output}` in `{out}`. Thus 2 artifacts with 1 name have their own files. |
| `{sources}` | The files that match the patterns of `sources`. |
| `{defines}` | Each item of `defines`, after `-D`. |
| `{include}` | Each folder of `include`, after `-I`. |
| `{flags}` | The items of `flags` of the kind, then the items of `flags` of the artifact. |
| `{link}` | The files of `link`. |
| `{archives}` | The files of `archives`. |
| `{manifest}` | The items of `manifest`. |
| `{objects}` | With `each`, the object of each source. |

### Each source

With `each`, the kind compiles each source alone. Then its `steps` make the artifact from `{objects}`.
`each` is one step with `run`. Its command can use the variables of the artifact, and these 3 variables:

| Variable | Value |
| --- | --- |
| `{source}` | The source. |
| `{object}` | The file of the object of the source. |
| `{deps}` | The file where the compiler writes the headers that the source reads, for example after `-MD -MF`. |

Each source is a step of the graph.
Then a change of one source or of its headers runs only its own step and the `steps` of its artifact.
`.toolchain/docs/build.py.md`, *The graph*, tells the graph.
A kind with no `each` is one step of the graph, and a header is no input of it.

## [targets.\<target\>]

`toolchain.toml` gives five targets, and `.toolchain/docs/toolchain.toml.md` describes their keys. `[project] targets` picks the targets of the project.
`.toolchain/project.toml` can add more keys to a target. Each key of a target is a variable.

## [build]

A project writes `[build]` in `build.toml` of `.toolchain/config`.

| Key | Value |
| --- | --- |

## [[artifact]]

An artifact is a file that the build makes, for example a program, a library or a copied file.

| Key | Value |
| --- | --- |
| `name` | The name of the artifact. It can contain variables, for example `{system}`. 2 artifacts that make the same file are refused, unless they are of 2 parts and neither is a test artifact. |
| `kind` | The kind of the artifact. |
| `sources` | The patterns of the sources, from the folder of the project. |
| `include` | Optional. The folders of the headers. |
| `defines` | Optional. The macros, without `-D`. |
| `flags` | Optional. More flags of the compiler, for example `-fvisibility=hidden` or `-lm`. They come after the sources and the files of `link`. They can contain variables. |
| `link` | Optional. The files that the artifact links. |
| `archives` | Optional. The static libraries that a kind links apart from `link`, with `{archives}`. Of the kinds of the toolchain, only `wasm_module` uses `{archives}`: it links the archives into the module, and merges the accessors of `link`. `zig build` makes each archive that a different artifact makes before this artifact, as for `link`. |
| `inputs` | Optional. The files that another artifact of the build makes, which the sources read, for example with `#embed`. `{inputs}` holds each folder after `-I` and after `--embed-dir=`, the search paths of `#include` and `#embed`. `zig build` makes each one before this artifact. Include a made header by its name. An input is no file of `link`, and the deliverable does not hold it. |
| `beside` | Optional. The files to copy into the folder of the artifact. |
| `manifest` | Optional. A list of texts for the steps. |
| `folder` | Optional. The folder of the artifact, in the output folder of the target. |
| `target` | Optional. The target of the artifact, if it is not the target of the build. |
| `variants` | Optional. The variants. Each variant has a `name`, and can have the other keys and `unstamped`. |
| `test` | Optional. `true` for an artifact that only the tests use. Only the command `test` makes it, and `package.txt` does not list it. Thus `pack` does not put it into the zip. |
| `path` | Optional. `true` for a test library that a case loads by a `*_PATH` macro. `.toolchain/docs/build.py.md`, *Modules*, tells it. |
| `part` | Only in a project with parts. The part of the artifact: *[parts]*. |

A variant is a copy of the artifact with a different name and some different keys.
A variant with `unstamped = true` does not do the `section` steps.
An artifact with a `target` gets the keys of that target and the variable `{target}`, for example `{exe}` and `{triple}`.
`.toolchain/docs/build.py.md`, *Artifacts*, tells where its output goes, and when the `unlinked` steps run.

Thus a build for a different target can compile the sources, and not link them.
If the kind has no `unlinked` steps, the tools stop.
The command `test` stops if an artifact is not linked.

## [module] and [[modules]]

`[module]` holds the keys shared by the built test modules.
`[[modules]]` lists each one. A row adds a `name`, what differs from the shared keys, and `path = true` to expose a `*_PATH` macro.
`.toolchain/docs/build.py.md`, *Modules*, gives the rest.

## [compose]

`[compose]` tells what the deliverable holds, beside the artifacts that the build makes.
Each table of `[compose]`, for example `[compose.base]`, adds its files.
`.toolchain/docs/build.py.md`, *The deliverable*, tells how `build` composes it.

A table of `[compose]` has these keys:

| Key | Value |
| --- | --- |
| `from` | Optional. The folder that the patterns of `headers` start from, for example a folder of a source. A relative path is from the folder of the project. `.toolchain/docs/build.py.md`, *The deliverable*, tells its variables. The default is the folder of the project. |
| `headers` | Optional. The patterns of the public headers, from the folder `from`. The deliverable keeps the path of each header below that folder. |
| `into` | Optional. The folder of the deliverable that gets the headers. It can hold variables. The default is the top of the deliverable. |
| `assets` | Optional. The files from the scratch folder, for example a file that a step of a kind makes. |
| `part` | Only in a project with parts. The part of the table: *[parts]*. |

With no table, or with empty keys, the deliverable holds only the artifacts and the licences.
For example, this table puts the headers of a fetched library into the folder `include/sample` of the deliverable:

```toml
[compose.sample]
from = "build/third_party/sample/{target}"
headers = ["include/sample/*.h"]
```

This table puts the headers of `include/video` into the folder `include` of the deliverable, so `include/video/<name>.h` becomes `include/<name>.h`:

```toml
[compose.video]
from = "include/video"
headers = ["*.h"]
into = "include"
```

## [parts]

A project can have parts, for example a family of modules in one repository.
Each part builds, tests, packs and releases alone, with `--part <part>`: `.toolchain/docs/project.py.md`, *Parts*.
`[parts.<part>]` states the part `<part>`. The name `<part>` is in snake_case.
Its key `folder` gives the folder of the part in `src`, `include`, `docs/extern`, `docs/intern`, `tests` and `tests/cases`.
Each part has a readme, `docs/usage/<folder>.md`, and the release of the part holds it as `readme.md`.

| Key | Value |
| --- | --- |
| `name` | The name of the zips of the part, in place of `[project] name`, for example `Sample-Video`. |
| `folder` | The folder of the part under each folder of the project, for example `video` or `media/video`. Each segment is in snake_case. |
| `uses` | The parts whose artifacts the part uses in the output folder, for example a library that it links. A build of the part also makes them, before the artifacts of the part. Write `[]` for a part that uses no part. |
| `third_party` | The folders of `third_party` whose licence the zip of the part holds. Write `[]` for a part that ships no work of a different maker. |
| `package` | Optional. The package proof of the part: a table with the keys `proof`, `link` and `include`, as `[package]` has. `.toolchain/docs/build.py.md`, *The package proof*, tells them. |

In a project with parts, each artifact and each table of `[compose]` states its part, with the key `part`.
A project can put the tables of each part into its own file in `.toolchain/config` or in a folder of it, for example `video.toml`:

```toml
[parts.video]
name = "Sample-Video"
folder = "video"
uses = ["sdl3"]
third_party = []

[parts.video.package]
proof = "tests/video/package/proof.c"

[compose.video]
part = "video"
from = "include/video"
headers = ["*.h"]
into = "include"

[[artifact]]
name = "sample_video"
kind = "library"
part = "video"
sources = ["src/video/*.c"]
include = ["include/video"]
link = ["{out}/SDL3{library}"]
```

The tools stop with these messages:

- `<name> states no part, and the project has parts`, for an artifact or a table of `[compose]` with no `part`.
- `<name> states the part <part>, and [parts] does not have it`, also in a project with no `[parts]`.
- `[parts.<part>] states no <key>`, if `name`, `folder`, `uses` or `third_party` is not there.
- `[parts.<part>]: a part has no key <keys>`, for a key that the table above does not give.
- `no part <part>; the parts: <parts>`, if `--part` or `uses` names a part that `[parts]` does not have.
- `the uses of the parts make a cycle: <parts>`, if a part uses itself, directly or through a different part.

`python project.py check` stops with these messages too: `.toolchain/docs/project_layout.py.md`, *The parts*.
A project with no `[parts]` states no part, and each command acts on the full project.
`.toolchain/docs/build.py.md`, *Parts*, tells how the tools check and keep the parts.

## [test]

`docs/contributing/tests.md`, *The settings* gives the keys of `[test]`.

## [ci]

| Key | Value |
| --- | --- |
| `packages` | Optional. The packages of `apt` that a runner of Linux needs for the cases, each with its version: `<package>=<version>`. The default is an empty list. |

For example:

```toml
[ci]
packages = ["xvfb=2:21.1.12-1ubuntu1.4"]
```

## [check]

| Key | Value |
| --- | --- |
| `unicode` | Optional. The paths of the files that can hold text that is not ASCII. A path can contain `*`. The default is an empty list. |
| `guides` | Optional. The names of the guides that the project adds to `docs/contributing`, beside the guides of the repository `mc23t`, for example `timings.md`. `.toolchain/docs/project_layout.py.md`, *The paths* allows them. |
| `tags` | Optional. The tags of blocks of code that the project adds to `[simplified_english] tags` of `toolchain.toml`, for example `python`. `.toolchain/docs/simplified_english.py.md`, *Blocks of code* tells the check. |
| `retired` | Optional. A table of the retired words of the project. A key is a retired word, and its value is the word to write, or an empty text. `.toolchain/docs/forbidden_text.py.md`, *Retired words* tells the check. |
| `makes` | Optional. A table: each key is a macro whose call makes a public name of its first argument. The value is the end that the name gets, or an empty text. `.toolchain/docs/documented_names.py.md`, *The public names* tells the check. |
| `init` | Optional. The paths of the files of the start of a program, with `*`. Only these files take memory: the rule A6 of `docs/contributing/coding_style.md`. The default is an empty list. `.toolchain/docs/call_graph.py.md` tells the check. |
| `refuse` | Optional. The paths of the lists of the calls that the code must not make, with one name on each line. A path can hold variables. The default is an empty list. `.toolchain/docs/forbidden_text.py.md`, *Refused calls* tells the check. |
| `files` | Optional. The paths of the files that the layout of the project needs, beside the files of `.toolchain/docs/project_layout.py.md`, *The paths*. |
| `folders` | Optional. The folders whose files the layout allows, for example `content`. Each one must hold a file. The names of their files are still in snake_case. |
| `ignore` | Optional. The folders that no check reads, for example the assets of a different tool. `.toolchain/docs/shared.py.md`, *The files of the project*. |
| `without` | Optional. The parts of the template that the project does not have: `contributor_agreement`, `license` or `github_workflows`. `.toolchain/docs/check.py.md`, *Without* tells what each one removes. |

For example:

```toml
[check]
unicode = ["docs/extern/names.md"]
refuse = ["{sample}/gaps.txt"]
files = ["plugin.json"]
folders = ["content"]
ignore = ["unreal"]
without = ["contributor_agreement", "github_workflows"]

[check.retired]
utilise = "use"
whilst = ""

[check.makes]
SAMPLE_MAKE_TYPE = ""
SAMPLE_MAKE_DESC = "_desc"
```

## [copied]

The files and the parts of the tools that must keep the text that the toolchain tests, each with its hash: `.toolchain/docs/copied.py.md`.

## [[machine_paths.exception]]

An exception lets a file hold a path of a machine, for `checks/project/machine_paths.py`.
A project writes it in `checks.toml` of `.toolchain/config`.

| Key | Value |
| --- | --- |
| `paths` | A list of the paths of the files. A path can contain `*`, which matches in 1 folder and does not cross a `/`. |
| `texts` | A list of the made-up paths that the files may hold, each as it starts in the file. Each is a whole path, with its drive or its root, a separator after it, and 1 name or more. Write the colon as `\u003A`, so that the config holds no such path. |
| `keys` | In place of `texts`: a list of the keys of a TOML file, such as `engine.path`, whose values are settings of each machine. Each path on the lines of such a key is excused. |
| `why` | The reason the files hold such a path. |

An exception states `texts` or `keys`, not both.

For example:

```toml
[[machine_paths.exception]]
paths = ["tests/cases/library.toml"]
texts = ["Q\u003A/no-such-library"]
why = "A case claims a made-up path of a library, which no machine holds."
```

`.toolchain/docs/machine_paths.py.md`, *Exceptions*, tells the faults of an exception.

## Exceptions

An exception lets a path break one rule. `core/check_exceptions.py` reads each table of exceptions in one way.
Each exception has the 3 keys `rule`, `path` and `why`. A table can take more keys:

| Table | Its rules | Its paths | Its other keys |
| --- | --- | --- | --- |
| `[[style.exception]]` | A rule of `docs/contributing/coding_style.md`, for example `F4`. | A file of C. It can end with `:` and the name of a function. | None. |
| `[[repeated_text.exception]]` | `repeats`: `docs/contributing/documentation_style.md`, *Each fact in one place*. | The documents that can share passages. | None. |
| `[[branch_coverage.exception]]` | `branches`: `docs/contributing/tests.md`, *The branches*. | A file of `src` or `include`. | `line`, `col` and `side` name the branch. With the side `macro` and no `line` or `col`, it names each branch of the file in a macro. With the side `file`, it names the file itself. `system` and `may_reach` are optional. |
| `[[resource_leaks.exception]]` | `leaks`: `docs/contributing/tests.md`, *The leaks*. | A file of cases. | `kind` names the kind of the resource. `case` and `system` are optional. |
| `[[environment_variables.exception]]` | `environment`: `docs/contributing/tests.md`, *The environment*. | A file of `tests` that reads a variable, or a file that sets one. | `sets` lists the variables that the file sets. With no `sets`, the exception is for the reads. |

| Key | Value |
| --- | --- |
| `rule` | The rule that the exception excuses. |
| `path` | The path of the files. It can contain `*`, `?` and `[...]`. |
| `why` | The reason for the exception. |
| `line` | A whole number: the line of the branch. |
| `col` | A whole number: the column of the branch. |
| `side` | `true`, `false`, `function`, `case`, `macro` or `file`: `.toolchain/docs/branch_coverage.py.md`, *Exemptions*. |
| `system` | The system that the exception applies on, for a branch or a resource that only one platform has. With no `system`, the exception applies on each system. |
| `may_reach` | `true` or `false`. `true` for a branch that some runs reach, by an order outside the code: `.toolchain/docs/branch_coverage.py.md`, *Exemptions*. |
| `kind` | The kind of the resource: `memory`, the function that takes the resource of a pair, or a kind of `kinds`. |
| `sets` | A list of names of variables: `.toolchain/docs/environment_variables.py.md`, *Exceptions*. |
| `case` | The name of the case. It can contain `*`. With no `case`, the exception applies to each case of the file. |

For example:

```toml
[[style.exception]]
rule = "F4"
path = "src/parse.c:parse"
why = "The table of the grammar is one long function."

[[style.exception]]
rule = "N1"
path = "src/sdl/*.c"
why = "SDL builds it with -std=gnu11."

[[repeated_text.exception]]
rule = "repeated_text"
path = "docs/contributing/coding_style*.md"
why = "Each coding guide states each of its rules in full, for a reader of one language."

[[branch_coverage.exception]]
rule = "branch_coverage"
path = "src/own.c"
line = 23
col = 9
side = "true"
why = "A wasm32 memory holds at most 65536 pages, which is the reserve, so a grow never exceeds it."

[[resource_leaks.exception]]
rule = "resource_leaks"
path = "tests/cases/os.toml"
case = "a library with no unload stays open"
kind = "os_lib_open"
why = "A backend library that cannot unload stays open, and the next world uses it."

[[environment_variables.exception]]
rule = "environment_variables"
path = "tests/cases/render.toml"
sets = ["VK_INSTANCE_LAYERS"]
why = "The loader of Vulkan takes its layers only from the environment."
```

The check of each table reports each fault of its exceptions at the file and the line of the exception, for example `.toolchain/config/checks.toml:6`:

- `<file>:<line>: the exception has no key <keys>`: a key that the table does not take.
- `<file>:<line>: the exception for '<path>' states no <key>`: `rule`, `path` or `why` is not there, or is empty.
- `<file>:<line>: the exception for '<path>' has a <key> that is not <kind>`: for example a `line` that is not a whole number.
- `<file>:<line>: the exception for '<path>' names the rule <rule>, and [[<table>.exception]] takes <rules>`.
- `<file>:<line>: <rule> the exception for '<path>' excuses nothing`: the exception excuses no fault. Thus no exception stays after its reason or its file goes.

An exception with a fault excuses nothing. An exception with a `system` is checked only on that system.

`toolchain.toml` holds the exceptions of the code of the toolchain, for example of `testing/runtime`.
Each such exception applies only to a root that holds a file of its path. Thus a case with a small project does not report it as stale.

### The entries of `env_exempt.toml`

Before `[[environment_variables.exception]]`, the file `env_exempt.toml` of `tests/shared` held these exceptions. Move each entry when the project moves to `my_toolchain`, then delete the file:

| The old entry | What it becomes |
| --- | --- |
| `[[read]]` with the `name` of a variable that only the tools read, for example `C23_LEAKS` or `GITHUB_TOKEN` | Nothing. The tools are no files of the project, so its check does not read them. |
| `[[read]]` with the `name` of a variable that a file of `tests` reads | 1 `[[environment_variables.exception]]` for each file that reads it. `path` is the file, and `why` stays. |
| `[[read]]` with a `file` of `tests` | 1 `[[environment_variables.exception]]`. `path` is the `file`, and `why` stays. |
| `[[set]]` with the `name` of a variable | 1 `[[environment_variables.exception]]` for each file of cases that sets it. `path` is the file, `sets` holds the `name`, and `why` stays. |

Run `python project.py environment_variables`. It names each read and each set that has no exception, and each exception that excuses nothing.

## [branches]

| Key | Value |
| --- | --- |
| `cuts` | The files that declare the cuts of the project, for example `["src/cuts.h"]`: `.toolchain/docs/fault_switches.py.md`. With no `cuts`, `--branches` leaves out no branch of a cut. |

If the project has no such file, the run ends with `.toolchain/project.toml: [branch_coverage] cuts names no file: <file>`.

## [resource_leaks]

`[resource_leaks]` names the functions that `test --leaks` counts, in addition to `malloc`, `calloc`, `realloc`, `aligned_alloc`, `strdup`, `strndup` and `free`.
A project writes it in `resource_leaks.toml` of `.toolchain/config`.

| Key | Value |
| --- | --- |
| `memory` | The functions that take memory, which the code gives back with `free`. |
| `pairs` | A table: each key is a function that takes a resource, and its value is the function that gives it back. |
| `kinds` | A table of kinds. Each kind has `takes` and `gives`: tables from the name of a function to a place, or to a list of places. |
| `with` | The files that give more `memory`, `pairs` and `kinds`, each in a table `[resource_leaks]`. The variables of the build are replaced in each path. |

For example:

```toml
[resource_leaks]
memory = ["os_path_whole"]

[resource_leaks.pairs]
os_reserve = "os_release"
os_lib_open = "os_lib_close"
```

A kind names its functions at their places, for example a module that a call writes through its fourth argument:

```toml
[resource_leaks.kinds.wasmtime_module]
takes = { wasmtime_module_new = "*4" }
gives = { wasmtime_module_delete = "1" }
```

A project that uses a package can name the file of the package: `with = ["{package}/leaks.toml"]`.
`.toolchain/docs/resource_leaks.py.md` tells what a function of a pair must give and get. `.toolchain/docs/resource_leaks.py.md`, *The places*, tells the places of a kind.

## [failing_calls]

`[failing_calls]` names the functions that a case can make fail, in addition to `malloc`, `calloc`, `realloc`, `aligned_alloc`, `strdup` and `strndup`: `docs/contributing/tests.md`, *Failed calls*.
A project writes it in `failing_calls.toml` of `.toolchain/config`.

| Key | Value |
| --- | --- |
| `calls` | A table: each key is a function, and its value is the value that a failed call gives, as a text of C. `.toolchain/docs/failing_calls.py.md`, *The calls*, tells the value of a `void` function. |
| `with` | The files that give more `calls`, each in a table `[failing_calls]`. A path can hold the variables of the build. |

For example, a project names two functions of a different project, and the file of a package:

```toml
[failing_calls]
with = ["{package}/fail.toml"]

[failing_calls.calls]
os_commit = "-1"
os_lib_open = "nullptr"
```

`.toolchain/docs/failing_calls.py.md` tells how a call fails.
