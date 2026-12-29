# Guidelines

The rules that my projects share: how to decide, how to write the code and the documents, how to test, and how to contribute.

| Page | Content |
| --- | --- |
| `needs.md` | The needs that each decision meets. |
| `decisions.md` | The steps of a decision. |
| `documentation_style.md` | How to write the documents, and the header of a file. |
| `tests.md` | How to test. |
| `commits.md` | How to write a commit. |
| `pull_request.md` | How to write a pull request. |
| `code.md` | The rules for code in each language. |
| `coding_style.md` | The rules that C and C++ share. |
| `coding_style_c.md` | The rules that only C has. |
| `coding_style_cxx.md` | The rules that only C++ has. This page is a work in progress, and no tool checks it. |
| `coding_style_csharp.md` | How to write C#. |

## Usage

A project follows the last version of these pages, on the branch `main`. It links them, and does not copy them.
Its readme names the pages that apply to it.
A project writes only what is its own: its needs, its targets, its layers and its limits.
No page of a project changes a rule of a page here. If a rule is wrong, it changes here, for each project.

The tools of this repository check these rules. A project pins 1 commit of the tools, and that commit holds these pages too.
A page here tells the rule. The documents of the tools tell the command, the setting and the message.
