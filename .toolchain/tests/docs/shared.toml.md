# .toolchain/tests/cases/shared.toml

The group `shared` checks `.toolchain/tools/shared.py`.
Each case runs `.toolchain/tests/data/shared/drive.py`, which calls 1 function of `shared.py`:

| Command | Call | Output |
| --- | --- | --- |
| `drive.py config <root>` | `config_of(<root>)` | `words <words>`, the value of `[commits] words`. |
| `drive.py tag <tag>` | `arguments()` with `--tag <tag>` | `part <part>`, or `part none` for the tag of the project. |
| `drive.py split <text>` | `split_top(<text>, ',')` | The parts with `|` between them. |
| `drive.py repository <root>` | `repository(<root>)` | `a repository: True` or `a repository: False`. |

The other groups run each other function of `shared.py` through their tools.

| Case | Claim | False variant |
| --- | --- | --- |
| a key that 2 files state | `.toolchain/project.toml` states `[commits] words`, which `.toolchain/toolchain.toml` states: the message of the 2 files. | The project states `[commits] added_verbs`, a key of its own. |
| a key of the project next to the keys of the toolchain | The project adds `[commits] added_verbs`, and keeps `words 20` of the toolchain. | The project states `[commits] words`. |
| the tag of a part names the part | `alpha-v1.2.3` gives `part alpha`. | `v1.2.3`, the tag of the project. |
| a tag of a different form | `1.2.3` stops with the message of a tag. | `v1.2.3`. |
| a split at the top level only | `a(b,c),d` gives `a(b,c)|d`. | `a,b(c,d)`. |
| a machine with no git has no repository | With `PATH` set to the folder of the case, which holds no `git`, the root of mc23t gives `a repository: False`, and no traceback. | No `env`: `git` is on the path, so the root gives `a repository: True`. |
