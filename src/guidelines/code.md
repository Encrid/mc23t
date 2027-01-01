# Code

This page gives the rules for code in each language. The page of a language adds its own rules, and the form that a rule of this page has there.

## The purpose

With 1 style, each file looks as if one person wrote it. Thus it is easier to read, to debug, to maintain, to reuse and to test.

Obey the style from the first line. That is easier than a change of finished code.
If no rule decides a choice, write the clearer code. If the choice comes again, add the rule to the page.
Code that obeys the style can still be incorrect, since most rules are conventions.

## No exception

No file can break a rule, and no setting can excuse a file.

If a rule does not fit a place, look for the case that the rule misses.
A case that each project can have belongs in the rule: the rule states it, and the check knows it.
If only that place has it, the code changes.

## The legal notice

Each file of code starts with a legal notice. It names the holder of the rights in the file and the license of the file, in the form of SPDX. A file from another project keeps its notice.

- `<year>` is the year of the first version of the file: four digits, or two years with a `-` between them.
- `<holder>` is a holder of the rights in the file. Code of a different holder adds 1 more line of the copyright, below the first.

The notice gives no path and no description of the file. The header comes after it: `documentation_style.md`, *The header of a file*.

No file says that all rights are reserved. The project holds the text of its license, as published.
The code of another holder keeps its license. If the project holds that text in `third_party/<source>/license`, `readme.md` names the file.

| Language | Before each line | For an empty line |
| --- | --- | --- |
| C, C++ and Slang | `** `, between a line `/*` and a line `*/` | `**` |
| C# and Zig | `// ` | `//` |
| Python | `# ` | `#` |

```text
/*
** SPDX-FileCopyrightText: 2026 <holder>
** SPDX-FileCopyrightText: 2005-2020 Rich Felker, et al. (musl, MIT)
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
```

## Recursion and loops

A function does not call itself, directly or through other functions. Use a loop, with a list of the work that is left.
Each loop has an end that the reader can see, for example a constant, a parameter or the size of a list.

Reason: the depth of the stack then has a limit that a tool can find.
Source: rules 1 and 2 of https://spinroot.com/gerard/pdf/P10.pdf.

## The branches of a build

Each file of code, and each branch of `#if` that holds code, has a build that compiles it. It can be the build of only 1 target or of only 1 configuration.
A branch that only stops the compile, as with `#error`, holds no code.
Remove a branch that no build takes.

Reason: the checks read what a build compiles. No check and no test sees the rest, so its faults stay hidden.
`code_in_trees` finds such code in C and C++, and `shader_branches` in Slang.
A program and its shader can share a header. A branch in it needs 1 language that takes it, and `code_in_trees` asks them all.
If only a test takes a branch of C or C++, each check reads the branch with the command of that test.

## Assertions

An assertion examines a condition that is always true in correct code, for example a parameter or a result. It changes nothing.
A long function holds at least 1. The page of the language gives the length.
An error that can occur in correct code is no assertion: it gets a result or a text.

Reason: a wrong value stops at the place that made it. Source: rule 5 of the same page.

## The results

Each result of a call is used. No cast to `void` and no `_ =` drops one, and no call stands alone if it gives a value. A function whose result nobody needs gives nothing.

- If an object keeps the error, the function that records it gives nothing.
- If a function of others gives a result that nobody needs, 1 function of ours calls it, examines the result and gives nothing.

An `if` that asks for a result, and then does the same on each side, does not use the result.
A lambda or a function with `=>` that gives nothing does not hide the result of its call either.
An operator is no call here, also not one that a library declares.

Reason: a dropped result can be an error, and the reader cannot see if somebody thought of it.
Check: `dropped_results` for C and C++, `csharp_style` and `csharp_analyzers` for C#, `python_style` for Python.

Python states no types. So its check proves less than those of C, C++ and C#, here and for recursion. It prints the count of what it could not prove.

## The adapter of a library

Another project's library is only used through an adapter: 1 folder that translates between the library and our functions. In C++, the rest of the project includes only its headers of C.

No type has a base type of the project. The adapter is the only place where a type has a base, and in C++ the only place with a class.
Such a class has the form that the library demands and contains no logic: no decision and no calculation. All else in the adapter obeys the rules.

- A function holds only calls, or returns a constant. Each argument is a value or a call. It has no condition, no loop and no arithmetic.
- A constructor only gives start values to the base and to the fields: constants, or its own parameters. It can do that through a function of the base.
- A field is the pointer to our context, or it has the mark of the library. A marked field has no value at its declaration.

A mark is a macro in C++ and an attribute in C#, directly at the type or at its member. The library demands a member with `override` or with a mark. The review examines each other demand.
In C, a function that a library calls is already a function with a name, so C has no such class.

Reason: a call through a base hides which code runs, and only the library makes that call. So each decision is in a function of ours, which a test calls with no library.
Check: `outside_libraries` for the folder, `csharp_style` for C#, `cxx_style` and `cxx_constructs` for C++.

## Data

A program is data, and functions that change the data. A processor reads the memory in blocks, on most machines of 64 bytes.
It is fast when the next value is beside the last one, and slow when it must follow an address.

A **row** is the data of 1 thing. A program keeps the rows of 1 kind in an array, and writes them while it runs.
A **table** owns that array and the number of the rows in use.

These are no rows and no tables:

- a value that exists 1 time, such as the settings,
- a constant table, and data that the program only reads,
- an array of a constant size whose places have a meaning, such as the 3 streams of a program. If a loop ends at the number of the rows in use, the array is a table,
- the data of a call that runs, on the stack, also when such calls form a chain,
- an object that only the system or a library knows, such as a thread.

