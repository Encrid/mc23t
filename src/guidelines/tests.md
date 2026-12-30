# Tests

This page tells how to test a project. The documents of the toolchain tell the commands, the keys of a case and the messages.

Aim: few tests that find many faults. A project never adds a test only to have one more, and the number of its tests falls when a rule covers several of them.

## The words

| Word | Meaning |
| --- | --- |
| Rule | A claim that holds for each input of a class. A program makes the inputs from seeds, and checks the claim on each one. |
| Outcome | A result that a person wrote by hand for 1 input. |
| Seed | The number that decides all inputs of 1 run. The same seed gives the same inputs on each machine. |
| Branch | 1 of the 2 ways of a condition: true or false. A `case`, a `default` and a function count too. |
| False variant | A run with 1 change that makes the claim false. The false variant of a rule is a cut. |
| Cut | 1 change of the code that breaks a rule on purpose. |

## What gets a test

Start from the question: what must never be wrong with nobody noticing? Each answer gets a rule.

| Gets a rule | Gets no test |
| --- | --- |
| A wrong result that looks right, for example a run that skips a test and passes. | A fault that stops the first use with a clear error. |
| A loss or a damage of data, for example a clean that removes the wrong folder. | The words of a message that no program reads. |
| A promise of a document to the users. | Each option, and each combination of options, only because it exists. |
| A result that is kept and used again, for example a cache. | A thing that a rule of another part shows already. |

A check that finds nothing to check fails, and does not pass. This holds for a test, a tool and a pattern of files.
A rework of the tests starts from this list, and not from the tests that exist. 1 new row for each old one makes nothing smaller.

## The method

Test the rules, and not what the rules make together. A calculator is tested by its operations, and not by each sum that a person can type.

1. Write each behavior as a rule: what holds for each input. For example: a sort gives a list in order that holds the same items, for each list.
2. A rule makes its inputs from seeds: *The inputs*.
3. Each rule has 1 row, in the smallest program or scene that shows it. The row runs the real code, and not only a copy of its formula.
4. Before you add a row, look for one that tests the same rule with other inputs. If there is one, let it draw your inputs too.
5. Each rule has a cut for each thing that it protects, and fails on it: *The false variants*.
6. Write an outcome only for an exact contract: *The outcomes*.
7. A chain of rules, or a staged scene, gets no test. If such a result is wrong, find the rule that is wrong, and test that rule.
8. If several faults show in the same way, write 1 rule for all the parts that can have them. For example: after each reload, the world accepts its own image.
9. A test takes no input from the environment, a clock or the order of the threads. Its verdict is the same on each run and each machine.
   A program can read a variable by its documented contract. Then the code of the test starts the program in a child with that variable, and no setting does it.

A rule finds the inputs that a person does not think of. An outcome checks only the input that a person wrote.

### The kinds of rules

| Kind | The rule | Example |
| --- | --- | --- |
| Property | Each input gives a result that obeys a stated relation. | A text that is encoded and then decoded is the same text. |
| Differential | 2 implementations of 1 contract give the same result. | The fast path and the plain path give the same bytes. |
| Fuzzing | No input makes the code crash, hang or break a check. | Each sequence of bytes gives a result or a stated error. |
| Simulation | A seeded run of the whole system, with faults that the seed chooses, keeps each claim that always holds. | After each step, each item is in 1 list only. |

### Start a project

1. List the parts of the code, and the documents that tell what each part must do.
2. For each part, write its rules in 1 sentence each.
3. Write 1 test program for each part. It holds the generator of the inputs, the rules and their cuts.
4. Run the tests, then the false variants. Each rule passes, and each cut fails.
5. Look at the branches that no run reaches: *The branches*.
6. Run the test of the leaks, and the calls that fail: *The failed calls*.

Do not state a number of tests before this work. The rules of a part give the number.

## The inputs

- The generator is a part of the test, with an algorithm of its own, for example xorshift. A generator of a library can change.
- The generator draws the edges too: 0, 1, the limit, and 1 more than the limit. A claim holds at an edge.
- A rule gets better by its inputs, and not by more seeds. If a fault passes, find the input that shows it, and make the generator draw it.
- The program tells how often it drew each condition that the rule needs. A condition that no seed draws is not tested.
- The inputs of different seeds differ. A program that takes seeds and tests the same input each time is a fault.
- The gate runs a fixed list of seeds. A longer search runs many new seeds before a release.
- A failure prints its seed, and that seed alone gives the same failure.
- A seed that failed 1 time stays in the list, and the fault is repaired. It is never excused as chance.

