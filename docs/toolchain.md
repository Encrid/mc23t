# The toolchain

This page tells what each command does, what the tools leave in the output folder, and what CI runs.

A project does not change it: `settings.md` holds the law and each key that a project can state.
Each tool starts with a header that says why it works as it does. Read it before you change the tool.

A PC with Windows needs long paths: give the value `LongPathsEnabled` of `HKLM\SYSTEM\CurrentControlSet\Control\FileSystem` a 1. `fetch` says it if they are off.

## Commands

| Command | Result |
| --- | --- |
| `fetch` | Gets zig and the sources, and writes the hooks of git: one checks each commit message, the other runs `check` before a push. |
| `build` | Builds each artifact, and makes the deliverable. |
| `pack` | Builds, makes the zip and proves that a program can use it. In the zip, `package.txt` gives the name, the target and the version. The version is `--tag`, or `none`. |
| `join` | Makes 1 zip of the zips of all targets of a part. They must have 1 version, and that is `--tag` if you state it. In a project with parts, `--part` or the tag names the part. |
| `test` | Builds, and runs the cases. |
| `check` | Runs each check, and reads the case files as `test` does. Then it names the groups to run for the change. |
| `clean` | Removes the outputs. It keeps the sources, and the seeds that failed. |
| `distclean` | Removes the whole output folder. The store stays: *The store*. |
| `new <folder>` | Makes a project with a license, a readme, and 1 program with its case for each `--language`. |
| `pin <commit>` | Gives the project the tools of a different commit of my_toolchain, and writes the files that come from it. |
| `gate` | Runs what CI runs for a pull request: *The full gate*. |
| `message <file>` | Checks the message of a commit. The hook runs it. |
| `cla` | Reads if an author signed `cla.md`. CI runs it. |

`python project.py <command>` starts each one. `project.py` gets the tools of the commit that the project names, and starts them. It also starts any other tool by its name, for example `python project.py style`.

## Options

A tool refuses each option that it does not use, and tells those that it takes. So no option is lost with no word.
It also refuses a value that means nothing: an unknown target or variable, an empty text, or a count below 1.

`check` gives the target and each `--set` to all of its checks that use them. It fails if none of them does.

| Option | Result |
| --- | --- |
| `--root <folder>` | Works on the project in this folder. |
| `--target <target>` | Builds for this target. The default is this machine. |
| `--part <part>` | Works on 1 part and what it uses. It can come more than 1 time. |
| `--tag <tag>` | Takes the part and the version from the tag of a release. For `pack` and `join`. |
| `--debug` | Uses the values of `[debug]`: no optimization, and all debug information. |
| `--out <folder>` | Puts the output there. The default is `build`. |
| `--set <name>=<value>` | Changes a variable for this run. |
| `--sanitize` | Builds with the pinned LLVM and its sanitizers of memory and behavior. Only on Linux: `docs/languages.md`. |
| `--llvm` | Gets LLVM too. For `fetch`. With `--share <n>/<m>`, `fetch` gets LLVM only if a case of this share states that it needs it, and this machine has sanitizers. |
| `--tests` | Also gets the driver that runs the shaders of the cases and of the package, if the project has shaders. For `fetch`. |
| `--toolchain` | Gets each tool that the tests of my_toolchain itself need. For `fetch`. With `test`, it runs these tests. The first `fetch` on a machine also compiles the C runtime of each target, and that takes some minutes. |
| `--commits <range>` | Checks the messages of these commits. For `check`. |
| `--only <check>` | Runs only the named check. It can come more than 1 time. For `check`. |
| `--leave <file>` | Leaves 1 file out of the deliverable, so a case can prove that its loss is noticed. For `build` and `pack`. |
| `--remote` | Checks the settings on GitHub. For `check`. |

These options are for `new`, and it needs each of them:

| Option | Result |
| --- | --- |
| `--repository <address>` | The address of the project. Its last word is the name, with at most 40 characters. |
| `--holder <name>` | Who holds the rights, in at most 48 characters of ASCII. |
| `--license <license>` | The text of this license goes into the project. |
| `--language <language>` | Adds a program in this language. It can come 1 time for each language, in any order. The first program has the name of the project. Each further one is `<name>_<language>`. |

