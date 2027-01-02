# Cases

This page tells how to write a case, the unit that `test` runs. `src/guidelines/tests.md` tells what gets a test.

A case runs a command, and claims what the command must do. `test --break` runs its false variant, and the claims must then be false.

```toml
[[case]]
name = "greet writes the name that it gets"
run = ["{out}/greet{exe}", "Ada"]
kind = "message"
claims = { status = 0, line = ["hello, Ada"] }
false = { run = ["{out}/greet{exe}", "Bob"], breaks = "line" }
```

A case writes only into its own folder, `{case}`. The command itself runs in the root of the project.

## Groups

A group is a file of `tests/cases`. Its name is its path there with no extension, for example `video/frames`. In a project with parts, the first folder names the part.

2 keys stand at the top of the file:

| Key | Value |
| --- | --- |
| `code` | The patterns of the code that the group tests. The default is the code of its part, or of the project. |
| `whole` | `true` for a group that tests the project as a whole. It runs before a release. |

If no group names a file of the code, the run stops.

## The keys of a case

| Key | Value |
| --- | --- |
| `name` | The behavior that the case checks. |
| `run` | The command, as a list. |
| `claims` | What must be true: *Claims*. |
| `false` | The false variant: the keys that replace the ones of the case. A list gives several, each with a `name`. Each one must fail, and break the claim that it names: *A false variant*. |
| `breaks` | Only in `false`. The claim that the false variant makes false. |
| `rows` | The rows of a table: *Tables*. |
| `seeds` | The fixed seeds of a rule: *Rules*. |
| `kind`, `catches` | Why a result is written by hand: *The reason of a row*. |
| `process` | Why the case is no row of a table: *Its own process*. |
| `files` | Text files to write first: a path and its text. |
| `folders` | Folders to make first: a path and a list of artifacts, files or patterns to put into it. |
| `stdin` | A text for the command, after the script. |
| `script` | What happens while the command runs: *Scripts*. |
| `ignore` | `["interrupt"]` starts the command with the interrupt ignored. |
| `helper` | A second command beside the first: *Helpers*. |
| `fail` | Calls that fail, and places that no call can come to: *Failed calls*. |
| `sweep`, `fail_parts` | Calls that fail one after the other: *A sweep*. |
| `hold` | A call that waits for another thread: *A hold*. |
| `crash` | Only in `false`. `true` if the false variant must crash. |
| `systems` | The systems or the targets that run the case, for example `["windows"]` or `["x86_64-windows-gnu"]`. |
| `reads` | `"each target"`: the case only reads built files, so it runs 1 time for each target: *The files of each target*. |
| `needs` | `llvm` or `sanitize`, for a case that needs the pinned LLVM or its sanitizers. |
| `slots` | `"all"` if the case needs the whole of a thing with slots: *Runs at the same time*. |
| `cost` | Only for a project that runs its tests with `--share`: *The cost of a case*. |
| `apart` | `true` if the program runs each row in a process and a folder of its own. |

A case that this machine cannot run is named in the output, and not counted as good.

A case cannot set a variable of the environment. The program takes the value as an argument, and the case shows it.

A program that a case leaves behind must end soon after it. Else the case fails, and the output names the program.

A placed file of the build is a link. A case that writes into one changes the output of the build, so it fails.

## Variables

| Variable | Value |
| --- | --- |
| `{case}` | The folder of the case. |
| `{out}` | The folder of the outputs. |
| `{root}` | The folder of the project. |
| `{exe}`, `{library}` | The extension of a program and of a shared library. |
| `{csharp_run}` | The start of a program in C#: `run = ["{csharp_run}", "{out}/greet.dll"]`. |
| `{slang_run}` | The start of a shader: *Shaders*. |
| `{port}` | A free port, a new one for each case. |
| `{seeds}` | The file of the seeds. |

The other variables of `docs/settings.md` are there too.

## Shaders

`{slang_run}` runs the built file of a shader on the processor, with the pinned driver. So each machine gives the same result, and no test needs a graphics card.

```toml
[[case]]
name = "a blur"
run = ["{slang_run}", "compute", "{out}/blur.spv", "blur_rows", "1x1x1"]
kind = "whole"
catches = "a weight that is not right"
claims = { status = 0 }
rows = [
    { name = "a blur spreads 1 light pixel", in = "settings.width 3; pixels 0 9 0; blurred 0*3", claims = { line = ["blurred 3 3 3"] }, false = { in = "settings.width 3; pixels 0 8 0; blurred 0*3", breaks = "line" } },
]
```

