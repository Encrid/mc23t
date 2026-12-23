# .toolchain/tests/cases/shared.toml

The group `shared` checks `.toolchain/tools/shared.py`, with the parts of `build.py` and `layout.py` that use the settings of one machine.
Each case is a rule case and a table: `.toolchain/tests/data/shared/rules.py <root> <seeds> <case>`.

```sh
python .toolchain/tests/data/shared/rules.py <root> <seeds> <case>
```

Each line of the input is a class, then a space and a mode for the false input. Each row runs 1 class.
For each row, `rules.py` loads the tools of `<root>` in its own process, and applies the cut of the mode to 1 file in memory.
If that file no longer holds the text of the cut, it writes `the cut <mode> finds no text of <file> to change`. Then the false row passes, and `test --break` names it.
For each seed, a class makes its inputs with xorshift, and checks each input against the rule of the class.
It writes `seed <n>: <rule>: <fault>` for each fault of a generated input, and `the forced <class>: <fault>` for each fault of a forced input.
Then it writes `the reach of <kind>: <n>` for each kind of the generated inputs, `the forced <class>: <n> faults`, and `the <class>: <n> seeds, <n> fail`.

A class with no generated input writes no line of seeds. A row claims 0 faults, and a reach of 1 or more for each kind of its part.
The 4 cases split the rows, so the workers of `test` run them at the same time.

## The settings of one machine

The classes of the settings make 2 inputs for each seed, and the forced inputs of the class.
An input is a file `.toolchain/config/toolchain.local.toml` in a folder of `<case>`, or no file. The home folder is `user` in the folder of the seed.
`rules.py` sets `HOME` and `USERPROFILE` to that folder, removes `LOCALAPPDATA` and `XDG_CACHE_HOME`, and sets `FOLD` of `shared.py` for each input.
The rule: `local` gives the folder, or nothing, or stops with the text of the refusal of the table below. The file of the setting does not change, and `local` makes no folder.
The class `case` sets `FOLD` true or false at random. The other classes set it true.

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

The cache folders are `LOCALAPPDATA` or `AppData/Local`, `XDG_CACHE_HOME` or `.cache`, and `Library/Caches`, each of the home folder when no variable gives it.
A file that cannot be read uses a stand-in of `Path.read_text`, as Windows has no mode of a file that stops only the read of its owner.
No known home folder uses a stand-in of `Path.home` that raises `RuntimeError`, as Linux and macOS read the home folder of the user database.

| Class | Inputs | Mode of the false input | Cut |
| --- | --- | --- | --- |
| `utf8` | A file with a byte of Latin-1 | `no-utf8` | No catch of the error of the encoding. |
| `read` | An absolute folder, and a file that cannot be read | `no-read` | No catch of the error of the read. |
| `toml` | A path of Windows with a wrong escape | `no-toml` | No catch of the error of TOML. |
| `only` | Another key, another table, or a `build` that is no table | `no-only` | No check of the keys. |
| `text` | A number, a boolean or a list | `no-text` | No check of the type. |
| `empty` | An empty text, or spaces | `no-empty` | No check of an empty text. |
| `relative` | A relative path | `no-relative` | No check of a relative path. |
| `file` | The path of a file | `no-file` | No check of a file. |
| `home` | The home folder, with or with no last slash | `no-home` | No check of the home folder. |
| `cache` | A cache folder, a folder of the home folder, a folder outside it, a path under a file, no file, or no key | `no-caches` | No check of the cache folders. |
| `near` | A folder whose name starts with the name of a cache folder, such as `.cachex` | `no-nested` | A folder whose name starts with the name of a cache folder is refused. |
| `localappdata` | `LOCALAPPDATA` set to a folder of the case, and a folder in it or outside it | `no-localappdata` | `LOCALAPPDATA` is not read. |
| `xdg` | `XDG_CACHE_HOME` set to a folder of the case, and a folder in it or outside it | `no-xdg` | `XDG_CACHE_HOME` is not read. |
| `library` | A folder in `Library/Caches` | `no-library` | No check of `Library/Caches`. |
| `case` | A cache folder in another case | `no-fold` | `folded` keeps the case. |
| `nohome` | An absolute folder, and no known home folder | `no-known` | No catch of the error of `Path.home`. |

