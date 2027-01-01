# Documentation style

This page tells how to write the documents of a project, and the header of each file.
The toolchain checks each rule that a program can check. A person checks the other rules.

## The documents

| Document | Content |
| --- | --- |
| `readme.md` | What the project is, how to install it, and how to use it. |
| `docs/<name>.md` | A page of the project, for example the page of a public header, its own needs, or its targets. |
| `docs/licenses/<name>.txt` | The text of a license. |

The pages are in `docs` itself. Make a folder there only when it holds several pages of 1 kind, for example `docs/design`.
What all projects share is in these guidelines, and a project does not copy it.
A page has 1 topic, and a language is not a topic of `docs`.
No page describes a source file: *The header of a file*.

## The readme

1. The first line is `#`, a space, and the name of the project.
2. The next line with text tells what the project is, in at most 119 characters.
3. The sections Install, Usage, Contributing and License are necessary.
4. The section Contributing links these guidelines, and lists the pages of `docs` that a contributor needs.
5. Each command that it names exists, and so does each file.

The order of the sections is that of Standard Readme: https://github.com/RichardLitt/standard-readme.

## The page of a public header

- It has a section for each function, type, constant and macro of the header.
- It gives the parameters, the result, the errors and the messages.
- It writes each public name in a code span, for example `parse_line`.

## The header of a file

Each source file describes itself, in 1 header between the legal notice and the code. A file of a test needs one only for a reason that no name can tell.
The header is a comment between 2 lines of 79 `=`, or the docstring of a file of Python. The coding style of each language gives its form.

1. Tell in 1 or 2 sentences what the file gives. Start with its name.
2. Tell why it works in this way, and what to watch for.
3. Write 1 line for each name that needs more: the name, 2 spaces or more, and the text.
4. End with the part `Sources`, if the code comes from a paper, a page, or a different project.

- A name needs a line for a unit, a source, a choice, a special value such as -1, or a danger.
- Each such name is in the code of the file. When a name changes, its line changes too.
- Write no line that says the name again. Choose a better name instead.
- Write a name with no mark around it. Write a code example with 1 more level.
- A line of the header has at most 79 columns.
- The header is the only comment of the file. Code that needs a comment is not clear: give it a better name, or divide it.

Reason: a page in a different folder is not read when the code changes. The header is where the code is, and the text and the code are still apart.
The source of Doom 3 has the same form: https://github.com/id-Software/DOOM-3.

A source has its name, what the code takes from it, and its link on the next line:

```text
Sources:

Drag equation  The push of the air grows with the square of the speed
               https://en.wikipedia.org/wiki/Drag_equation
```

Open the page before you name it, and make sure that it holds what the code takes from it.

## Simplified Technical English

Write each document and each header in Simplified Technical English (STE).
The reference is ASD-STE100 Simplified Technical English, Issue 9, of 2025-01-15.
You can get a copy free of charge: https://www.asd-ste100.org/STE_downloads.html.

The check counts these rules:

- A sentence of a procedure has at most 20 words. A procedure is a numbered list.
- Each other sentence has at most 25 words.
- A paragraph has at most 6 sentences.

A person checks the other rules of STE, for example these rules:

- Use the active voice.
- Write one instruction in a sentence.
- Use at most 3 nouns in a noun cluster.
- Use the words of the dictionary of STE with their one meaning, and the technical names of the project.
- Use 1 word for 1 thing, in all documents of the project.

## Blocks of code

A block of code has a tag: `c`, `cpp`, `csharp`, `python`, `toml`, `sh`, `text`, `pseudo` or `mermaid`.
A block with the tag `pseudo` holds pseudo code.

The pseudo code is a subset of the pseudo code of Cambridge International.
The reference is the Pseudocode Guide for Teachers of Cambridge International AS & A Level Computer Science 9618, for the exams of 2026:
https://www.cambridgeinternational.org/Images/697401-2026-pseudocode-guide-for-teachers.pdf.
The subset is different from the guide in these points:

- The assignment is `<-`. The guide uses an arrow, which is not a character of ASCII.
- The names are the names of the code, for example `rows_of` or `MAX_ROWS`. A person checks the names.
- The subset adds the types with a size: `U8`, `U16`, `U32`, `U64`, `I8`, `I16`, `I32`, `I64`, `F32` and `F64`.
- A statement has one line. A clause of `CASE` has one statement.
- `NEXT` names the variable of its `FOR`. `CALL` always has parentheses.
- The subset has no comment, no enumerated type, no pointer, no set, no file, no class, no input and no output.

Each level of a block adds 3 spaces. `ELSE` and the end of a block have the level of the start of the block.
The clauses of a `CASE` have one level more than the `CASE`. The keywords are in upper case.

```pseudo
FUNCTION largest(a : I32, b : I32) RETURNS I32
   IF a > b THEN
      RETURN a
   ENDIF
   RETURN b
ENDFUNCTION
```

## Citations

A path in a code span names a file of the project, for example `readme.md`.
To cite a section of a different document, write its path in a code span, a comma, and its heading between 2 asterisks.
To cite a section of the same document, write its heading between 2 asterisks.
To cite a rule of a coding style, write the identifier of the rule, for example D4.
To cite a page of these guidelines from a project, write its link.

```text
`tests.md`, *The inputs*
*The documents*
```

The check refuses a path that names no file, and a heading that its document does not have. This applies to the readme and to the header of a file too.
A person checks the other citations.

## The messages of the code

A page of the project quotes each message that its code can write.
In a quote, write `<name>` in place of a value, such as `%s` or `{path}`.

## Each fact in one place

A document states each fact 1 time. Another document cites it: *Citations*. The same fact in other words is a copy too.
The check refuses a run of 8 words or more that 2 documents share.

## Characters

Each character is a character of ASCII. No document has a comment.