### The things of 1 kind are rows of 1 table

The things of 1 kind are in 1 array. No array of pointers to them and no chain of pointers `next` holds them.
A part of a table is a range of it, or an array of the numbers of its rows.

Reason: the next row is beside the last one. "Pointer driven tree algorithms are slow, not because of the memory lookups, but because the memory lookups are chained together."
Source: https://www.dataorienteddesign.com/dodbook/node10.html. Clippy has 2 checks of this kind, `vec_box` and `linkedlist`: https://rust-lang.github.io/rust-clippy/.

### A row owns no memory

A row holds numbers, sets of names, identifiers, arrays of a constant size, and structures of these.
A text or a list of a row is a range in 1 store of the table: its start and its length.
An address that the caller lends for 1 call is allowed, since the row does not own it.

Reason: 1 block then holds all rows. A program can copy, save and free them with 1 call, and cannot forget one.
Source: the first normal form, "every cell contains one and only one atomic value": https://www.dataorienteddesign.com/dodbook/node3.html. The array of a constant size is our addition.

### A reference that is kept is an identifier

Code that keeps a row for later keeps the number of its place, and never its address.
If the table can remove or move a row, the identifier also has the version of the place. The table compares the version when it reads the row.
An address of a row lives only until the function ends, or until the table changes.
The address of memory that the object itself owns, and a range that the caller lends, are no references to a row.

Reason: a table that grows or removes a row moves other rows. A kept address then names another row or free memory, with no message.
Source: "only convert a handle to a pointer when absolutely needed, and don't store the pointer anywhere": https://floooh.github.io/2018/06/17/handles-vs-pointers.html.

### A loop never asks if a place is in use

The rows in use are at the start of the array. To remove a row, move the last one into its place. A loop that removes goes from the last row to the first.

If the place of a row must stay, the table lists the places in use. The list is an array of numbers in order, or a set of bits. A loop walks that list.
The mark of a place in use is an empty pointer, or the field `live`. Only the functions that make the list read it.

Reason: the time of a loop grows with the rows, and not with the room. No loop can forget the test.
Source: "What if you were able to trust that your objects were in a valid state, and should always be processed?": https://www.dataorienteddesign.com/dodbook/node4.html.

### A row has at most 1 flag

A row has at most 1 `bool`. States that exclude each other are 1 set of names. Facts that do not exclude each other are bits of 1 set of names.
A state that has data of its own is a table: the thing has a row in it, or it has none.
A number that means only yes or no is a flag too.

Reason: 7 flags can state 128 cases, and the code means perhaps 8. No reader sees which ones are correct.
Source: https://www.dataorienteddesign.com/dodbook/node4.html. Clippy permits 3, in `struct_excessive_bools`: many flags are "often a sign that the type is being used to represent a state machine". The limit of 1 is ours.

### 1 call for all rows

A function that is called through a pointer, an interface or a delegate takes a range of rows: the first one and their count.
The loop is in the function that is called: no loop makes such a call for each row.
A caller that has 1 row gives the count 1. A loop can call the own function of each row.
A public function for rows has the same form.

An interface that a library declares has its own form, and the code that uses it obeys that.

Reason: the compiler cannot look into such a call. With a range, its cost is paid 1 time, and the compiler can improve the loop.
Source: "Where there is one, there are many": slide 40 of Mike Acton, https://www.slideshare.net/cellperformance/data-oriented-design-and-c.
TigerStyle: "Amortize network, disk, memory and CPU costs by batching accesses": https://github.com/tigerbeetle/tigerbeetle/blob/main/docs/TIGER_STYLE.md.

### Memory has an owner, and no loop takes it

A new block comes only from a function that makes or opens an object, and that object owns the block. The blocks that come while the object is made count too.
A job on data whose size nobody knows before is an object too. 1 function opens it, 1 function closes it, and it owns its blocks. A structure that only wraps 1 block in the same function is no such object.
A program also takes memory in `main`, before its loop.

A table that is full grows in its own block, to 1.5 times its size or more, and never by 1 row.
A block for 1 call is refused: the object owns such a buffer, or the caller lends it.
If the system demands the data in another form, an object holds that form. It is made 1 time, and not at each call.

Take the memory for all rows with 1 call, before the loop. No loop takes a new block, also not through a function that it calls.
A block that is taken on a path that leaves the loop is not in the loop.
A function that calls for a block has a line in the header of its file, with the words "It takes memory".

Reason: each call for memory takes a time that nobody can predict, and can fail in the middle of the work.
Source: rule 3 of https://spinroot.com/gerard/pdf/P10.pdf, "Do not use dynamic memory allocation after initialization."
TigerStyle: "All memory must be statically allocated at startup."

### A row has at most 64 bytes

A row of a table has at most 64 bytes, on each target. A larger row becomes 2 tables or more, and the same number names the row in each.
Put the fields that a loop uses together into the same table.

Reason: a loop loads whole blocks. A row of 64 bytes touches at most 2 of them, or 1 if its array starts at a block. So the fields that a loop does not use cost it little.
"Using an Array-of-Structs (AoS) leads to inefficient use of the memory subsystem unless data from all of its fields is used."
Source: https://open-catalog.codee.com/Checks/PWR016/. The limit of 64 bytes is ours: it is the block of most processors.

A smaller row can still be too large for 1 loop. If a measure shows that such a loop is slow, divide the table again. The header of the file gives the measure of both forms.
