# .toolchain/tests/cases/cuts.toml

The group `cuts` checks the outcomes that `--branches` leaves out because of a cut: `.toolchain/docs/cuts.py.md`.
Its case is a table. It runs `cut_rule.py` of `.toolchain/tests/data/cuts`, and the program answers each row.

The program writes a project with 2 headers of variables and 1 source. Only `src/named.h` is a file of `[branches] cuts`.
It reads the syntax trees of clang for the shipped build and for the test build, and gives them to `probed` and `report_branches`.
No case runs, so the report gives each outcome that it does not leave out.
For each condition of the source and each side, the program writes `<condition> <side>: reported` or `<condition> <side>: left out`.

| Row | Claim | False variant |
| --- | --- | --- |
| a cut alone leaves out only the side that needs the cut on | `CUT_ALONE true: left out`, `CUT_ALONE false: reported`, `!CUT_ON true: left out`, `!CUT_ON false: reported`. | `both` leaves out each side of a cut. |
| a cut counts with the value of the shipped build | `CUT_ALONE true: left out`, `!CUT_BESIDE false: left out`. | `flipped` gives each cut its other value. |
| a project that names no file of cuts leaves out no outcome | `CUT_ALONE true: reported`, `!CUT_BESIDE false: reported`, `body true: reported`, `body false: reported`. | `kept`. The row itself runs `none`. |
| a condition beside a cut keeps both sides | `beside true: reported`, `beside false: reported`, `!CUT_BESIDE true: reported`, `!CUT_BESIDE false: left out`. | `whole` leaves out a condition before the cut of its `&&`. |
| a variable of the shipped build that looks like a cut is reported | `CUT_LIKE true: reported`, `CUT_LIKE false: reported`. | `any` takes each variable of the named files as a cut that is off. |
| a constant of each build is no cut | `fixed true: reported`, `fixed false: reported`. | `constants` takes a constant of each build as a cut. |
| a cut of a file that the project does not name is reported | `CUT_ELSEWHERE true: reported`, `CUT_ELSEWHERE false: reported`. | `files` reads the cuts of each file. |
| the code behind a cut is left out, and its else is reported | `body true: left out`, `body false: left out`, `first true: left out`, `first false: left out`, `other true: reported`, `other false: reported`. | `arms` finds no code behind a cut. |
| the code after a return that a cut decides is left out | `!CUT_RETURN true: reported`, `behind true: left out`, `behind false: left out`. | `jumps` finds no code after a jump. |
| code behind a cut that a label enters is reported | `entered true: reported`, `entered false: reported`. | `labels` sees no label. |
| code that only 1 build has behind a cut is reported | `shared true: reported`, `shared false: reported`. | `each` leaves out what 1 of the 2 builds cannot reach. |
| the run gives the number of the outcomes that it leaves out | `branches: outcomes left out, because the shipped build turns their cut off: 27`. | `uncounted` writes no number. |
| a named file of cuts that is not there stops the run | `[branches] cuts names no file: src/gone.h`. | `kept`. The row itself runs `missing`. |
| code after a cut that a case enters is reported | `after true: reported`, `after false: reported`. | `cases` sees no `case`. |
| the step of a loop whose body a label enters is reported | `step true: reported`, `step false: reported`. | `steps` keeps the step of such a loop apart from its body. |
| the body of a while of a cut is left out | `looped true: left out`, `looped false: left out`. | `loops` finds no code in a `while`. |
| a condition after the `\|\|` of a cut with ! is left out | `either true: left out`, `either false: left out`. | `ors` finds no code after `\|\|`. |
| a condition in the arm of a ternary of a cut is left out | `arm true: left out`, `arm false: left out`. | `ternaries` finds no code in an arm of `?:`. |
| code that 1 build includes 2 times is reported if 1 place can reach it | `twice true: reported`, `twice false: reported`. | `last` keeps only the last place. |
| a local variable with the name of a cut is reported | `CUT_LOCAL true: reported`, `CUT_LOCAL false: reported`. | `locals` reads the variables in a function too. |
| a condition after the && of a cut is left out | `CUT_FIRST false: reported`, `first true: left out`, `first false: left out`. | `ands` finds no code after `&&`. |
| a condition after the `\|\|` of a cut that is off is reported | `beyond true: reported`, `beyond false: reported`. | `swapped` reads `\|\|` as `&&`. |
