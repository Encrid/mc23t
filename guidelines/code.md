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

Each file of code starts with the legal notice of the project. It names the holder of the rights and the license, in the form of SPDX.

- `<year>` is the year of the first version of the file: four digits, or two years with a `-` between them.
- `<holder>` is a holder of the rights in the file. Code of a different holder adds 1 more line of the copyright, below the first.

The notice gives no path and no description of the file. The header comes after it: `documentation_style.md`, *The header of a file*.

No file says that all rights are reserved. The project holds the text of its license, as published.
The code of another holder in `third_party/<source>` keeps its license beside it, and `readme.md` names that file.

| Language | Before each line | For an empty line |
| --- | --- | --- |
| C and C++ | `** `, between a line `/*` and a line `*/` | `**` |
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

## Assertions

An assertion examines a condition that is always true in correct code, for example a parameter or a result. It changes nothing.
A long function holds at least 1. The page of the language gives the length.
An error that can occur in correct code is no assertion: it gets a result or a text.

Reason: a wrong value stops at the place that made it. Source: rule 5 of the same page.
