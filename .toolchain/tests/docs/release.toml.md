# .toolchain/tests/cases/release.toml

The group `release` checks `.toolchain/tools/release.py`.
Each case writes `.toolchain/project.toml` into `{case}` with `files`, and runs `release.py --root {case}`.

| Case | Claim | False variant |
| --- | --- | --- |
| a project with a name makes the release of a project | `[project] name` is `p`: `mode=project`. | The name is empty. |
| the template with no name makes the release of the template | `[project] name` is empty: `mode=template`. | The name is `p`. |
