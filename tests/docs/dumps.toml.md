# tests/cases/dumps.toml

The group `dumps` checks the kept trees and the dump phase of `syntax/c/syntax_tree.py`: `.toolchain/docs/code_rewriter.py.md`, *The kept trees* and *The dump phase*.
The first case is a table. It runs `dump_keys.py` of `tests/data/dumps`, and the program answers each row.

For each row, the program makes a project in a folder of the case, with the headers in `inc` and `other`.
A short Python program stands in for zig. For each dump, it writes a new file `count.txt.<uuid>`, and gives an empty tree.
So the count of these files tells how many trees the run made, also when 2 dumps run at the same time. The locks of the row are in a folder of the case.
The temporary folder of the row is `tmp` of the case, so the locks of the machine are in `tmp/mc23t-locks`.
Each row names a kind. A second word cuts 1 part of `code_rewriter.py`, or changes the input, so the claim must fail.
The second case has the kind `apart` and the seeds 1 to 4. Each seed draws its sources, and the line `inputs:` gives their digests.

| Row | Claim | False variant |
| --- | --- | --- |
| 2 variants with the same flags make 1 tree | 2 jobs that differ only by a `-D` that no file names make 1 tree. | `macro_used` takes each `-D`. |
| a macro that a paste can make keeps a tree for each value | A `-D` that a `##` can make keeps 2 trees for 2 values. | `pastes` finds no paste. |
| 2 artifacts that differ by a folder and by flags of the code make 1 tree | A second `-I`, `-fvisibility=` and `-falign-functions=` make no second tree. | `key_counted` takes each flag. |
| an include of a macro of no literal file makes its tree again in each run | `src/m.c` defines `NAME` as `HEADER`, a value that is no file name. The key is in `UNSCANNED`, so a second run dumps it again. | The prefix of `UNSCANNED` is cut from the key. |
| an include of a macro with another value in a file makes its tree again in each run | The same claim for `src/m.c`. | A text replace in `included_files.py` reads no other value of the macro in the files of the scan. |
| an include of a macro of a literal file keeps its tree until the file changes | `src/l.c` defines `NAME` as `"a.h"`. A second run reads the kept tree, and a change of `inc/a.h` makes a new tree. | `values_of` finds no value. |
| a comment mark in quotes hides no define of a macro of a literal file | The same claim. `src/l.c` has the text `"/*"` before the `#define`, and a comment after it. | `COMMENT` reads no text in quotes, so the define is in a comment. |
| an include of a macro that no file defines keeps its tree | `src/u.c` defines `USER_H` only in a comment. A second run reads the kept tree. | `COMMENT` finds no comment, so the file defines the macro as `OTHER_H`. |
| an include of a macro that a flag gives makes its tree again in each run | The job of `src/u.c` has `-DUSER_H="a.h"`. The key is in `UNSCANNED`. | A text replace in `included_files.py` sees no `-D` of the macro. |
| an include of a macro that a flag with parameters gives makes its tree again in each run | The job of `src/u.c` has `-DUSER_H(x)=x`. The key is in `UNSCANNED`. | A text replace in `included_files.py` takes the name up to the `=`, with the parameters. |
| an include of a macro of a literal file in 2 folders keeps a tree for each order of the folders | `inc` and `other` both hold `a.h`. 2 jobs of `src/l.c` with the 2 orders of the folders make 2 trees. | `located_in` sorts the files, so the key loses the order. |
| a flag -include-pch makes its tree again in each run | A job with `-include-pch a.pch` has a key in `UNSCANNED`. | A text replace in `included_files.py` reads no precompiled header. |
| a names file that another run holds or removes is scanned again | A read of the kept names of zig raises `PermissionError`, then `FileNotFoundError`. Each time `names_kept` scans the headers again, and finds a name of them. | A text replace in `included_files.py` lets the error out. |

