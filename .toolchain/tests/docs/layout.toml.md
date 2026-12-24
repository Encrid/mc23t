# .toolchain/tests/cases/layout.toml

The group `layout` checks `.toolchain/tools/layout.py`.
The first 2 cases run `layout.py` as a command on a project in `{case}/project`. The last 2 cases are rule cases and tables: `.toolchain/tests/data/layout/rules.py <root> <seeds> <case>`.

## The commands

Each command case writes a project into `{case}/project` with `files`, and runs `layout.py` on that project.
Each file of a project is empty. The project has a `.toolchain/project.toml`, because `config` reads it.
The false variant of `a path that the layout does not allow` runs `layout.py` on `{case}/fixed`, which holds the project without that path.

The project of the case `a full project` has these files, and the document of each file that needs one:

| Folder | Files |
| --- | --- |
| The root, `.github` and `docs/contributing` | Each other file that the layout needs, and `.github/workflows/toolchain.yml`, which it allows. |
| `.toolchain` | `project.toml`, `toolchain.toml`, `header.txt`, `tools/check.py`, `docs/check.py.md`, `runtime/move.c`, `runtime/move.h`, and the case file `tests/cases/Any Name.toml`. |
| `tools` | `release.py`, with its document `docs/tools/release.py.md`. |
| `src` | `sample.c` and `net/socket.c`. |
| `include` | `sample.h`. |
| `third_party/sample` | `fix.patch` and `LICENSES/AGPL-3.0-only.txt`. |
| `include`, `src`, `docs/extern` and `docs/intern` | `.gitkeep`. |
| `tests` | `Any Name.txt`. |

| Case | Claim | False variant |
| --- | --- | --- |
| a full project | `layout.py` writes `no fault in 42 files`, and ends with 0. `ours` leaves out the files of `tests` and of `.toolchain/tests`, such as `tests/Any Name.txt`, which is not in snake_case. | The project also has `notes.txt`. |
| a path that the layout does not allow | `notes.txt: the layout does not allow this file`, and the command ends with 1. | No `notes.txt`. |

## The rules

```sh
python .toolchain/tests/data/layout/rules.py <root> <seeds> <case>
```

Each line of the input is a class, then a space and a mode for the false input. Each row runs 1 class.
All rows of a table run in 1 process. `rules.py` loads the tools of `<root>` with the cut of the mode applied to 1 file in memory, and loads them again only when the cut changes.
If that file no longer holds the text of the cut, it writes `the cut <mode> finds no text of <file> to change`. Then the false row passes, and `test --break` names it.
`rules.py` makes the projects of a class 1 time in each process, and computes a class 1 time for each cut. Thus the rows with the input of 1 class share 1 run.
For each seed, a class makes its inputs with xorshift, gives `faults` of `layout.py` a project and a set of paths, and keeps the faults of its rule. It compares them with a model of the rule.
It writes `seed <n>: <rule>: <fault>` for each fault of a generated input, and `the forced <class>: <fault>` for each fault of a forced input.
Then it writes `the reach of <kind>: <n>` for each kind (the count of the inputs that hold the kind), `the forced <class>: <n> faults` for a class with forced inputs, and `the <class>: <n> seeds, <n> fail`. It also writes the line `inputs:`.
A row claims 0 faults, and a reach of 1 or more for each kind of its class.
A project holds `.toolchain/project.toml` with its `[check]` and `[parts]`, and the documents of its paths. The other paths need not be there, as `faults` reads only the documents.

