# .toolchain/tests/cases/shared.toml

The group `shared` checks `.toolchain/tools/shared.py`, with the parts of `build.py` and `layout.py` that use the settings of one machine.
Each case is a rule case and a table: `.toolchain/tests/data/shared/rules.py <root> <seeds> <case>`.

```sh
python .toolchain/tests/data/shared/rules.py <root> <seeds> <case>
```

Each line of the input is a class, then a space and a mode for the false input. Each row runs 1 class.
All rows of a table run in 1 process. `rules.py` loads the tools of `<root>` with the cut of the mode applied to 1 file in memory, and loads them again only when the cut changes.
It imports `build.py` and `layout.py` only for the classes `prepared` and `layout`, as these imports are slow.
If that file no longer holds the text of the cut, it writes `the cut <mode> finds no text of <file> to change`. Then the false row passes, and `test --break` names it.
`rules.py` makes the folders of a class 1 time in each process, and computes a class 1 time for each cut. Thus the rows with the input of 1 class share 1 run.
For each seed, a class makes its inputs with xorshift, and checks each input against the rule of the class.
It writes `seed <n>: <rule>: <fault>` for each fault of a generated input, and `the forced <class>: <fault>` for each fault of a forced input.
Then it writes `the reach of <kind>: <n>` for each kind of the generated inputs, `the forced <class>: <n> faults` for a class with forced inputs, and `the <class>: <n> seeds, <n> fail`.

A row claims 0 faults, and a reach of 1 or more for each kind of its class.
Only the classes `merge`, `tags`, `splits` and `folds` have forced inputs. No test input comes from the variables of the environment.

## The settings of one machine

For each seed, a class of the settings makes 1 input for each kind of the class, and 2 inputs when the class has 1 kind.
An input is the text of `.toolchain/config/toolchain.local.toml` in a folder of `<case>/<class>`, or no file.
Stand-ins of `Path.is_file` and `Path.read_text` give the text from memory, and stand-ins of `Path.write_text` and `Path.write_bytes` refuse each write.
The home folder is `<case>/<class>/user`, for all seeds of the class.
`rules.py` gives `local` a mapping of the variables, which holds only `LOCALAPPDATA` or `XDG_CACHE_HOME` for the classes `localappdata` and `xdg`, and is empty for the other classes.
A stand-in of `Path.home` gives the home folder as `<case>/<class>/x/../user`. `rules.py` sets `FOLD` of `shared.py` for each input.
`local` runs in the folder `<case>/<class>/cwd`, so the current folder holds no input.
The rule: `local` gives the folder, or nothing, or stops with the text of the refusal of the table below. `local` writes no file, and makes no folder.
The model of the rule normalizes the path lexically, and compares its parts with the parts of the home folder and of each cache folder. With `FOLD` true, it compares the parts in lower case.
The class `case` sets `FOLD` false for the kind `kept`. The other classes set it true.

| Trigger | Text of the refusal |
| --- | --- |
| A file that is not UTF-8 | `<file> is not UTF-8: <error>` |
| A file that cannot be read | `<file> cannot be read: <error>` |
| A file that is no TOML | `<file> is no TOML: <error>. Write a path of Windows in '...', or with forward slashes` |
| A key or a table other than `[build] zig_global_cache` | `<file> holds only [build] zig_global_cache` |
| A value that is not a text | `<file>: zig_global_cache is a text, the path of a folder` |
| An empty text, or only spaces | `<file>: zig_global_cache is empty: write the path of a folder, or remove the key` |
| A relative path | `<file>: zig_global_cache is <path>, a relative path: write the absolute path of a folder` |
| No known home folder | `the home folder of the user is not known (<error>): set HOME, or USERPROFILE on Windows` |
| The home folder, or a folder in a cache folder of the user | `<file>: zig_global_cache names <folder>, which is the home folder or in a cache folder of the user: write a folder outside them` |
| A file | `<file>: zig_global_cache names <folder>, which is a file and not a folder` |

The cache folders are `LOCALAPPDATA` or `AppData/Local`, `XDG_CACHE_HOME` or `.cache`, and `Library/Caches`, each of the home folder when the mapping does not give it.
A file that cannot be read uses a stand-in of `Path.read_text`, as Windows has no mode of a file that stops only the read of its owner.
No known home folder uses a stand-in of `Path.home` that raises `RuntimeError`, as Linux and macOS read the home folder of the user database.
`rules.py` puts back the entries of `Path` that it changed after each input, and `FOLD` after each class.