| a change of code_rewriter.py makes a new tree | A new `OWN` makes the tree again. | `OWN` stays the same. |
| a changed header behind an -isystem header of its name first in the command makes a new tree | `-isystem other` comes before `-I inc` in the command, so the scan finds `other/a.h` first. A change of `inc/a.h` makes a new tree. clang reads `-I` before `-isystem`, so the claim holds for the order of the command only. | `located_in` gives only the first match. |
| a header of 1 name in 2 folders keeps a tree for each order of the folders | 2 jobs with the folders `inc` and `other` in 2 orders make 2 trees. The key holds the files of each name in the order of the folders. | The 2 jobs have 1 order. |
| a changed header makes a new tree | A change of `inc/a.h` makes a new tree. | `reached` gives only the source. |
| a second run with no change dumps nothing | A second run reads the kept tree. | `kept_tree` dumps each time. |
| a second run waits for the trees with a line | A helper holds `dumps.0` of the machine. The run writes `the trees: waits for a use dumps`, and waits. | The helper holds `other`. |
| 2 folders of locks share the dump slots of the machine | A helper holds `dumps.0` of the machine, and the run takes another `MC23T_LOCKS`. The run waits. | `machine` gives the folder of the locks. |
| 2 runs with 2 temporary folders share the dump slots of the machine | `machine` gives 1 folder for 2 values of `TMP`, `TEMP` and `TMPDIR`, and it is in none of them. | `machine` reads the temporary folder of the run. |
| a run opens the lock of a different user | A stand-in of `os.open` refuses `O_CREAT` for a file that is there, as Linux does in `/tmp`. | `opened` always asks to make the file. |
| a kind with no step each gives no dump job | A project has an artifact of the kind `file` with `src/a.c` and a `flags` of text. `dump_jobs` gives no job. | `planned` gives the kind a step `each`. |
| a run waits for the key that another run dumps | A helper holds `trees.<the last 2 characters of the key>` in `build/trees/locks`, the folder of the key locks of the run. The run writes the line of the wait for that use. | The helper holds `trees.zz`. |
| a run dumps the keys that other build folders and the folders of the locks hold | Each seed draws 1 to 4 sources with a key of their own. The program holds the use of each key with handles of its own: in another build folder, in `MC23T_LOCKS` and in the folder of the machine. A lock of the system refuses a second handle of the same process too. The run dumps each key, and writes no line of a wait. The reach is the count of the held keys. | A text replace in `code_rewriter.py` puts the key locks in the folder of the locks again. The run waits, and the claim fails. |
| a run removes the trees that no run read for 14 days | A run keeps its tree, then a second run finds 2 more trees: `old.json` of 15 days and `new.json` of now. The tree of the run is 15 days old too. The second run reads its tree, removes `old.json`, and keeps the others. | `pruned` removes nothing. |
| a run that reads a kept tree marks it as read | The kept tree is 15 days old. A second run reads it, and its time is now. | A text replace in `code_rewriter.py` cuts the `os.utime` of `read_tree`. |
| a long dump phase writes its count | `WHEN` is 0.05 s. The dump waits until the phase writes `the trees: 0 of 1 made`, or 3 s. The phase writes the line before the dump ends. | A text replace in `code_rewriter.py` stops the loop of `Told`. |
| a run counts no tree of an include of a macro as kept | A second run of an `#include` of a macro writes `1 jobs need 1 trees, 0 of them kept`. | A text replace in `code_rewriter.py` counts each kept file. |
| a missing source stops the run with a line | A job of `src/none.c` stops the run with `the dump of src/none.c needs`. | A text replace in `code_rewriter.py` finds no missing file, and the read raises an error. |
| a run changes the mode of no file of its build folder | The program records each `chmod`. A run changes no mode in `build`, also in `build/trees/locks`. | A text replace in `locks.py` changes the mode of each folder of the locks. |
| a flag -include-pch names no forced header | A job with `-include-pch none.pch` makes its tree, and does not stop for a missing forced header. | A text replace in `included_files.py` reads `-include-pch` as `-include`. |
| a forced header in a folder of headers is part of the key | A job with `-include f.h` finds `inc/f.h`. A change of `inc/f.h` makes a new tree. | A text replace in `included_files.py` looks only in the folder of the run. |
| a forced header in 2 folders of headers is 2 files of the key | The folder of `-isystem` comes first in the command and holds an `f.h` too. clang reads `inc/f.h`, so its change makes a new tree. | A text replace in `included_files.py` takes the first file only. |
| a forced header keeps a tree for each order of the folders | 2 jobs with `-include f.h` have the same 2 folders in a different order, each with an `f.h`. They make 2 trees. | A text replace in `code_rewriter.py` leaves the order out of the key. |