The command has 1 pass or more, and they run one after the other. 2 passes that use 1 name use the same buffer or picture.

| Words | The pass |
| --- | --- |
| `compute <file> <entry> <x>x<y>x<z>` | Runs so many groups. |
| `draw <file> <vertex> <file> <fragment> <count> <width>x<height>` | Draws so many vertices, as a list of triangles, into a picture of this size. |

Only these 3 stages have a start: compute, vertex and fragment. So the build refuses a shader with an entry of another stage.

`--with "<inputs>"` gives the inputs of all rows, and `in` of a row adds its own. A `;` stands between 2 inputs. The name is the one of the code.

| Input | How to write it |
| --- | --- |
| A buffer, a constant or an attribute of a vertex | `pixels 0 9 0`. `0*8` is 8 times 0. `settings.width 3` gives 1 member. |
| A picture | `image 2x1 1 0 0 1 0 1 0 1`: its size, then the numbers of each pixel. |
| A sampler | `smooth linear clamp`, or `nearest` and `repeat`. |
| A picture with its sampler | `image 1x1 linear clamp 1 0 0 1`. |

The output has a line for each buffer that the shader can write. A picture has a line for each pixel: its name, its place and its numbers. The colors of `draw` are `target0`, `target1` and so on.
The first line names the driver. An input that is missing or not used ends the row with `status 2`, since it proves nothing.

A rule has 1 pass more at each end, and `--seeds {seeds}`. The first pass makes the inputs from the buffer `seed`, which has 2 numbers for 1 seed.
The last pass compares, and writes into the buffer `fault`. A number that is not 0 breaks the rule, and `{slang_run}` writes the lines of *Rules*.

The driver cannot show each fault of a shader:

- slangc refuses a fixed index outside of an array. An index that the shader computes takes the last element here, and any value on a graphics card.
- A wave has 4 lanes on each machine. A graphics card can have more, so write no shader that needs a fixed count.
- A shader that never ends stops at the time of `[test] timeout`.
- A shader that needs what the driver does not have fails with the name of it.

A second case claims what the built file needs from the program that loads it:

```toml
[[case]]
name = "blur gives its entry point and its buffer"
run = ["{python}", "{toolchain}/building/slang/shader_interface.py", "{out}/blur.spv"]
kind = "wire"
claims = { status = 0, line = ["entry blur_rows GLCompute 8 1 1", "set 0 binding 0 pixels"] }
false = { run = ["{python}", "{toolchain}/building/slang/shader_interface.py", "{out}/other.spv"], breaks = "entry blur_rows GLCompute 8 1 1" }
```

## Claims

| Key | It is true if |
| --- | --- |
| `status`, `status_not` | the command ends with this status, or with another one. |
| `line` | each text is a full line of the output. |
| `near` | a line has these words, and its numbers can differ by a stated tolerance. |
| `has`, `lacks` | the output holds each text, or none of them. |
| `matches`, `matches_not` | each pattern is in the output, or none of them. A `.` matches a line end too. |
| `order` | the texts are lines of the output, in this order. |
| `output` | the output is the text of this file. |
| `files` | each file has this text at the end. |
| `inputs` | the inputs of the seeds differ: *Rules*. |
| `refused` | the output refuses something with each of these texts. |

The output is what the command writes to its output and to its errors.

A `near` claim states 1 tolerance, `absolute` or `relative`: `near = [{ line = "totals 0.1 0.3", relative = 1e-6 }]`. There is no default, since each formula has its own.
Only a number that has a point or an exponent can differ. So write `1.0` for a result near 1, and `1` for a count.

If a program cannot make a claim on a target, it writes `<name>: not claimed: <reason>`. `test` shows this line, also when the case passes.

A refusal is a line that tells of a crash, a failed assertion, a sanitizer or an error of the project: `[test] refusal`.
The program of a counted run that cannot open the file of its results is a refusal too.
A refusal that no `refused` names fails the case. So an error that nobody expects never passes in silence.
The text must hold the part that makes the line a refusal, for example `runtime error: signed integer overflow`, and not only the reason.

### A false variant

A false variant names the claim that it makes false, in `breaks`:

- the key, for example `status`, if the case has only 1 claim of that key;
- the text of the claim, for example `hello, Ada`, or the key and the text;
- for a rule, words of the fault that `seed <n>: <fault>` tells.

That claim must be among those that fail. The run also prints the others that fail with it. A false variant that breaks only others is a fault, since nobody then knows if its own claim can fail.