| Class | Kinds of the inputs | Mode of the false input | Cut |
| --- | --- | --- | --- |
| `utf8` | `utf8`: a byte from 0x80 to 0xFF at a random place of a setting | `no-utf8` | No catch of the error of the encoding. |
| `read` | `none`: no file. `refused`: a file that cannot be read | `no-read` | No catch of the error of the read. |
| `toml` | `toml`: a path of Windows with a wrong escape | `no-toml` | No catch of the error of TOML. |
| `only` | `other-key`, `other-table`, `not-table` (a `build` that is no table), `extra-key` | `no-only` | No check of the keys. |
| `text` | `number`, `boolean`, `list` | `no-text` | No check of the type. |
| `empty` | `empty`: an empty text. `blank`: spaces | `no-empty` | No check of an empty text. |
| `relative` | `relative`: a relative path | `no-relative` | No check of a relative path. |
| `file` | `file`: the path of a file | `no-file` | No check of a file. |
| `home` | `home`, `home-slash`: the home folder, with or with no last slash | `no-home`, `no-home-resolve` | No check of the home folder, or the home folder is not resolved. |
| `cache` | `cache`: a folder in a cache folder. `parent`: `AppData` or `Library` of the home folder, which holds a cache folder. `inside`: another folder of the home folder. `outside`: a folder outside it. `under`: a path under a file. `none`: no file. `nokey`: no key. `exact`: a cache folder itself, with or with no last slash | `no-caches`, `parents`, `no-equal` | No check of the cache folders, a folder that holds a cache folder is refused, or a cache folder itself is taken. |
| `near` | `near`: a folder whose name starts with the name of a cache folder, such as `.cachex` | `no-nested` | A folder whose name starts with the name of a cache folder is refused. |
| `dots` | `dots-in`: a path such as `<home>/x/../.cache/zig`. `dots-out`: a path such as `<home>/.cache/../zig` | `no-resolve` | The path is not resolved before the check. |
| `localappdata` | `in`, `out`: `LOCALAPPDATA` of the mapping set to a folder of the case, and a folder in it or outside it. `exact`: the folder itself, with or with no last slash. `dotted`: `LOCALAPPDATA` set to `<case>/<class>/x/../set`, and a folder in it. `empty-env`: an empty `LOCALAPPDATA`, and a folder in `AppData/Local` of the home folder | `no-localappdata`, `no-cache-resolve`, `localappdata-default` | `LOCALAPPDATA` is not read, the cache folders are not resolved, or an empty `LOCALAPPDATA` names the current folder. |
| `xdg` | The same with `XDG_CACHE_HOME`, and `.cache` of the home folder | `no-xdg`, `xdg-default` | `XDG_CACHE_HOME` is not read, or an empty `XDG_CACHE_HOME` names the current folder. |
| `library` | `library`: a folder in `Library/Caches` | `no-library` | No check of `Library/Caches`. |
| `case` | `fold`: a cache folder in another case, with `FOLD` true. `kept`: the same with `FOLD` false | `no-fold` | `folded` keeps the case. |
| `nohome` | `none`: no file. `relative`: a relative path. `absolute`: an absolute folder. No known home folder | `no-known`, `home-first` | No catch of the error of `Path.home`, or `local` looks for the home folder before it reads the file. |

## The global cache, the walk, the layout and git

| Class | Rule | Kinds | Mode of the false input | Cut |
| --- | --- | --- | --- | --- |
| `made` | For each seed, `cache_made` makes a new folder 1 to 3 levels below a folder of the case. A path 1 or 2 levels under a file stops with `<file>: zig_global_cache names <folder>, and the folder cannot be made: <error>`, and makes nothing. A 2nd call on the new folder gives nothing. | `depth-1`, `depth-2` (2 or more levels), `again` | `no-made`, `no-exist` | No catch of the error of the folder, or a folder that is there stops. |
| `prepared` | For each seed, `local` gives a folder 1 or 2 levels deep, or no folder. `prepared` of `build.py` sets `ZIG_GLOBAL_CACHE_DIR` to the folder, and makes it. With no folder, it is `build/zig-cache/global`. | `setting`, `default` | `no-given`, `no-prepare`, `from-disk` | `prepared` does not give the folder to `caches_of`, or does not make it, or `caches_of` resolves the paths. |
| `walk` | 3 generated trees for each seed. The third tree has no other file `*.local.toml` in `.toolchain/config`, and has the settings of one machine. Another file `*.local.toml` in `.toolchain/config` stops `config_of` and `ours`: `<file>: only .toolchain/config/toolchain.local.toml holds the settings of one machine`. Else `config_of` reads each other file of `.toolchain/config`, and not the settings of one machine. The project names a random part of the targets, and `config_of` of the whole toolchain keeps each target of `toolchain.toml`. With no git, `ours` gives each file but `tests`, `build` of the root, `__pycache__` and the settings of one machine. | `other` (a stop), `walk` (a result), `every` (a result with each target), `machine` (a result with the settings), `build` (a result with `build` of the root) | `no-others`, `reads-local`, `walks-local`, `walks-build`, `every-targets` | No stop for another file, `config_of` reads the settings, `ours` keeps the settings or `build`, or `config_of` of the whole toolchain keeps only the targets of the project. |
| `layout` | 12 generated paths for each seed, 0 to 2 folders below `.toolchain/config`, `.toolchain` or `src`, or in the root. `faults` of `layout.py` gives `<path>: the settings of one machine: git must ignore this file` for each path whose name ends with `.local.toml`, and no other such fault. | `fault`, `clean` | `no-fault` | No check of the name. |
| `ignore` | The same paths. `git check-ignore`, in a written repository with the `.gitignore` of mc23t, ignores each file `*.local.toml` directly in `.toolchain/config`, and no other path. | `ignored`, `deep` (a file `*.local.toml` in a folder below `.toolchain/config`), `kept` | `no-ignore` | The `.gitignore` has no line for the settings. |

