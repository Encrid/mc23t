# .toolchain/tests/cases/shared.toml

The group `shared` checks `.toolchain/tools/shared.py`.
Each case runs `.toolchain/tests/data/shared/drive.py`, which calls 1 function of `shared.py`:

| Command | Call | Output |
| --- | --- | --- |
| `drive.py config <root>` | `config_of(<root>)` | `words <words>`, the value of `[commits] words`. |
| `drive.py tag <tag>` | `arguments()` with `--tag <tag>` | `part <part>`, or `part none` for the tag of the project. |
| `drive.py split <text>` | `split_top(<text>, ',')` | The parts with `|` between them. |
| `drive.py repository <root>` | `repository(<root>)` | `a repository: True` or `a repository: False`. |
| `drive.py folded <path>`, `drive.py kept <path>` | `folded(<path>)` with `FOLD` true or false, on each system | `folded <text>` or `kept <text>`. |

The cases of the settings of one machine run `.toolchain/tests/data/shared/localed.py <mode> <case> <name> <text>`.
It sets `HOME` and `USERPROFILE` to `<case>/user`, and removes `LOCALAPPDATA` and `XDG_CACHE_HOME`. Thus the home folder and its cache folders are in the case on each host.
With a `<text>` that is not `-`, it writes `<text>` into `<case>/here/.toolchain/config/<name>`.
The text `<latin-1>` writes a setting with a byte that is not UTF-8. Then:

| Mode | Call | Output |
| --- | --- | --- |
| `local` | `local(<case>/here)` | `local: <folder>`, or the message that stops it. |
| `local-appdata`, `local-xdg` | `local` with `LOCALAPPDATA` or `XDG_CACHE_HOME` set to `<case>/set` | As `local`. |
| `nohome` | `local` with no `HOME`, `USERPROFILE`, `HOMEDRIVE` or `HOMEPATH`, and a stand-in of `Path.home` that raises `RuntimeError` | As `local`. |
| `local-case`, `local-case-flipped` | `local`, then `another case: refused` or `taken`, and if that is what this system wants. On Windows and macOS that is the stop with the full line of the cache folder, which it prints. On Linux it is no stop. `local-case-flipped` turns `FOLD` of `shared.py` the other way first | The message of a stop, and the line. |
| `local-unreadable` | `local`, with a stand-in of `Path.read_text` that raises `PermissionError` for `toolchain.local.toml` | As `local`. |
| `prepared` | `prepared` of `build.py` on mc23t, with `local` of `<case>/here`. `this_target` gives no target, as on an aarch64 host, so it names the first target of the project | `global: <folder>` of `ZIG_GLOBAL_CACHE_DIR`, and `made: True` when the folder is there. `<case>` and `<root>` stand for the folders. |
| `config` | `config_of(<case>/here, True)` | `in the configuration: True` when `[build]` holds `zig_global_cache`. |
| `ours` | `ours(<case>/here)`, with no git, and a file `kept.txt` | Each file. |
| `layout` | `faults` of `layout.py` for the path `<name>` | The faults of that path. |
| `ignored` | `git check-ignore` of the path `<name>` in a new repository with the `.gitignore` of mc23t | `ignored: True` or `ignored: False`. |

The other groups run each other function of `shared.py` through their tools.

`local-unreadable` uses a stand-in, because Windows has no mode of a file that stops only the read of its owner.
Each refusal of a cache folder claims the full line, with the path of the case.