These options are for `test`:

| Option | Result |
| --- | --- |
| `--group <group>` | Runs 1 group of cases. |
| `-k <text>` | Runs the cases with this text in their name. |
| `--share <n>/<m>` | Runs share `n` of `m`, so `m` machines can test a project together. Each case is in exactly 1 share, with its false variants. The `cost` of the cases divides them: `docs/cases.md`. A share with no case for its machine is a fault: take fewer shares. The run stops without LLVM if a case of the share needs it and this machine has sanitizers. `fetch` with the same share gets it. |
| `--break` | Runs the false variants. Each one must fail. If the true variant did not pass with the same files and seeds, it runs first and must pass. |
| `--masks <n>` | Mixes the false rows of a table in more ways. |
| `--branches` | Fails if a branch of the code did not run, or if a case is not as written. It gives no report if the time limit ended a case. |
| `--leaks` | Fails if a case keeps what the code took, or is not as written. Fails if a file that ran told no counts, or if no case runs a counted file. With `--branches`, 1 run and 1 build give both reports. |
| `--seeds <n>` | Adds new seeds to the rules. |
| `--rounds <n>`, `--workers <n>` | How often the cases run, and how many at the same time. |
| `--copies <n>` | How many copies of each case run at the same time. The default is in [the cases](cases.md#runs-at-the-same-time). |
| `--build` | Builds all that the tests need, and runs no case. With `-k` or `--group`, it builds what those cases need. |
| `--unmeasured` | Lets `--branches` and `--leaks` pass if the groups measure no file. `gate` gives it to them for a change of documents alone. |

## The outputs

| Path | Content |
| --- | --- |
| `build/<target>` | The deliverable. |
| `build/<target>/scratch` | The outputs. |
| `build/<target>/scratch/cases` | A folder for each case that ran. |
| `build/<target>/scratch/failed` | The folder of the last failed run of each case, from its next run on. |
| `build/<project>-<target>.zip` | The package. |
| `build/branches`, `build/leaks`, `build/fail` | The changed copies of the code, and their builds. |

`--debug` and `--sanitize` have folders of their own, so no build removes the output of another.

The reports of `--sanitize` name the file and the line of the fault. It needs no package of the system: `fetch --llvm` gets all of it.

Only 1 run at a time uses `build`. A second one waits, and `clean` stops. A run that a case started goes on, since its parent holds the folder.

A package holds no path of the machine that built it. `pack` reads each file, and stops at such a path. The zip is there only after its proof.

The same files give the same entries on each machine: the names, their order, the times, the rights and the bytes. The packed bytes can differ, since a Python can have another zlib. The comment of the zip is the sum of its bytes, so `join` refuses a zip that changed on its way.

Only a program that starts by itself has the right to run. A file of `beside` has none, also if it is a script. `pack` and `join` refuse `--debug` and `--sanitize`.

## The build

The build compiles only what changed. It hashes the content of each input, so a new time of a file changes nothing.
2 artifacts that compile a file in the same way share its object. A macro of `defines` goes only to the sources that read it.
So a variant with 1 macro compiles only the few files that name it.

The build uses only the zig that `fetch` got, since nobody pins the zig on the path. The cache is in the project, and never in the folder of the user.

The number of jobs follows the machine: the processors, the free memory and the setting `jobs`. The smallest one counts.

### The code that each build adds

Each program and library of Windows gets a random guard of the stack. The library of zig has a fixed one, which an attacker can know.
A library of x86_64 Windows takes the functions of memory from `ntdll.dll`. The object of the compiler for them would add 60 KB to each library.

### Shaders

A program of Slang is 1 file of SPIR-V for Vulkan 1.4, with the names of its entry points. A change of a module builds each shader again that imports it, also through other modules.
slangc checks its SPIR-V before it optimizes. So the build gives the final file to the validator of the same archive, and stops if the validator is not there.
Only `test --branches` builds a shader with counters. Each other run takes the file that ships, byte for byte.

### Floating point

The flag `-ffp-contract=off` keeps a product and a sum apart. Else a processor with a joined instruction gives other bits than one without.
A function that needs the joined form calls `fma`, which gives 1 result on each machine.

## The checks

`check` runs these tools. A fault of the style names its rule in `src/guidelines/`.

| Tool | What it reads |
| --- | --- |
| `project_layout`, `standalone_parts` | The place of each file, and that a part builds alone. |
| `given_files`, `copied_tools` | That a project has the files of the commit that it names, and no copy of a tool. |
| `github_workflows`, `github_settings` | The workflows of my_toolchain, and that the rules of the branches ask for them. |
| `document_links`, `documented_names` | That each name in a document is there, and each public name has a document. |
| `simplified_english`, `repeated_text`, `pseudo_code`, `file_headers` | The text of the documents and the headers. |
| `forbidden_text`, `machine_paths`, `license` | What no file can hold, and what each file must hold. |
| `code_in_trees` | The C and the C++ code: that a compile reads each file and each branch of `#if`, and that each header compiles alone. A shader that takes a branch of a header counts as a compile. |
| `style`, `call_graph` | The C code. |
| `clang_tidy` | The C and the C++ code: a null pointer, a value that nobody wrote and more, on each target. |
| `data_rows`, `data_loops`, `data_memory` | The code of C and C++ together: the tables, the loops over them and the memory, as the section on the data of `code.md` says. |
| `csharp_style` | The C# code: the rules D, S1, L1 and AV2310, the section on the data of `code.md`, and recursion. |
| `csharp_analyzers` | The C# code: the rules AV, CA, CS, IDE and N, with the analyzers of others. |
| `cxx_style`, `cxx_constructs` | The C++ code. |
| `included_headers` | The C++ code: that each header it includes is in the list of the guide. All others are of the project, or of a library that an artifact names. |
| `dropped_results` | The C and the C++ code: that each result of a call is used. |
| `compiler_names` | The C and the C++ code: that A4 allows each name of the compiler, and that code for 1 processor has an `#else` with code. The compilers give the macros of all targets. |
| `signed_bits` | The C and the C++ code: that no number with a sign stands at a bit operator. |
| `tree_rules` | The C and the C++ code: the rules that the text alone does not show: A3, C5 and V4. It also has G4, G5, H1 and V1 for the variables and the names of types. |
| `slang_style` | The shaders in Slang. |
| `shader_branches` | The shaders in Slang: that a compile reads each file and each branch of `#if`, and that each header they include compiles alone in Slang. |
| `python_style` | The tools and the tests. |
| `layers`, `outside_libraries` | The order of the layers, that no circle of files is there, and that 1 folder speaks with each library of others. |
| `stated_names` | That each name in the settings, the cases and the code is there. |
| `environment_variables`, `handwritten_tests` | The tests. |
| `compiler_flags` | That no flag hides a fault. |
| `commit_messages`, `contributor_agreement` | The commits and the pull request. |

The rules of `python_style` stand in its header, since Python has no page.
3 names are of no rule of a style. They tell that a check did not see the whole code:

- X1, from `cxx_constructs`: the C++ code uses a construct that is not in the list of the guide.
- X2, from `code_in_trees` and `shader_branches`: no compile shows a file, a branch of `#if` or a part of the code.
- X3, from `tree_rules`: the compiler sees a function or a structure that the checks of the text do not find. Write its head in the usual form.

`clang_tidy` runs only in CI or by its name, since its archive has 2 GB. It names each source that it does not read, with the reason: a build of others compiles it, or no artifact does.

No rule has an exception. If a rule is wrong for good code, the rule changes for all projects.

## The hook of git

`fetch` writes a hook that checks the message before git makes the commit. A fault after the push would need a new history.
It writes no hook into a folder that other repositories use, and it keeps a hook that a person wrote.

## The downloads

Each archive has a pinned digest, so an address or a mirror cannot give other bytes. An archive of zig comes from a mirror of its community first.
A download goes on after a stop with the bytes that it has.
A project gets only the compilers of the languages that it uses. No tool uses a compiler of the machine.

`test` gets the driver that runs a shader, the first time that a chosen case needs it. The driver comes from Mesa and runs on the processor, so no machine needs a graphics card.
The licenses of the driver and of its libraries are beside them in the store. Nothing of it goes into a package.
MSYS2, the maker for Windows on ARM64, removes a version from its server 1.75 years after the next one. Then `fetch` says so, and [pins.lavapipe] needs a newer version.

## The store

The store is 1 folder that all projects of the machine share. It is `.my_toolchain`, beside the folder of the clone.

| Path | Content |
| --- | --- |
| `commits/<commit>` | The tools of 1 commit. The hash of the commit proves each file, and no run changes one. |
| `archives` | What `fetch` downloads. |
| `zig`, `dotnet`, `slangc`, `llvm` | The compilers, 1 folder for each version and machine. `zig` also holds the names and macros of its headers, which `fetch` writes. |
| `lavapipe` | The driver that runs a shader, with its licenses. |
| `zig-cache` | What zig builds for all projects, for example the C runtime of a target. |
| `macros` | The macros that a compiler of the store gives with no header, for each set of flags. |
| `python` | The compiled form of the tools. |
| `csharp_program` | The program of the tools that reads C#. |

No command removes the store. The newest 4 files with the names of headers and the newest 64 answers in `macros` stay, and all else only grows. Remove the folder when no tool runs, and the next run fills it again.

Make no link in the store to a folder outside of it. The tools write only into their own folders, so they stop at such a link.

## CI

my_toolchain holds the workflows. The files of a project only say when each one runs, and `pin` writes them.

| Workflow | When | What |
| --- | --- | --- |
| `ci.yml` | A pull request | Each gate on each target of the project, 1 job for each. |
| `pull_request.yml` | A pull request | The title and the text. |
| `cla.yml` | A pull request, and a comment on it | The signature of the author. |
| `warm.yml` | A push to a branch of the project | A build that fills the caches for the next pull request. |
| `release.yml` | A tag | The zips, their digests and their provenance. |

The rules of a branch ask for the check `ci / check (<branch>)`. If a pull request gets a different base, close it and open it again.

A `[package]`, in the project or in a part of it, says that the project has releases. The guidelines tell which branches it then has: `pull_request.md`. The only branch of a project gets each gate.

### The full gate

`python project.py gate --into <branch>` runs all that CI runs on this machine. `--gate <gate>` runs only 1 gate:

| Gate | Into | What |
| --- | --- | --- |
| `test` | `dev`, `main` | `check`, `test` and `pack`. |
| `debug` | `dev`, `main` | `test --debug`. |
| `sanitize` | `dev`, `main` | `clang_tidy` and `test --sanitize`. Only C and C++, and only on Linux. |
| `break` | `main` | `test --break --masks all`. |
| `measure` | `main` | `test --branches --leaks`. |

It runs the groups of the changed files only, and stops at a file of the code that has no group.

my_toolchain runs its own tests too: `python project.py test --toolchain`, then `python project.py test --toolchain --break --masks all`. On Linux these tests need bubblewrap (`bwrap`). It lets a planted fault write only into the folder of its test.

In CI, `toolchain.yml` runs them in shares, 1 job for each target and share. Each row of the matrix is 1 job, and no other place states the shares. Each target has its own number of them. The last share of a target also runs `check`. The last job, `toolchain`, is good only if each other job ended with success. A ruleset asks for this job, so a change of the matrix needs no change of the ruleset.

The last version of my_toolchain builds, checks and tests the next one. So the tools learn a new word of the settings in 1 pull request, and the settings of my_toolchain use it in the next one.

A push to `main` only fills the caches, and runs no test. GitHub gives a pull request the caches of its base, and not those of another pull request.

A machine cannot run the tests of another target. It can build them: `fetch --target <target>`, then `test --build --branches --leaks --target <target>`.

The job that publishes a release runs no code of the project, since only it has the right to write.
