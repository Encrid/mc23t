# tests/cases/prose.toml

The group `prose` checks `checks/documents/simplified_english.py`.

The case is a rule case and a table: `tests/data/prose/prose_rule.py <root> <seeds> <case>`. *The frame* of `tests/docs/citations.toml.md` gives what each run does.

## The documents

A project has up to 6 documents: the readme, the readme of a part, and 4 others. The program does not claim a fault for the one in `notes`, because it is in no folder of documents.
It draws the blocks of a document: paragraphs, items, steps, tables, headings and fenced blocks. It counts the words of each sentence while it writes them.
Some words are code spans that hold spaces and stops, or signs that are no words. A sentence can go on in the next line.

A readme starts with its title and its description, and then has sections with and without a link.
In 3 of 4 projects, the program also breaks the limits, the title, the order of the sections and the tags. It writes the fault of each with its line.
The settings have a name or no name, and can say that the project is a template.

The rule: `simplified_english.py` writes exactly these faults, in the order of the documents and of their lines.
The step `check` of the gate reads the documents of this project itself.

## The cuts

| Mode of the false input | Cut |
| --- | --- |
| `any-sentence` | Only a step has a limit. |
| `any-step` | A step has the limit of a sentence. |
| `one-more` | 1 more word is accepted. |
| `spans` | The words and stops in a code span count. |
| `any-word` | Each sign is a word. |
| `one-line` | Each line starts a new text. |
| `cells` | A row of a table is 1 text. |
| `loose-item` | A line with no space at its start belongs to the item before it. |
| `no-item` | Only `-` starts an item. |
| `headings` | A heading is read as a sentence. |
| `first-line` | A fault gives the first line of its paragraph. |
| `any-paragraph` | A paragraph has no limit. |
| `only-stops` | Only `.` ends a sentence. |
| `inner-stop` | Each stop ends a sentence. |
| `fences` | A fenced block is read as text. |
| `any-tag` | Each tag is accepted. |
| `no-more-tags` | `[check] tags` is not read. |
| `no-title` | Each title is accepted. |
| `no-description` | A heading after the title is a description. |
| `long-description` | A description has no limit. |
| `any-order` | Each order is accepted. |
| `extra-last` | A section with a name of its own is the last. |
| `any-section` | No section is needed. |
| `no-link` | A section needs no link. |
| `link-after` | A link in a later section counts. |
| `part-needs-all` | The readme of a part needs each section. |
| `no-part` | The readme of a part is a plain document. |
| `no-readme` | `readme.md` is a plain document. |
| `any-template` | A template can name a project. |
| `each-template` | Each template with a readme is a fault. |
| `no-name` | A project needs no name. |
| `one-folder` | Only `docs` holds documents. |
| `no-order` | The faults have the order in which the tool finds them. |
| `not-in-check` | `check` does not run `simplified_english.py`. |
