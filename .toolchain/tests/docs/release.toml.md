# .toolchain/tests/cases/release.toml

The group `release` checks `.toolchain/tools/release.py`.
The first 2 cases write `.toolchain/project.toml` into `{case}` with `files`, and run `release.py --root {case}`.
The third case runs the step `Publish the release with its notes and the digests of its archives` of `release.yml` with `data/release/publish.py`.
It reads the command of the step from the workflow, writes the files of `join` into `{case}`, and runs the command against a mock of `gh`.
`{case}` has no copy of the repository, as the job `publish` has none. The mock refuses `--notes-from-tag` with `--repo`, as `gh` does.

| Case | Claim | False variant |
| --- | --- | --- |
| a project with a name makes the release of a project | `[project] name` is `p`: `mode=project`. | The name is empty. |
| the template with no name makes the release of the template | `[project] name` is empty: `mode=template`. | The name is `p`. |
| the step that publishes a release needs no copy of the repository | The mock makes the release with the notes of `notes.txt`: `release v0.1.1: title v0.1.1, latest true, notes - the fix of the notes of a release, files repo-v0.1.1.zip sha256.txt`. | `data/release/notes_from_tag.yml`, the step of v0.1.0 with `--notes-from-tag`: `using --notes-from-tag with --repo is not supported`. |