## The false variants

- Each test can fail, and the run of the false variants proves it.
- A cut fails by the claim of its rule, with its message. A hang, the end of the time or a crash of another part proves nothing.
- A cut that does not compile proves nothing. The run counts it as a fault of the test, and not as a cut that a rule noticed.
- A false variant runs the code that does the behavior. An input that is refused before that code runs is no false variant.
- A repair of a fault comes with its input: the test is red before the repair, and green after it.
- Run a program with a cut only where the system refuses its writes outside of its own folder. A cut can do what the code never does, such as remove a wrong path.

To find what no rule checks, make many small faults in a file, 1 at a time, and run the tests on each one:

| What fails on the fault | What to do |
| --- | --- |
| A rule | Nothing. |
| Only an outcome | Repair the rule, or keep the outcome with its reason. |
| Nothing | Repair the rule. If the code needs the line for nothing, remove the line. If the changed code does the same, write that down. |

## The outcomes

An outcome is allowed only for one of these, and states which one:

| Reason | What it keeps |
| --- | --- |
| `message` | The exact text of a message. |
| `format` | The format of a file. |
| `wire` | The bytes of a wire. |
| `code` | What compiled code does, such as its result or its stop. |
| `whole` | A run of the whole, from end to end. It names the fault that no rule of a part can see. |

To replace an outcome by a rule: write the rule that the outcome is an example of, and make the faults that the outcome catches.
Remove the outcome when the rule fails on each of them.

## The needs

Each need of the project that a program can see gets a rule:

| Need | An example of its rule |
| --- | --- |
| Fast | A second run of 1 input makes no allocation. |
| Scalable | 1 change to a table of 1,000 items and to a table of 100,000 items costs the same work. |
| Deterministic | 1 seed, run 2 times, gives the same bytes. |
| Portable | 1 input on 2 targets gives the same result. |
| Explicit | Each refused input gives a stated error, and no other result. |
| Control | Each setting changes the result as its document states. |

Count the work with a counter, such as the calls or the bytes, and not with a clock.
A measure of time is no test. It has a budget and is told, in a run of its own.

## The branches

A run on a build with probes lists each branch that no test reaches.
A project chooses what the list does. In a library in C, each branch must run. A state that cannot occur has no branch: `require` or `assert` states it, F9 of `coding_style_c.md`. In a game, the list is read by a person.

- For a branch in the list, find the inputs that reach it, and make a generator draw them.
- If no input can reach it, remove it.
- Do not write a test only to run a line. A run that reaches a branch does not check it: only a claim does.

## The leaks

Each test gives back each resource that the code takes, also on the paths of the errors.
A run on a build with counts tells which test keeps something.

## The failed calls

A call that can fail is tested when it fails, for example an allocation or the read of a file.
A sweep makes 1 call after the other fail, and claims the same stated end for each one.

## The time

The time of the tests is a cost that each change pays.

- A test program tests many rows in 1 process. A test has a process of its own only when the start or the end of the process is the behavior.
- A change of the tests tells the time before and after it.
- A change runs only the groups that test the changed files. The full gate runs 1 time, before the push.

## The full gate

The full gate runs on a clean build of the last commit, with nothing else on the machine:

1. The checks.
2. The tests.
3. The false variants.
4. The branches.
5. The leaks.
6. The build for each other target, with the trees of the 4 runs before.

A pass counts only when the count of the tests is the expected one. No change comes after the start of the gate.

## The sources

- QuickCheck, for properties over random inputs: https://doi.org/10.1145/351240.351266
- Hypothesis, for a failed input that becomes a fixed one: https://hypothesis.readthedocs.io/
- The simulation of FoundationDB, for a whole system that a seed decides: https://apple.github.io/foundationdb/testing.html
- The simulator VOPR of TigerBeetle, for faults that a seed chooses: https://github.com/tigerbeetle/tigerbeetle
- Csmith, for differential tests: https://doi.org/10.1145/1993498.1993532
- libFuzzer, for fuzzing that a coverage guides: https://llvm.org/docs/LibFuzzer.html
- Mutation testing, for a test that must fail on a changed program: https://doi.org/10.1109/C-M.1978.218136
