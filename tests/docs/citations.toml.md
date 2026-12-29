# tests/cases/citations.toml

The group `citations` checks `checks/documents/document_links.py`.

The case is a rule case and a table: `tests/data/citations/citations_rule.py <root> <seeds> <case>`. Its frame is `tests/data/shared/checks.py`: *The frame*.

## The projects

For each seed, the program makes 24 projects. A project has up to 6 documents, and files in each folder of the layout. 1 project in 3 states `content` in `[check] folders`, and 1 in 3 states `content/deep/`. Each second project has a document in `tests`.
The program draws the headings of each document first. Then it writes the text of a document from pieces: a path, a citation, a reference, or a text that is none of them.
A piece can continue on the next line, and more than 1 piece can be on a line. Between the pieces, some documents have a fenced block with a heading, a path and a reference.

The generator knows the line and the fault of each piece, so it needs no expression of `document_links.py`.
The rule: `document_links.py` writes exactly these faults, in the order of the documents and of their lines. With no fault, it writes the count of the documents.

## The frame

`frame.py` is the frame of a rule on 1 tool of `check`. A program gives it a function that makes 1 project: its files, the whole report that the tool must write, and the kinds that it holds.

1. It writes the projects of each seed into the folder of the case 1 time, for all modes.
2. For each mode, it loads the tool with the cut of the mode, and runs `main` of the tool on each project.
3. It compares the end and the whole output with the report of the project. A run with a cut ends after the first project that fails.
4. It counts that `check` runs the tool 1 time.
5. It writes the line `inputs: `, then `the reach of <kind>: <n>`, then `the rule of <tool>: <n> seeds, <n> fail`.

The input of each row is `kept`, and its false input is a mode that cuts 1 part. A stand-in tells the tool that no project is a repository, so no project runs `git`.

## The cuts

| Mode of the false input | Cut |
| --- | --- |
| `one-folder` | Only a path into `docs` or `src` is checked. |
| `no-own-folder` | A path into a folder of `[check] folders` is not checked. |
| `any-folder` | A path into a folder out of the layout is checked. |
| `no-extension` | A folder is checked as a file. |
| `part-of-path` | A code span that starts with a path is checked. |
| `any-document` | A citation of a document that is gone names its heading. |
| `no-beside` | A name with no folder is always a file of the root. |
| `root-first` | A name with no folder is the page beside the document only if the root has no such file. |
| `beside-lost` | A name with no folder is the page beside the document, also when no such page is there. |
| `any-heading` | A citation can name each heading. |
| `read-twice` | The path of a citation is checked again as a path. |
| `one-line` | A citation and a reference end with their line. |
| `any-reference` | A reference can name each heading. |
| `code-reference` | A star in a code span starts a reference. |
| `all-lines` | A reference goes over an empty line. |
| `bold` | A star after a word starts a reference. |
| `open-star` | A star before a space starts a reference. |
| `close-space` | A star after a space ends a reference. |
| `close-word` | A star before a word ends a reference. |
| `fence-paths` | A fenced block is read as text. |
| `fence-headings` | A fenced block holds headings. |
| `seven` | A heading can have 7 marks. |
| `one-level` | A heading has at most 2 marks. |
| `end-space` | The spaces at the end of a heading are a part of it. |
| `line-before` | A fault gives the line before its own. |
| `no-order` | The faults of a document are in the order of the checks. |
| `turned` | The documents are in the opposite order. |
| `tests-too` | The documents of `tests` are read. |
| `not-in-check` | `check` does not run `document_links.py`. |
