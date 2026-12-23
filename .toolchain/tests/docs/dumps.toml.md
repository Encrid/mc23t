# .toolchain/tests/cases/dumps.toml

The group `dumps` checks the kept trees and the dump phase of `.toolchain/tools/rewrite.py`: `.toolchain/docs/rewrite.py.md`, *The kept trees* and *The dump phase*.
Its case is a table. It runs `dump_keys.py` of `.toolchain/tests/data/dumps`, and the program answers each row.

For each row, the program makes a project in a folder of the case, with the headers in `inc` and `other`.
A short Python program stands in for zig. For each dump, it writes a new file `count.txt.<uuid>`, and gives an empty tree.
So the count of these files tells how many trees the run made, also when 2 dumps run at the same time. The locks of the row are in a folder of the case.
The temporary folder of the row is `tmp` of the case, so the locks of the machine are in `tmp/mc23t-locks`.
Each row names a kind. A second word cuts 1 part of `rewrite.py`, or changes the input, so the claim must fail.
The case states the seeds 1 to 4. Only the row of the kind `apart` reads them: each seed draws its sources.

| Row | Claim | False variant |
| --- | --- | --- |
| 2 variants with the same flags make 1 tree | 2 jobs that differ only by a `-D` that no file names make 1 tree. | `macro_used` takes each `-D`. |
| a macro that a paste can make keeps a tree for each value | A `-D` that a `##` can make keeps 2 trees for 2 values. | `pastes` finds no paste. |
| 2 artifacts that differ by a folder and by flags of the code make 1 tree | A second `-I`, `-fvisibility=` and `-falign-functions=` make no second tree. | `key_counted` takes each flag. |
| an include of a macro makes its tree again in each run | The key of an `#include` of a macro is in `UNSCANNED`, so a second run dumps it again. | The prefix of `UNSCANNED` is cut from the key. |
| a change of rewrite.py makes a new tree | A new `OWN` makes the tree again. | `OWN` stays the same. |
| a changed header behind an -isystem header of its name first in the command makes a new tree | `-isystem other` comes before `-I inc` in the command, so the scan finds `other/a.h` first. A change of `inc/a.h` makes a new tree. clang reads `-I` before `-isystem`, so the claim holds for the order of the command only. | `located_in` gives only the first match. |
| a header of 1 name in 2 folders keeps a tree for each order of the folders | 2 jobs with the folders `inc` and `other` in 2 orders make 2 trees. The key holds the files of each name in the order of the folders. | The 2 jobs have 1 order. |
| a changed header makes a new tree | A change of `inc/a.h` makes a new tree. | `reached` gives only the source. |
| a second run with no change dumps nothing | A second run reads the kept tree. | `kept_tree` dumps each time. |
| a second run waits for the trees with a line | A helper holds `dumps.0` of the machine. The run writes `the trees: waits for a use dumps`, and waits. | The helper holds `other`. |
| 2 folders of locks share the dump slots of the machine | A helper holds `dumps.0` of the machine, and the run takes another `MC23T_LOCKS`. The run waits. | `machine` gives the folder of the locks. |
| a kind with no step each gives no dump job | A project has an artifact of the kind `file` with `src/a.c` and a `flags` of text. `dump_jobs` gives no job. | `planned` gives the kind a step `each`. |
| a run waits for the key that another run dumps | A helper holds `trees.<the last 2 characters of the key>` in `build/trees/locks`, the folder of the key locks of the run. The run writes the line of the wait for that use. | The helper holds `trees.zz`. |
| a run dumps the keys that other build folders and the folders of the locks hold | Each seed draws 1 to 4 sources with a key of their own. The program holds the use of each key with handles of its own: in another build folder, in `MC23T_LOCKS` and in the folder of the machine. A lock of the system refuses a second handle of the same process too. The run dumps each key, and writes no line of a wait. The reach is the count of the held keys. | A text replace in `rewrite.py` puts the key locks in the folder of the locks again. The run waits, and the claim fails. |
| a run removes the trees that no run read for 14 days | A run keeps its tree, then a second run finds 2 more trees: `old.json` of 15 days and `new.json` of now. The tree of the run is 15 days old too. The second run reads its tree, removes `old.json`, and keeps the others. | `pruned` removes nothing. |
| a run that reads a kept tree marks it as read | The kept tree is 15 days old. A second run reads it, and its time is now. | A text replace in `rewrite.py` cuts the `os.utime` of `read_tree`. |
| a long dump phase writes its count | `WHEN` is 0.05 s. The dump waits until the phase writes `the trees: 0 of 1 made`, or 3 s. The phase writes the line before the dump ends. | A text replace in `rewrite.py` stops the loop of `Told`. |
| a run counts no tree of an include of a macro as kept | A second run of an `#include` of a macro writes `1 jobs need 1 trees, 0 of them kept`. | A text replace in `rewrite.py` counts each kept file. |
| a missing source stops the run with a line | A job of `src/none.c` stops the run with `the dump of src/none.c needs`. | A text replace in `rewrite.py` finds no missing file, and the read raises an error. |
| a run changes the mode of no file of its build folder | The program records each `chmod`. A run changes no mode in `build`, also in `build/trees/locks`. | A text replace in `locks.py` changes the mode of each folder of the locks. |
| a flag -include-pch names no forced header | A job with `-include-pch none.pch` makes its tree, and does not stop for a missing forced header. | A text replace in `scan.py` reads `-include-pch` as `-include`. |