A false variant and its children run on 1 processor, and the true one on all of them. So 2 threads of a false variant nearly never meet by chance.
A fault that needs 2 threads to meet must force it: *A hold*. Else the false variant stays as written on each machine.

These ends prove nothing, so they fail the run:

- The command did not start, or Python did not find its script.
- The command ended with 2, or a row answered `status 2`. This status says that the program does not know its input. If 2 is the right result, claim it.
- The command wrote nothing, and its status is not 0.

A false variant that fails only by a refusal proves nothing too. If the refusal is the plan, name it in `refused` of `false`.

## Rules

A rule states `seeds`, and its command reads them from the file `{seeds}`, 1 on each line.

```toml
[[case]]
name = "a text that greet encodes and then decodes is the same text"
run = ["{out}/greet-rules{exe}", "round", "{seeds}"]
seeds = [1, 2, 3, 4, 5, 6, 7, 8]
claims = { status = 0, inputs = true }
false = { run = ["{out}/greet-rules{exe}", "round-cut", "{seeds}"], breaks = "is not the same text" }
```

- For a seed that breaks the rule, the program writes `seed <n>: <fault>`.
- It also writes `inputs: ` with 1 digest for each seed, each of 8 hexadecimal digits or more.
- `test --seeds <count>` adds new seeds to the fixed ones.
- If a seed fails, `test` ends with the line for the case file. Write it there, then repair the code.
- Each later `test` runs the failed seeds first, until the case passes. `--debug`, `--sanitize` and each target keep their own ones.
- They are in `build/tmp/seeds/failed`, and `clean` keeps them.
- If a rule fails and no line names the seed, all seeds of the run count as failed.

The digest shows that the seeds make different inputs. Hash the input and the answer at the tested code, and never in the generator.
Never hash the seed itself, a time, an address or the folder of the case. Such a digest differs when the inputs are the same.
A seed with no answer gets the digest 0, and `test` refuses it. So start the hash at a number that is not 0.

## Tables

A table runs many rows in 1 process. The program reads 1 input on each line, and answers each one:

```toml
[[case]]
name = "greet"
run = ["{out}/greet{exe}"]
kind = "message"
claims = { status = 0 }
rows = [
    { name = "greet writes the name that it gets", in = "Ada", claims = { line = ["hello, Ada"] }, false = { in = "Bob", breaks = "line" } },
    { name = "greet refuses an empty name", in = "", claims = { line = ["greet: no name"] }, false = { in = "Ada", breaks = "line" } },
]
```

- Before an answer, the program writes `row <n>:`, with the number of the line from 1. After it, `row <n> done`. Then it flushes its output.
- `src/code/testing/runtime/c/rows.h` does that for a program in C that takes arguments.
- In C#, an object `Rows` of the namespace `Toolchain` does the same. The program makes it with `using Rows rows = new();` and has the loop: `while ( rows.Read() )`. `rows[0]` is the first word as a range of letters, and `rows.Status` is the answer.
- The program ends when its input ends. An answer with no end line is no answer, so a crash cannot look like a good row.
- `false` of a row has the wrong input and the claim that it breaks. It can be a list of them, and each one must fail.
- A claim with an empty list claims nothing, so `check` refuses it.
- A row claims only what its answer can show. The claims of the table are for the whole run.
- The rows of a good table run again from the last to the first. A row that needs the state of another one fails then. A table with `apart = true` has no such run.
- The time of `[test] timeout` starts again at each answer.

### The false rows

The false input of 1 row can change the answer of another one. That other row then fails for the wrong reason.
So `--break` gives only some rows their false input in each run. These rows must fail, and all others must stay true.
`--masks all` runs so many mixes that each 2 rows are apart in 1 of them.

## The reason of a row

A row is a rule, or it says why a person wrote its result: `message`, `format`, `wire`, `code` or `whole`. `src/guidelines/tests.md`, *The outcomes*, tells each word.
A row of the kind `whole` also states `catches`, the fault that no rule can see. A table can state both for all its rows.

A row counts as a rule in 2 cases:

- its program runs seeds, the output names their count, and the row claims `inputs`;
- its case is a sweep, and the row claims `inputs` and no single step.

## Its own process

A case with no `rows` and no `seeds` starts a process for 1 behavior. It must say why in `process`:

| `process` | The behavior |
| --- | --- |
| `status` | How the command ends. |
| `signal` | What a signal does. |
| `helper` | It needs a second command. |
| `command` | What the command gets at its start: arguments or files. |
| `state` | It needs a process that did nothing before. |
| `script` | The case talks to the command while it runs. |

## New memory

