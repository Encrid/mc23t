# .toolchain/tests/cases/clean.toml

The group `clean` checks `.toolchain/tools/clean.py`.
Each case writes a small project into `{case}/p` with `files`.
Its `.toolchain/project.toml` names the source `s`, with the folder `build/third_party/s`.
The first two cases run a short Python program. It runs `clean.py`, then writes each file that is still in `{case}/p`. In these two, the folder of zig is `build/zig/1`.

| Case | Claim | False variant |
| --- | --- | --- |
| clean keeps the sources | `clean.py` removes `build/x/a.txt`, `build/p-x.zip` and the zig of a different version. It keeps `build/third_party/s/fetched.txt`, the zig and its lock. | `clean.py --all`. |
| distclean removes the folder build | `clean.py --all` removes `build/x/a.txt` and `build/third_party/s/fetched.txt`. `.toolchain/project.toml` stays. | No `--all`. |
| nothing to clean | The project has no folder `build`: `clean.py` writes `nothing to clean`. | The project has `build/a.txt`. |
| clean removes a read-only file | A short Python program makes `build/x/ro.txt` read-only, then runs `clean.py`. `clean.py` removes the file. | The source `s` of the project has the folder `build/x`, thus `clean.py` keeps the file. |

## The refusals

`refusals.toml.md` describes the program of this table.

| Case | Claim | False variant |
| --- | --- | --- |
| clean on a machine of no target | `clean.py` cannot know its folder: `no target runs here: name one`. | The machine runs a target. |
