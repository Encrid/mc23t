# .toolchain/tests/cases/parts.toml

The group `parts` checks `.toolchain/tools/parts.py`.
`order.py` calls `alone` for 3 parts with a stand-in of `subprocess.run`, which notes the folder of each pack and its files, and writes an archive into it. The folder starts with a file that an ended run left.
Each other case runs `parts.py` on a project of `.toolchain/tests/data/parts`, with the build folder `{case}/out`.
`files` writes `{case}/out/third_party/keep.txt`, so the folder `third_party` is there.

The projects `uses` and `alone` have 2 parts, `a` and `b`, each with its readme.
The part `a` copies `a.txt`. The part `b` copies `b.txt`, and its artifact links `{out}/a.txt`, the output of `a`.
In `uses`, `b` uses `a`. In `alone`, `b` uses no part. The project `none` has no part.

| Case | Claim | False variant |
| --- | --- | --- |
| each part packs alone | The pack of `b` alone in `uses` builds `a.txt` too: `no fault in 2 parts`. | The project `alone`. |
| a part that needs a part that its uses does not name | In `alone`, the pack of the whole project passes, but the pack of `b` alone does not build `a.txt`: `b: the pack of the part alone fails: build.py: `, and `a.txt is not there, and b.txt is linked with it`. No line names `a`. | The project `uses`. |
| a project with no part | The project `none`: `no fault in 0 parts`. | The project `uses`. |
| each pack uses the same folder | 3 packs have 1 `--out`. | Each part has a folder of its own. |
| a pack finds no file that a run before it left | The folder of each pack holds only `third_party` when the pack starts. | The folder is not emptied. |
| a build folder with no third_party stops | The build folder has no `third_party`: `third_party is not there: run fetch first`. | The folder is there. |
| the parts on a machine of no target | `this machine runs no target of the project`. | The machine runs a target. |