| Class | Inputs | Rule | Kinds |
| --- | --- | --- | --- |
| `needs` | 3 projects for each seed. `[check] without` holds some of `cla`, `license` and `workflows`, and `[check] files` some of `plugin.json` and `content/a.map`. The parts are some of `a` and `b_c`, each with its folder, and at times a part uses `gone`, `zz` or the other part. Each needed path is there with a chance of 3 in 4, and `.toolchain/tools/check.py` with a chance of 1 in 2. 2 forced projects: a part that uses `gone`, and a project with no `readme.md`, no files of `cla`, `[check] files` and 2 parts. | A part that uses a part that is not there stops with `no part <part>; the parts: <parts>`. Else each needed file that is not there gives `<path>: the layout needs this file`: the files of `.toolchain/docs/layout.py.md` but the files of `[check] without`, the files of `[check] files`, and `docs/usage/<folder>.md` for each part. A set of paths with no file in `.toolchain/tools` gives `.toolchain/tools/: the layout needs this folder`. | `needed`, `switched` (a file of `without` is not there), `file`, `readme`, `folder`, `stop` |
| `allowed` | 1 project for each seed, with some of `[check] folders = ["content"]`, `guides = ["timings.md"]` and `files = ["plugin.json"]`, and 29 paths of many shapes, allowed or not. 2 forced projects: the same paths with all of `[check]`, and with none. | Each path but those of `third_party` that the layout does not allow gives `<path>: the layout does not allow this file`. The model allows each path by its folders and its name, as the table of `.toolchain/docs/layout.py.md` states. | `allowed`, `refused`, `third`, `inside` (a file in `content`), `guide`, `runtime` (a file of the runtime that is no `.c` or `.h`), `contributing` (a refused file of `docs/contributing`) |
| `names` | 16 paths of 1 to 3 names for each seed, with names in upper case, with spaces, `-`, dots and `_`, 2 files of REUSE, and 1 path of `third_party`. 1 forced set of paths. | Each name of a path that is not in snake_case gives `<path>: '<name>' is not in snake_case`, but the names `.github`, `.gitattributes`, `.gitignore`, `.gitkeep` and `.toolchain`, the files of REUSE, and the paths of `third_party`. | `snake`, `clean`, `dotted`, `reuse`, `third` |
| `made` | 12 paths for each seed in `src`, `src/a`, `tools` or `third_party/x`, with the names of compiled, temporary and other files. | A compiled or temporary file but in `third_party` gives `<path>: a compiled or temporary file`. | `compiled`, `temporary`, `clean`, `third` |
| `mirror` | 1 project for each seed: 8 sources, headers of C or C++, or tools, in 0 to 2 folders, each with its document, a document with a wrong first line, no document, or a document in the folder of another side. 2 documents of no file, and 1 `.gitkeep`. | A source, a header or a tool with no document gives `<path>: no document <document>`. A document with no file gives `<document>: no file has this document`. A document whose first line is not `# <path>` gives `<document>: the first line is not # <path>`. A `.gitkeep` needs no document. | `right`, `wrong`, `none`, `side`, `deep` (0 to 2 folders), `gitkeep` |

| Mode of the false input | Cut |
| --- | --- |
| `no-needed` | No fault for a needed file. |
| `no-without` | `[check] without` removes no file. |
| `no-files` | `[check] files` adds no file. |
| `no-readmes` | No readme of a part is needed. |
| `no-folder` | No folder is needed. |
| `no-parts-check` | No check of the parts. |
| `no-allow` | No fault for a path that the layout does not allow. |
| `no-third` | The paths of `third_party` are checked as the other paths. The classes `allowed`, `names` and `made` each have a row with this cut. |
| `no-inside` | `[check] folders` allows no file. |
| `no-guides` | `[check] guides` allows no guide. |
| `loose-runtime` | The runtime allows each file. |
| `loose-docs` | `docs` allows each file. |
| `no-snake` | No check of snake_case. |
| `no-dotted` | The dotted names are checked. |
| `no-reuse` | The files of REUSE are checked. |
| `no-made` | No check of a compiled or temporary file. |
| `no-mirror` | No fault for a file with no document. |
| `no-orphan` | No fault for a document with no file. |
| `no-first` | No check of the first line. |
| `no-gitkeep` | `document` of `shared.py` gives a document for a `.gitkeep`. |