## The global cache, the walk, the layout and git

| Class | Rule | Mode of the false input | Cut |
| --- | --- | --- | --- |
| `made` | `cache_made` makes a new folder. A path under a file stops with `<file>: zig_global_cache names <folder>, and the folder cannot be made: <error>`, and makes nothing. | `no-made` | No catch of the error of the folder. |
| `prepared` | `prepared` of `build.py` sets `ZIG_GLOBAL_CACHE_DIR` to the folder of `local`, and makes it. With no setting, it is `build/zig-cache/global`. | `no-given`, `no-prepare` | `prepared` does not give the folder to `caches_of`, or does not make it. |
| `walk` | 2 generated folders for each seed, and 3 forced folders. Another file `*.local.toml` in `.toolchain/config` stops `config_of` and `ours`: `<file>: only .toolchain/config/toolchain.local.toml holds the settings of one machine`. Else `config_of` reads each other file of `.toolchain/config`, and not the settings of one machine. With no git, `ours` gives each file but `tests`, `build` of the root, `__pycache__` and the settings of one machine. | `no-others`, `reads-local`, `walks-local`, `walks-build` | No stop for another file, `config_of` reads the settings, or `ours` keeps the settings or `build`. |
| `layout` | `faults` of `layout.py` gives `<path>: the settings of one machine: git must ignore this file` for each path that ends with `.local.toml`, and no other such fault. | `no-fault` | No check of the name. |
| `ignore` | `git check-ignore`, in a new repository with the `.gitignore` of mc23t, ignores each file `*.local.toml` of `.toolchain/config`, and not one in a folder below it. | `no-ignore` | The `.gitignore` has no line for the settings. |

`prepared` runs with a stand-in of `zig_found` of `fetch.py`, so it runs no zig. A stand-in of `this_target` gives no target, as on an aarch64 host.
`ours` runs with a stand-in of `repository` that gives false, so it walks the folder as with no git.

## The configuration and the other functions

| Class | Rule | Mode of the false input | Cut |
| --- | --- | --- | --- |
| `merge` | 48 generated sets of 3 tables for each seed. `merged` joins the tables, and the lists of tables, of 2 files. A key of 2 files stops: `<file> states <key>, and <first> states it too`, where `<first>` stated it first. 2 forced folders check `config_of`: `[commits] words` stops, and `[commits] added_verbs` keeps `words 20`. | `no-collide`, `no-deep`, `no-join`, `first-name` | No stop, no join of tables or of lists, or the stop names the wrong file. |
| `tags` | 24 generated tags for each seed. `arguments` with `--tag` adds the part of `<part>-v<major>.<minor>.<patch>`, and adds nothing for `v<major>.<minor>.<patch>`. Each other tag stops: `the tag <tag> is not v<major>.<minor>.<patch> or <part>-v<major>.<minor>.<patch>`. | `loose-tag`, `no-part` | The pattern takes a tag with more text after it, or the part is not added. |
| `splits` | 48 generated texts for each seed. `split_top` splits at each comma outside brackets. | `no-depth` | The depth of the brackets is not counted. |
| `folds` | 48 generated paths for each seed. `folded` gives the path with no last slash, in lower case only when `FOLD` is true. `FOLD` is true on Windows and macOS only. | `no-fold`, `always-fold`, `fold-system` | `folded` keeps the case, or always folds it, or `FOLD` is wrong for the system. |
| `repository` | A new repository is a repository, and a folder in it is not one. With `PATH` set to a folder with no `git`, a repository is not one. | `no-which`, `no-top` | No check of `git` on the path, or no check of the root. |