`prepared` runs with a stand-in of `zig_found` of `fetch.py`, so it runs no zig, and a stand-in of `macos_sdk`, so it runs no `xcrun` or `ver`. A stand-in of `this_target` gives no target, as on an aarch64 host.
`prepared` puts back the variables of the environment that `build.py` sets, after each input. At its end, it puts back each stand-in and `UNSET` of `shared.py`.
For each seed, `[build] cache` also has 1 of 4 values, and `os.path.realpath` gives another path than the text, as for a link. `caches_of` must give the same folders as before.
A written repository is a folder with `.git/HEAD`, `.git/objects` and `.git/refs`, as `git init` is slow.
`ours` runs with a stand-in of `repository` that gives false, so it walks the folder as with no git.
The first tree of each seed also has a file whose name is not ASCII. `ours` then runs again on a written repository there, and gives each file but the tests.
The mode `git-names` reads the names of git as Latin-1. The classes `walk` and `prepared` have tables of their own. Each class also writes the line `inputs:`.

## The configuration and the other functions

| Class | Rule | Kinds | Mode of the false input | Cut |
| --- | --- | --- | --- | --- |
| `merge` | 48 generated sets of 3 tables for each seed. `merged` joins the tables, and the lists of tables, of 2 files. A key of 2 files stops: `<file> states <key>, and <first> states it too`. The model finds `<first>` in the tables as given: the first earlier file that holds the longest start of the key. 3 forced sets: a list of tables in 2 files, a key of a joined table in 2 files, and a key of a table in 2 files. 2 forced folders check `config_of`: `[commits] words` stops, and `[commits] added_verbs` keeps `words 20`. | `collide`, `collide-first` (the first file is not `toolchain.toml`), `join`, `deep`, `lists` | `no-collide`, `no-deep`, `no-join`, `first-name` | No stop, no join of tables or of lists, or the stop names the wrong file. |
| `tags` | 12 generated tags for each seed, some with 1 `--part`. `arguments` with `--tag` adds the part of `<part>-v<major>.<minor>.<patch>` to the parts of `--part`, and adds nothing for `v<major>.<minor>.<patch>`. Each other tag stops: `the tag <tag> is not v<major>.<minor>.<patch> or <part>-v<major>.<minor>.<patch>`. 4 forced tags: `v1.2.3`, `alpha-v1.2.3`, `v1.2.3.4`, and `alpha-v1.2.3` with `--part beta`. | `project`, `part`, `with-part` (a part and `--part`), `bad-tag` | `loose-tag`, `no-part`, `drop-part` | The pattern takes a tag with more text after it, the part is not added, or the part replaces the parts of `--part`. |
| `splits` | 48 generated texts for each seed. `split_top` splits at each comma outside brackets. 1 forced text: `a(b,c),d`. | `nested`, `flat` | `no-depth` | The depth of the brackets is not counted. |
| `folds` | 48 generated paths for each seed, some with a last slash. `folded` gives the path with no last slash, in lower case only when `FOLD` is true. The kind `system` keeps `FOLD` as `shared.py` sets it, and the model takes it true on Windows and macOS only. 2 forced paths: `A/B/` with `FOLD` true and false. | `fold`, `lower` (a path in lower case, with `FOLD` true), `kept`, `slash`, `system` | `no-fold`, `always-fold`, `no-rstrip`, `fold-system` | `folded` keeps the case, always folds it, or keeps the last slash, or `FOLD` is wrong for the system. |
| `repository` | For each seed, the root of a written repository, or a folder 1 level deep in it. `repository` runs 1 time for each folder. The root is a repository, and a folder in it is not one. With a stand-in of `shutil.which` that finds no `git`, no folder is a repository. | `root`, `inner` | `no-which`, `no-top` | No check of `git` on the path, or no check of the root. |

`folded` gets a stand-in of a path that keeps its last slash, as `Path` removes it.

## The places of the files of the toolchain

The case runs `.toolchain/tests/data/shared/places.py <root> <seeds> <case>`. Each line of the input is a mode, and each row runs 1 mode.
For each seed, it tries each of 6 checks with each of 9 places: 7 files or folders of the toolchain, the whole folder `.toolchain/tests`, and none.
It makes a small tree with the files of a toolchain, without the files of that place, and starts the check there. Mostly, `HERE` of `shared.py` is that tree. At times it is a different one.
The rule: a check stops with `<pattern> names no file of the toolchain, so nothing checks it` only if the tree holds the tools and the check needs that place.
A copy of the tools can have no `.toolchain/tests`. This is no fault. Half of the folders that are lost still hold a `__pycache__`, which counts as no file.

| Mode of the false input | Cut |
| --- | --- |
| `no-python-style`, `no-content`, `no-environment`, `no-scope`, `no-reasons`, `no-test` | This check does not call `own_places` for its patterns. |
| `each-root` | A project that other tools check must have the files too. |
| `each-copy` | A copy of the tools with no tests stops. |
| `any-file` | A file in `__pycache__` counts. |
