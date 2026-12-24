# .toolchain/tests/cases/guard.toml

The group `guard` checks `.toolchain/tests/data/shared/guard.py`, the guard of each rule program that cuts the text of a tool.
`docs/contributing/tests.md` gives the reason: *The matrix*.

## The guard

`guarded(case, *stores)` runs 1 time, before the first cut:

1. It stops if a file of the case or of a store is also a file outside of it. The label of step 2 belongs to the file and not to its name.
2. It gives the folder of the case and the stores the low label of Windows. A store is a folder that the program keeps for its next run, or shares with the other worlds of its case.
   It stops first if the folder holds `guard.py` or `.git`, or is a whole disk.
3. It sets the 3 variables of the temporary folder to `tmp` in the folder of the case, and gives `tempfile` the same folder.
   A tool that loads later sets the 3 variables again. A program that starts another program after this must state them itself.
4. It gives its own process the low integrity level. Each child has it too, and no process can take it back.
5. It tries to make a file in its own folder. If Windows does not refuse this, it removes the file and stops.

A program that writes no file calls `guarded()`, and can then change nothing.
On a different system, there is no guard. The program writes `the guard: <system> has none`, and goes on. There, the false inputs run only on a runner of the CI, which is thrown away.

## The limits

- The label stays after the run. Thus a cut can change the folder of another case, and each store. A worktree and the folders of the user have no label.
- A low process can end another process of the user by its number. No tool does this: a tool ends only the children that it started.
- The disk must have labels, as NTFS has.
- `guarded` refuses a repository, but not a folder in one, or a folder that holds one. Only a person can give such a folder, and no cut can.
- A file that the program opened before the guard stays open.

A low process of Windows cannot make a link to a folder. Thus a rule program gives its tool a stand-in for this call.

## The rule

The case is a table: `.toolchain/tests/data/shared/guard_rule.py <root> <seeds> <case>`. Only Windows runs it.

For each seed, the program makes 24 changes, each with a folder and files of its own. It draws the change, the place and the way:

- The change removes, renames, writes or moves a file or a folder. Sometimes a child does it.
- The place is in the case, in a store, or outside of the two.
- The way is a whole path, a path with `..`, or a link in the case.

A child takes the guard and does the changes. All of these files are made for this test, so a child with no guard can do no harm.
The rule: each change outside is refused and leaves the files as they are. Each other change works.
Then 7 more children start. They get a case and a store with a hard link, a case that is a repository or holds `guard.py`, a whole disk, and a guard that does not hold. Each of them must stop. The last one must go on: a file of its folder is gone after the walk has its name.
At last, the program reads each program with cuts of the project. Its first statement must be `guarded`, or the frame that calls it. A file with cuts and no main block must run nothing when a program loads it.

| Mode of the false input | Cut |
| --- | --- |
| `no-level` | The process keeps its level, and nothing proves the guard. |
| `no-label` | The folder of the case has no label. |
| `no-store` | A store has no label. |
| `through-links` | The label also goes through the links in the case. |
| `no-temp` | The temporary folder stays the folder of the user. |
| `lost-temp` | `tempfile` reads the 3 variables. |
| `any-link` | A hard link in the case is accepted. |
| `any-store-link` | A hard link in a store is accepted. |
| `each-link` | 2 names in the case are a fault too. |
| `any-folder` | A folder that holds the program itself can get the label. |
| `any-repository` | A repository can get the label. |
| `any-disk` | A whole disk can get the label. |
| `gone-file` | A file that is gone stops the program. |
| `no-proof` | A guard that does not hold is accepted. |
| `no-call` | The first program with cuts does not call the guard. |