`test` fills each new block of memory with a pattern, in true and in false runs. So code that reads memory before it writes it gets the same value on each machine.
On Windows the heap of the system does this, and on Linux glibc does it. The files of the build do not change. If the system cannot do it, the run stops.

The pattern does not reach this memory:

- on Windows, the memory of a program that the command starts;
- on Windows, the last 1 to 3 bytes of a block whose size is no multiple of 4;
- pages of the system, as for a block of some megabytes: they hold 0;
- `calloc`, and an allocator that gives a block again;
- C#, where each new object holds 0.

## Runs at the same time

2 runs that can be at the same time are tried at the same time. So `test` starts 2 copies of each case together, each in a folder of its own. A case that is red then uses a fixed file, a fixed port or a name of the system. Give it a file in `{case}` and the port `{port}`.

- The copies of a rule share its seeds. With 1 seed, each copy takes that seed.
- `--break` starts each false variant 1 time, since the true variant already had its 2 runs.
- `--copies <n>` starts more copies, for a fault that is rare.

`[test] uses` names what the runs of the machine cannot share. Each copy of a case takes 1 slot of each use of its code. If the use has only 1 slot, 2 copies can never meet, so the case runs 1 time.

`slots = "all"` takes all slots of a use, for example for a build that needs the whole memory of the GPU. No other case of the use runs beside it, also not from a different worktree. It is refused if no use of the case has 2 slots or more.

The slots hold for the whole machine on Linux, and for all runs of 1 user on Windows.

A case can run a command of my_toolchain, for example `test` in a small project. That command does not take again what the outer case holds. It refuses a use that the outer case does not hold, since 2 such runs could wait for each other. Then name a file of the outer group in that use too.

## The cost of a case

`test --share` divides the cases by their cost, so each machine gets about the same work:

```toml
cost = [12, 340]
```

- The first number is for the good form, and the second one for all its false variants. Both are seconds.
- All costs come from 1 kind of machine. The line `its cases took` of a run gives them: the first number with no `--break`, and the second one with it. The cases of 1 file divide the time.
- 2 machines of 1 kind can have different speeds, and each share of CI gets its own machine. So divide each time by the speed of its machine. A step that does the same work in each share shows that speed, for example `fetch` with an empty cache.
- If 1 case of a project states a cost, each case must state one. A run with `--share` stops if a case has none.
- At its end, such a run names the groups whose time is far from their cost. This is no fault. Write the new numbers then.

## The files of each target

A case that claims what a built file holds needs no machine of that target, since each machine builds for all of them:

```toml
[[case]]
name = "the library gives greet, and nothing else"
run = ["{python}", "tests/exports.py", "{out}/greet{library}"]
reads = "each target"
kind = "wire"
claims = { status = 0, line = ["greet"] }
false = { run = ["{python}", "tests/exports.py", "{out}/other{library}"], breaks = "line" }
```

`test` builds the files that such cases name for each other target, and runs the case with `{out}` of that target. The name of the target stands after the name of the case.
The command must start a tool. If it starts a built program, the case is refused, since no program of another target runs here.

## Scripts

A `script` is a list of steps. Each step does these actions, in this order:

| Key | Action |
| --- | --- |
| `wait` | Waits for a line with this text. If the program never writes it, no later step runs, and the case fails. |
| `put` | Copies files: a path and its source. The files change close together, and the first one of the list changes last. |
| `remove` | Removes files. |
| `type` | Writes a line to the command. |
| `close` | `"output"` closes the output, so the next write of the command fails. |
| `signal` | Sends `interrupt`, `termination` or `hang-up`. |
| `pause` | Waits this number of seconds. |

Windows cannot do 2 things, so no system takes them: an interrupt with a termination in 1 script, and a signal after a hang-up.

## Helpers

A `helper` has `run`, `wait`, `stdin` and `claims`. It starts first, and the command starts when the helper writes the text of `wait`. A helper that never writes it fails the case.
After the end of the command, the helper gets `stdin`, and must end. An empty table in `false` removes the helper.

## Failed calls

`fail` is a list of the calls that fail. Each row names 1 place of the code: the file, the function that makes the call, and the call.

```toml
[[case]]
name = "greet writes an error when it has no memory"
run = ["{out}/greet{exe}", "Ada"]
fail = [{ at = "src/greet.c:copy_name:malloc" }]
kind = "message"
claims = { status = 1, line = ["greet: no memory"] }
false = { fail = [], breaks = "status" }
```

| Key | Value |
| --- | --- |
| `at` | Each call at this place fails. |
| `trap` | No call can come to this place. A call there makes the case red, and it does not fail. |
| `after` | A second place. The row acts only when the call there ran before. |

