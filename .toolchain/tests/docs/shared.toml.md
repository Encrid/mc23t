# .toolchain/tests/cases/shared.toml

The group `shared` checks `.toolchain/tools/shared.py`.
Each case runs `.toolchain/tests/data/shared/drive.py`, which calls 1 function of `shared.py`:

| Command | Call | Output |
| --- | --- | --- |
| `drive.py config <root>` | `config_of(<root>)` | `words <words>`, the value of `[commits] words`. |
| `drive.py tag <tag>` | `arguments()` with `--tag <tag>` | `part <part>`, or `part none` for the tag of the project. |
| `drive.py split <text>` | `split_top(<text>, ',')` | The parts with `|` between them. |
| `drive.py repository <root>` | `repository(<root>)` | `a repository: True` or `a repository: False`. |

The cases of the settings of one machine run `.toolchain/tests/data/shared/localed.py <mode> <case> <name> <text>`.
It sets `HOME` and `USERPROFILE` to `<case>/user`, and removes `LOCALAPPDATA` and `XDG_CACHE_HOME`. Thus the home folder and its cache folders are in the case on each host.
With a `<text>` that is not `-`, it writes `<text>` into `<case>/here/.toolchain/config/<name>`. Then:

| Mode | Call | Output |
| --- | --- | --- |
| `local` | `local(<case>/here)` | `local: <folder>`, or the message that stops it. |
| `prepared` | `prepared` of `build.py` on mc23t, with `local` of `<case>/here` | `global: <folder>` of `ZIG_GLOBAL_CACHE_DIR`, and `made: True` when the folder is there. `<case>` and `<root>` stand for the folders. |
| `config` | `config_of(<case>/here, True)` | `in the configuration: True` when `[build]` holds `zig_global_cache`. |
| `ours` | `ours(<case>/here)`, with no git, and a file `kept.txt` | Each file. |
| `layout` | `faults` of `layout.py` for the path `<name>` | The faults of that path. |
| `ignored` | `git check-ignore` of the path `<name>` in a new repository with the `.gitignore` of mc23t | `ignored: True` or `ignored: False`. |

The other groups run each other function of `shared.py` through their tools.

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
| a global cache in the cache folder AppData/Local of the user is refused | `<case>/user/AppData/Local/zig`: the same message. | `<case>/user/zig`. |
| a global cache that is the home folder is refused | `<case>/user`: the same message. | `<case>/user/zig`. |
| a global cache in the home folder, out of its cache folders, is taken | `<case>/user/zig`: `local: <case>/user/zig`. | `<case>/user/.cache/zig`, which is refused. |
| a global cache that names a file is refused | `<case>/afile` is a file: the message of a file. | `<case>/cache`. |
| a global cache that cannot be made stops the build | `<case>/afile/zig`, under a file: `build.py` stops with the message of a folder that cannot be made. | `<case>/cache`. |
| a setting of the machine that is not TOML is refused | `"C:\zig"` holds the escape `\z`: the message of no TOML. | The path in single quotes. |
| a setting of the machine with another key is refused | `[build] other = 1`: `holds only [build] zig_global_cache`. | Only `zig_global_cache`. |
| a global cache that is not a text is refused | `5`: the message of a text. | A text. |
| an empty global cache is refused | `""`: the message of an empty path. | A path. |
| the configuration of the project does not read the settings of the machine | `config`: `in the configuration: False`. | The same file as `machine.toml`, which the configuration reads. |
| the walk with no git leaves out the settings of the machine | `ours`: `kept.txt`, and no `local.toml`. | The file in `.toolchain/config/sub`, which the walk keeps. |
| a tracked file of the settings of a machine is a fault of the layout | `layout`: the fault of the settings of one machine. | `.toolchain/config/machine.toml`. |
| git ignores the settings of the machine in .toolchain/config | `ignored`: `ignored: True`. | The file in `.toolchain/config/sub`: `ignored: False`. |
