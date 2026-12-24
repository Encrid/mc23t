# .toolchain/tests/cases/guard.toml

The group `guard` checks `.toolchain/tests/data/shared/guard.py`, the guard of each rule program that cuts the text of a tool.
`docs/contributing/tests.md` gives the reason: *The matrix*.

## The guard

`guarded(case, *stores)` runs 1 time, before the first cut:

1. It stops if a file of the case is a hard link, because the label of step 2 belongs to the file and not to its name.
2. It gives the folder of the case and the stores the low label of Windows. A store is a folder that the program keeps for its next run, or shares with the other worlds of its case.
   It stops first if the folder holds `guard.py`, because such a folder is a worktree.
3. It sets the 3 variables of the temporary folder to `tmp` in the folder of the case.
4. It gives its own process the low integrity level. Each child has it too, and no process can take it back.
5. It tries to make a file in its own folder. If Windows does not refuse this, it removes the file and stops.

A program that writes no file calls `guarded()`, and can then change nothing.
On a different system, there is no guard. The program writes `the guard: <system> has none`, and goes on. There, the false inputs run only on a runner of the CI, which is thrown away.

A low process of Windows cannot make a link to a folder. Thus a rule program gives its tool a stand-in for this call.

## The rule

The case is a table: `.toolchain/tests/data/shared/guard_rule.py <root> <seeds> <case>`. Only Windows runs it.

For each seed, the program makes 24 changes, each with a folder and files of its own. It draws the change, the place and the way:

- The change removes, renames, writes or moves a file or a folder. Sometimes a child does it.
- The place is in the case, in a store, or outside of the two.
- The way is a whole path, a path with `..`, or a link in the case.

A child takes the guard and does the changes. All of these files are made for this test, so a child with no guard can do no harm.
The rule: each change outside is refused and leaves the files as they are. Each other change works.
Then 3 more children get a case with a hard link, a case that holds `guard.py`, and a guard that does not hold. Each of them must stop.
At last, the program reads each program with cuts of the project. Each must call `guarded`, or use the frame that calls it.

| Mode of the false input | Cut |
| --- | --- |
| `no-level` | The process keeps its level, and nothing proves the guard. |
| `no-label` | The folder of the case has no label. |
| `no-store` | A store has no label. |
| `through-links` | The label also goes through the links in the case. |
| `no-temp` | The temporary folder stays the folder of the user. |
| `any-link` | A hard link in the case is accepted. |
| `any-folder` | A folder that holds the program itself can get the label. |
| `no-proof` | A guard that does not hold is accepted. |
| `no-call` | The first program with cuts does not call the guard. |