A row has `at` or `trap`, and can have `after`. A call at `at` must fail 1 time or more, and the call at `after` must run. Else the case is red.
A place that is not in the code stops the run, which then shows the places of that file.
A trap is a claim, so a false variant can break it: `breaks = "trap"`.
A test that needs "the first call works and the second one fails" is a sweep.

The functions of memory can always fail. `[fail]` of `docs/settings.md` adds others. Only calls from `src` count, and not those of a test.
A function with 2 ways to fail takes the name of 1 of them, for example `src/send.c:send_all:sendto:full`.

The function has the name that the code outside uses: `take` in C, `Pool::take` in C++ and `Pool.take` in C#. A lambda belongs to its function, and a pointer outside of a function belongs to its variable.

In C#, a call that fails cannot follow `?.` and one more member. Divide such a line.

### A sweep

A program can refuse each call in turn, until the code runs whole. Use it when each call fails for 1 reason, such as no memory.

```toml
[[case]]
name = "each refused malloc of greet gives an error"
run = ["{out}/greet-unit{exe}"]
sweep = ["malloc"]
claims = { status = 0, inputs = true, line = ["2 refused calls, then greeted"] }
false = { run = ["{out}/greet-unit{exe}", "short"], breaks = "line" }
```

```c
uint32_t at = 0;

do {
    at++;
    sweep_refuse("malloc", at);
    greeted = greet("Ada");
} while (sweep_is_refused());
```

Only the calls of the own part fail in a sweep. `fail_parts` names other parts, for a program that links their code.

Each turn checks what the code does without that call, and writes a digest for `inputs`. `src/code/testing/runtime/c/sweep.h` gives the 2 functions.
The artifact has `{toolchain}/testing/runtime/c` in `include`.

### A hold

A race that shows only by chance is no test. `hold` gives 2 threads 1 order: a call waits until another call ran. A shader cannot have it, since it starts no thread of its own.

```toml
[[case]]
name = "the worker writes after main"
run = ["{out}/held{exe}"]
hold = { at = "src/worker.c:work:wait_turn", until = "done", times = 1 }
kind = "whole"
catches = "a worker that writes before main, which happens only in 1 order of the 2 threads"
claims = { status = 0, matches = ["main\\s+worker"] }
false = { hold = { at = "src/held.c:main:wait_turn", until = "done", times = 1 }, breaks = "matches" }
```

Each call at the place `at` waits until `until` ran `times` times. `[fail.calls]` lists both functions.
The waiting call cannot hold a lock that the other thread needs. Else both wait until the time is over.

## The branches and the leaks

`test --branches` and `test --leaks` run each case 1 time on a changed copy of the code. Both judge the claims, and fail if one is false.

For a branch that no case reaches, find the input that reaches it, and make a generator draw it. If no input can, remove the branch.

A label of a `switch` counts only if its value leads to it, and not if the code before it goes on into it.
In C and C++, a `switch` with no `default` has 1 more branch: a value that no label has. For an enumeration the compiler asks for each name instead.

A condition inside of a macro cannot be measured, so write it outside of the macro. A header needs a source or a test that includes it.
In C#, a run fails if a lambda with no result becomes a tree. No probe can stand there, so the run names its line.
In C++, a run stops at a part that it cannot measure, and names its line. Examples are `if consteval` and a loop over a class.

A file with a condition is a fault if no compiler reads it. The report does not name such a file if it has no condition: `compiler_flags` does.
A build makes only the files of its own target. If only a file for a different target includes a header, the header is a fault here. Then make that file for each target.

A call is counted, and can fail, only in a source. A header that calls such a function is a fault, because each file that includes it has the call.
In C++, `new` and `delete` are faults too: no run can count them.

`test --leaks` also needs the counts of each counted file that ran. These 3 are faults:

- A counted file begins in a case, and no program of that case tells its counts, because a signal or `_exit` ended it. A case that states the status of a crash is no fault, and the run says how many cases do so.
- A program that is no artifact of the project loads a library of C#, and the library takes something. Give the program a kind with `tested` and `probed`, or let a program of the project load the library.
- Cases name a module of WebAssembly, and its counts come in none of them. The host asks for them: `branches.h`.

A test can kill a child, and that is no fault. The run then says how many programs ended early, and in which cases. It cannot see what a killed child keeps, while another program of the case tells the counts of the same file.

A case keeps nothing at its end, also after a failed call. The tests count too: a test frees what the code gives it.
