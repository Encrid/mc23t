# .toolchain/tests/cases/layout.toml

The group `layout` checks `.toolchain/tools/layout.py`.
Each case writes a project into `{case}/project` with `files`, and runs `layout.py` on that project.
Each file of a project is empty, but a document holds its first line.
The project of each case has a `.toolchain/project.toml`, because `config` reads it.

The false variant of a case changes or adds a file of the project.
If the fault is a path, the false variant runs `layout.py` on `{case}/fixed`, which holds the project without that path.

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
| a full project | `layout.py` writes `no fault in 41 files`, and ends with 0. `ours` leaves out the files of `tests` and of `.toolchain/tests`. | The project also has `notes.txt`. |
| a path that the layout does not allow | `notes.txt: the layout does not allow this file`. | No `notes.txt`. |
| a file of the runtime that is no source | `.toolchain/runtime/notes.txt: the layout does not allow this file`: the runtime holds only `.c` and `.h` files. | The runtime holds `notes.c`. |
| a file that the layout needs | A project with no `LICENSES/AGPL-3.0-only.txt`: `LICENSES/AGPL-3.0-only.txt: the layout needs this file`. | The project has `LICENSES/AGPL-3.0-only.txt`. |
| the guide of the needs that the layout needs | A project with no `docs/contributing/needs.md`: `docs/contributing/needs.md: the layout needs this file`. | `needs.md` is in `docs/contributing`. |
| the guide of the decisions that the layout needs | A project with no `docs/contributing/decisions.md`: `docs/contributing/decisions.md: the layout needs this file`. | `decisions.md` is in `docs/contributing`. |
| the folder that the layout needs | A project with no file in `.toolchain/tools`: `.toolchain/tools/: the layout needs this folder`. No line names `src/`. | The project has a file in `.toolchain/tools`. |
| a source without its document | `src/a.c: no document docs/intern/a.c.md`. | The project has the document. |
| a header without its document | `include/a.h: no document docs/extern/a.h.md`. | The project has the document. |
| a header of C++ without its document | `include/a.hpp: no document docs/extern/a.hpp.md`. The layout allows the header. | The project has the document. |
| a document without its file | `docs/intern/gone.c.md: no file has this document`. | The project has the source `gone.c` in `src`. |
| a document in the wrong folder | A source has a document in `docs/extern`: `docs/extern/a.c.md: no file has this document`. | The source has no document in `docs/extern`. |
| the documents of a part are in the folders of the part | The parts `video` and `mouse` each have `window.c`, with its document in the folder of the part. No line names `video` or `mouse`. | The document of the source of `mouse` starts with `# src/video/window.c`. |
| a part with no readme | A project with the part `a` and no `docs/usage/a.md`: `docs/usage/a.md: the layout needs this file`. | The project has the readme. |
| a part that uses a part that is not there | The part `a` uses `hash`, which `[parts]` does not have: `layout.py: no part hash; the parts: a`. | The part `a` uses no part. |
| a file of docs outside contributing, extern, intern and tools is allowed | `docs/usage/a.md`, `docs/notes/plan.md` and `docs/notes/map.svg` give no `the layout does not allow this file`, and no `no file has this document`. | The project also has `docs/contributing/plan.md`, which the layout does not allow. |
| an extra document in docs | `docs/contributing/notes.md: the layout does not allow this file`. | No `notes.md`. |
| the first line of a document | The document of a source starts with `# a.c`: `the first line is not # src/a.c`. | The first line is `# src/a.c`. |
| a name that is not in snake_case | `src/Notes.c: 'Notes.c' is not in snake_case`. | `notes.c` in place of `Notes.c`. |
| a compiled file | `src/sample.o: a compiled or temporary file`. | `sample.c` in place of `sample.o`. |
| an empty folder | `include`, `src`, `tools`, `docs/extern` and `docs/intern` hold only `.gitkeep`. No line names `.gitkeep`. | The project also has `notes/.gitkeep`, which the layout does not allow. |
| a file of tests | `Any Name.txt` in `tests` is not in snake_case. No line names it. | The file is in `src`, not in `tests`. |
| a tool without its document | `tools/a.py` has no document: `tools/a.py: no document docs/tools/a.py.md`. | `docs/tools/a.py.md` is there. |
| a document of a tool that is not there | `docs/tools/gone.py.md` has no file: `docs/tools/gone.py.md: no file has this document`. | `tools/gone.py` is there. |
| a guide that [check] guides names | `[check] guides` names `timings.md`, so the layout allows `docs/contributing/timings.md`. The output does not name it. | `.toolchain/project.toml` is empty. |
| a file of a preset | A file in a folder of `.toolchain/presets` makes no fault. No line names `native_kinds.toml`. | The file is in `.toolchain/presets`, not in a folder of a preset. |
| a guide of a preset | A guide in a folder of `.toolchain/presets` makes no fault. No line names `extra_guide.md`. | The guide is in `.toolchain/presets`, not in a folder of a preset. |
| third_party holds anything | A compiled file under `third_party` makes no fault. No line names `tool.exe`. | The file is in `sample`, not under `third_party`. |
| a file that [check] files needs | `checked.py` writes `.toolchain/project.toml` with `[check] files = ["plugin.json"]`, and gives `faults` each needed path but `plugin.json`: `plugin.json: the layout needs this file`. | The paths hold `plugin.json`. |
| a file in a folder of [check] folders | `[check] folders = ["content"]` allows `content/maps/one.map`: `no fault`. | No `folders`, and the paths have no `cla.md`: the layout does not allow the file, and needs `cla.md`. |
| a project without cla needs no cla.md | `[check] without = ["cla"]`, and the paths have no `cla.md`, no `.github/workflows/cla.yml` and no `docs/contributing/agreement.md`: `no fault`. | No `without`: the layout needs the 3 files. |