| Case | Claim | False variant |
| --- | --- | --- |
| a key that 2 files state | `.toolchain/project.toml` states `[commits] words`, which `.toolchain/toolchain.toml` states: the message of the 2 files. | The project states `[commits] added_verbs`, a key of its own. |
| a key of the project next to the keys of the toolchain | The project adds `[commits] added_verbs`, and keeps `words 20` of the toolchain. | The project states `[commits] words`. |
| the tag of a part names the part | `alpha-v1.2.3` gives `part alpha`. | `v1.2.3`, the tag of the project. |
| a tag of a different form | `1.2.3` stops with the message of a tag. | `v1.2.3`. |
| a split at the top level only | `a(b,c),d` gives `a(b,c)|d`. | `a,b(c,d)`. |
| a machine with no git has no repository | With `PATH` set to the folder of the case, which holds no `git`, the root of mc23t gives `a repository: False`, and no traceback. | No `env`: `git` is on the path, so the root gives `a repository: True`. |
| a build takes the global cache of zig from the settings of the machine, and makes its folder | `prepared`: `global: <case>/cache`, and `made: True`. | No file: the global cache is in `build/zig-cache`. |
| a relative path of the global cache is refused | `cache`: the message of a relative path. | An absolute path. |
| a global cache in the cache folder .cache of the user is refused | `<case>/user/.cache/zig`: the message of the home folder and the cache folders. | `<case>/user/zig`, which is taken. |
| a global cache in the cache folder AppData/Local of the user is refused | `LOCALAPPDATA` is not set, so the cache folder is the fall back `AppData/Local` of the home folder. `<case>/user/AppData/Local/zig`: the same message. | `<case>/user/zig`. |
| a global cache that is the home folder is refused | `<case>/user`: the same message. | `<case>/user/zig`. |
| a global cache in the home folder, out of its cache folders, is taken | `<case>/user/zig`: `local: <case>/user/zig`. | `<case>/user/.cache/zig`, which is refused. |
| a global cache that names a file is refused | `<case>/afile` is a file: the message of a file. | `<case>/cache`. |
| a global cache that cannot be made stops the build | `<case>/afile/zig`, under a file: `build.py` stops with the message of a folder that cannot be made. | `<case>/cache`. |
| a setting of the machine that is not TOML is refused | `"C:\zig"` holds the escape `\z`: the message of no TOML. | The path in single quotes. |
| a setting of the machine with another key is refused | `[build] other = 1`: `holds only [build] zig_global_cache`. | Only `zig_global_cache`. |
| a global cache that is not a text is refused | `5`: the message of a text. | A text. |
| an empty global cache is refused | `""`: the message of an empty path. | A path. |
| the configuration of the project does not read the settings of the machine | `config`: `in the configuration: False`. | The same file as `machine.toml`, which the configuration reads. |
| the walk with no git leaves out the settings of the machine | `ours`: `kept.txt`, and no `local.toml`. | The file `.toolchain/toolchain.local.toml`, out of `config`: the configuration does not read it, and the walk keeps it. |
| a tracked file of the settings of a machine is a fault of the layout | `layout`: the fault of the settings of one machine. | `.toolchain/config/machine.toml`. |
| git ignores the settings of the machine in .toolchain/config | `ignored`: `ignored: True`. | The file in `.toolchain/config/sub`: `ignored: False`. |
| another file of the settings of one machine is refused | `config` with `other.local.toml`: `.toolchain/config/other.local.toml: only .toolchain/config/toolchain.local.toml holds the settings of one machine`. | `toolchain.local.toml`: the configuration reads, and leaves it out. |
| a global cache in the folder of LOCALAPPDATA is refused | `LOCALAPPDATA` is `<case>/set`, and the cache is `<case>/set/zig`: refused. | `<case>/elsewhere/zig`: taken. |
| a global cache in the folder of XDG_CACHE_HOME is refused | `XDG_CACHE_HOME` is `<case>/set`, and the cache is `<case>/set/zig`: refused. | `<case>/elsewhere/zig`: taken. |
| a global cache in Library/Caches of the home folder is refused | The cache is `Library/Caches/zig` of the home folder of the case: refused. | `Library/zig`: taken. |
| a setting of the machine that is not UTF-8 is refused | The file holds the byte of `e` with an accent in Latin-1: `is not UTF-8`. | A file in UTF-8: taken. |
| the walk with no git stops at another file of the settings of one machine | `ours` with `.toolchain/config/sub/toolchain.local.toml`: the configuration stops the walk: `.toolchain/config/sub/toolchain.local.toml: only .toolchain/config/toolchain.local.toml holds the settings of one machine`. | `toolchain.local.toml`: the walk passes. |
| a setting of the machine that cannot be read is refused | `local-unreadable`: `.toolchain/config/toolchain.local.toml cannot be read: Permission denied`. | `local` with the same file: taken. |
| a machine with no known home folder stops with a message | `nohome`: `the home folder of the user is not known (Could not determine home directory.): set HOME, or USERPROFILE on Windows`, and no line `Traceback`. `Path.home` raises on each system only with a stand-in, as Linux and macOS read the home folder of the user database. | `local` with the same file: taken. |
| a cache folder in another case is refused on Windows and macOS, and taken on Linux | `local-case` with `<case>/user/library/caches/zig`: `as this system wants: True`. Their file systems compare names with no regard to case by default. | `local-case-flipped`: the other compare gives `False`. |
| folded gives a path with no regard to case when FOLD is true | `drive.py folded A/B`: `folded a/b`, on each system. | `kept A/B`. |
| folded keeps the case of a path when FOLD is false | `drive.py kept A/B`: `kept A/B`, on each system. | `folded a/b`. |
